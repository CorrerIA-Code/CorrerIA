"""Exportar, backup, importar, restaurar, as versões e começar do zero."""
import os
import shutil
import threading
import time
from datetime import datetime, timedelta

from services import data_panel as copias
from ai import answer, home_ai, mcp_server, providers
import context
from data import store, tables
from integrations import alexa_devices, browser_bridge, outside_mcp
from services import config, from_phone, home_alerts, public_door, round_steps, telegram_inbox
import settings
from shared import safe_files
from board import nasa
from board import screen

# Configurações › Dados. O .zip leva tudo de /data (o token da Meta, a chave secreta e as conversas inclusive); os backups ficam em
# share/correria/backups e, antes de trocar ou apagar os dados, uma versão vai para /data/versoes (as 3 últimas).
BACKUPS_DIR = os.path.join(settings.SHARE_DIR, "correria", "backups")
VERSOES_DIR = os.path.join(settings.DATA_DIR, "versoes")


# Além das de antes de importar, restaurar ou começar do zero, uma cópia a cada 10 minutos de uso (a primeira, 10 minutos depois de o app abrir)
VERSAO_A_CADA = 600
_versao_auto = {"t": time.time()}


def versao_automatica(agora=None):
    agora = time.time() if agora is None else agora
    if agora - _versao_auto["t"] < VERSAO_A_CADA:
        return None
    _versao_auto["t"] = agora
    try:
        z = exportar_zip()
        return None if store.NAO_ABRIRAM else copias.guardar(VERSOES_DIR, z, copias.MAX_VERSOES)  # Nunca a de uma casa vazia
    except OSError as e:
        settings.log(f"Dados: não consegui guardar a versão automática ({e}).")
        return None


def ias_ficam():
    """Restaurar e importar não trocam as IAs conectadas (o mcp.json): a que alguém desconectou (o celular perdido) voltaria a entrar com a
    chave antiga. Só numa instalação que nunca teve nenhuma vêm as do backup."""
    return os.path.exists(settings.MCP_ARQ) and not store.nao_abriu(settings.MCP_ARQ)


def dados_estado():
    return {"backups": copias.listar(BACKUPS_DIR), "versoes": copias.listar(VERSOES_DIR), "ias_ficam": ias_ficam(), "tables": tables.for_screen(),
            **({"sem_espaco": True} if sem_espaco() else {})}  # O cartão diz que o backup sozinho parou


def exportar_zip():
    store.conferir_dados()
    return copias.montar_zip(settings.DATA_DIR, settings.VERSAO, settings.agora_iso(), fora=store.NAO_ABRIRAM, ler=store._texto_do_dado)


def exportar_ou_erro():
    """O .zip do Exportar e do Criar backup; com um arquivo sem abrir, ErroDados: ele guardaria uma casa vazia."""
    z = exportar_zip()
    if store.NAO_ABRIRAM:
        raise copias.ErroDados(store.NAO_ABRIU_TXT)
    return z


def fazer_backup():
    with store.TRAVA_BACKUP:
        z = exportar_ou_erro()
        try:
            return copias.guardar(BACKUPS_DIR, z, copias.MAX_BACKUPS)
        except OSError as e:
            raise ValueError(f"Não consegui gravar na pasta share ({e.strerror or e}).") from None


# O Criar backup sozinho. Um minuto depois de abrir e de hora em hora (o laco_sensores), se não há backup dos últimos BACKUP_DIAS, o app cria um,
# pelo mesmo caminho do botão. Ele nunca enche o disco: com menos de BACKUP_LIVRE na pasta share, espera; o botão continua valendo
BACKUP_DIAS = 7
BACKUP_LIVRE = 2_000_000_000


def espaco_livre():
    """Os bytes livres onde ficam os backups."""
    return shutil.disk_usage(settings.SHARE_DIR).free


def sem_espaco():
    """Menos de 2 GB livres na pasta share. Sem a resposta do sistema, vale que há espaço."""
    try:
        return espaco_livre() < BACKUP_LIVRE
    except OSError:
        return False


def _tem_algo(v):
    return any(map(_tem_algo, v.values())) if isinstance(v, dict) else bool(v)


def casa_vazia():
    """Nada que valha um backup: as opções como vieram e nenhuma conversa, ronda, IA conectada ou uso."""
    c = store.ler_json(settings.CONFIG_ARQ)
    return dict(config._config_de(c), verificacao="") == dict(config._config_de({}), verificacao="") \
        and not any(_tem_algo(store.ler_json(os.path.join(settings.DATA_DIR, n))) for n in copias.ARQUIVOS if n != "config.json")


def _pasta_aceita(pasta):
    try:
        os.makedirs(pasta, exist_ok=True)
        return os.access(pasta, os.W_OK)
    except OSError:
        return False


def backup_sozinho(agora=None):
    """O backup da semana, se falta. Devolve o nome dele, ou None: desligado, já há um recente, a casa vazia, um arquivo dos
    dados que não abre, a pasta share que não deixa gravar ou sem espaço, ou outro backup sendo feito agora."""
    if not store.TRAVA_BACKUP.acquire(blocking=False):
        return None
    try:
        if not config.ler_config()["backup_auto"] or not _pasta_aceita(BACKUPS_DIR):
            return None
        desde = (datetime.fromtimestamp(time.time() if agora is None else agora) - timedelta(days=BACKUP_DIAS)).isoformat(timespec="seconds")
        if any(x["em"] > desde for x in copias.listar(BACKUPS_DIR)):
            return None
        store.conferir_dados()
        if store.NAO_ABRIRAM or casa_vazia():
            return None
        if sem_espaco():
            settings.log("Dados: o backup da semana está parado: há menos de 2 GB livres na pasta share.")
            return None
        nome = fazer_backup()
        settings.log(f"Dados: o backup da semana ficou em share/correria/backups/{nome}.")
        return nome
    except (OSError, ValueError) as e:
        settings.log("Dados: não consegui criar o backup da semana.", e)
        return None
    finally:
        store.TRAVA_BACKUP.release()


def _dados_trocados():
    """Depois de importar, restaurar ou começar do zero: nada do que estava na memória vale mais."""
    round_steps.acabar_rondas()
    for d in (answer.FOTOS, answer.FEITOS, answer.PASSOS):
        d.clear()
    screen.ALBUM_FOTOS.acorda.set()  # O quadro que voltou pode ser de outro álbum
    nasa.PHOTO.wake.set()
    outside_mcp.MCPS.acorda.set()
    telegram_inbox.INBOX.restart()  # A chave que voltou pode ser outra
    alexa_devices.ALEXA.acorda.set()
    home_ai.SEM_ESTRUTURA.clear()
    store.esquecer_volta()
    config.migrar_opcoes()
    config.migrar_lembrancas()  # um backup de antes traz as lembranças em /data
    round_steps.montar_rondas()
    c = config.ler_config()  # A porta do túnel e o que os outros apps leem seguem as configurações que voltaram, sem reiniciar
    public_door.ligar_tunel(c["tunel"])
    providers.publicar_central(c)
    browser_bridge.publicar_chrome(c)
    context.PLAN.pedir()  # As listas que voltaram marcadas vão agora, e não só no próximo horário
    threading.Thread(target=lambda: mcp_server._tentar(context.AGENDAS.esquecer), daemon=True).start()  # As que voltaram, ou nenhuma


def _versao_de_antes(motivo):
    """A versão do que há agora, antes de trocar ou apagar os dados. Com o config.json sem abrir não há o que guardar: a cópia dele já está ao lado."""
    z = exportar_zip()
    if not store.nao_abriu(settings.CONFIG_ARQ):
        copias.guardar(VERSOES_DIR, z, copias.MAX_VERSOES, motivo=motivo)
    _versao_auto["t"] = time.time()  # a versão de agora já foi; nenhuma automática no meio da troca


def trocar_dados(zip_bytes, motivo):
    """Importar ou restaurar: confere o .zip, guarda uma versão do que há agora e troca tudo pelo que veio."""
    arquivos, man = copias.ler_zip(zip_bytes)
    with settings.TRAVA:
        _versao_de_antes(motivo)
        ficam = ("mcp.json",) if ias_ficam() else ()
        store._banco_inteiro()
        store.NAO_ABRIRAM.clear()  # o que não abriu dá lugar ao que veio
        copias.aplicar(settings.DATA_DIR, arquivos, store.gravar_arquivo, ficam, store._tirar_dado)
    _dados_trocados()
    settings.log(f"Dados: {copias.MOTIVOS[motivo].replace('antes de ', '')} um backup da versão {man.get('versao') or '?'}.")


def restaurar_dados(origem, nome):
    trocar_dados(copias.abrir(BACKUPS_DIR if origem == "backup" else VERSOES_DIR, nome), "restaurar")


def comecar_do_zero():
    with settings.TRAVA:
        _versao_de_antes("zero")
        store._banco_inteiro()
        for nome in store.NAO_ABRIRAM:  # As configurações ficam, menos as que não abrem
            store._tirar_dado(os.path.join(settings.DATA_DIR, nome))
        store.NAO_ABRIRAM.clear()
        copias.zerar(settings.DATA_DIR, store._tirar_dado)
    context.MICROSOFT.esquecer()
    context.GOOGLE.esquecer()  # O login do Google e as escolhas; as planilhas continuam no Drive
    context.SPOTIFY.forget()
    context.PLAN.esquecer()
    context.EMAILS.esquecer()  # O que chegou do governo; as escolhas saíram com os dados
    context.TRACKED.forget()  # A chave do rastreio e o CPF; a lista saiu com os dados
    home_alerts.BOTOES.esquecer()
    mcp_server.ACESSOS.esquecer()
    safe_files.apagar(from_phone.CELULAR_ARQ)
    config.salvar_config({"planilhas_on": False})
    _dados_trocados()
    settings.log("Dados: começou do zero (as configurações ficam).")
