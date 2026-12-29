# https://developers.home-assistant.io/docs/apps/dockerfile
ARG BUILD_FROM=ghcr.io/home-assistant/base:3.23
FROM ${BUILD_FROM}

# O Node.js roda o app (sem pacotes do npm); o tzdata dá a hora local.
# o upgrade põe em dia os programas da base, com as correções de segurança que saíram depois dela
RUN apk upgrade --no-cache && apk add --no-cache nodejs tzdata

COPY rootfs /
# o que mudou em cada versão, para o Sobre (shared/release-notes.js)
COPY CHANGELOG.md /app/CHANGELOG.md
# o manual, para a Conversa responder «Como faço para…?» (shared/manual.js)
COPY DOCS.md /app/DOCS.md
RUN chmod a+x /etc/services.d/memoria/run /etc/services.d/memoria/finish

LABEL \
    org.opencontainers.image.title="Home Assistant App: MemorIA" \
    org.opencontainers.image.description="Blocos de anotações em forma de caderno, por período e horário do dia." \
    org.opencontainers.image.source="https://github.com/CorrerIA-Code/CorrerIA" \
    org.opencontainers.image.licenses="LicenseRef-PolyForm-Strict-1.0.0"
