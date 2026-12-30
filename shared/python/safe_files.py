"""Ler e gravar arquivos sem deixar nada pela metade: um temporário, a troca de uma vez e a pasta firmada no cartão. Só biblioteca padrão."""
import filecmp
import json
import os
import shutil
import threading
import time
from datetime import datetime
import contextlib

_LOCKS = {}
_STORES = threading.Lock()


def lock(full_path):
    """Uma gravação de cada vez por arquivo; arquivos diferentes gravam juntos."""
    with _STORES:
        return _LOCKS.setdefault(os.path.abspath(full_path), threading.RLock())


def delete(full_path):
    with contextlib.suppress(OSError):
        os.remove(full_path)


def persist_folder(folder):
    """Grava no cartão a troca de nome feita na pasta: sem isso, faltar luz logo depois pode desfazer a troca."""
    try:
        fd = os.open(folder, os.O_RDONLY)
    except OSError:  # o Windows não abre uma pasta assim
        return
    try:
        os.fsync(fd)
    except OSError:  # nem todo sistema de arquivos deixa
        pass
    finally:
        os.close(fd)


def replace(tmp, full_path, times=40, waits=0.05):
    """O os.replace, de novo por até 2 s quando o arquivo está aberto em outro lugar: no Windows, trocar um arquivo que
    alguém está lendo dá «Acesso negado» (no Linux, a troca nunca espera)."""
    for i in range(times):
        try:
            os.replace(tmp, full_path)
            return
        except PermissionError:
            if i == times - 1:
                raise
            time.sleep(waits)


def read_json(full_path, times=40, waits=0.05):
    """O json de um arquivo, de novo por até 2 s quando ele está sendo trocado: no Windows, abrir o arquivo no instante
    da troca (o trocar de outra gravação) dá «Acesso negado», e quem lê acharia que ele sumiu."""
    for i in range(times):
        try:
            with open(full_path, encoding="utf-8") as f:
                return json.load(f)
        except PermissionError:
            if i == times - 1:
                raise
            time.sleep(waits)
    return None


def read_dict(full_path):
    """O objeto json de um arquivo, ou {} quando ele não existe, não abre ou não é um objeto."""
    try:
        with open(full_path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def write(full_path, content, mode=None):
    """conteudo: texto ou bytes. modo: 0o600 num arquivo com senha ou chave (nenhum outro programa do aparelho lê), desde o primeiro
    byte."""
    os.makedirs(os.path.dirname(full_path) or ".", exist_ok=True)
    tmp = f"{full_path}.{os.getpid()}.{threading.get_ident()}.tmp"
    with lock(full_path):
        try:
            with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), mode or 0o644), "wb") as f:
                if mode:  # antes de escrever: o conteúdo nunca fica à vista, nem num temporário que sobrou de outra vez
                    os.chmod(tmp, mode)
                f.write(content if isinstance(content, (bytes, bytearray)) else content.encode("utf-8"))
                f.flush()
                os.fsync(f.fileno())
            replace(tmp, full_path)
        except BaseException:
            delete(tmp)
            raise
    persist_folder(os.path.dirname(full_path) or ".")


def only_app_reads(full_path):
    with contextlib.suppress(OSError):
        os.chmod(full_path, 0o600)


def store_bad(full_path, why="não abriu", log=print, brand=".ruim-"):
    """A cópia de um arquivo que não abre, ao lado dele (<arquivo>.ruim-<data e hora>): uma por arquivo estragado, e nada a apaga. Devolve o
    nome dela, ou "" quando não deu para copiar."""
    folder, base = os.path.dirname(full_path), os.path.basename(full_path) + brand
    try:
        for n in os.listdir(folder or "."):  # reabrir o mesmo arquivo estragado não faz outra cópia
            if n.startswith(base) and filecmp.cmp(full_path, os.path.join(folder, n), shallow=False):
                return n
        name, k = f"{base}{datetime.now():%Y%m%d-%H%M%S}", 2
        while os.path.exists(os.path.join(folder, name)):  # duas no mesmo segundo
            name, k = f"{base}{datetime.now():%Y%m%d-%H%M%S}-{k}", k + 1
        shutil.copy2(full_path, os.path.join(folder, name + ".tmp"))
        os.replace(os.path.join(folder, name + ".tmp"), os.path.join(folder, name))
        log(f"Dados: o {os.path.basename(full_path)} {why}. A cópia dele ficou em {name}.")
        return name
    except OSError as e:
        log(f"Dados: o {os.path.basename(full_path)} {why}, e não consegui guardar a cópia ({e}).")
        return ""
