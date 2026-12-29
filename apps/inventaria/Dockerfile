# Inventário da casa: imagem do app (add-on) do Home Assistant.
# Só Python e a biblioteca padrão; nenhum pacote extra.
FROM python:3.15-alpine

# o upgrade põe em dia os programas da base, com as correções de segurança que saíram depois dela
RUN apk upgrade --no-cache && apk add --no-cache tzdata

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
COPY app/ /app/
# a versão fica só no config.yaml: o servidor lê dele (VERSION)
COPY config.yaml /app/config.yaml
COPY CHANGELOG.md /app/CHANGELOG.md
# o manual, para a Conversa responder «Como faço para…?» (manual.py)
COPY DOCS.md /app/DOCS.md
COPY seed/ /app/seed/

CMD ["python3", "/app/server.py"]
