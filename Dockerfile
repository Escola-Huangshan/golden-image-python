# syntax=docker/dockerfile:1.20
# Golden image Python hardenizada para os projetos da Escola Huangshan.
# Alinhada ao CIS Docker Benchmark v1.9.1 (Seção 4) e controles de sistema
# aplicáveis do CIS Debian Linux 13 Benchmark v1.1.0 (equivalentes em Alpine).
#
# Targets disponíveis:
#   - runtime    : imagem final mínima hardenizada (padrão)
#   - weasyprint : estende runtime com Pango/HarfBuzz/DejaVu (geração de PDF)
#   - builder    : estágio de compilação com /opt/venv (nunca vai para produção)

ARG BASE_IMAGE=python:3.12-alpine@sha256:3ed2b2d6f92e4b4fce1ae0ea0e6759f05799626387ec288962e947565ab7d3dc

# =============================================================================
# Target: runtime (imagem final hardenizada)
# =============================================================================
FROM ${BASE_IMAGE} AS runtime

LABEL org.opencontainers.image.title="Escola Huangshan Golden Image Python" \
      org.opencontainers.image.description="Imagem base Python 3.12 Alpine hardenizada conforme CIS Docker Benchmark v1.9.1" \
      org.opencontainers.image.vendor="Escola Huangshan" \
      org.opencontainers.image.source="https://github.com/Escola-Huangshan/golden-image-python" \
      org.opencontainers.image.licenses="MIT"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=random \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TZ=America/Sao_Paulo \
    LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    HEALTHCHECK_URL="http://127.0.0.1:8000/healthz/"

SHELL ["/bin/ash", "-eo", "pipefail", "-c"]

# CIS Docker 4.1, 4.3, 4.4, 4.6, 4.7 + CIS OS 1.2, 5.4, 7.1, 7.2
RUN apk --no-cache upgrade && \
    apk add --no-cache \
        ca-certificates \
        gettext \
        libffi \
        libjpeg-turbo \
        libpq \
        libwebp \
        tzdata \
        zlib && \
    # CIS 4.3: remove ferramentas de rede/escalonamento/empacotamento desnecessárias no runtime
    rm -rf \
        /bin/su \
        /usr/bin/nc \
        /usr/bin/wget \
        /usr/bin/telnet \
        /usr/bin/tftp \
        /usr/bin/ftpget \
        /usr/bin/ftpput \
        /usr/local/bin/pip \
        /usr/local/bin/pip3 \
        /usr/local/bin/pip3.12 \
        /usr/local/lib/python3.12/site-packages/pip* \
        /usr/local/lib/python3.12/site-packages/setuptools* \
        /usr/local/lib/python3.12/site-packages/wheel* \
        /usr/local/lib/python3.12/ensurepip \
        /var/cache/apk/* \
        /tmp/* && \
    # CIS 4.1: usuário não-root dedicado sem shell interativo
    addgroup -g 1000 -S huangshan && \
    adduser -u 1000 -S -G huangshan -h /app -s /sbin/nologin -D huangshan && \
    mkdir -p /app /opt/venv && \
    chown -R huangshan:huangshan /app /opt/venv && \
    chmod 0750 /app /opt/venv && \
    # CIS OS 5.4: umask restritivo padrão
    printf '\numask 027\n' >> /etc/profile && \
    # CIS 4.7: remove todos os bits SUID e SGID da imagem
    (find / -xdev -perm /6000 -type f -exec chmod a-s {} + 2>/dev/null || true) && \
    # CIS OS 7.1: permissões estritas em arquivos de contas e sem arquivos world-writable fora de /tmp
    chmod 0644 /etc/passwd /etc/group && \
    chmod 0600 /etc/shadow && \
    (find / -xdev -path /tmp -prune -o -type f -perm -0002 -exec chmod o-w {} + 2>/dev/null || true)

# CIS OS 5.4: PATH mínimo no runtime (sem /sbin e /usr/sbin)
ENV PATH="/opt/venv/bin:/usr/local/bin:/usr/bin:/bin"

WORKDIR /app

# CIS 4.5: healthcheck padronizado via stdlib Python (sem curl/wget)
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen(os.environ.get('HEALTHCHECK_URL', 'http://127.0.0.1:8000/healthz/'), timeout=4)"]

USER huangshan:huangshan

# =============================================================================
# Target: weasyprint (estende runtime para geração de PDF com WeasyPrint)
# =============================================================================
FROM runtime AS weasyprint

LABEL org.opencontainers.image.title="Escola Huangshan Golden Image Python (WeasyPrint)" \
      org.opencontainers.image.description="Golden image Python 3.12 Alpine hardenizada com Pango, HarfBuzz e DejaVu para WeasyPrint"

USER root

RUN /sbin/apk --no-cache upgrade && \
    /sbin/apk add --no-cache \
        fontconfig \
        glib \
        harfbuzz \
        harfbuzz-subset \
        pango \
        ttf-dejavu && \
    fc-cache -f && \
    rm -rf /bin/su /usr/bin/nc /usr/bin/wget /usr/bin/telnet /usr/bin/tftp /usr/bin/ftpget /usr/bin/ftpput && \
    (find / -xdev -perm /6000 -type f -exec chmod a-s {} + 2>/dev/null || true) && \
    (find / -xdev -path /tmp -prune -o -type f -perm -0002 -exec chmod o-w {} + 2>/dev/null || true) && \
    rm -rf /var/cache/apk/* /tmp/*

USER huangshan:huangshan

# =============================================================================
# Target: builder (compilação multi-stage — não publicar em produção)
# =============================================================================
FROM ${BASE_IMAGE} AS builder

LABEL org.opencontainers.image.title="Escola Huangshan Golden Image Python (Builder)" \
      org.opencontainers.image.description="Estágio builder Python 3.12 Alpine com toolchain e /opt/venv para builds multi-stage"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    VIRTUAL_ENV="/opt/venv" \
    PATH="/opt/venv/bin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

SHELL ["/bin/ash", "-eo", "pipefail", "-c"]

RUN apk --no-cache upgrade && \
    apk add --no-cache \
        build-base \
        gettext \
        jpeg-dev \
        libffi-dev \
        libpq-dev \
        libwebp-dev \
        musl-dev \
        zlib-dev && \
    python -m venv /opt/venv && \
    /opt/venv/bin/pip install --no-cache-dir --upgrade pip && \
    rm -rf /var/cache/apk/* /tmp/*

WORKDIR /build
