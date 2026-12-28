"""Criar backup, o Criar backup sozinho e restaurar."""
import json
import os
import re
import shutil
import threading
import time
import zipfile
from datetime import datetime, timedelta

from services import fotos_compra
from data import config, documents, files as data_files, versions
from services import options
import settings
import state

# ---------- Mais › Configurações › Dados: backup na pasta share, começar do zero e a planilha no Importar ----------
MAX_BACKUPS = 10
BACKUP_A_CADA = 7  # O Criar backup sozinho: os dias sem nenhum backup para ele criar um
BACKUP_ESPERA = int(os.environ.get("OFERTAS_BACKUP_SEG", "60"))  # o primeiro olhar, depois de abrir o app
BACKUP_LIVRE = int(os.environ.get("OFERTAS_BACKUP_LIVRE", "2000000000"))  # com menos bytes livres que isto, o sozinho espera
_backup_trava = threading.RLock()  # um backup por vez, o da pessoa ou o sozinho
# o que vai no backup: a configuração (lista, perfil, lojas, ajustes) e o resultado da busca; as chaves das integrações
# (segredos.json) e a do CorrerIA ficam de fora, como nas versões
ARQ_BACKUP = ("config.json", "ofertas.json", "comparacoes.json", "precos_dia.json", "pagos.json", "gastos.json", "combustivel_mes.json", "baixou.json")
BACKUP_RE = re.compile(r"^economia-(\d{8})-(\d{6})\.zip$")
FOTOS_ITEM, FOTO_NO_BACKUP = os.path.join(settings.DATA, "fotos-item"), re.compile(r"fotos-item/([0-9a-f]{16})\.jpg")
# no Começar do zero ficam só os ajustes (IA, integrações, opções, sensores, a cor); a lista, o perfil, as lojas e o resto saem
FICA_NO_ZERO = ("usar_ia", "ia", "sensores", "correria", "opcoes", "repor", "sync", "cor", "cor_dia",  # repor: as chaves de Opções › Reposição
                "graficos_ordem", "graficos_ocultos", "relatorio_ordem", "relatorio_ocultos")  # a Ordem dos cartões


def share_ok():
    try:
        os.makedirs(settings.SHARE, exist_ok=True)
        return os.access(settings.SHARE, os.W_OK)
    except OSError:
        return False


def listar_backups():
    if not os.path.isdir(settings.SHARE):
        return []
    out = []
    for nome in sorted((f for f in os.listdir(settings.SHARE) if BACKUP_RE.match(f)), reverse=True):
        m = BACKUP_RE.match(nome)
        try:
            quando = datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S").isoformat()
        except ValueError:
            continue  # um nome parecido, mas com uma data que não existe
        out.append({"nome": nome, "quando": quando, "tamanho": os.path.getsize(os.path.join(settings.SHARE, nome))})
    return out


def criar_backup():
    """share/economia/economia-AAAAMMDD-HHMMSS.zip com a configuração e o resultado da busca; ficam os 10 mais recentes."""
    with _backup_trava:
        return _criar_backup()


def _criar_backup():
    if config.dados_nao_abriram():  # senão, os backups bons sairiam um a um para dar lugar a cópias vazias
        raise config.DadosNaoAbriram()
    if not share_ok():
        raise settings.ErroBusca(settings.SEM_SHARE)
    nome = f"economia-{datetime.now().strftime('%Y%m%d-%H%M%S')}.zip"
    final = os.path.join(settings.SHARE, nome)
    tmp = final + ".tmp"
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for arq in ARQ_BACKUP:
                d = data_files.ler_json(os.path.join(settings.DATA, arq))
                if d is not None:
                    z.writestr(arq, data_files.json_bytes(d, 2))
            for fid in sorted(fotos_compra.usadas(config.config_cru())):  # A foto que a pessoa pôs num item
                d = fotos_compra.abre(FOTOS_ITEM, fid)
                if d:
                    z.writestr(f"fotos-item/{fid}.jpg", d)
        os.replace(tmp, final)
    except OSError as e:  # Sem espaço, dizia «[Errno 28] No space left on device» e deixava a metade do .zip na pasta
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise settings.ErroBusca(settings.com_motivo("Não consegui criar o backup. Veja se há espaço livre no Home Assistant e tente de novo.", e)) from e
    for velho in [b["nome"] for b in listar_backups()][MAX_BACKUPS:]:
        try:
            os.remove(os.path.join(settings.SHARE, velho))
        except OSError:
            pass
    settings.log(f"backup criado: {nome}")
    return nome


# O Criar backup sozinho (Configurações › Dados; ligado de início: só o desligado fica guardado, em opcoes.backup_auto)
def casa_vazia(cfg):
    """Uma casa nova, ou depois do Começar do zero: sem o CEP, a lista, as compras, a Reposição e os cupons."""
    return not any(cfg.get(k) for k in ("cep", "lista", "historico", "reposicao", "cupons_meus"))


def falta_backup(quando=None):
    """Nenhum backup dos últimos 7 dias, o da pessoa ou o sozinho. Um com a data no futuro (o relógio estava errado) não conta."""
    quando = quando or datetime.now()
    return not any(quando - timedelta(days=BACKUP_A_CADA) < datetime.fromisoformat(b["quando"]) <= quando for b in listar_backups())


def sem_espaco():
    """Menos de 2 GB livres na pasta share: o sozinho nunca enche o disco (o Criar backup continua valendo). Sem como perguntar,
    vale como tem espaço."""
    try:
        return shutil.disk_usage(settings.SHARE).free < BACKUP_LIVRE
    except OSError:
        return False


def backup_sozinho(quando=None):
    """O mesmo backup do Criar backup, se faz falta. Nada é criado com o arquivo dos dados estragado, com a casa vazia, sem a
    pasta share, com pouco espaço livre nem enquanto outro está sendo criado. Devolve o nome do arquivo, ou None."""
    if config.dados_nao_abriram():
        return None
    cfg = config.ler_config()
    if not options.opcao("backup_auto", cfg) or casa_vazia(cfg) or not share_ok() or not _backup_trava.acquire(blocking=False):
        return None
    try:
        if not falta_backup(quando):
            return None
        if sem_espaco():
            settings.log("backup sozinho: parado, há menos de 2 GB livres na pasta share")
            return None
        return _criar_backup()
    finally:
        _backup_trava.release()


def backups_da_tela():
    """O que o cartão Backup na pasta share mostra. O `sem_espaco` só vai quando falta espaço: o cartão diz que o sozinho parou."""
    return {"disponivel": share_ok(), "backups": listar_backups(), **({"sem_espaco": True} if sem_espaco() else {})}


def laco_backup():
    """Um minuto depois de abrir e, dali em diante, de hora em hora."""
    espera = BACKUP_ESPERA
    while True:
        time.sleep(espera)
        espera = 3600
        try:
            documents.BANCO.copia_do_dia()
        except Exception as e:  # noqa: BLE001
            settings.log(f"Banco: sem a cópia do dia ({e})")
        try:
            backup_sozinho()
        except Exception as e:  # noqa: BLE001 (sem espaço, por exemplo: tenta de novo dali a uma hora)
            settings.log(f"backup sozinho: {e}")


def _do_backup(arq, bruto):
    """Um dos outros dados do .zip; None quando ele não veio ou não abre (recomeça vazio)."""
    try:
        d = json.loads(bruto.decode("utf-8")) if bruto else None
    except ValueError as e:
        return settings.log(f"backup: o {arq} não abriu e ficou de fora ({e})")
    return d if isinstance(d, dict) else None


def restaurar_backup(nome):
    """Volta a configuração e o resultado da busca de um backup da pasta share (antes, uma versão do que existe hoje)."""
    if not BACKUP_RE.match(str(nome or "")) or not os.path.exists(os.path.join(settings.SHARE, nome)):
        raise settings.ErroBusca("Backup não encontrado.")
    try:
        with zipfile.ZipFile(os.path.join(settings.SHARE, nome)) as z:
            dentro = [arq for arq in z.namelist() if arq in ARQ_BACKUP or FOTO_NO_BACKUP.fullmatch(arq)]
            if sum(z.getinfo(arq).file_size for arq in dentro) > settings.MAX_BACKUP:  # visto antes de ler
                raise settings.ErroBusca(f"O backup passa de {settings.MAX_BACKUP // 1048576} MB depois de aberto, o máximo para restaurar. Escolha outro backup.")
            dados = {arq: z.read(arq) for arq in dentro}
        cfg = json.loads(dados["config.json"].decode("utf-8"))
    except (zipfile.BadZipFile, KeyError, ValueError, OSError):
        raise settings.ErroBusca(settings.NAO_E_BACKUP) from None
    if not isinstance(cfg, dict):
        raise settings.ErroBusca(settings.NAO_E_BACKUP)
    with state._cfg_trava:
        versions.guardar_versao("restaurar", forcar=True)
        cfg["rev"] = config._rev_atual()
        # a revisão completa: cada um inteiro, tudo ou nada, e o que o backup não tem sai (a versão de antes guarda tudo)
        novo = versions._restaurar(cfg, {arq: _do_backup(arq, dados.get(arq)) for arq in versions.DADOS_COPIA})
    try:
        os.makedirs(FOTOS_ITEM, exist_ok=True)
        for arq, d in dados.items():
            m = FOTO_NO_BACKUP.fullmatch(arq)
            if m and d[:3] == b"\xff\xd8\xff" and len(d) <= fotos_compra.MAX:
                fotos_compra.grava(FOTOS_ITEM, m[1], d)
    except OSError as e:  # a lista voltou; o item fica sem a foto
        settings.log(f"backup restaurado sem as fotos dos itens: {e}")
    settings.log(f"backup restaurado: {nome}")
    return novo
