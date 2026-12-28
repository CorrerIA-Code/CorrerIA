"""O aviso do que baixou de preço."""
import os
from datetime import datetime, timedelta

from services import avisos
from data import config, documents, export, files as data_files
from helpers import dates, money, text
from services import notices, price_history, restock, shopping_list
import settings

# O item da lista que baixou de preço. No fim de uma busca de preços que deu certo (a da pessoa ou a sozinha), uma mensagem só com os itens para
# comprar que estão BAIXOU_PCT% ou mais abaixo da média do histórico (com BAIXOU_DIAS dias ou mais de preço), a maior diferença primeiro. O que já
# foi dito fica no baixou.json, {produto sem acento: {preco, visto, voltou?}}: o mesmo preço (ou um maior) não avisa de novo, também depois de
# reiniciar. O que subiu e baixou outra vez avisa quando faz BAIXOU_DE_NOVO dias que não se via o preço baixo: a loja que não respondeu numa busca
# não faz o aviso repetir.
BAIXOU = os.path.join(settings.DATA, "baixou.json")
BAIXOU_PCT, BAIXOU_DIAS, BAIXOU_DE_NOVO = 5, 3, 7
BAIXOU_AVISO = ("economia-precos", "Preços que baixaram", "/agora")  # o grupo, o canal e a tela que o toque abre


def _mais_barato_de_agora(i):
    """O mais barato de um item (do dados_lista) entre os preços da última busca, sem os à parte; None sem nenhum."""
    return next((p for p in i.get("precos") or [] if not p.get("a_parte") and not p.get("visto")), None)


def abaixo_da_media(cfg, of=None):
    """([{produto, loja, preco, pct}] dos itens para comprar abaixo da média, a maior diferença primeiro; {os nomes, sem acento, dos que têm preço e
    não estão}). Sem o que foi comprado hoje e sem o comprado nas listas prontas. Só com os preços da última busca: o da loja que não respondeu é
    de antes, e não baixou."""
    hist, falta, hoje = data_files.ler_json(price_history.PRECOS_DIA, {}) or {}, restock.nomes_para_comprar(cfg), dates.hoje_br()
    baixos, normais = [], set()
    for i in export.dados_lista(cfg, of)[0]:
        k, mb = text.norm(i["produto"]), _mais_barato_de_agora(i)
        r = price_history._resumo_precos(hist[k]) if mb and isinstance(hist, dict) and isinstance(hist.get(k), dict) else None
        if not r or k not in falta or hoje in i["compras"]:
            continue
        pct = round((r[3] - mb["preco"]) / r[3] * 100)
        if len(r[0]) >= BAIXOU_DIAS and pct >= BAIXOU_PCT:
            baixos.append({"produto": i["produto"], "loja": mb["loja"], "preco": mb["preco"], "pct": pct})
        else:
            normais.add(k)
    return sorted(baixos, key=lambda x: (-x["pct"], text.norm(x["produto"]))), normais


def linha_baixou(x):
    return f"{x['produto']}: {money.br_preco(x['preco'])} em {x['loja']}, {x['pct']}% abaixo da média"


def avisar_o_que_baixou():
    """Depois da busca: o aviso dos itens que baixaram de preço e que não foram ditos. Devolve os que entraram nele."""
    cfg = config.ler_config()
    if cfg.get("baixou_aviso") is not True:
        return []
    baixos, normais = abaixo_da_media(cfg)
    na_lista, hoje = {text.norm(n) for n in shopping_list.nomes_da_lista(cfg)}, dates.hoje_br()
    antes = (datetime.strptime(hoje, "%Y-%m-%d") - timedelta(days=BAIXOU_DE_NOVO)).date().isoformat()
    ja = data_files.ler_json(BAIXOU, {}) or {}
    ja = {k: x for k, x in ja.items() if k in na_lista and isinstance(x, dict) and money.numero(x.get("preco"))} if isinstance(ja, dict) else {}
    for k in normais & set(ja):
        ja[k]["voltou"] = True
    novos = []
    for x in baixos:
        y = ja.get(text.norm(x["produto"]))
        if not y or x["preco"] < y["preco"] - 0.004 or (y.get("voltou") and str(y.get("visto") or "") <= antes):
            novos.append(x)
        else:
            ja[text.norm(x["produto"])] = {"preco": y["preco"], "visto": hoje}
    grupo, canal, caminho = BAIXOU_AVISO
    if novos and notices.avisar(cfg, "baixou", avisos.texto_baixou([linha_baixou(x) for x in novos]), grupo, canal, caminho):
        ja.update({text.norm(x["produto"]): {"preco": x["preco"], "visto": hoje} for x in novos})
    else:
        novos = []  # o aviso que não foi fica para a próxima busca
    if ja or documents.BANCO.existe("baixou"):
        data_files.gravar_json(BAIXOU, ja)
    return novos
