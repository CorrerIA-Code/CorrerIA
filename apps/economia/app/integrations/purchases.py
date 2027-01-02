"""As compras que os outros apps da casa pedem."""
import copy
import hmac
import json
import os
import time
from datetime import datetime, timedelta
from functools import lru_cache

from services import cleaning_products
from assistant import common, list_tools, restock_tools
from data import config, files as data_files, versions
from helpers import dates, text_economia as text
from integrations import google_routes, inventory
from matching import vocabulary
from services import item_record, list_sync, receipt, restock
import settings
import state
from assistant import schema
from shared import app_link
from shared.text_sizes import NAME

# As compras do EconomIA para os outros apps: o InventarIA (os consumíveis), o CronologIA (o remédio que está acabando) e o MemorIA (os
# ingredientes de uma folha). O share/economia/integracao.json leva o endereço, uma chave própria e o `compras_de`, com quem pode pedir; a
# rota /api/integracao/compras responde pelo nome: se está na lista, as datas de compra e a Reposição dele. Quem pede vem no X-App, e cada
# um só vale com a chave dele ligada em Opções › Reposição (aqui, a chave do `repor` e onde ela fica nas Opções).
SHOPPING_APPS = {"InventarIA": ("inventario", "Reposição › Consumíveis do InventarIA"), "CronologIA": ("cronologia", "Reposição › Remédios e limpeza do CronologIA"),
                "MemorIA": ("memoria", "Lista de compras › Receitas do MemorIA")}
INTEGRATION_SEEN = {"de": None, "sair": False}  # quem o último integracao.json gravado deixa pedir


def purchases_enabled(cfg):
    """Os apps que podem pedir as compras daqui, pelas chaves de Mais › Configurações › Opções."""
    return [app for app, (key, _) in SHOPPING_APPS.items() if restock.restock_enabled(cfg, key)]


def purchases_who(headers):
    """Quem pede, pelo X-App; sem ele, o InventarIA (como antes). None: um app que não pede compras."""
    who = text.norm(headers.get("X-App") or "InventarIA").replace(" ", "")
    return next((app for app, (key, _) in SHOPPING_APPS.items() if who in (text.norm(app), key)), None)


def integration_key():
    return app_link.key_of(settings.INTEGRATION_KEY)


def check_integration(cfg):
    """Depois de gravar a configuração: o integracao.json de novo, só se mudou quem pode pedir."""
    if (purchases_enabled(cfg), google_routes.leave_enabled(cfg)) != (INTEGRATION_SEEN["de"], INTEGRATION_SEEN["sair"]):
        publish_integration(cfg)


def publish_integration(cfg=None):
    """Grava (com algum app ligado em Opções › Reposição) ou apaga share/economia/integracao.json."""
    try:
        cfg = config.load_config() if cfg is None else cfg
        if config.DID_NOT_OPEN:
            return
        src, leave = purchases_enabled(cfg), google_routes.leave_enabled(cfg)
        if not src and not leave:
            if os.path.exists(settings.INTEGRATION_FILE):
                os.remove(settings.INTEGRATION_FILE)
            INTEGRATION_SEEN.update(de=src, sair=leave)
            return
        url, ip_url = app_link.own_address("OFERTAS_URL_INTERNA", settings.PORT)
        body = {"app": "economia", "nome": "EconomIA", "versao": settings.VERSION, "gravado_em": dates.now(),
                 "url": url, "ip_url": ip_url, "chave": integration_key(), "compras": "/api/integracao/compras", "compras_de": src,
                 **({"nota": True} if "InventarIA" in src else {}),  # O InventarIA pode mandar a nota fiscal (nota_ver)
                 **({"limpeza": "/api/integracao/limpeza"} if "CronologIA" in src else {}),  # O dia da diarista (cleanup_missing)
                 **({"sair": "/api/integracao/sair"} if leave else {})}
        os.makedirs(settings.SHARE, exist_ok=True)
        tmp = settings.INTEGRATION_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(body, f, ensure_ascii=False, indent=1)
        os.chmod(tmp, 0o600)
        os.replace(tmp, settings.INTEGRATION_FILE)
        INTEGRATION_SEEN.update(de=src, sair=leave)
    except OSError as e:
        settings.log(f"integração: não consegui gravar {settings.INTEGRATION_FILE} ({e})")


def is_integration_authorized(headers):
    h = headers.get("Authorization") or ""
    return h.startswith("Bearer ") and hmac.compare_digest(h[7:].strip().encode(), integration_key().encode())


def cleanup_missing(cfg):
    """Os nomes dos produtos de limpeza que faltam: os do InventarIA que acabam em até 7 dias, os da Reposição na hora
    de repor e os da lista de compras (cleaning_products.py)."""
    today = dates.today_br()
    until = (datetime.strptime(today, "%Y-%m-%d") + timedelta(days=7)).strftime("%Y-%m-%d")
    from_here = inventory.consumiveis_inventaria()["itens"] if restock.restock_enabled(cfg, "inventario") else []
    expired_items = [r["nome"] for r in restock.restock_items(cfg) if restock.restock_next(r) <= today]
    missing = restock.names_to_buy(cfg)
    return cleaning_products.still_missing(from_here, expired_items, [n for n in map(config.name_of_item, cfg.get("lista") or []) if text.norm(n) in missing], until, similar_name)


@lru_cache(maxsize=4096)  # O na_lista compara cada consumível com a lista inteira
def _similar_key(name):
    """As palavras que contam de um nome (sem tamanho, sem "de" e "para", sem o plural): "Creme de Mãos" e "Creme de mão 50 g"
    dão as mesmas."""
    return tuple(w[:-1] if len(w) > 3 and w.endswith("s") else w for w in vocabulary.search_words(name))


def similar_name(name, names):
    """Qual dos `nomes` é o item de `nome` (o do app que pede): o igual (o mesmo `norm`) ou, sem ele, o parecido: o mesmo tipo (a primeira
    palavra) e as palavras de um dentro das do outro ("Creme de Mãos" acha "Creme de mãos 50 g"; não acha "Creme de leite"). Entre
    vários, o de nome mais perto; None se nenhum."""
    k = text.norm(name)
    for n in names:
        if text.norm(n) == k:
            return n
    a = _similar_key(name)
    if not a:
        return None
    best = None
    for n in names:
        b = _similar_key(n)
        if not b or b[0] != a[0] or not (set(a) <= set(b) or set(b) <= set(a)):
            continue
        # primeiro o que tem todas as palavras do nome (o item daqui é mais completo); depois, o de menos palavras de diferença
        note = (0 if set(a) <= set(b) else 1, abs(len(set(b)) - len(set(a))))
        if best is None or note < best[0]:
            best = (note, n)
    return best[1] if best else None


def consumable_of(name, cons):
    """O consumível do InventarIA que é o item `nome`: o de nome igual; o que já teve esse nome ou foi juntado com quem tinha
    (tambem); ou o parecido. None sem nenhum. A mesma escolha da página (cons_of)."""
    cons, k = [c for c in cons or [] if isinstance(c, dict) and c.get("nome")], text.norm(name)
    found = next((c for c in cons if text.norm(c["nome"]) == k), None) or next((c for c in cons if k in [text.norm(n) for n in c.get("tambem") or []]), None)
    if found:
        return found
    n = similar_name(name, [c["nome"] for c in cons])
    return next(c for c in cons if c["nome"] == n) if n else None


def _inv_names(cfg):
    """{o nome sem acento: os outros nomes dele} dos consumíveis do InventarIA, da última leitura."""
    return {text.norm(c["nome"]): c.get("tambem") or [] for c in (inventory._inv_read() or {}).get("itens") or []} if restock.restock_enabled(cfg, "inventario") else {}


def _inv_owner(name, from_over_there):
    """O consumível, em _inv_names, que tem este nome ou já teve; None sem ele."""
    k = text.norm(name)
    return k if k in from_over_there else next((d for d, other_items in from_over_there.items() if k in map(text.norm, other_items)), None)


def _name_purchases(name, from_over_there, app=""):
    """Quem acha, entre os nomes daqui, o que é este (o igual ou o parecido, também pelos outros nomes do consumível no InventarIA). O nome
    igual ao de outro consumível de lá é esse outro, não um parecido: o Shampoo Aurora na lista não é o Shampoo Aurora Kids. O que só se
    parece com o consumível não leva os parecidos dele: o Sabonete Dove comprado (consumível: Sabonete) não recomeça a Reposição do
    Sabonete líquido.

    `de_la`: os _inv_names; o achador recebe {nome: norm}. app: quem pergunta. O InventarIA diz o nome certo de um consumível dele; na
    compra daqui (""), vale o que o produto é, o parecido também (o consumable_of); o CronologIA e o MemorIA perguntam por um remédio ou
    um ingrediente, que pode ser um consumível: a Dipirona é a Dipirona 500 mg, o leite é o Leite integral 1 L."""
    k, from_over_there = text.norm(name), {} if app in ("CronologIA", "MemorIA") else from_over_there
    correct = _inv_owner(name, from_over_there)
    owner = correct or (similar_name(name, from_over_there) if not app else None)
    yours = [name] + ([owner] if owner and owner != k else []) + from_over_there.get(owner, [])
    equal = {text.norm(n) for n in yours}

    def of_name(names):
        is_equal = next((n for n, x in names.items() if x == k), None) or next((n for n, x in names.items() if x in equal), None)
        if is_equal:
            return is_equal
        names = [n for n, x in names.items() if x not in from_over_there]
        return next((p for p in (similar_name(n, names) for n in (yours if correct else [name])) if p), None)
    return of_name


def _with_norm(names):
    return {n: text.norm(n) for n in names}


def _restock_from_name(cfg, reps, product):
    """O item da Reposição do que foi comprado: o de nome igual ou o parecido, nunca o de outro consumível do InventarIA (a
    compra do Shampoo Aurora Kids recomeçava a do Shampoo Aurora). A mesma escolha da página (rep_from_name)."""
    linked = next((x for x in reps if x.get("item") and text.norm(x["item"]) == text.norm(product)), None)  # o sabão da lista é este, com outro nome aqui
    if linked:
        return linked
    n = _name_purchases(product, _inv_names(cfg))(_with_norm(x["nome"] for x in reps))
    return next((x for x in reps if x["nome"] == n), None) if n else None


def _purchases_find(name, cfg, app=""):
    """O item da lista, o do histórico e o da Reposição que são deste nome."""
    of_name = _name_purchases(name, _inv_names(cfg), app)
    item_list = [i for i in cfg.get("lista") or [] if config.name_of_item(i)]
    n = of_name(_with_norm(config.name_of_item(i) for i in item_list))
    na = next((i for i in item_list if config.name_of_item(i) == n), None) if n else None
    hist = [x for x in cfg.get("historico") or [] if isinstance(x, dict) and x.get("produto")]
    n = of_name(_with_norm(x["produto"] for x in hist))
    h = next((x for x in hist if x["produto"] == n), None) if n else None
    reps = restock.restock_items(cfg)
    n = of_name(_with_norm(x["nome"] for x in reps))
    r = next((x for x in reps if x["nome"] == n), None) if n else None
    return na, h, r


def purchases_of(name, cfg=None, app="InventarIA"):
    """O que o EconomIA sabe de um consumível ou de um remédio, pelo nome (o igual ou o parecido; `item` diz qual achou): se está na lista,
    as 5 últimas datas de compra, a mais nova primeiro, e a Reposição dele. Com mais de uma lista pronta, `listas` leva os nomes, para o
    Pôr na lista perguntar. O que já foi comprado nesta rodada das listas dele não está mais na lista."""
    cfg = config.load_config() if cfg is None else cfg
    na, h, r = _purchases_find(name, cfg, app)
    src = na if isinstance(na, dict) else (h if na is None else None)
    date_list = sorted((c for c in ((src or {}).get("compras") or []) if dates.data_ok(c)), reverse=True)
    rep = None
    if r:
        nxt = restock.restock_next(r)
        rep = {"nome": r["nome"], "cada": r["cada"], "unidade": r["unidade"], "texto": restock._restock_every(r), "proxima": nxt, "na_hora": nxt <= dates.today_br()}
    ready = [str(x["nome"]) for x in cfg.get("listas") or [] if isinstance(x, dict) and x.get("id") and x.get("nome")] if (cfg.get("opcoes") or {}).get("listas") is True else []
    pad = config.default_list(cfg) if ready else None
    return {"versao": settings.VERSION, "nome": name, "item": config.name_of_item(na) if na is not None else (h["produto"] if h else ""),
            "na_lista": na is not None and text.norm(config.name_of_item(na)) in restock.names_to_buy(cfg), "vezes": len(date_list), "ultima": date_list[0] if date_list else "",
            "compras": date_list[:5], "reposicao": rep, "listas": ready if len(ready) > 1 else [],
            "lista_padrao": str(pad["nome"]) if pad else ""}


def purchases_in_list(names):
    """Dos nomes pedidos, os que estão na lista para comprar (o na_lista do compras_de), de uma vez: o InventarIA pinta o
    carrinho de cada consumível, e antes só sabia dos que estavam acabando."""
    cfg = config.load_config()
    requests = [n for n in dict.fromkeys(" ".join(str(x).split())[:NAME] for x in (names if isinstance(names, list) else [])) if len(text.norm(n)) >= 2]
    item_list, goes, from_over_there = _with_norm(config.name_of_item(i) for i in cfg.get("lista") or [] if config.name_of_item(i)), restock.names_to_buy(cfg), _inv_names(cfg)
    return {"versao": settings.VERSION, "na_lista": [n for n in requests if text.norm(_name_purchases(n, from_over_there, "InventarIA")(item_list) or "") in goes]}


def _days_in_each(days):
    """A duração do consumível (em dias, até 3650) no A cada da Reposição: 180 → 6 meses, 14 → 2 semanas, 45 → 45 dias, 730 → 24 meses."""
    try:
        d = int(days)
    except (TypeError, ValueError):
        return None
    if isinstance(days, bool) or d < 1:
        return None
    if d > 3650:
        return None
    for size, unit in ((30, "meses"), (7, "semanas"), (1, "dias")):
        if d % size == 0 and d // size <= 365:
            return d // size, unit
    return round(d / 30), "meses"  # mais de um ano, numa conta quebrada (730 dias): os meses mais próximos


_REMOVED_ITEMS = {}  # {nome sem acento: (quando, o item como era, a posição dele)}: o que o Tirar da lista de outro app levou
REMOVED_VALID = 900


def _back_to_list(name, cfg):
    """O Desfazer do Tirar da lista de outro app: o item volta como era (a quantidade, o setor, as listas prontas), no lugar
    dele. None sem ele guardado, depois de REMOVED_VALID segundos ou se já entrou de novo."""
    when, item, pos = _REMOVED_ITEMS.pop(text.norm(name), (0, None, 0))
    k, item_list = text.norm(config.name_of_item(item or "")), cfg.setdefault("lista", [])
    if not item or time.monotonic() - when > REMOVED_VALID or any(text.norm(config.name_of_item(i)) == k for i in item_list):
        return None
    item_list.insert(min(pos, len(item_list)), item)
    item_record.of_history(cfg, item)
    return f"{config.name_of_item(item)} voltou para a lista.", {"tipo": "novo", "produto": config.name_of_item(item), "item": item}


def purchases_many(action, names, app):
    """Os ingredientes de uma folha do MemorIA, de uma vez. saber_varios só lê: de cada nome, o item daqui que é ele, se está na lista para
    comprar e a última compra. lista_varios põe com o nome que veio, porque a pessoa escolheu na tela, e o parecido é outro produto (o
    Alho não é o Alho poró); `postos` são os que entraram agora, e `novos`, os que o Desfazer pode tirar. tirar_varios tira só o item de
    nome igual, e o que já esteve na lista volta a ser histórico."""
    seen_items, requests = set(), []
    for x in (names if isinstance(names, list) else []):
        n = " ".join(str(x).split())[:NAME]
        if len(text.norm(n)) >= 2 and text.norm(n) not in seen_items:
            seen_items.add(text.norm(n))
            requests.append(n)
    if not requests:
        raise schema.ToolError("Mande nomes.")
    if action == "saber_varios":
        cfg, items = config.load_config(), []
        for n in requests:
            c = purchases_of(n, cfg, app)
            items.append({"nome": n, "item": c["item"], "na_lista": c["na_lista"], "ultima": c["ultima"]})
        return {"versao": settings.VERSION, "itens": items}
    by, done, new_ones, changes = action == "lista_varios", [], [], []
    of = data_files.read_json(settings.OFFERS, {}) or {}
    with state.cfg_lock:
        cfg = config.load_config()
        for n in requests:
            na = next((config.name_of_item(i) for i in cfg.get("lista") or [] if text.norm(config.name_of_item(i)) == text.norm(n)), None)
            if not by and na is None:
                continue
            _, change_info = (list_tools._tool_put if by else list_tools._tool_remove)({"produto": na or n}, cfg, of)
            if change_info:
                changes.append(change_info)
                done.append(n)
                if change_info["tipo"] == "novo":  # o que já existia e só voltou a faltar não sai no Desfazer
                    new_ones.append(n)
        if changes:
            try:
                versions.store_version("auto")
            except OSError as e:
                settings.log(f"versão anterior: {e}")
            config.write_config(cfg, by=app)
            settings.log(f"{app}: {action} {len(done)}")
    if changes and list_sync.sync_enabled(cfg):
        list_sync._sync_soon()
    pad = config.default_list(cfg) if (cfg.get("opcoes") or {}).get("listas") is True and len(cfg.get("listas") or []) > 1 else None
    return {"versao": settings.VERSION, **({"postos": done, "novos": new_ones} if by else {"tirados": done}), "lista": str(pad["nome"]) if pad else ""}


def shopping_do(datum, app="InventarIA"):
    """O Pôr na lista, o Tirar da lista, o Repor e o Tirar da Reposição da ficha do consumível e do remédio: as mesmas regras das
    ferramentas, com a revisão nova e o diário, para a página aberta juntar ao gravar. app: quem pediu (SHOPPING_APPS), no aviso da
    página, no registro e na origem da Reposição."""
    action = str(datum.get("acao") or "")
    if action == "na_lista":  # só lê
        return purchases_in_list(datum.get("nomes"))
    if action in ("saber_varios", "lista_varios", "tirar_varios"):
        return purchases_many(action, datum.get("nomes"), app)
    if action in receipt.INVOICE_ACTIONS and app == "InventarIA":
        return receipt.INVOICE_ACTIONS[action](datum, app)
    name = common._arg_text(datum, "nome")
    if action not in ("lista", "repor", "tirar_lista", "tirar_repor"):
        raise schema.ToolError("acao vale lista, repor, tirar_lista ou tirar_repor.")
    each = _days_in_each(datum.get("dias")) if action == "repor" else None
    if action == "repor" and not each:
        raise schema.ToolError("Para repor, mande dias (a duração do consumível), de 1 a 3650.")
    of = data_files.read_json(settings.OFFERS, {}) or {}
    with state.cfg_lock:
        cfg = config.load_config()
        # O item parecido que já existe é o mesmo (não entra outro com o nome do app que pede)
        na, h, r = _purchases_find(name, cfg, app)
        target = config.name_of_item(na) if na is not None else (h["produto"] if h else name)
        if action == "lista":
            a = {"produto": target}
            if datum.get("lista"):
                a["lista"] = " ".join(str(datum.get("lista")).split())[:NAME]
            message, change_info = (_back_to_list(name, cfg) if datum.get("desfazer") is True else None) or list_tools._tool_put(a, cfg, of)
        elif action == "tirar_lista":
            if na is None:
                message, change_info = f"{name} não está na lista.", None
            else:
                removed = (time.monotonic(), copy.deepcopy(na) if isinstance(na, dict) else {"produto": config.name_of_item(na), "compras": []}, cfg["lista"].index(na))
                message, change_info = list_tools._tool_remove({"produto": config.name_of_item(na)}, cfg, of)
                _REMOVED_ITEMS[text.norm(name)] = removed
        elif action == "tirar_repor":
            if r is None:
                message, change_info = f"{name} não está na Reposição.", None
            else:
                message, change_info = restock_tools._tool_remove_restock({"item": r["nome"]}, cfg, of)
        else:
            target = r["nome"] if r else target
            message, change_info = restock_tools._tool_restock({"item": target, "a_cada": each[0], "unidade": each[1]}, cfg, of)
        if change_info:
            if action == "repor":  # a origem fica marcada, como ao escolher de outro app
                for x in cfg.get("reposicao") or []:
                    if isinstance(x, dict) and text.norm(x.get("nome")) == text.norm(target):
                        x["origem"] = SHOPPING_APPS[app][0]
                        if app == "CronologIA":  # o remédio tem prazo certo
                            x["ritmo"] = False
                        change_info["item"] = dict(x)  # também no diário: senão, a página aberta que gravasse depois perderia a origem
            try:
                versions.store_version("auto")
            except OSError as e:
                settings.log(f"versão anterior: {e}")
            config.write_config(cfg, by=app)
            settings.log(f"{app}: {action} {change_info['produto']}")
    if change_info and action not in ("repor", "tirar_repor") and list_sync.sync_enabled(cfg):
        list_sync._sync_soon()
    return dict(purchases_of(name, app=app), texto=message)
