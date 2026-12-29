"""As dicas de economia nas assinaturas: conferir os preços e avisar."""
from shared import central_ai
import json
import os
from shared import people_colors
import threading
import urllib.request
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

from services import subscription_tips
from integrations import notify_gerencia as avisos
from services import calc
from integrations import emails
from services import due_notices
from ai import prompts, requests_gerencia as requests, usage
from data import house, store
from integrations import bill_emails, central_bank, energy, home_assistant, page_browser
from services import benefits
import settings
from shared import ws_ha
from shared import safe_files

# ---------------------------------------------------------------- dicas de economia (assinaturas conferidas na origem)

DICAS_ARQ = os.path.join(settings.DATA_DIR, "dicas.json")
FONTES_MOCK = os.environ.get("GERENCIA_FONTES_MOCK")  # pasta com <id>.html, só para testes
DOLAR_FIXO = os.environ.get("GERENCIA_DOLAR")         # só para testes
_conferindo = threading.Event()
_dicas_prog = {}  # A assinatura da vez e quantas faltam, enquanto confere
_trava_conf = threading.Lock()

DICAS_SIMULADAS = {
    "nabucasa": {"planos": [
        {"plano": "Monthly", "moeda": "USD", "mensal": 6.5, "trecho_mensal": "$6.50 USD", "anual_total": 0, "anual_por_mes": 0, "trecho_anual": ""},
        {"plano": "Annual", "moeda": "USD", "mensal": 0, "trecho_mensal": "", "anual_total": 65, "anual_por_mes": 0, "trecho_anual": "$65.00 USD"}]},
    "spotify": {"planos": [
        {"plano": "Premium Individual", "moeda": "BRL", "mensal": 23.9, "trecho_mensal": "R$ 23,90 por 1 mês", "anual_total": 239, "trecho_anual": "R$ 239 por 1 ano"},
        {"plano": "Premium Duo", "moeda": "BRL", "mensal": 31.9, "trecho_mensal": "R$ 31,90 por 1 mês", "anual_total": 379, "trecho_anual": "R$ 379 por 1 ano"},
        {"plano": "Premium Família", "moeda": "BRL", "mensal": 40.9, "trecho_mensal": "R$ 40,90 por 1 mês", "anual_total": 490, "trecho_anual": "R$ 490 por 1 ano"},
        {"plano": "Premium Universitário", "moeda": "BRL", "mensal": 12.9, "trecho_mensal": "R$ 12,90 por 1 mês", "anual_total": 0, "trecho_anual": ""}]},
    "microsoft365": {"planos": [
        {"plano": "Microsoft 365 Personal", "moeda": "BRL", "mensal": 51, "trecho_mensal": "R$51,00/mês", "anual_total": 509, "trecho_anual": "R$509,00/ano"},
        {"plano": "Microsoft 365 Family", "moeda": "BRL", "mensal": 60, "trecho_mensal": "R$60,00/mês", "anual_total": 599, "trecho_anual": "R$599,00/ano"}]},
    # preço inventado de propósito: o app tem de recusar
    "claude": {"planos": [
        {"plano": "Pro", "moeda": "USD", "mensal": 20, "trecho_mensal": "$20 if billed monthly", "anual_total": 180, "trecho_anual": "$180 billed up front"}]},
}


def dicas_ler():
    try:
        with open(DICAS_ARQ, encoding="utf-8") as f:
            c = json.load(f)
        return c if isinstance(c, dict) else {}
    except (OSError, ValueError):
        return {}


def buscar_pagina(serv):
    if FONTES_MOCK:
        caminho = os.path.join(FONTES_MOCK, serv["id"] + ".html")
        if not os.path.isfile(caminho):
            raise OSError("sem página de teste")
        with open(caminho, encoding="utf-8") as f:
            return f.read()
    req = urllib.request.Request(serv["url"], headers={
        "User-Agent": f"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36 GerencIA/{settings.VERSAO}",
        "Accept": "text/html,application/xhtml+xml", "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.6"})
    with urllib.request.urlopen(req, timeout=25) as r:
        bruto = r.read(4 * 1024 * 1024)
        cs = r.headers.get_content_charset() or "utf-8"
    return bruto.decode(cs, "replace")


def ia_disponivel(d):
    """Para ler texto basta qualquer IA com tarefa de IA (não precisa aceitar imagem)."""
    if settings.IA_MOCK:
        return True
    sel = requests.ia_ent(d)
    if central_ai.eh_central(sel):  # O Claude ou o Gemini do CorrerIA, só enquanto o central.json lista
        return any(e["id"] == sel for e in requests.ia_centrais(d))
    if not settings.TOKEN:
        return False
    try:
        ents = requests.ia_entidades(d)
    except home_assistant.ErroHA:
        return False
    return any(e["id"] == sel for e in ents) if sel else any(not e.get("central") for e in ents)


def ia_gerar(d, nome, instrucoes, timeout=180):
    payload = {"task_name": nome, "instructions": instrucoes}
    ent = requests.ia_ent(d)
    if ent:
        payload["entity_id"] = ent
    res = requests.ia_chamar("precos", payload, 0, timeout=timeout)
    dados = ((res or {}).get("service_response") or {}).get("data")
    if dados is None:
        raise ValueError("A IA não devolveu resposta.")
    return dados


def conferir_fonte(serv, d):
    base = {"conferido": date.today().isoformat(), "url": serv["url"], "planos": [], "status": "erro"}
    try:
        pagina = buscar_pagina(serv)
    except Exception as e:  # noqa: BLE001
        settings.log("Dicas: não abriu", serv["url"], e)
        return {**base, "status": "sem_acesso"}
    texto = subscription_tips.html_texto(pagina)
    trechos = subscription_tips.trechos_preco(texto)
    if not trechos and usage.ia_ligada(d):  # os preços podem só aparecer num navegador
        pronta, falta = page_browser.read_ready(serv["url"], "Dicas", pagina)
        if falta:
            return {**base, "status": "sem_navegador"}
        texto = subscription_tips.html_texto(pronta) if pronta else texto
        trechos = subscription_tips.trechos_preco(texto)
    if not trechos:
        return {**base, "status": "sem_precos"}
    if not usage.ia_ligada(d):
        return {**base, "status": "ia_desligada"}
    if not ia_disponivel(d):
        return {**base, "status": "sem_ia"}
    try:
        if settings.IA_MOCK:
            dados = DICAS_SIMULADAS.get(serv["id"], {"planos": []})
            usage.registrar_uso("precos", "ai_task.simulada", len(trechos), 400, 0, 0.6, "ok")
        else:
            dados = ia_gerar(d, "GerencIA: Conferir preço de assinatura", subscription_tips.prompt(serv, trechos))
        planos, recusados = subscription_tips.limpar_planos(prompts.extrair_json(dados), texto)
    except (home_assistant.ErroHA, ValueError) as e:
        settings.log("Dicas: IA em", serv["id"], e)
        return {**base, "status": "erro_ia"}
    if not planos:
        return {**base, "status": "nao_confere" if recusados else "sem_precos"}
    return {**base, "status": "ok", "planos": planos}


def dolar_atual(cache):
    hoje = date.today().isoformat()
    dl = dict(cache.get("dolar") or {})
    if DOLAR_FIXO:
        return {"valor": float(DOLAR_FIXO), "data": "teste", "buscado": hoje}
    if dl.get("buscado") == hoje and dl.get("valor"):
        return dl
    try:
        v, dt = central_bank.bcb_ultimo(1)  # série 1 do SGS: dólar americano (venda)
        return {"valor": round(v, 4), "data": dt, "buscado": hoje}
    except Exception as e:  # noqa: BLE001
        settings.log("Dólar:", e)
        dl["buscado"] = hoje
        return dl


def assinaturas_do_usuario(d, hoje=None):
    """Assinaturas reconhecidas: fixos (recorrências) e cobranças que se repetem em meses diferentes."""
    hoje = hoje or date.today()
    out = []
    ja_anuais = set()
    for r in d["recorrencias"]:
        serv = subscription_tips.identificar(r.get("descricao")) if calc.meses_fixo(r) >= 12 else None
        if serv and not r.get("fim"):
            ja_anuais.add(serv["id"])
    for r in d["recorrencias"]:
        # fixo com data para acabar não é assinatura que continua
        if r.get("tipo") == "receita" or r.get("fim"):
            continue
        serv = subscription_tips.identificar(r.get("descricao"))
        n = calc.meses_fixo(r)
        if not serv or (n < 12 and serv["id"] in ja_anuais):
            continue
        # A de 3 em 3 meses vale a média por mês e a de 2 em 2 anos, por ano: a tela e a conta falam por mês ou por ano
        out.append({"chave": f"r:{r.get('id')}", "rid": r.get("id"), "origem": "fixo", "servico": serv["id"],
                    "descricao": r.get("descricao", ""), "valor": round(calc.num(r.get("valor")) * (12 if n >= 12 else 1) / n, 2),
                    "freq_anual": n >= 12, "conta": r.get("conta", ""), "cartao": bool(r.get("cartao")),
                    "categoria": r.get("categoria", ""), "dia": int(calc.num(r.get("dia")) or 1)})
    cobertos = {s["servico"] for s in out} | ja_anuais
    limite = (hoje - timedelta(days=100)).isoformat()
    grupos = {}
    for l in d["lancamentos"]:
        if (l.get("tipo") == "receita" or l.get("pulado") or l.get("recorrencia") or l.get("ajuste")
                or str(l.get("data") or "") < limite):
            continue
        serv = subscription_tips.identificar(l.get("descricao"))
        if serv and serv["id"] not in cobertos:
            grupos.setdefault(serv["id"], []).append(l)
    for sid, ls in grupos.items():
        ls.sort(key=lambda l: str(l.get("data")))
        if len({str(l.get("data"))[:7] for l in ls}) < 2:
            continue
        ult = ls[-1]
        valores = [calc.num(l.get("valor")) for l in ls[-3:]]
        if min(valores) <= 0 or max(valores) > 1.15 * min(valores):
            continue  # valores muito diferentes: não parece a mesma mensalidade
        out.append({"chave": f"l:{sid}", "rid": None, "origem": "lancamentos", "servico": sid,
                    "descricao": ult.get("descricao", ""), "valor": round(calc.num(ult.get("valor")), 2), "freq_anual": False,
                    "conta": ult.get("conta", ""), "cartao": bool(ult.get("cartao")), "categoria": ult.get("categoria", ""),
                    "dia": int(str(ult.get("data"))[8:10] or 1)})
    return out


def _velha(fonte, forcar=False, dias_ok=30):
    """O preço precisa ser conferido de novo? Um preço bom vale dias_ok dias (a frequência do Conferir sozinho); um
    erro, 1 dia; no Conferir agora (forcar), só o conferido hoje fica."""
    if not fonte or not fonte.get("conferido"):
        return True
    try:
        dias = (date.today() - date.fromisoformat(fonte["conferido"])).days
    except ValueError:
        return True
    if forcar:
        return not (fonte.get("status") == "ok" and dias == 0)
    return dias >= (dias_ok if fonte.get("status") == "ok" else 1)


def dias_dicas(d):
    """De quantos em quantos dias o Conferir sozinho confere os preços: toda semana, a cada 15 dias, todo mês ou os do Outro."""
    f = d["ajustes"].get("dicas_freq")
    return settings.DICAS_FREQ.get(f) or house.dias_ou(f, 30)


def _conferir(forcar, manual=False):
    try:
        d = store.ler()
        cache = dicas_ler()
        fontes = cache.get("fontes") or {}
        velhas = [sid for sid in sorted({s["servico"] for s in assinaturas_do_usuario(d) if not s["freq_anual"]})
                  if _velha(fontes.get(sid), forcar, dias_dicas(d))]
        for i, sid in enumerate(velhas):
            _dicas_prog.update(atual=subscription_tips.POR_ID[sid]["curto"], feitos=i, total=len(velhas))
            fontes[sid] = conferir_fonte(subscription_tips.POR_ID[sid], d)
            settings.log("Dicas:", sid, fontes[sid]["status"], len(fontes[sid]["planos"]), "planos")
        cache["fontes"] = fontes
        if any(p.get("moeda") == "USD" for f in fontes.values() for p in f.get("planos", [])):
            cache["dolar"] = dolar_atual(cache)
        cache["atualizado"] = settings.agora_iso()
        os.makedirs(settings.DATA_DIR, exist_ok=True)
        safe_files.gravar(DICAS_ARQ, json.dumps(cache, ensure_ascii=False, indent=1))
    except Exception as e:  # noqa: BLE001
        settings.log("Dicas:", e)
    finally:
        _dicas_prog.clear()
        _conferindo.clear()
    try:  # o que apareceu: avisa no celular (no Conferir agora, quem tocou já está vendo: só anota)
        avisar_dicas(store.ler(), silencioso=manual)
    except Exception as e:  # noqa: BLE001
        settings.log("Aviso de dicas:", e)


def iniciar_conferencia(forcar=False, manual=False):
    with _trava_conf:
        if _conferindo.is_set():
            return False
        _conferindo.set()
    threading.Thread(target=_conferir, args=(forcar, manual), daemon=True).start()
    return True


def hora_das_dicas(d, agora=None):
    """Já passou do horário de conferir sozinho hoje (Mais › Configurações › Opções › Dicas de economia)?"""
    agora = agora or datetime.now()
    h, m = (int(x) for x in d["ajustes"].get("dicas_hora", settings.AJUSTES_PADRAO["dicas_hora"]).split(":"))
    return (agora.hour, agora.minute) >= (h, m)


def dicas_estado(d, disparar=True):
    if d["ajustes"].get("dicas") is False:
        return {"dicas": [], "assinaturas": [], "conferindo": False, "desligadas": True,
                "catalogo": [c["curto"] for c in subscription_tips.CATALOGO], "dolar": None, "atualizado": None}
    cache = dicas_ler()
    fontes = cache.get("fontes") or {}
    dolar = float(DOLAR_FIXO) if DOLAR_FIXO else (cache.get("dolar") or {}).get("valor")
    subs = assinaturas_do_usuario(d)
    # Conferir sozinho: uma assinatura nova é conferida logo; o preço conferido há mais tempo que a frequência escolhida
    # (toda semana, a cada 15 dias ou todo mês) e a procura do dia, a partir das 8h. Desligado, só no Conferir agora.
    auto = d["ajustes"].get("dicas_auto", True) is not False
    passou = hora_das_dicas(d)
    disparar = disparar and auto
    if disparar and any(not fontes.get(s["servico"]) or (passou and _velha(fontes.get(s["servico"]), dias_ok=dias_dicas(d))) for s in subs if not s["freq_anual"]):
        iniciar_conferencia()
    elif disparar and passou and not _conferindo.is_set() and str(cache.get("atualizado") or "")[:10] != datetime.now().date().isoformat():
        # nada para conferir na origem: a verificação do dia é procurar as assinaturas nos fixos e faturas
        cache["atualizado"] = settings.agora_iso()
        try:
            os.makedirs(settings.DATA_DIR, exist_ok=True)
            safe_files.gravar(DICAS_ARQ, json.dumps(cache, ensure_ascii=False, indent=1))
        except OSError as e:
            settings.log("Dicas:", e)
    lista, dicas = [], []
    for s in subs:
        serv = subscription_tips.POR_ID[s["servico"]]
        fonte = fontes.get(s["servico"])
        av = {"status": "ja_anual"} if s["freq_anual"] else subscription_tips.avaliar(s["valor"], fonte, dolar)
        if av["status"] == "ia_desligada" and usage.ia_ligada(d):  # visto com a IA desligada; ligada de novo, ainda não foi conferido
            av = {"status": "pendente"}
        if av["status"] == "pendente" and _conferindo.is_set():
            av["status"] = "conferindo"
        item = {**s, **av, "nome": serv["curto"], "fonte": serv["url"],
                "dominio": (urlparse(serv["url"]).hostname or "").replace("www.", ""),
                "conferido": (fonte or {}).get("conferido"), "texto": subscription_tips.TEXTOS.get(av["status"], "")}
        lista.append(item)
        if av["status"] == "ok":
            dicas.append({"id": "anual:" + s["chave"], **item})
    dicas.sort(key=lambda x: -x["economia_ano"])
    return {"dicas": dicas, "assinaturas": lista, "conferindo": _conferindo.is_set(),
            **({"progresso": dict(_dicas_prog)} if _dicas_prog.get("total") else {}),
            "catalogo": [c["curto"] for c in subscription_tips.CATALOGO], "dolar": cache.get("dolar") if not DOLAR_FIXO else {"valor": dolar, "data": "teste"},
            "atualizado": cache.get("atualizado"), "auto": auto, "freq": d["ajustes"].get("dicas_freq", "mes")}


# ---------------------------------------------------------------- aviso das dicas no celular (como o aviso de prazos do ResolvIA)

AVISOS = avisos.Avisos(lambda m, caminho, corpo=None: home_assistant.ha_request(m, caminho, corpo, timeout=15),
                       lambda comando: ws_ha.perguntar(settings.HA_WS, settings.TOKEN, comando), settings.log)


def dicas_que_valem(d, est=None):
    """As dicas de plano anual que o app mostra: as que economizam de verdade R$ 10 ou mais por ano (já descontando o
    que o dinheiro renderia, como no app) e não foram dispensadas, da maior para a menor."""
    est = est or dicas_estado(d, disparar=False)
    fora = set(d["ajustes"].get("dicas_fora") or [])
    reserva = calc.renda_reserva(d)
    out = []
    for x in est["dicas"]:
        if x["id"] in fora:
            continue
        real = calc.economia_real(x["valor"], x["preco_anual"], reserva)["real"]
        if real >= 10:
            out.append({**x, "real": real})
    return sorted(out, key=lambda x: -x["real"])


def avisar_dicas(d, silencioso=False):
    """Uma dica nova vai para os celulares de quem foi escolhido, uma vez cada. A que some é esquecida: volta a ser avisada se aparecer de
    novo. silencioso: só anota (o Conferir agora)."""
    aj = d["ajustes"]
    if aj.get("dicas") is False or not usage.ia_ligada(d) or _conferindo.is_set():
        return 0
    atuais = {x["id"]: x for x in dicas_que_valem(d)}
    cache = dicas_ler()
    antes = cache.get("avisadas") or {}
    novas = [x for k, x in atuais.items() if k not in antes]
    avisadas = {k: v for k, v in antes.items() if k in atuais}
    enviados = 0
    if novas and aj.get("dicas_aviso") is True and not silencioso:
        alvos = []
        try:
            for pessoa in AVISOS.pessoas():
                if pessoa["id"] in (aj.get("dicas_para") or []):
                    alvos += [c for c in pessoa["celulares"] if c not in alvos]
        except Exception as e:  # noqa: BLE001
            settings.log("Aviso de dicas: não consegui ver as pessoas da casa:", e)
            return 0  # tenta de novo na próxima volta
        enviados = AVISOS.enviar(alvos, avisos.texto_dicas(novas), "gerencia-dicas") if alvos else 0
    avisadas.update({x["id"]: date.today().isoformat() for x in novas})
    if avisadas != antes:
        cache["avisadas"] = avisadas
        try:
            safe_files.gravar(DICAS_ARQ, json.dumps(cache, ensure_ascii=False, indent=1))
        except OSError as e:
            settings.log("Aviso de dicas:", e)
    return enviados


def pessoas_aviso(user_id=None):
    """Quem pode receber o aviso: [{"id", "nome", "celular": tem celular, "eu": é quem está usando o app}]."""
    if not settings.TOKEN:
        raise home_assistant.ErroHA("Fora do Home Assistant não dá para avisar no celular.")
    cores = people_colors.ler(settings.CRONOLOGIA_ARQ)  # A cor de cada pessoa, a da CronologIA achada pelo nome; sem achar, sem cor
    return [dict({"id": p["id"], "nome": p["nome"], "celular": bool(p["celulares"]), "eu": bool(user_id) and p["user_id"] == user_id},
                 **({"cor": c} if (c := people_colors.cor_de(p["nome"], cores)) else {})) for p in AVISOS.pessoas(forcar=True)]


def testar_aviso(user_id, tipo="dicas"):
    """Testar: o aviso agora, nos celulares de quem está usando o app (as dicas de agora ou um exemplo). tipo "email": o das faturas do e-mail, com a
    última fatura para conferir ou um exemplo."""
    if not settings.TOKEN:
        raise ValueError("Fora do Home Assistant não dá para avisar no celular.")
    eu = next((p for p in AVISOS.pessoas(forcar=True) if user_id and p["user_id"] == user_id), None)
    if not eu:
        raise ValueError("Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).")
    if not eu["celulares"]:
        raise ValueError("Nenhum celular ligado a você.")
    if tipo == "energia":  # O do preço do kWh, com o preço de agora
        c = energy._energia_ler()
        p = float(c.get("preco") or 0.95)
        texto = avisos.texto_kwh(p, round(p * 1.05, 4), (c.get("tarifa") or {}).get("distribuidora"))
        texto["message"] = "Exemplo: " + texto["message"]
        if not AVISOS.enviar(eu["celulares"], texto, "gerencia-kwh-teste", grupo="gerencia-kwh", canal="Conta de luz"):
            raise ValueError("O aviso não chegou ao celular.")
        return {"enviados": len(eu["celulares"])}
    if tipo == "beneficios":  # O do Procurar sozinho, com o que está para conferir ou um exemplo
        ach = [(v.get("nome") or "Sem nome", [str(x.get("nome")) for x in v.get("beneficios") or [] if isinstance(x, dict) and x.get("nome")])
               for v in benefits.achados_ler().values()]
        ach = [(n, ns) for n, ns in ach if ns]
        texto = (avisos.texto_beneficios([benefits.linha_ben(n, ns) for n, ns in ach], sum(len(ns) for _, ns in ach)) if ach else
                 {"title": "🎁 Benefícios novos para conferir", "message": "Nada novo para conferir agora. Quando a busca achar, o aviso vem assim."})
        if not AVISOS.enviar(eu["celulares"], texto, "gerencia-beneficios-teste", grupo="gerencia-beneficios", canal="Benefícios",
                             caminho="/beneficios"):
            raise ValueError("O aviso não chegou ao celular.")
        return {"enviados": len(eu["celulares"])}
    if tipo == "horas":  # O das horas do dia
        if not AVISOS.enviar(eu["celulares"], avisos.texto_horas(), "gerencia-horas-teste", grupo="gerencia-horas", canal="Horas do dia",
                             caminho="/horas"):
            raise ValueError("O aviso não chegou ao celular.")
        return {"enviados": len(eu["celulares"])}
    if tipo in due_notices.ASSUNTOS:  # O da conta ou o do investimento que vence, com o que há agora ou um exemplo
        a = due_notices.ASSUNTOS[tipo]
        o = due_notices.o_que_avisar(tipo, store.ler(), date.today())
        if not AVISOS.enviar(eu["celulares"], o[0] if o else a["nada"], a["tag"] + "-teste", grupo=a["tag"], canal=a["canal"], caminho=a["caminho"]):
            raise ValueError("O aviso não chegou ao celular.")
        return {"enviados": len(eu["celulares"])}
    if tipo == "email":
        it = next((x for x in reversed(bill_emails.emails_ler()["itens"]) if x.get("estado") == "conferir"), None)
        texto = (avisos.texto_faturas([{"de": emails.nome_remetente(it.get("de")), "resumo": bill_emails._resumo_fatura(it)}]) if it else
                 {"title": "📧 Fatura do e-mail para conferir", "message": "Nenhuma fatura para conferir agora. Quando chegar, o aviso vem assim."})
        if not AVISOS.enviar(eu["celulares"], texto, "gerencia-email-teste", grupo="gerencia-email", canal="Faturas do e-mail"):
            raise ValueError("O aviso não chegou ao celular.")
        return {"enviados": len(eu["celulares"])}
    d = store.ler()
    dicas = dicas_que_valem(d)
    texto = avisos.texto_dicas(dicas) if dicas else {"title": "💡 Dicas de economia", "message": "Nenhuma dica agora. Quando aparecer, o aviso vem assim."}
    if not AVISOS.enviar(eu["celulares"], texto, "gerencia-dicas-teste"):
        raise ValueError("O aviso não chegou ao celular.")
    return {"enviados": len(eu["celulares"])}
