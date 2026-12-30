"""As agendas do Google e da Microsoft e as planilhas."""
import threading
import time
import urllib.request

from integrations import gov_mailbox
import context
from integrations import home_assistant
from services import config, government_emails, state
import settings


def site_calendars(accounts):
    """Leva à ponte do site as agendas escolhidas (contas), ou só pergunta (None). None: aqui é o Home Assistant, que não tem este endereço."""
    if not settings.TOKEN:
        return None
    try:
        return home_assistant.ha_get("/correria/agendas") if accounts is None else home_assistant.ha_post("/correria/agendas", {"contas": accounts})
    except urllib.error.HTTPError as e:
        e.close()
        if e.code == 404:
            return None
        raise


def google_get(p):
    if not config.load_config()["planilhas_on"]:
        raise ValueError("As Listas em planilhas estão desligadas.")
    if p == "/api/google/blocos":  # os blocos do MemorIA, para escolher quais viram documento
        return {"blocos": context.PLAN.blocks()}
    raise LookupError("Não achei.")


def google_post(p, c):
    """Configurações › Integrações › Conta do Google. Os erros voltam em frases (GoogleError e ListError são ValueError)."""
    if p == "/api/google/sair":
        context.GOOGLE.leave()
        context.CALENDARS.take()
        return state.app_state()
    all_lists, emails = config.load_config()["planilhas_on"], context.EMAILS.choices()["on"]
    if not all_lists and p in ("/api/google/escolher", "/api/google/quando", "/api/google/atualizar"):
        raise ValueError("As Listas em planilhas estão desligadas.")
    if not all_lists and not emails and not context.CALENDARS.enabled("google"):  # O login serve a todas as chaves do cartão
        raise ValueError("Ligue antes uma parte da Conta do Google." if context.CALENDARS.is_available else "Ligue antes as Listas em planilhas ou os E-mails do governo.")
    if p == "/api/google/cliente":
        context.GOOGLE.save_client(c.get("client_id"), c.get("client_secret"))
    elif p == "/api/google/outro":  # um ID só daqui, no lugar do do Gemini Notebook (ou voltar ao dele)
        context.GOOGLE.use_other(c.get("on") is True)
    elif p == "/api/google/esquecer":  # o ID e a chave secreta escritos aqui, com o login
        context.GOOGLE.forget()
    elif p == "/api/google/login":
        return {"url": context.GOOGLE.login_address([*([gov_mailbox.READ] if emails else []), *context.CALENDARS.scopes("google")])}
    elif p == "/api/google/concluir":
        context.GOOGLE.complete_login(c.get("endereco"))
        context.PLAN.ask_for()  # as que já estavam escolhidas (um login que tinha vencido) vão agora
        if context.GOOGLE.allows(gov_mailbox.READ):  # quem desmarcou a caixa do Gmail vê na tela o que falta
            government_emails.search_emails()
        context.CALENDARS.entered("google")
    elif p == "/api/google/escolher":
        if not isinstance(c.get("on"), bool):
            raise ValueError("Ligado ou desligado.")
        context.PLAN.choose(c.get("chave"), c["on"], c.get("nome"))
    elif p == "/api/google/quando":
        context.PLAN.when(c)
    elif p == "/api/google/atualizar":
        context.PLAN.ask_for([c["chave"]] if c.get("chave") else None)
    else:
        raise LookupError("Não achei.")
    return state.app_state()


def calendars_post(p, c):
    """As chaves do Google Agenda, do Google Tasks e do Outlook, quais aparecem e o Atualizar agora."""
    if p == "/api/agendas/mudar":
        context.CALENDARS.do_change(c)
    elif p == "/api/agendas/atualizar":
        context.CALENDARS.refresh(c.get("qual"))
    else:
        raise LookupError("Não achei.")
    return state.app_state()


def outlook_post(p, c):
    """Configurações › Integrações › Conta do Outlook: o ID do aplicativo e o login pelo código."""
    if p == "/api/outlook/sair":
        context.MICROSOFT.leave()
        context.CALENDARS.take()
        return state.app_state()
    if p == "/api/outlook/cancelar":
        context.MICROSOFT.cancel()
        return state.app_state()
    if not context.CALENDARS.enabled("outlook"):
        raise ValueError("Ligue antes a Agenda do Outlook.")
    if p == "/api/outlook/cliente":
        context.MICROSOFT.save_client(c.get("client_id"))
    elif p == "/api/outlook/esquecer":
        context.MICROSOFT.forget()
        context.CALENDARS.take()
    elif p == "/api/outlook/login":
        request = context.MICROSOFT.ask_code()
        threading.Thread(target=context.MICROSOFT.wait, args=(request, lambda: context.CALENDARS.entered("outlook")), daemon=True).start()
    else:
        raise LookupError("Não achei.")
    return state.app_state()


def calendars_loop():
    """De minuto em minuto, leva ao site o acesso e as escolhidas."""
    while True:
        try:
            context.CALENDARS.back()
        except Exception as e:  # noqa: BLE001
            settings.log("Agendas de fora:", e)
        time.sleep(60)


def spreadsheets_loop():
    """De minuto em minuto, as planilhas da hora marcada e as que esperam para tentar de novo."""
    while True:
        try:
            context.PLAN.iteration()
        except Exception as e:  # noqa: BLE001
            settings.log("Conta do Google:", e)
        time.sleep(60)
