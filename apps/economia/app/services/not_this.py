"""«Não é este»: o produto que a busca trouxe para um item e a casa disse que não é. Ele sai da conta desse item para sempre, e vale o próximo. A irmã da tela é
o web/helpers/not-this.js: mudou uma, mude a outra (o tests/test_not_this.py compara as duas)."""
from helpers import dates, text_economia as text
from matching import same_item

MAX_REFUSED = 30


def product_of(value, link=""):
    """(o nome do produto na loja, o link) de um preço, de um outro tamanho ou de um similar."""
    if not isinstance(value, dict):
        return "", str(link or "")
    return str(value.get("nome") or value.get("obs") or value.get("embalagem") or ""), str(value.get("fonte") or link or "")


def _names_of(value):
    """Os nomes que o produto tem ali: o inteiro e o curto. {""} no preço que não diz qual é."""
    found = {str(value.get(k)) for k in ("nome", "obs", "embalagem", "curto") if value.get(k)} if isinstance(value, dict) else set()
    return found or {""}


def refused_of(item):
    found = item.get("recusados") if isinstance(item, dict) else None
    return [r for r in found or [] if isinstance(r, dict) and r.get("rede")]


def is_refused(refused, network, names, link=""):
    """Este produto é um dos tirados? Na mesma loja, o mesmo link ou o mesmo nome; noutra loja, o mesmo nome, quando ele diz mais do que o tamanho."""
    keys = {text.norm(n) for n in names}
    for r in refused:
        name, url = str(r.get("nome") or ""), str(r.get("link") or "")
        same_name, told = text.norm(name) in keys, len(same_item.words(name))
        if r["rede"] == network and (url and url == link or same_name and (told or not (url and link))):
            return True
        if same_name and told > 1:
            return True
    return False


def without_refused(entry, item):
    """O item da busca sem os preços, os outros tamanhos e os similares dos produtos tirados. É uma cópia."""
    refused = refused_of(item)
    if not refused or not entry:
        return entry
    links = entry.get("links") or {}

    def stays(network, value, link=""):
        return not is_refused(refused, network, _names_of(value), product_of(value, link)[1])
    return dict(entry, precos={r: v for r, v in (entry.get("precos") or {}).items() if stays(r, v, links.get(r))},
                **{k: [t for t in entry[k] if not isinstance(t, dict) or stays(t.get("rede"), t)] for k in ("tamanhos", "similares") if isinstance(entry.get(k), list)})


def kept_ones(found, refused, network):
    """Os produtos achados numa loja sem os tirados, para o preço do item ser o do próximo. Só com eles, ficam todos: o without_refused tira o preço, e voltar
    atrás o mostra de novo."""
    return [c for c in found if not is_refused(refused, network, _names_of(c), str(c.get("link") or ""))] or found


def refuse(item, network, value, link=""):
    """Tira o produto deste preço da conta do item. Devolve o nome dele."""
    name, url = product_of(value, link)
    kept = [r for r in refused_of(item) if not (r["rede"] == network and r.get("nome") == name and r.get("link") == url)]
    item["recusados"] = [*kept, {"rede": network, "nome": name, "link": url, "em": dates.today_br()}][-MAX_REFUSED:]
    return name
