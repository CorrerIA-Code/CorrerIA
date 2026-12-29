"""As compras do cartão pelo aviso do banco no celular."""
import hashlib
import re
import secrets
import time
from datetime import datetime, timedelta

from services import purchase_notices
from integrations import emails
from data import store
from integrations import bill_emails, home_assistant, unread_purchases
from services import savings_tips
import settings
from shared import phone_notice, ws_ha

# As compras do cartão pelo aviso do banco (o purchase_notices.py tira a loja e o valor) se juntam num item só das faturas (a origem «celular»), para
# conferir com as do e-mail; o texto delas não se guarda. O aviso com valor que não se entende espera a pessoa no unread_purchases.py.
COMPRAS_MAX = 300
_cels = {"t": 0, "v": None}


def compras_celulares(forcar=False):
    """Os celulares que contam os avisos: [{"ent", "nome", "pessoa"}] (None: não consegui ver)."""
    if bill_emails._email_simulado():
        return [{"ent": "sensor.celular_da_ana_last_notification", "nome": "Celular da Ana", "pessoa": "Ana"}]
    if not settings.TOKEN:
        return None
    if not forcar and _cels["v"] is not None and time.time() - _cels["t"] < 300:
        return _cels["v"]
    try:
        reg = ws_ha.perguntar(settings.HA_WS, settings.TOKEN, {"type": "config/entity_registry/list"})
        dev = ws_ha.perguntar(settings.HA_WS, settings.TOKEN, {"type": "config/device_registry/list"})
        estados = home_assistant.ha_request("GET", "/states")
        achados = purchase_notices.celulares(reg, dev, estados)
        donos, pelo_aparelho = {c: p["nome"] for p in savings_tips.AVISOS.pessoas() for c in p["celulares"]} if achados else {}, purchase_notices.donos(reg, estados)
        v = [{"ent": x["ent"], "nome": x["nome"], "pessoa": donos.get("mobile_app_" + phone_notice.slug(x["aparelho"])) or pelo_aparelho.get(x["ent"], "")} for x in achados]
    except Exception as e:  # noqa: BLE001
        settings.log("Compras do cartão: não consegui ver os celulares do Home Assistant:", e)
        return _cels["v"]
    _cels.update(t=time.time(), v=v)
    return v


def compras_estado(d, forcar=False):
    """Para o cartão das Configurações: os celulares, cada um com a chave dele."""
    v, fora = compras_celulares(forcar), d["ajustes"].get("compras_fora") or []
    if ESCUTA_COMPRAS and not ESCUTA_COMPRAS.conectada:
        ESCUTA_COMPRAS.acordar()
    return {"celulares": None if v is None else [dict(x, on=x["ent"] not in fora) for x in v], **unread_purchases.for_screen(d)}


def _compras_pedido():
    d = store.ler()
    ents = [x["ent"] for x in compras_celulares() or [] if x["ent"] not in (d["ajustes"].get("compras_fora") or [])]
    return {"type": "subscribe_trigger", "trigger": {"platform": "state", "entity_id": ents}} if ents else None


def _compras_dados(evento):
    return ((evento.get("variables") or {}).get("trigger") or {}).get("to_state")


def compras_de_agora():
    """A cada conexão: o aviso que está em cada celular (a compra feita com o app reiniciando não se perde)."""
    for ent in ((_compras_pedido() or {}).get("trigger") or {}).get("entity_id") or []:
        compra_chegou(home_assistant.ha_request("GET", "/states/" + ent) or {})


def compra_chegou(estado):
    """O sensor Última notificação mudou: a compra aprovada entra nas que esperam a conferência, e o aviso com valor que não se entende, nos que esperam
    a pessoa. Devolve o id do item da conferência."""
    d, ent, a = store.ler(), str(estado.get("entity_id") or ""), estado.get("attributes")
    hora = purchase_notices.quando(estado) if isinstance(a, dict) else None
    if d["ajustes"].get("compras") is not True or ent in d["ajustes"]["compras_fora"] or not hora or not timedelta(days=-1) < datetime.now() - hora < timedelta(days=1):
        return None
    x = purchase_notices.do_sensor(estado, [b.get("nome") for b in d.get("bancos", [])])
    aviso, resposta = (None, None) if x else unread_purchases.read(estado, d)
    if not x and not aviso:
        return None
    pessoa = next((c["pessoa"] for c in compras_celulares() or [] if c["ent"] == ent), "")
    if pessoa:
        (x or aviso)["pessoa"] = pessoa
    texto, seg = f"{a.get('package')}|{a.get('android.title')}|{a.get('android.text')}", int(hora.timestamp())
    marca = hashlib.sha256(texto.encode()).hexdigest()[:12]
    chave = f"compra:{ent}:{seg}:{marca}"
    with bill_emails._trava_emails:
        e = bill_emails.emails_ler()
        if chave in e["vistos"]:
            return None
        # o mesmo cartão em dois celulares da casa: o aviso igual, com o mesmo final do cartão, em até 3 minutos
        gemeo = re.search(r"\d{4}", texto) and any(v.startswith("compra:") and v.endswith(":" + marca) and v.split(":")[1] != ent
                                                   and abs(int(v.split(":")[2]) - seg) <= 180 for v in e["vistos"])
        eid = None if gemeo else para_conferir([x]) if x else unread_purchases.arrived(aviso, resposta)
        e = bill_emails.emails_ler()  # anotado só depois de guardado: se a gravação falha no meio, o aviso não se perde
        e["vistos"] = (e["vistos"] + [chave])[-bill_emails.EMAILS_VISTOS:]
        bill_emails._emails_gravar(e)
        return eid


def para_conferir(linhas):
    """As compras entram no item «Compras do cartão», aberto enquanto espera a conferência. Devolve o id dele."""
    if not linhas:
        return None
    with bill_emails._trava_emails:
        e = bill_emails.emails_ler()
        it = next((y for y in e["itens"] if y.get("origem") == "celular" and y.get("estado") == "conferir"), None)
        if it:
            e["itens"].remove(it)
        else:
            it = {"id": secrets.token_hex(6), "origem": "celular", "chave": "", "de": "Compras do cartão", "assunto": "", "arquivo": "",
                  "estado": "conferir", "erro": "", "resultado": {"lancamentos": [], "investimentos": []}}
        it.update(data=settings.agora_iso(), recebido_em=settings.agora_iso())
        it["resultado"]["lancamentos"] = (it["resultado"]["lancamentos"] + linhas)[:COMPRAS_MAX]
        e["itens"].insert(0, it)
        for velho in e["itens"][bill_emails.EMAILS_MAX:]:
            bill_emails._email_apagar_pdf(velho["id"])
        e["itens"] = e["itens"][:bill_emails.EMAILS_MAX]
        bill_emails._emails_gravar(e)
    settings.log("Compras do cartão: uma compra ficou para conferir" if len(linhas) == 1 else f"Compras do cartão: {len(linhas)} compras ficaram para conferir")
    return it["id"]


def _compras_ligado():
    return store.ler()["ajustes"].get("compras") is True


ESCUTA_COMPRAS = emails.Escuta(settings.HA_WS, settings.TOKEN, compra_chegou, _compras_ligado, settings.log, nome="Compras do cartão", pedido=_compras_pedido, dados=_compras_dados,
                               ao_ligar=compras_de_agora) if settings.TOKEN else None
