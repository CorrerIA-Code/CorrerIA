"""Quem abre o app e quem pode mexer em cada coisa."""
from shared import access_control
from shared import admin_only

from shared import ws_ha
from integrations import whatsapp
from services import config
from services import outside_keys
import settings

# O que troca ou apaga os dados de todos. Exportar e Criar backup continuam de qualquer pessoa da casa
ADMIN_ONLY = {"/api/dados/importar": "importar", "/api/dados/restaurar": "restaurar", "/api/dados/zerar": "zerar", "/api/dados/banco": "banco",
            # As chaves das IAs e do YouTube e as contas do Google, do Gemini Notebook e do Outlook são uma só, da casa toda. Escolher o que fazer
            # com elas (listas, agendas, notebook, modelo) e testar continuam de todos
            **dict.fromkeys(("/api/central/chave", "/api/youtube/chave", "/api/services/key", *("/api/google/" + r for r in ("cliente", "outro", "esquecer", "login", "concluir", "sair")),
                             *("/api/notebook/" + r for r in ("cliente", "esquecer", "login", "concluir", "desconectar")),
                             *("/api/outlook/" + r for r in ("cliente", "esquecer", "login", "cancelar", "sair")),
                             "/api/spotify/client", "/api/spotify/forget", "/api/telegram/token", "/api/telegram/forget", "/api/rastreio/chave", "/api/rastreio/documento", "/api/leitor/casa"), "chaves")}  # O login do Spotify é de cada pessoa
# E o que só existe aqui, com a frase dele (o admin_only.py é igual nos apps e só conhece os dados). E deixar uma IA de fora entrar ou
# passar a mudar (quem não administra não aprova a conexão pelo endereço do app)
LOCAL_ADMIN_ONLY = {"/api/mcp/desconectar-todas": "desconecta todas as IAs.", "/api/mcp/decidir": "deixa uma IA se conectar.",
                  "/api/mcp/escolher": "muda o que uma IA conectada pode fazer.", "/api/mcp/avisar": "muda o aviso de acesso estranho.",
                  "/api/mcp/telas": "liga as telas dentro do Claude.",
                  **dict.fromkeys(("/api/chegadas/ligar", "/api/chegadas/salvar", "/api/chegadas/apagar"), "escolhe quem é acompanhado."),
                  **dict.fromkeys(("/api/telegram/link", "/api/telegram/unlink"), "escolhe quem conversa pelo Telegram."),
                  "/api/pessoa": "escolhe quem conversa pelo WhatsApp.",
                  **dict.fromkeys(("/api/mcps/salvar", "/api/mcps/apagar", "/api/mcps/desfazer", "/api/mcps/ler", "/api/mcps/extra"), "mexe nos outros MCPs."),
                  **dict.fromkeys(("/api/alexa/comecar", "/api/alexa/entrar", "/api/alexa/sair", "/api/alexa/listas"), "liga a conta da Amazon."),
                  **dict.fromkeys(["/api/programar"] + ["/api/programar/" + r for r in ("pedir", "continuar", "responder", "parar", "apagar", "diferenca", "passos", "antigos", "limites", "baixar", "tirar", "opcoes")], "programa por aqui."),
                  "/api/voz/mudar": "muda a pergunta por voz."}  # A voz lê os apps, como uma IA conectada


# As opções do /api/config que são de quem administra, com a frase de cada uma
ADMIN_OPTIONS = {**dict.fromkeys(("mcp", "endereco_mcp"), "muda o conector MCP."), "tunel": "muda o túnel.",
                 **dict.fromkeys(("aprovar", "aprovar_para"), "escolhe quem aprova no celular.")}


def _only_admin(user_id, sentence):
    yes = admin_only.manages(lambda cmd: ws_ha.ask(settings.HA_WS, settings.TOKEN, cmd), user_id, settings.DEV)
    return None if yes else (503, admin_only.DONT_KNOW) if yes is None else (403, f"{admin_only.SO} {sentence}")


def refuse_options(body, user_id):
    """O mesmo, para o /api/config: uma opção de quem administra, com outro valor, segura o pedido inteiro."""
    now = config.load_config()
    k = next((k for k in ADMIN_OPTIONS if k in body and body[k] != now.get(k)), None)
    return _only_admin(user_id, ADMIN_OPTIONS[k]) if k else None


def refuse_data(full_path, user_id):
    """None quando a pessoa pode fazer esse pedido; senão, (status, frase), o combinado dos 8 apps (admin_only.py)."""
    ws = lambda cmd: ws_ha.ask(settings.HA_WS, settings.TOKEN, cmd)
    if full_path in LOCAL_ADMIN_ONLY:
        return _only_admin(user_id, LOCAL_ADMIN_ONLY[full_path])
    action = ADMIN_ONLY.get(full_path)
    return admin_only.refusal(ws, user_id, action, settings.DEV) if action else None


def touches_key(body):
    """Este pedido ao /api/config grava, troca ou apaga uma chave ou a conta do WhatsApp? O token e a chave secreta vazios
    não mudam nada, e o ID do número igual ao de agora também não; as outras chaves, vazias, apagam."""
    return (any(str(body.get(k) or "").strip() for k in ("token", "segredo")) or any(k in body for k in ("youtube_chave", "youtube_limite", *outside_keys.FIELDS, *(f"{p}_chave" for p in settings.KEY_RE)))
            or ("numero_id" in body and whatsapp.only_digits(body.get("numero_id")) != config.load_config()["numero_id"]))


# Quem abre este app: quem decide é o app, não o menu do Home Assistant (panel_admin: false). Nasce só para quem administra
ACCESS = access_control.Access(settings.DATA_DIR, settings.SHARE_DIR, "correria", lambda cmd: ws_ha.ask(settings.HA_WS, settings.TOKEN, cmd), all_items=False, dev=settings.DEV)
