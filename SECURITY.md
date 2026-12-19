# Política de Segurança

## Versões suportadas

Apenas a linha atual baseada em **Python 3.12 (Alpine Linux)** recebe atualizações de segurança e rebuilds semanais automáticos (segundas-feiras às 06:00 UTC, além de atualizações do digest base via Dependabot):

| Tag / Variante | Suportada | Observações |
| --- | --- | --- |
| `3.12-alpine`, `latest` (`runtime`) | Sim | Imagem final hardenizada para produção. |
| `3.12-alpine-weasyprint` (`weasyprint`) | Sim | Estende `runtime` com bibliotecas do WeasyPrint. |
| `3.12-alpine-builder` (`builder`) | Sim | Exclusiva para estágios de build multi-stage; **não usar em produção**. |
| Digests antigos / tags anteriores | Não | Atualize sempre para o digest mais recente publicado no GHCR. |

## Como reportar uma vulnerabilidade

**Não abra uma Issue pública** para relatar vulnerabilidades de segurança.

Use o canal privado oficial do repositório:

- **GitHub Security Advisories (Private Vulnerability Reporting):** [Reportar vulnerabilidade de forma privada](https://github.com/Escola-Huangshan/golden-image-python/security/advisories/new)

Inclua no relato, sempre que possível:

- A variante e o digest (`@sha256:...`) ou commit afetado.
- Descrição clara da vulnerabilidade (CVE, controle CIS violado ou falha de configuração/build).
- Passos para reproduzir ou prova de conceito (PoC).
- Avaliação do impacto potencial.

## Processo de resposta e divulgação

- **Confirmação inicial:** em até **72 horas** após o recebimento do relato.
- **Triagem e correção:** vulnerabilidades `CRITICAL` e `HIGH` com correção disponível no upstream (Alpine/Python) são priorizadas para rebuild e publicação imediata no GHCR.
- **Divulgação coordenada:** os detalhes são publicados apenas após a disponibilização da imagem corrigida e a atualização dos projetos consumidores.

## Escopo

- **No escopo:** `Dockerfile`, scripts de auditoria CIS (`scripts/audit_cis.py`), pacotes do sistema incluídos nas variantes publicadas, pipeline de build/assinatura (`.github/workflows/ci.yml`) e desvios dos controles documentados do CIS Docker Benchmark v1.9.1.
- **Fora do escopo:** vulnerabilidades exclusivas de dependências ou código das aplicações consumidoras, bem como ferramentas presentes apenas no target `builder` (que não compõem a imagem de runtime).

## Verificação de integridade

Todas as imagens publicadas em `ghcr.io/escola-huangshan/golden-image-python` possuem SBOM, provenance SLSA e assinatura keyless via **Cosign**:

```bash
cosign verify \
  --certificate-identity-regexp "^https://github.com/Escola-Huangshan/golden-image-python/" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  ghcr.io/escola-huangshan/golden-image-python:3.12-alpine
```
