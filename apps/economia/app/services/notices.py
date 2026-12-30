"""Os avisos no celular."""
from shared.late_call import after
from shared import people_colors

from services import phone_notices
from data import config, files as data_files
from helpers import text_economia as text
from integrations import home_assistant
from services import price_drop
import settings
from stores import benefits, routine
from shared import ws_ha

NOTICES = phone_notices.Notices(lambda method, full_path, body=None: home_assistant.ha_api(method, full_path, body, timeout=15),
                       lambda command: ws_ha.ask(settings.HA_WS, home_assistant.ha_token(), command), after(settings, "log"))


def notify(cfg, k, message, group, channel, full_path="/mais/lojas"):
    """O aviso de `k` (lojas, ben ou baixou) para os celulares de quem foi escolhido, com a chave dele ligada; devolve quantos
    o Home Assistant aceitou. O toque abre Mais › Lojas ou o `caminho`."""
    to = {x for x in (cfg or {}).get(k + "_para") or [] if isinstance(x, str)}
    if (cfg or {}).get(k + "_aviso") is not True or not to or not home_assistant.ha_token():
        return 0
    try:
        targets = [c for p in NOTICES.people_list() if p["id"] in to for c in p["celulares"]]
    except Exception as e:  # noqa: BLE001  (o Home Assistant fora: o aviso fica para a próxima)
        settings.log(f"Aviso no celular: {e}")
        return 0
    return NOTICES.submit(targets, message, group, group=group, channel=channel, full_path=full_path) if targets else 0


def notice_people(user_id=None):
    """Quem pode receber o aviso: [{"id", "nome", "celular": tem celular, "eu": é quem está usando o app}]."""
    if not home_assistant.ha_token():
        raise settings.SearchError("Fora do Home Assistant não dá para avisar no celular.")
    colors = people_colors.read(settings.CRONOLOGIA_FILE)  # A cor de cada pessoa, a da CronologIA achada pelo nome; sem achar, sem cor
    return [dict({"id": p["id"], "nome": p["nome"], "celular": bool(p["celulares"]), "eu": bool(user_id) and p["user_id"] == user_id},
                 **({"cor": c} if (c := people_colors.color_of(p["nome"], colors)) else {})) for p in NOTICES.people_list(force=True)]


def testar_aviso(user_id, kind="lojas"):
    """Testar no meu celular: o aviso de agora nos celulares de quem está usando o app, com as lojas, o último clube achado ou
    os itens abaixo da média (ou um exemplo)."""
    if not home_assistant.ha_token():
        raise settings.SearchError("Fora do Home Assistant não dá para avisar no celular.")
    me = next((p for p in NOTICES.people_list(force=True) if user_id and p["user_id"] == user_id), None)
    if not me:
        raise settings.SearchError("Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).")
    if not me["celulares"]:
        raise settings.SearchError("Nenhum celular ligado a você.")
    full_path = "/mais/lojas"
    if kind == "baixou":
        message = phone_notices.dropped_text([price_drop.price_drop_row(x) for x in price_drop.below_average(config.load_config())[0][:3]]
                                    or [price_drop.price_drop_row({"produto": "Café 500 g", "preco": 18.9, "loja": "Mercado Exemplo", "pct": 12})])
        group, channel, full_path = price_drop.DROPPED_NOTICE
    elif kind == "beneficios":
        clubs = [v for v in (data_files.read_json(benefits.CLUBS_FILE, {}) or {}).values() if isinstance(v, dict) and v.get("clube") and v.get("loja")]
        last = max(clubs, key=lambda v: v.get("em") or "", default=None)
        message = phone_notices.benefits_text([f"{last['loja']}: {last['clube']}" if last else "Mercado Exemplo: Clube Exemplo"])
        group, channel = "economia-beneficios", "Benefícios dos clubes"
    else:
        message = phone_notices.stores_text(sorted(routine.tracked_store_names(config.load_config()), key=text.norm)[:2] or ["Mercado Exemplo"])
        group, channel = "economia-lojas", "Lojas novas"
    message["message"] = "Exemplo:\n" + message["message"]
    if not NOTICES.submit(me["celulares"], message, group + "-teste", group=group, channel=channel, full_path=full_path):
        raise settings.SearchError("O aviso não chegou ao celular.")
    return {"enviados": len(me["celulares"])}
