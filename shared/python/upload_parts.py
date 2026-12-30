"""Um arquivo grande que chega em partes: o Ingress do Home Assistant corta o pedido de mais de 16 MB. Cada envio é um arquivo na pasta passageira do
app, que sai no fim ou, parado no meio, em um dia. Os erros são ValueError, com a frase para a tela."""
import contextlib
import os
import re
import secrets
import shutil
import time

PART = 4 << 20       # o tamanho de cada parte que a tela manda
HIGHEST = 64 << 30   # só contra um pedido malfeito: quem diz se cabe é o espaço livre
SPARE = 200 << 20    # o que fica livre no disco depois do envio
DAY = 24 * 3600
ID = re.compile(r"[a-f0-9]{16}")
GONE = "Este envio expirou. Comece de novo."


class Uploads:
    def __init__(self, folder, incomplete):
        """folder: a pasta passageira; incomplete: a frase do app para o arquivo vazio ou cortado."""
        self.folder, self.incomplete = folder, incomplete

    def _path(self, uid):
        if not ID.fullmatch(str(uid or "")):
            raise ValueError(GONE)
        return os.path.join(self.folder, f"upload-{uid}")

    def _tidy(self):
        with contextlib.suppress(OSError):
            for name in os.listdir(self.folder):
                path = os.path.join(self.folder, name)
                if name.startswith("upload-") and time.time() - os.path.getmtime(path) > DAY:
                    os.remove(path)

    def start(self, size):
        """{id, parte}: o envio novo e de quantos em quantos bytes a tela manda."""
        if isinstance(size, bool) or not isinstance(size, int) or not 0 < size <= HIGHEST:
            raise ValueError(self.incomplete)
        os.makedirs(self.folder, exist_ok=True)
        self._tidy()
        if shutil.disk_usage(self.folder).free < size + SPARE:
            raise ValueError("Falta espaço livre para receber este arquivo. Libere espaço e tente de novo.")
        uid = secrets.token_hex(8)
        open(self._path(uid), "wb").close()
        return {"id": uid, "parte": PART}

    def add(self, uid, offset, data):
        """Põe a parte no lugar dela e devolve {recebido}. A parte repetida (a resposta se perdeu) não muda nada; a de mais adiante volta com o que falta."""
        path = self._path(uid)
        try:
            have = os.path.getsize(path)
        except OSError:
            raise ValueError(GONE) from None
        if 0 <= offset <= have:
            with open(path, "r+b") as f:
                f.seek(offset)
                f.write(data)
                have = max(have, offset + len(data))
        return {"recebido": have}

    def finished(self, uid, size):
        """O caminho do arquivo inteiro."""
        path = self._path(uid)
        if not os.path.isfile(path):
            raise ValueError(GONE)
        if os.path.getsize(path) != size:
            raise ValueError(self.incomplete)
        return path

    def drop(self, uid):
        with contextlib.suppress(OSError, ValueError):
            os.remove(self._path(uid))
