"""As respostas do SerpApi, pagas, guardadas por meio dia: cada uma no seu arquivo, para uma consulta não ler nem gravar as outras."""
import contextlib
import hashlib
import os
import shutil
import time

from data import files as data_files
import settings

ANSWERS = os.path.join(settings.DATA, "serpapi")
KEPT_FOR = 12 * 3600
MOST = 300
ACCOUNT = "_conta"  # a cota do mês, que ficou no arquivo de antes


def _file(key):
    return os.path.join(ANSWERS, hashlib.sha256(key.encode()).hexdigest()[:24] + ".json")


def read(key):
    """O que o SerpApi respondeu a esta consulta há menos de meio dia, ou None."""
    kept = data_files.read_json(_file(key), None)
    return kept.get("dados") or {} if isinstance(kept, dict) and time.time() - float(kept.get("em") or 0) < KEPT_FOR else None


def store(key, answer, when=None):
    os.makedirs(ANSWERS, exist_ok=True)
    when = int(when or time.time())
    data_files.write_json(_file(key), {"em": when, "consulta": key, "dados": answer})
    with contextlib.suppress(OSError):
        os.utime(_file(key), (when, when))  # a ordem de quem sai é a do dia da resposta
    cleans()


def cleans():
    """Saem as respostas que já não valem e, com muitas, as mais antigas."""
    with contextlib.suppress(OSError):
        rows = sorted(((f.stat().st_mtime, f.path) for f in os.scandir(ANSWERS)), reverse=True)
        for n, (when, path) in enumerate(rows):
            if n >= MOST or time.time() - when >= KEPT_FOR:
                with contextlib.suppress(OSError):
                    os.remove(path)


def split(path):
    """O arquivo de antes tinha a conta do mês e todas as respostas, até uns 17 MB, lido e gravado inteiro em cada consulta. Fica só a conta."""
    old = data_files.read_json(path, {}) or {}
    if not isinstance(old, dict) or set(old) <= {ACCOUNT}:
        return
    for key, kept in old.items():
        if key != ACCOUNT and isinstance(kept, dict) and time.time() - float(kept.get("em") or 0) < KEPT_FOR:
            store(key, kept.get("dados") or {}, kept["em"])
    data_files.write_json(path, {ACCOUNT: old[ACCOUNT]} if ACCOUNT in old else {})


def clear():
    shutil.rmtree(ANSWERS, ignore_errors=True)
