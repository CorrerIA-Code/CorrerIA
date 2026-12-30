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
from services import allergy, fuel, offers, official_tables, restock, tastes
import settings
import contextlib
from shared import browser_agent

# Os genéricos e o preço máximo por lei, pela tabela da CMED (cmed.py), só com a chave ligada: o app confere a página da Anvisa uma vez por
# semana e baixa a planilha quando sai uma nova. Ela é lida num processo à parte, numa pasta que some no fim; fica a base pequena (cmed.db),
# fora do backup. Nada da casa vai no pedido.
CMED_BASE, CMED_ESTADO, CMED_OBRA = (os.path.join(settings.DATA, n) for n in ("cmed.db", "cmed.json", "cmed-obra"))  # cmed.json: {"conferido": dia, "versao"}
CMED_PAGINA = os.environ.get("OFERTAS_CMED") or ""  # só para testes; vazia, a da tabela de endereços
CMED_DIAS, CMED_ESPERA, CMED_TEMPO = 7, 6 * 3600, 900  # de quanto em quanto confere; depois de um erro, quando tenta de novo; o tempo do processo
CMED_SEM_ABRIR = "Não consegui abrir a tabela de preços da Anvisa agora."
CMED = {"rodando": False, "erro": "", "falhou": 0.0, "base": None, "uf_mudo": 0.0}
_CMED_TRAVA = threading.Lock()


def cmed_page():
    return CMED_PAGINA or official_tables.address("cmed_prices")


def cmed_guardado():
    d = data_files.ler_json(CMED_ESTADO)
    return d if isinstance(d, dict) else {}


def _cmed_fecha():
    b, CMED["base"] = CMED["base"], None
    if b:
        b.fecha()


def _cmed_base():
    """A base aberta, com a _CMED_TRAVA; None sem ela. A que não abre sai, e a próxima conferência baixa outra."""
    if not os.path.exists(CMED_BASE):
        _cmed_fecha()
    elif CMED["base"] is None:
        try:
            CMED["base"] = cmed.Base(CMED_BASE)
        except Exception as e:  # noqa: BLE001
            settings.log(f"a tabela da Anvisa guardada não abriu: {e}")
            with contextlib.suppress(OSError):
                os.remove(CMED_BASE)
    return CMED["base"]


def _cmed_baixar(link, versao):
    """A planilha na pasta dela, a base feita num processo à parte e trocada de uma vez. False quando a chave foi desligada no meio."""
    shutil.rmtree(CMED_OBRA, ignore_errors=True)
    os.makedirs(CMED_OBRA)
    planilha, nova = os.path.join(CMED_OBRA, "planilha.xlsx"), os.path.join(CMED_OBRA, "nova.db")
    req = urllib.request.Request(link, headers={"User-Agent": browser_agent.phone(), "Accept": "*/*"})
    total = 0
    with web._abridor_dados.open(req, timeout=60) as r, open(planilha, "wb") as f:
        while True:
            p = web._le(r, 1 << 18)
            if not p:
                break
            total += len(p)
            if total > cmed.BAIXA_MAX:
                raise settings.ErroBusca("A tabela da Anvisa veio grande demais.")
            f.write(p)
    p = subprocess.run([sys.executable, "-I", cmed.__file__, planilha, nova, versao], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=CMED_TEMPO,
                       env={k: v for k, v in os.environ.items() if k.upper() in ("PATH", "LANG", "SYSTEMROOT", "TEMP", "TMP")})  # sem o token do Home Assistant
    if p.returncode:
        settings.log("a tabela da Anvisa: " + (p.stderr.strip().splitlines() or ["sem resposta"])[-1][:200])
        raise settings.ErroBusca("Não consegui ler a tabela de preços da Anvisa.")
    with _CMED_TRAVA:
        if not restock.repor_ligado(config.ler_config(), "generico"):
            return False
        _cmed_fecha()
        os.replace(nova, CMED_BASE)
    settings.log(f"a tabela da Anvisa: {p.stdout.strip()} apresentações, versão {versao}")
    return True


def cmed_buscar():
    """Confere a página da Anvisa e, com uma tabela nova, troca a base. O erro fica em CMED["erro"], e a base de antes segue valendo."""
    try:
        page = cmed_page()
        if not aggregators.agreg_permite(page):
            raise settings.ErroBusca(CMED_SEM_ABRIR)
        link, versao = cmed.acha_link(web.pagina_txt(page), page)
        if not link:
            raise settings.ErroBusca("Não achei a tabela de preços na página da Anvisa.")
        if versao.startswith("x"):  # o nome não diz o dia: vale o dia em que ela chegou aqui
            before = str(cmed_guardado().get("versao") or "")
            versao = before if before.endswith(versao) else dates.hoje_br().replace("-", "") + versao
        if versao == cmed_guardado().get("versao") and os.path.exists(CMED_BASE) or (aggregators.agreg_permite(link) and _cmed_baixar(link, versao)):
            data_files.gravar_json(CMED_ESTADO, {"conferido": dates.hoje_br(), "versao": versao})
        elif restock.repor_ligado(config.ler_config(), "generico"):
            raise settings.ErroBusca(CMED_SEM_ABRIR)
        CMED.update(erro="", falhou=0.0)
    except settings.ErroBusca as e:
        CMED.update(erro=str(e), falhou=time.time())
    except Exception as e:  # noqa: BLE001
        settings.log(f"a tabela da Anvisa: {e}")
        CMED.update(erro=CMED_SEM_ABRIR, falhou=time.time())
    finally:
        shutil.rmtree(CMED_OBRA, ignore_errors=True)
        CMED["rodando"] = False


def cmed_comecar(cfg, de_novo=False):
    """Confere em segundo plano, com a chave ligada, quando não há base ou passou uma semana; devolve a thread, ou None. Depois de um erro
    espera 6 horas; de_novo (a chave acabou de ser ligada), não."""
    if not restock.repor_ligado(cfg, "generico"):
        return None
    limite = (datetime.strptime(dates.hoje_br(), "%Y-%m-%d") - timedelta(days=CMED_DIAS)).date().isoformat()
    if os.path.exists(CMED_BASE) and limite < str(cmed_guardado().get("conferido") or "") <= dates.hoje_br():
        return None
    with _CMED_TRAVA:
        if CMED["rodando"] or (time.time() - CMED["falhou"] < CMED_ESPERA and not de_novo):
            return None
        CMED.update(rodando=True, erro="")
    t = threading.Thread(target=cmed_buscar, daemon=True)
    t.start()
    return t


def cmed_na_hora():
    cmed_comecar(config.ler_config())


def uf_da_casa(cfg):
    """O estado da casa, pelo CEP salvo; "" sem ele. O serviço de CEP que não responde é perguntado de novo só depois de 10 minutos."""
    if not cfg.get("cep"):
        return ""
    uf = (postal_code.cep_endereco(cfg["cep"], rede=False) or {}).get("uf")
    if not uf and time.time() - CMED["uf_mudo"] > 600:
        uf = fuel.combustivel_cidade(cfg)[1]
        CMED["uf_mudo"] = 0.0 if uf else time.time()
    return str(uf or "").upper()


def own_rate(cfg, columns):
    """O ICMS que a pessoa pôs em Opções no lugar do da tabela, se a planilha tem a coluna dele; "" sem."""
    rate = (cfg.get("repor") or {}).get("icms")
    return rate if isinstance(rate, str) and rate in columns else ""


def rate_columns():
    """As alíquotas que a planilha guardada tem, como «20.5»; [] sem ela."""
    with _CMED_TRAVA:
        base = _cmed_base()
        return list(base.aliquotas) if base else []


def _precos_do_remedio(cfg, of):
    """{nome normalizado: {rede: (o preço do produto, sem o frete; o nome da loja)}}: as lojas acompanhadas, sem os preços à parte."""
    info, acompanha = export.redes_acompanhadas(cfg, of)
    socios = set(cfg.get("clubes") or [])
    aparte = {text.norm(i.get("produto")): i["a_parte"] for i in of.get("lista") or [] if isinstance(i, dict) and isinstance(i.get("a_parte"), dict)}
    out = {}
    for k, ps in offers.precos_da_lista(cfg, of).items():
        for r, v in ps.items():
            t = money.valor_loja(cfg, r, v, r in socios, info[r]["nome"]) if acompanha(r) and not (aparte.get(k) or {}).get(r) else None
            if t:
                out.setdefault(k, {})[r] = (round(t - ((money.frete_ok(v.get("frete")) or 0) if isinstance(v, dict) else 0), 2), info[r]["nome"])
    return out


def _generico_mais_barato(base, x, nome, teto, similares, ofertas, marcas):
    """O genérico mais barato que o app já achou nas farmácias (nos similares do item, nas ofertas e na busca das marcas), se sai menos que o
    teto, o preço do item; None sem nenhum."""
    achados = [(money.numero(s.get("preco")), s.get("nome"), s.get("loja")) for s in similares] + [(money.numero(o.get("preco_oferta")), o["produto"], o["_loja"]) for o in ofertas]
    for k in dict.fromkeys((text.norm(nome), text.norm(x["busca"]))):
        achados += [(money.numero(l.get("preco")), l.get("nome"), l.get("loja")) for l in (marcas.get(k) or {}).get("linhas") or [] if isinstance(l, dict)]
    for preco, produto, loja in sorted((a for a in achados if a[0] and a[1] and a[2]), key=lambda a: a[0]):
        if teto and preco >= teto - 0.005:
            break
        if base.e_generico(str(produto)[:200], x["alvo"]):
            return {"nome": str(produto)[:120], "preco": preco, "loja": loja}
    return None


def is_old(day):
    return day < (datetime.strptime(dates.hoje_br(), "%Y-%m-%d") - timedelta(days=cmed.OLD_DAYS)).date().isoformat()


def genericos(itens, cfg=None, of=None):
    """O que a página, a Conversa e o CorrerIA dizem dos remédios da lista: {ligado, buscando, aviso, tabela (o dia), velha (tem mais de 60 dias), pagina, uf, icms: {tabela, conferida, opcoes}, itens: {nome: {genericos,
    receita, maximo, quantos, acima (as redes), acima_nomes, conferir, mais_barato, busca}}}. itens: [(nome, ean, setor)]."""
    cfg = cfg if cfg is not None else config.ler_config()
    out = {"ligado": restock.repor_ligado(cfg, "generico"), "buscando": CMED["rodando"], "aviso": CMED["erro"], "tabela": "", "velha": False, "pagina": cmed_page(), "uf": "", "icms": None, "itens": {}}
    if not out["ligado"]:
        return dict(out, buscando=False, aviso="")
    of = of if of is not None else tastes.sem_odiados(data_files.ler_json(settings.OFERTAS, {}) or {}, cfg)
    out["uf"] = uf_da_casa(cfg)
    precos, info = _precos_do_remedio(cfg, of), export.redes_acompanhadas(cfg, of)[0]
    farm = [o for o in offers._ofertas_vivas(cfg, of)[0] if o.get("_cat") in ("farmacias", "online")]
    semana = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    marcas = {k: v for k, v in brands._marcas_guardadas().items() if isinstance(v, dict) and str(v.get("em") or "") > semana}
    sims = {text.norm(i.get("produto")): [dict(s, loja=info[s["rede"]]["nome"]) for s in i.get("similares") or [] if isinstance(s, dict) and s.get("rede") in info]
            for i in of.get("lista") or [] if isinstance(i, dict)}
    with _CMED_TRAVA:
        base = _cmed_base()
        if base is None:
            return out
        d = base.versao[:8]
        out["tabela"] = f"{d[:4]}-{d[4:6]}-{d[6:]}" if dates.data_ok(f"{d[:4]}-{d[4:6]}-{d[6:]}") else ""
        out["velha"] = bool(out["tabela"]) and is_old(out["tabela"])
        general, generic = official_tables.medicine_icms(out["uf"], dates.hoje_br())
        if general:
            out["icms"] = {"tabela": general, "conferida": official_tables.TABLES.updated("medicine-icms"), "opcoes": list(base.aliquotas)}
            general = own_rate(cfg, base.aliquotas) or general
        for nome, ean, setor in itens:
            x = base.consulta(nome[:200], ean, (general, generic)) if setor != "petshops" else None
            if not x:
                continue
            n = 0 if x["generico"] and x["genericos"] == 1 else x["genericos"]  # o único genérico é o próprio item
            if not n and not x["maximo"]:
                continue
            meus = precos.get(text.norm(nome)) or {}
            acima = [r for r, (v, _) in meus.items() if x["maximo"] and x["nome_diz"] and v > x["maximo"] + 0.005]
            barato = _generico_mais_barato(base, x, nome, min((v for v, _ in meus.values()), default=0), sims.get(text.norm(nome)) or [], farm, marcas) if n else None
            out["itens"][nome] = {"genericos": n, "receita": x["receita"], "maximo": x["maximo"], "quantos": "" if x["nome_diz"] else x["quantos"], "acima": acima,
                                  "acima_nomes": sorted({meus[r][1] for r in acima}), "conferir": bool(acima) and not x["lab"], "mais_barato": barato, "busca": x["busca"],
                                  **({"tabela_velha": dates.br_data(out["tabela"])} if out["velha"] else {})}
    return out


def so_genericos(j, remedio):
    """A resposta das marcas só com o que é genérico igual ao remédio da lista (a mesma substância, dose, forma e quantidade). A busca da loja
    traz também a marca, outra dose e outra caixa: numa janela que troca o remédio, elas não entram."""
    remedio = " ".join(str(remedio or "").split())[:200]
    if not remedio:
        return j
    ean, setor = next(((e, s) for n, e, s in allergy._alerg_itens(config.ler_config().get("lista") or []) if text.norm(n) == text.norm(remedio)), ("", ""))
    with _CMED_TRAVA:
        base = _cmed_base()
        x = base.consulta(remedio, ean) if base and setor != "petshops" else None
        return dict(j, linhas=[l for l in j.get("linhas") or [] if x and base.e_generico(str(l.get("nome") or "")[:200], x["alvo"])])
