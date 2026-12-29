"""A foto de astronomia que a NASA escolhe a cada dia (APOD), pelo guia deles de 2026: science.nasa.gov/wp-json/wp/v2/apod-basic. O endereço antigo, o
api.nasa.gov/planetary/apod, saiu do ar em 01/12/2026. O novo não tem chave nem limite publicado: aqui é um pedido por dia e uma cópia da foto, que a tela
pega do app. O pedido traz os últimos dias: no dia de vídeo, vale a foto mais nova. O nome de quem fez vem em HTML e aparece junto da foto."""
import hashlib
import html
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

from shared import internet

API = os.environ.get("CORRERIA_NASA", "https://science.nasa.gov/wp-json/wp/v2/apod-basic")
LATEST = 5  # um vídeo por semana, mais ou menos: cinco dias sempre têm uma foto
MAX_LIST, MAX_PHOTO = 2 * 1024 * 1024, 20 * 1024 * 1024
SIDE = 1920  # o lado maior: a de tamanho inteiro passa de 10 MB, e a Tela cheia não mostra a diferença
HOUR = 3600
FIRST_HOUR = 3  # a foto do dia entra à meia-noite de Washington
RETRY, NOT_YET = HOUR, 6 * HOUR
TRIES = 3  # quantas vezes pedir a tradução da mesma foto
ID_RE = re.compile(r"^[0-9a-f]{16}$")
DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
KINDS = ((b"\xff\xd8\xff", "image/jpeg"), (b"\x89PNG\r\n\x1a\n", "image/png"))
CREDIT_RE = re.compile(r"^(?:(?:image|photo|video|illustration|composite)\s+)?(?:credits?)?\s*(?:&|and)?\s*(?:copyright)?\s*:\s*", re.I)
SILENT = "A NASA não respondeu. O CorrerIA tenta de novo mais tarde."


class NasaError(Exception):
    """Uma frase para a tela."""


def plain(v, limit):
    """O texto sem o HTML, numa linha só."""
    text = " ".join(html.unescape(re.sub(r"<[^>]*>", " ", str(v or ""))).split())
    text = re.sub(r"\s+([.,;:)])", r"\1", text)
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def credit(v):
    """Só o nome de quem fez: sem o «Image Credit & Copyright:» da frente."""
    return CREDIT_RE.sub("", plain(v, 160)).strip(" ;")


def _nasa(url):
    try:
        u = urllib.parse.urlsplit(str(url or ""))
        return u.scheme == "https" and bool(re.search(r"(?:^|\.)nasa\.gov$", (u.hostname or "").lower()))
    except ValueError:
        return False


def smaller(url):
    """O mesmo endereço com o lado maior em 1920, quando ele diz o tamanho (w e h)."""
    u = urllib.parse.urlsplit(url)
    q = dict(urllib.parse.parse_qsl(u.query))
    w, h = (int(q[k]) if re.fullmatch(r"\d{1,5}", q.get(k, "")) else 0 for k in ("w", "h"))
    if max(w, h) <= SIDE or not min(w, h):
        return url
    q.update(w=str(round(w * SIDE / max(w, h))), h=str(round(h * SIDE / max(w, h))))
    return u._replace(query=urllib.parse.urlencode(q)).geturl()


def newest(answer):
    """(a foto mais nova da resposta, ou None; o dia mais novo dela, mesmo que seja de um vídeo)."""
    found, items = [], [x for x in (answer if isinstance(answer, list) else [answer]) if isinstance(x, dict)]
    for x in items:
        if x.get("media_type") == "image" and DAY_RE.match(str(x.get("date"))) and _nasa(x.get("hdurl")) and plain(x.get("title"), 120):
            found.append({"day": x["date"], "title": plain(x["title"], 120), "credit": credit(x.get("copyright") or x.get("credit")), "about": re.sub(r"^Explanation:\s*", "", plain(x.get("explanation"), 3000)), "url": x["hdurl"]})
    return max(found, key=lambda x: x["day"], default=None), max((str(x.get("date")) for x in items if DAY_RE.match(str(x.get("date")))), default="")


def _open(url, limit):
    try:
        with internet.abrir(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "*/*"}), timeout=30) as r:
            body = r.read(limit + 1)
    except urllib.error.HTTPError as e:
        e.close()
        raise NasaError(SILENT) from None
    except (OSError, ValueError, http.client.HTTPException):
        raise NasaError(SILENT) from None
    if len(body) > limit:
        raise NasaError("A foto de hoje é grande demais.")
    return body


def describe(page):
    """O que a ferramenta dos quadros diz da foto do page()."""
    return f"«{page['titulo']}», de {page['dia'][8:]}/{page['dia'][5:7]}, só na Tela cheia" + (f". Crédito: {page['credito']}" if page["credito"] else "") + (f". {page['texto']}" if page["texto"] else "")


class NasaPhoto:
    """A foto guardada na pasta: photo.json e a cópia. is_on: há o quadro? translate(título, explicação) → (título, texto), ou None sem IA."""

    def __init__(self, folder, is_on, translate, log=print, opener=_open):
        self.folder, self.is_on, self.translate, self.log, self.open = folder, is_on, translate, log, opener
        self.wake, self._one = threading.Event(), threading.Lock()

    def _path(self, name):
        return os.path.join(self.folder, name)

    def _read(self):
        try:
            with open(self._path("photo.json"), encoding="utf-8") as f:
                s = json.load(f)
            return s if isinstance(s, dict) else {}
        except (OSError, ValueError):
            return {}

    def _write(self, name, data):
        os.makedirs(self.folder, mode=0o700, exist_ok=True)
        with open(self._path(name + ".tmp"), "wb") as f:
            f.write(data)
        os.replace(self._path(name + ".tmp"), self._path(name))

    def page(self):
        """Para o quadro: {id, titulo, texto, credito, dia}, ou None sem foto."""
        s = self._read()
        if not ID_RE.match(str(s.get("id") or "")):
            return None
        return {"id": s["id"], "titulo": s.get("titulo") or s["title"], "texto": s.get("texto") or "", "credito": s["credit"], "dia": s["day"]}

    def error(self):
        return str(self._read().get("error") or "")

    def image(self, photo_id):
        """(os bytes, o tipo) da cópia, ou None."""
        s = self._read()
        if not photo_id or s.get("id") != photo_id:
            return None
        try:
            with open(self._path(photo_id), "rb") as f:
                return f.read(), s["kind"]
        except OSError:
            return None

    def _due(self, s, now):
        wait = now - (s.get("asked") or 0)
        if wait < 0 or s.get("error"):
            return wait < 0 or wait >= RETRY
        today = time.strftime("%Y-%m-%d", time.localtime(now))
        if s.get("latest") == today:
            return False
        if s.get("id") and time.localtime(now).tm_hour < FIRST_HOUR:
            return False
        return time.strftime("%Y-%m-%d", time.localtime(s.get("asked") or 0)) != today or wait >= NOT_YET

    def step(self, now=None):
        """Uma volta: sem o quadro, a cópia sai; na hora, busca a de hoje; sem a tradução, pede de novo."""
        now = time.time() if now is None else now
        with self._one:
            if not self.is_on():
                shutil.rmtree(self.folder, ignore_errors=True)
                return
            s = self._read()
            if self._due(s, now):
                s.update(asked=now, error="")
                try:
                    self._fetch(s)
                except NasaError as e:
                    s["error"] = str(e)
                    self.log("Foto da NASA:", e)
                self._write("photo.json", json.dumps(s, ensure_ascii=False).encode())
            if s.get("id") and not s.get("texto") and s.get("about") and (s.get("tries") or 0) < TRIES:
                self._put_in_portuguese(s)

    def _fetch(self, s):
        try:
            photo, s["latest"] = newest(json.loads(self.open(f"{API}?page=1&per_page={LATEST}", MAX_LIST)))
        except ValueError:
            raise NasaError(SILENT) from None
        if not photo:
            raise NasaError("A NASA não mandou nenhuma foto.")
        photo_id = hashlib.sha256((photo["day"] + photo["url"]).encode()).hexdigest()[:16]
        if photo_id == s.get("id"):
            return
        body = self.open(smaller(photo["url"]), MAX_PHOTO)
        kind = next((k for mark, k in KINDS if body.startswith(mark)), "image/webp" if body[:4] == b"RIFF" and body[8:12] == b"WEBP" else "")
        if not kind:
            raise NasaError(SILENT)
        self._write(photo_id, body)
        old = s.get("id")
        for k in ("titulo", "texto", "tries"):
            s.pop(k, None)
        s.update({k: photo[k] for k in ("day", "title", "credit", "about")}, id=photo_id, kind=kind)
        if ID_RE.match(str(old or "")):
            try:
                os.remove(self._path(old))
            except OSError:
                pass

    def _put_in_portuguese(self, s):
        done = self.translate(s["title"], s["about"])
        if done is None:  # sem IA: nada a tentar
            return
        s["tries"] = (s.get("tries") or 0) + 1
        if done:
            s.update(titulo=plain(done[0], 120), texto=plain(done[1], 600))
        self._write("photo.json", json.dumps(s, ensure_ascii=False).encode())

    def loop(self):
        while True:
            try:
                self.step()
            except Exception as e:  # noqa: BLE001 (o laço nunca para)
                self.log("Foto da NASA:", type(e).__name__)
            self.wake.wait(HOUR / 2)
            self.wake.clear()
