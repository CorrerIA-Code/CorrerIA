"""As oportunidades de investimento: o Tesouro, as ofertas dos bancos e os avisos."""
import json
import os
import threading
import time
import urllib.request
from datetime import date, datetime, timedelta

from services import subscription_tips
from integrations import notify_gerencia as avisos
from shared import internet
from services import rate_opportunities
from ai import prompts, requests_gerencia as requests, usage
from data import store, tables
from integrations import home_assistant, page_browser
from services import benefits, calc, due_dates, promotions, savings_tips, work_hours
import settings
from shared import safe_files

internet.REDE_LOCAL_TESTE = settings.DEV  # nos testes, as páginas de mentira ficam em 127.0.0.1

# As oportunidades de investimento (Mais › Invest): as taxas do Tesouro Direto (de hora em hora, quando alguém olha, e no horário do aviso)
# e as ofertas das páginas que a pessoa escolheu (lidas pela IA uma vez por dia). No horário escolhido, o que passou do que a pessoa quer
# vai para o celular de quem foi escolhido.

OPORT_ARQ = os.path.join(settings.DATA_DIR, "oportunidades.json")
TESOURO_URL = os.environ.get("GERENCIA_TESOURO")              # só para testes; sem ele, o endereço vem da tabela
TESOURO_DADOS_URL = os.environ.get("GERENCIA_TESOURO_DADOS")  # só para testes; sem ele, quem diz é a ficha dos dados abertos
TESOURO_PARADO = 3  # dias úteis: os dados abertos são do dia útil anterior, e um site do governo falha por um ou dois
TESOURO_VALE_S = 3600          # as taxas do Tesouro mudam durante o dia: valem uma hora
TESOURO_DADOS_ESPERA_S = 12 * 3600  # os dados abertos (o arquivo grande) no máximo duas vezes por dia
_oport_conferindo = threading.Event()
_oport_prog = {}  # O que está sendo conferido (o Tesouro, a página de um banco, a busca) e quantos faltam
_trava_oport = threading.Lock()
_trava_oport_arq = threading.Lock()


def oport_ler():
    try:
        with open(OPORT_ARQ, encoding="utf-8") as f:
            c = json.load(f)
        return c if isinstance(c, dict) else {}
    except (OSError, ValueError):
        return {}


def oport_gravar(c):
    os.makedirs(settings.DATA_DIR, exist_ok=True)
    safe_files.gravar(OPORT_ARQ, json.dumps(c, ensure_ascii=False, indent=1))


def _abrir_url(url, accept="text/html,application/xhtml+xml,text/csv,*/*", timeout=25):
    """Uma página da internet: o endereço pode vir da pessoa ou da IA, então nada da rede da casa abre (internet.py)."""
    return internet.abrir(urllib.request.Request(url, headers={
        "User-Agent": f"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36 GerencIA/{settings.VERSAO}",
        "Accept": accept, "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.6"}), timeout=timeout)


def _idade_s(iso):
    try:
        return (datetime.now() - datetime.fromisoformat(str(iso))).total_seconds()
    except (TypeError, ValueError):
        return 1e12


def _abrir_tesouro():
    """A tabela Investir do site do Tesouro. O endereço é fixo, não vem da pessoa nem da IA: nos testes visuais
    (GERENCIA_TESOURO), pode ser o arquivo de exemplo, que o _abrir_url recusa."""
    if str(TESOURO_URL).startswith("file:"):
        return urllib.request.urlopen(TESOURO_URL, timeout=25)
    return _abrir_url(TESOURO_URL or tables.address("treasury_today") + "?download=true", "text/csv,*/*")


def _open_data_address():
    """O endereço de hoje do arquivo dos dados abertos: a ficha do conjunto, no Tesouro Transparente, é quem diz."""
    base, _, dataset = tables.address("treasury_dataset").rpartition("/dataset/")
    with _abrir_url(f"{base}/api/3/action/package_show?id={dataset}", "application/json") as r:
        return rate_opportunities.open_data_file(json.loads(r.read(1024 * 1024)), tables.DOMAINS["treasury_dataset"])


def _days_without_rates(day, today=None):
    """Quantos dias úteis já passaram desde o dia das taxas, sem contar hoje; 0 até o TESOURO_PARADO."""
    start, today = calc.parse_data(str(day or "")), today or date.today()
    if not start or (today - start).days <= TESOURO_PARADO:
        return 0
    days = sum(calc.dia_util(start + timedelta(days=n)) for n in range(1, min((today - start).days, 400)))
    return days if days > TESOURO_PARADO else 0


def atualizar_tesouro(c):
    """As taxas de hoje do Tesouro Direto: a tabela Investir do site; sem ela, os dados abertos (do dia útil anterior,
    no máximo duas vezes por dia). Falhando tudo, ficam as últimas, com o erro."""
    t = dict(c.get("tesouro") or {})
    try:
        with _abrir_tesouro() as r:
            titulos = rate_opportunities.ler_investir(r.read(2 * 1024 * 1024))
        if not rate_opportunities.do_tesouro(titulos):
            raise ValueError("a tabela veio sem títulos")
        t.update(titulos=titulos, dia=date.today().isoformat(), em=settings.agora_iso(), erro=None, fonte="investir")
    except Exception as e:  # noqa: BLE001
        settings.log("Tesouro Direto:", e)
        erro = "Não consegui ler as taxas do Tesouro Direto."
        if _idade_s(t.get("dados_tentado")) >= TESOURO_DADOS_ESPERA_S:
            t["dados_tentado"] = settings.agora_iso()
            try:
                with _abrir_url(TESOURO_DADOS_URL or _open_data_address(), "text/csv,*/*", timeout=60) as r:
                    titulos, dia = rate_opportunities.ler_transparente(r)
                if rate_opportunities.do_tesouro(titulos):
                    t.update(titulos=titulos, dia=dia, em=settings.agora_iso(), erro=None, fonte="dados")
                    erro = None
            except Exception as e2:  # noqa: BLE001
                settings.log("Tesouro Transparente:", e2)
        if erro:
            t.update(erro=erro, em_erro=settings.agora_iso())
    c["tesouro"] = t
    return c


def ler_pagina_ofertas(url, d):
    """Abre a página, manda à IA só as partes com taxa e fica com as ofertas que a página confirma."""
    base = {"em": settings.agora_iso(), "ofertas": [], "status": "erro"}
    try:
        with _abrir_url(url) as r:
            bruto = r.read(4 * 1024 * 1024)
            pagina = bruto.decode(r.headers.get_content_charset() or "utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        settings.log("Ofertas: não abriu", url, e)
        return {**base, "status": "sem_acesso"}
    texto = subscription_tips.html_texto(pagina)
    trechos, falta = rate_opportunities.trechos_taxa(texto), {}
    if not trechos and usage.ia_ligada(d):  # as taxas podem só aparecer num navegador
        pronta, falta = page_browser.read_ready(url, "Ofertas", pagina)
        texto = subscription_tips.html_texto(pronta) if pronta else texto
        trechos = rate_opportunities.trechos_taxa(texto)
    if not trechos:
        return {**base, "status": "sem_ofertas", **falta}
    if not usage.ia_ligada(d):
        return {**base, "status": "ia_desligada"}
    if not savings_tips.ia_disponivel(d):
        return {**base, "status": "sem_ia"}
    try:
        if settings.IA_MOCK:
            dados = rate_opportunities.simuladas(texto)
            usage.registrar_uso("ofertas", "ai_task.simulada", len(trechos), 400, 0, 0.5, "ok")
        else:
            payload = {"task_name": "GerencIA: Ler ofertas de investimento de um site", "instructions": rate_opportunities.prompt_ofertas(url, trechos)}
            if requests.ia_ent(d):
                payload["entity_id"] = requests.ia_ent(d)
            dados = ((requests.ia_chamar("ofertas", payload, 0) or {}).get("service_response") or {}).get("data")
            if dados is None:
                raise ValueError("A IA não devolveu resposta.")
        ofertas, recusadas = rate_opportunities.limpar_ofertas(prompts.extrair_json(dados), texto, url)
    except (home_assistant.ErroHA, ValueError) as e:
        settings.log("Ofertas: IA em", url, e)
        return {**base, "status": "erro_ia"}
    if not ofertas:
        return {**base, "status": "nao_confere" if recusadas else "sem_ofertas"}
    return {**base, "status": "ok", "ofertas": ofertas}


OPORT_BUSCA = os.environ.get("GERENCIA_OPORT_BUSCA", "")  # só para testes: o endereço com a resposta da busca


def buscar_ofertas(d, bancos, velho=None):
    """As ofertas dos bancos sem uma página que funcione, numa busca na web só, pela IA Para pesquisar na internet. A IA que não busca na
    web: sem_busca; a que falhou: erro_ia, com as ofertas anteriores. Cada página de onde veio uma oferta é aberta: a que abre e não tem
    o trecho com a taxa fica de fora; a que não abre (pede o login) fica, com o trecho que a IA copiou."""
    base = {"em": settings.agora_iso(), "status": "erro_ia", "bancos": list(bancos),
            "ofertas": [o for o in (velho or {}).get("ofertas") or [] if isinstance(o, dict) and o.get("banco") in bancos]}
    if not savings_tips.ia_disponivel(d):
        return {**base, "status": "sem_ia"}
    try:
        if settings.IA_MOCK:  # nos testes, a resposta da "busca" é a página GERENCIA_OPORT_BUSCA (sem ela, a IA simulada não busca)
            try:
                with _abrir_url(OPORT_BUSCA) as r:
                    dados = r.read(256 * 1024).decode("utf-8", "replace")
            except Exception:  # noqa: BLE001
                dados = '{"erro": "sem_busca"}'
            usage.registrar_uso("ofertas", "ai_task.simulada", 600, 400, 0, 0.5, "ok")
        else:
            payload = {"task_name": "GerencIA: Pesquisar ofertas de investimento na internet", "instructions": rate_opportunities.prompt_busca(bancos)}
            pesq = requests.ia_pesquisar(d, payload)  # Pelo CorrerIA, com o pesquisar
            dados = ((requests.ia_chamar("ofertas", payload, 0, pesquisar=pesq) or {}).get("service_response") or {}).get("data")
        parsed = prompts.extrair_json(dados) if dados is not None else None
        if not isinstance(parsed, dict):
            raise ValueError("A IA não devolveu resposta.")
        if parsed.get("erro"):
            return {**base, "status": "sem_busca", "ofertas": []}
        ofertas, recusadas = rate_opportunities.limpar_busca(parsed, bancos, so_https=not settings.IA_MOCK)
    except (home_assistant.ErroHA, ValueError) as e:
        settings.log("Ofertas na internet:", e)
        return base
    paginas, fora = {}, 0
    for o in list(ofertas):
        url = o["url"]
        if url not in paginas:
            try:
                with _abrir_url(url, timeout=15) as r:
                    bruto = r.read(4 * 1024 * 1024)
                    paginas[url] = subscription_tips.html_texto(bruto.decode(r.headers.get_content_charset() or "utf-8", "replace"))
            except Exception:  # noqa: BLE001
                paginas[url] = None
        if paginas[url] and not rate_opportunities.confere_na_pagina(o, paginas[url]):
            ofertas.remove(o)
            fora += 1
    if not ofertas:
        return {**base, "status": "nao_confere" if recusadas or fora else "sem_ofertas", "ofertas": []}
    return {**base, "status": "ok", "ofertas": ofertas}


def _busca_velha(b, bancos, forcar):
    """A busca na internet precisa ser feita de novo? Outros bancos, sempre; uma vez por dia; um erro, depois de uma
    hora; no Conferir agora, sempre."""
    if forcar or not b or not b.get("em") or sorted(b.get("bancos") or []) != sorted(bancos):
        return True
    if b.get("status") in ("ok", "sem_ofertas", "nao_confere", "sem_busca"):
        return str(b["em"])[:10] != date.today().isoformat()
    return _idade_s(b["em"]) >= 3600


def oport_todas(d, c):
    """As oportunidades de agora (as das páginas e as da busca só com a IA ligada)."""
    if not usage.ia_ligada(d):
        return rate_opportunities.todas(c, [])
    return rate_opportunities.todas(c, urls_oport(d), rate_opportunities.bancos_para_busca(d, c.get("paginas")))


def _pagina_velha(p, forcar):
    """A página precisa ser lida de novo? Uma vez por dia; um erro, depois de uma hora; no Conferir agora, sempre."""
    if forcar or not p or not p.get("em"):
        return True
    if p.get("status") in ("ok", "sem_ofertas", "nao_confere"):
        return str(p["em"])[:10] != date.today().isoformat()
    return _idade_s(p["em"]) >= 3600


def _conferir_oport(forcar=False, manual=False, avisar=False):
    try:
        d = store.ler()
        c = oport_ler()
        tes = forcar or _idade_s((c.get("tesouro") or {}).get("em")) >= TESOURO_VALE_S and _idade_s((c.get("tesouro") or {}).get("em_erro")) >= 600
        paginas, dos_bancos = dict(c.get("paginas") or {}), rate_opportunities.paginas_dos_bancos(d)[0]
        urls = [p["url"] for p in dos_bancos]
        velhas = [p for p in dos_bancos if usage.ia_ligada(d) and _pagina_velha(paginas.get(p["url"]), forcar)]
        # Os passos (o Tesouro, cada página, a busca) contam no progresso; a busca entra se pode ser preciso
        total = (1 if tes else 0) + len(velhas) + (1 if usage.ia_ligada(d) else 0)
        if tes:
            _oport_prog.update(atual="Tesouro Direto", feitos=0, total=total)
            c = atualizar_tesouro(c)
        for i, p in enumerate(velhas):
            url = p["url"]
            _oport_prog.update(atual=p["banco"], feitos=(1 if tes else 0) + i, total=total)
            paginas[url] = ler_pagina_ofertas(url, d)
            settings.log("Ofertas:", rate_opportunities.dominio(url), paginas[url]["status"], len(paginas[url]["ofertas"]))
        c["paginas"] = {u: p for u, p in paginas.items() if u in urls}
        # Os bancos sem uma página que funcione vão para a busca na internet
        bancos = rate_opportunities.bancos_para_busca(d, c["paginas"]) if usage.ia_ligada(d) else []
        if not bancos:
            c.pop("busca", None)
        elif _busca_velha(c.get("busca"), bancos, forcar):
            _oport_prog.update(atual="Busca na internet", feitos=total - 1, total=total)
            c["busca"] = buscar_ofertas(d, bancos, c.get("busca"))
            settings.log("Ofertas na internet:", c["busca"]["status"], len(c["busca"]["ofertas"]))
        c["atualizado"] = settings.agora_iso()
        if avisar:
            c["dia"] = date.today().isoformat()
        with _trava_oport_arq:
            antigo = oport_ler()
            c["avisadas"] = antigo.get("avisadas") or {}
            oport_gravar(c)
    except Exception as e:  # noqa: BLE001
        settings.log("Oportunidades:", e)
    finally:
        _oport_prog.clear()
        _oport_conferindo.clear()
    if avisar or manual:  # no Conferir agora, quem tocou já está vendo: só anota
        try:
            avisar_oport(store.ler(), silencioso=manual)
        except Exception as e:  # noqa: BLE001
            settings.log("Aviso de oportunidades:", e)


def oport_on(d=None):
    """Mais › Configurações › Opções › Oportunidades (ligadas, a não ser numa casa nova)."""
    return (d or store.ler())["ajustes"].get("oportunidades", True) is not False


def iniciar_oport(forcar=False, manual=False, avisar=False, esperar=False):
    if not oport_on():
        return False  # desligadas: nem o Tesouro, nem as páginas dos bancos, nem a IA
    with _trava_oport:
        if _oport_conferindo.is_set():
            return False
        _oport_conferindo.set()
    if esperar:
        _conferir_oport(forcar, manual, avisar)
    else:
        threading.Thread(target=_conferir_oport, args=(forcar, manual, avisar), daemon=True).start()
    return True


def hora_do_aviso_oport(d, agora=None):
    """Já passou do horário do aviso de hoje (Mais › Configurações › Opções › Oportunidades)?"""
    agora = agora or datetime.now()
    h, m = (int(x) for x in d["ajustes"]["op_hora"].split(":"))
    return (agora.hour, agora.minute) >= (h, m)


def dia_do_aviso_oport(d, ultimo, hoje=None):
    """Hoje é dia de avisar? Todo dia ou a cada tantos dias (op_dias), contando do último aviso; nunca avisou: hoje."""
    hoje = hoje or date.today()
    try:
        return (hoje - date.fromisoformat(str(ultimo))).days >= d["ajustes"]["op_dias"]
    except ValueError:
        return True


def urls_oport(d):
    """As páginas de ofertas de agora: as dos bancos cadastrados."""
    return [p["url"] for p in rate_opportunities.paginas_dos_bancos(d)[0]]


def oport_estado(d, disparar=True):
    """Para a tela: os títulos do Tesouro, as ofertas e a situação de cada página (a conta fica na tela, igual ao
    calc.py). Olhando, as taxas do Tesouro com mais de uma hora são buscadas de novo (em segundo plano)."""
    if not oport_on(d):
        return {"ligado": False}
    c = oport_ler()
    t = c.get("tesouro") or {}
    paginas = c.get("paginas") or {}
    ia = usage.ia_ligada(d)
    dos_bancos, sem_pagina = rate_opportunities.paginas_dos_bancos(d)
    urls = [p["url"] for p in dos_bancos]
    bancos = rate_opportunities.bancos_para_busca(d, paginas) if ia else []
    busca = c.get("busca") or {}
    velho = (_idade_s(t.get("em")) >= TESOURO_VALE_S and _idade_s(t.get("em_erro")) >= 600
             or ia and any(_pagina_velha(paginas.get(u), False) for u in urls)
             or bool(bancos) and _busca_velha(busca, bancos, False))
    # disparou: a resposta diz "conferindo" mesmo que a busca já tenha terminado (a tela pergunta de novo e vê as taxas)
    disparou = bool(disparar and velho and not _oport_conferindo.is_set() and iniciar_oport())
    return {"titulos": rate_opportunities.do_tesouro(t.get("titulos")),
            "ofertas": [o for u in urls if ia for o in (paginas.get(u) or {}).get("ofertas") or []]
                       + [o for o in busca.get("ofertas") or [] if isinstance(o, dict) and o.get("banco") in bancos],
            # A busca na internet dos bancos sem uma página que funcione (status e quantas ofertas de cada)
            "busca": {"status": busca.get("status") if sorted(busca.get("bancos") or []) == sorted(bancos) else "pendente",
                      "em": busca.get("em"), "bancos": [{"banco": b, "ofertas": sum(1 for o in busca.get("ofertas") or [] if isinstance(o, dict) and o.get("banco") == b)}
                                                        for b in bancos]} if bancos else None,
            "paginas": [{"banco": p["banco"], "url": p["url"], "dominio": rate_opportunities.dominio(p["url"]),
                         "status": (paginas.get(p["url"]) or {}).get("status") or "pendente",
                         "ofertas": len((paginas.get(p["url"]) or {}).get("ofertas") or []), "em": (paginas.get(p["url"]) or {}).get("em")}
                        for p in dos_bancos] if ia else [],
            "sem_pagina": sem_pagina if ia else [],
            "navegador": bool(ia) and any((paginas.get(u) or {}).get("navegador") for u in urls) and not page_browser.is_on(),
            "tesouro": {"dia": t.get("dia"), "em": t.get("em"), "erro": t.get("erro"), "fonte": t.get("fonte"), "parado": _days_without_rates(t.get("dia"))},
            "conferindo": disparou or _oport_conferindo.is_set(), "atualizado": c.get("atualizado"),
            **({"progresso": dict(_oport_prog)} if _oport_prog.get("total") else {})}


def oport_passam(d, c=None):
    """As oportunidades de agora que passam do que a pessoa quer (as das páginas só com a IA ligada)."""
    c = c if c is not None else oport_ler()
    ops = oport_todas(d, c)
    return [x for x in rate_opportunities.avaliar(ops, d) if x["passa"]]


def _celulares_de(para):
    alvos = []
    for pessoa in savings_tips.AVISOS.pessoas():
        if pessoa["id"] in (para or []):
            alvos += [x for x in pessoa["celulares"] if x not in alvos]
    return alvos


def avisar_oport(d, silencioso=False):
    """O que passou do que a pessoa quer e ainda não foi avisado (ou subiu desde o aviso) vai para os celulares escolhidos. A que deixa de
    passar é esquecida: volta a ser avisada se passar de novo. silencioso: só anota."""
    aj = d["ajustes"]
    if aj.get("op_aviso") is not True and not silencioso:
        return 0  # desligado: nada fica anotado (ligando depois, o que já passa é avisado)
    with _trava_oport_arq:
        c = oport_ler()
        antes = c.get("avisadas") or {}
        novas, avisadas = rate_opportunities.para_avisar(rate_opportunities.avaliar(
            oport_todas(d, c), d), antes)
        enviados = 0
        if novas and not silencioso:
            try:
                alvos = _celulares_de(aj.get("op_para"))
            except Exception as e:  # noqa: BLE001
                settings.log("Aviso de oportunidades: não consegui ver as pessoas da casa:", e)
                return 0  # tenta de novo no próximo horário (o dia não fica marcado como avisado)
            enviados = savings_tips.AVISOS.enviar(alvos, avisos.texto_oportunidades([rate_opportunities.linha_aviso(x) for x in novas]),
                                     "gerencia-oportunidades", grupo="gerencia-oportunidades", canal="Oportunidades de investimento",
                                     caminho="/oportunidades") if alvos else 0
        if avisadas != antes:
            c["avisadas"] = avisadas
            oport_gravar(c)
    return enviados


def testar_oport(user_id):
    """Testar: o aviso agora, nos celulares de quem está usando o app (o que passa agora ou um exemplo)."""
    if not settings.TOKEN:
        raise ValueError("Fora do Home Assistant não dá para avisar no celular.")
    eu = next((p for p in savings_tips.AVISOS.pessoas(forcar=True) if user_id and p["user_id"] == user_id), None)
    if not eu:
        raise ValueError("Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).")
    if not eu["celulares"]:
        raise ValueError("Nenhum celular ligado a você.")
    passam = oport_passam(store.ler())
    texto = (avisos.texto_oportunidades([rate_opportunities.linha_aviso(x) for x in passam]) if passam else
             {"title": "📈 Oportunidades de investimento", "message": "Nada passou do que você quer agora. Quando passar, o aviso vem assim."})
    if not savings_tips.AVISOS.enviar(eu["celulares"], texto, "gerencia-oportunidades-teste", grupo="gerencia-oportunidades",
                         canal="Oportunidades de investimento", caminho="/oportunidades"):
        raise ValueError("O aviso não chegou ao celular.")
    return {"enviados": len(eu["celulares"]), "passam": len(passam)}


def rotina_oport():
    """Com o aviso ligado, no horário escolhido, todo dia ou a cada tantos dias: confere o Tesouro e as páginas e avisa
    o que passou."""
    while True:
        try:
            d = store.ler_certo()
            due_dates.vence_vez(d)  # A conta e o investimento que vencem
            if oport_on(d) and d["ajustes"]["op_aviso"] and hora_do_aviso_oport(d) and dia_do_aviso_oport(d, oport_ler().get("dia")):
                iniciar_oport(avisar=True, esperar=True)
            promotions.promos_vez(d)  # As assinaturas em promoção no mesmo horário (e a cada tantos dias)
            benefits.ben_auto_vez(d)  # O Procurar sozinho dos benefícios
            work_hours.horas_aviso_vez(d)  # O aviso para lançar as horas do dia
        except store.ErroDados:
            pass  # os dados não abriram: a próxima volta tenta de novo
        except Exception as e:  # noqa: BLE001
            settings.log("Oportunidades:", e)
        time.sleep(60)
