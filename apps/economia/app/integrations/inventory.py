"""Os consumíveis e as fotos do InventarIA."""
import json
import os
import re
import threading
import time
import urllib.request
from typing import NamedTuple
from datetime import datetime, timedelta

from services import purchase_photos
from data import config, files as data_files
from helpers import dates, text_economia as text
from integrations import cronologia, web
from services import restock, spending, tastes
import settings
import contextlib
from shared import safe_files
from shared.text_sizes import NAME

INVENTARIA_NAO_COMPARTILHA = "O InventarIA não está nesta casa."


# ---------- Reposição: o que os outros apps da casa têm para comprar de novo ----------
_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # os outros apps ficam dentro do Home Assistant


def _integration_of(app):
    j = data_files.read_json(os.path.join(settings.SHARE_HOME, app, "integracao.json"))
    return j if isinstance(j, dict) else None


# a tela de outro módulo no navegador: dentro do Home Assistant ou no site próprio, sempre um caminho da mesma origem
SCREEN = re.compile(r"/[A-Za-z0-9_-][A-Za-z0-9_/.-]{0,159}")


def module_screens():
    """{módulo: o endereço da tela dele no navegador}, para a janela de cadastro dele abrir num quadro aqui."""
    found = {app: str((_integration_of(app) or {}).get("tela") or "") for app in ("cronologia", "gerencia")}
    return {app: screen for app, screen in found.items() if SCREEN.fullmatch(screen) and ".." not in screen}


class Reply(NamedTuple):
    code: int  # 200; 400, 404 ou 409, o não dele; 0, sem resposta
    data: object = None
    may_have_arrived: bool = False  # sem resposta, e ele pode ter recebido


def ask_module(app, route, body=None, timeout=6, limit=200_000, read=None):
    """Pergunta ao InventarIA ou ao GerencIA em /api/integracao/<route>, pelo endereço dele e, de reserva, pelo ip, com a chave do integracao.json.
    read(get, route): quem lê de outro jeito que um JSON; o ValueError dela diz que aquilo não serve, e vale o outro endereço."""
    j, arrived = _integration_of(app) or {}, False
    for base in (j.get("url"), j.get("ip_url")) if j.get("chave") else ():
        if not re.match(r"https?://[^\s/]+", str(base or "")):
            continue

        def get(path, base=base):
            sends = {"data": json.dumps(body).encode("utf-8"), "method": "POST"} if body is not None else {}
            req = urllib.request.Request(f"{str(base).rstrip('/')}/api/integracao/{path}", **sends, headers={
                "Authorization": "Bearer " + str(j["chave"]), "X-App": "EconomIA", "Accept": "application/json, image/jpeg", **({"Content-Type": "application/json"} if sends else {})})
            with _NO_PROXY.open(req, timeout=timeout) as r:
                return web._read_it(r, limit)
        try:
            return Reply(200, (read or _read_json)(get, route))
        except urllib.error.HTTPError as e:
            if e.code in (400, 404, 409):
                return Reply(e.code, _refusal(e))
            e.close()
        except (OSError, ValueError) as e:
            arrived = arrived or not isinstance(e, urllib.error.URLError)  # URLError: o pedido nem saiu daqui
    return Reply(0, None, arrived)


def _read_json(get, route):
    return json.loads(get(route).decode("utf-8") or "null")


def _refusal(e):
    try:
        return json.loads(web._read_it(e, 10_000).decode("utf-8") or "null")
    except (OSError, ValueError):
        return None
    finally:
        e.close()


# Com o InventarIA fechado (uma atualização, o Home Assistant subindo), vale o que ele disse por último. A compra e o Desfazer dessa hora
# esperam na INV_QUEUE e vão, na ordem, quando ele voltar: sem isso, ele seguiria dizendo que acabou o que a casa comprou
INV_READ, INV_QUEUE = os.path.join(settings.DATA, "inventario-lido.json"), os.path.join(settings.DATA, "inventario-fila.json")
# Os avisos da página já atendidos, com o que ela ouviu: {k: a resposta}. Sem conexão, a página guarda o aviso e o manda depois (send_inv); o que
# chegou e ficou sem resposta vem de novo, com o mesmo k, e não vai duas vezes ao InventarIA
INV_DONE, INV_DONE_MAX = os.path.join(settings.DATA, "inventario-feitos.json"), 200
INV_DAYS, INV_QUEUE_MAX, INV_PAUSE = 7, 100, 20  # os dias que valem o lido e a fila; os segundos sem insistir depois de um silêncio
INV_OUTSIDE = "O InventarIA não respondeu."
INV_AFTER = "O InventarIA não respondeu: a compra fica guardada e vai para lá depois."
_INV_LOCK = threading.Lock()  # a fila; nunca dentro da cfg_lock
_INV_MUTE = {"t": None}
_INV_MEM = {"m": None, "lido": None}


def _inv_is_valid(day):
    return str(day or "") >= (datetime.strptime(dates.today_br(), "%Y-%m-%d") - timedelta(days=INV_DAYS)).date().isoformat()


def _inv_time():
    """A hora e o tamanho do arquivo: duas gravações no mesmo instante têm a mesma hora."""
    st = os.stat(INV_READ)
    return st.st_mtime_ns, st.st_size


def _inv_read():
    """A última resposta do InventarIA, sem perguntar de novo; None sem ela ou passados INV_DAYS dias."""
    try:
        m = _inv_time()
    except OSError:
        _INV_MEM.update(m=None, lido=None)
        return None
    if _INV_MEM["m"] != m:
        d = data_files.read_json(INV_READ, None)
        _INV_MEM.update(m=m, lido=d if isinstance(d, dict) and isinstance(d.get("lido"), dict) and isinstance(d["lido"].get("itens"), list) else None)
    d = _INV_MEM["lido"]
    return d["lido"] if d and _inv_is_valid(d.get("dia")) else None


def consumiveis_inventaria():
    """Os consumíveis do InventarIA: {itens, aviso, gostos?}. Sem resposta, os da última vez, com o aviso; com ele de volta, primeiro vai o que
    esperava por ele."""
    d = _consumables_from_there()
    if d["aviso"] == INV_OUTSIDE:
        before = _inv_read() if _integration_of("inventario") is not None else None
        return dict(before, aviso=INV_OUTSIDE) if before else d
    if _inv_queue():
        with _INV_LOCK:
            was_left = _inv_send_queue()
        if not was_left:
            d = _consumables_from_there()  # o Dura até já com a compra que esperava
            if d["aviso"] == INV_OUTSIDE:
                return dict(_inv_read() or d, aviso=INV_OUTSIDE)
    if _inv_read() != d or _INV_MEM["lido"]["dia"] != dates.today_br():
        _inv_store(d)
    return d


def _inv_forget():
    """Desligado em Opções › Reposição, nada do InventarIA vale aqui, nem o que esperava por ele."""
    for file in (INV_READ, INV_QUEUE, INV_DONE):
        with contextlib.suppress(OSError):
            os.remove(file)


def _inv_store(read_data):
    d = {"dia": dates.today_br(), "lido": read_data}
    try:
        data_files.write_json(INV_READ, d)
        _INV_MEM.update(m=_inv_time(), lido=d)
    except OSError as e:
        settings.log(f"o que o InventarIA disse não ficou guardado: {e}")


def _inv_note_down(body, until=None):
    """A compra ou o Desfazer no que está guardado, até a próxima leitura: ate, o Dura até que ele disse; sem ele (a compra que
    espera), a conta daqui. Devolve o Dura até de antes e o de agora."""
    read_data = _inv_read() or {"itens": []}
    c = next((c for c in read_data["itens"] if text.norm(c["nome"]) == text.norm(body["nome"])), None)
    if c is None:
        return "", until or ""
    before, days = c.get("dura_ate") or "", body.get("dias") or c.get("dias")
    if until is None:
        until = (datetime.strptime(body["em"], "%Y-%m-%d") + timedelta(days=days)).date().isoformat() if days else before
    new_item = dict({k: v for k, v in c.items() if k != "dura_ate"}, **({"dias": days} if days else {}), **({"dura_ate": until} if until else {}))
    if new_item != c:
        _inv_store(dict(read_data, itens=[new_item if x is c else x for x in read_data["itens"]]))
    return before, until


def read_parts(get, what):
    """O /api/integracao/<what> do InventarIA, inteiro: a resposta diz o `total`, e o resto vem com ?de=. O InventarIA de antes manda uma parte só."""
    out, src = None, 0
    while True:
        d = _read_json(get, what + (f"?de={src}" if src else ""))
        part = d.get(what) if isinstance(d, dict) else None
        if out is None:
            out = d
        elif isinstance(part, list):
            out[what] += part
        if not isinstance(part, list) or not part or not isinstance(d.get("total"), int) or len(out[what]) >= d["total"]:
            return out
        src = len(out[what])


def _whole_consumables(get, route):
    d = read_parts(get, route)
    if not isinstance(d, dict) or not isinstance(d.get("consumiveis"), list):
        raise ValueError("sem os consumíveis")
    return d


def _consumables_from_there():
    """GET /api/integracao/consumiveis do InventarIA, com a chave do integracao.json dele."""
    code, d, _ = ask_module("inventario", "consumiveis", limit=8_000_000, read=_whole_consumables)
    if code != 200:
        return {"itens": [], "aviso": "Atualize o InventarIA (1.81.0 ou mais novo)." if code == 404 else INV_OUTSIDE}
    _INV_MUTE["t"] = None  # Respondeu: a próxima compra vai na hora, sem esperar a INV_PAUSE
    if d.get("ligado") is False:
        return {"itens": [], "aviso": "Ligue Usar consumíveis no InventarIA."}
    def days(c):  # A duração estimada do InventarIA (em dias; sem ela, 0), para o A cada
        v = c.get("duracao_dias")
        return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v <= 3650 else 0
    def other_items(c):
        return [n for n in (" ".join(str(x).split())[:NAME] for x in (c["tambem"] if isinstance(c.get("tambem"), list) else [])) if n]
    items = [{"nome": " ".join(str(c.get("nome") or "").split())[:NAME], "detalhe": " ".join(str(c.get("categoria") or "").split())[:NAME],
              **({"dias": days(c)} if days(c) else {}),
              # A data de vencimento do consumível (dura_ate <= hoje = Acabou no InventarIA), para o Roteiro › Acabando
              **({"dura_ate": c["dura_ate"]} if isinstance(c.get("dura_ate"), str) and dates.data_ok(c["dura_ate"]) else {}),
              # Os outros nomes dele no InventarIA: o de antes de mudar e o dos juntados
              **({"tambem": other_items(c)} if other_items(c) else {}),
              # O InventarIA diz `foto: true`; a página pede a miniatura por /api/reposicao/foto?id=
              **({"foto": c["id"]} if c.get("foto") is True and RESTOCK_PHOTO_ID.fullmatch(str(c.get("id") or "")) else {}),
              # O id, para o toque no Acabando no InventarIA abrir a ficha dele lá (/app/<slug>/i/<id>, o painel_inventaria)
              **({"id": c["id"]} if RESTOCK_PHOTO_ID.fullmatch(str(c.get("id") or "")) else {})}
             for c in d["consumiveis"] if isinstance(c, dict) and str(c.get("nome") or "").strip()]
    return {"itens": items, "aviso": "", "gostos": tastes._clean_tastes(d)}


def inventaria_comprado(name, days=None, at="", k=""):
    """O Comprei hoje de um item que é um consumível do InventarIA: lá, o Dura até volta a contar de hoje e, se a pessoa disse por quanto
    tempo vai ter, a Duração estimada muda. Só com a chave de Opções › Reposição ligada. Devolve {ok, dura_ate?, aviso?}. Com ele
    fechado, espera na fila. em: o dia da compra, no aviso da página que chega depois; k: o nome do aviso dela (INV_DONE)."""
    body = {"nome": " ".join(str(name or "").split())[:NAME]}
    if days is not None:
        body["dias"] = days
    return _inventaria_compra("comprado", body, at, k)


def inventaria_desfazer(name, lasts_until, at="", k=""):
    """A compra desfeita no mesmo dia (o Desfazer da tela ou o item reaberto na lista do Home Assistant): POST
    /api/integracao/consumiveis/desfazer {nome, dura_ate}, o Dura até de antes da compra (vazio, se não tinha). Um InventarIA sem essa
    rota responde 404, e lá o Dura até segue contando de hoje."""
    return _inventaria_compra("desfazer", {"nome": name, "dura_ate": lasts_until}, at, k)


def _page_notice(datum):
    """O dia da compra (em) e o nome do aviso (k) que a página manda; vazios numa página de antes."""
    k = datum.get("k")
    return dates.data_ok(datum.get("em")) or "", k if isinstance(k, str) and re.fullmatch(r"[a-z0-9]{8,40}", k) else ""


def _inv_queue():
    """O que espera o InventarIA voltar: [{acao, corpo: {nome, em, …}, antes, saiu?}], na ordem. saiu: foi, e a resposta não veio: o InventarIA pode
    ter recebido."""
    return [x for x in data_files.read_json(INV_QUEUE, []) or [] if isinstance(x, dict) and x.get("acao") in ("comprado", "desfazer")
            and isinstance(x.get("corpo"), dict) and x["corpo"].get("nome") and _inv_is_valid(x["corpo"].get("em"))]


def _is_inv_silent():
    return _INV_MUTE["t"] is not None and time.monotonic() - _INV_MUTE["t"] < INV_PAUSE


def _inv_send_queue():
    """Com a _INV_LOCK: manda o que espera até o InventarIA não responder. Devolve o que sobrou."""
    queue = _inv_queue()
    while queue:
        r = _inventaria_pede(queue[0]["acao"], queue[0]["corpo"])
        if r["aviso"] and (not r.get("saiu") or queue[0].get("saiu")):
            break
        queue = [dict(queue[0], saiu=True), *queue[1:]] if r["aviso"] else queue[1:]
        data_files.write_json(INV_QUEUE, queue)
        if r["aviso"]:
            break
    return queue


def _inventaria_compra(action, body, at="", k=""):
    if not restock.restock_enabled(config.load_config(), "inventario") or _integration_of("inventario") is None:
        return {"ok": False, "aviso": ""}
    body = dict(body, em=min(at or dates.today_br(), dates.today_br()))  # o relógio adiantado do aparelho não põe a compra no futuro
    restock._STORED_CONS["itens"] = None  # o agora pergunta de novo
    try:
        with _INV_LOCK:
            done = (data_files.read_json(INV_DONE, {}) or {}) if k else {}
            if k in done:
                return done[k]
            r = _inventaria_vai(action, body)
            if k:
                data_files.write_json(INV_DONE, {**dict([*done.items()][1 - INV_DONE_MAX:]), k: r})
            return r
    except OSError as e:
        settings.log(f"a compra não ficou guardada para o InventarIA: {e}")
        return {"ok": False, "aviso": INV_OUTSIDE}


def _inventaria_vai(action, body):
    """Com a _INV_LOCK: vai agora ou, com o InventarIA sem responder, fica na fila."""
    queue = _inv_queue()
    if action == "desfazer":
        its = [n for n, x in enumerate(queue) if (x["acao"], text.norm(x["corpo"]["nome"]), x["corpo"]["em"]) == ("comprado", text.norm(body["nome"]), body["em"])]
        if its:  # a compra nem chegou lá: sai ela, com a duração dita depois; outra anterior do mesmo dia fica
            ini = max((n for n in its if queue[n].get("antes") == body["dura_ate"]), default=its[0])
            # A que talvez chegou (o InventarIA parou de responder no meio) leva o Desfazer atrás, que só vale com ela lá
            maybe = [{"acao": action, "corpo": dict(body, se_chegou=True)}] if any(queue[n].get("saiu") for n in its if n >= ini) else []
            data_files.write_json(INV_QUEUE, [x for n, x in enumerate(queue) if n not in its or n < ini] + maybe)
            _inv_note_down(body, body["dura_ate"])
            return {"ok": True, "dura_ate": body["dura_ate"], "aviso": ""}
    if queue and not _is_inv_silent():
        queue = _inv_send_queue()
    r = _inventaria_pede(action, body) if not queue and not _is_inv_silent() else {"ok": False, "aviso": INV_OUTSIDE}
    if r["ok"]:
        _inv_note_down(body, r["dura_ate"])
    elif r["aviso"]:
        before, until = _inv_note_down(body, body.get("dura_ate"))
        data_files.write_json(INV_QUEUE, ([*queue, {"acao": action, "corpo": body, "antes": before, **({"saiu": True} if r.get("saiu") else {})}])[-INV_QUEUE_MAX:])
        r = {"ok": False, "dura_ate": until, "aviso": INV_AFTER}
    return r


def _inventaria_pede(action, body):
    """POST /api/integracao/consumiveis/<acao>: {ok, dura_ate?, aviso, saiu?}; o aviso só vem quando ele não respondeu, e o saiu, quando
     ele pode ter recebido. Vai o em, o dia da compra, na que chega noutro dia: o InventarIA conta dele."""
    body = {k: v for k, v in body.items() if k != "em" or v != dates.today_br()}
    code, d, arrived = ask_module("inventario", f"consumiveis/{action}", body, limit=100_000)
    if not code:
        _INV_MUTE["t"] = time.monotonic()
        return {"ok": False, "aviso": INV_OUTSIDE, **({"saiu": True} if arrived else {})}
    if code != 200 or (isinstance(d, dict) and d.get("ok") is False):  # não é um consumível de lá, o InventarIA é de uma versão de antes, ou o desfazer sem nada para devolver
        return {"ok": False, "aviso": ""}
    until = d.get("dura_ate") if isinstance(d, dict) else ""
    return {"ok": True, "dura_ate": until if isinstance(until, str) and dates.data_ok(until) else "", "aviso": ""}


# A miniatura da capa de um consumível do InventarIA (`foto: true` na lista e GET /api/integracao/consumiveis/<id>/foto, com a chave). O
# EconomIA pede, guarda em /data/fotos-rep/<id>.jpg por um dia e mostra pela rota dele: o navegador nunca fala com o InventarIA. Sem
# resposta, a guardada (mesmo velha); o 404 (a foto saiu) apaga a guardada.
RESTOCK_PHOTOS = os.path.join(settings.DATA, "fotos-rep")
RESTOCK_PHOTO_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
RESTOCK_PHOTO_HOURS, RESTOCK_PHOTO_DAYS_OUT, RESTOCK_PHOTO_MAX = 24, 30, 600_000


def _photo(get, route):
    d = get(route)
    if d[:2] != b"\xff\xd8" or len(d) > RESTOCK_PHOTO_MAX:
        raise ValueError("não é a foto")
    return d


def foto_inventaria(iid):
    """Os bytes JPEG da miniatura do consumível `iid` do InventarIA, ou None."""
    if not RESTOCK_PHOTO_ID.fullmatch(str(iid or "")):
        return None
    file = os.path.join(RESTOCK_PHOTOS, iid + ".jpg")
    try:
        with open(file, "rb") as f:
            stored, age = f.read(), time.time() - os.path.getmtime(file)
    except OSError:
        stored, age = None, None
    if stored and age < RESTOCK_PHOTO_HOURS * 3600:
        return stored
    code, d, _ = ask_module("inventario", f"consumiveis/{iid}/foto", limit=RESTOCK_PHOTO_MAX + 1, read=_photo)
    if code == 404:  # o consumível ficou sem foto (ou saiu)
        _delete_repair_photo(file)
        return None
    if code != 200:
        return stored
    safe_files.write(file, d)
    for stale in os.listdir(RESTOCK_PHOTOS):  # as de consumíveis que saíram da casa não ficam para sempre
        _delete_repair_photo(os.path.join(RESTOCK_PHOTOS, stale), RESTOCK_PHOTO_DAYS_OUT * 86400)
    return d


def _delete_repair_photo(file, age=0):
    """Apaga a foto guardada (com idade, só se for mais velha que isso, em segundos)."""
    with contextlib.suppress(OSError):
        if time.time() - os.path.getmtime(file) >= age:
            os.remove(file)


def restock_sources(cfg=None):
    """O que a página mostra para escolher em Mais › Reposição: de cada app, se ele está na casa (`tem`), se a chave
    está ligada e, só com ela ligada, os itens. Nada fica guardado aqui: a página grava só o nome escolhido."""
    cfg = cfg if cfg is not None else config.load_config()
    out = {}
    for app, read in (("cronologia", cronologia.cronologia_medicines), ("inventario", consumiveis_inventaria)):
        has, is_enabled = _integration_of(app) is not None, restock.restock_enabled(cfg, app)
        f = read() if has and is_enabled else {"itens": [], "aviso": ""}
        out[app] = {"tem": has, "ligado": is_enabled, "itens": f["itens"], "aviso": f["aviso"]}
    if out["inventario"]["itens"] and (p := painel_inventaria()):
        out["inventario"]["painel"] = p
    return out


# ---------- No Comprar agora e na lista ----------
def list_photos(names=(), cfg=None):
    """A foto (a do consumível do InventarIA) e o último preço pago de cada item: {tem, ligado, aviso, total, itens: {nome: {foto?, nome?,
    preco?, loja?, dia?}}}. A que a pessoa pôs no item, a página já sabe. Desligado, nada é pedido ao InventarIA."""
    cfg = cfg if cfg is not None else config.load_config()
    out = {"tem": _integration_of("inventario") is not None, "ligado": restock.restock_enabled(cfg, "fotos"), "aviso": "", "total": 0, "itens": {}}
    if not out["ligado"]:
        return out
    cons = restock._stored_consumables() if out["tem"] else []
    for n in names:
        c = purchase_photos.finds(n, cons)
        x = {**({"foto": c["foto"], "nome": c["nome"]} if c else {}), **purchase_photos.last([spending.paid_for(n), spending.paid_for(c["nome"]) if c else []])}
        if x:
            out["itens"][n] = x
    return dict(out, total=sum(1 for c in cons if c.get("foto")), aviso=restock._STORED_CONS.get("aviso") or "" if out["tem"] else "")


def painel_inventaria():
    """O painel do InventarIA no Home Assistant (/app/<slug>), pelo nome do contêiner no `url` do integracao.json dele
    (http://a1b2c3d4-inventario:8099 -> /app/a1b2c3d4_inventario). A página abre a ficha de um consumível em <painel>/i/<id>. Fora do
    Home Assistant (um IP, localhost), None: o Acabando no InventarIA fica sem o toque."""
    m = re.fullmatch(r"https?://([a-z0-9]+-inventario)(:\d+)?/?", str((_integration_of("inventario") or {}).get("url") or ""))
    return "/app/" + m.group(1).replace("-", "_") if m else None
