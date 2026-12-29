"""A Conversa: as mensagens, o que ela vê e as mudanças que propõe."""
import time
from shared import only_once
from datetime import date

from services import calc
from ai import chat
from services import charts_gerencia as graficos
from services import rate_opportunities
from services import promotion_search
from ai import prompts, reading, requests_gerencia as requests, usage
from data import store
from integrations import apps, bill_emails, home_assistant, unread_purchases
from services import investment_offers, promotions, savings_tips
import settings

# ---------------------------------------------------------------- conversar com a IA (o balão ao lado do microfone)

CHAT = chat.Conversa(lambda: store.BANCO.ler("conversa"), lambda c: store.BANCO.gravar("conversa", c))


def chat_estado():
    return {"mensagens": CHAT.ler()}


def chat_acoes(cruas, d):
    """As ações que a IA propôs, limpas com as mesmas regras da leitura por IA (só fica o que o app consegue mostrar)."""
    a = {
        "lancamentos": prompts.ia_limpar_caixa({"itens": cruas.get("lancamentos") or []}, d)[:30],
        "investimentos": prompts._aporte_sem_saldo(prompts.ia_limpar({"itens": cruas.get("investimentos") or []}, d))[:20],
        "pagar": chat.limpar_pagar(cruas.get("pagar"), d),
    }
    # um investimento novo sem nome nem valor não é ação
    a["investimentos"] = [i for i in a["investimentos"] if i["existente"] or i["valor"] > 0 or i["aporte"] > 0]
    return {k: v for k, v in a.items() if v}


CHAT_MAX_ARQ = 6


# Com a resposta perdida no caminho (o celular bloqueou com a IA pensando, a rede trocou), a tela manda de novo com o mesmo número, e a mensagem não
# entra em dobro na conversa nem vai duas vezes à IA
CHAT_UMA_VEZ = only_once.UmaVez()


def chat_enviar(corpo, usuario=None):
    return CHAT_UMA_VEZ.fazer("chat", corpo.get("pedido"), lambda: _chat_enviar(corpo, usuario), lambda: {"mensagens": CHAT.ler()})


def _chat_enviar(corpo, usuario):
    d = store.ler_certo()
    if not usage.ia_ligada(d):
        raise ValueError("A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações.")
    texto = str(corpo.get("texto") or "").strip()[:chat.MAX_TEXTO]
    # Fotos e PDF junto (Tirar foto, Escolher fotos, Escolher arquivo), como no Ler com IA (o PDF com senha abre com as cadastradas); só o nome fica
    # na conversa
    arquivos = reading._anexos(corpo, CHAT_MAX_ARQ, varios_pdf=True)
    if not texto and not arquivos:
        raise ValueError("Escreva uma mensagem.")
    eu = {"id": chat.uid(), "papel": "eu", "texto": texto, "em": chat.agora()}
    if corpo.get("fala"):
        eu["fala"] = True
    if arquivos:
        crus = corpo.get("anexos") if isinstance(corpo.get("anexos"), list) else [corpo.get("anexo") or {}]
        nomes = [str(a.get("nome") or "").strip()[:80] for a in crus if isinstance(a, dict) and a.get("b64")]
        eu["anexos"] = [n or ("arquivo.pdf" if m == "application/pdf" else "foto.jpg") for n, (_, m) in zip(nomes + [""] * len(arquivos), arquivos)]
    historico = [*CHAT.ler(), eu]
    manual = chat.do_manual(historico, lambda: apps.o_que_esta_ligado(d))  # «Como faço para…?»; nas outras perguntas, nada
    if settings.IA_MOCK:
        time.sleep(0.6)
        usage.registrar_uso("chat", "ai_task.simulada", 2000, 300, len(arquivos), 0.6, "ok")
        bruto = chat.simulado(texto, d, anexos=len(arquivos))
    elif arquivos:
        instr = chat.instrucoes(d, historico, corpo.get("tela"), corpo.get("aba"), usuario, anexos=len(arquivos), bens=apps.bens_estado(d), extras=chat_extras(d), do_manual=manual)
        try:
            bruto = reading.ia_tarefa(d, "chat", "GerencIA: Conversa por chat", instr, arquivos, timeout=180)
        except home_assistant.ErroHA as e:
            raise ValueError(str(e)) from None
    else:
        payload = {"task_name": "GerencIA: Conversa por chat",
                   "instructions": chat.instrucoes(d, historico, corpo.get("tela"), corpo.get("aba"), usuario, bens=apps.bens_estado(d), extras=chat_extras(d), do_manual=manual)}
        ent = requests.ia_ent(d)
        if ent:
            payload["entity_id"] = ent
        try:
            res = requests.ia_chamar("chat", payload, 0, timeout=120)
        except home_assistant.ErroHA as e:
            raise ValueError(str(e)) from None
        bruto = ((res or {}).get("service_response") or {}).get("data")
        if bruto is None:
            raise ValueError("A IA não devolveu resposta.")
        if isinstance(bruto, str):
            try:
                bruto = prompts.extrair_json(bruto)
            except ValueError:
                pass  # respondeu só com texto: vale como resposta
    resposta, cruas = chat.separar(bruto)
    acoes = chat_acoes(cruas, d) if cruas else {}
    ia = {"id": chat.uid(), "papel": "ia", "texto": resposta or ("Confira e confirme." if acoes else "Não entendi. Pode dizer de outro jeito?"),
          "em": chat.agora()}
    if acoes:
        ia["acoes"] = acoes
    caminhos = chat.MANUAL.caminhos(ia["texto"]) if manual else []  # as telas que a resposta diz: o botão Abrir
    if caminhos:
        ia["caminhos"] = caminhos
    return {"mensagens": CHAT.acrescentar(eu, ia)}


def sinais_graficos(d, hoje=None):
    """Os sinais vermelhos dos Gráficos, para o agora (o Hoje do CorrerIA) e o resumo (as rondas e a Conversa); sem
    lançamentos no Caixa, nenhum."""
    if not d.get("lancamentos") and not d.get("recorrencias"):
        return []
    try:
        return graficos.sinais(d, hoje or date.today())
    except Exception as e:  # noqa: BLE001
        settings.log("Sinais dos gráficos:", e)
        return []


def chat_extras(d):
    """O que a tela mostra além dos dados, para a Conversa, o WhatsApp e o CorrerIA: as dicas de economia, as oportunidades de investimento
    e as assinaturas em promoção, cada uma só com a opção dela ligada. Sem buscar nada: só o que já foi conferido."""
    L = []
    try:
        if d["ajustes"].get("dicas") is not False:
            ds = savings_tips.dicas_que_valem(d)
            if ds:
                L.append("Dicas de economia (pagar o plano anual; o quanto sobra por ano, já com o que o dinheiro renderia):")
                L += [f"- {x['nome']}: uns {calc.fmt_brl(x['real'])} por ano" for x in ds[:10]]
    except Exception as e:  # noqa: BLE001
        settings.log("Conversa (dicas):", e)
    try:
        av = rate_opportunities.avaliar(investment_offers.oport_todas(d, investment_offers.oport_ler()), d) if investment_offers.oport_on(d) else []
        if av:
            un = {"pos": "% do CDI", "pre": "% ao ano", "ipca": "IPCA +"}
            L.append("Oportunidades de investimento (o rendimento como o de um CDB, antes do IR; * passa do que a pessoa quer):")
            for x in av[:12]:
                e = x["eq"]
                taxa = f"IPCA + {calc.fmt_pct(e['valor'])}%" if e["grupo"] == "ipca" else f"{calc.fmt_pct(e['valor'])}{un[e['grupo']]}"
                L.append(f"- {x.get('nome', '')}{' (' + x['fonte'] + ')' if x.get('fonte') else ''}: {taxa}"
                         + (f", vence {x['vencimento']}" if x.get("vencimento") else "") + (" *" if x.get("passa") else ""))
    except Exception as e:  # noqa: BLE001
        settings.log("Conversa (oportunidades):", e)
    try:
        if promotions.promos_on(d):
            ps = promotions.promos_estado(d, disparar=False).get("promocoes") or []
            if ps:
                L.append("Assinaturas em promoção nos aparelhos da casa:")
                L += ["- " + promotion_search.linha(x["nome"], x) + (f", até {x['ate']}" if x.get("ate") else "") for x in ps[:10]]
    except Exception as e:  # noqa: BLE001
        settings.log("Conversa (promoções):", e)
    try:  # Os sinais vermelhos dos Gráficos (a renda comprometida, o mês no vermelho, o cartão no limite)
        t = graficos.texto_sinais(sinais_graficos(d))
        if t:
            L.append(t)
    except Exception as e:  # noqa: BLE001
        settings.log("Conversa (gráficos):", e)
    try:  # O aviso Fatura do e-mail para conferir da Agora
        es = bill_emails.emails_pendentes(d)
        if es:
            L.append(f"Faturas do e-mail esperando a conferência: {len(es)} ("
                     + "; ".join(str(x.get("de") or x.get("endereco") or "e-mail") for x in es[:5]) + ").")
        unread = len(unread_purchases.waiting(d))
        if unread:  # só a contagem: o texto do aviso não vai para a IA
            L.append(f"Avisos do banco que o GerencIA não entendeu e que a pessoa responde no Agora: {unread}.")
    except Exception as e:  # noqa: BLE001
        settings.log("Conversa (e-mails):", e)
    return "\n".join(L)
