"""Que função responde a cada ferramenta."""
import threading

from ai import usage
from assistant import definitions, files as assistant_files, list_tools, option_tools, price_tools, restock_tools, store_tools
from data import backup, config, files as data_files, journal, versions
from integrations import inventory
from services import at_home, list_sync, restock, tastes
import settings
import state
from stores import find
from assistant import schema

FERR_IMPL = {"cep": store_tools._ferr_cep, "carrinho": price_tools._ferr_carrinho, "roteiro": store_tools._ferr_roteiro, "lista": list_tools._ferr_lista, "agora": lambda a, cfg, of: restock_tools._ferr_agora(a, cfg, of), "preco": price_tools._ferr_preco,
             "indicadores": lambda a, cfg, of: price_tools._ferr_indicadores(a, cfg, of),
             "cotas": lambda a, cfg, of: price_tools._ferr_cotas(a, cfg, of),
             "escolher_marca": lambda a, cfg, of: price_tools._ferr_marcas(a, cfg, of), "avaliar_produto": lambda a, cfg, of: price_tools._ferr_avaliar(a, cfg, of), "historico_precos": price_tools._ferr_historico_precos, "preco_bom": price_tools._ferr_preco_bom, "combustivel": price_tools._ferr_combustivel, "ofertas": price_tools._ferr_ofertas, "promocoes": price_tools._ferr_promocoes, "cupons": store_tools._ferr_cupons,
             "por_na_lista": list_tools._ferr_por, "por_acabando": list_tools._ferr_por_acabando, "tirar_da_lista": list_tools._ferr_tirar, "comprei": list_tools._ferr_comprei,
             "reposicao": restock_tools._ferr_reposicao, "repor": restock_tools._ferr_repor, "repor_dias": restock_tools._ferr_repor_dias, "reposto": restock_tools._ferr_reposto,
             "mudar_item": list_tools._ferr_mudar, "nova_lista": list_tools._ferr_nova_lista, "guardar_cupom": store_tools._ferr_guardar_cupom,
             "lojas": store_tools._ferr_lojas, "mudar_loja": store_tools._ferr_mudar_loja, "buscar_agora": None,  # A busca roda pelo buscar_agora_correria
             "ler_arquivo": None,  # Recebe o arquivo; roda pelo ler_arquivo_correria
             "como_usar": lambda a, cfg, of: option_tools._ferr_como_usar(a, cfg, of),
             "opcoes": lambda a, cfg, of: option_tools._ferr_opcoes(a, cfg, of), "mudar_opcoes": lambda a, cfg, of: option_tools._ferr_mudar_opcoes(a, cfg, of),
             "esconder_oferta": lambda a, cfg, of: option_tools._ferr_esconder(a, cfg, of), "nunca_mostrar": lambda a, cfg, of: price_tools._ferr_nunca(a, cfg, of),
             "clube": lambda a, cfg, of: store_tools._ferr_clube(a, cfg, of), "desconto_loja": lambda a, cfg, of: store_tools._ferr_desconto(a, cfg, of),
             "escolher_loja": lambda a, cfg, of: list_tools._ferr_escolher(a, cfg, of),
             "apagar_cupom": lambda a, cfg, of: store_tools._ferr_apagar_cupom(a, cfg, of), "tirar_da_reposicao": lambda a, cfg, of: restock_tools._ferr_tirar_rep(a, cfg, of),
             "editar_lista": lambda a, cfg, of: list_tools._ferr_editar_lista(a, cfg, of), "fazer_backup": None,
             "reclame_aqui": store_tools._ferr_reclame, "site_da_loja": store_tools._ferr_site}


def conferir_argumentos(nome, a):
    """Um campo que a ferramenta não tem é recusado, com os que valem, para a IA corrigir na hora (a frase do
    InventarIA e do OdisseIA). Antes a ferramenta dizia que fez e o campo se perdia: «quantidade» no por_na_lista."""
    campos = next(f["entrada"]["properties"] for f in definitions.FERRAMENTAS_CORRERIA if f["nome"] == nome)
    sobra = sorted(str(k) for k in a if k not in campos)
    if sobra:
        raise schema.ErroFerramenta(f"Argumento desconhecido: {', '.join(sobra)}. Valem: {', '.join(campos) or 'nenhum'}.")


def usar_ferramenta(nome, argumentos, cliente="CorrerIA", anexo=None, anexos=None):
    """Uma ferramenta chamada pelo CorrerIA. As de gravar mudam a lista com a revisão nova e entram no diário, para a
    página que estava aberta com a revisão velha juntar ao gravar (como a lista do Home Assistant)."""
    a = argumentos if isinstance(argumentos, dict) else {}
    conferir_argumentos(nome, a)
    if nome == "ler_arquivo":
        return assistant_files.ler_arquivo_correria(a, anexo, anexos)
    if nome == "fazer_backup":  # O Backup de Mais › Configurações › Dados
        try:
            backup.criar_backup()
        except settings.ErroBusca as e:
            raise schema.ErroFerramenta(str(e)) from None
        b = (backup.listar_backups() or [{}])[0]
        settings.log(f"CorrerIA ({cliente}): fazer_backup")
        return f"Backup salvo em share/economia/{b.get('nome') or b.get('arquivo') or ''}.".replace("/.", ".")
    if nome == "buscar_agora":
        texto = price_tools.buscar_agora_correria(a)
        settings.log(f"CorrerIA ({cliente}): buscar_agora")
        return texto
    gravar = next(f["grava"] for f in definitions.FERRAMENTAS_CORRERIA if f["nome"] == nome)
    of = tastes.sem_odiados(data_files.ler_json(settings.OFERTAS, {}) or {})  # A IA também nunca sugere um odiado
    if not gravar:
        return FERR_IMPL[nome](a, config.ler_config(), of)
    fora = {}
    if nome == "por_na_lista":  # Os itens do InventarIA lidos antes, fora da _cfg_trava
        at_home.em_casa()
    if nome == "comprei":  # a revisão completa: o InventarIA (até 6 s por endereço) fora da _cfg_trava, antes e depois
        fora = {"cons": list_sync._consumiveis_fora(a), "avisar": []}
    if nome == "por_acabando":  # Os consumíveis do InventarIA lidos antes, fora da _cfg_trava
        fora = {"cons": inventory.consumiveis_inventario()["itens"] if restock.repor_ligado(config.ler_config(), "inventario") and a.get("de") not in ("reposicao",) else []}
    with state._cfg_trava:
        cfg = config.ler_config()
        lista_antes = list_sync._lista_que_o_ha_ve(cfg)
        texto, mudanca = FERR_IMPL[nome](a, cfg, of, **fora)
        if mudanca:
            try:
                versions.guardar_versao("auto")
            except OSError as e:
                settings.log(f"versão anterior: {e}")
            rev = config.gravar_config(cfg, por="CorrerIA")["rev"]
            muds = mudanca if isinstance(mudanca, list) else [mudanca]  # O comprei de vários itens devolve um de cada
            journal._no_diario(muds, rev)
            settings.log(f"CorrerIA ({cliente}): {nome} {'; '.join(m['produto'] for m in muds)}")
    avisos = fora.get("avisar") or []
    for _, con, ate in [x for x in avisos if x[0] == "desfazer" and len(x) == 3]:
        inventory.inventario_desfazer(con, ate)
    texto += list_tools._inv_soube([inventory.inventario_comprado(*x) for x in avisos if len(x) == 2])  # todos avisados, uma frase só
    if gravar and mudanca and nome == "mudar_opcoes" and "sensores" in a:  # O que o PUT /api/config põe para andar
        threading.Thread(target=usage.publica_sensor_uso, daemon=True).start()
    if mudanca and nome == "mudar_opcoes" and ("mercados_que_entregam" in a or "distancia_entrega_km" in a):
        threading.Thread(target=find._regiao_logo, daemon=True).start()  # Lê os mercados da distância nova, como a tela
    if gravar and mudanca and list_sync.sync_ligado(cfg) and list_sync._lista_que_o_ha_ve(cfg) != lista_antes:
        # Com a Lista do Home Assistant ligada, vai para lá na hora (sem esperar a volta de cada minuto). Só quando a lista mudou (a frase vinha
        # também ao guardar um cupom, deixar uma loja ou mudar uma opção)
        list_sync._sincronizar_logo()
        texto += " A lista do Home Assistant acompanha."
    return texto
