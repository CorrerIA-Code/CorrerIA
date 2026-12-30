"""O GerencIA: a depreciação, os cartões, o recebimento de um vendido."""
import contextlib
import http.client
import json
import os
import urllib.request

from services import card_warranty
from data import store
from integrations import correria_browser
from services import sale
import settings

# O Valor de hoje: a depreciação do GerencIA (Integrações > GerencIA, desligado de início). Ele publica em share/gerencia/integracao.json a
# perda de valor por ano, em %, de cada categoria daqui ("depreciacao": {id: %}; negativa: valoriza). Ligado, a tela, o relatório e o PDF
# mostram o valor com essa taxa, composta, desde a data do valor (valueAt): a mesma conta do bens.valor_hoje de lá e do today_value da tela. O
# valor gravado não muda, e é ele que os outros apps recebem.
_ger = {"mtime": None, "taxas": None, "cartoes": None, "partes": False}


def gerencia_rates() -> dict | None:
    try:
        mt = os.path.getmtime(settings.GERENCIA_FILE)
    except OSError:
        return None
    if _ger["mtime"] != mt:
        try:
            with open(settings.GERENCIA_FILE, encoding="utf-8") as f:
                info = json.load(f) or {}
            dep, cards, parts = info.get("depreciacao"), info.get("cartoes_garantia"), info.get("partes") is True
        except (OSError, ValueError, AttributeError):
            dep = cards = None
            parts = False
        rates = {str(k): max(-50.0, min(100.0, float(v))) for k, v in dep.items()
                 if isinstance(v, (int, float)) and not isinstance(v, bool)} if isinstance(dep, dict) else {}
        _ger.update(mtime=mt, taxas=rates or None, cartoes=card_warranty.card_list(cards) if isinstance(cards, list) else None, partes=parts)
    return _ger["taxas"]


def gerencia_cards() -> list | None:
    """Os cartões com garantia estendida nos Benefícios do GerencIA: [{id, nome, meses}]; None quando
     ele não compartilha ou é de antes."""
    gerencia_rates()  # a leitura do arquivo, guardada pela hora dele
    return _ger["cartoes"] if os.path.exists(settings.GERENCIA_FILE) else None


def gerencia_splits() -> bool | None:
    """o GerencIA recebe uma compra dividida em categorias? None quando ele não compartilha."""
    gerencia_rates()  # a leitura do arquivo, guardada pela hora dele
    return bool(_ger.get("partes") and gerencia_receives()) if os.path.exists(settings.GERENCIA_FILE) else None


def split_on() -> bool:
    """Integrações › GerencIA › Separar por categoria (vem desligada)."""
    return store.STORE.settings.get("nota_separada") is True


def gerencia_receives() -> dict | None:
    """O GerencIA aceita o recebimento de uma venda? O arquivo dele diz onde (`recebimentos`), com o
    endereço e a chave."""
    try:
        with open(settings.GERENCIA_FILE, encoding="utf-8") as f:
            info = json.load(f)
    except (OSError, ValueError):
        return None
    ok = isinstance(info, dict) and info.get("chave") and (info.get("url") or info.get("ip_url")) and str(info.get("recebimentos") or "").startswith("/api/")
    return info if ok else None


def gerencia_receive(vend: dict) -> str:
    """Lança no GerencIA o que se recebeu numa venda (um recebimento já recebido, no dia da venda). Devolve o id de lá."""
    info = gerencia_receives()
    if not info:
        raise settings.ApiError(409, settings.GERENCIA_NOT_SHARED)
    if not vend.get("soldValue"):
        raise settings.ApiError(400, "Sem o valor da venda não há o que lançar.")
    body = {"tipo": "receita", "descricao": ("Venda: " + str(vend.get("name") or ""))[:120], "valor": vend["soldValue"],
             "vencimento": vend["soldAt"], "pago": True, "obs": "Pelo InventarIA"}
    out = gerencia_send(info, info["recebimentos"], body, "O GerencIA não respondeu a tempo. Confira lá se o recebimento entrou antes de lançar de novo.")
    return str(out.get("id") or "")[:80]


def gerencia_send(info: dict, route: str, body: dict, is_muted: str) -> dict:
    """Um pedido à integração do GerencIA (o endereço e a chave vêm do arquivo dele). mudo: o que dizer quando o pedido foi
    e a resposta não veio (demorou): ele pode ter gravado."""
    no_proxy = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    last = "O GerencIA não respondeu."
    for base in (info.get("url"), info.get("ip_url")):
        if not base:
            continue
        req = urllib.request.Request(str(base).rstrip("/") + route, method="POST", data=json.dumps(body).encode(),
                                     headers={"Authorization": "Bearer " + str(info["chave"]), "Content-Type": "application/json", "X-App": "InventarIA"})
        try:
            with no_proxy.open(req, timeout=8) as r:
                out = json.loads(r.read(100_000))
            if isinstance(out, dict) and out.get("ok"):
                return out
        except urllib.error.HTTPError as e:
            try:
                error = str((json.loads(e.read(20_000)) or {}).get("erro") or "")
            except (ValueError, AttributeError, OSError):
                error = ""
            last = error or ("O GerencIA recusou. Lá, desligue e ligue de novo Compartilhar com os outros módulos." if e.code == 401 else f"O GerencIA respondeu {e.code}.")
            break  # o GerencIA respondeu: o outro endereço é o mesmo GerencIA
        except urllib.error.URLError:
            continue  # não chegou a mandar (o nome não resolve, a conexão não abre): o outro endereço pode dar
        except (OSError, http.client.HTTPException, ValueError) as e:
            # o pedido já foi e a resposta não veio (o tempo acabou, a conexão caiu, a resposta veio estranha): o GerencIA pode ter lançado;
            # mandar de novo pelo outro endereço lançava a receita duas vezes
            raise settings.technical_error(502, is_muted, e, took_long=True) from None
    raise settings.ApiError(502, last)


def receive_sold(iid: str):
    """Lança no GerencIA o recebimento de um vendido, uma vez só (a reserva do Store), e marca. Devolve (vendido, rev)."""
    vend = store.STORE.reserve_receive(iid)
    try:
        gerencia_receive(vend)
        with store.STORE.lock:
            return store.STORE.mark_received(iid, "gerencia"), store.STORE.data["rev"]
    finally:
        store.STORE.release_receive(iid)


def sell(iid, value, when, user, receive=False, stop=None) -> dict:
    """Marca como vendido e, se pedido, lança o recebimento no GerencIA e para o que era dele nos outros apps: {sold, recebido, erro_gerencia, parou,
    erro_parar, rev}."""
    with store.STORE.lock:
        vend = store.STORE.sell_item(iid, value, when, user)
        out = {"sold": vend, "recebido": False, "erro_gerencia": "", "parou": 0, "erro_parar": "", "rev": store.STORE.data["rev"]}
    if receive:
        try:
            out["sold"], out["rev"] = receive_sold(vend["id"])
            out["recebido"] = True
        except settings.ApiError as e:
            out["erro_gerencia"] = e.msg
    if stop:
        out.update(sale.sale_stop(vend["id"], stop))
    return out


def _gerencia_options() -> dict:
    """Consulta contas, cartões e categorias de despesa do GerencIA via ponte do CorrerIA."""
    if not correria_browser.correria_chrome_info():
        return {"ligado": False, "contas": [], "categorias": []}
    with contextlib.suppress(settings.ApiError):
        r = correria_browser.correria_chrome_call("GET", "/api/central/gerencia/opcoes", timeout=6)
        if isinstance(r, dict) and r.get("ligado"):
            return {
                "ligado": True,
                "contas": r.get("contas") if isinstance(r.get("contas"), list) else [],
                "categorias": r.get("categorias") if isinstance(r.get("categorias"), list) else [],
            }
    return {"ligado": False, "contas": [], "categorias": []}
