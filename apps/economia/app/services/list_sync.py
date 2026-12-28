"""A Minha lista junto com a lista do Home Assistant."""
import secrets
import threading
import time

from ai import usage
from data import config, files as data_files, journal
from helpers import dates, text
from integrations import home_assistant, inventory, purchases, sensors
from services import fuel, generics, restock, shopping_list
import settings
import state
from stores import benefits, routine, site_age

_sync_trava = threading.Lock()


def sincronizar_lista():
    """Uma volta de cada vez: a de cada minuto, a do CorrerIA e a da tela liam o mesmo estado e mandavam o mesmo item novo ao HA duas vezes. Esta
    trava vem antes da _cfg_trava, nunca dentro dela."""
    with _sync_trava:
        _sincronizar_lista()


def _consumiveis_da_volta(cfg, itens, estado, hoje):
    """Os consumíveis do InventarIA, só quando há uma compra nova para avisar lá (um item concluído desde a volta anterior e
    sem a compra de hoje aqui). Lidos antes da _cfg_trava: ele leva até 6 s por endereço."""
    if not restock.repor_ligado(cfg, "inventario"):
        return []
    ja = {text.norm(config.nome_item(i)) for i in cfg.get("lista") or [] if isinstance(i, dict) and hoje in (i.get("compras") or [])}
    for it in itens:
        nome = str(it.get("summary") or "").strip()[:120]
        if it.get("status") == "completed" and estado["status"].get(str(it.get("uid") or nome)) not in (None, "completed") and text.norm(nome) not in ja:
            return inventory.consumiveis_inventario()["itens"]
    return []


def _comprou_la(cfg, produto, cons, hoje):
    """O item concluído na lista do Home Assistant recomeça a Reposição dele, como o Comprei hoje da tela. Devolve (o item
    da Reposição, ou None; o que o reabrir no mesmo dia desfaz: a data de onde ela contava e o consumível, com o Dura até dele)."""
    volta, reps = {"dia": hoje}, restock.itens_reposicao(cfg)
    r = purchases._repor_do_nome(cfg, reps, produto)
    if r:
        r["id"] = r.get("id") or "r" + secrets.token_hex(4)
        volta.update(rep=r["id"], desde=r["desde"])
        r["desde"] = hoje
    c = purchases.consumivel_de(produto, cons)
    if c:
        volta.update(con=c["nome"], dura_ate=c.get("dura_ate") or "")
    return r, volta


def _reabriu_la(cfg, estado, k, hoje):
    """O contrário do _comprou_la, quando a compra veio de lá e é de hoje. Devolve (se era; o item da Reposição que voltou a
    contar de antes, ou None; o consumível e o Dura até de antes, ou None). Vazio, o consumível não tinha duração, e lá a
    validade da embalagem volta."""
    la = estado["de_la"].pop(k, None)
    la = la if isinstance(la, dict) else {"dia": la}  # a 1.152.0 guardava só o dia
    if la.get("dia") != hoje:
        return False, None, None
    for campo, antes in (("rep", "desde"), ("con", "dura_ate")):
        # o Leite integral e o Leite desnatado concluídos no mesmo dia, com um Leite só na Reposição: ela segue contando do outro
        irmao = next((x for x in estado["de_la"].values() if isinstance(x, dict) and x.get("dia") == hoje and x.get(campo) == la.get(campo)), None) if la.get(campo) else None
        if irmao:
            irmao[antes] = min(irmao[antes], la[antes])
            la[campo] = None
    r = next((x for x in restock.itens_reposicao(cfg) if la.get("rep") and x.get("id") == la["rep"] and x["desde"] == hoje), None)
    if r:
        r["desde"] = la["desde"]
    return True, r, (la["con"], la["dura_ate"]) if la.get("con") else None


def _sincronizar_lista():
    cfg = config.ler_config()
    conf = cfg.get("sync") or {}
    ent = str(conf.get("entidade") or "").strip()
    if not conf.get("ativo") or not ent.startswith("todo."):
        return
    estado = data_files.ler_json(settings.SYNC_FILE, {}) or {}
    primeira = estado.get("entidade") != ent
    if primeira:
        estado = {"entidade": ent, "status": {}, "enviados": [text.norm(config.nome_item(i)) for i in cfg.get("lista") or []], "acabando": {}}
    estado.setdefault("nomes", {})  # O nome (norm) de cada uid do HA, para saber o que saiu de lá
    estado.setdefault("comprado", {})  # A compra de hoje que o HA já sabe (o dia), por item: a mandada e, na 1.152.0, a de lá
    # A compra anotada porque o item foi concluído lá: reaberto no mesmo dia, ela sai. Com o que ela mudou ({dia, rep, desde, con, dura_ate}, do
    # _comprou_la)
    estado.setdefault("de_la", {})
    itens = home_assistant.itens_ha(ent)
    hoje = dates.hoje_br()
    cons = _consumiveis_da_volta(cfg, itens, estado, hoje)
    mudancas, avisar, desfazer = [], [], []
    enviados = set(estado.get("enviados") or [])
    with state._cfg_trava:
        cfg = config.ler_config()
        lista = cfg.setdefault("lista", [])
        idx = {text.norm(config.nome_item(i)): i for i in lista if isinstance(i, dict)}
        a_fazer_la = {text.norm(it.get("summary") or "") for it in itens if it.get("status") == "needs_action"}
        for it in itens:
            nome = str(it.get("summary") or "").strip()[:120]
            if len(nome) < 2 and nome.isascii():  # Um emoji sozinho é um nome
                continue
            uid, situacao, k = str(it.get("uid") or nome), it.get("status"), text.norm(nome)
            antes = estado["status"].get(uid)
            de = estado["nomes"].get(uid)
            if de and k and de != k and de not in a_fazer_la:
                # O mesmo item (o uid) com outro nome foi renomeado lá: troca o nome aqui também. Antes ficavam os dois, e o Comprei de lá valia só
                # para o novo
                velho = config.nome_item(idx[de]) if de in idx else ""
                if velho and shopping_list.renomear_item(cfg, velho, nome):
                    idx = {text.norm(config.nome_item(i)): i for i in lista if isinstance(i, dict)}
                    mudancas.append({"tipo": "nome", "produto": velho, "para": nome, "data": hoje})
                    enviados.add(k)
                    for guardado in ("comprado", "acabando", "de_la"):  # O de_la também: reaberto com o nome novo, desfaz
                        if de in estado[guardado]:
                            estado[guardado][k] = estado[guardado].pop(de)
                elif k not in idx:  # o de antes já tinha saído daqui: o nome novo entra como um item novo de lá
                    antes = None
                enviados.discard(de)
            # (um que o EconomIA conhecia e saiu da Minha lista não volta: sai do HA logo abaixo)
            if situacao == "needs_action" and antes is None and k not in idx and k not in enviados:
                idx[k] = {"produto": nome, "compras": [], "origem": "ha"}
                lista.append(idx[k])
                enviados.add(k)
                mudancas.append({"tipo": "novo", "produto": nome})
            if situacao == "completed" and antes is not None and antes != "completed":
                if k not in idx:
                    idx[k] = {"produto": nome, "compras": [], "origem": "ha"}
                    lista.append(idx[k])
                    enviados.add(k)
                if hoje not in idx[k].setdefault("compras", []):
                    idx[k]["compras"].append(hoje)
                    shopping_list.marca_comprado(cfg, idx[k]["produto"])
                    rep, estado["de_la"][k] = _comprou_la(cfg, idx[k]["produto"], cons, hoje)
                    mudancas.append({"tipo": "compra", "produto": idx[k]["produto"], "data": hoje, **({"repor": dict(rep)} if rep else {})})
                    avisar += [estado["de_la"][k]["con"]] if estado["de_la"][k].get("con") else []
                estado["comprado"][k] = hoje
            if situacao == "needs_action" and antes == "completed" and k in idx:
                # Reaberto lá (um toque errado, ou é para comprar outra vez): volta a faltar aqui. Antes, no mesmo dia, o app concluía o item de novo
                # lá no minuto seguinte
                de_la, rep, con = _reabriu_la(cfg, estado, k, hoje)
                dia = hoje if de_la else None
                if dia:
                    estado["comprado"].pop(k, None)
                desfazer += [con] if con else []
                if shopping_list.reabre_item(cfg, nome, dia) or rep:
                    mudancas.append({"tipo": "reabriu", "produto": nome, "data": dia, **({"repor": dict(rep)} if rep else {})})
            estado["status"][uid] = situacao
            estado["nomes"][uid] = k
        # O que foi apagado da lista do HA (estava a fazer e sumiu) sai da Minha lista, para o histórico. Se sumir quase tudo de uma vez, é o HA que
        # não respondeu direito: fica para a próxima volta.
        agora_uids = {str(it.get("uid") or str(it.get("summary") or "").strip()[:120]) for it in itens}
        sumiram = [u for u, sit in estado["status"].items() if sit == "needs_action" and u not in agora_uids]
        a_fazer = sum(1 for sit in estado["status"].values() if sit == "needs_action")
        if sumiram and not (len(sumiram) > 3 and len(sumiram) * 2 > a_fazer):
            for u in sumiram:
                k = estado["nomes"].get(u)
                item = idx.get(k) if k and k not in a_fazer_la else None  # Apagado um repetido, o outro continua lá
                if item is not None and item in lista:
                    lista.remove(item)
                    shopping_list.vai_pro_historico(cfg, item, hoje)
                    idx.pop(k, None)
                    mudancas.append({"tipo": "saiu", "produto": item.get("produto"), "data": hoje})
                estado["status"].pop(u, None)
                estado["nomes"].pop(u, None)
        elif sumiram:
            settings.log(f"lista do HA: {len(sumiram)} itens sumiram de uma vez; fica para a próxima volta")
        if mudancas:
            journal._no_diario(mudancas, config.gravar_config(cfg, por="Home Assistant")["rev"])
            settings.log(f"lista do HA: {len(mudancas)} mudança(s)")
            # Guardado já aqui: se o Home Assistant parar no meio dos pedidos abaixo, o reabrir de hoje continua desfazendo
            estado["enviados"] = sorted(enviados)
            data_files.gravar_json(settings.SYNC_FILE, estado)
    for con, ate in desfazer:  # O InventarIA fora da _cfg_trava, e o de desfazer antes do aviso da compra
        inventory.inventario_desfazer(con, ate)
    for con in dict.fromkeys(avisar):
        inventory.inventario_comprado(con)
    # do EconomIA para a lista do HA
    pendentes = {text.norm(i.get("summary") or "") for i in itens if i.get("status") == "needs_action"}
    nome_ha = {text.norm(i.get("summary") or ""): i.get("uid") or i.get("summary") for i in itens if i.get("status") == "needs_action"}
    mandou = 0
    atuais0 = {text.norm(config.nome_item(i)) for i in cfg.get("lista") or [] if isinstance(i, dict)}
    # O que saiu da Minha lista (Tirar da lista, Limpar) sai da lista do HA; o Comprei de hoje a conclui lá
    for k in sorted(enviados - atuais0):
        if k in pendentes:
            home_assistant.ha_api("POST", "/services/todo/remove_item", {"entity_id": ent, "item": nome_ha[k]})
            # O que o app mesmo tirou de lá não conta como "apagado no HA" na volta seguinte (senão, depois de um Começar do zero, a versão
            # restaurada perdia de novo esses itens)
            estado["status"].pop(str(nome_ha[k]), None)
            estado["nomes"].pop(str(nome_ha[k]), None)
            pendentes.discard(k)
            mandou += 1
    for item in cfg.get("lista") or []:
        if not isinstance(item, dict):
            continue
        k, compras = text.norm(config.nome_item(item)), [c for c in item.get("compras") or [] if dates.data_ok(c)]
        if k in pendentes and compras and max(compras) == hoje and estado["comprado"].get(k) != hoje:
            home_assistant.ha_api("POST", "/services/todo/update_item", {"entity_id": ent, "item": nome_ha[k], "status": "completed"})
            estado["comprado"][k] = hoje
            pendentes.discard(k)
            enviados.add(k)
            mandou += 1
    for item in cfg.get("lista") or []:
        if not isinstance(item, dict):
            continue
        nome, k = config.nome_item(item), text.norm(config.nome_item(item))
        if not nome or k in pendentes:
            continue
        if conf.get("enviar_novos", True) and k not in enviados:
            home_assistant.ha_api("POST", "/services/todo/add_item", {"entity_id": ent, "item": nome})
            estado["de_la"].pop(k, None)  # Posto de volta pelo app, não reaberto por alguém
            pendentes.add(k)
            mandou += 1
        elif conf.get("enviar_acabando", True):
            dias, prevista = shopping_list.ritmo_info(item)
            if dias is not None and dias <= 1 and estado["acabando"].get(k) != prevista:
                home_assistant.ha_api("POST", "/services/todo/add_item", {"entity_id": ent, "item": nome})
                estado["acabando"][k] = prevista
                estado["de_la"].pop(k, None)
                pendentes.add(k)
                mandou += 1
        enviados.add(k)
    atuais = {text.norm(config.nome_item(i)) for i in cfg.get("lista") or [] if isinstance(i, dict)}
    estado["enviados"] = sorted(k for k in enviados if k in atuais)
    for g in ("comprado", "de_la"):
        estado[g] = {k: v for k, v in estado[g].items() if k in atuais and (v.get("dia") if isinstance(v, dict) else v) == hoje}
    data_files.gravar_json(settings.SYNC_FILE, estado)
    state.SYNC.update({"ultima": dates.agora(), "erro": None, "chegaram": state.SYNC["chegaram"] + len(mudancas), "enviados": state.SYNC["enviados"] + mandou})


def laco_sincronizacao():
    while True:
        if usage._sensor_dia["dia"] != dates.hoje_br() and home_assistant.token_ha():
            usage.publica_sensor_uso()
        try:
            fuel.combustivel_na_hora()  # O Buscar o preço a cada
        except Exception as e:  # noqa: BLE001
            settings.log(f"combustível na hora: {e}")
        # O Encontrar lojas a cada e o Procurar os benefícios a cada; Os sites que ficaram para depois
        for na_hora in (routine.lojas_na_hora, benefits.ben_na_hora, site_age.sites_na_hora, generics.cmed_na_hora):  # A tabela da Anvisa, uma vez por semana
            try:
                na_hora()
            except Exception as e:  # noqa: BLE001
                settings.log(f"{na_hora.__name__}: {e}")
        try:
            sensors.rodada_sensores()  # A volta depois de o Home Assistant reiniciar
        except Exception as e:  # noqa: BLE001
            settings.log(f"sensores da lista: {e}")
        try:
            if inventory._inv_fila() and restock.repor_ligado(config.ler_config(), "inventario"):  # A compra que espera o InventarIA voltar
                inventory.consumiveis_inventario()
        except Exception as e:  # noqa: BLE001
            settings.log(f"o InventarIA: {e}")
        try:
            sincronizar_lista()
        except settings.ErroBusca as e:
            state.SYNC["erro"] = str(e)
        except Exception as e:  # noqa: BLE001
            state.SYNC["erro"] = settings.com_motivo(state.SEM_SINCRONIZAR, e)
        time.sleep(settings.SYNC_INTERVALO)


def _lista_que_o_ha_ve(cfg):
    """O que a lista do Home Assistant acompanha da Minha lista: os nomes e os comprados hoje."""
    hoje = dates.hoje_br()
    return {(text.norm(config.nome_item(i)), isinstance(i, dict) and hoje in (i.get("compras") or [])) for i in cfg.get("lista") or [] if config.nome_item(i)}


def _consumiveis_fora(a):
    """Os consumíveis do InventarIA para o comprei, lidos antes da _cfg_trava (só na compra de hoje, ligado)."""
    if not restock.repor_ligado(config.ler_config(), "inventario") or str(a.get("data") or dates.hoje_br()) != dates.hoje_br():
        return []
    return inventory.consumiveis_inventario()["itens"]


def sync_ligado(cfg):
    conf = cfg.get("sync") or {}
    return bool(conf.get("ativo")) and str(conf.get("entidade") or "").startswith("todo.")


def _sincronizar_logo():
    threading.Thread(target=_sincronizar_ja, daemon=True).start()


def _sincronizar_ja():
    try:
        sincronizar_lista()
    except Exception as e:  # noqa: BLE001
        state.SYNC["erro"] = settings.com_motivo(state.SEM_SINCRONIZAR, e)
