"""O mesmo remédio, mais barato."""
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from integrations import cmed
from data import config, export, files as data_files
from flyers import aggregators
from helpers import dates, money, text_economia as text
from integrations import postal_code, web
from search import brands
from services import allergy, cheapest, fuel, offers, official_tables, restock, tastes
import settings
import contextlib
from shared import browser_agent
from stores import names

# Os genéricos e o preço máximo por lei, pela tabela da CMED (cmed.py), só com a chave ligada: o app confere a página da Anvisa uma vez por
# semana e baixa a planilha quando sai uma nova. Ela é lida num processo à parte, numa pasta que some no fim; fica a base pequena (cmed.db),
# fora do backup. Nada da casa vai no pedido.
CMED_BASE, CMED_STATE, CMED_IN_WORKS = (os.path.join(settings.DATA, n) for n in ("cmed.db", "cmed.json", "cmed-obra"))  # cmed.json: {"conferido": dia, "versao"}
CMED_PAGE = os.environ.get("OFERTAS_CMED") or ""  # só para testes; vazia, a da tabela de endereços
CMED_DAYS, CMED_WAIT, CMED_TIME = 7, 6 * 3600, 900  # de quanto em quanto confere; depois de um erro, quando tenta de novo; o tempo do processo
CMED_WITHOUT_OPEN = "Não consegui abrir a tabela de preços da Anvisa agora."
CMED = {"rodando": False, "erro": "", "falhou": 0.0, "base": None, "uf_mudo": 0.0}
_CMED_LOCK = threading.Lock()
MAX_LABS = 20  # quantos nomes de laboratório cabem na tela do balcão


def cmed_page():
    return CMED_PAGE or official_tables.address("cmed_prices")


def cmed_stored():
    d = data_files.read_json(CMED_STATE)
    return d if isinstance(d, dict) else {}


def _cmed_close():
    b, CMED["base"] = CMED["base"], None
    if b:
        b.closes()


def _cmed_base():
    """A base aberta, com a _CMED_LOCK; None sem ela. A que não abre sai, e a próxima conferência baixa outra."""
    if not os.path.exists(CMED_BASE):
        _cmed_close()
    elif CMED["base"] is None:
        try:
            CMED["base"] = cmed.Base(CMED_BASE)
        except Exception as e:  # noqa: BLE001
            settings.log(f"a tabela da Anvisa guardada não abriu: {e}")
            with contextlib.suppress(OSError):
                os.remove(CMED_BASE)
    return CMED["base"]


def _cmed_download(link, version):
    """A planilha na pasta dela, a base feita num processo à parte e trocada de uma vez. False quando a chave foi desligada no meio."""
    shutil.rmtree(CMED_IN_WORKS, ignore_errors=True)
    os.makedirs(CMED_IN_WORKS)
    spreadsheet, new_one = os.path.join(CMED_IN_WORKS, "planilha.xlsx"), os.path.join(CMED_IN_WORKS, "nova.db")
    req = urllib.request.Request(link, headers={"User-Agent": browser_agent.phone(), "Accept": "*/*"})
    total = 0
    with web._data_opener.open(req, timeout=60) as r, open(spreadsheet, "wb") as f:
        while True:
            p = web._read_it(r, 1 << 18)
            if not p:
                break
            total += len(p)
            if total > cmed.LOW_MAX:
                raise settings.SearchError("A tabela da Anvisa veio grande demais.")
            f.write(p)
    p = subprocess.run([sys.executable, "-I", cmed.__file__, spreadsheet, new_one, version], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=CMED_TIME,
                       env={k: v for k, v in os.environ.items() if k.upper() in ("PATH", "LANG", "SYSTEMROOT", "TEMP", "TMP")})  # sem o token do Home Assistant
    if p.returncode:
        settings.log("a tabela da Anvisa: " + (p.stderr.strip().splitlines() or ["sem resposta"])[-1][:200])
        raise settings.SearchError("Não consegui ler a tabela de preços da Anvisa.")
    with _CMED_LOCK:
        if not restock.restock_enabled(config.load_config(), "generico"):
            return False
        _cmed_close()
        os.replace(new_one, CMED_BASE)
    settings.log(f"a tabela da Anvisa: {p.stdout.strip()} apresentações, versão {version}")
    return True


def cmed_fetch():
    """Confere a página da Anvisa e, com uma tabela nova, troca a base. O erro fica em CMED["erro"], e a base de antes segue valendo."""
    try:
        page = cmed_page()
        if not aggregators.aggreg_allows(page):
            raise settings.SearchError(CMED_WITHOUT_OPEN)
        link, version = cmed.find_link(web.page_txt(page), page)
        if not link:
            raise settings.SearchError("Não achei a tabela de preços na página da Anvisa.")
        if version.startswith("x"):  # o nome não diz o dia: vale o dia em que ela chegou aqui
            before = str(cmed_stored().get("versao") or "")
            version = before if before.endswith(version) else dates.today_br().replace("-", "") + version
        if version == cmed_stored().get("versao") and os.path.exists(CMED_BASE) or (aggregators.aggreg_allows(link) and _cmed_download(link, version)):
            data_files.write_json(CMED_STATE, {"conferido": dates.today_br(), "versao": version})
        elif restock.restock_enabled(config.load_config(), "generico"):
            raise settings.SearchError(CMED_WITHOUT_OPEN)
        CMED.update(erro="", falhou=0.0)
    except settings.SearchError as e:
        CMED.update(erro=str(e), falhou=time.time())
    except Exception as e:  # noqa: BLE001
        settings.log(f"a tabela da Anvisa: {e}")
        CMED.update(erro=CMED_WITHOUT_OPEN, falhou=time.time())
    finally:
        shutil.rmtree(CMED_IN_WORKS, ignore_errors=True)
        CMED["rodando"] = False


def cmed_start(cfg, once_more=False):
    """Confere em segundo plano, com a chave ligada, quando não há base ou passou uma semana; devolve a thread, ou None. Depois de um erro
    espera 6 horas; de_novo (a chave acabou de ser ligada), não."""
    if not restock.restock_enabled(cfg, "generico"):
        return None
    limit = (datetime.strptime(dates.today_br(), "%Y-%m-%d") - timedelta(days=CMED_DAYS)).date().isoformat()
    if os.path.exists(CMED_BASE) and limit < str(cmed_stored().get("conferido") or "") <= dates.today_br():
        return None
    with _CMED_LOCK:
        if CMED["rodando"] or (time.time() - CMED["falhou"] < CMED_WAIT and not once_more):
            return None
        CMED.update(rodando=True, erro="")
    t = threading.Thread(target=cmed_fetch, daemon=True)
    t.start()
    return t


def cmed_right_away():
    cmed_start(config.load_config())


def home_state_code(cfg):
    """O estado da casa, pelo CEP salvo; "" sem ele. O serviço de CEP que não responde é perguntado de novo só depois de 10 minutos."""
    if not cfg.get("cep"):
        return ""
    uf = (postal_code.cep_address(cfg["cep"], network=False) or {}).get("uf")
    if not uf and time.time() - CMED["uf_mudo"] > 600:
        uf = fuel.fuel_city(cfg)[1]
        CMED["uf_mudo"] = 0.0 if uf else time.time()
    return str(uf or "").upper()


def own_rate(cfg, columns):
    """O ICMS que a pessoa pôs em Opções no lugar do da tabela, se a planilha tem a coluna dele; "" sem."""
    rate = (cfg.get("repor") or {}).get("icms")
    return rate if isinstance(rate, str) and rate in columns else ""


def rate_columns():
    """As alíquotas que a planilha guardada tem, como «20.5»; [] sem ela."""
    with _CMED_LOCK:
        base = _cmed_base()
        return list(base.tax_rates) if base else []


def _store_says(ent, network):
    """O nome do produto que a loja vende, quando ele veio com o preço."""
    value = (ent.get("precos") or {}).get(network)
    return value.get("obs") if isinstance(value, dict) else ""


def _medicine_prices(cfg, of):
    """{nome normalizado: {rede: (o preço do produto, sem o frete; o nome da loja)}}: as lojas acompanhadas, sem os preços à parte e sem os Parecidos, que
    são outro remédio, e só na caixa do item (a loja não cobra acima do máximo por eles), nem com duas caixas juntas."""
    book, out = cheapest.Prices(cfg, of), {}
    for k, ent in book.found.items():
        for r in book.ranked(ent.get("produto"), usual=True):
            if not r.get("a_parte") and not r.get("parecido"):
                if not cmed.many_packs(_store_says(ent, r["rede"])):
                    out.setdefault(k, {})[r["rede"]] = (r["sem_frete"], r["loja"])
    return out


def _store_price(cfg, info, is_tracking):
    """(loja, preço) -> o preço de uma loja pelo nome, com o desconto fixo que a casa tem nela; None na loja que a casa não acompanha."""
    by_name = {}
    for network, store in info.items():
        by_name.setdefault(text.norm(store["nome"]), []).append(network)

    def price_at(store, price):
        networks = by_name.get(text.norm(store)) or []
        tracked = next((r for r in networks if is_tracking(r)), None)
        if networks and not tracked:
            return None
        return money.store_value(cfg, tracked, price, name=store) if tracked else money.number(price)
    return price_at


def _cheapest_generic(base, x, name, ceiling, similar, offer_list, brand_list, price_at):
    """O genérico mais barato que o app já achou nas farmácias (nos similares do item, nas ofertas e na busca das marcas), se sai menos que o
    teto, o preço do item; None sem nenhum."""
    findings = [(s.get("preco"), s.get("nome"), s.get("loja")) for s in similar] + [(o.get("preco_oferta"), o["produto"], o["_loja"]) for o in offer_list]
    for k in dict.fromkeys((text.norm(name), text.norm(x["busca"]))):
        findings += [(l.get("preco"), l.get("nome"), l.get("loja")) for l in (brand_list.get(k) or {}).get("linhas") or [] if isinstance(l, dict)]
    findings = [(price_at(store, price), product, store) for price, product, store in findings if product and store and money.number(price)]
    for price, product, store in sorted((a for a in findings if a[0]), key=lambda a: a[0]):
        if ceiling and price >= ceiling - 0.005:
            break
        if base.is_generic(str(product)[:200], x["alvo"]):
            return {"nome": str(product)[:120], "preco": price, "loja": store}
    return None


def is_old(day):
    return day < (datetime.strptime(dates.today_br(), "%Y-%m-%d") - timedelta(days=cmed.OLD_DAYS)).date().isoformat()


def generics(items, cfg=None, of=None):
    """O que a página, a Conversa e o CorrerIA dizem dos remédios da lista: {ligado, buscando, aviso, tabela (o dia), velha (tem mais de 60 dias), pagina, uf, icms: {tabela, conferida, opcoes}, itens: {nome: {genericos,
    receita, maximo, quantos, acima (as redes), acima_nomes, conferir, mais_barato, busca}}}. itens: [(nome, ean, setor)]."""
    cfg = cfg if cfg is not None else config.load_config()
    out = {"ligado": restock.restock_enabled(cfg, "generico"), "buscando": CMED["rodando"], "aviso": CMED["erro"], "tabela": "", "velha": False, "pagina": cmed_page(), "uf": "", "icms": None, "itens": {}}
    if not out["ligado"]:
        return dict(out, buscando=False, aviso="")
    of = of if of is not None else tastes.without_disliked(data_files.read_json(settings.OFFERS, {}) or {}, cfg)
    out["uf"] = home_state_code(cfg)
    price_values, (info, is_tracking) = _medicine_prices(cfg, of), export.followed_networks(cfg, of)
    price_at = _store_price(cfg, info, is_tracking)
    farm = [o for o in offers._live_offers(cfg, of)[0] if o.get("_cat") in ("farmacias", "online")]
    week = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    brand_list = {k: v for k, v in brands._stored_brands().items() if isinstance(v, dict) and str(v.get("em") or "") > week}
    yeses = {text.norm(i.get("produto")): [dict(s, loja=info[s["rede"]]["nome"]) for s in i.get("similares") or [] if isinstance(s, dict) and s.get("rede") in info]
            for i in of.get("lista") or [] if isinstance(i, dict)}
    with _CMED_LOCK:
        base = _cmed_base()
        if base is None:
            return out
        d = base.version[:8]
        out["tabela"] = f"{d[:4]}-{d[4:6]}-{d[6:]}" if dates.data_ok(f"{d[:4]}-{d[4:6]}-{d[6:]}") else ""
        out["velha"] = bool(out["tabela"]) and is_old(out["tabela"])
        general, generic = official_tables.medicine_icms(out["uf"], dates.today_br())
        if general:
            out["icms"] = {"tabela": general, "conferida": official_tables.TABLES.updated("medicine-icms"), "opcoes": list(base.tax_rates)}
            general = own_rate(cfg, base.tax_rates) or general
        for name, ean, department in items:
            x = base.query(name[:200], ean, (general, generic)) if department != "petshops" else None
            if not x:
                continue
            n = 0 if x["generico"] and x["genericos"] == 1 else x["genericos"]  # o único genérico é o próprio item
            if not n and not x["maximo"]:
                continue
            mine_list, many = price_values.get(text.norm(name)) or {}, cmed.many_packs(name)
            above = [r for r, (v, _) in mine_list.items() if x["maximo"] and x["nome_diz"] and not many and v > x["maximo"] + 0.005]
            cheap = _cheapest_generic(base, x, name, min((v for v, _ in mine_list.values()), default=0), yeses.get(text.norm(name)) or [], farm, brand_list, price_at) if n else None
            out["itens"][name] = {"genericos": n, "receita": x["receita"], "maximo": x["maximo"], "quantos": "" if x["nome_diz"] else x["quantos"], "acima": above,
                                  "acima_nomes": sorted({mine_list[r][1] for r in above}), "conferir": bool(above) and not x["lab"], "mais_barato": cheap, "busca": x["busca"], "laboratorios": [names.pretty_name(lab) for lab in (x.get("laboratorios") or [])[:MAX_LABS]],
                                  **({"tabela_velha": dates.br_date(out["tabela"])} if out["velha"] else {})}
    return out


def with_recipe(cfg, of, wanted):
    """Dos itens da lista com estes nomes, os remédios que pedem receita. Na dúvida sobre qual é o remédio, ele fica de fora."""
    rows = allergy._allerg_items([i for i in cfg.get("lista") or [] if config.name_of_item(i) in wanted])
    return [n for n, x in generics(rows, cfg, of)["itens"].items() if x["receita"]] if rows else []


def generics_only(j, medicine):
    """A resposta das marcas só com o que é genérico igual ao remédio da lista (a mesma substância, dose, forma e quantidade). A busca da loja
    traz também a marca, outra dose e outra caixa: numa janela que troca o remédio, elas não entram."""
    medicine = " ".join(str(medicine or "").split())[:200]
    if not medicine:
        return j
    ean, department = next(((e, s) for n, e, s in allergy._allerg_items(config.load_config().get("lista") or []) if text.norm(n) == text.norm(medicine)), ("", ""))
    with _CMED_LOCK:
        base = _cmed_base()
        x = base.query(medicine, ean) if base and department != "petshops" else None
        return dict(j, linhas=[l for l in j.get("linhas") or [] if x and base.is_generic(str(l.get("nome") or "")[:200], x["alvo"])])
