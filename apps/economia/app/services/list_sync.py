"""A Minha lista junto com a lista do Home Assistant."""
import secrets
import threading
import time

from ai import usage
from data import config, files as data_files, journal
from helpers import dates, text_economia as text
from integrations import home_assistant, inventory, purchases, sensors
from services import fuel, generics, notices, restock, shopping_list
import settings
import state
from shared.text_sizes import NAME
from stores import benefits, routine, site_age

_sync_lock = threading.Lock()


def _ha_name(it):
    """O nome de um item da lista do Home Assistant, do tamanho que cabe aqui: cortado mais curto, ele voltava como outro item."""
    return str(it.get("summary") or "").strip()[:NAME]


def sync_list():
    """Uma volta de cada vez: a de cada minuto, a do CorrerIA e a da tela liam o mesmo estado e mandavam o mesmo item novo ao HA duas vezes. Esta
    trava vem antes da cfg_lock, nunca dentro dela."""
    with _sync_lock:
        _sync_list()


def _return_consumables(cfg, items, status, today):
    """Os consumíveis do InventarIA, só quando há uma compra nova para avisar lá (um item concluído desde a volta anterior e
    sem a compra de hoje aqui). Lidos antes da cfg_lock: ele leva até 6 s por endereço."""
    if not restock.restock_enabled(cfg, "inventario"):
        return []
    already = {text.norm(config.name_of_item(i)) for i in cfg.get("lista") or [] if isinstance(i, dict) and today in (i.get("compras") or [])}
    for it in items:
        name = _ha_name(it)
        if it.get("status") == "completed" and status["status"].get(str(it.get("uid") or name)) not in (None, "completed") and text.norm(name) not in already:
            return inventory.consumiveis_inventaria()["itens"]
    return []


def _bought_there(cfg, product, cons, today):
    """O item concluído na lista do Home Assistant recomeça a Reposição dele, como o Comprei hoje da tela. Devolve (o item
    da Reposição, ou None; o que o reabrir no mesmo dia desfaz: a data de onde ela contava e o consumível, com o Dura até dele)."""
    back, reps = {"dia": today}, restock.restock_items(cfg)
    r = purchases._restock_from_name(cfg, reps, product)
    if r:
        r["id"] = r.get("id") or "r" + secrets.token_hex(4)
        back.update(rep=r["id"], desde=r["desde"])
        r["desde"] = today
    c = purchases.consumable_of(product, cons)
    if c:
        back.update(con=c["nome"], dura_ate=c.get("dura_ate") or "")
    return r, back


def _reopened_there(cfg, status, k, today):
    """O contrário do _bought_there, quando a compra veio de lá e é de hoje. Devolve (se era; o item da Reposição que voltou a contar de
    antes, ou None; o consumível e o Dura até de antes, ou None). Com o Dura até vazio, o consumível não tinha duração."""
    la = status["de_la"].pop(k, None)
    la = la if isinstance(la, dict) else {"dia": la}  # um formato antigo guardava só o dia
    if la.get("dia") != today:
        return False, None, None
    for field, before in (("rep", "desde"), ("con", "dura_ate")):
        # o Leite integral e o Leite desnatado concluídos no mesmo dia, com um Leite só na Reposição: ela segue contando do outro
        sibling = next((x for x in status["de_la"].values() if isinstance(x, dict) and x.get("dia") == today and x.get(field) == la.get(field)), None) if la.get(field) else None
        if sibling:
            sibling[before] = min(sibling[before], la[before])
            la[field] = None
    r = next((x for x in restock.restock_items(cfg) if la.get("rep") and x.get("id") == la["rep"] and x["desde"] == today), None)
    if r:
        r["desde"] = la["desde"]
    return True, r, (la["con"], la["dura_ate"]) if la.get("con") else None


def _sync_list():
    cfg = config.load_config()
    conf = cfg.get("sync") or {}
    ent = str(conf.get("entidade") or "").strip()
    if not conf.get("ativo") or not ent.startswith("todo."):
        return
    status = data_files.read_json(settings.SYNC_FILE, {}) or {}
    first = status.get("entidade") != ent
    if first:
        status = {"entidade": ent, "status": {}, "enviados": [text.norm(config.name_of_item(i)) for i in cfg.get("lista") or []], "acabando": {}}
    status.setdefault("nomes", {})  # O nome (norm) de cada uid do HA, para saber o que saiu de lá
    status.setdefault("comprado", {})  # a compra de hoje que o HA já sabe (o dia), por item
    # A compra anotada porque o item foi concluído lá: reaberto no mesmo dia, ela sai. Com o que ela mudou ({dia, rep, desde, con, dura_ate}, do
    # _bought_there)
    status.setdefault("de_la", {})
    items = home_assistant.items_ha(ent)
    today = dates.today_br()
    cons = _return_consumables(cfg, items, status, today)
    changes, notify, undo = [], [], []
    sent = set(status.get("enviados") or [])
    with state.cfg_lock:
        cfg = config.load_config()
        item_list = cfg.setdefault("lista", [])
        idx = {text.norm(config.name_of_item(i)): i for i in item_list if isinstance(i, dict)}
        to_do_there = {text.norm(_ha_name(it)) for it in items if it.get("status") == "needs_action"}
        for it in items:
            name = _ha_name(it)
            if len(name) < 2 and name.isascii():  # Um emoji sozinho é um nome
                continue
            uid, situation, k = str(it.get("uid") or name), it.get("status"), text.norm(name)
            before = status["status"].get(uid)
            src = status["nomes"].get(uid)
            if src and k and src != k and src not in to_do_there:
                # O mesmo item (o uid) com outro nome foi renomeado lá: troca o nome aqui também, para não ficarem os dois
                stale = config.name_of_item(idx[src]) if src in idx else ""
                if stale and shopping_list.rename_item(cfg, stale, name):
                    idx = {text.norm(config.name_of_item(i)): i for i in item_list if isinstance(i, dict)}
                    changes.append({"tipo": "nome", "produto": stale, "para": name, "data": today})
                    sent.add(k)
                    for kept in ("comprado", "acabando", "de_la"):  # O de_la também: reaberto com o nome novo, desfaz
                        if src in status[kept]:
                            status[kept][k] = status[kept].pop(src)
                elif k not in idx:  # o de antes já tinha saído daqui: o nome novo entra como um item novo de lá
                    before = None
                sent.discard(src)
            # (um que o EconomIA conhecia e saiu da Minha lista não volta: sai do HA logo abaixo)
            if situation == "needs_action" and before is None and k not in idx and k not in sent:
                idx[k] = {"produto": name, "compras": [], "origem": "ha"}
                item_list.append(idx[k])
                sent.add(k)
                changes.append({"tipo": "novo", "produto": name})
            if situation == "completed" and before is not None and before != "completed":
                if k not in idx:
                    idx[k] = {"produto": name, "compras": [], "origem": "ha"}
                    item_list.append(idx[k])
                    sent.add(k)
                if today not in idx[k].setdefault("compras", []):
                    idx[k]["compras"].append(today)
                    shopping_list.mark_bought(cfg, idx[k]["produto"])
                    rep, status["de_la"][k] = _bought_there(cfg, idx[k]["produto"], cons, today)
                    changes.append({"tipo": "compra", "produto": idx[k]["produto"], "data": today, **({"repor": dict(rep)} if rep else {})})
                    notify += [status["de_la"][k]["con"]] if status["de_la"][k].get("con") else []
                status["comprado"][k] = today
            if situation == "needs_action" and before == "completed" and k in idx:
                # Reaberto lá (um toque errado, ou é para comprar outra vez): volta a faltar aqui.
                from_over_there, rep, con = _reopened_there(cfg, status, k, today)
                day = today if from_over_there else None
                if day:
                    status["comprado"].pop(k, None)
                undo += [con] if con else []
                if shopping_list.reopen_item(cfg, name, day) or rep:
                    changes.append({"tipo": "reabriu", "produto": name, "data": day, **({"repor": dict(rep)} if rep else {})})
            status["status"][uid] = situation
            status["nomes"][uid] = k
        # O que foi apagado da lista do HA (estava a fazer e sumiu) sai da Minha lista, para o histórico. Se sumir quase tudo de uma vez, é o HA que
        # não respondeu direito: fica para a próxima volta.
        now_uids = {str(it.get("uid") or _ha_name(it)) for it in items}
        disappeared_list = [u for u, status in status["status"].items() if status == "needs_action" and u not in now_uids]
        to_do = sum(1 for status in status["status"].values() if status == "needs_action")
        if disappeared_list and not (len(disappeared_list) > 3 and len(disappeared_list) * 2 > to_do):
            for u in disappeared_list:
                k = status["nomes"].get(u)
                item = idx.get(k) if k and k not in to_do_there else None  # Apagado um repetido, o outro continua lá
                if item is not None and item in item_list:
                    item_list.remove(item)
                    shopping_list.goes_to_history(cfg, item, today)
                    idx.pop(k, None)
                    changes.append({"tipo": "saiu", "produto": item.get("produto"), "data": today})
                status["status"].pop(u, None)
                status["nomes"].pop(u, None)
        elif disappeared_list:
            settings.log(f"lista do HA: {len(disappeared_list)} itens sumiram de uma vez; fica para a próxima volta")
        if changes:
            journal._in_journal(changes, config.write_config(cfg, by="Home Assistant")["rev"])
            settings.log(f"lista do HA: {len(changes)} mudança(s)")
            # Guardado já aqui: se o Home Assistant parar no meio dos pedidos abaixo, o reabrir de hoje continua desfazendo
            status["enviados"] = sorted(sent)
            data_files.write_json(settings.SYNC_FILE, status)
    for con, until in undo:  # O InventarIA fora da cfg_lock, e o de desfazer antes do aviso da compra
        inventory.inventaria_desfazer(con, until)
    for con in dict.fromkeys(notify):
        inventory.inventaria_comprado(con)
    # do EconomIA para a lista do HA
    pending_items = {text.norm(_ha_name(i)) for i in items if i.get("status") == "needs_action"}
    ha_name = {text.norm(_ha_name(i)): i.get("uid") or i.get("summary") for i in items if i.get("status") == "needs_action"}
    did_send = 0
    current0 = {text.norm(config.name_of_item(i)) for i in cfg.get("lista") or [] if isinstance(i, dict)}
    # O que saiu da Minha lista (Tirar da lista, Limpar) sai da lista do HA; o Comprei de hoje a conclui lá
    for k in sorted(sent - current0):
        if k in pending_items:
            home_assistant.ha_api("POST", "/services/todo/remove_item", {"entity_id": ent, "item": ha_name[k]})
            # O que o app mesmo tirou de lá não conta como "apagado no HA" na volta seguinte: senão, depois de um Começar do zero, a versão
            # restaurada perderia de novo esses itens
            status["status"].pop(str(ha_name[k]), None)
            status["nomes"].pop(str(ha_name[k]), None)
            pending_items.discard(k)
            did_send += 1
    for item in cfg.get("lista") or []:
        if not isinstance(item, dict):
            continue
        k, purchase_list = text.norm(config.name_of_item(item)), [c for c in item.get("compras") or [] if dates.data_ok(c)]
        if k in pending_items and purchase_list and max(purchase_list) == today and status["comprado"].get(k) != today:
            home_assistant.ha_api("POST", "/services/todo/update_item", {"entity_id": ent, "item": ha_name[k], "status": "completed"})
            status["comprado"][k] = today
            pending_items.discard(k)
            sent.add(k)
            did_send += 1
    for item in cfg.get("lista") or []:
        if not isinstance(item, dict):
            continue
        name, k = config.name_of_item(item), text.norm(config.name_of_item(item))
        if not name or k in pending_items:
            continue
        if conf.get("enviar_novos", True) and k not in sent:
            home_assistant.ha_api("POST", "/services/todo/add_item", {"entity_id": ent, "item": name})
            status["de_la"].pop(k, None)  # Posto de volta pelo app, não reaberto por alguém
            pending_items.add(k)
            did_send += 1
        elif conf.get("enviar_acabando", True):
            days, expected = shopping_list.pace_info(item)
            if days is not None and days <= 1 and status["acabando"].get(k) != expected:
                home_assistant.ha_api("POST", "/services/todo/add_item", {"entity_id": ent, "item": name})
                status["acabando"][k] = expected
                status["de_la"].pop(k, None)
                pending_items.add(k)
                did_send += 1
        sent.add(k)
    current = {text.norm(config.name_of_item(i)) for i in cfg.get("lista") or [] if isinstance(i, dict)}
    status["enviados"] = sorted(k for k in sent if k in current)
    for g in ("comprado", "de_la"):
        status[g] = {k: v for k, v in status[g].items() if k in current and (v.get("dia") if isinstance(v, dict) else v) == today}
    data_files.write_json(settings.SYNC_FILE, status)
    state.SYNC.update({"ultima": dates.now(), "erro": None, "chegaram": state.SYNC["chegaram"] + len(changes), "enviados": state.SYNC["enviados"] + did_send})


def sync_loop():
    while True:
        if usage._sensor_day["dia"] != dates.today_br() and home_assistant.ha_token():
            usage.publishes_usage_sensor()
        try:
            fuel.fuel_right_away()  # O Buscar o preço a cada
        except Exception as e:  # noqa: BLE001
            settings.log(f"combustível na hora: {e}")
        # O Encontrar lojas a cada e o Procurar os benefícios a cada, com o aviso que nenhum celular recebeu; os sites que ficaram para depois; a tabela da
        # Anvisa, uma vez por semana
        for immediately in (routine.stores_on_the_spot, benefits.ben_right_away, notices.notify_pending, site_age.sites_on_the_spot, generics.cmed_right_away):
            try:
                immediately()
            except Exception as e:  # noqa: BLE001
                settings.log(f"{immediately.__name__}: {e}")
        try:
            sensors.sensors_iteration()  # A volta depois de o Home Assistant reiniciar
        except Exception as e:  # noqa: BLE001
            settings.log(f"sensores da lista: {e}")
        try:
            if inventory._inv_queue() and restock.restock_enabled(config.load_config(), "inventario"):  # A compra que espera o InventarIA voltar
                inventory.consumiveis_inventaria()
        except Exception as e:  # noqa: BLE001
            settings.log(f"o InventarIA: {e}")
        try:
            sync_list()
        except settings.SearchError as e:
            state.SYNC["erro"] = str(e)
        except Exception as e:  # noqa: BLE001
            state.SYNC["erro"] = settings.with_reason(state.NO_SYNC, e)
        time.sleep(settings.SYNC_INTERVAL)


def _list_ha_sees(cfg):
    """O que a lista do Home Assistant acompanha da Minha lista: os nomes e os comprados hoje."""
    today = dates.today_br()
    return {(text.norm(config.name_of_item(i)), isinstance(i, dict) and today in (i.get("compras") or [])) for i in cfg.get("lista") or [] if config.name_of_item(i)}


def _outside_consumables(a):
    """Os consumíveis do InventarIA para o comprei, lidos antes da cfg_lock (só na compra de hoje, ligado)."""
    if not restock.restock_enabled(config.load_config(), "inventario") or str(a.get("data") or dates.today_br()) != dates.today_br():
        return []
    return inventory.consumiveis_inventaria()["itens"]


def sync_enabled(cfg):
    conf = cfg.get("sync") or {}
    return bool(conf.get("ativo")) and str(conf.get("entidade") or "").startswith("todo.")


def _sync_soon():
    threading.Thread(target=_sync, daemon=True).start()


def _sync():
    try:
        sync_list()
    except Exception as e:  # noqa: BLE001
        state.SYNC["erro"] = settings.with_reason(state.NO_SYNC, e)
