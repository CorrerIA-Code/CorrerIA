"""(; "faça as fotos serem randomicas e
ficaram em cache no servidor… não é para cada vez carregar do google"): as fotos de um álbum compartilhado do Google Fotos.

O link compartilhado basta: sem login e sem chave. As fotos são copiadas para a pasta fotos dos dados, e a tela só lê as cópias. O Google é
consultado quando o álbum muda e uma vez por dia, para as fotos novas e as que saíram; se ele não responde, as cópias ficam. O jeito de ler o álbum
(a página do link e a rota snAcKc) é o do Album Slideshow (github.com/eyalgal/album_slideshow, MIT); não é um caminho oficial do Google. O link nunca
vai para o registro nem para a IA. Só biblioteca padrão."""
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

from shared import internet

MAX_FOTOS = 1000                 # as cópias guardadas de um álbum
NOVAS = 300                      # num álbum maior, as que chegaram por último entram sempre; o resto, um sorteio que não muda
MAX_PASTA = 600 * 1024 * 1024
LIVRE = 1024 * 1024 * 1024       # com menos que isso livre no disco, não copia mais
MAX_FOTO = 12 * 1024 * 1024
MAX_PAGINA = 12 * 1024 * 1024
MAX_PAGINAS = 100                # 300 fotos em cada
TAMANHO = "=w1600-h1600-rj-l80"  # cabe em 1600 px, sempre em JPEG
DIA = 24 * 3600
HORA = 3600
LIDO_VALE = 10 * 60              # o que o Salvar acabou de ler serve para a cópia que vem logo depois
SEGUIDAS = 8                     # tantas fotos sem resposta em seguida: o Google parou, tenta de novo depois
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
SITE = "https://photos.google.com"
VIDEO = '"76647426":'            # a marca de um vídeo no item do álbum
PEDIDO_RE = re.compile(r'snAcKc[^}]*?request:\s*\[\s*"([A-Za-z0-9_-]+)"\s*,\s*null\s*,\s*null\s*,\s*"([A-Za-z0-9_-]+)"', re.S)
CURTO_RE = re.compile(r"^/([A-Za-z0-9_-]{6,60})/?$")
LONGO_RE = re.compile(r"^(?:/u/\d+)?/share/([A-Za-z0-9_-]{20,300})/?$")
CHAVE_RE = re.compile(r"^[A-Za-z0-9_-]{10,300}$")
ID_RE = re.compile(r"^[0-9a-f]{16}$")

LINK_TXT = "Cole o link de um álbum compartilhado do Google Fotos. Ele começa com https://photos.app.goo.gl/."
NAO_ACHOU = "O Google Fotos não achou esse álbum. Confira se ele continua compartilhado pelo link."
SEM_RESPOSTA = "O Google Fotos não respondeu. Tente de novo daqui a pouco."
NAO_LEU = "Não consegui ler esse álbum do Google Fotos. Confira se o link abre o álbum no navegador."
SEM_FOTOS = "Esse álbum não tem nenhuma foto."
SEM_ESPACO = "Falta espaço no servidor para copiar todas as fotos do álbum."


class ErroAlbum(ValueError):
    pass


def limpar_link(v):
    """O link do álbum como ele fica guardado (sem o que vem a mais), ou ValueError."""
    try:
        u = urllib.parse.urlsplit(str(v or "").strip())
        host, chave = (u.hostname or "").lower(), (urllib.parse.parse_qs(u.query).get("key") or [""])[0]
    except ValueError:
        raise ErroAlbum(LINK_TXT) from None
    if u.scheme in ("http", "https"):
        m = CURTO_RE.match(u.path) if host == "photos.app.goo.gl" else None
        if m:
            return f"https://photos.app.goo.gl/{m.group(1)}"
        m = LONGO_RE.match(u.path) if host == "photos.google.com" and CHAVE_RE.match(chave) else None
        if m:
            return f"{SITE}/share/{m.group(1)}?key={chave}"
    raise ErroAlbum(LINK_TXT)


def _marca(link):
    return hashlib.sha256(link.encode()).hexdigest()[:16]


def _abrir(req, maximo):
    """(o endereço final, o corpo) de um pedido ao Google; ErroAlbum diz o que houve."""
    try:
        with internet.abrir(req, timeout=20) as r:
            corpo = r.read(maximo + 1)
            final = r.geturl()
    except urllib.error.HTTPError as e:
        raise ErroAlbum(NAO_ACHOU if e.code in (403, 404, 410) else SEM_RESPOSTA) from None
    except (OSError, http.client.HTTPException):
        raise ErroAlbum(SEM_RESPOSTA) from None
    if len(corpo) > maximo:
        raise ErroAlbum(NAO_LEU)
    return final, corpo


def itens(texto):
    """As fotos de uma resposta da rota do álbum e o código da próxima página ("" na última): ([{id, url, em}], próxima)."""
    try:
        linha = next(x for x in texto.lstrip().removeprefix(")]}'").splitlines() if x.strip())
        dados = json.loads(next(e[2] for e in json.loads(linha) if isinstance(e, list) and len(e) > 2 and e[0] == "wrb.fr"))
        lista, prox = dados[1] or [], dados[2] if len(dados) > 2 else ""
    except (StopIteration, ValueError, TypeError, IndexError, KeyError):
        raise ErroAlbum(NAO_LEU) from None
    fotos = []
    for i in lista if isinstance(lista, list) else []:
        try:
            chave, url = i[0], i[1][0]
            host = urllib.parse.urlsplit(url).hostname or ""
            if not isinstance(chave, str) or not url.startswith("https://") or not host.endswith(".googleusercontent.com") or VIDEO in json.dumps(i, separators=(",", ":")):
                continue
            em = i[5] if len(i) > 5 and isinstance(i[5], (int, float)) else i[2] if isinstance(i[2], (int, float)) else 0
        except (TypeError, IndexError, AttributeError, ValueError):
            continue
        fotos.append({"id": hashlib.sha256(chave.encode()).hexdigest()[:16], "url": url, "em": em})
    return fotos, prox if isinstance(prox, str) else ""


def ler_album(link, abrir=_abrir):
    """Todas as fotos do álbum: [{id, url, em (quando entrou)}]."""
    final, pagina = abrir(urllib.request.Request(link, headers={"User-Agent": UA}), MAX_PAGINA)
    m = PEDIDO_RE.search(pagina.decode("utf-8", "replace"))
    if urllib.parse.urlsplit(final).hostname != "photos.google.com" or not m:
        raise ErroAlbum(NAO_LEU)
    album, chave = m.groups()
    fotos, prox = {}, None
    for _ in range(MAX_PAGINAS):
        pedido = json.dumps([[["snAcKc", json.dumps([album, prox, None, chave]), None, "generic"]]])
        _, corpo = abrir(urllib.request.Request(
            f"{SITE}/u/0/_/PhotosUi/data/batchexecute?rpcids=snAcKc&source-path=/share/{album}", data=urllib.parse.urlencode({"f.req": pedido}).encode(),
            headers={"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8", "Origin": SITE, "Referer": f"{SITE}/share/{album}?key={chave}"}), MAX_PAGINA)
        novas, seguinte = itens(corpo.decode("utf-8", "replace"))
        fotos.update((f["id"], f) for f in novas)
        if not seguinte or seguinte == prox:
            break
        prox = seguinte
    return list(fotos.values())


def escolher(fotos, maximo=None, novas=None):
    """As que ficam guardadas: todas ou, num álbum maior que o limite, as últimas que entraram e um sorteio do resto. O sorteio é
    pelo código da foto, sempre o mesmo: a leitura de cada dia não troca as cópias."""
    maximo, novas = MAX_FOTOS if maximo is None else maximo, NOVAS if novas is None else novas
    if len(fotos) <= maximo:
        return fotos
    ordem = sorted(fotos, key=lambda f: (-f["em"], f["id"]))
    return ordem[:novas] + sorted(ordem[novas:], key=lambda f: f["id"])[:maximo - novas]


class Fotos:
    """As cópias de um álbum. album: o link do quadro agora ("" sem o quadro)."""

    def __init__(self, pasta, album, log=print, abrir=_abrir):
        self.pasta, self.album, self.log, self.abrir = pasta, album, log, abrir
        self.acorda = threading.Event()
        self._uma = threading.Lock()   # uma cópia de cada vez
        self._trava = threading.Lock()
        self._ids, self._total, self._copiando, self._lido = None, 0, False, None

    # ---------- o que está guardado
    def _arq(self, i):
        return os.path.join(self.pasta, i + ".jpg")

    def _estado(self):
        try:
            with open(os.path.join(self.pasta, "album.json"), encoding="utf-8") as f:
                e = json.load(f)
            return e if isinstance(e, dict) else {}
        except (OSError, ValueError):
            return {}

    def _gravar(self, caminho, dados):
        os.makedirs(self.pasta, mode=0o700, exist_ok=True)
        with open(caminho + ".tmp", "wb") as f:
            f.write(dados)
        os.replace(caminho + ".tmp", caminho)

    def _anotar(self, **m):
        self._gravar(os.path.join(self.pasta, "album.json"), json.dumps({**self._estado(), **m}).encode())

    def ids(self):
        with self._trava:
            if self._ids is None:
                try:
                    self._ids = {n[:-4] for n in os.listdir(self.pasta) if n.endswith(".jpg") and ID_RE.match(n[:-4])}
                except OSError:
                    self._ids = set()
            return sorted(self._ids)

    def lista(self):
        """GET /api/fotos: {v (muda quando as cópias mudam), ids}."""
        ids = self.ids()
        return {"v": hashlib.sha256("".join(ids).encode()).hexdigest()[:12] if ids else "", "ids": ids}

    def resumo(self):
        """Para a página do quadro: {n, v}, ou None sem nenhuma cópia."""
        r = self.lista()
        return {"n": len(r["ids"]), "v": r["v"]} if r["ids"] else None

    def estado(self):
        """Para a tela: quantas há, quantas serão, se está copiando e o último erro."""
        e, n = self._estado(), len(self.ids())
        return {"n": n, "total": max(n, self._total), "copiando": self._copiando, "erro": str(e.get("erro") or "")}

    def ler(self, i):
        """Os bytes de uma cópia, ou None."""
        if not ID_RE.match(str(i or "")) or i not in self.ids():
            return None
        try:
            with open(self._arq(i), "rb") as f:
                return f.read()
        except OSError:
            return None

    # ---------- a cópia
    def conferir(self, link):
        """Antes de salvar: o álbum abre e tem fotos? ErroAlbum diz o que não vale. O que foi lido serve para a cópia."""
        fotos = ler_album(link, self.abrir)
        if not fotos:
            raise ErroAlbum(SEM_FOTOS)
        self._lido = (link, fotos, time.time())

    def _ler_uma_vez(self, link):
        lido, self._lido = self._lido, None
        if lido and lido[0] == link and time.time() - lido[2] < LIDO_VALE:
            return lido[1]
        return ler_album(link, self.abrir)

    def _tirar(self, ids):
        for i in ids:
            try:
                os.remove(self._arq(i))
            except OSError:
                pass
        with self._trava:
            self._ids = (self._ids or set()) - set(ids)

    def esquecer(self):
        """Sem o quadro: as cópias saem."""
        self.ids()
        shutil.rmtree(self.pasta, ignore_errors=True)
        with self._trava:
            self._ids, self._total = None, 0

    def rodada(self, agora=None):
        """Confere se há o que fazer: o quadro saiu, o álbum mudou, passou um dia ou ficou foto por copiar."""
        agora = time.time() if agora is None else agora
        with self._uma:
            link = self.album()
            if not link:
                if os.path.isdir(self.pasta):
                    self.esquecer()
                return
            e = self._estado()
            if e.get("album") == _marca(link) and 0 <= agora - (e.get("em") or 0) < (DIA if e.get("erro") in (None, "", SEM_ESPACO) else HORA - 60):
                return
            self._copiando = True
            try:
                erro = self._copiar(link, e.get("album") == _marca(link))
            except ErroAlbum as x:
                erro = str(x)
            finally:
                self._copiando = False
            if self.album() == link:  # trocado no meio: a próxima volta copia o novo
                self._anotar(album=_marca(link), em=agora, erro=erro)
            else:
                self.acorda.set()
            if erro:
                self.log("Fotos:", erro)

    def _copiar(self, link, mesmo):
        """Copia o que falta e tira o que saiu do álbum. Devolve o erro ("" com tudo copiado)."""
        lidas = self._ler_uma_vez(link)
        if not lidas:
            raise ErroAlbum(SEM_FOTOS)
        fotos = escolher(lidas)
        if not mesmo:  # outro álbum: as fotos do de antes saem na hora
            self._tirar([i for i in self.ids() if i not in {f["id"] for f in fotos}])
        tem, self._total = set(self.ids()), len(fotos)
        ocupa = sum(os.path.getsize(self._arq(i)) for i in tem if os.path.exists(self._arq(i)))
        seguidas, faltou = 0, 0
        for f in fotos:
            if f["id"] in tem:
                continue
            if self.album() != link:
                return ""
            os.makedirs(self.pasta, mode=0o700, exist_ok=True)
            if ocupa > MAX_PASTA or shutil.disk_usage(self.pasta).free < LIVRE:
                return SEM_ESPACO
            try:
                dados = self.abrir(urllib.request.Request(f["url"] + TAMANHO, headers={"User-Agent": UA}), MAX_FOTO)[1]
                if not dados.startswith(b"\xff\xd8"):
                    raise ErroAlbum(NAO_LEU)
            except ErroAlbum:
                seguidas, faltou = seguidas + 1, faltou + 1
                if seguidas >= SEGUIDAS:
                    return SEM_RESPOSTA
                continue
            seguidas, ocupa = 0, ocupa + len(dados)
            self._gravar(self._arq(f["id"]), dados)
            with self._trava:
                self._ids.add(f["id"])
        self._tirar([i for i in self.ids() if i not in {f["id"] for f in fotos}])
        self._total = len(self.ids())
        self.log(f"Fotos: {self._total} guardadas" + (f", {faltou} sem resposta." if faltou else "."))
        return ""

    def laco(self):
        while True:
            try:
                self.rodada()
            except Exception as e:  # noqa: BLE001
                self.log("Fotos:", type(e).__name__)
            self.acorda.wait(HORA)
            self.acorda.clear()
