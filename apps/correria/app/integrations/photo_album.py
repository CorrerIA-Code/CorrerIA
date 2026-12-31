"""As fotos de um álbum compartilhado do Google Fotos. O link basta: sem login e sem chave. As fotos são copiadas para a pasta fotos dos
dados, e a tela só lê as cópias. O Google é consultado quando o álbum muda e uma vez por dia; se ele não responde, as cópias ficam.

O jeito de ler o álbum (a página do link e a rota, com o código da tabela google-photos) é o do Album Slideshow (github.com/eyalgal/album_slideshow, MIT); não é um
caminho oficial do Google: se um dia parar, há a pasta da casa (photo_folder.py). O link nunca vai para o registro nem para a IA."""
import hashlib
import http.client
import json
import os
import re
import shutil
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from services import number_options
from shared import browser_agent, internet, safe_files
from shared.house_numbers import Number, valid
from shared.live_tables import bundled, is_page
import contextlib

HOW_MANY = Number(1000, 100, 100_000, "Quantas fotos do álbum copiar", ("foto", "fotos"), "Todas")  # quem escolhe é o quadro (quantas); 0 é todas
NEW_LIST = 300                      # num álbum maior, as que chegaram por último entram sempre; o resto, um sorteio que não muda
MAX_PHOTO = 12 * 1024 * 1024
MAX_PAGE = 12 * 1024 * 1024
MAX_PAGES = 100                # 300 fotos em cada
DIMENSION = "=w1600-h1600-rj-l80"  # cabe em 1600 px, sempre em JPEG
DAY = 24 * 3600
HOUR = 3600
READ_VALID_FOR = 10 * 60              # o que o Salvar acabou de ler serve para a cópia que vem logo depois
FOLLOWED = 8                     # tantas fotos sem resposta em seguida: o Google parou, tenta de novo depois
SITE = "https://photos.google.com"
TABLE, TITLE = "google-photos", "Álbum do Google Fotos"
SHAPES = {"rota": r"[A-Za-z][A-Za-z0-9]{3,11}", "video": r"\d{5,12}"}  # os dois entram num endereço e numa busca: só letra e número
SHORT_RE = re.compile(r"^/([A-Za-z0-9_-]{6,60})/?$")
LONG_RE = re.compile(r"^(?:/u/\d+)?/share/([A-Za-z0-9_-]{20,300})/?$")
KEY_RE = re.compile(r"^[A-Za-z0-9_-]{10,300}$")
ID_RE = re.compile(r"^[0-9a-f]{16}$")

LINK_TXT = "Cole o link de um álbum compartilhado do Google Fotos. Ele começa com https://photos.app.goo.gl/."
FOUND_NOTHING = "O Google Fotos não achou esse álbum. Confira se ele continua compartilhado pelo link."
NO_ANSWER = "O Google Fotos não respondeu. Tente de novo daqui a pouco."
DID_NOT_READ = "Não consegui ler esse álbum do Google Fotos. Confira se o link abre o álbum no navegador."
NO_PHOTOS = "Esse álbum não tem nenhuma foto."
NO_SPACE = "Falta espaço no servidor para copiar todas as fotos do álbum."


class AlbumError(ValueError):
    pass


def check_table(data):
    """O nome do pedido e a marca de um vídeo, cada um no formato dele, e o projeto de onde vieram."""
    if not isinstance(data, dict) or not all(isinstance(data.get(name), str) and re.fullmatch(shape, data[name], re.ASCII) for name, shape in SHAPES.items()) or not is_page(data.get("projeto"), "github.com"):
        raise ValueError("os códigos do Google Fotos")


_codes = bundled(TABLE)


def use_table(data):
    _codes.update(data)


def _keys_in(page):
    """O álbum e a chave que a página põe no pedido dela."""
    return re.search(_codes["rota"] + r'[^}]*?request:\s*\[\s*"([A-Za-z0-9_-]+)"\s*,\s*null\s*,\s*null\s*,\s*"([A-Za-z0-9_-]+)"', page, re.S)


def how_many(value):
    """Quantas fotos copiar, do que está guardado no quadro; sem um número que valha, as de início."""
    n = valid(HOW_MANY, value)
    return HOW_MANY.start if n is None else n


def clean_link(v):
    """O link do álbum como ele fica guardado (sem o que vem a mais), ou ValueError."""
    try:
        u = urllib.parse.urlsplit(str(v or "").strip())
        host, key = (u.hostname or "").lower(), (urllib.parse.parse_qs(u.query).get("key") or [""])[0]
    except ValueError:
        raise AlbumError(LINK_TXT) from None
    if u.scheme in ("http", "https"):
        m = SHORT_RE.match(u.path) if host == "photos.app.goo.gl" else None
        if m:
            return f"https://photos.app.goo.gl/{m.group(1)}"
        m = LONG_RE.match(u.path) if host == "photos.google.com" and KEY_RE.match(key) else None
        if m:
            return f"{SITE}/share/{m.group(1)}?key={key}"
    raise AlbumError(LINK_TXT)


def _brand(link):
    return hashlib.sha256(link.encode()).hexdigest()[:16]


def _open(req, maximum):
    """(o endereço final, o corpo) de um pedido ao Google; AlbumError diz o que houve."""
    try:
        with internet.open_(req, timeout=20) as r:
            body = r.read(maximum + 1)
            final = r.geturl()
    except urllib.error.HTTPError as e:
        raise AlbumError(FOUND_NOTHING if e.code in (403, 404, 410) else NO_ANSWER) from None
    except (OSError, http.client.HTTPException):
        raise AlbumError(NO_ANSWER) from None
    if len(body) > maximum:
        raise AlbumError(DID_NOT_READ)
    return final, body


def items(text):
    """As fotos de uma resposta da rota do álbum e o código da próxima página ("" na última): ([{id, url, em}], próxima)."""
    try:
        row = next(x for x in text.lstrip().removeprefix(")]}'").splitlines() if x.strip())
        data = json.loads(next(e[2] for e in json.loads(row) if isinstance(e, list) and len(e) > 2 and e[0] == "wrb.fr"))
        item_list, nxt = data[1] or [], data[2] if len(data) > 2 else ""
    except (StopIteration, ValueError, TypeError, IndexError, KeyError):
        raise AlbumError(DID_NOT_READ) from None
    photos = []
    for i in item_list if isinstance(item_list, list) else []:
        try:
            key, url = i[0], i[1][0]
            host = urllib.parse.urlsplit(url).hostname or ""
            if not isinstance(key, str) or not url.startswith("https://") or not host.endswith(".googleusercontent.com") or f'"{_codes["video"]}":' in json.dumps(i, separators=(",", ":")):
                continue
            at = i[5] if len(i) > 5 and isinstance(i[5], (int, float)) else i[2] if isinstance(i[2], (int, float)) else 0
        except (TypeError, IndexError, AttributeError, ValueError):
            continue
        photos.append({"id": hashlib.sha256(key.encode()).hexdigest()[:16], "url": url, "em": at})
    return photos, nxt if isinstance(nxt, str) else ""


def read_album(link, open_=_open):
    """Todas as fotos do álbum: [{id, url, em (quando entrou)}]."""
    final, page = open_(urllib.request.Request(link, headers={"User-Agent": browser_agent.computer()}), MAX_PAGE)
    m = _keys_in(page.decode("utf-8", "replace"))
    if urllib.parse.urlsplit(final).hostname != "photos.google.com" or not m:
        raise AlbumError(DID_NOT_READ)
    album, key = m.groups()
    photos, nxt, route = {}, None, _codes["rota"]
    for _ in range(MAX_PAGES):
        request = json.dumps([[[route, json.dumps([album, nxt, None, key]), None, "generic"]]])
        _, body = open_(urllib.request.Request(
            f"{SITE}/u/0/_/PhotosUi/data/batchexecute?rpcids={route}&source-path=/share/{album}", data=urllib.parse.urlencode({"f.req": request}).encode(),
            headers={"User-Agent": browser_agent.computer(), "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8", "Origin": SITE, "Referer": f"{SITE}/share/{album}?key={key}"}), MAX_PAGE)
        new_list, following = items(body.decode("utf-8", "replace"))
        photos.update((f["id"], f) for f in new_list)
        if not following or following == nxt:
            break
        nxt = following
    return list(photos.values())


def choose(photos, maximum, new_list=NEW_LIST):
    """As que ficam guardadas: todas (maximum 0) ou, num álbum maior que o escolhido, as últimas que entraram e um sorteio do resto. O sorteio é
    pelo código da foto, sempre o mesmo: a leitura de cada dia não troca as cópias."""
    if not maximum or len(photos) <= maximum:
        return photos
    new_list = min(new_list, maximum)
    order = sorted(photos, key=lambda f: (-f["em"], f["id"]))
    return order[:new_list] + sorted(order[new_list:], key=lambda f: f["id"])[:maximum - new_list]


class Photos:
    """As cópias de um álbum. album: o link do quadro agora ("" sem o quadro). paused: o quadro mostra a pasta da casa ou está desligado; as cópias ficam, e o Google não é consultado."""

    def __init__(self, folder, album, log=print, open_=_open, paused=lambda: False, most=lambda: HOW_MANY.start):
        self.folder, self.album, self.log, self.open_, self.paused, self.most = folder, album, log, open_, paused, most
        self.wakes = threading.Event()
        self._a_single = threading.Lock()   # uma cópia de cada vez
        self._lock = threading.Lock()
        self._ids, self._total, self._copying, self._read_data = None, 0, False, None
        self._measured = ([], 0)

    # ---------- o que está guardado
    def _file(self, i):
        return os.path.join(self.folder, i + ".jpg")

    def _state(self):
        return safe_files.read_dict(os.path.join(self.folder, "album.json"))

    def _write(self, full_path, data):
        os.makedirs(self.folder, mode=0o700, exist_ok=True)
        with open(full_path + ".tmp", "wb") as f:
            f.write(data)
        os.replace(full_path + ".tmp", full_path)

    def _note_down(self, **m):
        self._write(os.path.join(self.folder, "album.json"), json.dumps({**self._state(), **m}).encode())

    def ids(self):
        with self._lock:
            if self._ids is None:
                try:
                    self._ids = {n[:-4] for n in os.listdir(self.folder) if n.endswith(".jpg") and ID_RE.match(n[:-4])}
                except OSError:
                    self._ids = set()
            return sorted(self._ids)

    def state(self):
        """Para a tela: quantas há, quantas serão, quanto ocupam, se está copiando, o último erro e se foi o Google que parou."""
        e, n = self._state(), len(self.ids())
        return {"n": n, "total": max(n, self._total), "mb": round(self._size() / 1024 / 1024), "copiando": self._copying, "erro": str(e.get("erro") or ""), "parou": e.get("erro") in (NO_ANSWER, DID_NOT_READ)}

    def _size(self):
        """Quantos bytes as cópias ocupam. Só olha os arquivos de novo quando a lista deles muda."""
        ids = self.ids()
        if self._measured[0] != ids:
            total = 0
            for i in ids:
                with contextlib.suppress(OSError):
                    total += os.path.getsize(self._file(i))
            self._measured = (ids, total)
        return self._measured[1]

    def read(self, i):
        """Os bytes de uma cópia, ou None."""
        if not ID_RE.match(str(i or "")) or i not in self.ids():
            return None
        try:
            with open(self._file(i), "rb") as f:
                return f.read()
        except OSError:
            return None

    # ---------- a cópia
    def check(self, link):
        """Antes de salvar: o álbum abre e tem fotos? AlbumError diz o que não vale. O que foi lido serve para a cópia."""
        photos = read_album(link, self.open_)
        if not photos:
            raise AlbumError(NO_PHOTOS)
        self._read_data = (link, photos, time.time())

    def _read_once(self, link):
        read_data, self._read_data = self._read_data, None
        if read_data and read_data[0] == link and time.time() - read_data[2] < READ_VALID_FOR:
            return read_data[1]
        return read_album(link, self.open_)

    def _remove(self, ids):
        for i in ids:
            with contextlib.suppress(OSError):
                os.remove(self._file(i))
        with self._lock:
            self._ids = (self._ids or set()) - set(ids)

    def forget(self):
        """Sem o quadro: as cópias saem."""
        self.ids()
        shutil.rmtree(self.folder, ignore_errors=True)
        with self._lock:
            self._ids, self._total = None, 0

    def iteration(self, now=None):
        """Confere se há o que fazer: o quadro saiu, o álbum mudou, passou um dia ou ficou foto por copiar."""
        now = time.time() if now is None else now
        with self._a_single:
            link = self.album()
            if not link:
                if os.path.isdir(self.folder):
                    self.forget()
                return
            if self.paused():
                return
            e, most = self._state(), self.most()
            if e.get("album") == _brand(link) and e.get("quantas", HOW_MANY.start) == most and 0 <= now - (e.get("em") or 0) < (DAY if e.get("erro") in (None, "", NO_SPACE) else HOUR - 60):
                return
            self._copying = True
            try:
                error = self._copy(link, e.get("album") == _brand(link), most)
            except AlbumError as x:
                error = str(x)
            finally:
                self._copying = False
            if self.album() == link and not self.paused():  # trocado ou desligado no meio: a próxima volta copia o novo ou o que faltou
                self._note_down(album=_brand(link), em=now, erro=error, quantas=most)
            else:
                self.wakes.set()
            if error:
                self.log("Fotos:", error)

    def _copy(self, link, same, most):
        """Copia o que falta e tira o que saiu do álbum. Devolve o erro ("" com tudo copiado)."""
        read_items = self._read_once(link)
        if not read_items:
            raise AlbumError(NO_PHOTOS)
        photos = choose(read_items, most)
        if not same:  # outro álbum: as fotos do de antes saem na hora
            self._remove([i for i in self.ids() if i not in {f["id"] for f in photos}])
        has, self._total = set(self.ids()), len(photos)
        in_arow, was_missing = 0, 0
        for f in photos:
            if f["id"] in has:
                continue
            if self.album() != link or self.paused():
                return ""
            os.makedirs(self.folder, mode=0o700, exist_ok=True)
            if shutil.disk_usage(self.folder).free < number_options.copy("fotos_livre") * 1_000_000:  # o que a casa quer deixar livre no disco
                return NO_SPACE
            try:
                data = self.open_(urllib.request.Request(f["url"] + DIMENSION, headers={"User-Agent": browser_agent.computer()}), MAX_PHOTO)[1]
                if not data.startswith(b"\xff\xd8"):
                    raise AlbumError(DID_NOT_READ)
            except AlbumError:
                in_arow, was_missing = in_arow + 1, was_missing + 1
                if in_arow >= FOLLOWED:
                    return NO_ANSWER
                continue
            in_arow = 0
            self._write(self._file(f["id"]), data)
            with self._lock:
                self._ids.add(f["id"])
        self._remove([i for i in self.ids() if i not in {f["id"] for f in photos}])
        self._total = len(self.ids())
        self.log(f"Fotos: {self._total} guardadas" + (f", {was_missing} sem resposta." if was_missing else "."))
        return ""

    def loop(self):
        while True:
            try:
                self.iteration()
            except Exception as e:  # noqa: BLE001
                self.log("Fotos:", type(e).__name__)
            self.wakes.wait(HOUR)
            self.wakes.clear()
