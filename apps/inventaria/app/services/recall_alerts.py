"""A conferência de recall sozinha, e o aviso."""
import json
import time
from datetime import datetime, timedelta

from ai import web_search
from data import files, store
from integrations import notify
from services import enabled, manual_recall, news_settings
import settings

# -- o aviso de um recall novo, no celular de quem recebe (o componente da família, como o das Novidades). O mesmo item nunca recebe dois:
# nem o mesmo recall duas vezes (busca.recall_novo), nem este e o de um recall das Novidades (avisos_itens no busca.json, RECALL_AVISO_DIAS)
def recall_avisados(de: str, agora: datetime | None = None) -> set[str]:
    """Os itens que receberam o aviso de um recall por `de` (recall ou novidades) nos últimos RECALL_AVISO_DIAS."""
    agora = agora or datetime.now()
    out = set()
    for iid, v in (manual_recall.busca_estado().get("avisos_itens") or {}).items():
        q = web_search._quando((v or {}).get("em")) if isinstance(v, dict) else None
        if q and v.get("de") == de and agora - q <= timedelta(days=manual_recall.RECALL_AVISO_DIAS):
            out.add(iid)
    return out


def recall_marcar_avisados(ids, de: str, agora: datetime | None = None):
    ids = [str(x) for x in ids if x]
    if not ids:
        return
    em = (agora or datetime.now()).isoformat(timespec="seconds")
    with manual_recall.BUSCA_LOCK:
        est = manual_recall.busca_estado()
        av = est.get("avisos_itens") if isinstance(est.get("avisos_itens"), dict) else {}
        for iid in ids:
            av[iid] = {"em": em, "de": de}
        for velho in sorted(av, key=lambda k: str((av[k] or {}).get("em") or ""))[:-500]:
            del av[velho]
        est["avisos_itens"] = av
        files.write_json_atomic(manual_recall.BUSCA_ARQ, est)


def recall_notice(nome: str, resumo: str, iid: str = "", test: bool = False) -> dict:
    """O aviso: "Geladeira: Risco no compressor…", que abre a página do item (o teste abre os Gráficos, com os Recalls)."""
    base = notify.ingress_path()
    link = (f"{base}/i/{iid}" if iid else f"{base}/graficos") if base else None
    msg = f"{nome}: {resumo or 'o fabricante chamou este modelo de volta.'}"
    return {"title": "InventarIA · ⚠️ Recall" + (" (teste)" if test else ""), "message": msg[:600], "link": link}


def send_recall_notice(nome: str, resumo: str, iid: str = "", who: str | None = None, test: bool = False) -> int:
    """Manda o aviso de recall para quem recebe (recall_para) ou, no Testar, para uma pessoa. Devolve quantos celulares."""
    phones = notify.news_phones(who) if who else notify.celulares_de(manual_recall.recall_para())
    data = {"tag": f"inventaria-recall-{iid or 'teste'}", "group": "inventaria", "channel": "Recalls", "notification_icon": "mdi:tag-outline"}
    return notify.ha_notify(phones, recall_notice(nome, resumo, iid, test), data, "aviso de recall")


def recall_conferir(agora: datetime | None = None) -> int:
    """A conferência de recall (a cada N dias, no horário): os itens com marca e modelo cuja resposta passou do A cada (ou nunca conferidos), um por
    marca e modelo, até N buscas por mês (as que deram erro também contam). Sem erro, ela fica como feita (recall_ultima); o recall novo vai para
    o celular de quem recebe. Devolve quantas deram certo."""
    if not manual_recall.recall_ligado():
        return 0
    agora = agora or datetime.now()
    mes = agora.strftime("%Y-%m")
    with manual_recall.BUSCA_LOCK:
        est = manual_recall.busca_estado()
    feitos = int(((est.get("meses") or {}).get(mes)) or 0)
    with store.STORE.lock:
        _rooms, pat = enabled.visible_data(consumiveis=False)
        pat = json.loads(json.dumps([i for i in pat if i.get("brand") and i.get("model")]))
    certos, erro, novos = 0, False, []
    for it in web_search.a_conferir(pat, est, agora, manual_recall.recall_max() - feitos, news_settings.folga_dias(manual_recall.recall_every())):
        k = web_search.chave_de(it.get("brand"), it.get("model"))
        with manual_recall.BUSCA_LOCK:
            est = manual_recall.busca_estado()
            antes = (est.get("cache") or {}).get(k)
            meses = est.setdefault("meses", {})
            meses[mes] = int(meses.get(mes) or 0) + 1
            for velho in sorted(meses)[:-12]:
                del meses[velho]
            files.write_json_atomic(manual_recall.BUSCA_ARQ, est)
        try:
            out = manual_recall.buscar_manual(it, de_novo=True, agora=agora)
        except settings.ApiError as e:
            settings.log.info("conferência de recall: %s", e.msg)
            erro = True
            break  # o limite, a central: tenta de novo daqui a 6 horas
        certos += 1
        with manual_recall.BUSCA_LOCK:
            est = manual_recall.busca_estado()
            if web_search.recall_novo(est, k, antes, out.get("r") or {}):
                novos.append((k, (out.get("r") or {}).get("recall") or {}))
            files.write_json_atomic(manual_recall.BUSCA_ARQ, est)
    if not erro:
        with manual_recall.BUSCA_LOCK:
            est = manual_recall.busca_estado()
            est["recall_ultima"] = agora.isoformat(timespec="seconds")
            files.write_json_atomic(manual_recall.BUSCA_ARQ, est)
    if novos and manual_recall.recall_aviso() and manual_recall.recall_para():
        recall_avisar(novos, pat, agora)
    return certos


def recall_avisar(novos, itens, agora: datetime | None = None) -> int:
    """Um aviso por recall novo, com o nome do item (e dos iguais a ele) e o resumo; fica de fora o item que o recall das
    Novidades já avisou. Devolve quantos avisos foram."""
    ja = recall_avisados("novidades", agora)
    n = 0
    for k, rec in novos:
        alvo = [i for i in itens if web_search.chave_de(i.get("brand"), i.get("model")) == k]
        if not alvo or all(i["id"] in ja for i in alvo):
            continue
        nomes = [i["name"] for i in alvo]
        nome = nomes[0] if len(nomes) == 1 else f"{', '.join(nomes[:-1])} e {nomes[-1]}"
        try:
            send_recall_notice(nome, str(rec.get("resumo") or ""), alvo[0]["id"])
        except settings.ApiError as e:
            settings.log.warning("aviso de recall: %s", e.msg)
            continue
        recall_marcar_avisados([i["id"] for i in alvo], "recall", agora)
        n += 1
    return n


def recall_na_hora(agora: datetime) -> bool:
    """Está na hora da conferência de recall? A cada N dias, no horário (hora local): N dias depois do dia da última que
    terminou, a partir do horário; nunca feita, hoje a partir do horário. Depois de uma tentativa, espera 6 horas."""
    if not manual_recall.recall_ligado() or store.STORE.ruim:
        return False
    est = manual_recall.busca_estado()
    tent = web_search._quando(est.get("recall_tentativa"))
    if tent and agora - tent < timedelta(hours=6):
        return False
    h, m = (int(x) for x in manual_recall.recall_hora().split(":"))
    last = web_search._quando(est.get("recall_ultima"))
    dia = (last.date() + timedelta(days=manual_recall.recall_every())) if last else agora.date()
    return agora >= datetime(dia.year, dia.month, dia.day, h, m)


def recall_tick(agora: datetime | None = None) -> int:
    """Na hora: marca a tentativa e confere."""
    agora = agora or datetime.now()
    if not recall_na_hora(agora):
        return 0
    with manual_recall.BUSCA_LOCK:
        est = manual_recall.busca_estado()
        est["recall_tentativa"] = agora.isoformat(timespec="seconds")
        files.write_json_atomic(manual_recall.BUSCA_ARQ, est)
    return recall_conferir(agora)


def recall_loop():
    while True:
        time.sleep(manual_recall.RECALL_TICK)
        try:
            recall_tick()
        except Exception:  # noqa: BLE001
            settings.log.exception("conferência de recall")
