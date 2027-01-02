"""Que função responde a cada ferramenta."""
import threading

from ai import usage
from assistant import definitions_economia as definitions, files as assistant_files, food_tools, fuel_tools, list_tools, option_tools, price_tools, restock_tools, store_tools
from data import backup, config, files as data_files, versions
from integrations import inventory
from services import at_home, fuel, list_sync, restock, tastes
import settings
import state
from stores import find
from assistant import schema
from shared.late_call import after

TOOL_IMPL = {"cep": store_tools._tool_cep, "carrinho": price_tools._tool_cart, "roteiro": store_tools._tool_itinerary, "lista": list_tools._tool_list, "agora": after(restock_tools, "_tool_now"), "preco": price_tools._tool_price,
             "indicadores": after(price_tools, "_tool_indices"),
             "cotas": after(price_tools, "_tool_quotas"),
             "escolher_marca": after(price_tools, "_tool_brands"), "avaliar_produto": after(price_tools, "_tool_rate"), "historico_precos": price_tools._tool_price_history, "preco_bom": price_tools._tool_good_price, "combustivel": fuel_tools._tool_fuel, "abastecimentos": fuel_tools._tool_refuels, "abasteci": fuel_tools._tool_refuel,
             "apagar_abastecimento": fuel_tools._tool_delete_refuel, "ofertas": price_tools._tool_offers, "promocoes": price_tools._tool_promotions, "cupons": store_tools._tool_coupons,
             "por_na_lista": list_tools._tool_put_asking, "por_acabando": list_tools._tool_put_running_low, "tirar_da_lista": list_tools._tool_remove, "comprei": list_tools._tool_i_bought,
             "reposicao": restock_tools._tool_restocking, "repor": restock_tools._tool_restock, "repor_dias": restock_tools._tool_restock_days, "reposto": restock_tools._tool_restocked,
             "mudar_item": list_tools._tool_change, "nova_lista": list_tools._tool_new_list, "guardar_cupom": store_tools._tool_store_coupon,
             "lojas": store_tools._tool_stores, "mudar_loja": store_tools._tool_change_store, "buscar_agora": None,  # A busca roda pelo fetch_correria_now
             "ler_arquivo": None,  # Recebe o arquivo; roda pelo read_correria_file
             "como_usar": after(option_tools, "_tool_how_to_use"),
             "opcoes": after(option_tools, "_tool_options"), "mudar_opcoes": after(option_tools, "_tool_change_options"),
             "esconder_oferta": after(option_tools, "_tool_hide"), "nunca_mostrar": after(price_tools, "_tool_never"), "nao_pode_comer": after(food_tools, "_tool_food"),
             "clube": after(store_tools, "_tool_club"), "desconto_loja": after(store_tools, "_tool_discount"),
             "escolher_loja": after(list_tools, "_tool_choose"),
             "apagar_cupom": after(store_tools, "_tool_delete_coupon"), "tirar_da_reposicao": after(restock_tools, "_tool_remove_restock"),
             "editar_lista": after(list_tools, "_tool_edit_list"), "fazer_backup": None,
             "reclame_aqui": store_tools._tool_complaints, "site_da_loja": store_tools._tool_site}


def check_arguments(name, a):
    """Um campo que a ferramenta não tem é recusado, com os que valem, para a IA corrigir na hora: ignorado, ela diria que fez, e o campo se
    perderia."""
    fields = next(f["entrada"]["properties"] for f in definitions.CORRERIA_TOOLS if f["nome"] == name)
    leftover = sorted(str(k) for k in a if k not in fields)
    if leftover:
        raise schema.ToolError(f"Argumento desconhecido: {', '.join(leftover)}. Valem: {', '.join(fields) or 'nenhum'}.")


def use_tool(name, arguments, client="CorrerIA", attachment=None, attachments=None):
    """Uma ferramenta chamada pelo CorrerIA. As de gravar mudam a lista com a revisão nova e entram no diário, para a página aberta com a
    revisão anterior juntar ao gravar."""
    a = arguments if isinstance(arguments, dict) else {}
    check_arguments(name, a)
    if name == "ler_arquivo":
        return assistant_files.read_correria_file(a, attachment, attachments)
    if name == "fazer_backup":  # O Backup de Mais › Configurações › Dados
        try:
            backup.create_backup()
        except settings.SearchError as e:
            raise schema.ToolError(str(e)) from None
        b = (backup.list_backups() or [{}])[0]
        settings.log(f"CorrerIA ({client}): fazer_backup")
        return f"Backup salvo em share/economia/{b.get('nome') or b.get('arquivo') or ''}.".replace("/.", ".")
    if name == "buscar_agora":
        text = price_tools.fetch_correria_now(a)
        settings.log(f"CorrerIA ({client}): buscar_agora")
        return text
    write = next(f["grava"] for f in definitions.CORRERIA_TOOLS if f["nome"] == name)
    of = tastes.without_disliked(data_files.read_json(settings.OFFERS, {}) or {})  # A IA também nunca sugere um odiado
    if not write:
        return TOOL_IMPL[name](a, config.load_config(), of)
    outside = {}
    if name == "por_na_lista":  # os itens do InventarIA lidos fora da cfg_lock
        at_home.at_home()
    if name == "comprei":  # o InventarIA (até 6 s por endereço) fora da cfg_lock, antes e depois
        outside = {"cons": list_sync._outside_consumables(a), "notify": []}
    if name == "por_acabando":  # os consumíveis do InventarIA lidos fora da cfg_lock
        outside = {"cons": inventory.consumiveis_inventaria()["itens"] if restock.restock_enabled(config.load_config(), "inventario") and a.get("de") not in ("reposicao",) else []}
    if name == "abasteci" and a.get("posto"):
        outside = {"prices": fuel.fuel_state()}
    with state.cfg_lock:
        cfg = config.load_config()
        list_before = list_sync._list_ha_sees(cfg)
        text, change_info = TOOL_IMPL[name](a, cfg, of, **outside)
        if change_info:
            try:
                versions.store_version("auto")
            except OSError as e:
                settings.log(f"versão anterior: {e}")
            config.write_config(cfg, by="CorrerIA")
            changes_list = change_info if isinstance(change_info, list) else [change_info]  # O comprei de vários itens devolve um de cada
            settings.log(f"CorrerIA ({client}): {name} {'; '.join(m['produto'] for m in changes_list)}")
    notices = outside.get("notify") or []
    for _, con, until in [x for x in notices if x[0] == "desfazer" and len(x) == 3]:
        inventory.inventaria_desfazer(con, until)
    text += list_tools._inv_learned([inventory.inventaria_comprado(*x) for x in notices if len(x) == 2])  # todos avisados, uma frase só
    if write and change_info and name == "mudar_opcoes" and "sensores" in a:  # O que o PUT /api/config põe para andar
        threading.Thread(target=usage.publishes_usage_sensor, daemon=True).start()
    if change_info and name == "mudar_opcoes" and ("mercados_que_entregam" in a or "distancia_entrega_km" in a):
        threading.Thread(target=find._region_logo, daemon=True).start()  # Lê os mercados da distância nova, como a tela
    if write and change_info and list_sync.sync_enabled(cfg) and list_sync._list_ha_sees(cfg) != list_before:
        # Com a Lista do Home Assistant ligada, vai para lá na hora, sem esperar a volta de cada minuto. Só quando a lista mudou (guardar um
        # cupom ou deixar uma loja não conta)
        list_sync._sync_soon()
        text += " A lista do Home Assistant acompanha."
    return text
