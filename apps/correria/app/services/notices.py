"""Os avisos no celular: as rondas atrasadas, o resumo do dia e o recado."""
import http.client
import json
import os
import re
import threading
import time
import urllib.request
from datetime import datetime

from integrations import notify_correria as avisos
from integrations import house_assist
from services import data_panel as copias
from ai import ai_correria as ia
from ai import provider_apis
from services import rounds
from integrations import whatsapp
from ai import answer, mcp_server, screen_chat
import context
from data import store
from integrations import home_assistant, sensors
from services import config, round_steps, state
import settings


def _atrasados_para_tela(atras):
    """atrasados: os nomes (o cômodo ou, sem cômodo, a ronda); atrasados_de: [{ronda, onde}], para a tela saber de qual ronda é."""
    atras = atras or []
    return {"atrasados": [a["onde"] or a.get("nome") or "" for a in atras], "atrasados_de": [{"ronda": a.get("ronda", "casa"), "onde": a["onde"]} for a in atras]}


def texto_do_aviso(atras):
    """O texto do aviso (no sino e no celular): uma frase por ronda atrasada. Só a Ronda da casa: a frase de sempre."""
    frases, vistos = [], []
    for a in atras:
        if a.get("ronda", "casa") in vistos:
            continue
        rid = a.get("ronda", "casa")
        vistos.append(rid)
        grupo = [b for b in atras if b.get("ronda", "casa") == rid]
        if a["onde"]:
            f = texto_atrasados([b["onde"] for b in grupo], a.get("prazo") or config.ler_config()["ronda_prazos"].get(rid, 0))
            frases.append(f if rid == "casa" else f"{a.get('nome') or 'Ronda'}: {f[0].lower()}{f[1:]}")
        else:
            frases.append(f"{a.get('nome') or 'Ronda'}: " + ("ainda não foi feita." if a.get("dias") is None else f"sem fazer há mais de {a.get('prazo')} dias."))
    return " ".join(frases)


def _titulo_do_aviso(atras):
    return "Ronda da casa" if all(a.get("ronda", "casa") == "casa" for a in atras) else "Rondas"


def rondas_atrasadas(comodos, agora=None):
    """Os cômodos sem ronda há mais de ronda_dias (com o aviso ligado). Um cômodo que nunca teve ronda só conta depois da
    primeira ronda da casa: numa instalação nova não há do que avisar."""
    return round_steps.atrasadas_todas([{"id": "casa", "nome": rounds.RONDAS["casa"]["nome"], "onde": list(comodos)}], agora)


def conferir_rondas():
    """De hora em hora (e quando uma ronda acaba ou o prazo muda): guarda os atrasados para a tela e avisa no sino do Home
    Assistant (um aviso só, que muda com a lista e some quando não há mais nenhum)."""
    atras = round_steps.atrasadas_todas(round_steps.rondas_disponiveis() if context.FERR.tem() and config.rondas_ligadas() else [])
    antes = settings.ESTADO.get("rondas_atrasadas")
    settings.ESTADO["rondas_atrasadas"] = atras
    nomes = [(a["ronda"], a["onde"]) for a in atras]
    if not settings.TOKEN or nomes == [(a.get("ronda", "casa"), a["onde"]) for a in antes or []]:
        return atras
    if nomes:
        mcp_server._tentar(home_assistant.ha_post, "/services/persistent_notification/create",
                {"notification_id": "correria_ronda", "title": "CorrerIA · " + _titulo_do_aviso(atras), "message": texto_do_aviso(atras)})
    elif antes:
        mcp_server._tentar(home_assistant.ha_post, "/services/persistent_notification/dismiss", {"notification_id": "correria_ronda"})
    return atras


_celulares_cache = {"t": 0, "v": None}


def pessoas_com_celular(forcar=False):
    """As pessoas da casa com os celulares de cada uma (notify.mobile_app_*), guardadas por 60 s. Fora do Home Assistant, []."""
    if not settings.TOKEN:
        return []
    if not forcar and _celulares_cache["v"] is not None and time.time() - _celulares_cache["t"] < 60:
        return _celulares_cache["v"]
    v = avisos.pessoas(home_assistant.ha_get("/states"), home_assistant.ha_get("/services"), lambda m: home_assistant.ha_texto("/template", {"template": m}))
    _celulares_cache.update(t=time.time(), v=v)
    return v


def mandar_aviso(alvos, titulo, mensagem, tag, grupo="correria-rondas", canal="Rondas", abrir="", tela="", botoes=()):
    """Manda para estes celulares; devolve quantos o Home Assistant aceitou. O toque abre o app (/app/<slug>) ou, com abrir, uma tela dele
    (como /rondas); tela: uma tela do Home Assistant; botoes: os do BOTOES.novos."""
    n, url = 0, state.atalho()
    for alvo in alvos:
        try:
            corpo = avisos.corpo(titulo, mensagem, tag, tela or url and url + abrir, grupo=grupo, canal=canal)
            if botoes:
                corpo["data"]["actions"] = list(botoes)
            home_assistant.ha_post(f"/services/notify/{alvo}", corpo)
            n += 1
            settings.log(f"Aviso ({canal}) para {alvo}")
        except Exception as e:  # noqa: BLE001
            settings.log(f"Aviso ({canal}) para {alvo}:", e)
    return n


# O Resumo do dia e o da semana. No horário escolhido, a IA lê os apps só com as ferramentas de leitura (uma mudança proposta joga o resumo
# fora), e o texto vai para os celulares de quem recebe e, inteiro, para a Conversa de cada um. Pelo WhatsApp não vai: a regra das 24 horas
# da Meta. É um resumo para a casa toda: uma chamada à IA por dia, e mais uma aos domingos.
RESUMOS_ARQ = os.path.join(settings.DATA_DIR, "resumos.json")
_SO_LER = ("Só leia: não proponha mudança nenhuma e não faça pergunta. Pule o assunto sem nada e o módulo que não respondeu, sem dizer que pulou. "
           "Sem saudação. Uma linha curta por assunto, começando pelo que pede uma ação.")
PEDIDOS_RESUMO = {
    "dia": ("Monte o resumo de hoje da casa, com as ferramentas que houver: os compromissos e os remédios de hoje, as tarefas que vencem hoje ou estão "
            "atrasadas, as contas que vencem hoje ou nos próximos 3 dias, a previsão do tempo de hoje, os consumíveis que acabam nos próximos 7 dias e "
            "os gastos fora do padrão do mês. " + _SO_LER + " Até 8 linhas. Sem nada em nenhum assunto, responda só «Dia livre: nada para hoje.»"),
    "semana": ("Monte o resumo da semana da casa, com as ferramentas que houver: os gastos do mês contra o mês anterior e o que está fora do padrão, as "
               "contas dos próximos 7 dias, as tarefas atrasadas e as paradas há mais de 30 dias, os compromissos dos próximos 7 dias, o placar das "
               "rotinas, os consumíveis que acabam nos próximos 7 dias e a energia de ontem contra o dia anterior. " + _SO_LER
               + " Até 10 linhas. Sem nada em nenhum assunto, responda só «Semana tranquila: nada pendente.»")}
RESUMO_APPS = {"cronologia", "resolvia", "gerencia", "inventario", "casa"}  # Os apps dos assuntos do resumo (tool_scope.py)
TITULO_MODELO = "✨ Modelo novo de IA"
TITLE_LEAVING = "⏳ Um modelo de IA vai sair do ar"


def _meu_celular(usuario):
    """Quem está na tela, para o Testar no meu celular; ValueError sem a pessoa ou sem o celular."""
    eu = next((p for p in pessoas_com_celular(True) if usuario and p["usuario"] == usuario), None)
    if not eu:
        raise ValueError("Você não é uma pessoa da casa no Home Assistant.")
    if not eu["celulares"]:
        raise ValueError("Nenhum celular seu recebe os avisos.")
    return eu


TITULOS_RESUMO = {"dia": "☀️ Resumo do dia", "semana": "🗓️ Resumo da semana"}
# O aviso do dia que falhou na hora (a IA ou o Home Assistant fora do ar) vai de novo a cada 10 minutos, por até 2 horas
DE_NOVO_CADA, DE_NOVO_ATE = 600, 7200


def tentativa(antes, agora):
    """A tentativa de hoje do aviso do dia: {dia, desde, em} e o que mais antes (a última que falhou) guardou; None enquanto
    não passam os 10 minutos dela."""
    hoje, t = agora.strftime("%Y-%m-%d"), agora.timestamp()
    if not isinstance(antes, dict) or antes.get("dia") != hoje:
        return {"dia": hoje, "desde": t, "em": t}
    return dict(antes, em=t) if t - antes["em"] >= DE_NOVO_CADA else None


def gerar_resumo(tipo):
    """O texto do resumo, pela IA com as ferramentas; None sem app com ferramentas ou sem a resposta da IA, e "" com uma
    resposta que não serve (propôs uma mudança)."""
    if not context.FERR.tem():
        return None
    settings.CANAL.tipo = "resumo"
    try:
        info = {}
        motor = answer.motor_conversa("resumo")  # Com o Claude ou o Gemini direto, o Resumo também vai por ele
        r = context.AGENTE.responder([{"papel": "eu", "texto": PEDIDOS_RESUMO[tipo]}], {"id": "", "nome": "a casa"}, "correria", "CorrerIA",
                             foco=RESUMO_APPS, info=info, **({"motor": motor} if motor else {}))
        answer.anotar_pedido(info)
    except (ia.ErroIA, provider_apis.ErroProvedor) as e:
        settings.log(f"Resumo ({tipo}): a IA não respondeu:", e.tecnico)
        return None
    texto = whatsapp.para_whatsapp(str(r.get("resposta") or "")).strip()
    if r.get("pendente") or not texto or texto in ia.NAO_DEU:
        settings.log(f"Resumo ({tipo}): a resposta da IA não serve (propôs uma mudança ou veio vazia).")
        return "" if r.get("pendente") else None
    return texto[:1500]


def entregar_resumo(tipo, texto, gente, foram=None):
    """O resumo na Conversa de cada pessoa e nos celulares dela; quantos avisos saíram. foram: quem já recebeu numa tentativa anterior (a
    pessoa, na Conversa, e cada celular); quem recebe agora entra nela."""
    foram, n = [] if foram is None else foram, 0
    for p in gente:
        if p.get("usuario") and f"{tipo} {p['id']}" not in foram:
            foram.append(f"{tipo} {p['id']}")
            try:
                screen_chat._acrescentar_tela(p["usuario"], screen_chat._ABERTA, [{"papel": "ia", "texto": f"*{TITULOS_RESUMO[tipo].split(' ', 1)[1]}*\n{texto}", "em": settings.agora_iso(),
                                                           "app": "CorrerIA", "app_id": "_ia", "resumo": tipo}])
            except copias.ErroDados as e:  # as conversas não abrem: o celular recebe assim mesmo
                settings.log("Resumo:", e)
        for cel in p["celulares"]:
            if f"{tipo} {cel}" not in foram and mandar_aviso([cel], TITULOS_RESUMO[tipo], texto.replace("*", ""), "correria-resumo-" + tipo, grupo="correria-resumo", canal="Resumo"):
                foram.append(f"{tipo} {cel}")
                n += 1
    return n


def avisar_resumo(agora=None):
    """Uma vez por dia, a partir do horário escolhido: o Resumo do dia e, aos domingos, o da semana. Devolve quantos avisos saíram (None:
    desligado, não era a hora ou já foi hoje). O dia só fica feito depois de mandar; na falha, tenta de novo com o texto que a IA já
    escreveu e só para quem não recebeu."""
    c = config.ler_config()
    agora = agora or datetime.now()
    hoje = agora.strftime("%Y-%m-%d")
    tipos = (["dia"] if c["resumo"] else []) + (["semana"] if c["resumo_semana"] and agora.weekday() == 6 else [])
    if not settings.TOKEN or not c["ia_on"] or not tipos or not c["resumo_para"] or agora.strftime("%H:%M") < c["resumo_hora"] or settings.ESTADO.get("resumo_dia") == hoje:
        return None
    d = store.ler_json(RESUMOS_ARQ)
    if d.get("dia") == hoje:  # o app reiniciou depois de mandar
        settings.ESTADO["resumo_dia"] = hoje
        return None
    t = tentativa(d.get("tentando"), agora)
    if not t:
        return None
    textos, foram = t.setdefault("textos", {}), t.setdefault("foram", [])
    store.gravar_arquivo(RESUMOS_ARQ, json.dumps({**d, "tentando": t}))  # antes de chamar a IA: um erro no meio espera os 10 minutos
    n, falta, novo = 0, False, False
    try:
        gente = [p for p in pessoas_com_celular(True) if p["id"] in c["resumo_para"]]
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log("Resumo: não consegui ver os celulares das pessoas:", e)
        gente, falta = [], True
    for tipo in tipos if gente else []:
        try:
            if textos.get(tipo) is None:
                textos[tipo] = gerar_resumo(tipo)
                if tipo == "dia" and textos[tipo]:  # O sensor do Resumo do dia (a hora e o texto)
                    d.update(em=datetime.now().astimezone().isoformat(timespec="seconds"), texto=textos[tipo])
                    novo = True
            if textos[tipo]:
                n += entregar_resumo(tipo, textos[tipo], gente, foram)
        except Exception as e:  # noqa: BLE001 - o que ninguém previu também é uma falha: as 2 horas valem, e não o dia inteiro
            settings.log(f"Resumo ({tipo}): não deu certo:", repr(e))
            falta = True
        falta = falta or textos.get(tipo) is None or bool(textos[tipo]) and any(f"{tipo} {cel}" not in foram for p in gente for cel in p["celulares"])
    if falta and t["em"] - t["desde"] < DE_NOVO_ATE:
        d["tentando"] = t
    else:
        settings.ESTADO["resumo_dia"] = d["dia"] = hoje
        d.pop("tentando", None)
    store.gravar_arquivo(RESUMOS_ARQ, json.dumps(d))
    if novo:
        threading.Thread(target=sensors.publicar_sensores, daemon=True).start()
    return n


def testar_resumo(usuario):
    """O Testar no meu celular: o resumo de hoje, montado agora, só para quem está na tela."""
    eu = _meu_celular(usuario)
    texto = gerar_resumo("dia")
    if not texto:
        raise ValueError("A IA não montou o resumo agora. Confira se há um módulo ligado e a IA do Home Assistant, e tente de novo.")
    if not entregar_resumo("dia", texto, [eu]):
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"ok": True, "celulares": len(eu["celulares"]), "texto": texto}


TODOS_RE = re.compile(r"^(todos|todas|todo mundo|a casa toda|a casa|geral)$")


def mandar_recado(para, mensagem, pessoa=None):
    """A casa_avisar: um recado para os celulares de uma pessoa da casa (ou de todos, menos de quem manda). casa.ErroCasa diz o que não vale
    (a pessoa que não existe, sem celular)."""
    try:
        gente = pessoas_com_celular()
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        raise house_assist.ErroCasa("Não consegui ver as pessoas da casa no Home Assistant.") from e
    de = str((pessoa or {}).get("nome") or "").strip()
    alvo = house_assist.dobrar(para).strip()
    if TODOS_RE.match(alvo):
        quem = [p for p in gente if p["celulares"] and p["id"] != (pessoa or {}).get("id")]
        if not quem:
            raise house_assist.ErroCasa("Nenhuma outra pessoa da casa tem celular para receber avisos.")
    else:
        quem = [p for p in gente if house_assist.dobrar(p["nome"]).strip() == alvo] or [p for p in gente if house_assist.dobrar(p["nome"]).split()[:1] == [alvo]]
        if not quem:
            raise house_assist.ErroCasa(f"{para} não é uma pessoa da casa. As pessoas: {', '.join(p['nome'] for p in gente) or 'nenhuma'}.")
        if not quem[0]["celulares"]:
            raise house_assist.ErroCasa(f"{quem[0]['nome']} não tem celular para receber avisos.")
        quem = quem[:1]
    foram = []
    for p in quem:
        n = 0
        for alvo_ in p["celulares"]:
            try:
                home_assistant.ha_post(f"/services/notify/{alvo_}", avisos.corpo("💬 Recado" + (f" de {de}" if de else ""), mensagem, f"correria-recado-{int(time.time())}", state.atalho(),
                                                                 grupo="correria-recados", canal="Recados"))
                n += 1
            except Exception as e:  # noqa: BLE001
                settings.log(f"Recado para {alvo_}:", e)
        if n:
            foram.append(p["nome"])
    if not foram:
        raise house_assist.ErroCasa("O Home Assistant não aceitou o recado.")
    settings.log(f"Recado{' de ' + de if de else ''} para {', '.join(foram)}")
    return f"Recado enviado para {' e '.join(foram)}: «{mensagem}»."


def texto_atrasados(nomes, dias):
    return ((f"{nomes[0]} está" if len(nomes) == 1 else f"{len(nomes)} cômodos estão") + f" sem ronda há mais de {dias} dias"
            + ("." if len(nomes) == 1 else ": " + ", ".join(nomes[:8]) + ("…" if len(nomes) > 8 else ".")))


def avisar_rondas(agora=None):
    """Uma vez por dia, a partir do horário escolhido: se há cômodo atrasado, avisa os celulares de quem recebe. Devolve quantos avisos saíram (None:
    não era a hora, ou já foi hoje). Nenhum saiu (o Home Assistant fora do ar)? Tenta de novo, como o Resumo."""
    c = config.ler_config()
    agora = agora or datetime.now()
    hoje = agora.strftime("%Y-%m-%d")
    if not settings.TOKEN or not config.rondas_ligadas(c) or not any(c["ronda_prazos"].values()) or not c["ronda_aviso"] or not c["ronda_para"] or agora.strftime("%H:%M") < c["ronda_hora"] or settings.ESTADO.get("ronda_avisado") == hoje:
        return None
    if store.ler_json(settings.RONDAS_ARQ).get("avisado") == hoje:  # o app reiniciou depois de avisar
        settings.ESTADO["ronda_avisado"] = hoje
        return None
    t = tentativa(settings.ESTADO.get("ronda_tentando"), agora)
    if not t:
        return None
    settings.ESTADO["ronda_tentando"] = t
    atras = conferir_rondas()
    n, falhou = 0, False
    if atras:
        try:
            alvos = [cel for p in pessoas_com_celular(True) if p["id"] in c["ronda_para"] for cel in p["celulares"]]
            n = mandar_aviso(list(dict.fromkeys(alvos)), "🧭 " + _titulo_do_aviso(atras), texto_do_aviso(atras), "correria-ronda")
            falhou = not n  # também sem celular nenhum: o Home Assistant que acabou de ligar ainda não os conhece
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            settings.log("Aviso das rondas: não consegui ver os celulares das pessoas:", e)
            falhou = True
    if falhou and t["em"] - t["desde"] < DE_NOVO_ATE:
        return 0
    settings.ESTADO.update(ronda_avisado=hoje, ronda_tentando=None)
    with round_steps.TRAVA_RONDAS:
        d = store.ler_json(settings.RONDAS_ARQ)
        store.gravar_arquivo(settings.RONDAS_ARQ, {"historico": d.get("historico") if isinstance(d.get("historico"), list) else [], "avisado": hoje})
    return n


def testar_aviso_ronda(usuario):
    """O Testar no meu celular: um aviso de exemplo para os celulares de quem está na tela."""
    eu = _meu_celular(usuario)
    if not mandar_aviso(eu["celulares"], "🧭 Ronda da casa", "Teste: é assim que chega o aviso de cômodo sem ronda.", "correria-ronda-teste"):
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"ok": True, "celulares": len(eu["celulares"])}


def testar_aviso_modelo(usuario):
    """O mesmo, do aviso de modelo novo."""
    eu = _meu_celular(usuario)
    if not mandar_aviso(eu["celulares"], TITULO_MODELO, "Teste: é assim que chega o aviso de modelo novo.", "correria-modelo-teste", grupo="correria-modelo", canal="Modelos de IA", abrir="/modelos"):
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"ok": True, "celulares": len(eu["celulares"])}
