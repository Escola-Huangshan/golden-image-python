"""Auditoria automatizada de conformidade CIS para a golden image Python.

Verifica controles do CIS Docker Benchmark v1.9.1 (Seções 4 e 5) e controles
equivalentes de sistema do CIS Debian Linux 13 Benchmark v1.1.0 diretamente
contra uma imagem construída localmente.

Uso:
    python scripts/audit_cis.py golden-image-python:3.12-alpine
    python scripts/audit_cis.py golden-image-python:3.12-alpine-weasyprint --weasyprint
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys

FORBIDDEN_BINARIES = (
    "gcc",
    "g++",
    "cc",
    "make",
    "curl",
    "wget",
    "pip",
    "pip3",
    "ssh",
    "sshd",
    "sudo",
    "su",
    "nc",
)


def run_cmd(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, check=False)


def docker_run(image: str, command: list[str], extra_flags: list[str] | None = None) -> subprocess.CompletedProcess[str]:
    cmd = [
        "docker",
        "run",
        "--rm",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=64m",  # noqa: S108 — flag --tmpfs do Docker, não arquivo temporário no host
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges:true",
    ]
    if extra_flags:
        cmd.extend(extra_flags)
    cmd.append(image)
    cmd.extend(command)
    return run_cmd(cmd)


def audit_image(image: str, check_weasyprint: bool = False) -> list[str]:
    failures: list[str] = []

    def check(control: str, ok: bool, detail: str) -> None:
        status = "OK" if ok else "FALHA"
        print(f"[{status}] {control}: {detail}")
        if not ok:
            failures.append(f"{control}: {detail}")

    # 1. Inspeciona metadados da imagem (CIS 4.1, 4.5)
    insp = run_cmd(["docker", "image", "inspect", image])
    if insp.returncode != 0:
        raise SystemExit(f"Imagem não encontrada: {image}\n{insp.stderr.strip()}")
    meta = json.loads(insp.stdout)[0]
    cfg = meta.get("Config", {})

    user = cfg.get("User", "")
    check("CIS 4.1 (metadata)", bool(user) and user not in ("root", "0", "0:0"), f"USER={user!r}")

    hc = cfg.get("Healthcheck") or {}
    check("CIS 4.5 (HEALTHCHECK)", bool(hc.get("Test")), f"Healthcheck={hc.get('Test')}")

    # 2. Executa container com hardening CIS Seção 5 (5.4, 5.5, 5.13)
    res = docker_run(
        image,
        [
            "python",
            "-c",
            (
                "import json, os, pwd, grp, time, shutil; "
                "uid = os.getuid(); gid = os.getgid(); "
                "pw = pwd.getpwuid(uid); "
                "found = [b for b in " + repr(list(FORBIDDEN_BINARIES)) + " if shutil.which(b)]; "
                "perms = {p: oct(os.stat(p).st_mode & 0o777) for p in ('/etc/passwd', '/etc/group', '/etc/shadow') if os.path.exists(p)}; "
                "profile = open('/etc/profile', encoding='utf-8').read(); "
                "print(json.dumps({'uid': uid, 'gid': gid, 'user': pw.pw_name, 'shell': pw.pw_shell, "
                "'forbidden': found, 'perms': perms, 'umask': 'umask 027' in profile, 'tz': time.tzname, "
                "'path': os.environ.get('PATH', '')}))"
            ),
        ],
    )
    check(
        "CIS 5.4/5.5/5.13 (runtime read-only + cap-drop=ALL + no-new-privileges)",
        res.returncode == 0,
        res.stderr.strip() or "executou Python com sucesso",
    )
    if res.returncode == 0:
        info = json.loads(res.stdout)
        check("CIS 4.1 (UID/GID não-root)", info["uid"] == 1000 and info["gid"] == 1000, f"uid={info['uid']} gid={info['gid']}")
        check("CIS OS 5.4 (shell nologin)", info["shell"].endswith("nologin"), f"shell={info['shell']}")
        check("CIS 4.3 (sem ferramentas desnecessárias)", not info["forbidden"], f"encontrados={info['forbidden']}")
        check("CIS OS 5.4 (umask 027)", info["umask"], "umask 027 presente em /etc/profile")
        check("CIS OS 7.1 (/etc/passwd 0644)", info["perms"].get("/etc/passwd") == "0o644", f"perm={info['perms'].get('/etc/passwd')}")
        check("CIS OS 7.1 (/etc/group 0644)", info["perms"].get("/etc/group") == "0o644", f"perm={info['perms'].get('/etc/group')}")
        check(
            "CIS OS 7.1 (/etc/shadow <= 0640)",
            info["perms"].get("/etc/shadow") in ("0o600", "0o640", "0o0"),
            f"perm={info['perms'].get('/etc/shadow')}",
        )
        check("Timezone America/Sao_Paulo", any("03" in t or "BRT" in t for t in info["tz"]), f"tzname={info['tz']}")

    # 3. CIS 4.7: zero binários SUID/SGID (inspeciona como root apenas na auditoria)
    suid = run_cmd(
        [
            "docker",
            "run",
            "--rm",
            "--user",
            "0:0",
            image,
            "/bin/ash",
            "-c",
            "find / -xdev -perm /6000 -type f 2>/dev/null || true",
        ]
    )
    suid_files = [line for line in suid.stdout.splitlines() if line.strip()]
    check("CIS 4.7 (sem SUID/SGID)", not suid_files, f"encontrados={suid_files}")

    # 4. CIS OS 7.1: zero arquivos world-writable fora de /tmp
    ww = run_cmd(
        [
            "docker",
            "run",
            "--rm",
            "--user",
            "0:0",
            image,
            "/bin/ash",
            "-c",
            "find / -xdev -path /tmp -prune -o -type f -perm -0002 -print 2>/dev/null || true",
        ]
    )
    ww_files = [line for line in ww.stdout.splitlines() if line.strip()]
    check("CIS OS 7.1 (sem arquivos world-writable)", not ww_files, f"encontrados={ww_files}")

    # 5. Validação extra do target weasyprint
    if check_weasyprint:
        wp = docker_run(
            image,
            [
                "python",
                "-c",
                (
                    "import ctypes; "
                    "sonames = ('libpango-1.0.so.0', 'libpangoft2-1.0.so.0', 'libharfbuzz.so.0', "
                    "'libharfbuzz-subset.so.0', 'libfontconfig.so.1', 'libgobject-2.0.so.0'); "
                    "loaded = [ctypes.CDLL(s)._name for s in sonames]; "
                    "print('OK:', loaded)"
                ),
            ],
        )
        check("Target weasyprint (Pango/HarfBuzz/Fontconfig)", wp.returncode == 0, (wp.stdout or wp.stderr).strip())

    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description="Auditoria CIS da golden image Python")
    parser.add_argument("image", help="Nome/tag da imagem Docker construída localmente")
    parser.add_argument("--weasyprint", action="store_true", help="Valida bibliotecas do target weasyprint")
    args = parser.parse_args()

    failures = audit_image(args.image, check_weasyprint=args.weasyprint)
    print(f"\nResumo: {len(failures)} falha(s).")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
