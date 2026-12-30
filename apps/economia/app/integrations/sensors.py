"""Os sensores que o app publica no Home Assistant."""
import json
import threading
import time
import urllib.request
from datetime import datetime, timedelta

from services import charts_economia as graficos
from ai import usage
from data import config, files as data_files
from helpers import dates, text_economia as text
from integrations import home_assistant
from services import ethanol, fuel, numbers, offers, options, restock
import settings
from stores import site_age

# Os sensores: a melhor loja e as ofertas da lista, a hora de repor e a gasolina (só com os Postos). Publicados quando mudam (o laço olha a
# cada minuto) e a cada 15 minutos (o Home Assistant pode ter reiniciado). O nome de cada um é o id do indicadores. pub: os que foram ao
# Home Assistant na última vez (o que sai da lista é tirado de lá); visto: quando o laço conferiu se ainda estão lá.
SENSOR_REPOR = "sensor.economia_hora_de_repor"
SENSOR_GASOLINA = "sensor.economia_gasolina"
SENSORES_LISTA = ("sensor.economia_melhor_loja", "binary_sensor.economia_oferta", SENSOR_REPOR, SENSOR_GASOLINA)
SENSOR_ITENS = 30  # até 30 em cada lista dos sensores novos, o formato da família
CONFERIR_SENSORES = 300  # 5 minutos
_sensores_lista = {"sig": None, "em": 0.0, "erro": False, "pub": set(), "visto": 0.0}
_sensores_trava = threading.Lock()


def estados_lista(cfg=None, of=None):
    """{entidade: corpo} dos dois sensores da lista. A melhor loja é a loja física acompanhada que tem preço de mais itens da lista e, entre
    elas, a de menor total; a economia é contra a média das lojas em cada item. A oferta liga com uma oferta das lojas acompanhadas que é
    um item da lista (ofertas_da_lista)."""
    cfg = config.ler_config() if cfg is None else cfg
    of = site_age.marca_sites_novos((data_files.ler_json(settings.OFERTAS, {}) or {}) if of is None else of)
    ordem, n_itens, info = offers.totais_por_loja(cfg, of)
    itens = [(config.nome_item(it), config.qtd_item(it)) for it in cfg.get("lista") or [] if config.nome_item(it)]
    attrs = {"friendly_name": "EconomIA: melhor loja", "icon": "mdi:store-check-outline", "atualizado": of.get("gerado_em")}
    if ordem:
        (r, t), seg = ordem[0], (ordem[1] if len(ordem) > 1 else None)
        melhor = {"state": info[r]["nome"], "attributes": dict(
            attrs, tipo=info[r]["tipo"], total=round(t["total"], 2), itens=t["itens"], faltam=len(itens) - t["itens"],
            economia=max(0.0, round(t["economia"], 2)), distancia_km=info[r]["dist"],
            segunda={"loja": info[seg[0]]["nome"], "total": round(seg[1]["total"], 2), "itens": seg[1]["itens"]} if seg else None)}
    else:
        melhor = {"state": "unknown", "attributes": dict(attrs, total=None, itens=0, faltam=len(itens))}
    achadas, com = offers.ofertas_da_lista(cfg, of)
    oferta = {"state": "on" if achadas else "off", "attributes": {
        "friendly_name": "EconomIA: oferta da lista", "icon": "mdi:sale" if achadas else "mdi:tag-outline",
        "itens": len(com), "maior_desconto": achadas[0]["desconto"] if achadas else None, "ofertas": achadas[:10]}}
    out = {"sensor.economia_melhor_loja": melhor, "binary_sensor.economia_oferta": oferta, SENSOR_REPOR: estado_hora_de_repor(cfg)}
    if fuel.postos_on(cfg):
        out[SENSOR_GASOLINA] = estado_gasolina(cfg=cfg)
    return out


def estado_hora_de_repor(cfg, hoje=None):
    """Os itens da Reposição na hora de repor que não estão na lista, a mesma conta do hora_de_repor do indicadores: o número no estado;
    itens (nome e desde quando), o mais antigo primeiro; proximos_7_dias (nome e quando), os que voltam na semana (no Agora da tela, eles
    entram no Para repor)."""
    hoje = hoje or dates.hoje_br()
    ate = (datetime.strptime(hoje, "%Y-%m-%d") + timedelta(days=7)).date().isoformat()
    na_lista = {text.norm(config.nome_item(i)) for i in cfg.get("lista") or [] if config.nome_item(i)}
    hora, prox = [], []
    for r in sorted(restock.itens_reposicao(cfg), key=lambda r: (restock.repor_proxima(r), text.norm(r["nome"]))):
        quando = restock.repor_proxima(r)
        if text.norm(r["nome"]) in na_lista or quando > ate:
            continue
        if quando <= hoje:
            hora.append({"nome": r["nome"], "desde": quando})
        else:
            prox.append({"nome": r["nome"], "quando": quando})
    return {"state": len(hora), "attributes": {
        "friendly_name": "EconomIA: hora de repor", "icon": "mdi:cart-arrow-down" if hora else "mdi:cart-check",
        "unit_of_measurement": "itens", "state_class": "measurement", "itens": hora[:SENSOR_ITENS], "proximos_7_dias": prox[:SENSOR_ITENS]}}


def estado_gasolina(hoje=None, cfg=None):
    """O preço médio da gasolina do mês na cidade da casa, o mesmo do gráfico Combustível; sem preço, unknown. R$/L sem device_class: o
    monetary do Home Assistant não aceita por litro. etanol, abasteca_com (pelo carro da casa, o ethanol.py) e
    variacao_mes (em %, contra o mês de antes; vazio sem ele)."""
    hoje = hoje or dates.hoje_br()
    serie = data_files.ler_json(numbers.COMB_MES, {}) or {}
    c = graficos.combustivel(serie if isinstance(serie, dict) else {}, hoje, ethanol.ethanol_limit(config.ler_config() if cfg is None else cfg))
    com = [x for x in c["meses"] if x["gasolina"]]
    var = None
    if len(com) >= 2 and c["meses"].index(com[-2]) == c["meses"].index(com[-1]) - 1:
        var = round((com[-1]["gasolina"] / com[-2]["gasolina"] - 1) * 100, 1)
    return {"state": round(c["gasolina"], 2) if c["gasolina"] else "unknown", "attributes": {
        "friendly_name": "EconomIA: gasolina", "icon": "mdi:gas-station", "unit_of_measurement": "R$/L", "state_class": "measurement",
        "etanol": round(c["etanol"], 2) if c["etanol"] else None,
        "abasteca_com": c["abasteca"],
        "variacao_mes": var}}


def publica_sensores_lista(forcar=False):
    if not home_assistant.token_ha():
        return
    with _sensores_trava:
        _publica_sensores_lista(forcar)


def _publica_sensores_lista(forcar):
    cfg = config.ler_config()
    if not options.sensores_ligados(cfg):
        return
    corpos = estados_lista(cfg)
    sig = json.dumps(corpos, sort_keys=True, ensure_ascii=False)
    if not forcar and sig == _sensores_lista["sig"] and time.time() - _sensores_lista["em"] < 900:
        return
    try:
        for ent, corpo in corpos.items():
            home_assistant.ha_api("POST", "/states/" + ent, corpo)
        # O que saiu da lista (a gasolina sem os Postos) sai do Home Assistant; forçado, também o que ficou de antes
        for ent in sorted(set(SENSORES_LISTA) - set(corpos)):
            if forcar or ent in _sensores_lista["pub"]:
                try:
                    home_assistant.ha_api("DELETE", "/states/" + ent)
                except settings.ErroBusca:
                    pass  # já não existia
        _sensores_lista.update(sig=sig, em=time.time(), erro=False, pub=set(corpos))
    except Exception as e:  # noqa: BLE001
        if not _sensores_lista["erro"]:
            settings.log(f"sensores da lista: {e}")
        _sensores_lista.update(sig=None, erro=True)


def sensores_mandados():
    """Os sensores que o app mandou e que o Home Assistant deve ter agora, em ordem alfabética."""
    return sorted(set(_sensores_lista["pub"]) | ({usage.SENSOR_USO} if usage._sensor_dia.get("uso") else set()))


def rodada_sensores(agora=None):
    """Uma volta do laço (a cada minuto): os sensores da lista que mudaram. O Home Assistant que reinicia esquece os sensores mandados pela
    API; a cada 5
     minutos, o primeiro dos mandados sumido (404) manda todos de novo na hora, sem esperar os 15 minutos."""
    agora = agora or time.time()
    if home_assistant.token_ha() and agora - _sensores_lista["visto"] >= CONFERIR_SENSORES:
        _sensores_lista["visto"] = agora
        pub = sensores_mandados()
        if pub:
            try:
                home_assistant.ha_api("GET", "/states/" + pub[0])
            except settings.ErroBusca as e:
                if isinstance(e.__cause__, urllib.error.HTTPError) and e.__cause__.code == 404:
                    _sensores_lista["sig"] = None
                    usage.publica_sensor_uso()  # o da IA (com ela ligada) e os da lista
                    return
    publica_sensores_lista()
