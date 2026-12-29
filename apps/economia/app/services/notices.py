"""Os avisos no celular."""
from shared.late_call import depois
from shared import people_colors

from services import phone_notices
from data import config, files as data_files
from helpers import text_economia as text
from integrations import home_assistant
from services import price_drop
import settings
from stores import benefits, routine
from shared import ws_ha

AVISOS = phone_notices.Avisos(lambda metodo, caminho, corpo=None: home_assistant.ha_api(metodo, caminho, corpo, timeout=15),
                       lambda comando: ws_ha.perguntar(settings.HA_WS, home_assistant.token_ha(), comando), depois(settings, "log"))


def avisar(cfg, k, texto, grupo, canal, caminho="/mais/lojas"):
    """O aviso de `k` (lojas, ben ou baixou) para os celulares de quem foi escolhido, com a chave dele ligada; devolve quantos
    o Home Assistant aceitou. O toque abre Mais › Lojas ou o `caminho`."""
    para = {x for x in (cfg or {}).get(k + "_para") or [] if isinstance(x, str)}
    if (cfg or {}).get(k + "_aviso") is not True or not para or not home_assistant.token_ha():
        return 0
    try:
        alvos = [c for p in AVISOS.pessoas() if p["id"] in para for c in p["celulares"]]
    except Exception as e:  # noqa: BLE001  (o Home Assistant fora: o aviso fica para a próxima)
        settings.log(f"Aviso no celular: {e}")
        return 0
    return AVISOS.enviar(alvos, texto, grupo, grupo=grupo, canal=canal, caminho=caminho) if alvos else 0


def pessoas_aviso(user_id=None):
    """Quem pode receber o aviso: [{"id", "nome", "celular": tem celular, "eu": é quem está usando o app}]."""
    if not home_assistant.token_ha():
        raise settings.ErroBusca("Fora do Home Assistant não dá para avisar no celular.")
    cores = people_colors.ler(settings.CRONOLOGIA_ARQ)  # A cor de cada pessoa, a da CronologIA achada pelo nome; sem achar, sem cor
    return [dict({"id": p["id"], "nome": p["nome"], "celular": bool(p["celulares"]), "eu": bool(user_id) and p["user_id"] == user_id},
                 **({"cor": c} if (c := people_colors.cor_de(p["nome"], cores)) else {})) for p in AVISOS.pessoas(forcar=True)]


def testar_aviso(user_id, tipo="lojas"):
    """Testar no meu celular: o aviso de agora nos celulares de quem está usando o app, com as lojas, o último clube achado ou
    os itens abaixo da média (ou um exemplo)."""
    if not home_assistant.token_ha():
        raise settings.ErroBusca("Fora do Home Assistant não dá para avisar no celular.")
    eu = next((p for p in AVISOS.pessoas(forcar=True) if user_id and p["user_id"] == user_id), None)
    if not eu:
        raise settings.ErroBusca("Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).")
    if not eu["celulares"]:
        raise settings.ErroBusca("Nenhum celular ligado a você.")
    caminho = "/mais/lojas"
    if tipo == "baixou":
        texto = phone_notices.texto_baixou([price_drop.linha_baixou(x) for x in price_drop.abaixo_da_media(config.ler_config())[0][:3]]
                                    or [price_drop.linha_baixou({"produto": "Café 500 g", "preco": 18.9, "loja": "Mercado Exemplo", "pct": 12})])
        grupo, canal, caminho = price_drop.BAIXOU_AVISO
    elif tipo == "beneficios":
        clubes = [v for v in (data_files.ler_json(benefits.CLUBES_FILE, {}) or {}).values() if isinstance(v, dict) and v.get("clube") and v.get("loja")]
        ult = max(clubes, key=lambda v: v.get("em") or "", default=None)
        texto = phone_notices.texto_beneficios([f"{ult['loja']}: {ult['clube']}" if ult else "Mercado Exemplo: Clube Exemplo"])
        grupo, canal = "economia-beneficios", "Benefícios dos clubes"
    else:
        texto = phone_notices.texto_lojas(sorted(routine.lojas_acompanhadas_nomes(config.ler_config()), key=text.norm)[:2] or ["Mercado Exemplo"])
        grupo, canal = "economia-lojas", "Lojas novas"
    texto["message"] = "Exemplo:\n" + texto["message"]
    if not AVISOS.enviar(eu["celulares"], texto, grupo + "-teste", grupo=grupo, canal=canal, caminho=caminho):
        raise settings.ErroBusca("O aviso não chegou ao celular.")
    return {"enviados": len(eu["celulares"])}
