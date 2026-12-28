"""Os consumíveis e as fotos do InventarIA."""
import json
import os
import re
import threading
import time
import urllib.request
from datetime import datetime, timedelta

from services import fotos_compra
from data import config, files as data_files
from helpers import dates, text
from integrations import cronologia, web
from services import restock, spending, tastes
import settings

INVENTARIO_NAO_COMPARTILHA = "O InventarIA não está compartilhando: ligue em InventarIA › Opções."


# ---------- Reposição: o que os outros apps da casa têm para comprar de novo ----------
_SEM_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # os outros apps ficam dentro do Home Assistant


def _integracao_de(app):
    j = data_files.ler_json(os.path.join(settings.SHARE_CASA, app, "integracao.json"))
    return j if isinstance(j, dict) else None


# 1.153.6 (o teste dos 8 apps ligados entre si): com o InventarIA fechado (uma atualização, o Home Assistant subindo), vale o que ele
# disse por último. Antes, os consumíveis, os amados e os odiados sumiam daqui, e a marca odiada voltava às ofertas. A compra e o
# Desfazer dessa hora esperam na INV_FILA e vão, na ordem, quando ele voltar: antes, ele seguia dizendo que acabou o que a casa comprou
INV_LIDO, INV_FILA = os.path.join(settings.DATA, "inventario-lido.json"), os.path.join(settings.DATA, "inventario-fila.json")
# Os avisos da página já atendidos, com o que ela ouviu: {k: a resposta}. Sem conexão, a página guarda o aviso e o manda depois (mandaInv); o que
# chegou e ficou sem resposta vem de novo, com o mesmo k, e não vai duas vezes ao InventarIA
INV_FEITOS, INV_FEITOS_MAX = os.path.join(settings.DATA, "inventario-feitos.json"), 200
INV_DIAS, INV_FILA_MAX, INV_PAUSA = 7, 100, 20  # os dias que valem o lido e a fila; os segundos sem insistir depois de um silêncio
INV_FORA = "O InventarIA não respondeu."
INV_DEPOIS = "O InventarIA não respondeu: a compra fica guardada e vai para lá depois."
_INV_TRAVA = threading.Lock()  # a fila; nunca dentro da _cfg_trava
_INV_MUDO = {"t": None}
_INV_MEM = {"m": None, "lido": None}


def _inv_vale(dia):
    return str(dia or "") >= (datetime.strptime(dates.hoje_br(), "%Y-%m-%d") - timedelta(days=INV_DIAS)).date().isoformat()


def _inv_hora():
    """A hora e o tamanho do arquivo: duas gravações no mesmo instante têm a mesma hora."""
    st = os.stat(INV_LIDO)
    return st.st_mtime_ns, st.st_size


def _inv_lido():
    """A última resposta do InventarIA, sem perguntar de novo; None sem ela ou passados INV_DIAS dias."""
    try:
        m = _inv_hora()
    except OSError:
        _INV_MEM.update(m=None, lido=None)
        return None
    if _INV_MEM["m"] != m:
        d = data_files.ler_json(INV_LIDO, None)
        _INV_MEM.update(m=m, lido=d if isinstance(d, dict) and isinstance(d.get("lido"), dict) and isinstance(d["lido"].get("itens"), list) else None)
    d = _INV_MEM["lido"]
    return d["lido"] if d and _inv_vale(d.get("dia")) else None


def consumiveis_inventario():
    """Os consumíveis do InventarIA: {itens, aviso, gostos?}. Sem resposta, os da última vez, com o aviso; com ele de volta, primeiro vai o que
    esperava por ele."""
    d = _consumiveis_de_la()
    if d["aviso"] == INV_FORA:
        antes = _inv_lido() if _integracao_de("inventario") is not None else None
        return dict(antes, aviso=INV_FORA) if antes else d
    if _inv_fila():
        with _INV_TRAVA:
            sobrou = _inv_manda_fila()
        if not sobrou:
            d = _consumiveis_de_la()  # o Dura até já com a compra que esperava
            if d["aviso"] == INV_FORA:
                return dict(_inv_lido() or d, aviso=INV_FORA)
    if _inv_lido() != d or _INV_MEM["lido"]["dia"] != dates.hoje_br():
        _inv_guarda(d)
    return d


def _inv_esquece():
    """Desligado em Opções › Reposição, nada do InventarIA vale aqui, nem o que esperava por ele."""
    for arq in (INV_LIDO, INV_FILA, INV_FEITOS):
        try:
            os.remove(arq)
        except OSError:
            pass


def _inv_guarda(lido):
    d = {"dia": dates.hoje_br(), "lido": lido}
    try:
        data_files.gravar_json(INV_LIDO, d)
        _INV_MEM.update(m=_inv_hora(), lido=d)
    except OSError as e:
        settings.log(f"o que o InventarIA disse não ficou guardado: {e}")


def _inv_anota(corpo, ate=None):
    """A compra ou o Desfazer no que está guardado, até a próxima leitura: ate, o Dura até que ele disse; sem ele (a compra que
    espera), a conta daqui. Devolve o Dura até de antes e o de agora."""
    lido = _inv_lido() or {"itens": []}
    c = next((c for c in lido["itens"] if text.norm(c["nome"]) == text.norm(corpo["nome"])), None)
    if c is None:
        return "", ate or ""
    antes, dias = c.get("dura_ate") or "", corpo.get("dias") or c.get("dias")
    if ate is None:
        ate = (datetime.strptime(corpo["em"], "%Y-%m-%d") + timedelta(days=dias)).date().isoformat() if dias else antes
    novo = dict({k: v for k, v in c.items() if k != "dura_ate"}, **({"dias": dias} if dias else {}), **({"dura_ate": ate} if ate else {}))
    if novo != c:
        _inv_guarda(dict(lido, itens=[novo if x is c else x for x in lido["itens"]]))
    return antes, ate


def _consumiveis_de_la():
    """GET /api/integracao/consumiveis do InventarIA, com a chave do integracao.json dele."""
    j = _integracao_de("inventario") or {}
    for base in (j.get("url"), j.get("ip_url")):
        if not j.get("chave") or not re.match(r"https?://[^\s/]+", str(base or "")):
            continue
        req = urllib.request.Request(str(base).rstrip("/") + "/api/integracao/consumiveis",
                                     headers={"Authorization": "Bearer " + str(j["chave"]), "X-App": "EconomIA", "Accept": "application/json"})
        try:
            with _SEM_PROXY.open(req, timeout=6) as r:
                d = json.loads(web._le(r, 1_000_000).decode("utf-8") or "null")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {"itens": [], "aviso": "Atualize o InventarIA (1.81.0 ou mais novo)."}
            continue
        except (OSError, ValueError):
            continue
        if not isinstance(d, dict) or not isinstance(d.get("consumiveis"), list):
            continue
        _INV_MUDO["t"] = None  # Respondeu: a próxima compra vai na hora, sem esperar a INV_PAUSA
        if d.get("ligado") is False:
            return {"itens": [], "aviso": "Ligue Usar consumíveis no InventarIA."}
        def dias(c):  # A duração estimada do InventarIA 1.82.0 (em dias; sem ela, 0), para o A cada
            v = c.get("duracao_dias")
            return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v <= 3650 else 0
        def outros(c):
            return [n for n in (" ".join(str(x).split())[:120] for x in (c["tambem"][:20] if isinstance(c.get("tambem"), list) else [])) if n]
        itens = [{"nome": " ".join(str(c.get("nome") or "").split())[:120], "detalhe": " ".join(str(c.get("categoria") or "").split())[:60],
                  **({"dias": dias(c)} if dias(c) else {}),
                  # A data de vencimento do consumível (dura_ate <= hoje = Acabou no InventarIA), para o Roteiro › Acabando
                  **({"dura_ate": c["dura_ate"]} if isinstance(c.get("dura_ate"), str) and dates.data_ok(c["dura_ate"]) else {}),
                  # Os outros nomes dele no InventarIA 1.226.1: o de antes de mudar e o dos juntados
                  **({"tambem": outros(c)} if outros(c) else {}),
                  # O InventarIA 1.179.2 diz `foto: true`; a página pede a miniatura por /api/reposicao/foto?id=
                  **({"foto": c["id"]} if c.get("foto") is True and FOTO_REP_ID.fullmatch(str(c.get("id") or "")) else {}),
                  # O id, para o toque no Acabando no InventarIA abrir a ficha dele lá (/app/<slug>/i/<id>, o painel_inventario)
                  **({"id": c["id"]} if FOTO_REP_ID.fullmatch(str(c.get("id") or "")) else {})}
                 for c in d["consumiveis"][:500] if isinstance(c, dict) and str(c.get("nome") or "").strip()]
        return {"itens": itens, "aviso": "", "gostos": tastes._gostos_limpos(d)}
    return {"itens": [], "aviso": INV_FORA}


def inventario_comprado(nome, dias=None, em="", k=""):
    """O Comprei hoje de um item que é um consumível do InventarIA: lá, o Dura até volta a contar de hoje
    e, se a pessoa disse por quanto tempo vai ter, a Duração estimada muda. Só com a chave de Opções › Reposição ligada.
    Devolve {ok, dura_ate?, aviso?}; nada daqui fica guardado lá além disso. Com ele fechado, espera na fila. Em, o
    dia da compra, no aviso da página que chega depois; k, o nome do aviso dela (INV_FEITOS)."""
    corpo = {"nome": " ".join(str(nome or "").split())[:120]}
    if dias is not None:
        corpo["dias"] = dias
    return _inventario_compra("comprado", corpo, em, k)


def inventario_desfazer(nome, dura_ate, em="", k=""):
    """A compra desfeita no mesmo dia (o Desfazer da tela ou o item reaberto na lista do Home Assistant): POST /api/integracao/consumiveis/desfazer
    {nome, dura_ate}, o Dura até de antes da compra (vazio, se não tinha; o InventarIA de antes da 1.226.0 recusa esse). O InventarIA sem essa
    rota responde 404, e lá o Dura até segue contando de hoje."""
    return _inventario_compra("desfazer", {"nome": nome, "dura_ate": dura_ate}, em, k)


def _aviso_da_pagina(dado):
    """O dia da compra (em) e o nome do aviso (k) que a página manda; vazios numa página de antes."""
    k = dado.get("k")
    return dates.data_ok(dado.get("em")) or "", k if isinstance(k, str) and re.fullmatch(r"[a-z0-9]{8,40}", k) else ""


def _inv_fila():
    """O que espera o InventarIA voltar: [{acao, corpo: {nome, em, …}, antes, saiu?}], na ordem. saiu: foi, e a resposta não veio: o InventarIA pode
    ter recebido."""
    return [x for x in data_files.ler_json(INV_FILA, []) or [] if isinstance(x, dict) and x.get("acao") in ("comprado", "desfazer")
            and isinstance(x.get("corpo"), dict) and x["corpo"].get("nome") and _inv_vale(x["corpo"].get("em"))]


def _inv_calado():
    return _INV_MUDO["t"] is not None and time.monotonic() - _INV_MUDO["t"] < INV_PAUSA


def _inv_manda_fila():
    """Com a _INV_TRAVA: manda o que espera até o InventarIA não responder. Devolve o que sobrou."""
    fila = _inv_fila()
    while fila:
        r = _inventario_pede(fila[0]["acao"], fila[0]["corpo"])
        if r["aviso"] and (not r.get("saiu") or fila[0].get("saiu")):
            break
        fila = [dict(fila[0], saiu=True), *fila[1:]] if r["aviso"] else fila[1:]
        data_files.gravar_json(INV_FILA, fila)
        if r["aviso"]:
            break
    return fila


def _inventario_compra(acao, corpo, em="", k=""):
    if not restock.repor_ligado(config.ler_config(), "inventario") or _integracao_de("inventario") is None:
        return {"ok": False, "aviso": ""}
    corpo = dict(corpo, em=min(em or dates.hoje_br(), dates.hoje_br()))  # o relógio adiantado do aparelho não põe a compra no futuro
    restock._CONS_GUARDADOS["itens"] = None  # o agora pergunta de novo
    try:
        with _INV_TRAVA:
            feitos = (data_files.ler_json(INV_FEITOS, {}) or {}) if k else {}
            if k in feitos:
                return feitos[k]
            r = _inventario_vai(acao, corpo)
            if k:
                data_files.gravar_json(INV_FEITOS, {**dict([*feitos.items()][1 - INV_FEITOS_MAX:]), k: r})
            return r
    except OSError as e:
        settings.log(f"a compra não ficou guardada para o InventarIA: {e}")
        return {"ok": False, "aviso": INV_FORA}


def _inventario_vai(acao, corpo):
    """Com a _INV_TRAVA: vai agora ou, com o InventarIA sem responder, fica na fila."""
    fila = _inv_fila()
    if acao == "desfazer":
        dela = [n for n, x in enumerate(fila) if (x["acao"], text.norm(x["corpo"]["nome"]), x["corpo"]["em"]) == ("comprado", text.norm(corpo["nome"]), corpo["em"])]
        if dela:  # a compra nem chegou lá: sai ela, com a duração dita depois; outra do mesmo dia, de antes, fica
            ini = max((n for n in dela if fila[n].get("antes") == corpo["dura_ate"]), default=dela[0])
            # A que talvez chegou (o InventarIA parou de responder no meio) leva o Desfazer atrás, que só vale com ela lá
            talvez = [{"acao": acao, "corpo": dict(corpo, se_chegou=True)}] if any(fila[n].get("saiu") for n in dela if n >= ini) else []
            data_files.gravar_json(INV_FILA, [x for n, x in enumerate(fila) if n not in dela or n < ini] + talvez)
            _inv_anota(corpo, corpo["dura_ate"])
            return {"ok": True, "dura_ate": corpo["dura_ate"], "aviso": ""}
    if fila and not _inv_calado():
        fila = _inv_manda_fila()
    r = _inventario_pede(acao, corpo) if not fila and not _inv_calado() else {"ok": False, "aviso": INV_FORA}
    if r["ok"]:
        _inv_anota(corpo, r["dura_ate"])
    elif r["aviso"]:
        antes, ate = _inv_anota(corpo, corpo.get("dura_ate"))
        data_files.gravar_json(INV_FILA, ([*fila, {"acao": acao, "corpo": corpo, "antes": antes, **({"saiu": True} if r.get("saiu") else {})}])[-INV_FILA_MAX:])
        r = {"ok": False, "dura_ate": ate, "aviso": INV_DEPOIS}
    return r


def _inventario_pede(acao, corpo):
    """POST /api/integracao/consumiveis/<acao>: {ok, dura_ate?, aviso, saiu?}; o aviso só vem quando ele não respondeu, e o saiu, quando
    ele pode ter recebido. Vai o em, o dia da compra, na que chega noutro dia: o InventarIA 1.226.1 conta dele."""
    j, saiu = _integracao_de("inventario") or {}, False
    corpo = {k: v for k, v in corpo.items() if k != "em" or v != dates.hoje_br()}
    for base in (j.get("url"), j.get("ip_url")):
        if not j.get("chave") or not re.match(r"https?://[^\s/]+", str(base or "")):
            continue
        req = urllib.request.Request(str(base).rstrip("/") + f"/api/integracao/consumiveis/{acao}", method="POST", data=json.dumps(corpo).encode("utf-8"),
                                     headers={"Authorization": "Bearer " + str(j["chave"]), "X-App": "EconomIA", "Content-Type": "application/json"})
        try:
            with _SEM_PROXY.open(req, timeout=6) as r:
                d = json.loads(web._le(r, 100_000).decode("utf-8") or "null")
        except urllib.error.HTTPError as e:
            if e.code in (400, 404, 409):
                return {"ok": False, "aviso": ""}  # respondeu: não é um consumível de lá, ou o InventarIA é de uma versão de antes
            continue
        except (OSError, ValueError) as e:
            saiu = saiu or not isinstance(e, urllib.error.URLError)  # URLError: o pedido nem saiu daqui
            continue
        if isinstance(d, dict) and d.get("ok") is False:  # O desfazer sem nada para devolver
            return {"ok": False, "aviso": ""}
        ate = d.get("dura_ate") if isinstance(d, dict) else ""
        return {"ok": True, "dura_ate": ate if isinstance(ate, str) and dates.data_ok(ate) else "", "aviso": ""}
    _INV_MUDO["t"] = time.monotonic()
    return {"ok": False, "aviso": INV_FORA, **({"saiu": True} if saiu else {})}


# ----------
# A miniatura da capa de um consumível do InventarIA (1.179.2: `foto: true` na lista e GET /api/integracao/consumiveis/<id>/foto,
# com a chave). O EconomIA pede, guarda em /data/fotos-rep/<id>.jpg por um dia e mostra pela rota dele (/api/reposicao/foto?id=):
# o navegador nunca fala com o InventarIA. Sem resposta, a guardada (mesmo velha); o 404 (a foto saiu) apaga a guardada.
# Os remédios do CronologIA não têm foto; e o EconomIA não guarda foto de produto (nem da lista, nem do código, nem das ofertas).
FOTOS_REP = os.path.join(settings.DATA, "fotos-rep")
FOTO_REP_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
FOTO_REP_HORAS, FOTO_REP_DIAS_FORA, FOTO_REP_MAX = 24, 30, 600_000


def foto_inventario(iid):
    """Os bytes JPEG da miniatura do consumível `iid` do InventarIA, ou None."""
    if not FOTO_REP_ID.fullmatch(str(iid or "")):
        return None
    arq = os.path.join(FOTOS_REP, iid + ".jpg")
    try:
        with open(arq, "rb") as f:
            guardada, idade = f.read(), time.time() - os.path.getmtime(arq)
    except OSError:
        guardada, idade = None, None
    if guardada and idade < FOTO_REP_HORAS * 3600:
        return guardada
    j = _integracao_de("inventario") or {}
    for base in (j.get("url"), j.get("ip_url")):
        if not j.get("chave") or not re.match(r"https?://[^\s/]+", str(base or "")):
            continue
        req = urllib.request.Request(str(base).rstrip("/") + "/api/integracao/consumiveis/" + iid + "/foto",
                                     headers={"Authorization": "Bearer " + str(j["chave"]), "X-App": "EconomIA", "Accept": "image/jpeg"})
        try:
            with _SEM_PROXY.open(req, timeout=6) as r:
                d = web._le(r, FOTO_REP_MAX + 1)
        except urllib.error.HTTPError as e:
            e.close()
            if e.code == 404:  # o consumível ficou sem foto (ou saiu)
                _apaga_foto_rep(arq)
                return None
            continue
        except OSError:
            continue
        if d[:2] != b"\xff\xd8" or len(d) > FOTO_REP_MAX:
            continue
        os.makedirs(FOTOS_REP, exist_ok=True)
        tmp = f"{arq}.{threading.get_ident()}.tmp"
        with open(tmp, "wb") as f:
            f.write(d)
        os.replace(tmp, arq)
        for velha in os.listdir(FOTOS_REP):  # as de consumíveis que saíram da casa não ficam para sempre
            _apaga_foto_rep(os.path.join(FOTOS_REP, velha), FOTO_REP_DIAS_FORA * 86400)
        return d
    return guardada


def _apaga_foto_rep(arq, idade=0):
    """Apaga a foto guardada (com idade, só se for mais velha que isso, em segundos)."""
    try:
        if time.time() - os.path.getmtime(arq) >= idade:
            os.remove(arq)
    except OSError:
        pass


def reposicao_fontes(cfg=None):
    """O que a página mostra para escolher em Mais › Reposição: de cada app, se ele está na casa (`tem`), se a chave
    está ligada e, só com ela ligada, os itens. Nada fica guardado aqui: a página grava só o nome escolhido."""
    cfg = cfg if cfg is not None else config.ler_config()
    out = {}
    for app, ler in (("cronologia", cronologia.remedios_cronologia), ("inventario", consumiveis_inventario)):
        tem, ligado = _integracao_de(app) is not None, restock.repor_ligado(cfg, app)
        f = ler() if tem and ligado else {"itens": [], "aviso": ""}
        out[app] = {"tem": tem, "ligado": ligado, "itens": f["itens"], "aviso": f["aviso"]}
    if out["inventario"]["itens"] and (p := painel_inventario()):
        out["inventario"]["painel"] = p
    return out


# ---------- No Comprar agora e na lista ----------
def fotos_da_lista(nomes=(), cfg=None):
    """A foto (a do consumível do InventarIA) e o último preço pago de cada item: {tem, ligado, aviso, total, itens: {nome: {foto?, nome?,
    preco?, loja?, dia?}}}. A que a pessoa pôs no item, a página já sabe. Desligado, nada é pedido ao InventarIA."""
    cfg = cfg if cfg is not None else config.ler_config()
    out = {"tem": _integracao_de("inventario") is not None, "ligado": restock.repor_ligado(cfg, "fotos"), "aviso": "", "total": 0, "itens": {}}
    if not out["ligado"]:
        return out
    cons = restock._consumiveis_guardados() if out["tem"] else []
    for n in nomes:
        c = fotos_compra.acha(n, cons)
        x = {**({"foto": c["foto"], "nome": c["nome"]} if c else {}), **fotos_compra.ultimo([spending.pagos_de(n), spending.pagos_de(c["nome"]) if c else []])}
        if x:
            out["itens"][n] = x
    return dict(out, total=sum(1 for c in cons if c.get("foto")), aviso=restock._CONS_GUARDADOS.get("aviso") or "" if out["tem"] else "")


def painel_inventario():
    """O painel do InventarIA no Home Assistant (/app/<slug>, desde o 2026.2), pelo nome do contêiner no `url` do
    integracao.json dele (http://a1b2c3d4-inventario:8099 -> /app/a1b2c3d4_inventario), como o painel_de do CorrerIA para
    os links das Rondas. A página abre a ficha de um consumível em <painel>/i/<id> (o InventarIA 1.186.0 abre /i/<id>).
    Fora do Home Assistant (um IP, localhost), None: o Acabando no InventarIA fica sem o toque."""
    m = re.fullmatch(r"https?://([a-z0-9]+-inventario)(:\d+)?/?", str((_integracao_de("inventario") or {}).get("url") or ""))
    return "/app/" + m.group(1).replace("-", "_") if m else None
