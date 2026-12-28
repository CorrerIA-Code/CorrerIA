"""O que se pagou e os gastos."""
import os
import secrets
import threading
from datetime import datetime, timedelta

from data import config, files as data_files
from helpers import dates, money, text
from services import price_history
import settings
from assistant import schema
from shared import arquivos

# O preço pago de cada compra, quando a pessoa diz ou a nota traz (/data/pagos.json: {produto sem acento: [[AAAA-MM-DD, preço, loja],...]}, as
# últimas 40 de cada, até 600 itens; fica no servidor, fora do config.json que a página regrava; vai no backup). O histórico de preços diz o que foi
# pago.
PAGOS = os.path.join(settings.DATA, "pagos.json")


def anotar_pago(produto, data, preco, loja=""):
    with arquivos.trava(PAGOS):  # a revisão completa: ler, mudar e gravar de uma vez só
        return _anotar_pago(produto, data, preco, loja)


def _anotar_pago(produto, data, preco, loja):
    """Devolve (o que entrou, o que havia nesse dia), para o Desfazer."""
    h = data_files.ler_json(PAGOS, {}) or {}
    h = h if isinstance(h, dict) else {}
    k = text.norm(produto)
    ls = [x for x in (h.get(k) if isinstance(h.get(k), list) else []) if isinstance(x, list) and len(x) >= 2]
    novo = [data, round(float(preco), 2), str(loja or "")[:60]]
    h[k] = sorted([x for x in ls if x[0] != data] + [novo])[-40:]
    if len(h) > price_history.PRECOS_ITENS_MAX:
        for kk in sorted(h, key=lambda x: h[x][-1][0] if h[x] else "")[:len(h) - price_history.PRECOS_ITENS_MAX]:
            del h[kk]
    data_files.gravar_json(PAGOS, h)
    return novo, [x for x in ls if x[0] == data]


# O registro de gastos, para o Gasto por mês e por loja dos Gráficos (/data/gastos.json, só para quem mora: 600): {versao, dias: {AAAA-MM-DD: [{loja,
# total, fonte, produto?}]}}, 400 dias. A fonte «nota» é o total de uma nota lida (ler_nota_correria); «item», um preço pago (o comprei); «compra», o
# total de uma compra de vários itens (o Comprar agora). No mesmo dia e loja, a nota vale pelo todo (graficos.gasto). Sem o arquivo, ele começa dos
# preços pagos de antes (pagos.json). Nunca segura o pedido.
GASTOS = os.path.join(settings.DATA, "gastos.json")
GASTOS_DIAS = 400


def _gastos_iniciais(hoje):
    corte = (datetime.strptime(hoje, "%Y-%m-%d") - timedelta(days=GASTOS_DIAS)).strftime("%Y-%m-%d")
    dias, pagos = {}, data_files.ler_json(PAGOS, {}) or {}
    for k, ls in pagos.items() if isinstance(pagos, dict) else []:
        for x in ls if isinstance(ls, list) else []:
            if isinstance(x, list) and len(x) >= 2 and dates.data_ok(x[0]) and x[0] >= corte and money.numero(x[1]):
                dias.setdefault(x[0], []).append({"loja": str(x[2] if len(x) > 2 else "")[:60], "total": round(float(x[1]), 2), "fonte": "item", "produto": k[:80]})
    return {"versao": 1, "dias": dias}


def gastos_ler(hoje=None):
    g = data_files.ler_json(GASTOS, None)
    return g if isinstance(g, dict) and isinstance(g.get("dias"), dict) else _gastos_iniciais(hoje or dates.hoje_br())


def gasto_registrar(data, loja, total, fonte, produto=""):
    try:
        _gasto_registrar(data, loja, total, fonte, produto)
    except Exception as e:  # noqa: BLE001
        settings.log(f"gastos: {type(e).__name__}: {e}")


def _gasto_registrar(data, loja, total, fonte, produto=""):
    """Devolve (o que entrou, os que saíram por ele), para o Desfazer; (None, []) quando nada entrou."""
    if not dates.data_ok(str(data)) or not money.numero(total) or total <= 0:
        return None, []
    hoje = dates.hoje_br()
    with arquivos.trava(GASTOS):
        g = gastos_ler(hoje)
        loja = " ".join(str(loja or "").split())[:60]
        es, saem = [e for e in g["dias"].get(data) or [] if isinstance(e, dict)], []
        if fonte == "nota" and any(e.get("fonte") == "nota" and text.norm(e.get("loja")) == text.norm(loja) and e.get("total") == round(total, 2) for e in es):
            return None, []  # a mesma nota lida de novo
        if fonte == "item":  # o mesmo item no mesmo dia e loja: vale o último preço (como no pagos.json)
            saem = [e for e in es if e.get("fonte") == "item" and text.norm(e.get("produto")) == text.norm(produto) and text.norm(e.get("loja")) == text.norm(loja)]
        novo = {"loja": loja, "total": round(float(total), 2), "fonte": fonte, **({"produto": str(produto)[:80]} if produto else {})}
        g["dias"][data] = [e for e in es if e not in saem] + [novo]
        _gastos_gravar(g, hoje)
    return novo, saem


def _gastos_gravar(g, hoje):
    corte = (datetime.strptime(hoje, "%Y-%m-%d") - timedelta(days=GASTOS_DIAS)).strftime("%Y-%m-%d")
    data_files.gravar_json(GASTOS, {"versao": 1, "dias": {d: g["dias"][d] for d in sorted(g["dias"]) if d >= corte}}, modo=0o600)


# O «Quanto pagou?» do aviso do Comprei hoje e do Comprar agora (POST /api/pago). De um item, o preço de cada um (o que se compara com o das lojas) e
# o gasto, vezes a quantidade; de uma compra de vários, o total dela (a fonte «compra») e, quando ele é o da lista, o preço de cada item. O Desfazer
# do aviso desfaz a compra e o preço: o que entrou e o que havia antes ficam aqui, as últimas 30 vezes, até o app reiniciar.
PAGO_FEITOS = {}
PAGO_ITENS = 200
_pago_trava = threading.Lock()


def _valor_pago(v):
    n = None if isinstance(v, bool) or "-" in str(v) else money.numero(v)  # O «-3,00» do desconto de uma nota não é 3,00
    return n if n and n < 1000000 else None


def pago_guardar(d, fonte="compra"):
    """O preço pago de uma compra já anotada: {data, loja, itens: [{produto, preco?, qtd?}], total?} → {ok, id}. fonte: a do total
    no registro de gastos («nota», o total de uma nota fiscal)."""
    hoje = dates.hoje_br()
    data = min(str(d.get("data") or hoje), hoje)  # o relógio do aparelho um pouco na frente, à meia-noite: vale o dia daqui
    loja = " ".join(str(d.get("loja") or "").split())[:60]
    itens = []
    for x in d["itens"][:PAGO_ITENS] if isinstance(d.get("itens"), list) else []:
        nome = " ".join(str(x.get("produto") or "").split())[:120] if isinstance(x, dict) else ""
        if text.norm(nome):
            itens.append((nome, _valor_pago(x.get("preco")), config.qtd_item(x)))
    total = _valor_pago(d.get("total"))
    if not dates.data_ok(data) or not itens or not (total or len(itens) == 1 and itens[0][1]):
        raise settings.ErroBusca("Escreva quanto pagou, em reais.")
    # o gasto antes dos preços: sem o arquivo, ele começa dos preços pagos, e a compra contaria duas vezes
    if total:
        gasto, saem = _gasto_registrar(data, loja, total, fonte)
    else:
        gasto, saem = _gasto_registrar(data, loja, round(itens[0][1] * itens[0][2], 2), "item", itens[0][0])
    feito = {"data": data, "gasto": gasto, "saem": saem, "pagos": [(text.norm(nome), *anotar_pago(nome, data, v, loja)) for nome, v, _ in itens if v]}
    k = secrets.token_hex(8)
    with _pago_trava:
        PAGO_FEITOS[k] = feito
        for velho in list(PAGO_FEITOS)[:-30]:
            del PAGO_FEITOS[velho]
    return {"ok": True, "id": k}


def pago_desfazer(k):
    """Tira o preço guardado pelo pago_guardar e põe de volta o que ele trocou. O que entrou depois fica."""
    with _pago_trava:
        f = PAGO_FEITOS.pop(str(k), None)
    if not f:
        raise settings.ErroBusca("Este preço não dá mais para desfazer.")
    with arquivos.trava(GASTOS):
        hoje = dates.hoje_br()
        g = gastos_ler(hoje)
        es = [e for e in g["dias"].get(f["data"]) or [] if isinstance(e, dict)]
        if f["gasto"] in es:
            es.remove(f["gasto"])
            g["dias"][f["data"]] = es + f["saem"]
            if not g["dias"][f["data"]]:
                del g["dias"][f["data"]]
            _gastos_gravar(g, hoje)
    with arquivos.trava(PAGOS):
        h = data_files.ler_json(PAGOS, {}) or {}
        for item, novo, antes in reversed(f["pagos"]):  # do último para o primeiro: o mesmo item duas vezes volta certo
            ls = h.get(item) if isinstance(h, dict) and isinstance(h.get(item), list) else []
            if novo in ls:
                h[item] = sorted([x for x in ls if x != novo] + antes)
                if not h[item]:
                    del h[item]
        data_files.gravar_json(PAGOS, h)
    return {"ok": True}


def pagos_de(produto):
    h = data_files.ler_json(PAGOS, {}) or {}
    ls = h.get(text.norm(produto)) if isinstance(h, dict) else None
    return [x for x in ls if isinstance(x, list) and len(x) >= 2 and dates.data_ok(x[0]) and money.numero(x[1])] if isinstance(ls, list) else []


def _data_da_compra(a):
    data = str(a.get("data") or dates.hoje_br())
    if not dates.data_ok(data) or data > dates.hoje_br():
        raise schema.ErroFerramenta("data vale AAAA-MM-DD, até hoje.")
    return data


def _quantidade_paga(v):
    """Quantas unidades vieram ou, no que é vendido por peso, quantos quilos (0,532): até 999, com 3 casas. None quando
    não é uma quantidade."""
    try:
        n = None if isinstance(v, bool) else round(float(str(v).strip().replace(",", ".")), 3)
    except ValueError:
        return None
    return n if n and 0 < n <= 999 else None


def _qtd_txt(n):
    return f"{n:g}".replace(".", ",")


def _preco_do_comprei(a, item):
    """(o total do item, o preço de uma unidade, quantas), do que o comprei recebeu; sem preço, os dois None. O
    preco_pago é o total (o valor da linha da nota), e o preco_cada, o de uma: com um só dos dois, o outro sai da quantidade
    (a dita ou a do item na lista). Antes, o total de 3 leites entrava no histórico como o preço de um."""
    n = None
    if a.get("quantidade") is not None:
        n = _quantidade_paga(a["quantidade"])
        if not n:
            raise schema.ErroFerramenta("quantidade: quantas unidades vieram, um número maior que zero, até 999.")
    total, cada = a.get("preco_pago"), a.get("preco_cada")
    if total is not None:  # a revisão completa: "12,50" (como se escreve) quebrava no 0 < "12,50"
        total = _valor_pago(total)
        if not total:
            raise schema.ErroFerramenta("preco_pago: quanto custou, um número maior que zero.")
    if cada is not None:
        cada = _valor_pago(cada)
        if not cada:
            raise schema.ErroFerramenta("preco_cada: o preço de uma unidade, um número maior que zero.")
    if total and cada:
        return total, cada, n
    n = n or config.qtd_item(item)
    return total or (max(0.01, round(cada * n, 2)) if cada else None), cada or (max(0.01, round(total / n, 2)) if total else None), n
