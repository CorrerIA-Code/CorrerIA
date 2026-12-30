#!/usr/bin/env bash
# O que a imagem do CorrerIA tem de ter (a ação Publicar): tests/image.sh <imagem> <amd64|aarch64>. No amd64, o neko com o Chrome virtual.
set -euo pipefail
image=$1; arch=$2
docker run --rm "$image" python3 -c "import sys, ssl, sqlite3, zoneinfo; assert sys.version_info >= (3, 12), sys.version; print(sys.version)"
docker run --rm "$image" python3 -m compileall -q /app
[ "$arch" = amd64 ] || exit 0
docker run --rm "$image" sh -c 'for x in /usr/bin/neko /usr/bin/supervisord /usr/bin/google-chrome /usr/bin/add-render-group.sh /etc/correria/chrome/neko.sh; do test -x "$x" || { echo "falta $x"; exit 1; }; done; test -d /etc/neko/supervisord && test -f /etc/correria/chrome/supervisord.conf && test ! -e /etc/neko/supervisord/supervisord.rendergroup.conf'
docker run --rm -w /app "$image" python3 -c "from integrations import chrome; assert chrome.Chrome('/tmp', print).is_available()"
