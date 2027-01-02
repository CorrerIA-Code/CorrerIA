"""Os números dos Gráficos."""
import os

from services import charts_economia as charts
from data import config, export, files as data_files
from helpers import dates, money, text_economia as text
from services import fuel, fuel_choice, past_purchases, price_history, refuels, report_purchases, restock, running_out, spending
from services.number_options import number
import settings
from stores import names
from shared import safe_files

# O preço médio do combustível por mês, na cidade da casa, de cada leitura da ANP: {versao, cidade, uf, meses: {AAAA-MM: {produto: [média,
# postos]}}}, três anos ou o prazo que a casa escolheu. De um mês lido duas vezes fica a leitura com mais postos; outra cidade começa de novo.
COMB_MONTH = os.path.join(settings.DATA, "combustivel_mes.json")
COMB_MONTHS = 36  # pelo menos três anos


def comb_month_record(city, uf, rows):
    try:
        by = {}
        # os postos das cidades vizinhas no raio levam a `cidade` e ficam fora da média: só valem quando a cidade da casa não tem nenhum
        for x in [x for x in rows or [] if not x.get("cidade")] or rows or []:
            p, d, v = x.get("produto"), str(x.get("data") or ""), money.number(x.get("preco"))
            if p in ("gasolina", "etanol") and dates.data_ok(d) and v:
                by.setdefault(d[:7], {}).setdefault(p, []).append(v)
        if not by:
            return
        with safe_files.lock(COMB_MONTH):
            s = data_files.read_json(COMB_MONTH, {}) or {}
            ms = s.get("meses") if isinstance(s, dict) and s.get("cidade") == city and s.get("uf") == uf and isinstance(s.get("meses"), dict) else {}
            for m, ps in by.items():
                for p, vs in ps.items():
                    stale = (ms.get(m) or {}).get(p)
                    if not (isinstance(stale, list) and len(stale) > 1 and money.number(stale[1]) and stale[1] > len(vs)):
                        ms.setdefault(m, {})[p] = [round(sum(vs) / len(vs), 3), len(vs)]
            keep = number("historico_dias")
            months = max(COMB_MONTHS, -(-keep // 30)) if keep else 0  # 0: todos
            data_files.write_json(COMB_MONTH, {"versao": 1, "cidade": city, "uf": uf, "meses": {m: ms[m] for m in sorted(ms)[-months:]}}, mode=0o600)
    except Exception as e:  # noqa: BLE001
        settings.log(f"combustível do mês: {type(e).__name__}: {e}")


def charts_data(cfg=None, of=None, today=None):
    """Tudo dos Gráficos, do Relatório e dos indicadores (graficos.dados), do que está em /data: os preços pagos, o histórico de
    preços, os gastos, a Reposição com as compras da lista e do histórico e, com os Postos ligados, o combustível do mês."""
    cfg = config.load_config() if cfg is None else cfg
    of = (data_files.read_json(settings.OFFERS, {}) or {}) if of is None else of
    today = today or dates.today_br()
    purchases = {}
    for i in list(cfg.get("lista") or []) + list(cfg.get("historico") or []):
        if isinstance(i, dict) and config.name_of_item(i):
            purchases.setdefault(text.norm(config.name_of_item(i)), set()).update(c for c in i.get("compras") or [] if dates.data_ok(c))
    items, _ = export.list_data(cfg, of)
    in_list = {text.norm(i["produto"]) for i in items}
    ending = [x for x in running_out.running_out(cfg, today=today) if x["de"] != "ritmo"]  # os do Para repor do Agora
    time, occasion = sum(1 for x in ending if x["quando"] <= today and text.norm(x["nome"]) not in in_list), len(ending)
    item_list = [{"produto": i["produto"], **({**{k: i["mais_barato"][k] for k in ("loja", "visto") if i["mais_barato"].get(k)}, "preco": money.unit_price(i["mais_barato"], i["quantidade"])} if i.get("mais_barato") else {})}
             for i in items]
    paid_items, price_values = data_files.read_json(spending.PAID_ALL, {}) or {}, data_files.read_json(price_history.DAY_PRICES, {}) or {}
    comb = (data_files.read_json(COMB_MONTH, {}) or {}) if fuel.gas_stations_on(cfg) else None
    trips = report_purchases.trip_rows(past_purchases.trips(cfg, charts.months_until(today)[0] + "-01"))
    return charts.data(paid_items if isinstance(paid_items, dict) else {}, price_values if isinstance(price_values, dict) else {}, spending.expenses_read(today), restock.restock_items(cfg),
                          {k: sorted(v) for k, v in purchases.items()}, today, comb=comb if comb is None or isinstance(comb, dict) else {},
                          item_list=item_list, restock_time=time, store_kind=store_kind(cfg, of), to_restock=occasion,
                          ethanol_limit=refuels.ethanol_limit(cfg), fuel_now=fuel_choice.saved_answer(cfg) if comb is not None else None, trips=trips)


# O gasto de cada mês por tipo de loja (`mercado`, `farmacia`, `petshop` no `mensal` do indicadores), para o Orçamento × realizado do CorrerIA.
CAT_KIND = {"mercados": "mercado", "farmacias": "farmacia", "petshops": "petshop"}
STORE_OWN_WORDS = (("farmacia", ("farmacia", "farmacias", "drogaria", "drogarias", "droga", "drogas", "farma")),
                    ("petshop", ("pet", "petshop", "agropet", "veterinaria", "racoes")),
                    ("mercado", ("mercado", "supermercado", "supermercados", "hipermercado", "minimercado", "atacadao", "atacadista",
                                 "atacarejo", "mercearia", "acougue", "hortifruti", "sacolao", "padaria", "emporio", "quitanda")))


def store_kind(cfg, of=None):
    """O tipo da loja de um gasto (o nome que a pessoa disse ou o da nota): «mercado», «farmacia», «petshop» ou None (fica só no total).
    Primeiro a loja que o app conhece, pelo nome igual ou um dentro do outro («Lume» e «Supermercado Lume Ltda»; a online e o
    marketplace, nenhum tipo); depois as palavras do nome (farmácia, drogaria; pet; mercado, atacadão…)."""
    of = (data_files.read_json(settings.OFFERS, {}) or {}) if of is None else of
    info, _ = export.followed_networks(cfg or {}, of or {})
    known = sorted(((text.norm(i["nome"]), CAT_KIND.get(i["cat"]) or ("mercado" if i.get("regional") else None))
                         for i in info.values() if len(text.norm(i["nome"])) >= 3), key=lambda x: -len(x[0]))

    generic = {w for _, wds in STORE_OWN_WORDS for w in wds}

    def kind(name):
        n = text.norm(name)
        if not n:
            return None
        ws = set(n.split())
        for k, t in known:  # o nome só de palavras gerais («Mercado») não é o de uma loja conhecida («Mercado Livre»)
            if f" {k} " in f" {n} " or (not ws <= generic and f" {n} " in f" {k} "):
                return t
        if names.mkt_id(name):
            return None
        return next((t for t, wds in STORE_OWN_WORDS if ws & set(wds)), None)
    return kind
