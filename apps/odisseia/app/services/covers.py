"""As capas: baixar, guardar e apagar."""
import os
import re
import threading

from integrations import igdb as G
from integrations import book_search as L
from services import leaving_soon as SD
from integrations import tmdb as T
from integrations import catalogs
import settings
from shared import safe_files
import contextlib

ERRORS = (T.TmdbError, G.IgdbError, L.BooksError, SD.LeavingError)
COVER_OF = {"jogo": "capa_igdb", "livro": "capa_ol"}  # onde cada tipo guarda a capa da fonte (os outros, capa_tmdb)
IN_OF = {"jogo": "igdb_em", "livro": "ol_em"}  # e quando os detalhes foram lidos (os outros, tmdb_em)


# ---------------------------------------------------------------- as capas

def cover_path(name):
    return os.path.join(settings.COVERS, name)


def write_cover(t, datum):
    if not datum:
        return
    name = t["id"] + (".png" if datum[:4] == b"\x89PNG" else ".jpg")
    safe_files.write(cover_path(name), datum)
    if t.get("capa") and t["capa"] != name:
        delete_cover(t["capa"])
    t["capa"] = name


def delete_cover(name):
    if name and re.match(r"^t[0-9a-f]{8}\.(jpg|png)$", name):
        with contextlib.suppress(OSError):
            os.remove(cover_path(name))


IMGS = {}  # as capas da busca (o Adicionar), na memória: {tamanho+caminho: bytes}, até 300
IMGS_LOCK = threading.Lock()  # a tela pede as capas ao mesmo tempo, e duas podem tirar a mais velha


def download_cover(kind, capa):
    """Os bytes da capa de um título (a do TMDB num filme ou numa série, a do IGDB num jogo), ou None."""
    if not capa:
        return None
    if kind == "livro":
        return catalogs.book_image(capa, "ol_L") or (None if capa.startswith("gb-") else catalogs.book_image(capa, "ol_M"))
    return catalogs.igdb_client().image(capa, "t_cover_big") if kind == "jogo" else catalogs.client().image(capa, "w342")


def search_cover(dimension, full_path):
    k = dimension + full_path
    with IMGS_LOCK:
        datum = IMGS.get(k)
    if datum is None:
        if dimension.startswith("ol_"):
            datum = catalogs.book_image(full_path, dimension)
        else:
            datum = catalogs.igdb_client().image(full_path, dimension) if dimension.startswith("t_") else catalogs.client().image(full_path, dimension)
        if not datum:
            return None
        with IMGS_LOCK:
            while len(IMGS) >= 300:
                IMGS.pop(next(iter(IMGS)))
            IMGS[k] = datum
    return datum
