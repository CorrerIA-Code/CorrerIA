"""Os itens da Minha lista: achar, renomear, comprar e voltar."""
import re
from datetime import datetime, timedelta

from ai import meaning
from assistant import common
from data import config, files as data_files
from helpers import dates, text
from matching import loose, vocabulary
from search import brands, silent_stores
from services import restock
import settings
import state
from stores import direct as stores_direct
from assistant import schema


def casar_item(it, nomes):
    """Qual item da lista é este: pelo número, pelo nome exato ou por nome parecido."""
    try:
        k = int(it.get("item"))
        if 1 <= k <= len(nomes):
            return nomes[k - 1]
    except (TypeError, ValueError):
        pass
    alvo = text.norm(re.sub(r"\s*\(base:[^)]*\)\s*$", "", str(it.get("produto") or "")))
    exatos = {text.norm(n): n for n in nomes}
    if alvo in exatos:
        return exatos[alvo]
    raiz = lambda w: w[:-1] if len(w) > 3 and w.endswith("s") else w  # noqa: E731
    vazias = {"de", "da", "do", "das", "dos", "para", "com", "em", "e", "a", "o"}
    pa = {raiz(w) for w in alvo.split()} - vazias
    melhor, nota = None, 0.0
    for n in nomes:
        pn = {raiz(w) for w in text.norm(n).split()} - vazias
        if pn:
            comum = len(pn & pa) / len(pn)
            if comum > nota:
                melhor, nota = n, comum
    return melhor if nota >= 0.75 else None


def renomear_item(cfg, de, para):
    """O item `de` da Minha lista passa a se chamar `para` (renomeado na lista do Home Assistant): continua o mesmo,
    com as compras, a quantidade e as listas; a loja escolhida, os similares e o código de barras eram do nome de antes (a
    regra do Trocar da página: trocaPorSimilar). Se `para` já está na lista, o de antes sai para o histórico. Devolve o item
    que ficou, ou None se `de` não está na lista."""
    lista, kd, kp = cfg.get("lista") or [], text.norm(de), text.norm(para)
    item = next((i for i in lista if isinstance(i, dict) and text.norm(config.nome_item(i)) == kd), None)
    if item is None or not kp:
        return None
    outro = next((i for i in lista if isinstance(i, dict) and i is not item and text.norm(config.nome_item(i)) == kp), None)
    if outro is not None:
        lista.remove(item)
        vai_pro_historico(cfg, item, dates.hoje_br())
        return outro
    item["produto"] = para
    if kd != kp:
        for campo in ("escolha", "similares", "ean", "foto"):
            item.pop(campo, None)
        do_historico(cfg, item)
        for l in cfg.get("listas") or []:
            if isinstance(l, dict) and isinstance(l.get("comprados"), list):
                l["comprados"] = [kp if k == kd else k for k in l["comprados"]]
    return item


def do_historico(cfg, item):
    """O item da lista leva as compras que o histórico tem com o nome dele, e sai de lá (na página: doHistorico). Antes, no
    Desfazer do Tirar da lista de outro app e no nome trocado, elas se perdiam."""
    k, hist = text.norm(config.nome_item(item)), cfg.get("historico") or []
    dele = [h for h in hist if isinstance(h, dict) and text.norm(h.get("produto")) == k]
    if dele:
        item["compras"] = sorted({c for x in (item, *dele) for c in x.get("compras") or [] if dates.data_ok(c)})
        cfg["historico"] = [h for h in hist if h not in dele]


def vai_pro_historico(cfg, item, hoje):
    """O item que sai da lista fica no histórico com as compras (a mesma regra da página: vaiProHistorico)."""
    hist = cfg.setdefault("historico", [])
    k = text.norm(config.nome_item(item))
    h = next((x for x in hist if isinstance(x, dict) and text.norm(x.get("produto")) == k), None)
    compras = [c for c in (item.get("compras") or []) if dates.data_ok(c)] if isinstance(item, dict) else []
    sim = isinstance(item, dict) and item.get("similares") is True  # Volta com os similares ligados
    if h:
        h["compras"] = (h.get("compras") or []) + [c for c in compras if c not in (h.get("compras") or [])]
        h["saiu"] = hoje
        if isinstance(item, dict) and item.get("ean"):
            h["ean"] = item["ean"]
        if isinstance(item, dict) and item.get("foto"):  # O item volta com a foto dele
            h["foto"] = item["foto"]
        if sim:
            h["similares"] = True
        else:
            h.pop("similares", None)
    else:
        novo = {"produto": config.nome_item(item), "compras": list(compras), "saiu": hoje}
        if isinstance(item, dict) and item.get("ean"):
            novo["ean"] = item["ean"]
        if isinstance(item, dict) and item.get("foto"):
            novo["foto"] = item["foto"]
        if sim:
            novo["similares"] = True
        hist.append(novo)
    if len(hist) > 300:  # fica o que foi mais comprado e saiu por último
        hist.sort(key=lambda x: (len(x.get("compras") or []), str(x.get("saiu") or "")))
        del hist[:-300]


def ritmo_info(item):
    compras = sorted(c for c in (item.get("compras") or []) if dates.data_ok(c))
    if len(compras) < 2:
        return None, None
    ds = [datetime.strptime(c, "%Y-%m-%d") for c in compras]
    media = max(1, round(sum((ds[k] - ds[k - 1]).days for k in range(1, len(ds))) / (len(ds) - 1)))
    prevista = ds[-1] + timedelta(days=media)
    hoje = datetime.strptime(dates.hoje_br(), "%Y-%m-%d")
    return (prevista - hoje).days, prevista.strftime("%Y-%m-%d")


def nomes_da_lista(cfg):
    return [config.nome_item(i) for i in (cfg.get("lista") or []) if config.nome_item(i)]


def limpar_preco_item(produto):
    """Limpa os preços e o histórico de busca de um item para voltar a ficar 'Sem preço'."""
    nome = " ".join(str(produto or "").split())[:160]
    k = text.norm(nome)
    if not k:
        raise ValueError("Mande o produto.")
    of = data_files.ler_json(settings.OFERTAS, {}) or {}
    if isinstance(of, dict):
        mudou = False
        if isinstance(of.get("lista"), list):
            nova = [i for i in of["lista"] if text.norm((i or {}).get("produto") or "") != k]
            if len(nova) != len(of["lista"]):
                of["lista"] = nova
                mudou = True
        rel = of.get("relatorio")
        if isinstance(rel, dict):
            if isinstance(rel.get("sem_preco"), list):
                sp = [x for x in rel["sem_preco"] if text.norm(x) != k]
                if len(sp) != len(rel["sem_preco"]):
                    rel["sem_preco"] = sp
                    mudou = True
            if isinstance(rel.get("sugestoes"), dict):
                sugs = {sk: sv for sk, sv in rel["sugestoes"].items() if text.norm(sk) != k}
                if len(sugs) != len(rel["sugestoes"]):
                    rel["sugestoes"] = sugs
                    mudou = True
        if mudou:
            data_files.gravar_json(settings.OFERTAS, of)
    for arq in (loose.PARECIDOS, silent_stores.PROCURADOS, brands.MARCAS, state.SIMILARES_FILE):
        reg = data_files.ler_json(arq, {}) or {}
        if isinstance(reg, dict):
            novo_reg = {rk: rv for rk, rv in reg.items() if text.norm(rk) != k}
            if len(novo_reg) != len(reg):
                data_files.gravar_json(arq, novo_reg)
    return {"ok": True, "produto": nome}


def _singular(w):
    """A palavra sem o plural, para comparar nomes (os dois lados passam por aqui): «ovos» → «ovo», «pães» e «pão» → «pao»,
    «limões» → «limao», «papéis» → «papel», «flores» → «flor», «bombons» → «bombom»."""
    if len(w) > 3 and w.endswith(("oes", "aes")):
        return w[:-3] + "ao"
    if len(w) > 4 and w.endswith("eis"):
        return w[:-3] + "el"
    if len(w) > 3 and w.endswith("ns"):
        return w[:-2] + "m"
    if len(w) > 4 and w.endswith(("res", "zes")):
        return w[:-2]
    if len(w) > 2 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def _chave_nome(t):
    """As palavras de um nome sem acento, sem plural e sem «de», «com»…: «Pães de queijo» → [pao, queijo]."""
    return [_singular(w) for w in text.norm(t).split() if w not in stores_direct.VAZIAS_BUSCA]


def _palavra_quase(a, b):
    """A mesma palavra com um erro de digitação (dois a partir de 8 letras), de 4 letras ou mais e com a primeira letra igual;
    número, só igual."""
    if a == b:
        return True
    if len(a) < 4 or len(b) < 4 or a[0] != b[0] or a.isdigit() or b.isdigit():
        return False
    lim = 1 if min(len(a), len(b)) < 8 else 2
    return vocabulary._distancia(a, b, lim) <= lim


def _dentro_quase(a, b):
    """Cada palavra de a tem a sua em b (uma para cada), pelo _palavra_quase."""
    livres = list(b)
    for w in a:
        x = next((x for x in livres if _palavra_quase(w, x)), None)
        if x is None:
            return False
        livres.remove(x)
    return True


def _parecidos_na_lista(nome, nomes):
    """Quando nem o nome igual nem a palavra inteira acham o item: sem o plural e sem o acento (o mesmo nome, ou um
    dentro do outro) e, sem nada assim, com um erro de digitação por palavra. Os índices de todos os que batem."""
    q = _chave_nome(nome)
    if not q:
        return []
    chaves = [(i, _chave_nome(n)) for i, n in nomes]
    iguais = [i for i, c in chaves if c == q]
    if iguais:
        return iguais
    junto = lambda a, b: f" {' '.join(a)} " in f" {' '.join(b)} "  # noqa: E731
    dentro = [i for i, c in chaves if c and (junto(q, c) or junto(c, q))]
    return dentro or [i for i, c in chaves if c and (_dentro_quase(q, c) or _dentro_quase(c, q))]


def _indice_na_lista(cfg, nome):
    """O item da lista pelo nome: igual, ou o único que contém (ou está contido em) o nome dado. Sem esses, o único pelo plural, pelo acento ou por
    um erro de digitação (_parecidos_na_lista); com mais de um, nunca escolhe: common.ErroAmbiguo, com os candidatos."""
    lista = cfg.get("lista") or []
    k = text.norm(nome)
    nomes = [(i, text.norm(config.nome_item(it))) for i, it in enumerate(lista) if config.nome_item(it)]
    igual = [i for i, n in nomes if n == k]
    if igual:
        return igual[0]
    if not _chave_nome(k):  # só «de», «com»…: antes, o «de» achava o «Pão de queijo»
        raise schema.ErroFerramenta(f'"{nome}" não está na lista. Os itens estão em economia_lista.')
    parecidos = [i for i, n in nomes if f" {k} " in f" {n} " or f" {n} " in f" {k} "] or _parecidos_na_lista(k, nomes)
    if len(parecidos) == 1:
        return parecidos[0]
    if len(parecidos) > 1:  # O sentido escolhe só com certeza e folga sobre o segundo; senão, pergunta
        i = meaning._melhor_pelo_sentido(cfg, nome, [(j, config.nome_item(lista[j])) for j in parecidos])
        if i is not None:
            return i
    if parecidos:
        raise common.ErroAmbiguo(f'"{nome}" bate com mais de um item da lista: ' + "; ".join(config.nome_item(lista[i]) for i in parecidos[:8])
                          + ". Pergunte qual e use o nome inteiro.", parecidos)
    raise schema.ErroFerramenta(f'"{nome}" não está na lista. Os itens estão em economia_lista.')


def _lista_pronta(a, cfg):
    """Com as listas prontas ligadas, todo item fica numa lista: a dita em "lista", ou a lista padrão."""
    if (cfg.get("opcoes") or {}).get("listas") is not True:
        return None
    listas = [x for x in cfg.get("listas") or [] if isinstance(x, dict) and x.get("id") and x.get("nome")]
    if not listas:
        raise schema.ErroFerramenta("As listas prontas estão ligadas e não há nenhuma: crie uma com economia_nova_lista, ou no app em Agora › Nova lista.")
    nomes = ", ".join(str(x["nome"]) for x in listas)
    pedida = text.norm(a.get("lista") or "")
    if pedida:
        alvo = next((x for x in listas if text.norm(x["nome"]) == pedida), None) or next((x for x in listas if pedida in text.norm(x["nome"])), None)
        if not alvo:
            raise schema.ErroFerramenta(f"lista vale: {nomes}.")
        return alvo
    return config.lista_padrao(cfg)


def marca_comprado(cfg, produto):
    """A compra de hoje anotada fora da tela (o CorrerIA, a lista do Home Assistant) marca o item nas listas prontas em que
    ele está, como o Comprei hoje marca na lista aberta: antes, ele continuava para comprar na lista e no Roteiro. Devolve se
    alguma lista mudou."""
    k, mudou = text.norm(produto), False
    dele = [i.get("listas") or [] for i in cfg.get("lista") or [] if isinstance(i, dict) and text.norm(config.nome_item(i)) == k] if restock.listas_ligadas(cfg) else []
    for l in cfg.get("listas") or []:
        if dele and isinstance(l, dict) and l.get("id") in dele[0] and k not in restock._comprados_da(l):
            l["comprados"], mudou = [x for x in l.get("comprados") or [] if isinstance(x, str)] + [k], True
    return mudou


def reabre_item(cfg, produto, data=None, listas=None):
    """O contrário do marca_comprado: o item volta a faltar nas listas prontas e, com a `data`, a compra desse dia sai.
    `listas`, só nestas (os ids). Devolve se algo mudou."""
    k, mudou = text.norm(produto), False
    for l in cfg.get("listas") or []:
        if isinstance(l, dict) and k in restock._comprados_da(l) and (listas is None or l.get("id") in listas):
            _volta_a_faltar(l, k)
            mudou = True
    for i in cfg.get("lista") or []:
        if data and isinstance(i, dict) and text.norm(config.nome_item(i)) == k and data in (i.get("compras") or []):
            i["compras"], mudou = [c for c in i["compras"] if c != data], True
    return mudou


def _volta_a_faltar(alvo, k):
    if k in restock._comprados_da(alvo):
        alvo["comprados"] = [x for x in alvo["comprados"] if text.norm(x) != k]
