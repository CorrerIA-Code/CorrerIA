"""A lista vista por cada pessoa: a surpresa, que os outros veem sem o nome; o pedido de quem só pede, que espera um sim; e quem pôs cada item."""
import secrets

from data import config
from helpers import dates, text_economia as text


def _open_surprise(item, who, today):
    """O item é surpresa para quem está olhando."""
    secret = item.get("surpresa") if isinstance(item, dict) else None
    return isinstance(secret, dict) and str(secret.get("ate") or "") > today and text.norm(secret.get("por")) != text.norm(who)


def secrets_for(cfg, who=""):
    """Os nomes que esta pessoa não pode ver. Sem saber quem é (a IA, a lista mandada), nenhum aparece."""
    today = dates.today_br()
    return {text.norm(config.name_of_item(i)) for i in (cfg or {}).get("lista") or [] if _open_surprise(i, who, today)}


def hidden(cfg, who=""):
    """O config como esta pessoa vê: a surpresa vira «Surpresa da Ana», sem o nome, a foto e a loja."""
    today = dates.today_br()
    if not any(_open_surprise(i, who, today) for i in (cfg or {}).get("lista") or []):
        return cfg
    seen, out = {}, []
    for item in cfg["lista"]:
        if _open_surprise(item, who, today):
            by = item["surpresa"].get("por") or "alguém"
            seen[by] = seen.get(by, 0) + 1
            item = {"produto": f"Surpresa de {by}" + (f" ({seen[by]})" if seen[by] > 1 else ""), "compras": [], "oculto": str(item["surpresa"].get("id") or ""),
                    **({"listas": item["listas"]} if item.get("listas") else {}), "calma": True}
        out.append(item)
    return dict(cfg, lista=out)


def without_names(data, names):
    """A resposta sem nada que cite estes nomes: o preço, a foto e o histórico da surpresa também contam o segredo."""
    if not names:
        return data
    if isinstance(data, dict):
        return {k: without_names(v, names) for k, v in data.items() if text.norm(k) not in names and not (isinstance(v, dict) and _says(v, names))}
    if isinstance(data, list):
        return [without_names(v, names) for v in data if not _says(v, names)]
    return data


def _says(value, names):
    said = (value.get("produto"), value.get("item"), value.get("nome")) if isinstance(value, dict) else (value,)
    return any(isinstance(v, str) and text.norm(v) in names for v in said)


def back(cfg, current, who=""):
    """O que a página mandou, com a surpresa de volta no lugar do que ela viu. Quem não sabe da surpresa não a muda nem a tira."""
    today = dates.today_br()
    mine = {str(i["surpresa"].get("id") or ""): i for i in current.get("lista") or [] if _open_surprise(i, who, today)}
    out = []
    for item in cfg.get("lista") or []:
        code = item.get("oculto") if isinstance(item, dict) else None
        if code is None:
            out.append(item)
        elif code:
            kept = mine.pop(code, None) or next((i for i in current.get("lista") or [] if isinstance(i, dict) and (i.get("surpresa") or {}).get("id") == code), None)
            out += [kept] if kept else []
    return dict(cfg, lista=out + list(mine.values())) if mine or len(out) != len(cfg.get("lista") or []) or out != (cfg.get("lista") or []) else cfg


def only_asks(cfg, who):
    """A casa marcou esta pessoa em «Só pede»: o que ela põe espera o sim de outra."""
    return bool(who) and text.norm(who) in {text.norm(n) for n in cfg.get("so_pedem") or [] if isinstance(n, str)}


def signed(cfg, current, who=""):
    """Cada item novo com quem pôs; o de quem só pede vira um pedido, e ela não aceita o próprio. Muda o cfg e o devolve."""
    before = {text.norm(config.name_of_item(i)): i for i in current.get("lista") or [] if config.name_of_item(i)}
    asks = only_asks(current, who)
    if asks:
        cfg["so_pedem"] = current.get("so_pedem")
    for item in cfg.get("lista") or []:
        if not isinstance(item, dict):
            continue
        was = before.get(text.norm(config.name_of_item(item)))
        if was is None and not item.get("origem"):
            kept = item.get("posto") if isinstance(item.get("posto"), dict) else {}
            item["posto"] = {**kept, "em": dates.now(), **({"por": who} if who and not kept.get("por") else {})}
        if asks and (was is None or isinstance(was, dict) and was.get("pedido")):
            item["pedido"] = (was or {}).get("pedido") or {"por": who, "em": dates.now()}
        secret = item.get("surpresa")
        if isinstance(secret, dict):
            secret.setdefault("id", secrets.token_hex(4))
            secret["por"] = secret.get("por") or who or "alguém"
    return cfg


def answers_to_asks(before, after):
    """[(quem pediu, o item, entrou?)]: os pedidos que alguém respondeu entre uma gravação e a outra."""
    now = {text.norm(config.name_of_item(i)): i for i in after.get("lista") or [] if isinstance(i, dict)}
    out = []
    for item in before.get("lista") or []:
        asked = item.get("pedido") if isinstance(item, dict) else None
        if isinstance(asked, dict) and asked.get("por"):
            there = now.get(text.norm(config.name_of_item(item)))
            if there is None or not there.get("pedido"):
                out.append((asked["por"], config.name_of_item(item), there is not None))
    return out


def from_page(cfg, current, who):
    """O config que a página mandou, pronto para gravar."""
    return signed(back(cfg, current, who), current, who)
