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

ERROS = (T.ErroTMDB, G.ErroIGDB, L.ErroLivros, SD.ErroSaidas)
CAPA_DE = {"jogo": "capa_igdb", "livro": "capa_ol"}  # onde cada tipo guarda a capa da fonte (os outros, capa_tmdb)
EM_DE = {"jogo": "igdb_em", "livro": "ol_em"}  # e quando os detalhes foram lidos (os outros, tmdb_em)


# ---------------------------------------------------------------- as capas

def caminho_capa(nome):
    return os.path.join(settings.CAPAS, nome)


def gravar_capa(t, dado):
    if not dado:
        return
    nome = t["id"] + (".png" if dado[:4] == b"\x89PNG" else ".jpg")
    safe_files.gravar(caminho_capa(nome), dado)
    if t.get("capa") and t["capa"] != nome:
        apagar_capa(t["capa"])
    t["capa"] = nome


def apagar_capa(nome):
    if nome and re.match(r"^t[0-9a-f]{8}\.(jpg|png)$", nome):
        with contextlib.suppress(OSError):
            os.remove(caminho_capa(nome))


IMGS = {}  # as capas da busca (o Adicionar), na memória: {tamanho+caminho: bytes}, até 300
IMGS_TRAVA = threading.Lock()  # a tela pede as capas ao mesmo tempo, e duas podem tirar a mais velha


def baixar_capa(tipo, capa):
    """Os bytes da capa de um título (a do TMDB num filme ou numa série, a do IGDB num jogo), ou None."""
    if not capa:
        return None
    if tipo == "livro":
        return catalogs.imagem_livro(capa, "ol_L") or (None if capa.startswith("gb-") else catalogs.imagem_livro(capa, "ol_M"))
    return catalogs.cliente_igdb().imagem(capa, "t_cover_big") if tipo == "jogo" else catalogs.cliente().imagem(capa, "w342")


def capa_da_busca(tamanho, caminho):
    k = tamanho + caminho
    with IMGS_TRAVA:
        dado = IMGS.get(k)
    if dado is None:
        if tamanho.startswith("ol_"):
            dado = catalogs.imagem_livro(caminho, tamanho)
        else:
            dado = catalogs.cliente_igdb().imagem(caminho, tamanho) if tamanho.startswith("t_") else catalogs.cliente().imagem(caminho, tamanho)
        if not dado:
            return None
        with IMGS_TRAVA:
            while len(IMGS) >= 300:
                IMGS.pop(next(iter(IMGS)))
            IMGS[k] = dado
    return dado
