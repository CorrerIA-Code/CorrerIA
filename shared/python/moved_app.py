"""A mudança de um app para o repositório novo. No Home Assistant, o app de outro repositório é outro app, com a pasta de dados vazia. O
antigo guarda uma cópia completa da pasta dele (os dados, as fotos, as chaves, as senhas e as contas ligadas) na pasta share; o novo a
recebe ao ligar, confere cada arquivo e só então apaga a cópia. Nada do que já estava no app novo se perde: vai para uma pasta ao lado.

share/<app>/mudanca/dados/…: os arquivos, como estavam na pasta de dados
share/<app>/mudanca/mudanca.json: o app, a versão, quando e, de cada arquivo, o tamanho e o sha256

O mesmo formato no shared/node/moved-app.js."""
import contextlib
import hashlib
import json
import os
import shutil
import sqlite3
import threading
import urllib.request
from datetime import datetime

PASTA = "mudanca"
FORA = {"options.json", "mudanca-recebida.json"}  # o options.json é do Home Assistant: cada instalação tem o seu
PONTAS = ("-wal", "-shm", "-journal", ".tmp", ".parte")
GUARDA = "antes-da-mudanca"
FOLGA = 200 * 1024 * 1024


class ErroMudanca(Exception):
    """A frase para a tela."""


def _arquivos(raiz):
    """Os arquivos da pasta de dados que vão, pelo caminho com barras. Nada de atalho (o Chrome virtual cria uns): poderia levar para fora dela."""
    for pasta, pastas, nomes in os.walk(raiz):
        rel = os.path.relpath(pasta, raiz).replace(os.sep, "/")
        pastas[:] = sorted(p for p in pastas if not os.path.islink(os.path.join(pasta, p)) and not (rel == "." and (p.startswith(GUARDA) or p.startswith("."))))
        for n in sorted(nomes):
            c = os.path.join(pasta, n)
            if os.path.islink(c) or not os.path.isfile(c) or n.endswith(PONTAS) or (rel == "." and n in FORA):
                continue
            yield n if rel == "." else f"{rel}/{n}"


def _copiar(de, para):
    """Copia e devolve {tamanho, sha256}. Só este app lê a cópia."""
    os.makedirs(os.path.dirname(para), mode=0o700, exist_ok=True)
    h, tam = hashlib.sha256(), 0
    with open(de, "rb") as f, os.fdopen(os.open(para, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600), "wb") as g:
        while pedaco := f.read(1024 * 1024):
            h.update(pedaco)
            tam += len(pedaco)
            g.write(pedaco)
        g.flush()
        os.fsync(g.fileno())
    return {"tamanho": tam, "sha256": h.hexdigest()}


def _banco(caminho):
    with open(caminho, "rb") as f:
        return f.read(16) == b"SQLite format 3\0"


def _copiar_banco(de, para):
    """O banco em uso: a cópia do próprio SQLite, inteira mesmo com alguém gravando."""
    meio = para + ".parte"
    os.makedirs(os.path.dirname(para), mode=0o700, exist_ok=True)
    try:
        with contextlib.closing(sqlite3.connect(de, timeout=30)) as a, contextlib.closing(sqlite3.connect(meio)) as b:
            a.backup(b)
            b.execute("PRAGMA journal_mode=DELETE")
        return _copiar(meio, para)
    finally:
        with contextlib.suppress(OSError):
            os.remove(meio)


def _cabe(pasta, tamanho):
    livre = shutil.disk_usage(pasta).free
    if livre < tamanho + FOLGA:
        raise ErroMudanca(f"Falta espaço no Home Assistant: a cópia precisa de {round((tamanho + FOLGA) / 1048576)} MB, e há {round(livre / 1048576)} MB livres.")


def preparar(dados, share, app, versao):
    """No app antigo: guarda a cópia completa na pasta share. Devolve {arquivos, tamanho}. ErroMudanca: a frase para a tela."""
    try:
        os.makedirs(share, exist_ok=True)
    except OSError as e:
        raise ErroMudanca(f"Não consegui abrir a pasta share do Home Assistant ({e}).") from e
    nomes = list(_arquivos(dados))
    if not nomes:
        raise ErroMudanca("Este módulo ainda não tem dados para levar.")
    _cabe(share, sum(os.path.getsize(os.path.join(dados, *n.split("/"))) for n in nomes))
    parte, pronta = os.path.join(share, PASTA + ".parte"), os.path.join(share, PASTA)
    shutil.rmtree(parte, ignore_errors=True)
    try:
        os.makedirs(parte, mode=0o700)
        fichas = {}
        for n in nomes:
            de, para = os.path.join(dados, *n.split("/")), os.path.join(parte, "dados", *n.split("/"))
            try:
                fichas[n] = _copiar_banco(de, para) if _banco(de) else _copiar(de, para)
            except FileNotFoundError:  # saiu no meio (uma cópia antiga apagada na hora)
                continue
        ficha = {"app": app, "versao": versao, "em": datetime.now().astimezone().isoformat(timespec="seconds"), "arquivos": fichas}
        with os.fdopen(os.open(os.path.join(parte, "mudanca.json"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            json.dump(ficha, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        shutil.rmtree(pronta, ignore_errors=True)
        os.rename(parte, pronta)
    except (OSError, sqlite3.Error) as e:
        shutil.rmtree(parte, ignore_errors=True)
        raise ErroMudanca(f"Não consegui guardar a cópia ({e}). Nada mudou neste módulo.") from e
    return {"arquivos": len(fichas), "tamanho": sum(x["tamanho"] for x in fichas.values())}


def desistir(share):
    """Apaga a cópia guardada na pasta share, também a que ficou pela metade: ela tem as chaves e as senhas."""
    for n in (PASTA, PASTA + ".parte"):
        shutil.rmtree(os.path.join(share, n), ignore_errors=True)


def guardada(share):
    """A cópia que espera o app novo: {versao, em, arquivos, tamanho}, ou None."""
    try:
        with open(os.path.join(share, PASTA, "mudanca.json"), encoding="utf-8") as f:
            d = json.load(f)
        return {"versao": d["versao"], "em": d["em"], "arquivos": len(d["arquivos"]), "tamanho": sum(x["tamanho"] for x in d["arquivos"].values())}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _nome_certo(n):
    partes = n.split("/")
    return bool(n) and "\\" not in n and "\0" not in n and ":" not in n and not any(p in ("", ".", "..") for p in partes)


def _no_sino(app, servico, texto=""):
    """O aviso no sino do Home Assistant: quem reinstalou não olha o Registro. Sem o Home Assistant, nada."""
    chave = os.environ.get("SUPERVISOR_TOKEN")
    if not chave:
        return

    def mandar():
        corpo = {"notification_id": f"mudanca-{app}", **({"title": "Os dados do módulo antigo não chegaram", "message": texto} if texto else {})}
        pedido = urllib.request.Request(f"http://supervisor/core/api/services/persistent_notification/{servico}", json.dumps(corpo).encode(),
                                        {"Authorization": f"Bearer {chave}", "Content-Type": "application/json"})
        with contextlib.suppress(OSError, ValueError):
            urllib.request.urlopen(pedido, timeout=15).close()
    threading.Thread(target=mandar, daemon=True).start()


def receber(dados, share, app, log=print):
    """No app novo, antes de abrir os dados: recebe a cópia que o antigo deixou. Devolve a ficha dela, ou None. Nunca derruba o app: se algo não
    confere, a cópia fica onde está e o app abre com o que tem."""
    origem, chegando, conferida = os.path.join(share, PASTA), os.path.join(dados, ".chegando"), os.path.join(dados, ".conferida")
    try:
        if not os.path.isdir(conferida):  # senão, faltou luz no meio da troca: segue dela
            if not os.path.isfile(os.path.join(origem, "mudanca.json")):
                return None
            with open(os.path.join(origem, "mudanca.json"), encoding="utf-8") as f:
                ficha = json.load(f)
            if ficha.get("app") != app:
                raise ErroMudanca(f"a cópia é do {ficha.get('app')}")
            shutil.rmtree(chegando, ignore_errors=True)
            _cabe(dados, sum(x["tamanho"] for x in ficha["arquivos"].values()))
            for n, x in ficha["arquivos"].items():
                if not _nome_certo(n):
                    raise ErroMudanca(f"nome de arquivo estranho: {n[:80]}")
                de = os.path.join(origem, "dados", *n.split("/"))
                if os.path.islink(de) or _copiar(de, os.path.join(chegando, *n.split("/"))) != x:
                    raise ErroMudanca(f"o arquivo {n} não confere")
            with open(os.path.join(chegando, "mudanca-recebida.json"), "w", encoding="utf-8") as f:
                json.dump({"versao": ficha["versao"], "em": ficha["em"], "arquivos": len(ficha["arquivos"])}, f)
            os.rename(chegando, conferida)
        velhos = [n for n in os.listdir(dados) if n not in ("options.json", ".conferida") and not n.startswith(GUARDA)]
        novos = os.listdir(conferida)
        if velhos and not os.path.exists(os.path.join(conferida, ".trocando")):  # o que o app novo já tinha fica ao lado
            base = lado = os.path.join(dados, f"{GUARDA}-{datetime.now():%Y%m%d-%H%M%S}")
            k = 1
            while os.path.exists(lado):  # a troca que recomeçou no mesmo segundo
                k += 1
                lado = f"{base}-{k}"
            os.makedirs(lado, mode=0o700)
            for n in velhos:
                os.rename(os.path.join(dados, n), os.path.join(lado, n))
        open(os.path.join(conferida, ".trocando"), "w").close()
        for n in novos:
            if n != ".trocando":
                os.rename(os.path.join(conferida, n), os.path.join(dados, n))
        shutil.rmtree(conferida)
        with open(os.path.join(dados, "mudanca-recebida.json"), encoding="utf-8") as f:
            recebida = json.load(f)
        shutil.rmtree(origem, ignore_errors=True)
        _no_sino(app, "dismiss")
        log(f"Mudança: {recebida['arquivos']} arquivos do módulo antigo ({recebida['versao']}) recebidos e conferidos. A cópia da pasta share foi apagada.")
        return recebida
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ErroMudanca) as e:
        shutil.rmtree(chegando, ignore_errors=True)
        log(f"Mudança: não recebi os dados do módulo antigo ({e}). A cópia continua em {origem}.")
        _no_sino(app, "create", f"Não recebi os dados do módulo antigo ({app}): {e}. **Nada se perdeu**: a cópia continua guardada. Resolva isso e reinicie o módulo, que ele tenta de novo. "
                                "Até lá, não desinstale o módulo antigo.")
        return None
