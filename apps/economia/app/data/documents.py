"""Cada arquivo de antes virou um documento do banco."""
from shared import banco
import json
import os
from datetime import datetime

from data import config, files as data_files
import settings
from shared import arquivos

# Um banco só, o /data/economia.db (banco.py, igual nos apps em Python). O resto do código continua pedindo pelo nome do arquivo de antes: o ler_json
# e o gravar_json levam ao banco os que estão aqui. As chaves (segredos.json) e o que vem da internet e se refaz sozinho continuam em arquivos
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
DO_BANCO = {d["arquivo"]: n for n, d in DOCS.items()}
_REDE = "coalesce((SELECT json_extract(r.value, '$.nome') FROM ofertas_categorias c, json_each(c.dados, '$.redes') r WHERE json_extract(r.value, '$.id') = {id} LIMIT 1), {id})"
VISOES = {
    "v_lista": banco.colunas("lista", [("produto", "$.produto"), ("quantidade", "$.qtd"), ("compras", "json_array_length(dados, '$.compras')"),
                                       ("ultima_compra", "(SELECT max(c.value) FROM json_each(lista.dados, '$.compras') c)")]),
    "v_compras": "SELECT data, produto FROM (SELECT c.value AS data, json_extract(x.dados, '$.produto') AS produto FROM lista x, json_each(x.dados, '$.compras') c "
                 "UNION ALL SELECT c.value, json_extract(x.dados, '$.produto') FROM historico x, json_each(x.dados, '$.compras') c) ORDER BY data, produto",
    "v_historico": banco.colunas("historico", [("produto", "$.produto"), ("saiu_da_lista_em", "$.saiu"), ("compras", "json_array_length(dados, '$.compras')")]),
    "v_reposicao": banco.colunas("reposicao", [("id", "id"), ("nome", "$.nome"), ("a_cada", "$.cada"), ("unidade", "$.unidade"), ("desde", "$.desde")]),
    "v_cupons": banco.colunas("cupons", [("loja", _REDE.format(id="json_extract(cupons.dados, '$.rede')")), ("beneficio", "$.beneficio"), ("codigo", "$.codigo"),
                                         ("produto", "$.produto"), ("vale_ate", "$.valido_ate")]),
    "v_precos_das_lojas": "SELECT json_extract(o.dados, '$.produto') AS produto, " + _REDE.format(id="p.key") + " AS loja, p.value AS preco "
                          "FROM ofertas_da_lista o, json_each(o.dados, '$.precos') p ORDER BY o.ordem, preco",
    "v_ofertas": "SELECT json_extract(k.dados, '$.nome') AS categoria, " + _REDE.format(id="json_extract(o.value, '$.rede')") + " AS loja, "
                 "json_extract(o.value, '$.produto') AS produto, json_extract(o.value, '$.preco') AS preco, json_extract(o.value, '$.preco_de') AS preco_de "
                 "FROM ofertas_categorias k, json_each(k.dados, '$.ofertas') o ORDER BY k.ordem, o.key",
    "v_precos_por_dia": "SELECT json_extract(g.dados, '$.nome') AS produto, d.key AS dia, json_extract(d.value, '$[0]') AS menor_preco, json_extract(d.value, '$[1]') AS loja, "
                        "json_extract(d.value, '$[2]') AS preco_medio FROM geral g, json_each(g.dados, '$.dias') d WHERE g.doc = 'precos_dia' ORDER BY produto, dia",
    "v_pagos": "SELECT g.chave AS produto, json_extract(p.value, '$[0]') AS data, json_extract(p.value, '$[1]') AS preco, json_extract(p.value, '$[2]') AS loja "
               "FROM geral g, json_each(g.dados) p WHERE g.doc = 'pagos' ORDER BY data, produto",
    "v_gastos": "SELECT d.id AS dia, json_extract(g.value, '$.loja') AS loja, json_extract(g.value, '$.total') AS total, json_extract(g.value, '$.produto') AS produto, "
                "json_extract(g.value, '$.fonte') AS de_onde_veio FROM gastos_dias d, json_each(d.dados) g ORDER BY dia, g.key",
    "v_uso_ia": banco.colunas("uso_ia_dias", [("dia", "id"), ("pedidos", "$.chamadas"), ("tokens", "$.tokens"), ("segundos", "$.segundos"), ("erros", "$.erros"),
                                              ("sem_limite", "$.cota"), ("custo_dolar", "$.custo_usd")]),
}


def _ficou_de_fora(texto):
    """O banco e um config.json de uma versão antiga, os dois com dados: o que não vale mais vai para as Versões anteriores."""
    os.makedirs(settings.VERSOES, exist_ok=True)
    arquivos.gravar(os.path.join(settings.VERSOES, f"config-{datetime.now():%Y%m%d-%H%M%S}-antiga.json"), data_files.json_bytes(json.loads(texto), 2))


BANCO = banco.Banco(settings.DATA, "economia", DOCS, VISOES, settings.VERSAO, lambda *t: settings.log(" ".join(str(x) for x in t)), _ficou_de_fora)


def _doc(caminho):
    """O documento do banco que era este arquivo, ou None."""
    return DO_BANCO.get(os.path.basename(caminho)) if os.path.dirname(caminho) == settings.DATA else None


def _limpo(dado):
    """O dado como ele volta de um arquivo JSON: as chaves em texto e sem as metades de emoji."""
    return json.loads(data_files.json_bytes(dado))


def _ler_do_banco(doc, caminho, padrao):
    """O que não abre: o _refazer_banco; num arquivo de antes, a cópia dele fica ao lado."""
    for vez in range(2):
        try:
            return BANCO.ler(doc)
        except FileNotFoundError:
            return padrao
        except ValueError as e:
            if not vez and os.path.exists(BANCO.arquivo):
                config._refazer_banco(e)
            else:
                config._guardar_ruim(BANCO.arquivo if os.path.exists(BANCO.arquivo) else caminho, f"não abriu ({e})")
                break
    return padrao


def _gravar_no_banco(doc, d):
    try:
        try:
            BANCO.gravar(doc, d)
        except banco.Estragou as e:  # estragou desde a última leitura
            config._refazer_banco(e)
            BANCO.gravar(doc, d)
    except banco.Estragou as e:  # para quem grava, é o disco com defeito
        raise OSError(str(e)) from e
