"""As agendas do Google e da Microsoft e as planilhas."""
import threading
import time
import urllib.request

from integrations import gov_mailbox
import context
from integrations import home_assistant
from services import config, government_emails, state
import settings


def site_agendas(contas):
    """Leva à ponte do site as agendas escolhidas (contas), ou só pergunta (None). None: aqui é o Home Assistant, que não tem este endereço."""
    if not settings.TOKEN:
        return None
    try:
        return home_assistant.ha_get("/correria/agendas") if contas is None else home_assistant.ha_post("/correria/agendas", {"contas": contas})
    except urllib.error.HTTPError as e:
        e.close()
        if e.code == 404:
            return None
        raise


def google_get(p):
    if not config.ler_config()["planilhas_on"]:
        raise ValueError("As Listas em planilhas estão desligadas.")
    if p == "/api/google/blocos":  # os blocos do MemorIA, para escolher quais viram documento
        return {"blocos": context.PLAN.blocos()}
    raise LookupError("Não achei.")


def google_post(p, c):
    """Configurações › Integrações › Conta do Google. Os erros voltam em frases (ErroGoogle e ErroLista são ValueError)."""
    if p == "/api/google/sair":
        context.GOOGLE.sair()
        context.AGENDAS.levar()
        return state.estado()
    listas, emails = config.ler_config()["planilhas_on"], context.EMAILS.escolhas()["on"]
    if not listas and p in ("/api/google/escolher", "/api/google/quando", "/api/google/atualizar"):
        raise ValueError("As Listas em planilhas estão desligadas.")
    if not listas and not emails and not context.AGENDAS.ligados("google"):  # O login serve a todas as chaves do cartão
        raise ValueError("Ligue antes uma parte da Conta do Google." if context.AGENDAS.disponivel else "Ligue antes as Listas em planilhas ou os E-mails do governo.")
    if p == "/api/google/cliente":
        context.GOOGLE.salvar_cliente(c.get("client_id"), c.get("client_secret"))
    elif p == "/api/google/outro":  # um ID só daqui, no lugar do do Gemini Notebook (ou voltar ao dele)
        context.GOOGLE.usar_outro(c.get("on") is True)
    elif p == "/api/google/esquecer":  # o ID e a chave secreta escritos aqui, com o login
        context.GOOGLE.esquecer()
    elif p == "/api/google/login":
        return {"url": context.GOOGLE.endereco_login([*([gov_mailbox.LER] if emails else []), *context.AGENDAS.escopos("google")])}
    elif p == "/api/google/concluir":
        context.GOOGLE.concluir_login(c.get("endereco"))
        context.PLAN.pedir()  # as que já estavam escolhidas (um login que tinha vencido) vão agora
        if context.GOOGLE.permite(gov_mailbox.LER):  # quem desmarcou a caixa do Gmail vê na tela o que falta
            government_emails.procurar_emails()
        context.AGENDAS.entrou("google")
    elif p == "/api/google/escolher":
        if not isinstance(c.get("on"), bool):
            raise ValueError("Ligado ou desligado.")
        context.PLAN.escolher(c.get("chave"), c["on"], c.get("nome"))
    elif p == "/api/google/quando":
        context.PLAN.quando(c)
    elif p == "/api/google/atualizar":
        context.PLAN.pedir([c["chave"]] if c.get("chave") else None)
    else:
        raise LookupError("Não achei.")
    return state.estado()


def agendas_post(p, c):
    """As chaves do Google Agenda, do Google Tasks e do Outlook, quais aparecem e o Atualizar agora."""
    if p == "/api/agendas/mudar":
        context.AGENDAS.mudar(c)
    elif p == "/api/agendas/atualizar":
        context.AGENDAS.atualizar(c.get("qual"))
    else:
        raise LookupError("Não achei.")
    return state.estado()


def outlook_post(p, c):
    """Configurações › Integrações › Conta do Outlook: o ID do aplicativo e o login pelo código."""
    if p == "/api/outlook/sair":
        context.MICROSOFT.sair()
        context.AGENDAS.levar()
        return state.estado()
    if p == "/api/outlook/cancelar":
        context.MICROSOFT.cancelar()
        return state.estado()
    if not context.AGENDAS.ligados("outlook"):
        raise ValueError("Ligue antes a Agenda do Outlook.")
    if p == "/api/outlook/cliente":
        context.MICROSOFT.salvar_cliente(c.get("client_id"))
    elif p == "/api/outlook/esquecer":
        context.MICROSOFT.esquecer()
        context.AGENDAS.levar()
    elif p == "/api/outlook/login":
        pedido = context.MICROSOFT.pedir_codigo()
        threading.Thread(target=context.MICROSOFT.esperar, args=(pedido, lambda: context.AGENDAS.entrou("outlook")), daemon=True).start()
    else:
        raise LookupError("Não achei.")
    return state.estado()


def laco_agendas():
    """De minuto em minuto, leva ao site o acesso e as escolhidas."""
    while True:
        try:
            context.AGENDAS.volta()
        except Exception as e:  # noqa: BLE001
            settings.log("Agendas de fora:", e)
        time.sleep(60)


def laco_planilhas():
    """De minuto em minuto, as planilhas da hora marcada e as que esperam para tentar de novo."""
    while True:
        try:
            context.PLAN.rodada()
        except Exception as e:  # noqa: BLE001
            settings.log("Conta do Google:", e)
        time.sleep(60)
