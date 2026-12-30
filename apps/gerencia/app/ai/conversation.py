"""A Conversa: as mensagens, o que ela vê e as mudanças que propõe."""
import time
from shared import only_once
from datetime import date

from services import calc
from ai import chat
from services import charts_gerencia as charts
from services import rate_opportunities
from services import promotion_search
from ai import prompts, reading, requests_gerencia as requests, usage
from data import store
from integrations import apps, bill_emails, home_assistant, unread_purchases
from services import investment_offers, promotions, savings_tips
import settings

# ---------------------------------------------------------------- conversar com a IA (o balão ao lado do microfone)

CHAT = chat.Conversation(lambda: store.DATABASE.read("conversa"), lambda c: store.DATABASE.write("conversa", c))


def chat_state():
    return {"mensagens": CHAT.read()}


def chat_actions(raw, d):
    """As ações que a IA propôs, limpas com as mesmas regras da leitura por IA (só fica o que o app consegue mostrar)."""
    a = {
        "lancamentos": prompts.ai_clean_cash({"itens": raw.get("lancamentos") or []}, d)[:30],
        "investimentos": prompts._contribution_without_balance(prompts.ai_clean({"itens": raw.get("investimentos") or []}, d))[:20],
        "pagar": chat.clear_payable(raw.get("pagar"), d),
    }
    # um investimento novo sem nome nem valor não é ação
    a["investimentos"] = [i for i in a["investimentos"] if i["existente"] or i["valor"] > 0 or i["aporte"] > 0]
    return {k: v for k, v in a.items() if v}


CHAT_MAX_FILE = 6


# Com a resposta perdida no caminho (o celular bloqueou com a IA pensando, a rede trocou), a tela manda de novo com o mesmo número, e a mensagem não
# entra em dobro na conversa nem vai duas vezes à IA
CHAT_ONE_TIME = only_once.Once()


def chat_send(body, user_id=None):
    return CHAT_ONE_TIME.make("chat", body.get("pedido"), lambda: _chat_send(body, user_id), lambda: {"mensagens": CHAT.read()})


def _chat_send(body, user_id):
    d = store.read_correctly()
    if not usage.is_ai_enabled(d):
        raise ValueError("A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações.")
    text = str(body.get("texto") or "").strip()[:chat.MAX_TEXT]
    # Fotos e PDF junto (Tirar foto, Escolher fotos, Escolher arquivo), como no Ler com IA (o PDF com senha abre com as cadastradas); só o nome fica
    # na conversa
    files = reading._attachments(body, CHAT_MAX_FILE, several_pdf=True)
    if not text and not files:
        raise ValueError("Escreva uma mensagem.")
    me = {"id": chat.uid(), "papel": "eu", "texto": text, "em": chat.now()}
    if body.get("fala"):
        me["fala"] = True
    if files:
        raws = body.get("anexos") if isinstance(body.get("anexos"), list) else [body.get("anexo") or {}]
        names = [str(a.get("nome") or "").strip()[:80] for a in raws if isinstance(a, dict) and a.get("b64")]
        me["anexos"] = [n or ("arquivo.pdf" if m == "application/pdf" else "foto.jpg") for n, (_, m) in zip(names + [""] * len(files), files)]
    history_log = [*CHAT.read(), me]
    manual = chat.of_manual(history_log, lambda: apps.what_is_enabled(d))  # «Como faço para…?»; nas outras perguntas, nada
    if settings.IA_MOCK:
        time.sleep(0.6)
        usage.record_usage("chat", "ai_task.simulada", 2000, 300, len(files), 0.6, "ok")
        raw = chat.mocked(text, d, attachments=len(files))
    elif files:
        instr = chat.instructions(d, history_log, body.get("tela"), body.get("aba"), user_id, attachments=len(files), assets=apps.assets_state(d), extras=chat_extras(d), of_manual=manual)
        try:
            raw = reading.ai_task(d, "chat", "GerencIA: Conversa por chat", instr, files, timeout=180)
        except home_assistant.HaError as e:
            raise ValueError(str(e)) from None
    else:
        payload = {"task_name": "GerencIA: Conversa por chat",
                   "instructions": chat.instructions(d, history_log, body.get("tela"), body.get("aba"), user_id, assets=apps.assets_state(d), extras=chat_extras(d), of_manual=manual)}
        ent = requests.ai_entity(d)
        if ent:
            payload["entity_id"] = ent
        try:
            res = requests.ai_call("chat", payload, 0, timeout=120)
        except home_assistant.HaError as e:
            raise ValueError(str(e)) from None
        raw = ((res or {}).get("service_response") or {}).get("data")
        if raw is None:
            raise ValueError("A IA não devolveu resposta.")
        if isinstance(raw, str):
            try:
                raw = prompts.extract_json(raw)
            except ValueError:
                pass  # respondeu só com texto: vale como resposta
    response, raw_ones = chat.separate(raw)
    actions = chat_actions(raw_ones, d) if raw_ones else {}
    ia = {"id": chat.uid(), "papel": "ia", "texto": response or ("Confira e confirme." if actions else "Não entendi. Pode dizer de outro jeito?"),
          "em": chat.now()}
    if actions:
        ia["acoes"] = actions
    paths = chat.MANUAL.paths(ia["texto"]) if manual else []  # as telas que a resposta diz: o botão Abrir
    if paths:
        ia["caminhos"] = paths
    return {"mensagens": CHAT.append(me, ia)}


def chart_signals(d, today=None):
    """Os sinais vermelhos dos Gráficos, para o agora (o Hoje do CorrerIA) e o resumo (as rondas e a Conversa); sem
    lançamentos no Caixa, nenhum."""
    if not d.get("lancamentos") and not d.get("recorrencias"):
        return []
    try:
        return charts.signals(d, today or date.today())
    except Exception as e:  # noqa: BLE001
        settings.log("Sinais dos gráficos:", e)
        return []


def chat_extras(d):
    """O que a tela mostra além dos dados, para a Conversa, o WhatsApp e o CorrerIA: as dicas de economia, as oportunidades de investimento
    e as assinaturas em promoção, cada uma só com a opção dela ligada. Sem buscar nada: só o que já foi conferido."""
    L = []
    try:
        if d["ajustes"].get("dicas") is not False:
            ds = savings_tips.valid_tips(d)
            if ds:
                L.append("Dicas de economia (pagar o plano anual; o quanto sobra por ano, já com o que o dinheiro renderia):")
                L += [f"- {x['nome']}: uns {calc.fmt_brl(x['real'])} por ano" for x in ds[:10]]
    except Exception as e:  # noqa: BLE001
        settings.log("Conversa (dicas):", e)
    try:
        av = rate_opportunities.rate(investment_offers.oport_all(d, investment_offers.oport_read()), d) if investment_offers.oport_on(d) else []
        if av:
            unit = {"pos": "% do CDI", "pre": "% ao ano", "ipca": "IPCA +"}
            L.append("Oportunidades de investimento (o rendimento como o de um CDB, antes do IR; * passa do que a pessoa quer):")
            for x in av[:12]:
                e = x["eq"]
                rate = f"IPCA + {calc.fmt_pct(e['valor'])}%" if e["grupo"] == "ipca" else f"{calc.fmt_pct(e['valor'])}{unit[e['grupo']]}"
                L.append(f"- {x.get('nome', '')}{' (' + x['fonte'] + ')' if x.get('fonte') else ''}: {rate}"
                         + (f", vence {x['vencimento']}" if x.get("vencimento") else "") + (" *" if x.get("passa") else ""))
    except Exception as e:  # noqa: BLE001
        settings.log("Conversa (oportunidades):", e)
    try:
        if promotions.promos_on(d):
            ps = promotions.promos_state(d, fire=False).get("promocoes") or []
            if ps:
                L.append("Assinaturas em promoção nos aparelhos da casa:")
                L += ["- " + promotion_search.row(x["nome"], x) + (f", até {x['ate']}" if x.get("ate") else "") for x in ps[:10]]
    except Exception as e:  # noqa: BLE001
        settings.log("Conversa (promoções):", e)
    try:  # Os sinais vermelhos dos Gráficos (a renda comprometida, o mês no vermelho, o cartão no limite)
        t = charts.signals_text(chart_signals(d))
        if t:
            L.append(t)
    except Exception as e:  # noqa: BLE001
        settings.log("Conversa (gráficos):", e)
    try:  # O aviso Fatura do e-mail para conferir da Agora
        es = bill_emails.pending_emails(d)
        if es:
            L.append(f"Faturas do e-mail esperando a conferência: {len(es)} ("
                     + "; ".join(str(x.get("de") or x.get("endereco") or "e-mail") for x in es[:5]) + ").")
        unread = len(unread_purchases.waiting(d))
        if unread:  # só a contagem: o texto do aviso não vai para a IA
            L.append(f"Avisos do banco que o GerencIA não entendeu e que a pessoa responde no Agora: {unread}.")
    except Exception as e:  # noqa: BLE001
        settings.log("Conversa (e-mails):", e)
    return "\n".join(L)
