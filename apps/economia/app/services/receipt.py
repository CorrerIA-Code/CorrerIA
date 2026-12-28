"""A nota fiscal marca a lista."""
import secrets
import threading

from data import config, export, files as data_files, journal, versions
from helpers import dates, text
from integrations import purchases
from matching import vocabulary
from services import list_sync, offers, restock, shopping_list, spending
import settings
import state
from assistant import schema

# ---------- O InventarIA manda as linhas da Nota fiscal que ele leu. nota_ver só lê: diz o que da lista está na nota com certeza e o que a pessoa
# precisa escolher. nota_comprei anota a compra, o preço de cada um e o total da nota, e recomeça a Reposição. nota_desfazer volta tudo. Nada volta
# para o InventarIA: a nota já cuidou dos consumíveis de lá ----------
NOTA_ITENS = 200
NOTA_OPCOES = 4  # os itens da lista oferecidos em cada linha em dúvida
NOTA_FEITAS = {}  # {id: o que cada nota mudou}, as 30 últimas, até o app reiniciar
_nota_trava = threading.Lock()


def _abreviada(p, w):
    """A palavra p da nota é a palavra w do item inteira, cortada («deterg», «cr») ou só com algumas letras, na ordem («lte»)?"""
    if p == w or len(p) == 2 and w.startswith(p):
        return True
    if not 3 <= len(p) < len(w) or p[0] != w[0]:
        return False
    letras = iter(w)
    return all(c in letras for c in p)


def _tem_abreviado(item, nome):
    """Cada palavra do item está na linha da nota, inteira ou abreviada, e a primeira dele, entre as duas primeiras dela
    («SAB PO OMO 800G» no «Sabão em pó»)."""
    ws, ps = [shopping_list._singular(w) for w in vocabulary.palavras_busca(item)], [shopping_list._singular(p) for p in vocabulary.palavras_busca(nome)]
    if not ws or not any(_abreviada(p, ws[0]) for p in ps[:2]):
        return False
    for w in ws:
        p = next((p for p in ps if _abreviada(p, w)), None)
        if p is None:
            return False
        ps.remove(p)
    return True


def _nota_casa(item, linhas):
    """De cada linha da nota ([(nomes, unidade)]): 2, é este item da lista, com certeza; 1, pode ser; 0, não é. A certeza é a regra
    do Buscar item (ofertas_do_item) com o tipo do item no começo da linha, como a nota escreve."""
    ofertas = [{"produto": n, "l": l, **({"unidade": un} if un else {})} for l, (nomes, un) in enumerate(linhas) for n in nomes]
    mesmas, outras = offers.ofertas_do_item(item, ofertas)
    tipos = {shopping_list._singular(vocabulary.palavras_busca(a)[0]) for a in vocabulary.alternativas(item) if vocabulary.palavras_busca(a)}
    marcas, notas = vocabulary.vocab()["marcas"], [0] * len(linhas)
    for o in mesmas:
        ps = [shopping_list._singular(p) for p in vocabulary.palavras_busca(o["produto"])]
        while ps and ps[0] in marcas and ps[0] not in tipos:
            ps.pop(0)
        notas[o["l"]] = max(notas[o["l"]], 2 if ps and ps[0] in tipos else 1)
    for o in outras:  # o mesmo produto, em outro tamanho
        notas[o["l"]] = max(notas[o["l"]], 1)
    for o in ofertas:
        if notas[o["l"]]:
            continue
        a, b = set(purchases._chave_parecida(o["produto"])), purchases._chave_parecida(item)
        # a nota diz menos que o item («CAFE LUME» no «Café Lume tradicional») ou abrevia
        menos = a and b and b[0] in a and a < set(b)
        curta = _tem_abreviado(item, o["produto"]) and not set(b) <= a  # sem abreviar nada, a regra já disse que é outro produto
        notas[o["l"]] = 1 if menos or curta else 0
    return notas


def _nota_dia(dado):
    """O dia da nota; sem ele ou no futuro (o relógio de quem mandou), hoje."""
    data = str(dado.get("data") or "")
    return data if dates.data_ok(data) and data <= dates.hoje_br() else dates.hoje_br()


def nota_ver(dado, app="InventarIA"):
    """{data, itens: [{nome, original?, un?}]} → {certos: [{produto, linhas: [n]}], duvidas: [{linha: n, opcoes: [produto]}]}. O que já
    tem compra e preço nesse dia (a mesma nota outra vez) fica de fora."""
    cfg, data = config.ler_config(), _nota_dia(dado)
    linhas = []
    for x in (dado.get("itens") if isinstance(dado.get("itens"), list) else [])[:NOTA_ITENS]:
        x = x if isinstance(x, dict) else {}
        nomes = [n for n in dict.fromkeys(" ".join(str(x.get(c) or "").split())[:200] for c in ("nome", "original")) if len(text.norm(n)) >= 2]
        linhas.append((nomes, "kg" if text.norm(x.get("un")) == "kg" else ""))
    if not any(nomes for nomes, _ in linhas):
        raise schema.ErroFerramenta("Mande os itens da nota, de 1 a 200.")
    por_linha = [[] for _ in linhas]  # [(nota, palavras do item, produto)]
    for i in cfg.get("lista") or []:
        n = config.nome_item(i)
        if not n or isinstance(i, dict) and data in (i.get("compras") or []) and any(p[0] == data for p in spending.pagos_de(n)):
            continue
        for l, nota in enumerate(_nota_casa(n, linhas)):
            if nota:
                por_linha[l].append((nota, len(vocabulary.palavras_busca(n)), n))
    certos, duvidas = {}, []
    for l, achados in enumerate(por_linha):
        sim = [(q, n) for nota, q, n in achados if nota == 2]
        # «Leite» e «Leite integral» na lista: a linha é do que diz mais
        mais = [n for q, n in sim if q == max(x for x, _ in sim)]
        if len(mais) == 1:
            certos.setdefault(mais[0], []).append(l)
        elif achados:
            duvidas.append({"linha": l, "opcoes": mais or [n for _, _, n in sorted(achados, key=lambda x: (-x[1], text.norm(x[2])))]})
    # a que mais parece já está certa por outra linha: não pergunta
    out = [{"linha": d["linha"], "opcoes": [n for n in d["opcoes"] if n not in certos][:NOTA_OPCOES]} for d in duvidas if d["opcoes"][0] not in certos]
    return {"versao": settings.VERSAO, "certos": [{"produto": n, "linhas": ls} for n, ls in certos.items()], "duvidas": out}


def _loja_da_nota(emitente, cfg, of):
    """A loja da nota com o nome das ofertas, para o Quanto pagou e o Gasto por loja falarem da mesma: «SUPERMERCADO LUME LTDA» é o
    Lume. Uma que o app não conhece fica como está na nota."""
    k = f" {text.norm(emitente)} "
    nomes = [i["nome"] for i in export.redes_acompanhadas(cfg, of)[0].values() if len(text.norm(i["nome"])) >= 3 and f" {text.norm(i['nome'])} " in k]
    return max(nomes, key=len) if nomes else " ".join(str(emitente or "").split())[:60]


def _compra_da_nota(cfg, i, data):
    """Anota no item i da lista a compra do dia da nota. Devolve (o que o Desfazer desfaz, a mudança para o diário). Uma nota de antes
    da última compra só guarda o dia: não marca a lista de agora nem recomeça a Reposição."""
    lista = cfg["lista"]
    if not isinstance(lista[i], dict):
        lista[i] = {"produto": config.nome_item(lista[i]), "compras": []}
    item, nome = lista[i], config.nome_item(lista[i])
    compras = item.setdefault("compras", [])
    nova, atual = data not in compras, not any(dates.data_ok(c) and c > data for c in compras)
    if nova:
        compras.append(data)
        compras.sort()
    sem = [l for l in cfg.get("listas") or [] if isinstance(l, dict) and text.norm(nome) not in restock._comprados_da(l)]
    marcou = atual and shopping_list.marca_comprado(cfg, nome)
    feito = {"produto": nome, "nova": nova, "listas": [l["id"] for l in sem if text.norm(nome) in restock._comprados_da(l)]}
    mud = {"tipo": "compra", "produto": nome, "data": data, "marca": marcou}
    r = purchases._repor_do_nome(cfg, restock.itens_reposicao(cfg), nome)
    if r and atual and r["desde"] < data:
        r["id"] = r.get("id") or "r" + secrets.token_hex(4)
        feito.update(rep=r["id"], desde=r["desde"])
        r["desde"] = data
        mud["repor"] = dict(r)
    return feito, mud if nova or marcou or feito.get("rep") else None


def _nota_gravar(cfg, mudancas, app, texto_log):
    try:
        versions.guardar_versao("auto")
    except OSError as e:
        settings.log(f"versão anterior: {e}")
    journal._no_diario(mudancas, config.gravar_config(cfg, por=app)["rev"])
    settings.log(f"{app}: {texto_log}")


def nota_comprei(dado, app="InventarIA"):
    """{data, loja, total, itens: [{produto, valor, qtd}]} → {marcados: [produto], id}. produto: o nome do item na lista; valor, o
    total da linha. O mesmo item em duas linhas soma."""
    data, of, juntos = _nota_dia(dado), data_files.ler_json(settings.OFERTAS, {}) or {}, {}
    for x in (dado.get("itens") if isinstance(dado.get("itens"), list) else [])[:NOTA_ITENS]:
        k = text.norm(x.get("produto")) if isinstance(x, dict) else ""
        if k:
            j = juntos.setdefault(k, [0.0, 0.0])
            j[0] += spending._valor_pago(x.get("valor")) or 0
            j[1] += spending._quantidade_paga(x.get("qtd")) or 1
    feitos, mudancas, pagos = [], [], []
    with state._cfg_trava:
        cfg = config.ler_config()
        for i, it in enumerate(cfg.get("lista") or []):
            j = juntos.pop(text.norm(config.nome_item(it)), None)
            if j is None:
                continue
            feito, mud = _compra_da_nota(cfg, i, data)
            feitos.append(feito)
            mudancas += [mud] if mud else []
            if j[0]:
                pagos.append({"produto": feito["produto"], "preco": max(0.01, round(j[0] / j[1], 2))})
        if not feitos:
            raise schema.ErroFerramenta("Estes itens não estão mais na lista do EconomIA.")
        if mudancas:
            _nota_gravar(cfg, mudancas, app, f"nota fiscal, {len(feitos)} na lista")
    pago = None
    if pagos:
        soma = round(sum(spending._valor_pago(x.get("valor")) or 0 for x in dado["itens"] if isinstance(x, dict)), 2)
        pago = spending.pago_guardar({"data": data, "loja": _loja_da_nota(dado.get("loja"), cfg, of), "itens": pagos,
                             "total": spending._valor_pago(dado.get("total")) or soma}, fonte="nota")["id"]
    k = secrets.token_hex(8)
    with _nota_trava:
        NOTA_FEITAS[k] = {"data": data, "itens": feitos, "pago": pago}
        for velho in list(NOTA_FEITAS)[:-30]:
            del NOTA_FEITAS[velho]
    if mudancas and list_sync.sync_ligado(cfg):
        list_sync._sincronizar_logo()
    return {"versao": settings.VERSAO, "marcados": [f["produto"] for f in feitos], "id": k}


def nota_desfazer(dado, app="InventarIA"):
    """O contrário do nota_comprei: {id}. O que mudou depois fica."""
    with _nota_trava:
        f = NOTA_FEITAS.pop(str(dado.get("id") or ""), None)
    if not f:
        raise schema.ErroFerramenta("Esta compra não dá mais para desfazer aqui. Desfaça na lista do EconomIA.")
    with state._cfg_trava:
        cfg, mudancas = config.ler_config(), []
        for x in f["itens"]:
            dia = f["data"] if x["nova"] else None
            mudou = shopping_list.reabre_item(cfg, x["produto"], dia, x["listas"])
            r = next((r for r in restock.itens_reposicao(cfg) if x.get("rep") and r.get("id") == x["rep"] and r["desde"] == f["data"]), None)
            if r:
                r["desde"] = x["desde"]
            if mudou or r:
                mudancas.append({"tipo": "reabriu", "produto": x["produto"], "data": dia, "listas": x["listas"], **({"repor": dict(r)} if r else {})})
        if mudancas:
            _nota_gravar(cfg, mudancas, app, f"nota fiscal desfeita, {len(mudancas)} na lista")
    if f["pago"]:
        try:
            spending.pago_desfazer(f["pago"])
        except settings.ErroBusca as e:  # guardado há muitas compras: o preço fica
            settings.log(f"nota fiscal: {e}")
    return {"versao": settings.VERSAO, "ok": True}


NOTA_ACOES = {"nota_ver": nota_ver, "nota_comprei": nota_comprei, "nota_desfazer": nota_desfazer}
