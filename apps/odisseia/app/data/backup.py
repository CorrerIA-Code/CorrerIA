"""Exportar, backup, importar, restaurar e começar do zero."""
import io
import json
import os
import re
import shutil
import threading
import time
import zipfile
import zlib
from datetime import datetime, timedelta

from helpers import planilha
from services import regras as R
from services import sagas as SG
from integrations import tmdb as T
from ai import conversation
from ai import tools
from data import store
from integrations import correria
from integrations import home_assistant
from services import covers
from services import stores
from services import streaming
from services import titles
from services import watched
import settings
from shared import arquivos

# ---------------------------------------------------------------- Dados: exportar, backup, importar, versões, começar do zero

def montar_zip():
    with settings.TRAVA:
        d = store.ler()
    if isinstance(d, store._NaoAbriu):  # A casa vazia de quem não abriu: guardada dez vezes, tirava o último backup bom
        raise store.ErroDados(store.NAO_ABRIU)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("odisseia.json", json.dumps(d, ensure_ascii=False, indent=1))
        z.writestr("manifesto.json", json.dumps({"app": "odisseia", "nome": "OdisseIA", "versao": settings.VERSAO, "gravado_em": datetime.now().astimezone().isoformat(timespec="seconds")}))
        for t in d["titulos"]:
            if t.get("capa") and os.path.exists(covers.caminho_capa(t["capa"])):
                z.write(covers.caminho_capa(t["capa"]), "capas/" + t["capa"], compress_type=zipfile.ZIP_STORED)
    return buf.getvalue()


def exportar_planilha():
    """Dados › Exportar › Planilha (Excel): a lista à vista (sem os tipos desligados), pelo tipo e pelo nome."""
    with settings.TRAVA:
        d = store.ler()
    if isinstance(d, store._NaoAbriu):
        raise store.ErroDados(store.NAO_ABRIU)
    nomes, ordem = {p["id"]: p["nome"] for p in home_assistant.pessoas()}, list(R.TIPOS)
    colunas = [("Nome", 44, lambda t: t["nome"]), ("Tipo", 10, lambda t: R.TIPOS[t["tipo"]]), ("Situação", 16, R.nome_situacao),
               *([("Quem", 26, lambda t: ", ".join(nomes.get(p, p[7:]) for p in t["quem"]))] if d["ajustes"]["quem"] else []),
               ("Categoria", 20, lambda t: R.nome_categoria(d, t)),
               *([("Concluído em", 14, lambda t: R.dia_de(t.get("visto_em")))] if R.guarda_concluidos(d) else [])]
    ts = sorted(R.visiveis(d), key=lambda t: (ordem.index(t["tipo"]), R.sem_acento(t["nome"])))
    return planilha.xlsx("Lista", [c[0] for c in colunas], [[c[2](t) for c in colunas] for t in ts], [c[1] for c in colunas])


def baixar_banco():
    """Dados › Exportar › Banco de dados (SQLite): uma cópia do odisseia.db, sem as chaves (que nunca ficam nele)."""
    if isinstance(store.ler(), store._NaoAbriu):
        raise store.ErroDados(store.NAO_ABRIU)
    return store.BANCO.baixar()


def nome_zip():
    return f"odisseia-{datetime.now().strftime('%Y-%m-%d-%H%M%S')}.zip"


def backups():
    try:
        nomes = sorted((n for n in os.listdir(settings.BACKUPS) if re.match(r"^odisseia-[\d-]+\.zip$", n)), reverse=True)
    except OSError:
        return []
    out = []
    for n in nomes:
        p = os.path.join(settings.BACKUPS, n)
        out.append({"nome": n, "em": datetime.fromtimestamp(os.path.getmtime(p)).isoformat(timespec="seconds"), "tamanho": os.path.getsize(p), "motivo": ""})
    return out


BACKUP_TRAVA = threading.RLock()  # Um backup de cada vez, o da pessoa e o sozinho


def fazer_backup():
    with BACKUP_TRAVA:
        dado = montar_zip()
        nome = nome_zip()
        try:
            arquivos.gravar(os.path.join(settings.BACKUPS, nome), dado, 0o600)
        except OSError as e:  # A pasta share cheia ou fora (antes, o «falhou ao fazer isso» de todo erro)
            settings.log("Backup: não gravou na pasta share", e)
            raise ValueError(settings.SEM_SHARE) from e
        for b in backups()[10:]:
            try:
                os.remove(os.path.join(settings.BACKUPS, b["nome"]))
            except OSError:
                pass
        return nome


# Dados › Criar backup sozinho, ligado de início
BACKUP_DIAS = 7
BACKUP_TICK = 3600
BACKUP_LIVRE = 2_000_000_000  # o sozinho nunca enche o disco: com menos que isto livre, espera; o botão continua valendo


def espaco_livre():
    """Os bytes livres onde ficam os backups (os testes trocam: tests/apoio.py)."""
    return shutil.disk_usage(settings.BACKUPS).free


def sem_espaco():
    """Menos de 2 GB livres. Sem a resposta (a pasta que não existe), há espaço."""
    try:
        return espaco_livre() < BACKUP_LIVRE
    except OSError:
        return False


def falta_backup():
    """A pasta share deixa gravar e não há nenhum backup dos últimos 7 dias."""
    try:
        os.makedirs(settings.BACKUPS, exist_ok=True)
    except OSError:
        return False
    limite = datetime.now() - timedelta(days=BACKUP_DIAS)
    return os.access(settings.BACKUPS, os.W_OK) and not any(datetime.fromisoformat(b["em"]) > limite for b in backups())


def backup_sozinho():
    """O mesmo arquivo do Criar backup, um por semana, sem ninguém tocar. Desligado, com os dados sem abrir, sem nenhum título, com
    outro backup no meio ou com menos de 2 GB livres, nada. Devolve o nome do que criou, ou ""."""
    if not BACKUP_TRAVA.acquire(blocking=False):
        return ""
    try:
        d = store.ler()
        if isinstance(d, store._NaoAbriu) or not d["ajustes"]["backup_auto"] or not d["titulos"] or not falta_backup():
            return ""
        if sem_espaco():
            settings.log("Backup sozinho: parado, há menos de 2 GB livres na pasta share.")
            return ""
        nome = fazer_backup()
        settings.log("Backup sozinho:", nome)
        return nome
    except ValueError as e:  # a pasta cheia (o SEM_SHARE, já no Registro) ou os dados que pararam de abrir
        settings.log("Backup sozinho:", e)
        return ""
    finally:
        BACKUP_TRAVA.release()


def laco_backup():
    time.sleep(60)
    while True:
        try:
            backup_sozinho()
        except Exception as e:  # noqa: BLE001 (o laço nunca para)
            settings.log("Backup sozinho:", e)
        try:
            store.BANCO.copia_do_dia()
        except Exception as e:  # noqa: BLE001
            settings.log("Banco: sem a cópia do dia:", e)
        time.sleep(BACKUP_TICK)


def ler_pacote(dado):
    """O que vem num arquivo do Exportar (um .zip com o odisseia.json e as capas) ou só o odisseia.json: (dados, capas).
    Os erros da família: sem o fim do .zip, INCOMPLETO; o que abre e não lê (o CRC, o deflate, o JSON), DANIFICADO;
    sem o odisseia.json ou sem os títulos, NAO_E_BACKUP; a senha e a compressão que o zipfile não lê, os delas."""
    capas, soma = {}, 0
    if dado[:2] == b"PK":
        try:
            z = zipfile.ZipFile(io.BytesIO(dado))
        except (zipfile.BadZipFile, OSError) as e:
            raise ValueError(settings.INCOMPLETO) from e
        try:
            with z:
                nomes = set(z.namelist())
                if "odisseia.json" not in nomes:
                    raise ValueError(settings.NAO_E_BACKUP)
                # a revisão: um .zip pequeno que abre em gigas enchia a memória. Aberto, o odisseia.json e as capas somadas
                # ficam cada um no tamanho de um arquivo que dá para importar (a capa que passa fica de fora: o laço baixa
                # de novo); o zipfile nunca lê além do tamanho dito, e o que diz menos falha no CRC
                if z.getinfo("odisseia.json").file_size > settings.MAX_IMPORTAR:
                    raise ValueError(f"Um arquivo do backup passa de {settings.MAX_IMPORTAR // 1048576} MB, o máximo para importar.")
                bruto = json.loads(z.read("odisseia.json").decode("utf-8"))
                for n in sorted(nomes):
                    m = re.match(r"^capas/(t[0-9a-f]{8}\.(?:jpg|png))$", n)
                    tam = z.getinfo(n).file_size
                    if m and tam <= T.MAX_IMG and soma + tam <= settings.MAX_IMPORTAR:
                        capas[m.group(1)] = z.read(n)
                        soma += tam
        except NotImplementedError as e:  # antes do RuntimeError, que é a classe dele
            raise ValueError(settings.COMPACTADO) from e
        except RuntimeError as e:  # o zipfile pede a senha
            raise ValueError(settings.COM_SENHA) from e
        except (zipfile.BadZipFile, zlib.error, EOFError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ValueError(settings.DANIFICADO) from e
    else:
        try:
            bruto = json.loads(dado.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as e:
            raise ValueError(settings.NAO_E_BACKUP) from e
    if not isinstance(bruto, dict) or not isinstance(bruto.get("titulos"), list):
        raise ValueError(settings.NAO_E_BACKUP)
    return R.limpar_dados(bruto), capas


def trocar_tudo(novos, capas, motivo):
    """Troca os dados (e as capas) pelos de um arquivo: antes, a versão de agora vai para as Versões anteriores."""
    with settings.TRAVA:
        atual = store.ler()
        if not isinstance(atual, store._NaoAbriu):  # a cópia do que não abriu já ficou ao lado
            store.guardar_versao(motivo)
        store.esquecer_volta()
        novos["rev"] = atual["rev"]
        novos["ajustes"]["correria"] = correria.correria_ligada()  # a ligação com o CorrerIA é desta casa
        usados = set()
        for t in novos["titulos"]:
            if t.get("capa") in capas:
                arquivos.gravar(covers.caminho_capa(t["capa"]), capas[t["capa"]])
            elif titles.sem_capa_no_disco(t):  # Uma versão não traz as capas: a do lixo de um dia, ou o laço baixa de novo
                titles.capa_do_lixo(t["capa"])
            if t.get("capa"):
                usados.add(t["capa"])
        titles.capas_para_o_lixo([t for t in atual["titulos"] if t.get("capa") not in usados], {"titulos": []})
        try:
            for n in os.listdir(settings.CAPAS):
                if n not in usados:
                    covers.apagar_capa(n)
        except OSError:
            pass
        store.salvar(novos, por_cima=isinstance(atual, store._NaoAbriu))
        watched.esquecer_importacao()
        tools.APAGADOS.update(em=0.0, titulos=[])  # a revisão: os apagados pela conversa eram dos dados de antes
    if any(map(titles.sem_capa_no_disco, novos["titulos"])):
        titles.buscar_capas_ja()
    correria.publicar_correria()
    return novos


def restaurar(origem, nome):
    if origem == "backup" and re.match(r"^odisseia-[\d-]+\.zip$", str(nome)):
        arq = os.path.join(settings.BACKUPS, nome)
    elif origem == "versao" and re.match(r"^odisseia-\d{8}-\d{6}-[a-z-]+\.json$", str(nome)):
        arq = os.path.join(settings.VERSOES, nome)
    else:
        raise ValueError("Escolha um backup ou uma versão da lista.")
    try:
        with open(arq, "rb") as f:
            dado = f.read()
    except OSError as e:
        raise ValueError("Esse arquivo não existe mais.") from e
    novos, capas = ler_pacote(dado)
    return trocar_tudo(novos, capas, "antes de restaurar")


def zerar():
    """Começar do zero: saem os títulos, as capas e a Conversa; ficam as categorias, as chaves e os ajustes. Antes, uma versão com tudo (restaurar
    põe os títulos de volta, e o laço baixa as capas de novo)."""
    with settings.TRAVA:
        d = store.ler()
        if not isinstance(d, store._NaoAbriu):
            store.guardar_versao("antes de comecar do zero")
        store.esquecer_volta()
        d["ajustes"]["correria"] = correria.correria_ligada()
        ruim = isinstance(d, store._NaoAbriu)
        d = dict(d)  # o dict: um banco que não abre também sai (a cópia dele ficou ao lado), ou nada gravaria mais
        titles.capas_para_o_lixo(d["titulos"], {"titulos": []})  # Ficam um dia: restaurar a versão traz as capas junto
        d["titulos"], d["ajustes"]["sagas_fora"] = [], []
        store.salvar(d, por_cima=ruim)
        watched.esquecer_importacao()
    with streaming.SAGAS_TRAVA:
        stores._gravar_json(streaming.SAGAS_ARQ, SG.limpar({}))
    conversation.nova_conversa()
    tools.APAGADOS.update(em=0.0, titulos=[])
    return d
