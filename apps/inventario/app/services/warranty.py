"""A garantia dos itens, o prazo de devolver e o aviso."""
import json
import os
import threading
import time
from datetime import date, datetime, timedelta

from services import devolucao
from services import graficos
from data import files, store
from helpers import dates, text
from integrations import notify, sensors
from services import enabled, news, news_settings
import settings


def garantia_enabled() -> bool:
    """Controlar garantia, em Opções. Numa
    instalação nova começa desligada (o seed grava); uma casa que já usava, sem a chave gravada, fica como estava, ligada.
    Desligada, a Garantia até some da tela, da IA e do CorrerIA; a data gravada fica guardada."""
    return store.STORE.settings.get("garantia") is not False


def warranty_days(it, hoje=None):
    """Quantos dias faltam para a garantia acabar (negativo: já acabou); None sem garantia ou com a opção desligada."""
    if not garantia_enabled():
        return None
    w = garantia_ate(it)
    try:
        return (date.fromisoformat(w) - (hoje or news.news_today())).days
    except ValueError:
        return None


def cartao_on() -> bool:
    """IN-P01: a Garantia do cartão (Integrações › GerencIA), que precisa do Controlar garantia."""
    return garantia_enabled() and store.STORE.settings.get("garantia_cartao") is True


def cartao_de(it) -> dict:
    """O cartão com garantia a mais em que o item foi comprado; {} sem ele, sem a garantia do fabricante ou com a chave desligada."""
    c = (it or {}).get("card")
    return c if isinstance(c, dict) and c.get("ate") and cartao_on() else {}


def garantia_ate(it) -> str:
    """Até quando vai a garantia do item: a do fabricante ou, com o bilhete emitido, a do cartão."""
    c = cartao_de(it)
    return c["ate"] if c.get("bilhete") else str((it or {}).get("warranty") or "")


def bilhete_falta(it, hoje=None) -> bool:
    """Dá para emitir o bilhete do cartão (só antes do defeito e com a garantia do fabricante valendo), e ninguém marcou que emitiu."""
    c = cartao_de(it)
    return bool(c) and not c.get("bilhete") and str(it.get("warranty") or "") >= (hoje or news.news_today()).isoformat()


def prazo_devolver(it, hoje=None):
    """IN-S01: (tipo, até, dias) do prazo que vale agora num item comprado pela internet (devolucao.prazo); None sem ele ou
    com Controlar garantia desligado."""
    return devolucao.prazo((it or {}).get("arrived"), it.get("warranty"), hoje or news.news_today()) if it and garantia_enabled() else None


# ---- IN-R01: Avisar a garantia que vence (Opções › Garantia), no componente dos outros avisos (a chave, desligada de
# início, o horário e quem recebe) e sem a IA. Uma conferência por dia, a partir do horário, e uma mensagem só com todas as que
# entraram nos últimos GAR_LOGO dias. /data/garantias.json guarda o dia da última conferência e a data de cada garantia já
# avisada: a mesma não avisa duas vezes, nem depois de reiniciar (com outra data na ficha, avisa de novo). O Começar do zero
# não mexe nele: na volta da versão de antes, os mesmos itens não avisam outra vez.
GARANTIAS_ARQ = os.path.join(settings.DATA_DIR, "garantias.json")
DEVOLVER_ARQ = os.path.join(settings.DATA_DIR, "devolver.json")  # O mesmo, do Avisar o prazo de devolver (a data é o último dia)
GARANTIAS_NOMES = 6  # os nomes que cabem na mensagem; o resto vira «mais N»
GARANTIAS_LOCK = threading.Lock()


def garantia_aviso() -> bool:
    return garantia_enabled() and store.STORE.settings.get("garantia_aviso") is True


def devolver_aviso() -> bool:
    return garantia_enabled() and store.STORE.settings.get("devolver_aviso") is True


def garantia_hora() -> str:
    return news_settings.hora_de("garantia_hora")


def garantia_para() -> list[str]:
    return news_settings.pessoas_de("garantia_para")


def garantia_notice(itens, hoje, test: bool = False) -> dict:
    """O aviso: "Geladeira: a garantia acaba em 19/01/2027.", que abre a ficha; com mais de uma, "3 garantias acabam logo: …",
    que abre o Agora (as mesmas linhas, no cartão Garantias vencendo)."""
    def quando(it):
        n = (date.fromisoformat(it["warranty"]) - hoje).days
        return "hoje" if n == 0 else "amanhã" if n == 1 else f"em {dates.dia_br(it['warranty'])}"
    nome = lambda it: " ".join(str(it.get("name") or "").split())[:60] or "Sem nome"  # noqa: E731
    base, n = notify.ingress_path(), len(itens)
    if n == 1:
        msg = f"{nome(itens[0])}: a garantia acaba {quando(itens[0])}."
    else:
        datas = {it["warranty"] for it in itens}
        nomes = [nome(it) if len(datas) == 1 else f"{nome(it)} {quando(it)}" for it in itens[:GARANTIAS_NOMES]] + ([f"mais {n - GARANTIAS_NOMES}"] if n > GARANTIAS_NOMES else [])
        # (não o lista_e: dois itens com o mesmo nome são duas garantias)
        msg = f"{n} garantias acabam {quando(itens[0]) if len(datas) == 1 else 'logo'}: {', '.join(nomes[:-1])} e {nomes[-1]}."
    link = f"{base}/i/{itens[0]['id']}" if n == 1 and itens[0].get("id") else f"{base}/agora"
    return {"title": "InventarIA · 📅 Garantia" + (" (teste)" if test else ""), "message": msg, "link": link if base else None}


def devolver_logo(hoje, ate_dias: int = devolucao.AVISA) -> list[tuple[int, dict]]:
    """IN-S01: [(quantos dias faltam, o item, com o até no devolver)] do que ainda dá para devolver nos próximos dias, o que
    acaba primeiro antes: o aviso no celular (o Agora da tela mostra os 7 dias)."""
    with store.STORE.lock:
        com = [(p[2], {**it, "devolver": p[1]}) for it in enabled.visible_data(consumiveis=False)[1] for p in [prazo_devolver(it, hoje)]
               if p and p[0] == "devolver" and p[2] <= ate_dias]
        return json.loads(json.dumps(sorted(com, key=lambda x: (x[0], text.fold(x[1].get("name") or "")))))


def devolver_notice(itens, hoje, test: bool = False) -> dict:
    """O aviso: "Fone: dá para devolver até amanhã.", que abre a ficha; com mais de um, "Dá para devolver: Fone até hoje e …", que
    abre o Agora."""
    def quando(it):
        n = (date.fromisoformat(it["devolver"]) - hoje).days
        return "até hoje" if n == 0 else "até amanhã" if n == 1 else f"até {dates.dia_br(it['devolver'])}"
    nome = lambda it: " ".join(str(it.get("name") or "").split())[:60] or "Sem nome"  # noqa: E731
    base, n = notify.ingress_path(), len(itens)
    if n == 1:
        msg = f"{nome(itens[0])}: dá para devolver {quando(itens[0])}."
    else:
        nomes = [f"{nome(it)} {quando(it)}" for it in itens[:GARANTIAS_NOMES]] + ([f"mais {n - GARANTIAS_NOMES}"] if n > GARANTIAS_NOMES else [])
        msg = f"Dá para devolver: {', '.join(nomes[:-1])} e {nomes[-1]}."
    link = f"{base}/i/{itens[0]['id']}" if n == 1 and itens[0].get("id") else f"{base}/agora"
    return {"title": "InventarIA · 📦 Devolução" + (" (teste)" if test else ""), "message": msg, "link": link if base else None}


def send_devolver_notice(itens, hoje, who: str | None = None, test: bool = False) -> int:
    phones = notify.news_phones(who) if who else notify.celulares_de(garantia_para())
    data = {"tag": f"inventaria-devolver-{'teste' if test else hoje.isoformat()}", "group": "inventaria", "channel": "Garantias", "notification_icon": "mdi:tag-outline"}
    return notify.ha_notify(phones, devolver_notice(itens, hoje, test), data, "aviso de devolução")


def send_garantia_notice(itens, hoje, who: str | None = None, test: bool = False) -> int:
    """Manda para quem recebe (garantia_para) ou, no Testar, para uma pessoa. Devolve quantos celulares."""
    phones = notify.news_phones(who) if who else notify.celulares_de(garantia_para())
    # uma mensagem por dia no celular: a de hoje não apaga a de ontem
    data = {"tag": f"inventaria-garantias-{'teste' if test else hoje.isoformat()}", "group": "inventaria", "channel": "Garantias", "notification_icon": "mdi:tag-outline"}
    return notify.ha_notify(phones, garantia_notice(itens, hoje, test), data, "aviso de garantia")


def r_garantias_notify_test(h, query):
    """Testar no meu celular, embaixo do Avisar a garantia que vence e do Avisar o prazo de devolver (só com ele, o dele)."""
    hoje = news.news_today()
    if devolver_aviso() and not garantia_aviso():
        exemplo = {"id": "", "name": "Fone de exemplo", "devolver": (hoje + timedelta(days=devolucao.AVISA)).isoformat()}
        h.send_json({"ok": True, "sent": send_devolver_notice([exemplo], hoje, who=notify.pessoa_da_tela(h)["id"], test=True)})
        return
    exemplo = {"id": "", "name": "Geladeira de exemplo", "warranty": (hoje + timedelta(days=graficos.GAR_LOGO)).isoformat()}
    h.send_json({"ok": True, "sent": send_garantia_notice([exemplo], hoje, who=notify.pessoa_da_tela(h)["id"], test=True)})


def _uma_vez_por_dia(arq, logo, ate, manda, agora) -> int:
    """Uma vez por dia, a partir do horário: os itens do logo(hoje) que ninguém avisou, numa mensagem só (manda). Sem mandar (o Home
    Assistant fora do ar), nada é marcado, e o próximo tique tenta de novo. Devolve quantos foram na mensagem."""
    if not garantia_para() or store.STORE.ruim or agora.strftime("%H:%M") < garantia_hora():
        return 0
    hoje, dia = agora.date(), agora.date().isoformat()
    est = files.read_json_ok(arq, {})
    if isinstance(est, dict) and est.get("dia") == dia:
        return 0

    def avisadas(est):
        return est["avisadas"] if isinstance(est, dict) and isinstance(est.get("avisadas"), dict) else {}
    novas = [it for _n, it in logo(hoje) if avisadas(est).get(it["id"]) != it[ate]]
    if novas:
        manda(novas, hoje)
    with GARANTIAS_LOCK:
        ja = {k: v for k, v in avisadas(files.read_json_ok(arq, {})).items() if isinstance(v, str) and v >= dia}  # a que já acabou não volta para a lista
        files.write_json_atomic(arq, {"dia": dia, "avisadas": {**ja, **{it["id"]: it[ate] for it in novas}}})
    return len(novas)


def garantias_tick(agora: datetime | None = None) -> int:
    """As garantias que entraram nos GAR_LOGO dias."""
    agora = agora or datetime.combine(news.news_today(), datetime.now().time())
    return _uma_vez_por_dia(GARANTIAS_ARQ, sensors.garantias_logo, "warranty", send_garantia_notice, agora) if garantia_aviso() else 0


def devolver_tick(agora: datetime | None = None) -> int:
    """O que só dá para devolver até daqui a devolucao.AVISA dias."""
    agora = agora or datetime.combine(news.news_today(), datetime.now().time())
    return _uma_vez_por_dia(DEVOLVER_ARQ, devolver_logo, "devolver", send_devolver_notice, agora) if devolver_aviso() else 0


def garantias_loop():
    while True:
        time.sleep(settings.NEWS_TICK)
        for tick, nome in ((garantias_tick, "garantia"), (devolver_tick, "devolução")):
            try:
                tick()
            except settings.ApiError as e:
                settings.log.info("aviso de %s: %s", nome, e.msg)
            except Exception:  # noqa: BLE001
                settings.log.exception("aviso de %s", nome)
