"""Ler e gravar arquivos sem deixar nada pela metade: um temporário, a troca de uma vez e a pasta firmada no cartão. Só biblioteca padrão."""
import filecmp
import json
import os
import shutil
import threading
import time
from datetime import datetime
import contextlib

_TRAVAS = {}
_GUARDA = threading.Lock()


def trava(caminho):
    """Uma gravação de cada vez por arquivo; arquivos diferentes gravam juntos."""
    with _GUARDA:
        return _TRAVAS.setdefault(os.path.abspath(caminho), threading.RLock())


def apagar(caminho):
    with contextlib.suppress(OSError):
        os.remove(caminho)


def firmar_pasta(pasta):
    """Grava no cartão a troca de nome feita na pasta: sem isso, faltar luz logo depois pode desfazer a troca."""
    try:
        fd = os.open(pasta, os.O_RDONLY)
    except OSError:  # o Windows não abre uma pasta assim
        return
    try:
        os.fsync(fd)
    except OSError:  # nem todo sistema de arquivos deixa
        pass
    finally:
        os.close(fd)


def trocar(tmp, caminho, vezes=40, espera=0.05):
    """O os.replace, de novo por até 2 s quando o arquivo está aberto em outro lugar: no Windows, trocar um arquivo que
    alguém está lendo dá «Acesso negado» (no Linux, a troca nunca espera)."""
    for i in range(vezes):
        try:
            os.replace(tmp, caminho)
            return
        except PermissionError:
            if i == vezes - 1:
                raise
            time.sleep(espera)


def ler_json(caminho, vezes=40, espera=0.05):
    """O json de um arquivo, de novo por até 2 s quando ele está sendo trocado: no Windows, abrir o arquivo no instante
    da troca (o trocar de outra gravação) dá «Acesso negado», e quem lê acharia que ele sumiu."""
    for i in range(vezes):
        try:
            with open(caminho, encoding="utf-8") as f:
                return json.load(f)
        except PermissionError:
            if i == vezes - 1:
                raise
            time.sleep(espera)
    return None


def gravar(caminho, conteudo, modo=None):
    """conteudo: texto ou bytes. modo: 0o600 num arquivo com senha ou chave (nenhum outro programa do aparelho lê), desde o primeiro
    byte."""
    os.makedirs(os.path.dirname(caminho) or ".", exist_ok=True)
    tmp = f"{caminho}.{os.getpid()}.{threading.get_ident()}.tmp"
    with trava(caminho):
        try:
            with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), modo or 0o644), "wb") as f:
                if modo:  # antes de escrever: o conteúdo nunca fica à vista, nem num temporário que sobrou de outra vez
                    os.chmod(tmp, modo)
                f.write(conteudo if isinstance(conteudo, (bytes, bytearray)) else conteudo.encode("utf-8"))
                f.flush()
                os.fsync(f.fileno())
            trocar(tmp, caminho)
        except BaseException:
            apagar(tmp)
            raise
    firmar_pasta(os.path.dirname(caminho) or ".")


def so_o_app_le(caminho):
    with contextlib.suppress(OSError):
        os.chmod(caminho, 0o600)


def guardar_ruim(caminho, porque="não abriu", log=print, marca=".ruim-"):
    """A cópia de um arquivo que não abre, ao lado dele (<arquivo>.ruim-<data e hora>): uma por arquivo estragado, e nada a apaga. Devolve o
    nome dela, ou "" quando não deu para copiar."""
    pasta, base = os.path.dirname(caminho), os.path.basename(caminho) + marca
    try:
        for n in os.listdir(pasta or "."):  # reabrir o mesmo arquivo estragado não faz outra cópia
            if n.startswith(base) and filecmp.cmp(caminho, os.path.join(pasta, n), shallow=False):
                return n
        nome, k = f"{base}{datetime.now():%Y%m%d-%H%M%S}", 2
        while os.path.exists(os.path.join(pasta, nome)):  # duas no mesmo segundo
            nome, k = f"{base}{datetime.now():%Y%m%d-%H%M%S}-{k}", k + 1
        shutil.copy2(caminho, os.path.join(pasta, nome + ".tmp"))
        os.replace(os.path.join(pasta, nome + ".tmp"), os.path.join(pasta, nome))
        log(f"Dados: o {os.path.basename(caminho)} {porque}. A cópia dele ficou em {nome}.")
        return nome
    except OSError as e:
        log(f"Dados: o {os.path.basename(caminho)} {porque}, e não consegui guardar a cópia ({e}).")
        return ""
