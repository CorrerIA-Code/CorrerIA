#!/usr/bin/env bash
# O que só se prova com o app ligado e o perfil do AppArmor, como na casa (a ação Publicar): tests/running.sh <contêiner>.
# O leitor de página lê uma página da internet com o Chrome da imagem, o processo dele roda com o usuário e o perfil à parte, e nada fica depois.
set -euo pipefail
name=$1
docker exec "$name" test -x /opt/google/chrome/chrome || exit 0  # só o amd64 tem o Chrome
docker exec -i -w /app "$name" python3 - <<'EOF'
import glob
import os
import pwd
import time

from integrations import page_reader as R

READER = pwd.getpwnam(R.USER).pw_uid
seen = {}


class Watched(R.PageReader):
    def _start(self, *a):
        self.process = super()._start(*a)
        return self.process

    def _visit(self, *a):
        with open(f"/proc/{self.process.pid}/attr/current", encoding="ascii") as f:
            seen["profile"] = f.read().strip("\0\n")
        seen["user"] = os.stat(f"/proc/{self.process.pid}").st_uid
        return super()._visit(*a)


for attempt in range(3):
    try:
        page = Watched(print).read("https://example.com/")
        break
    except R.Refused as e:
        print("leitor de página:", e)
        if attempt == 2:
            raise
        time.sleep(5)
assert page["title"] == "Example Domain" and len(page["text"]) > 40, page
assert seen["profile"].endswith("//reader (enforce)"), seen
assert seen["user"] == READER, seen
assert not glob.glob("/tmp/reader-*"), "a pasta de passagem ficou"
assert not [p for p in glob.glob("/proc/[0-9]*") if os.stat(p).st_uid == READER], "um processo do leitor ficou"
print("leitor de página: leu", page["url"], "com", seen)
EOF
