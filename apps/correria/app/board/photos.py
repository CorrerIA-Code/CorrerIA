"""O quadro Fotos, na Tela cheia: as fotos vêm de um álbum do Google Fotos (photo_album.py) ou da pasta da casa (photo_folder.py), o que a pessoa escolheu."""
import hashlib
import os

from integrations import photo_album, photo_folder
from services import config
import settings

FROM_FOLDER = "pasta"  # o origem do quadro; sem ele, o Google Fotos


def _board():
    return next((l for l in config.ler_config()["quadro"]["listas"] if l.get("pronta") == "fotos"), {})


def is_from_folder():
    return _board().get("origem") == FROM_FOLDER


def album_do_quadro():
    """O link do álbum do quadro Fotos ("" sem ele). Com a pasta da casa escolhida, ele continua guardado, para a pessoa poder voltar."""
    return _board().get("album", "")


ALBUM_FOTOS = photo_album.Fotos(os.path.join(settings.DATA_DIR, "fotos"), album_do_quadro, settings.log, paused=is_from_folder)
HOUSE_PHOTOS = photo_folder.PhotoFolder(settings.MEDIA_DIR, settings.log)


def ids(from_folder=None):
    """Os códigos das fotos; from_folder: de onde, quando não é o do quadro guardado (a Prévia)."""
    return (HOUSE_PHOTOS if (is_from_folder() if from_folder is None else from_folder) else ALBUM_FOTOS).ids()


def listing():
    """GET /api/fotos: {v (muda quando as fotos mudam), ids}. A tela sorteia."""
    codes = ids()
    return {"v": hashlib.sha256("".join(codes).encode()).hexdigest()[:12] if codes else "", "ids": codes}


def summary():
    """Para a página do quadro: {n, v}, ou None sem nenhuma foto."""
    r = listing()
    return {"n": len(r["ids"]), "v": r["v"]} if r["ids"] else None


def screen_state():
    """Para a tela: quantas há e o que falta. copiadas: as do Google que continuam guardadas com a pasta escolhida."""
    if is_from_folder():
        return {"origem": FROM_FOLDER, **HOUSE_PHOTOS.count(), "copiadas": len(ALBUM_FOTOS.ids())}
    return ALBUM_FOTOS.estado()


def read(code):
    """(os bytes, o tipo) de uma foto, ou None."""
    copy = ALBUM_FOTOS.ler(code)
    return (copy, "image/jpeg") if copy else HOUSE_PHOTOS.read(code)


def look_in_folder():
    """A pessoa escolheu a pasta da casa: ela passa a existir, e a tela diz quantas fotos há nela agora."""
    HOUSE_PHOTOS.create()
    return HOUSE_PHOTOS.count(force=True)


def check_source(board):
    """Antes de salvar o quadro Fotos: a pasta existe, ou o link novo abre no Google Fotos? ValueError diz o que não vale. Fora da TRAVA: pode levar alguns segundos."""
    if not isinstance(board, dict) or board.get("pronta") != "fotos":
        return
    if board.get("origem") == FROM_FOLDER:
        look_in_folder()
        return
    link = photo_album.limpar_link(board.get("album"))
    if link != album_do_quadro():
        ALBUM_FOTOS.conferir(link)
