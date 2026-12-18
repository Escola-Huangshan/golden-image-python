# golden-image-python

Imagem base Python 3.12 hardenizada sobre **Alpine Linux** para os projetos da **Escola Huangshan** (`site-principal`, `plataforma-eventos`, `plataforma-gamificada` e `site-tecnicas`), publicada no GitHub Container Registry (`ghcr.io/escola-huangshan/golden-image-python`).

O hardening segue o **CIS Docker Benchmark v1.9.1** (Seção 4 na imagem e referência da Seção 5 para o `docker-compose.yml`) e os controles de sistema aplicáveis do **CIS Debian Linux 13 Benchmark v1.1.0** (equivalentes em Alpine).

## Variantes publicadas

| Tag | Target | Uso |
| --- | --- | --- |
| `3.12-alpine`, `latest` | `runtime` | Imagem final mínima hardenizada (padrão para `site-principal`, `plataforma-gamificada` e `site-tecnicas`). |
| `3.12-alpine-weasyprint` | `weasyprint` | Estende `runtime` com Pango, HarfBuzz, Fontconfig e fontes DejaVu para geração de PDF (`plataforma-eventos`). |
| `3.12-alpine-builder` | `builder` | Estágio de compilação com `build-base`, headers (`libpq-dev`, `jpeg-dev`, `libwebp-dev`, `libffi-dev`, `zlib-dev`) e `/opt/venv` pronto. **Nunca vai para produção.** |

Todas as variantes são construídas com multi-arch (`linux/amd64` e `linux/arm64`), SBOM, provenance SLSA e assinatura keyless via **Cosign**.

## Controles CIS aplicados

### Imagem e build (CIS Docker Benchmark v1.9.1 — Seção 4)

| Controle | Implementação |
| --- | --- |
| **4.1** Usuário não-root | Grupo e usuário `huangshan` (`UID/GID 1000`, shell `/sbin/nologin`); imagem termina em `USER huangshan:huangshan`. |
| **4.2** Imagem base confiável | `python:3.12-alpine` oficial fixada por digest `@sha256:...` e atualizada semanalmente via Dependabot. |
| **4.3** Sem pacotes desnecessários | Sem `gcc`, `make`, `curl`, `wget`, `pip`, `setuptools`, `wheel`, `ensurepip` nem caches `apk` no runtime. |
| **4.4** Patches e scan | `apk --no-cache upgrade`, rebuild semanal automático no CI e gate de vulnerabilidades com Trivy (bloqueia `CRITICAL`/`HIGH` corrigíveis). |
| **4.5** `HEALTHCHECK` | Healthcheck embutido via biblioteca padrão do Python (`urllib.request`) apontando para `HEALTHCHECK_URL` (padrão `http://127.0.0.1:8000/healthz/`). |
| **4.6** Update e install juntos | `apk --no-cache upgrade` e `apk add --no-cache` no mesmo `RUN`. |
| **4.7** Sem SUID/SGID | Todos os bits SUID e SGID removidos da imagem e verificados em auditoria. |
| **4.8 / 4.9** `COPY` e sem segredos | Nenhum `ADD` nem segredo em `Dockerfile` ou `ENV`. |
| **4.10 / 4.11** Pacotes e artefatos assinados | Assinaturas de pacotes `apk` ativas, SBOM + provenance e assinatura Cosign no GHCR. |

### Sistema operacional na imagem (equivalentes CIS Debian 13 v1.1.0)

- **1.2**: upgrade de segurança e limpeza de cache no mesmo `RUN`.
- **5.4**: `umask 027` em `/etc/profile`, conta `huangshan` com `/sbin/nologin` e `PATH` mínimo no runtime (sem `/sbin` e `/usr/sbin`).
- **7.1 / 7.2**: `/etc/passwd` e `/etc/group` em `0644`, `/etc/shadow` em `0600` e remoção de permissão *world-writable* em arquivos fora de `/tmp`.

### Runtime nos projetos (CIS Docker Benchmark v1.9.1 — Seção 5)

A imagem foi validada para rodar com:

- `cap_drop: [ALL]` (CIS 5.4)
- `security_opt: [no-new-privileges:true]` (CIS 5.5 / 5.26)
- `read_only: true` + `tmpfs: [/tmp:rw,noexec,nosuid,size=64m]` (CIS 5.13)
- Limites de memória/CPU (CIS 5.11 / 5.12) e bind apenas em `127.0.0.1` (CIS 5.14)

Veja os modelos prontos em [examples/Dockerfile.django](examples/Dockerfile.django) e [examples/docker-compose.hardened.yml](examples/docker-compose.hardened.yml).

## Build e auditoria local

```powershell
# Build dos targets
docker build --target runtime -t golden-image-python:3.12-alpine .
docker build --target weasyprint -t golden-image-python:3.12-alpine-weasyprint .
docker build --target builder -t golden-image-python:3.12-alpine-builder .

# Auditoria automatizada dos controles CIS (incluindo execução read-only + cap-drop=ALL)
python scripts/audit_cis.py golden-image-python:3.12-alpine
python scripts/audit_cis.py golden-image-python:3.12-alpine-weasyprint --weasyprint

# Scan de vulnerabilidades com Snyk Container
snyk container test golden-image-python:3.12-alpine
snyk container test golden-image-python:3.12-alpine-weasyprint
```

## Lint

```powershell
# Dockerfile (Hadolint via Docker)
docker run --rm -i -v "${PWD}\.hadolint.yaml:/.hadolint.yaml:ro" hadolint/hadolint < Dockerfile

# Python (Ruff, line-length = 140 em pyproject.toml)
ruff check
ruff format --check

# Markdown (markdownlint-cli2)
npx markdownlint-cli2
```

## Verificar assinatura Cosign

```bash
cosign verify \
  --certificate-identity-regexp "^https://github.com/Escola-Huangshan/golden-image-python/" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  ghcr.io/escola-huangshan/golden-image-python:3.12-alpine
```
