"""O GerencIA: a depreciação, os cartões, o recebimento de um vendido."""
import http.client
import json
import os
import urllib.request

from services import cartao
from data import store
from integrations import correria_browser
from services import sale
import settings

# ---- Valor de hoje: a depreciação do GerencIA (Mais > Configurações > Integrações > GerencIA, desligado de início).
# O GerencIA publica em share/gerencia/integracao.json a perda de valor por ano, em %, de cada categoria daqui
# ("depreciacao": {id: %}; negativa: valoriza). Ligado, a tela, o relatório e o PDF mostram o valor de hoje: o valor
# perde a taxa por ano, composta, desde a data do valor (valueAt), a mesma conta do bens.valor_hoje do GerencIA (e do
# valorHoje do app.js). O valor gravado não muda, e os outros apps continuam recebendo o valor gravado.
_ger = {"mtime": None, "taxas": None, "cartoes": None, "partes": False}


def gerencia_taxas() -> dict | None:
    try:
        mt = os.path.getmtime(settings.GERENCIA_ARQ)
    except OSError:
        return None
    if _ger["mtime"] != mt:
        try:
            with open(settings.GERENCIA_ARQ, encoding="utf-8") as f:
                info = json.load(f) or {}
            dep, cards, partes = info.get("depreciacao"), info.get("cartoes_garantia"), info.get("partes") is True
        except (OSError, ValueError, AttributeError):
            dep = cards = None
            partes = False
        taxas = {str(k): max(-50.0, min(100.0, float(v))) for k, v in dep.items()
                 if isinstance(v, (int, float)) and not isinstance(v, bool)} if isinstance(dep, dict) else {}
        _ger.update(mtime=mt, taxas=taxas or None, cartoes=cartao.cartoes(cards) if isinstance(cards, list) else None, partes=partes)
    return _ger["taxas"]


def gerencia_cartoes() -> list | None:
    """Os cartões com garantia estendida nos Benefícios do GerencIA (1.218.0 ou mais novo): [{id, nome, meses}]; None quando
    ele não compartilha ou é de antes."""
    gerencia_taxas()  # a leitura do arquivo, guardada pela hora dele
    return _ger["cartoes"] if os.path.exists(settings.GERENCIA_ARQ) else None


def gerencia_separa() -> bool | None:
    """IN-V01: o GerencIA (1.223.0 ou mais novo) recebe uma compra dividida em categorias? None quando ele não compartilha."""
    gerencia_taxas()  # a leitura do arquivo, guardada pela hora dele
    return bool(_ger.get("partes") and gerencia_recebe()) if os.path.exists(settings.GERENCIA_ARQ) else None


def separada_on() -> bool:
    """IN-V01: Integrações › GerencIA › Separar por categoria (vem desligada)."""
    return store.STORE.settings.get("nota_separada") is True


def gerencia_recebe() -> dict | None:
    """O GerencIA aceita o recebimento de uma venda? O arquivo dele diz onde (`recebimentos`), com o
    endereço e a chave."""
    try:
        with open(settings.GERENCIA_ARQ, encoding="utf-8") as f:
            info = json.load(f)
    except (OSError, ValueError):
        return None
    ok = isinstance(info, dict) and info.get("chave") and (info.get("url") or info.get("ip_url")) and str(info.get("recebimentos") or "").startswith("/api/")
    return info if ok else None


def gerencia_receber(vend: dict) -> str:
    """Lança no GerencIA o que se recebeu numa venda (um recebimento já recebido, no dia da venda). Devolve o id de lá."""
    info = gerencia_recebe()
    if not info:
        raise settings.ApiError(409, settings.GERENCIA_NAO_COMPARTILHA)
    if not vend.get("soldValue"):
        raise settings.ApiError(400, "Sem o valor da venda não há o que lançar.")
    corpo = {"tipo": "receita", "descricao": ("Venda: " + str(vend.get("name") or ""))[:120], "valor": vend["soldValue"],
             "vencimento": vend["soldAt"], "pago": True, "obs": "Pelo InventarIA"}
    out = gerencia_mandar(info, info["recebimentos"], corpo, "O GerencIA não respondeu a tempo. Confira lá se o recebimento entrou antes de lançar de novo.")
    return str(out.get("id") or "")[:80]


def gerencia_mandar(info: dict, rota: str, corpo: dict, mudo: str) -> dict:
    """Um pedido à integração do GerencIA (o endereço e a chave vêm do arquivo dele). mudo: o que dizer quando o pedido foi
    e a resposta não veio (demorou): ele pode ter gravado."""
    sem_proxy = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    ultimo = "O GerencIA não respondeu."
    for base in (info.get("url"), info.get("ip_url")):
        if not base:
            continue
        req = urllib.request.Request(str(base).rstrip("/") + rota, method="POST", data=json.dumps(corpo).encode(),
                                     headers={"Authorization": "Bearer " + str(info["chave"]), "Content-Type": "application/json", "X-App": "InventarIA"})
        try:
            with sem_proxy.open(req, timeout=8) as r:
                out = json.loads(r.read(100_000))
            if isinstance(out, dict) and out.get("ok"):
                return out
        except urllib.error.HTTPError as e:
            try:
                erro = str((json.loads(e.read(20_000)) or {}).get("erro") or "")
            except (ValueError, AttributeError, OSError):
                erro = ""
            ultimo = erro or ("O GerencIA recusou: ligue de novo a ligação com os outros apps lá." if e.code == 401 else f"O GerencIA respondeu {e.code}.")
            break  # o GerencIA respondeu: o outro endereço é o mesmo GerencIA
        except urllib.error.URLError:
            continue  # não chegou a mandar (o nome não resolve, a conexão não abre): o outro endereço pode dar
        except (OSError, http.client.HTTPException, ValueError) as e:
            # a revisão: o pedido já foi e a resposta não veio (o tempo acabou, a conexão caiu, a resposta veio estranha):
            # o GerencIA pode ter lançado; mandar de novo pelo outro endereço lançava a receita duas vezes
            raise settings.erro_tecnico(502, mudo, e, demorou=True) from None
    raise settings.ApiError(502, ultimo)


def receber_vendido(iid: str):
    """Lança no GerencIA o recebimento de um vendido, uma vez só (a reserva do Store), e marca. Devolve (vendido, rev)."""
    vend = store.STORE.reserve_receive(iid)
    try:
        gerencia_receber(vend)
        with store.STORE.lock:
            return store.STORE.mark_received(iid, "gerencia"), store.STORE.data["rev"]
    finally:
        store.STORE.release_receive(iid)


def vender(iid, value, when, user, receber=False, parar=None) -> dict:
    """Marca como vendido e, se pedido, lança o recebimento no GerencIA e para o que era dele nos outros apps: {sold, recebido, erro_gerencia, parou,
    erro_parar, rev}."""
    with store.STORE.lock:
        vend = store.STORE.sell_item(iid, value, when, user)
        out = {"sold": vend, "recebido": False, "erro_gerencia": "", "parou": 0, "erro_parar": "", "rev": store.STORE.data["rev"]}
    if receber:
        try:
            out["sold"], out["rev"] = receber_vendido(vend["id"])
            out["recebido"] = True
        except settings.ApiError as e:
            out["erro_gerencia"] = e.msg
    if parar:
        out.update(sale.venda_parar(vend["id"], parar))
    return out


def _gerencia_opcoes() -> dict:
    """Consulta contas, cartões e categorias de despesa do GerencIA via ponte do CorrerIA."""
    if not correria_browser.correria_chrome_info():
        return {"ligado": False, "contas": [], "categorias": []}
    try:
        r = correria_browser.correria_chrome_chamar("GET", "/api/central/gerencia/opcoes", timeout=6)
        if isinstance(r, dict) and r.get("ligado"):
            return {
                "ligado": True,
                "contas": r.get("contas") if isinstance(r.get("contas"), list) else [],
                "categorias": r.get("categorias") if isinstance(r.get("categorias"), list) else [],
            }
    except settings.ApiError:
        pass
    return {"ligado": False, "contas": [], "categorias": []}
