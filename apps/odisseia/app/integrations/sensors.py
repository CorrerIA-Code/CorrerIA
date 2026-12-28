"""O que o app publica no Home Assistant: os sensores e a agenda do que sai."""
import http.client
import json
import os
import threading
import time
import urllib.request
from datetime import datetime, timedelta

from integrations import avisos
from ai import ia as IA
from services import regras as R
from data import store
from integrations import home_assistant
from services import prices
import settings
from shared import arquivos

# ---------------------------------------------------------------- Sensores no Home Assistant: com Integrações › Sensores ligado, publicados pela API
# REST a cada mudança (e a cada 15 minutos, para voltarem depois de o Home Assistant reiniciar); desligado, saem uma vez.
SENSORES = ("sensor.odisseia_quero_ver", "sensor.odisseia_em_andamento", "sensor.odisseia_proximo_episodio",
            "sensor.odisseia_proximo_jogo", "sensor.odisseia_concluidos_no_mes", "sensor.odisseia_sai_hoje",
            "binary_sensor.odisseia_promocao")
# Pub, os que foram ao Home Assistant na última vez; visto, quando o laço conferiu se ainda estão lá (SE-VA2)
_sensores = {"sig": None, "em": 0.0, "tirados": set(), "pub": set(), "visto": 0.0}
SENSOR_SAI_HOJE = "sensor.odisseia_sai_hoje"
SENSOR_PROMOCAO = "binary_sensor.odisseia_promocao"
SENSOR_ITENS = 30  # até 30 em cada lista dos sensores novos, o formato da família
CONFERIR_SENSORES = 300  # 5 minutos
_sensores_trava = threading.Lock()


def ep_de(t, hoje):
    """O episódio que sai, «T1 E5», ou "" num filme e num jogo."""
    p = R.episodio_de(t, hoje) if t["tipo"] == "serie" else None
    return R.ep_txt(p["temp"], p["ep"]) if p else ""


def estados_sensores(d, hoje=None):
    """O estado de cada sensor, pelos tipos ligados (um tipo desligado não entra nas contas)."""
    hoje = (hoje or datetime.now().date()).isoformat()
    lig = R.tipos_ligados(d)
    # Sem guardar o que foi concluído, o que foi concluído fica de fora; O episódio de hoje, mesmo já saído
    ts = [dict(t, proximo=R.episodio_de(t, hoje)) if t["tipo"] == "serie" else t for t in R.visiveis(d)]
    quero = [t for t in ts if t["situacao"] == "quero"]
    vendo = [t for t in ts if R.em_andamento(t)]
    # As séries em Visto também, como os Novos episódios do Agora e a ferramenta agora
    eps = sorted((t for t in ts if t["tipo"] == "serie" and t.get("proximo") and t["proximo"]["data"] >= hoje),
                 key=lambda t: (t["proximo"]["data"], t["nome"]))
    jogos = sorted((t for t in ts if t["tipo"] == "jogo" and t["situacao"] == "quero" and t.get("data") and t["data"] >= hoje), key=lambda t: t["data"])
    mes = [t for t in ts if t["situacao"] == "visto" and (t.get("visto_em") or "")[:7] == hoje[:7]]
    por_tipo = lambda xs: {R.PLURAIS[k]: sum(1 for t in xs if t["tipo"] == k) for k in R.TIPOS if k in lig}  # noqa: E731
    e = eps[0] if eps else None
    j = jogos[0] if jogos else None
    sens = {
        "sensor.odisseia_quero_ver": {"state": len(quero), "attributes": {
            "friendly_name": "OdisseIA: quero ver", "icon": "mdi:playlist-play", "unit_of_measurement": "títulos", "state_class": "measurement",
            **por_tipo(quero), "titulos": [t["nome"] for t in quero[:20]]}},
        "sensor.odisseia_em_andamento": {"state": len(vendo), "attributes": {
            "friendly_name": "OdisseIA: séries em andamento", "icon": "mdi:television-play", "unit_of_measurement": "séries", "state_class": "measurement",
            "series": [{"nome": t["nome"], "parou": R.ep_txt(t["temp"], t["ep"])} for t in vendo[:20]]}},
        "sensor.odisseia_proximo_episodio": {"state": e["proximo"]["data"] if e else "unknown", "attributes": {
            "friendly_name": "OdisseIA: próximo episódio", "icon": "mdi:calendar-star", "device_class": "date",
            "serie": e["nome"] if e else None, "episodio": R.ep_txt(e["proximo"]["temp"], e["proximo"]["ep"]) if e else None,
            "titulo": (e["proximo"].get("nome") or None) if e else None,
            "proximos": [{"serie": t["nome"], "episodio": R.ep_txt(t["proximo"]["temp"], t["proximo"]["ep"]), "data": t["proximo"]["data"]} for t in eps[:10]]}},
        "sensor.odisseia_proximo_jogo": {"state": j["data"] if j else "unknown", "attributes": {
            "friendly_name": "OdisseIA: próximo jogo", "icon": "mdi:gamepad-variant", "device_class": "date",
            "jogo": j["nome"] if j else None, "plataformas": (j.get("plataformas") or [])[:6] if j else [],
            "proximos": [{"jogo": t["nome"], "data": t["data"]} for t in jogos[:10]]}},
        "sensor.odisseia_concluidos_no_mes": {"state": len(mes), "attributes": {
            "friendly_name": "OdisseIA: concluídos no mês", "icon": "mdi:check-decagram", "unit_of_measurement": "títulos", "state_class": "measurement",
            **por_tipo(mes), "titulos": [t["nome"] for t in mes[:20]]}},
    }
    # Os episódios (das mesmas séries do próximo episódio) e os jogos de Quero jogar que saem hoje, todos (o proximo_episodio só vê o primeiro); E os
    # filmes que estreiam hoje
    sai = [{"titulo": t["nome"], "episodio": ep_de(t, hoje) or None, "tipo": t["tipo"]} for _, t in R.saem(d, hoje)]
    sens[SENSOR_SAI_HOJE] = {"state": len(sai), "attributes": {
        "friendly_name": "OdisseIA: sai hoje", "icon": "mdi:calendar-star" if sai else "mdi:calendar-blank", "unit_of_measurement": "itens",
        "state_class": "measurement", "itens": sai[:SENSOR_ITENS]}}
    if R.precos_ligados(d):  # SE-OD2: os jogos em promoção, com o Menor preço ligado
        promo = promocoes(d)
        sens[SENSOR_PROMOCAO] = {"state": "on" if promo else "off", "attributes": {
            "friendly_name": "OdisseIA: jogo em promoção", "icon": "mdi:sale" if promo else "mdi:tag-outline",
            "quantidade": len(promo), "itens": promo[:SENSOR_ITENS]}}
    for ent in sensores_fora(d):
        sens.pop(ent, None)
    return sens


def promocoes(d):
    """0.63.0 (SE-OD2): os jogos que a casa quer em promoção, os mesmos do aviso (Quero jogar e a lista de desejos da Steam;
    precos_estado), o maior desconto primeiro: [{nome, loja, preco, moeda, desconto}]."""
    est = prices.precos_estado(d)
    lista = [{"nome": v["nome"], "loja": a.get("loja") or "", "preco": a["valor"], "moeda": a.get("moeda") or "BRL", "desconto": a.get("corte") or 0}
             for v in est["jogos"].values() if v["promo"] for a in [v["atual"]]]
    return sorted(lista, key=lambda x: (-x["desconto"], R.sem_acento(x["nome"])))


def sensores_fora(d):
    """Os sensores do que está desligado, que saem do Home
    Assistant (antes ficavam «unknown»): os das séries, o dos jogos e, sem guardar o que foi concluído, o dos
    concluídos. O Quero ver fica: sempre há um tipo ligado."""
    lig = R.tipos_ligados(d)
    return ([] if "serie" in lig else ["sensor.odisseia_em_andamento", "sensor.odisseia_proximo_episodio"]) + \
        ([] if "jogo" in lig else ["sensor.odisseia_proximo_jogo"]) + ([] if R.guarda_concluidos(d) else [SENSOR_CONCLUIDOS]) + \
        ([] if {"serie", "jogo", "filme"} & set(lig) else [SENSOR_SAI_HOJE]) + ([] if R.precos_ligados(d) else [SENSOR_PROMOCAO])


def publicar_sensores(forcar=False):
    """Manda os sensores que mudaram (ligado e dentro do Home Assistant). Devolve quantos foram."""
    if not settings.TOKEN:
        return 0
    with _sensores_trava:
        d = store.ler()
        if not d["ajustes"]["sensores"]:
            return 0
        corpos = estados_sensores(d)
        sig = json.dumps(corpos, sort_keys=True, ensure_ascii=False)
        if not forcar and sig == _sensores["sig"] and time.time() - _sensores["em"] < 900:
            return 0
        try:
            for ent, corpo in corpos.items():
                home_assistant.ha_post("/states/" + ent, corpo, timeout=10)
            # O que acabou de desligar (ou já estava, ao começar) sai do Home Assistant, uma vez
            fora = set(sensores_fora(d))
            for ent in sorted(fora - _sensores["tirados"]):
                _apagar_estado(ent)
            _sensores.update(sig=sig, em=time.time(), tirados=fora, pub=set(corpos))
            return len(corpos)
        except IA.ErroIA as e:
            settings.log("Sensores:", getattr(e, "detalhe", e))
            _sensores.update(sig=None)
            return 0


def rodada_sensores(agora=None):
    """Uma volta do laço (a cada minuto). 0.63.0 (sensores.md, SE-VA2, como o rodada_sensores do CorrerIA 1.138.0): o Home
    Assistant que reinicia esquece os sensores mandados pela API; a cada 5 minutos, o primeiro dos mandados (em ordem
    alfabética) sumido (404) manda todos de novo na hora, sem esperar os 15 minutos."""
    agora = agora or time.time()
    forcar = False
    if settings.TOKEN and agora - _sensores["visto"] >= CONFERIR_SENSORES:
        _sensores["visto"] = agora
        if _sensores["pub"]:
            try:
                home_assistant.ha_get("/states/" + sorted(_sensores["pub"])[0])
            except urllib.error.HTTPError as e:
                forcar = e.code == 404
            except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
                pass  # fora do ar: a volta seguinte vê
    publicar_sensores(forcar)


SENSOR_CONCLUIDOS = "sensor.odisseia_concluidos_no_mes"


def _apagar_estado(ent):
    req = urllib.request.Request(settings.HA_API + "/states/" + ent, method="DELETE", headers={"Authorization": f"Bearer {settings.TOKEN}"})
    try:
        urllib.request.urlopen(req, timeout=10).read()
    except (urllib.error.URLError, http.client.HTTPException, OSError):
        pass  # já não existia, ou o Home Assistant está fora


def remover_sensores(quais=None):
    if not settings.TOKEN:
        return
    with _sensores_trava:
        _sensores.update(sig=None, em=0.0, tirados=set(), pub=set())
        for ent in quais or SENSORES:
            _apagar_estado(ent)


def sensores_depois(d):
    """Depois de gravar: publica em segundo plano (a resposta da tela não espera o Home Assistant)."""
    if settings.TOKEN and (d.get("ajustes") or {}).get("sensores") is True:
        threading.Thread(target=publicar_sensores, daemon=True).start()


# ---------------------------------------------------------------- O que sai, na agenda da casa
INTEGRACAO_ARQ = os.path.join(settings.SHARE_DIR, "integracao.json")
AGENDA_DIAS = 30
_agenda = {"corpo": None}


def agenda_corpo(d, hoje):
    """O que sai de hoje até 30 dias à frente, como a CronologIA lê (lib/odisseia.js). quem: os nomes, com o Marcar quem vê."""
    nomes = {p["id"]: p["nome"] for p in home_assistant.pessoas()} if d["ajustes"]["quem"] else {}
    ate = (datetime.fromisoformat(hoje) + timedelta(days=AGENDA_DIAS)).date().isoformat()
    saem = []
    for dia, t in R.saem(d, hoje, ate):
        e = R.episodio_de(t, hoje) if t["tipo"] == "serie" else None
        saem.append({"id": t["id"], "tipo": t["tipo"], "titulo": t["nome"], "episodio": R.ep_txt(e["temp"], e["ep"]) if e else "", "dia": dia,
                     "quem": [nomes[p] for p in t["quem"] if p in nomes]})
    painel = avisos.endereco_app()
    return {"app": "odisseia", "nome": "OdisseIA", "versao": settings.VERSAO, "painel": painel + "/" if painel else None, "saem": saem}


def publicar_agenda():
    """Grava share/odisseia/integracao.json (600) quando algo mudou. É a CronologIA que liga e lê, de minuto em minuto."""
    d = store.ler()
    if isinstance(d, store._NaoAbriu):
        return
    corpo = agenda_corpo(d, settings.agora_iso()[:10])
    if corpo == _agenda["corpo"] and os.path.exists(INTEGRACAO_ARQ):
        return
    arquivos.gravar(INTEGRACAO_ARQ, json.dumps(dict(corpo, gravado_em=datetime.now().astimezone().isoformat(timespec="seconds")), ensure_ascii=False, indent=1), 0o600)
    _agenda["corpo"] = corpo


def laco_sensores():
    while True:
        try:
            publicar_agenda()  # Logo ao abrir, e de minuto em minuto
        except Exception as e:  # noqa: BLE001 (o laço nunca para)
            settings.log("Agenda da casa:", e)
        time.sleep(60)
        try:
            rodada_sensores()
        except Exception as e:  # noqa: BLE001 (o laço nunca para)
            settings.log("Sensores:", e)
