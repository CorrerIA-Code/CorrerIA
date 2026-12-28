"""Os números dos Gráficos."""
import os

from services import graficos
from data import config, export, files as data_files
from helpers import dates, money, text
from services import fuel, price_history, restock, spending
import settings
from stores import names
from shared import arquivos

# O preço médio do combustível por mês, na cidade da casa (o gráfico Combustível, só com os Postos ligados), de cada leitura da ANP
# (/data/combustivel_mes.json: {versao, cidade, uf, meses: {AAAA-MM: {produto: [média, postos]}}}, 36 meses). De um mês lido duas vezes fica a
# leitura com mais postos; outra cidade começa de novo.
COMB_MES = os.path.join(settings.DATA, "combustivel_mes.json")
COMB_MESES = 36


def comb_mes_registrar(cidade, uf, linhas):
    try:
        por = {}
        for x in linhas or []:
            p, d, v = x.get("produto"), str(x.get("data") or ""), money.numero(x.get("preco"))
            if p in ("gasolina", "etanol") and dates.data_ok(d) and v:
                por.setdefault(d[:7], {}).setdefault(p, []).append(v)
        if not por:
            return
        with arquivos.trava(COMB_MES):
            s = data_files.ler_json(COMB_MES, {}) or {}
            ms = s.get("meses") if isinstance(s, dict) and s.get("cidade") == cidade and s.get("uf") == uf and isinstance(s.get("meses"), dict) else {}
            for m, ps in por.items():
                for p, vs in ps.items():
                    velho = (ms.get(m) or {}).get(p)
                    if not (isinstance(velho, list) and len(velho) > 1 and money.numero(velho[1]) and velho[1] > len(vs)):
                        ms.setdefault(m, {})[p] = [round(sum(vs) / len(vs), 3), len(vs)]
            data_files.gravar_json(COMB_MES, {"versao": 1, "cidade": cidade, "uf": uf, "meses": {m: ms[m] for m in sorted(ms)[-COMB_MESES:]}}, modo=0o600)
    except Exception as e:  # noqa: BLE001
        settings.log(f"combustível do mês: {type(e).__name__}: {e}")


def dados_graficos(cfg=None, of=None, hoje=None):
    """Tudo dos Gráficos, do Relatório e dos indicadores (graficos.dados), do que está em /data: os preços pagos, o histórico de
    preços, os gastos, a Reposição com as compras da lista e do histórico e, com os Postos ligados, o combustível do mês."""
    cfg = config.ler_config() if cfg is None else cfg
    hoje = hoje or dates.hoje_br()
    compras = {}
    for i in list(cfg.get("lista") or []) + list(cfg.get("historico") or []):
        if isinstance(i, dict) and config.nome_item(i):
            compras.setdefault(text.norm(config.nome_item(i)), set()).update(c for c in i.get("compras") or [] if dates.data_ok(c))
    itens, _ = export.dados_lista(cfg, of)
    na_lista = {text.norm(i["produto"]) for i in itens}
    hora = sum(1 for r in restock.itens_reposicao(cfg) if restock.repor_proxima(r) <= hoje and text.norm(r["nome"]) not in na_lista)
    vez = sum(1 for r in restock.itens_reposicao(cfg) if restock.repor_no_agora(r, hoje))  # Os do Para repor do Agora, para o Relatório
    lista = [{"produto": i["produto"], **({k: i["mais_barato"][k] for k in ("loja", "preco", "visto") if i["mais_barato"].get(k)} if i.get("mais_barato") else {})}
             for i in itens]
    pagos, precos = data_files.ler_json(spending.PAGOS, {}) or {}, data_files.ler_json(price_history.PRECOS_DIA, {}) or {}
    comb = (data_files.ler_json(COMB_MES, {}) or {}) if fuel.postos_on(cfg) else None
    return graficos.dados(pagos if isinstance(pagos, dict) else {}, precos if isinstance(precos, dict) else {}, spending.gastos_ler(hoje), restock.itens_reposicao(cfg),
                          {k: sorted(v) for k, v in compras.items()}, hoje, comb=comb if comb is None or isinstance(comb, dict) else {},
                          lista=lista, hora_de_repor=hora, tipo_da_loja=tipo_da_loja(cfg, of), para_repor=vez)


# O gasto de cada mês por tipo de loja (`mercado`, `farmacia`, `petshop` no `mensal` do indicadores), para o Orçamento × realizado do CorrerIA.
TIPO_DA_CAT = {"mercados": "mercado", "farmacias": "farmacia", "petshops": "petshop"}
PALAVRAS_DA_LOJA = (("farmacia", ("farmacia", "farmacias", "drogaria", "drogarias", "droga", "drogas", "farma")),
                    ("petshop", ("pet", "petshop", "agropet", "veterinaria", "racoes")),
                    ("mercado", ("mercado", "supermercado", "supermercados", "hipermercado", "minimercado", "atacadao", "atacadista",
                                 "atacarejo", "mercearia", "acougue", "hortifruti", "sacolao", "padaria", "emporio", "quitanda")))


def tipo_da_loja(cfg, of=None):
    """O tipo da loja de um gasto (o nome que a pessoa disse ou o da nota): «mercado», «farmacia», «petshop» ou None (fica
    só no total). Primeiro a loja que o app conhece (o tipo dela no Onde; o mercado da região que entrega é mercado; a
    online e o marketplace, nenhum), pelo nome igual ou um dentro do outro («Lume» e «Supermercado Lume Ltda»); depois as
    palavras do nome (farmácia, drogaria; pet; mercado, supermercado, atacadão…)."""
    of = (data_files.ler_json(settings.OFERTAS, {}) or {}) if of is None else of
    info, _ = export.redes_acompanhadas(cfg or {}, of or {})
    conhecidas = sorted(((text.norm(i["nome"]), TIPO_DA_CAT.get(i["cat"]) or ("mercado" if i.get("regional") else None))
                         for i in info.values() if len(text.norm(i["nome"])) >= 3), key=lambda x: -len(x[0]))

    genericas = {w for _, pals in PALAVRAS_DA_LOJA for w in pals}

    def tipo(nome):
        n = text.norm(nome)
        if not n:
            return None
        ws = set(n.split())
        for k, t in conhecidas:  # o nome só de palavras gerais («Mercado») não é o de uma loja conhecida («Mercado Livre»)
            if f" {k} " in f" {n} " or (not ws <= genericas and f" {n} " in f" {k} "):
                return t
        if names.mkt_id(nome):
            return None
        return next((t for t, pals in PALAVRAS_DA_LOJA if ws & set(pals)), None)
    return tipo
