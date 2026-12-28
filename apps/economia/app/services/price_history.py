"""O histórico de preços, e o Espere: costuma baixar."""
import os

from services import baixas
from data import config, documents, export, files as data_files
from helpers import dates, money, text
from integrations import inventory, purchases
from services import price_drop, restock, shopping_list
import settings
from shared import arquivos

# ---------- histórico de preços ----------. A cada busca gravada, o menor preço de cada item da lista fica guardado, um por dia
# (/data/precos_dia.json: {produto sem acento: {nome, dias: {AAAA-MM-DD: [preço, loja]}}}), para saber se o preço de hoje é bom de verdade. Começa a
# contar da 1.58.0: antes não havia preço guardado.
PRECOS_DIA = os.path.join(settings.DATA, "precos_dia.json")
PRECOS_DIAS_MAX = 400
PRECOS_ITENS_MAX = 600


def anotar_precos(cfg=None, of=None, hoje=None):
    """O menor preço de hoje de cada item da lista entra no histórico (o do dia fica com o menor visto no dia). Só o preço visto hoje: o da loja que
    não respondeu e o do item que não foi buscado são de outro dia."""
    quando, hoje = (f"{hoje}T12:00:00-03:00", hoje) if hoje else (dates.agora(), dates.hoje_br())
    of = dict((data_files.ler_json(settings.OFERTAS, {}) or {}) if of is None else of, gerado_em=quando)
    itens = [dict(i, mais_barato=price_drop._mais_barato_de_agora(i), precos=[p for p in i["precos"] if not p.get("visto")]) for i in export.dados_lista(cfg, of)[0]]
    with arquivos.trava(PRECOS_DIA):  # a revisão completa: ler, mudar e gravar de uma vez só
        return _anotar_precos(itens, hoje)


def _anotar_precos(itens, hoje):
    hist = data_files.ler_json(PRECOS_DIA, {}) or {}
    if not isinstance(hist, dict):
        hist = {}
    mudou = False
    for i in itens:
        mb = i.get("mais_barato")
        k = text.norm(i["produto"])
        h = hist.get(k) if isinstance(hist.get(k), dict) else {}
        dias = h.get("dias") if isinstance(h.get("dias"), dict) else {}
        ja = dias.get(hoje)
        # O de hoje era de um site que se soube novo só depois: sai, e entra o menor dos outros
        if isinstance(ja, list) and len(ja) > 1 and any(p.get("site_novo") and str(p.get("loja") or "")[:60] == ja[1] for p in i.get("precos") or [] if isinstance(p, dict)):
            ja, mudou = None, True
            del dias[hoje]
            if not dias:
                hist.pop(k, None)
        if not mb or not money.numero(mb.get("preco")):
            continue
        if isinstance(ja, list) and ja and money.numero(ja[0]) and ja[0] <= mb["preco"]:
            continue
        # E a média das lojas do mesmo tamanho (sem os à parte), para a Economia de verdade dos Gráficos
        cmp_ = [money.numero(p.get("preco")) for p in i.get("precos") or [] if isinstance(p, dict) and not p.get("a_parte") and money.numero(p.get("preco"))]
        dias[hoje] = [round(float(mb["preco"]), 2), str(mb.get("loja") or "")[:60]] + ([round(sum(cmp_) / len(cmp_), 2)] if len(cmp_) > 1 else [])
        hist[k] = {"nome": str(i["produto"])[:120], "dias": {d: dias[d] for d in sorted(dias)[-PRECOS_DIAS_MAX:]}}
        mudou = True
    if mudou:
        if len(hist) > PRECOS_ITENS_MAX:  # saem os que não têm preço há mais tempo
            for k in sorted(hist, key=lambda x: max(hist[x]["dias"]))[:len(hist) - PRECOS_ITENS_MAX]:
                del hist[k]
        data_files.gravar_json(PRECOS_DIA, hist)
    return mudou


def precos_da_tela(cfg=None, dias=120):
    """O histórico de preços dos itens da lista, para o gráfico de cada item: {produto sem acento: [[AAAA-MM-DD, preço,
    loja],...]}, os últimos dias, só de quem tem dois ou mais."""
    cfg = config.config_cru() if cfg is None else cfg
    hist = data_files.ler_json(PRECOS_DIA, {}) or {}
    out = {}
    for i in (cfg.get("lista") or []) if isinstance(hist, dict) else []:
        k = text.norm(config.nome_item(i)) if config.nome_item(i) else ""
        r = _resumo_precos(hist[k]) if k and isinstance(hist.get(k), dict) else None
        if r and len(r[0]) >= 2:
            out[k] = [list(x) for x in r[0][-dias:]]
    return out


def _resumo_precos(h):
    """(dias em ordem [(data, preço, loja)], menor, maior, média) de um item do histórico; None sem preço nenhum."""
    dias = sorted((d, v[0], v[1] if len(v) > 1 else "") for d, v in (h.get("dias") or {}).items()
                  if dates.data_ok(d) and isinstance(v, list) and v and money.numero(v[0]))
    if not dias:
        return None
    ps = [p for _, p, _ in dias]
    return dias, min(dias, key=lambda x: x[1]), max(dias, key=lambda x: x[1]), round(sum(ps) / len(ps), 2)


# ---------- Espere: costuma baixar ----------
# De quanto em quanto tempo o preço de cada item da lista cai (a conta, no baixas.py), do histórico de preços daqui: sem rede, sem IA e
# sem chave, porque só aparece com três baixas ou mais guardadas. O Dá para esperar só com a prova de que há em casa: a última compra
# anotada ou o Dura até do InventarIA. O desde da Reposição não serve: o Pôr na lista do que acabou também recomeça de hoje.
_BAIXAS = {"m": None, "de": {}}  # o que já foi contado, até o precos_dia.json mudar ou o dia virar


def _baixas_de(nomes, hoje):
    """{nome sem acento: a conta do baixas.py ou None}."""
    vez = documents.BANCO.vez("precos_dia")
    if not vez:
        return {}
    m, ks = (vez, hoje), {text.norm(n) for n in nomes}
    de = _BAIXAS["de"] if _BAIXAS["m"] == m else {}
    if ks - set(de):
        hist = data_files.ler_json(PRECOS_DIA, {}) or {}
        hist = hist if isinstance(hist, dict) else {}
        de = dict(de, **{k: baixas.conta(hist[k].get("dias"), hoje) if isinstance(hist.get(k), dict) else None for k in ks - set(de)})
        _BAIXAS.update(m=m, de=de)
    return {k: de.get(k) for k in ks}


def _tem_ate(cfg, item, reps):
    """Até quando dura o que há em casa de um item da lista: o Dura até do InventarIA, no que veio de lá; senão, a última compra mais o A
    cada da Reposição. None sem a Reposição ou sem saber quando foi comprado. A mesma conta da página (temAte)."""
    r = purchases._repor_do_nome(cfg, reps, config.nome_item(item))
    if not r:
        return None
    lido = inventory._inv_lido() if r.get("origem") == "inventario" else None
    c = purchases.consumivel_de(r["nome"], lido["itens"]) if lido else None
    if c and dates.data_ok(c.get("dura_ate")):
        return c["dura_ate"]
    compras = [d for d in ((item.get("compras") if isinstance(item, dict) else None) or []) if dates.data_ok(d) and d <= dates.hoje_br()]
    return restock.repor_proxima(r, max(compras)) if compras else None


def baixas_da_casa(cfg, itens=None):
    """{nome sem acento: {"txt", "agora", "proxima", "esperar"}} dos itens da lista (ou só destes) com o ritmo das baixas."""
    hoje, out = dates.hoje_br(), {}
    itens = [i for i in (cfg.get("lista") or [] if itens is None else itens) if config.nome_item(i)]
    de = _baixas_de([config.nome_item(i) for i in itens], hoje) if itens else {}
    reps = restock.itens_reposicao(cfg) if any(de.values()) else []
    for i in itens:
        b = de.get(text.norm(config.nome_item(i)))
        if b:
            falta = shopping_list.ritmo_info(i)[0] if isinstance(i, dict) else None  # quem deve acabar em até 3 dias não espera
            out[text.norm(config.nome_item(i))] = {"txt": baixas.frase(b, hoje), "agora": b["agora"], "proxima": b["proxima"],
                                       "esperar": (falta is None or falta > 3) and baixas.da_para_esperar(b, _tem_ate(cfg, i, reps), hoje)}
    return out


def _baixa_txt(cfg, item):
    """A linha para as ferramentas de preço; "" sem o ritmo."""
    b = baixas_da_casa(cfg, [item]).get(text.norm(config.nome_item(item)))
    return "" if not b else f'{config.nome_item(item)}: {b["txt"][0].lower()}{b["txt"][1:]}' + (" Dá para esperar: o que há em casa dura até lá." if b["esperar"] else "")


def _contra_media(preco, media):
    pct = round((preco - media) / media * 100) if media else 0
    return "na média" if pct == 0 else f"{abs(pct)}% {'abaixo' if pct < 0 else 'acima'} da média"
