"""A pasta de fotos da casa: as fotos que alguém põe em media/correria/fotos aparecem na Tela cheia, sem o Google. Nada é copiado nem mudado: a tela pede uma, e ela
sai daqui sem o local e o aparelho gravados nela (helpers/photo_files.py). Um atalho dentro da pasta não vale, para nada de fora dela aparecer."""
import hashlib
import os
import stat
import threading
import time

from helpers import photo_files
from integrations import photo_album

FOLDER = "correria/fotos"  # dentro da media do Home Assistant ou da dados/media do site
KINDS = (".jpg", ".jpeg", ".png", ".webp")
OTHER_KINDS = (".heic", ".heif", ".avif", ".tif", ".tiff")  # fotos que o navegador não abre em todo aparelho
MAX_PHOTO = 20 * 1024 * 1024
MAX_FILES, MAX_DEPTH = 20_000, 5
FRESH = 5 * 60  # a lista vale este tempo: a Tela cheia pergunta a cada 20 segundos


def _no_link(path, flags):
    """Abre sem seguir um atalho e sem parar num cano: os dois se põem na pasta depois que ela foi lida."""
    return os.open(path, flags | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))


class PhotoFolder:
    def __init__(self, media, log=print, clock=time.time):
        self.root, self.log, self.clock = os.path.join(media, *FOLDER.split("/")), log, clock
        self._lock = threading.Lock()
        self._files, self._total, self._left_out, self._bad, self._read_at = {}, 0, {"formato": 0, "tamanho": 0}, set(), None

    def create(self):
        """A pasta pronta para receber as fotos. ValueError: não deu."""
        try:
            os.makedirs(self.root, exist_ok=True)
        except OSError:
            raise ValueError("Não consegui criar a pasta das fotos. Confira se dá para salvar arquivos na pasta media da casa.") from None

    def _walk(self):
        """(o caminho, o que o disco diz) de cada arquivo da pasta e das de dentro, sem seguir atalho nenhum."""
        waiting, seen = [(self.root, 0)], 0
        while waiting:
            folder, depth = waiting.pop()
            try:
                with os.scandir(folder) as entries:
                    for e in entries:
                        seen += 1
                        if seen > MAX_FILES:
                            return
                        if e.name.startswith((".", "@")) or e.is_symlink() or e.is_junction():  # os escondidos e as miniaturas que um NAS deixa
                            continue
                        if e.is_dir(follow_symlinks=False):
                            if depth < MAX_DEPTH:
                                waiting.append((e.path, depth + 1))
                        elif e.is_file(follow_symlinks=False):
                            yield e.path, e.stat(follow_symlinks=False)
            except OSError:
                continue  # a pasta que saiu ou que não se deixa ler

    def _refresh(self, now):
        found, paths, left_out = [], {}, {"formato": 0, "tamanho": 0}
        for path, info in self._walk():
            kind = os.path.splitext(path)[1].lower()
            if kind in OTHER_KINDS:
                left_out["formato"] += 1
            if kind not in KINDS:
                continue
            if info.st_size > MAX_PHOTO:
                left_out["tamanho"] += 1
                continue
            name = f"{os.path.relpath(path, self.root)}|{info.st_size}|{info.st_mtime_ns}"
            code = hashlib.sha256(name.encode("utf-8", "replace")).hexdigest()[:16]
            paths[code] = path
            found.append({"id": code, "em": info.st_mtime})
        self._bad &= set(paths)
        found = [f for f in found if f["id"] not in self._bad]
        self._files = {f["id"]: paths[f["id"]] for f in photo_album.escolher(found)}
        self._total, self._left_out, self._read_at = len(found), left_out, now

    def _fresh(self, force=False):
        with self._lock:
            now = self.clock()
            if force or self._read_at is None or not 0 <= now - self._read_at < FRESH:
                self._refresh(now)
            return self._files

    def ids(self):
        return sorted(self._fresh())

    def count(self, force=False):
        """Para a tela: quantas fotos há na pasta e quantas ficaram de fora, pelo formato ou pelo tamanho."""
        self._fresh(force)
        return {"n": self._total, "fora": {**self._left_out, "estragadas": len(self._bad)}}

    def read(self, code):
        """(os bytes, o tipo) de uma foto, já sem o que a câmera gravou nela; None sem ela."""
        path = self._fresh().get(str(code or ""))
        if not path or not self._is_inside(path):
            return None
        try:
            with open(path, "rb", opener=_no_link) as f:
                if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                    return None
                data = f.read(MAX_PHOTO + 1)
            if len(data) > MAX_PHOTO:
                raise photo_files.NotAPhoto("grande demais")
            return photo_files.clean(data)
        except OSError:
            return None  # saiu da pasta agora há pouco
        except photo_files.NotAPhoto as e:
            self.log(f"Fotos: um arquivo da pasta não abriu ({e}).")
            with self._lock:  # não volta à roda enquanto o arquivo for este
                self._bad.add(code)
                self._files.pop(code, None)
                self._total -= 1
            return None

    def _is_inside(self, path):
        """Uma pasta do caminho pode ter virado um atalho depois da leitura."""
        root = os.path.realpath(self.root)
        return os.path.realpath(path).startswith(root + os.sep)
