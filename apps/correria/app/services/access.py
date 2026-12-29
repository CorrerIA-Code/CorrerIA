"""Quem abre o app e quem pode mexer em cada coisa."""
from shared import access_control
from shared import admin_only

from shared import ws_ha
from integrations import whatsapp
from services import config
from services import outside_keys
import settings

# O que troca ou apaga os dados de todos. Exportar e Criar backup continuam de qualquer pessoa da casa
SO_ADMIN = {"/api/dados/importar": "importar", "/api/dados/restaurar": "restaurar", "/api/dados/zerar": "zerar", "/api/dados/banco": "banco",
            # As chaves das IAs e do YouTube e as contas do Google, do Gemini Notebook e do Outlook são uma só, da casa toda. Escolher o que fazer
            # com elas (listas, agendas, notebook, modelo) e testar continuam de todos
            **dict.fromkeys(("/api/central/chave", "/api/youtube/chave", "/api/services/key", *("/api/google/" + r for r in ("cliente", "outro", "esquecer", "login", "concluir", "sair")),
                             *("/api/notebook/" + r for r in ("cliente", "esquecer", "login", "concluir", "desconectar")),
                             *("/api/outlook/" + r for r in ("cliente", "esquecer", "login", "cancelar", "sair")),
                             "/api/spotify/client", "/api/spotify/forget", "/api/telegram/token", "/api/telegram/forget", "/api/rastreio/chave", "/api/rastreio/documento", "/api/leitor/casa"), "chaves")}  # O login do Spotify é de cada pessoa
# E o que só existe aqui, com a frase dele (o admin_only.py é igual nos apps e só conhece os dados). E deixar uma IA de fora entrar ou
# passar a mudar (quem não administra não aprova a conexão pelo endereço do app)
SO_ADMIN_DAQUI = {"/api/mcp/desconectar-todas": "desconecta todas as IAs.", "/api/mcp/decidir": "deixa uma IA se conectar.",
                  "/api/mcp/escolher": "muda o que uma IA conectada pode fazer.", "/api/mcp/avisar": "muda o aviso de acesso estranho.",
                  "/api/mcp/telas": "liga as telas dentro do Claude.",
                  **dict.fromkeys(("/api/chegadas/ligar", "/api/chegadas/salvar", "/api/chegadas/apagar"), "escolhe quem é acompanhado."),
                  **dict.fromkeys(("/api/telegram/link", "/api/telegram/unlink"), "escolhe quem conversa pelo Telegram."),
                  **dict.fromkeys(("/api/mcps/salvar", "/api/mcps/apagar", "/api/mcps/desfazer", "/api/mcps/ler", "/api/mcps/extra"), "mexe nos outros MCPs."),
                  **dict.fromkeys(("/api/alexa/comecar", "/api/alexa/entrar", "/api/alexa/sair", "/api/alexa/listas"), "liga a conta da Amazon."),
                  **dict.fromkeys(["/api/programar"] + ["/api/programar/" + r for r in ("pedir", "continuar", "responder", "parar", "apagar", "diferenca", "limites", "baixar", "tirar", "opcoes")], "programa por aqui."),
                  "/api/voz/mudar": "muda a pergunta por voz."}  # A voz lê os apps, como uma IA conectada


def recusa_dados(caminho, user_id):
    """None quando a pessoa pode fazer esse pedido; senão, (status, frase), o combinado dos 8 apps (admin_only.py)."""
    ws = lambda cmd: ws_ha.perguntar(settings.HA_WS, settings.TOKEN, cmd)
    if caminho in SO_ADMIN_DAQUI:
        sim = admin_only.administra(ws, user_id, settings.DEV)
        return None if sim else (503, admin_only.NAO_SEI) if sim is None else (403, f"{admin_only.SO} {SO_ADMIN_DAQUI[caminho]}")
    acao = SO_ADMIN.get(caminho)
    return admin_only.recusa(ws, user_id, acao, settings.DEV) if acao else None


def mexe_em_chave(corpo):
    """Este pedido ao /api/config grava, troca ou apaga uma chave ou a conta do WhatsApp? O token e a chave secreta vazios
    não mudam nada, e o ID do número igual ao de agora também não; as outras chaves, vazias, apagam."""
    return (any(str(corpo.get(k) or "").strip() for k in ("token", "segredo")) or any(k in corpo for k in ("youtube_chave", "youtube_limite", *outside_keys.FIELDS, *(f"{p}_chave" for p in settings.CHAVE_RE)))
            or ("numero_id" in corpo and whatsapp.so_digitos(corpo.get("numero_id")) != config.ler_config()["numero_id"]))


# Quem abre este app: quem decide é o app, não o menu do Home Assistant (panel_admin: false). Nasce só para quem administra
ACESSO = access_control.Acesso(settings.DATA_DIR, settings.SHARE_DIR, "correria", lambda cmd: ws_ha.perguntar(settings.HA_WS, settings.TOKEN, cmd), todos=False, dev=settings.DEV)
