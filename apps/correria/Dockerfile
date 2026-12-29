# CorrerIA: imagem do app do Home Assistant (fora do amd64; no amd64, o Dockerfile.amd64, com o Chrome virtual).
# Só Python, a biblioteca padrão e o lame (MP3). As fontes vêm junto, em app/www/fonts.
FROM python:3.12-alpine

# o lame passa a gravação para o MP3 que a Alexa toca (echo_devices.py)
RUN apk upgrade --no-cache && apk add --no-cache tzdata lame && lame --version

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
COPY app/ /app/
# a versão fica só no config.yaml: o servidor lê daqui (e a tela recebe pelo /api/estado)
COPY config.yaml /app/config.yaml
# as novidades da versão, no Sobre (release_notes.py)
COPY CHANGELOG.md /app/CHANGELOG.md
# o manual, para a Conversa responder «Como faço para…?» (manual.py)
COPY DOCS.md /app/DOCS.md

CMD ["python3", "/app/server.py"]
