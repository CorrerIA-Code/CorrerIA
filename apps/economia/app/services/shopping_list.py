"""Os itens da Minha lista: achar, renomear, comprar e voltar."""
import contextlib
import re
from datetime import datetime, timedelta

from ai import meaning
from assistant import common
from data import config, files as data_files
from helpers import dates, text_economia as text
from matching import loose, vocabulary
from search import brands, silent_stores
from services import restock
import settings
import state
from stores import direct as stores_direct
from assistant import schema
from shared.text_sizes import NAME


def match_item(it, names):
    """Qual item da lista é este: pelo número, pelo nome exato ou por nome parecido."""
    with contextlib.suppress(TypeError, ValueError):
        k = int(it.get("item"))
        if 1 <= k <= len(names):
            return names[k - 1]
    target = text.norm(re.sub(r"\s*\(base:[^)]*\)\s*$", "", str(it.get("produto") or "")))
    exact = {text.norm(n): n for n in names}
    if target in exact:
        return exact[target]
    root = lambda w: w[:-1] if len(w) > 3 and w.endswith("s") else w  # noqa: E731
    blanks = {"de", "da", "do", "das", "dos", "para", "com", "em", "e", "a", "o"}
    pa = {root(w) for w in target.split()} - blanks
    best, note = None, 0.0
    for n in names:
        pn = {root(w) for w in text.norm(n).split()} - blanks
        if pn:
            shared = len(pn & pa) / len(pn)
            if shared > note:
                best, note = n, shared
    return best if note >= 0.75 else None


def rename_item(cfg, src, to):
    """O item `de` da Minha lista passa a se chamar `para` (renomeado na lista do Home Assistant): continua o mesmo, com as compras, a
    quantidade e as listas; a loja escolhida, os similares e o código de barras eram do nome anterior e saem (igual ao swap_for_similar da
    tela). Se `para` já está na lista, o `de` sai para o histórico. Devolve o item que ficou, ou None se `de` não está na lista."""
    item_list, kd, kp = cfg.get("lista") or [], text.norm(src), text.norm(to)
    item = next((i for i in item_list if isinstance(i, dict) and text.norm(config.name_of_item(i)) == kd), None)
    if item is None or not kp:
        return None
    other = next((i for i in item_list if isinstance(i, dict) and i is not item and text.norm(config.name_of_item(i)) == kp), None)
    if other is not None:
        item_list.remove(item)
        goes_to_history(cfg, item, dates.today_br())
        return other
    item["produto"] = to
    if kd != kp:
        for field in ("escolha", "similares", "ean", "foto"):
            item.pop(field, None)
        of_history(cfg, item)
        for l in cfg.get("listas") or []:
            if isinstance(l, dict) and isinstance(l.get("comprados"), list):
                l["comprados"] = [kp if k == kd else k for k in l["comprados"]]
    return item


def of_history(cfg, item):
    """O item da lista leva as compras que o histórico tem com o nome dele, e sai de lá (na página: of_history)."""
    k, hist = text.norm(config.name_of_item(item)), cfg.get("historico") or []
    dele = [h for h in hist if isinstance(h, dict) and text.norm(h.get("produto")) == k]
    if dele:
        item["compras"] = sorted({c for x in (item, *dele) for c in x.get("compras") or [] if dates.data_ok(c)})
        cfg["historico"] = [h for h in hist if h not in dele]


def goes_to_history(cfg, item, today):
    """O item que sai da lista fica no histórico com as compras (a mesma regra da página: goes_to_history)."""
    hist = cfg.setdefault("historico", [])
    k = text.norm(config.name_of_item(item))
    h = next((x for x in hist if isinstance(x, dict) and text.norm(x.get("produto")) == k), None)
    purchases = [c for c in (item.get("compras") or []) if dates.data_ok(c)] if isinstance(item, dict) else []
    yes = isinstance(item, dict) and item.get("similares") is True  # Volta com os similares ligados
    department = item.get("setor") if isinstance(item, dict) else None  # E no setor que a casa escolheu
    if h:
        h["compras"] = (h.get("compras") or []) + [c for c in purchases if c not in (h.get("compras") or [])]
        h["saiu"] = today
        if isinstance(item, dict) and item.get("ean"):
            h["ean"] = item["ean"]
        if isinstance(item, dict) and item.get("foto"):  # O item volta com a foto dele
            h["foto"] = item["foto"]
        if yes:
            h["similares"] = True
        else:
            h.pop("similares", None)
        if department:
            h["setor"] = department
        else:
            h.pop("setor", None)
    else:
        new_item = {"produto": config.name_of_item(item), "compras": list(purchases), "saiu": today}
        if isinstance(item, dict) and item.get("ean"):
            new_item["ean"] = item["ean"]
        if isinstance(item, dict) and item.get("foto"):
            new_item["foto"] = item["foto"]
        if yes:
            new_item["similares"] = True
        if department:
            new_item["setor"] = department
        hist.append(new_item)


def pace_info(item):
    purchases = sorted(c for c in (item.get("compras") or []) if dates.data_ok(c))
    if len(purchases) < 2:
        return None, None
    ds = [datetime.strptime(c, "%Y-%m-%d") for c in purchases]
    media = max(1, round(sum((ds[k] - ds[k - 1]).days for k in range(1, len(ds))) / (len(ds) - 1)))
    expected = ds[-1] + timedelta(days=media)
    today = datetime.strptime(dates.today_br(), "%Y-%m-%d")
    return (expected - today).days, expected.strftime("%Y-%m-%d")


def list_names(cfg):
    return [config.name_of_item(i) for i in (cfg.get("lista") or []) if config.name_of_item(i)]


def clear_item_price(product):
    """Limpa os preços e o histórico de busca de um item para voltar a ficar 'Sem preço'."""
    name = " ".join(str(product or "").split())[:NAME]
    k = text.norm(name)
    if not k:
        raise ValueError("Mande o produto.")
    of = data_files.read_json(settings.OFFERS, {}) or {}
    if isinstance(of, dict):
        changed = False
        if isinstance(of.get("lista"), list):
            new_one = [i for i in of["lista"] if text.norm((i or {}).get("produto") or "") != k]
            if len(new_one) != len(of["lista"]):
                of["lista"] = new_one
                changed = True
        rel = of.get("relatorio")
        if isinstance(rel, dict):
            if isinstance(rel.get("sem_preco"), list):
                sp = [x for x in rel["sem_preco"] if text.norm(x) != k]
                if len(sp) != len(rel["sem_preco"]):
                    rel["sem_preco"] = sp
                    changed = True
            if isinstance(rel.get("sugestoes"), dict):
                sugs = {sk: sv for sk, sv in rel["sugestoes"].items() if text.norm(sk) != k}
                if len(sugs) != len(rel["sugestoes"]):
                    rel["sugestoes"] = sugs
                    changed = True
        if changed:
            data_files.write_json(settings.OFFERS, of)
    for file in (loose.SIMILAR, silent_stores.SEARCHED_ONES, brands.BRANDS, state.SIMILAR_FILE):
        reg = data_files.read_json(file, {}) or {}
        if isinstance(reg, dict):
            new_record = {rk: rv for rk, rv in reg.items() if text.norm(rk) != k}
            if len(new_record) != len(reg):
                data_files.write_json(file, new_record)
    return {"ok": True, "produto": name}


def _singularize(w):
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


def _name_key(t):
    """As palavras de um nome sem acento, sem plural e sem «de», «com»…: «Pães de queijo» → [pao, queijo]."""
    return [_singularize(w) for w in text.norm(t).split() if w not in stores_direct.EMPTY_SEARCHES]


def _near_word(a, b):
    """A mesma palavra com um erro de digitação (dois a partir de 8 letras), de 4 letras ou mais e com a primeira letra igual;
    número, só igual."""
    if a == b:
        return True
    if len(a) < 4 or len(b) < 4 or a[0] != b[0] or a.isdigit() or b.isdigit():
        return False
    lim = 1 if min(len(a), len(b)) < 8 else 2
    return vocabulary._distance(a, b, lim) <= lim


def _almost_inside(a, b):
    """Cada palavra de a tem a sua em b (uma para cada), pelo _near_word."""
    free_list = list(b)
    for w in a:
        x = next((x for x in free_list if _near_word(w, x)), None)
        if x is None:
            return False
        free_list.remove(x)
    return True


def _similar_on_list(name, names):
    """Quando nem o nome igual nem a palavra inteira acham o item: sem o plural e sem o acento (o mesmo nome, ou um
    dentro do outro) e, sem nada assim, com um erro de digitação por palavra. Os índices de todos os que batem."""
    q = _name_key(name)
    if not q:
        return []
    keys = [(i, _name_key(n)) for i, n in names]
    equal = [i for i, c in keys if c == q]
    if equal:
        return equal
    together = lambda a, b: f" {' '.join(a)} " in f" {' '.join(b)} "  # noqa: E731
    inside = [i for i, c in keys if c and (together(q, c) or together(c, q))]
    return inside or [i for i, c in keys if c and (_almost_inside(q, c) or _almost_inside(c, q))]


def _index_in_list(cfg, name):
    """O item da lista pelo nome: igual, ou o único que contém (ou está contido em) o nome dado. Sem esses, o único pelo plural, pelo acento ou por
    um erro de digitação (_similar_on_list); com mais de um, nunca escolhe: common.ErroAmbiguo, com os candidatos."""
    item_list = cfg.get("lista") or []
    k = text.norm(name)
    names = [(i, text.norm(config.name_of_item(it))) for i, it in enumerate(item_list) if config.name_of_item(it)]
    is_equal = [i for i, n in names if n == k]
    if is_equal:
        return is_equal[0]
    if not _name_key(k):  # só «de», «com»…: o «de» acharia o «Pão de queijo»
        raise schema.ToolError(f'"{name}" não está na lista. Os itens estão em economia_lista.')
    similars = [i for i, n in names if f" {k} " in f" {n} " or f" {n} " in f" {k} "] or _similar_on_list(k, names)
    if len(similars) == 1:
        return similars[0]
    if len(similars) > 1:  # O sentido escolhe só com certeza e folga sobre o segundo; senão, pergunta
        i = meaning._best_by_meaning(cfg, name, [(j, config.name_of_item(item_list[j])) for j in similars])
        if i is not None:
            return i
    if similars:
        raise common.AmbiguousError(f'"{name}" bate com mais de um item da lista: ' + "; ".join(config.name_of_item(item_list[i]) for i in similars[:8])
                          + ". Pergunte qual e use o nome inteiro.", similars)
    raise schema.ToolError(f'"{name}" não está na lista. Os itens estão em economia_lista.')


def find_ready_list(all_lists, name):
    """A lista pronta de um id ou de um nome, inteiro ou uma parte que só uma tem; None: nenhuma. Com mais de uma, pergunta qual."""
    k = text.norm(name or "")
    if is_equal := next((x for x in all_lists if x["id"] == name or text.norm(x.get("nome")) == k), None):
        return is_equal
    similars = [x for x in all_lists if k and k in text.norm(x.get("nome"))]
    if len(similars) > 1:
        raise schema.ToolError(f'"{name}" bate com mais de uma lista: ' + "; ".join(str(x["nome"]) for x in similars[:8]) + ". Pergunte qual e use o nome inteiro.")
    return similars[0] if similars else None


def _ready_list(a, cfg):
    """Com as listas prontas ligadas, todo item fica numa lista: a dita em "lista", ou a lista padrão."""
    if (cfg.get("opcoes") or {}).get("listas") is not True:
        return None
    all_lists = [x for x in cfg.get("listas") or [] if isinstance(x, dict) and x.get("id") and x.get("nome")]
    if not all_lists:
        raise schema.ToolError("As listas prontas estão ligadas e não há nenhuma: crie uma com economia_nova_lista, ou no EconomIA em Agora › Nova lista.")
    names = ", ".join(str(x["nome"]) for x in all_lists)
    if text.norm(a.get("lista") or ""):
        target = find_ready_list(all_lists, a["lista"])
        if not target:
            raise schema.ToolError(f"lista vale: {names}.")
        return target
    return config.default_list(cfg)


def mark_bought(cfg, product):
    """A compra de hoje anotada fora da tela (o CorrerIA, a lista do Home Assistant) marca o item nas listas prontas em que ele está, como o
    Comprei hoje. Devolve se alguma lista mudou."""
    k, changed = text.norm(product), False
    dele = [i.get("listas") or [] for i in cfg.get("lista") or [] if isinstance(i, dict) and text.norm(config.name_of_item(i)) == k] if restock.enabled_lists(cfg) else []
    for l in cfg.get("listas") or []:
        if dele and isinstance(l, dict) and l.get("id") in dele[0] and k not in restock._bought_from(l):
            l["comprados"], changed = [x for x in l.get("comprados") or [] if isinstance(x, str)] + [k], True
    return changed


def reopen_item(cfg, product, data=None, all_lists=None):
    """O contrário do mark_bought: o item volta a faltar nas listas prontas e, com a `data`, a compra desse dia sai.
    `listas`, só nestas (os ids). Devolve se algo mudou."""
    k, changed = text.norm(product), False
    for l in cfg.get("listas") or []:
        if isinstance(l, dict) and k in restock._bought_from(l) and (all_lists is None or l.get("id") in all_lists):
            _missing_again(l, k)
            changed = True
    for i in cfg.get("lista") or []:
        if data and isinstance(i, dict) and text.norm(config.name_of_item(i)) == k and data in (i.get("compras") or []):
            i["compras"], changed = [c for c in i["compras"] if c != data], True
    return changed


def _missing_again(target, k):
    if k in restock._bought_from(target):
        target["comprados"] = [x for x in target["comprados"] if text.norm(x) != k]
