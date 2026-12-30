"""A mudança de um app para o repositório novo. No Home Assistant, o app de outro repositório é outro app, com a pasta de dados vazia. O
antigo guardou uma cópia completa da pasta dele (os dados, as fotos, as chaves, as senhas e as contas ligadas) na pasta share; o novo a
recebe ao ligar, confere cada arquivo e só então apaga a cópia. Nada do que já estava no app novo se perde: vai para uma pasta ao lado.

share/<app>/mudanca/dados/…: os arquivos, como estavam na pasta de dados
share/<app>/mudanca/mudanca.json: o app, a versão, quando e, de cada arquivo, o tamanho e o sha256

O mesmo formato no shared/node/moved-app.js. O lado do app antigo, que já não existe, fica só nos testes (shared/tests/old_app.py)."""
import contextlib
import hashlib
import json
import os
import shutil
import threading
import urllib.request
from datetime import datetime

FOLDER = "mudanca"
STORES = "antes-da-mudanca"
SLACK = 200 * 1024 * 1024


class ChangeError(Exception):
    """A frase para a tela."""


def _copy(src, to):
    """Copia e devolve {tamanho, sha256}. Só este app lê a cópia."""
    os.makedirs(os.path.dirname(to), mode=0o700, exist_ok=True)
    h, size = hashlib.sha256(), 0
    with open(src, "rb") as f, os.fdopen(os.open(to, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600), "wb") as g:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
            size += len(chunk)
            g.write(chunk)
        g.flush()
        os.fsync(g.fileno())
    return {"tamanho": size, "sha256": h.hexdigest()}


def _fits(folder, dimension):
    free = shutil.disk_usage(folder).free
    if free < dimension + SLACK:
        raise ChangeError(f"Falta espaço no Home Assistant: a cópia precisa de {round((dimension + SLACK) / 1048576)} MB, e há {round(free / 1048576)} MB livres.")


def _right_name(n):
    parts = n.split("/")
    return bool(n) and "\\" not in n and "\0" not in n and ":" not in n and not any(p in ("", ".", "..") for p in parts)


def _on_bell(app, service, text=""):
    """O aviso no sino do Home Assistant: quem reinstalou não olha o Registro. Sem o Home Assistant, nada."""
    key = os.environ.get("SUPERVISOR_TOKEN")
    if not key:
        return

    def do_send():
        body = {"notification_id": f"mudanca-{app}", **({"title": "Os dados do módulo antigo não chegaram", "message": text} if text else {})}
        request = urllib.request.Request(f"http://supervisor/core/api/services/persistent_notification/{service}", json.dumps(body).encode(),
                                        {"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        with contextlib.suppress(OSError, ValueError):
            urllib.request.urlopen(request, timeout=15).close()
    threading.Thread(target=do_send, daemon=True).start()


def receive(data, share, app, log=print):
    """No app novo, antes de abrir os dados: recebe a cópia que o antigo deixou. Devolve a ficha dela, ou None. Nunca derruba o app: se algo não
    confere, a cópia fica onde está e o app abre com o que tem."""
    origin, arriving, checked = os.path.join(share, FOLDER), os.path.join(data, ".chegando"), os.path.join(data, ".conferida")
    try:
        if not os.path.isdir(checked):  # senão, faltou luz no meio da troca: segue dela
            if not os.path.isfile(os.path.join(origin, "mudanca.json")):
                return None
            with open(os.path.join(origin, "mudanca.json"), encoding="utf-8") as f:
                info_card = json.load(f)
            if info_card.get("app") != app:
                raise ChangeError(f"a cópia é do {info_card.get('app')}")
            shutil.rmtree(arriving, ignore_errors=True)
            _fits(data, sum(x["tamanho"] for x in info_card["arquivos"].values()))
            for n, x in info_card["arquivos"].items():
                if not _right_name(n):
                    raise ChangeError(f"nome de arquivo estranho: {n[:80]}")
                src = os.path.join(origin, "dados", *n.split("/"))
                if os.path.islink(src) or _copy(src, os.path.join(arriving, *n.split("/"))) != x:
                    raise ChangeError(f"o arquivo {n} não confere")
            with open(os.path.join(arriving, "mudanca-recebida.json"), "w", encoding="utf-8") as f:
                json.dump({"versao": info_card["versao"], "em": info_card["em"], "arquivos": len(info_card["arquivos"])}, f)
            os.rename(arriving, checked)
        stale_list = [n for n in os.listdir(data) if n not in ("options.json", ".conferida") and not n.startswith(STORES)]
        new_ones = os.listdir(checked)
        if stale_list and not os.path.exists(os.path.join(checked, ".trocando")):  # o que o app novo já tinha fica ao lado
            base = side = os.path.join(data, f"{STORES}-{datetime.now():%Y%m%d-%H%M%S}")
            k = 1
            while os.path.exists(side):  # a troca que recomeçou no mesmo segundo
                k += 1
                side = f"{base}-{k}"
            os.makedirs(side, mode=0o700)
            for n in stale_list:
                os.rename(os.path.join(data, n), os.path.join(side, n))
        open(os.path.join(checked, ".trocando"), "w").close()
        for n in new_ones:
            if n != ".trocando":
                os.rename(os.path.join(checked, n), os.path.join(data, n))
        shutil.rmtree(checked)
        with open(os.path.join(data, "mudanca-recebida.json"), encoding="utf-8") as f:
            received = json.load(f)
        shutil.rmtree(origin, ignore_errors=True)
        _on_bell(app, "dismiss")
        log(f"Mudança: {received['arquivos']} arquivos do módulo antigo ({received['versao']}) recebidos e conferidos. A cópia da pasta share foi apagada.")
        return received
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ChangeError) as e:
        shutil.rmtree(arriving, ignore_errors=True)
        log(f"Mudança: não recebi os dados do módulo antigo ({e}). A cópia continua em {origin}.")
        _on_bell(app, "create", f"Não recebi os dados do módulo antigo ({app}): {e}. **Nada se perdeu**: a cópia continua guardada. Resolva isso e reinicie o módulo, que ele tenta de novo. "
                                "Até lá, não desinstale o módulo antigo.")
        return None
