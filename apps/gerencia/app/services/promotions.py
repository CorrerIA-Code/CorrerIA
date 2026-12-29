"""As assinaturas em promoção: procurar, guardar e avisar."""
import json
import os
import threading
import time
from datetime import date, timedelta

from integrations import notify_gerencia as avisos
from services import house_goods
from services import promotion_search
from ai import prompts, requests_gerencia as requests, usage
from data import store
from integrations import apps, home_assistant, page_browser
from services import investment_offers, savings_tips
import settings
from shared import safe_files

# As assinaturas do catálogo (promotion_search.py) que funcionam nos aparelhos do InventarIA, conferidas no Horário, todo dia ou A cada tantos
# dias; sem o aviso no celular, quando alguém olha e a última leitura passou desse tanto. A IA só lê a página que mudou. Uma promoção nova
# vai para os celulares de Quem recebe das oportunidades e entra nos Avisos do Agora e no CronologIA por 7 dias.

PROMOS_ARQ = os.path.join(settings.DATA_DIR, "promocoes.json")
PROMOS_BASE = os.environ.get("GERENCIA_PROMOS_BASE", "")  # só para testes: as páginas viram <base><id>
PROMOS_NOVA_DIAS = 7
_promos_conferindo = threading.Event()
# A assinatura da vez e quantas faltam, enquanto confere
_promos_prog = {}
_trava_promos = threading.Lock()
_trava_promos_arq = threading.Lock()


def promos_ler():
    try:
        with open(PROMOS_ARQ, encoding="utf-8") as f:
            c = json.load(f)
        return c if isinstance(c, dict) else {}
    except (OSError, ValueError):
        return {}


def promos_gravar(c):
    os.makedirs(settings.DATA_DIR, exist_ok=True)
    safe_files.gravar(PROMOS_ARQ, json.dumps(c, ensure_ascii=False, indent=1))


def promos_on(d):
    """As promoções precisam da IA (para ler as páginas) e das Oportunidades ligadas."""
    return usage.ia_ligada(d) and investment_offers.oport_on(d)


OPORT_DESLIGADAS = "As oportunidades estão desligadas no GerencIA: ligue em Mais › Configurações › Opções › Oportunidades."


def promos_dias(d):
    """De quantos em quantos dias (Mais › Configurações › Opções › Oportunidades › A cada)."""
    return d["ajustes"].get("op_dias") or 1


def url_promo(serv):
    return PROMOS_BASE + serv["id"] if PROMOS_BASE else serv["url"]


_aparelhos = {"em": 0.0, "valor": ({}, False)}


def promos_aparelhos(d):
    """Os aparelhos da casa pelos itens do InventarIA (com Somar os bens ligado). Devolve ({aparelho: [itens]}, leu). Guardados por 10 minutos aqui,
    sem trocar o que os Bens da casa guardaram."""
    if d["ajustes"].get("bens") is False:
        return {}, False
    if time.time() - _aparelhos["em"] < house_goods.CACHE_S:
        return _aparelhos["valor"]
    try:
        valor = (promotion_search.aparelhos(apps.BENS.ler(guardar=False).get("itens")), True)
    except Exception as e:  # noqa: BLE001
        settings.log("Promoções: sem o InventarIA:", e)
        valor = ({}, False)
    _aparelhos.update(em=time.time(), valor=valor)
    return valor


def ler_pagina_promo(serv, d, velho=None):
    """Abre a página oficial; se os preços dela não mudaram desde a última leitura, fica a leitura de antes (sem a IA)."""
    base = {"em": settings.agora_iso(), "status": "erro", "planos": [], "promocoes": []}
    if not savings_tips.ia_disponivel(d):  # sem uma IA que leia, nem abre a página
        return {**base, "status": "sem_ia", "planos": (velho or {}).get("planos") or []}
    try:
        with investment_offers._abrir_url(url_promo(serv)) as r:
            pagina = r.read(4 * 1024 * 1024).decode(r.headers.get_content_charset() or "utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        settings.log("Promoções: não abriu", serv["nome"], e)
        return promo_busca(serv, d, base, velho, "sem_acesso")
    texto = promotion_search.texto_pagina(pagina)
    trechos = promotion_search.trechos(texto)
    if not trechos:  # o preço pode só aparecer num navegador; sem ele, a IA busca na web
        pronta, falta = page_browser.read_ready(url_promo(serv), "Promoções", pagina)
        base.update(falta)
        texto = promotion_search.texto_pagina(pronta) if pronta else texto
        trechos = promotion_search.trechos(texto)
    if not trechos:
        return promo_busca(serv, d, base, velho, "sem_precos")
    marca = promotion_search.assinatura_trechos(trechos)
    if velho and velho.get("hash") == marca and velho.get("status") in ("ok", "nao_confere"):
        return {**velho, "em": base["em"]}
    try:
        if settings.IA_MOCK:
            dados = promotion_search.simulados(texto)
            usage.registrar_uso("promocoes", "ai_task.simulada", len(trechos), 300, 0, 0.5, "ok")
        else:
            payload = {"task_name": "GerencIA: Ler promoções de assinatura de um site", "instructions": promotion_search.prompt(serv, trechos)}
            if requests.ia_ent(d):
                payload["entity_id"] = requests.ia_ent(d)
            dados = ((requests.ia_chamar("promocoes", payload, 0) or {}).get("service_response") or {}).get("data")
            if dados is None:
                raise ValueError("A IA não devolveu resposta.")
        antes = promotion_search.de_sempre((velho or {}).get("planos"))  # Com o mesmo nome, o mensal
        lido, recusados = promotion_search.limpar(prompts.extrair_json(dados), texto, date.today(), antes)
    except (home_assistant.ErroHA, ValueError) as e:
        settings.log("Promoções: IA em", serv["nome"], e)
        return {**base, "status": "erro_ia", "planos": (velho or {}).get("planos") or []}
    vazio = not lido["planos"] and not lido["promocoes"]
    return {**base, "status": "nao_confere" if recusados and vazio else "ok", "hash": marca,
            "planos": lido["planos"] or (velho or {}).get("planos") or [], "promocoes": lido["promocoes"]}


def promo_busca(serv, d, base, velho, motivo):
    """A página não abriu (o site recusa o app) ou não trouxe o preço em reais (ele só aparece no navegador,
    depois dos scripts): a IA busca na web, no site oficial. Fica só o que tem o R$ no trecho e a fonte no site do
    serviço. A IA que não busca na web ou falhou: fica o motivo de antes."""
    velhos = (velho or {}).get("planos") or []
    try:
        if settings.IA_MOCK:  # nos testes, a resposta da "busca" é a página <id>-busca (sem ela, a IA simulada não busca)
            try:
                with investment_offers._abrir_url(url_promo(serv) + "-busca") as r:
                    dados = r.read(256 * 1024).decode("utf-8", "replace")
            except Exception:  # noqa: BLE001
                dados = '{"erro": "sem_busca"}'
            usage.registrar_uso("promocoes", "ai_task.simulada", 400, 300, 0, 0.5, "ok")
        else:
            payload = {"task_name": "GerencIA: Pesquisar promoções de assinatura na internet", "instructions": promotion_search.prompt_busca(serv)}
            pesq = requests.ia_pesquisar(d, payload)  # A busca na web vai pela IA Para pesquisar na internet (e o CorrerIA)
            dados = ((requests.ia_chamar("promocoes", payload, 0, pesquisar=pesq) or {}).get("service_response") or {}).get("data")
        parsed = prompts.extrair_json(dados) if dados is not None else None
        if not isinstance(parsed, dict) or parsed.get("erro"):
            return {**base, "status": motivo, "planos": velhos if motivo == "sem_acesso" else []}
        antes = promotion_search.de_sempre(velhos)
        lido, recusados, fonte = promotion_search.limpar_busca(parsed, serv, date.today(), antes, so_https=not settings.IA_MOCK)
    except (home_assistant.ErroHA, ValueError) as e:
        settings.log("Promoções: busca da IA em", serv["nome"], e)
        return {**base, "status": motivo, "planos": velhos if motivo == "sem_acesso" else []}
    # O que veio de fora do site oficial (uma notícia, uma loja): cada página é aberta para conferir o preço
    paginas = {}
    for f in {x["fonte"] for x in lido["planos"] + lido["promocoes"] if x.get("onde")}:
        try:
            with investment_offers._abrir_url(f, timeout=15) as r:
                paginas[f] = (r.geturl(), promotion_search.texto_pagina(r.read(4 * 1024 * 1024).decode(r.headers.get_content_charset() or "utf-8", "replace")))
        except Exception:  # noqa: BLE001  (a página que não abre, como uma que pede o login, fica)
            paginas[f] = None
    # A que abre sem nenhum preço em reais (a feita em JavaScript) também fica, com a página dela
    lido, fora = promotion_search.conferir_de_fora(lido, paginas, serv)
    if not lido["planos"] and not lido["promocoes"]:
        return {**base, "status": "nao_confere" if recusados or fora else "busca_vazia", "via": "busca"}
    return {**base, "status": "ok", "via": "busca", "fonte": fonte, "planos": lido["planos"], "promocoes": lido["promocoes"]}


def promo_parceiros(dentro, d, lidas, velho=None):
    """As promoções de parceiros (lojas, operadoras, bancos), numa busca na web só, pela IA Para pesquisar na
    internet. A IA que não busca na web: sem_busca; a que falhou: erro_ia, com as de antes."""
    base = {"em": settings.agora_iso(), "status": "erro_ia", "promocoes": (velho or {}).get("promocoes") or []}
    try:
        if settings.IA_MOCK:  # nos testes, a resposta da "busca" é a página <base>parceiros (sem ela, a IA simulada não busca)
            try:
                with investment_offers._abrir_url(PROMOS_BASE + "parceiros") as r:
                    dados = r.read(256 * 1024).decode("utf-8", "replace")
            except Exception:  # noqa: BLE001
                dados = '{"erro": "sem_busca"}'
            usage.registrar_uso("promocoes", "ai_task.simulada", 600, 400, 0, 0.5, "ok")
        else:
            payload = {"task_name": "GerencIA: Pesquisar promoções de parceiros na internet", "instructions": promotion_search.prompt_parceiros(dentro)}
            pesq = requests.ia_pesquisar(d, payload)  # Pelo CorrerIA, com o pesquisar
            dados = ((requests.ia_chamar("promocoes", payload, 0, pesquisar=pesq) or {}).get("service_response") or {}).get("data")
        parsed = prompts.extrair_json(dados) if dados is not None else None
        if not isinstance(parsed, dict):
            raise ValueError("A IA não devolveu resposta.")
        if parsed.get("erro"):
            return {**base, "status": "sem_busca", "promocoes": []}
        refs = {s["id"]: promotion_search.de_sempre((lidas.get(s["id"]) or {}).get("planos")) for s in dentro}
        return {**base, "status": "ok", "promocoes": promotion_search.limpar_parceiros(parsed, dentro, date.today(), refs)}
    except (home_assistant.ErroHA, ValueError) as e:
        settings.log("Promoções de parceiros:", e)
        return base


def _parceiros_velha(p, forcar=False, dias=1):
    """A busca dos parceiros, como a busca da IA: de 3 em 3 dias (ou A cada); a que falhou, depois de 6 horas."""
    if p and p.get("status") in ("ok", "sem_busca"):
        p = dict(p, status="ok", via="busca")
    return _promo_velha(p, forcar, dias)


def _lista_promos(c, dentro, vistas=None, paga=None):
    """As promoções que valem nos aparelhos: as das páginas oficiais e as de parceiros, sem repetir uma oficial."""
    lidas, vistas, paga = c.get("servicos") or {}, vistas or {}, paga or {}
    lista = []
    for s in dentro:
        l = lidas.get(s["id"]) or {}
        busca = l.get("via") == "busca"  # Achada pela busca da IA: o toque abre a página onde ela viu
        for x in promotion_search.valendo(l):
            pid = promotion_search.id_promo(s["id"], x)
            # A vista fora do site oficial abre a página dela
            lista.append({**{k: v for k, v in x.items() if k != "fonte"}, "id": pid, "servico": s["id"], "nome": s["nome"],
                          "url": x.get("fonte") or (busca and l.get("fonte")) or s["url"], "visto": vistas.get(pid, ""),
                          **({"paga": paga[s["id"]]} if s["id"] in paga else {}), **({"busca": True} if busca else {})})
    oficiais = {(x["servico"], x["preco"], x.get("meses") or 0) for x in lista}
    por_id = {s["id"]: s for s in dentro}
    for x in promotion_search.valendo(c.get("parceiros")):
        s = por_id.get(x.get("servico"))
        if not s or (s["id"], x.get("preco"), x.get("meses") or 0) in oficiais:
            continue
        pid = promotion_search.id_promo(s["id"] + ":p", x)
        lista.append({**{k: v for k, v in x.items() if k != "fonte"}, "id": pid, "servico": s["id"], "nome": s["nome"], "url": x.get("fonte") or s["url"],
                      "visto": vistas.get(pid, ""), "parceiro": True, **({"paga": paga[s["id"]]} if s["id"] in paga else {}),
                      **({} if x.get("onde") else {"busca": True})})
    return lista


def _promo_velha(p, forcar=False, dias=1):
    """Ler de novo? Passados os dias das oportunidades (1: num outro dia); a página que não abriu ou a IA que falhou,
    depois de 6 horas."""
    if forcar or not p or not p.get("em"):
        return True
    if p.get("via") == "busca":
        dias = max(dias, 3)  # A busca na web, de 3 em 3 dias (gasta mais a IA)
    if p.get("status") in ("ok", "sem_precos", "nao_confere", "busca_vazia"):
        try:
            return (date.today() - date.fromisoformat(str(p["em"])[:10])).days >= dias
        except ValueError:
            return True
    return investment_offers._idade_s(p["em"]) >= 6 * 3600


def _conferir_promos(forcar=False, avisar=False):
    try:
        d = store.ler()
        if not promos_on(d):
            return
        dentro, _ = promotion_search.servicos(promos_aparelhos(d)[0])
        lidas = dict(promos_ler().get("servicos") or {})
        parc = promos_ler().get("parceiros")
        velhos = [s for s in dentro if _promo_velha(lidas.get(s["id"]), forcar, promos_dias(d))]
        com_parc = bool(dentro) and _parceiros_velha(parc, forcar, promos_dias(d))
        total = len(velhos) + (1 if com_parc else 0)
        for i, s in enumerate(velhos):
            _promos_prog.update(atual=s["nome"], feitos=i, total=total)
            lidas[s["id"]] = ler_pagina_promo(s, d, lidas.get(s["id"]))
            settings.log("Promoções:", s["nome"], lidas[s["id"]]["status"], len(lidas[s["id"]]["promocoes"]))
        if com_parc:
            _promos_prog.update(atual="Promoções de parceiros", feitos=len(velhos), total=total)
            parc = promo_parceiros(dentro, d, lidas, parc)
            settings.log("Promoções de parceiros:", parc["status"], len(parc["promocoes"]))
        hoje = date.today().isoformat()
        with _trava_promos_arq:
            c = promos_ler()
            c["servicos"] = {k: v for k, v in lidas.items() if k in promotion_search.POR_ID}
            if parc:
                c["parceiros"] = parc
            vistas = c.get("vistas") or {}
            atuais = {promotion_search.id_promo(k, x) for k, v in c["servicos"].items() for x in promotion_search.valendo(v)}
            atuais |= {x["id"] for x in _lista_promos(c, dentro) if x.get("parceiro")}
            c["vistas"] = {k: vistas.get(k, hoje) for k in atuais}  # quando cada promoção apareceu
            c["em"] = settings.agora_iso()
            if avisar:
                c["dia"] = hoje
            promos_gravar(c)
    except Exception as e:  # noqa: BLE001
        settings.log("Promoções:", e)
    finally:
        _promos_prog.clear()
        _promos_conferindo.clear()
    if avisar:
        try:
            avisar_promos(store.ler())
        except Exception as e:  # noqa: BLE001
            settings.log("Aviso de promoções:", e)


def iniciar_promos(forcar=False, avisar=False, esperar=False):
    if not promos_on(store.ler()):
        return False
    with _trava_promos:
        if _promos_conferindo.is_set():
            return False
        _promos_conferindo.set()
    if esperar:
        _conferir_promos(forcar, avisar)
    else:
        threading.Thread(target=_conferir_promos, args=(forcar, avisar), daemon=True).start()
    return True


def promos_vez(d):
    """Na rotina das oportunidades: com o Avisar no celular delas, no Horário, todo dia ou a cada tantos dias, lê as
    páginas de novo e avisa (a última vez fica em "dia")."""
    if promos_on(d) and d["ajustes"]["op_aviso"] and investment_offers.hora_do_aviso_oport(d) and investment_offers.dia_do_aviso_oport(d, promos_ler().get("dia")):
        return iniciar_promos(forcar=True, avisar=True)
    return False


def promos_estado(d, disparar=True):
    """Para a tela: as promoções que valem nos seus aparelhos (da mais nova para a mais velha), a situação de cada
    assinatura e as que ficam de fora."""
    if not promos_on(d):
        return {"ligado": False}
    tem, inv = promos_aparelhos(d)
    dentro, fora = promotion_search.servicos(tem)
    c = promos_ler()
    lidas, vistas, paga = c.get("servicos") or {}, c.get("vistas") or {}, promotion_search.de_quem_paga(d)
    disparou = bool(disparar and (any(_promo_velha(lidas.get(s["id"]), dias=promos_dias(d)) for s in dentro)
                                  or (dentro and _parceiros_velha(c.get("parceiros"), dias=promos_dias(d)))) and iniciar_promos())
    servs = []
    for s in dentro:
        l = lidas.get(s["id"]) or {}
        servs.append({"id": s["id"], "nome": s["nome"], "tipo": s["tipo"], "url": s["url"], "status": l.get("status") or "pendente",
                      "em": l.get("em"), "promocoes": len(promotion_search.valendo(l)), **({"busca": True} if l.get("via") == "busca" else {})})
    lista = _lista_promos(c, dentro, vistas, paga)
    lista.sort(key=lambda x: (x["nome"], x["preco"]))
    lista.sort(key=lambda x: x["visto"] or "", reverse=True)  # as mais novas primeiro
    return {"ligado": True, "promocoes": lista, "servicos": servs, "fora": [s["nome"] for s in fora],
            "parceiros": (c.get("parceiros") or {}).get("status") or "pendente",
            "navegador": any((lidas.get(s["id"]) or {}).get("navegador") for s in dentro) and not page_browser.is_on(),
            "aparelhos": promotion_search.nomes_aparelhos(tem) if tem else [], "inventaria": inv,
            "conferindo": disparou or _promos_conferindo.is_set(), "atualizado": c.get("em"),
            **({"progresso": dict(_promos_prog)} if _promos_prog.get("total") else {})}


def promos_recentes(d, hoje=None):
    """As promoções que apareceram nos últimos 7 dias (os Avisos da Agora e do CronologIA)."""
    if not promos_on(d):
        return []
    limite = ((hoje or date.today()) - timedelta(days=PROMOS_NOVA_DIAS - 1)).isoformat()
    return [x for x in promos_estado(d, disparar=False)["promocoes"] if x["visto"] and x["visto"] >= limite]


def avisar_promos(d, silencioso=False):
    """Uma promoção nova vai para os celulares de Quem recebe das oportunidades (Avisar no celular), uma vez cada.
    silencioso: só anota."""
    aj = d["ajustes"]
    if not promos_on(d):
        return 0
    atuais = {x["id"]: x for x in promos_estado(d, disparar=False)["promocoes"]}
    with _trava_promos_arq:
        c = promos_ler()
        antes = c.get("avisadas") or {}
        novas = [x for k, x in atuais.items() if k not in antes]
        enviados = 0
        if novas and aj.get("op_aviso") is True and not silencioso:
            try:
                alvos = investment_offers._celulares_de(aj.get("op_para"))
            except Exception as e:  # noqa: BLE001
                settings.log("Aviso de promoções: não consegui ver as pessoas da casa:", e)
                return 0
            enviados = savings_tips.AVISOS.enviar(alvos, avisos.texto_promocoes([promotion_search.linha(x["nome"], x) for x in novas]),
                                     "gerencia-promocoes", grupo="gerencia-oportunidades", canal="Assinaturas em promoção",
                                     caminho="/promocoes") if alvos else 0
        avisadas = {k: antes.get(k) or date.today().isoformat() for k in atuais}
        if avisadas != antes:
            c["avisadas"] = avisadas
            promos_gravar(c)
    return enviados
