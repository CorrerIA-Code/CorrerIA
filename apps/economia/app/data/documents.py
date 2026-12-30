"""Cada arquivo de antes virou um documento do banco."""
from shared import database
import json
import os
from datetime import datetime

from data import config, files as data_files
import settings
from shared import safe_files

# Um banco só, o /data/economia.db (database.py). O resto do código continua pedindo pelo nome do arquivo: o ler_json e o write_json levam ao
# banco os que estão aqui. As chaves (segredos.json) e o que vem da internet e se refaz sozinho ficam em arquivos
DOCS = {
    "config": {"arquivo": "config.json", "listas": {"lista": "lista", "historico": "historico", "reposicao": "reposicao", "cupons_meus": "cupons"}, "principal": True},
    "ofertas": {"arquivo": "ofertas.json", "listas": {"lista": "ofertas_da_lista", "categorias": "ofertas_categorias"}},
    "comparacoes": {"arquivo": "comparacoes.json"},
    "precos_dia": {"arquivo": "precos_dia.json"},
    "pagos": {"arquivo": "pagos.json"},
    "gastos": {"arquivo": "gastos.json", "mapas": {"dias": "gastos_dias"}},
    "combustivel": {"arquivo": "combustivel_mes.json", "mapas": {"meses": "combustivel_meses"}},
    "baixou": {"arquivo": "baixou.json"},
    "uso_ia": {"arquivo": "uso_ia.json", "mapas": {"dias": "uso_ia_dias"}, "listas": {"ultimas": "uso_ia_ultimas"}},
}
OF_BANK = {d["arquivo"]: n for n, d in DOCS.items()}
_NETWORK = "coalesce((SELECT json_extract(r.value, '$.nome') FROM ofertas_categorias c, json_each(c.dados, '$.redes') r WHERE json_extract(r.value, '$.id') = {id} LIMIT 1), {id})"
VIEW_MODES = {
    "v_lista": database.columns("lista", [("produto", "$.produto"), ("quantidade", "$.qtd"), ("compras", "json_array_length(dados, '$.compras')"),
                                       ("ultima_compra", "(SELECT max(c.value) FROM json_each(lista.dados, '$.compras') c)")]),
    "v_compras": "SELECT data, produto FROM (SELECT c.value AS data, json_extract(x.dados, '$.produto') AS produto FROM lista x, json_each(x.dados, '$.compras') c "
                 "UNION ALL SELECT c.value, json_extract(x.dados, '$.produto') FROM historico x, json_each(x.dados, '$.compras') c) ORDER BY data, produto",
    "v_historico": database.columns("historico", [("produto", "$.produto"), ("saiu_da_lista_em", "$.saiu"), ("compras", "json_array_length(dados, '$.compras')")]),
    "v_reposicao": database.columns("reposicao", [("id", "id"), ("nome", "$.nome"), ("a_cada", "$.cada"), ("unidade", "$.unidade"), ("desde", "$.desde")]),
    "v_cupons": database.columns("cupons", [("loja", _NETWORK.format(id="json_extract(cupons.dados, '$.rede')")), ("beneficio", "$.beneficio"), ("codigo", "$.codigo"),
                                         ("produto", "$.produto"), ("vale_ate", "$.valido_ate")]),
    "v_precos_das_lojas": "SELECT json_extract(o.dados, '$.produto') AS produto, " + _NETWORK.format(id="p.key") + " AS loja, p.value AS preco "
                          "FROM ofertas_da_lista o, json_each(o.dados, '$.precos') p ORDER BY o.ordem, preco",
    "v_ofertas": "SELECT json_extract(k.dados, '$.nome') AS categoria, " + _NETWORK.format(id="json_extract(o.value, '$.rede')") + " AS loja, "
                 "json_extract(o.value, '$.produto') AS produto, json_extract(o.value, '$.preco') AS preco, json_extract(o.value, '$.preco_de') AS preco_de "
                 "FROM ofertas_categorias k, json_each(k.dados, '$.ofertas') o ORDER BY k.ordem, o.key",
    "v_precos_por_dia": "SELECT json_extract(g.dados, '$.nome') AS produto, d.key AS dia, json_extract(d.value, '$[0]') AS menor_preco, json_extract(d.value, '$[1]') AS loja, "
                        "json_extract(d.value, '$[2]') AS preco_medio FROM geral g, json_each(g.dados, '$.dias') d WHERE g.doc = 'precos_dia' ORDER BY produto, dia",
    "v_pagos": "SELECT g.chave AS produto, json_extract(p.value, '$[0]') AS data, json_extract(p.value, '$[1]') AS preco, json_extract(p.value, '$[2]') AS loja "
               "FROM geral g, json_each(g.dados) p WHERE g.doc = 'pagos' ORDER BY data, produto",
    "v_gastos": "SELECT d.id AS dia, json_extract(g.value, '$.loja') AS loja, json_extract(g.value, '$.total') AS total, json_extract(g.value, '$.produto') AS produto, "
                "json_extract(g.value, '$.fonte') AS de_onde_veio FROM gastos_dias d, json_each(d.dados) g ORDER BY dia, g.key",
    "v_uso_ia": database.columns("uso_ia_dias", [("dia", "id"), ("pedidos", "$.chamadas"), ("tokens", "$.tokens"), ("segundos", "$.segundos"), ("erros", "$.erros"),
                                              ("sem_limite", "$.cota"), ("custo_dolar", "$.custo_usd")]),
}


def _left_out(text):
    """O banco e um config.json de uma versão antiga, os dois com dados: o que não vale mais vai para as Versões anteriores."""
    os.makedirs(settings.VERSIONS, exist_ok=True)
    safe_files.write(os.path.join(settings.VERSIONS, f"config-{datetime.now():%Y%m%d-%H%M%S}-antiga.json"), data_files.json_bytes(json.loads(text), 2))


DATABASE = database.Database(settings.DATA, "economia", DOCS, VIEW_MODES, settings.VERSION, lambda *t: settings.log(" ".join(str(x) for x in t)), _left_out)


def _doc(full_path):
    """O documento do banco que era este arquivo, ou None."""
    return OF_BANK.get(os.path.basename(full_path)) if os.path.dirname(full_path) == settings.DATA else None


def _cleaned(datum):
    """O dado como ele volta de um arquivo JSON: as chaves em texto e sem as metades de emoji."""
    return json.loads(data_files.json_bytes(datum))


def _read_from_database(doc, full_path, default_value):
    """O que não abre: o _redo_database; num arquivo, a cópia dele fica ao lado."""
    for occasion in range(2):
        try:
            return DATABASE.read(doc)
        except FileNotFoundError:
            return default_value
        except ValueError as e:
            if not occasion and os.path.exists(DATABASE.file):
                config._redo_database(e)
            else:
                config._store_bad(DATABASE.file if os.path.exists(DATABASE.file) else full_path, f"não abriu ({e})")
                break
    return default_value


def _write_to_database(doc, d):
    try:
        try:
            DATABASE.write(doc, d)
        except database.DatabaseDamaged as e:  # estragou desde a última leitura
            config._redo_database(e)
            DATABASE.write(doc, d)
    except database.DatabaseDamaged as e:  # para quem grava, é o disco com defeito
        raise OSError(str(e)) from e
