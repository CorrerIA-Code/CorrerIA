"""Os Dados do CorrerIA (Configurações › Dados): exportar, o backup na pasta share, importar, as versões anteriores e o Começar do zero.

É um .zip com os arquivos de /data e um `correria.json` dizendo de que app e de que versão é. Leva TUDO, também o token da Meta, a chave
secreta e as conversas: por isso fica com a permissão só do dono do arquivo, e a tela avisa para guardar como uma senha."""
from shared import kept_copies
import io
import json
import os
import re
import secrets
import time
import zipfile
import zlib
import contextlib

# O que entra, nesta ordem; o que não existe fica de fora. O lembrancas.json só vem de um backup antigo: ao voltar, o servidor leva as
# frases para a memória de todos os apps
FILES = ("config.json", "conversas.json", "conversas_da_tela.json", "registro.json", "mcp.json", "rondas.json", "rondas_minhas.json", "ronda_pulos.json", "lembrancas.json", "uso_ia.json", "youtube.json", "custo_ia.json", "planilhas.json", "emails_gov.json", "agendas.json", "rastreio.json", "paginas.json", "assuntos.json", "radio.json")
# O que o Começar do zero apaga: as conversas, as rondas, o Uso da IA, as encomendas, as páginas vigiadas, os assuntos acompanhados, as rádios favoritas e as escolhas das planilhas, dos e-mails do governo e das agendas (o
# login do Google, a chave do rastreio e o que chegou por e-mail saem junto, pelo servidor, e nunca entram no arquivo). Ficam as configurações e as IAs
# conectadas. A Memória da IA não é daqui (é de todos os apps, na pasta share): não entra no arquivo nem é apagada.
DO_ZERO = ("conversas.json", "conversas_da_tela.json", "registro.json", "rondas.json", "rondas_minhas.json", "ronda_pulos.json", "uso_ia.json", "planilhas.json", "emails_gov.json", "agendas.json", "rastreio.json", "paginas.json", "assuntos.json", "radio.json")
MISNAMED = {"emails_gov.json": "gov_mailbox.json"}  # o nome errado com que umas versões de 29/12/2026 puseram no backup
MANIFESTO = "correria.json"
MAX_ZIP = 30 * 1024 * 1024       # o arquivo que chega
MAX_OPEN = 300 * 1024 * 1024  # todos os arquivos dentro dele, abertos: anos de conversas cabem
FAST_ZIP = 5 * 1024 * 1024    # um arquivo maior que isso é apertado menos, para a cópia não demorar
# Os erros do Importar iguais nos 8 apps
IS_NOT = "Este arquivo não é um backup do CorrerIA. Escolha o arquivo de um Exportar ou de um backup."
TOO_BIG = "O arquivo passa de {} MB, o máximo para importar. Ponha o arquivo na pasta share/correria/backups e restaure por Backups."
INCOMPLETE = "O arquivo está incompleto ou não é um backup. Baixe de novo e tente outra vez."
NAME_RE = re.compile(r"^correria-(\d{4}-\d{2}-\d{2})-(\d{6})(?:-([a-z]+))?\.zip$")
REASONS = {"importar": "antes de importar", "restaurar": "antes de restaurar", "zero": "antes de começar do zero",
           "conversas": "antes de apagar conversas", "antiga": "de quando o CorrerIA estava numa versão antiga"}


class DataError(ValueError):
    """O que dizer à pessoa."""


def _open_file(full_path):
    with open(full_path, "rb") as f:
        return f.read()


def build_zip(data_dir, version, now_iso, outside=(), read=_open_file, stay=()):
    """O .zip com os arquivos que existem em data_dir, menos os de outside (não abriram) e os de stay (não mudam ao voltar a este .zip, que diz quais são).
    read(caminho) dá o que há em cada um (alguns moram no banco). Devolve os bytes."""
    exit_ = io.BytesIO()
    inside = []
    with zipfile.ZipFile(exit_, "w", zipfile.ZIP_DEFLATED) as z:
        for name in (n for n in FILES if n not in outside and n not in stay):
            with contextlib.suppress(OSError):
                content = read(os.path.join(data_dir, name))
                z.writestr(name, content, compresslevel=1 if len(content) > FAST_ZIP else None)
                inside.append(name)
        z.writestr(MANIFESTO, json.dumps({"app": "correria", "nome": "CorrerIA", "versao": version, "gravado_em": now_iso, "arquivos": inside, **({"ficam": list(stay)} if stay else {})},
                                         ensure_ascii=False))
    return exit_.getvalue()


def read_zip(data, ours=False):
    """Confere um .zip do CorrerIA e devolve ({arquivo: texto}, manifesto). DataError diz o que há de errado. ours: um backup ou uma versão que o próprio
    CorrerIA gravou, que pode ser bem maior. O tamanho é conferido antes de abrir, porque um .zip de poucos KB pode abrir em GB."""
    if not data or (len(data) > MAX_ZIP and not ours):
        raise DataError(TOO_BIG.format(MAX_ZIP // 1048576) if data else "Escolha o arquivo do backup.")
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        names = z.namelist()
        if sum(x.file_size for x in z.infolist()) > MAX_OPEN * (10 if ours else 1):
            raise DataError(TOO_BIG.format(MAX_OPEN // 1048576))
        if MANIFESTO not in names:
            raise DataError(IS_NOT)
        man = json.loads(z.read(MANIFESTO).decode("utf-8"))
        if not isinstance(man, dict) or man.get("app") != "correria":
            raise DataError(IS_NOT)
        files = {}
        for name in FILES:
            no_zip = name if name in names else MISNAMED.get(name)
            if no_zip not in names:
                continue
            text = z.read(no_zip).decode("utf-8")
            if not isinstance(json.loads(text), dict):
                raise DataError("O arquivo está danificado. Exporte de novo e tente outra vez.")
            files[name] = text
    except DataError:
        raise
    except (zipfile.BadZipFile, zlib.error, ValueError, KeyError, OSError, UnicodeDecodeError):
        raise DataError(INCOMPLETE) from None
    if "config.json" not in files:
        raise DataError(INCOMPLETE)
    return files, man


def one_file(data, name):
    """O texto de um arquivo só de um .zip do CorrerIA, para trazer de volta o que estragou; None quando ele não está
    no .zip ou também não abre."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            text = z.read(name).decode("utf-8")
        return text if isinstance(json.loads(text), dict) else None
    except (zipfile.BadZipFile, zlib.error, ValueError, KeyError, OSError):
        return None


def apply(data_dir, files, write, they_stay=(), remove=None):
    """Troca os dados pelos do backup: grava os que vieram e tira os que o backup não tem. ficam: os que continuam como estão."""
    for name in (n for n in FILES if n not in they_stay):
        full_path = os.path.join(data_dir, name)
        if name in files:
            write(full_path, files[name])
        else:
            (remove or _remove)(full_path)


def reset(data_dir, remove=None):
    for name in DO_ZERO:
        (remove or _remove)(os.path.join(data_dir, name))


def _remove(full_path):
    with contextlib.suppress(OSError):
        os.remove(full_path)


def name_of_file(now=None, reason=""):
    t = time.localtime(now if now is not None else time.time())
    return f"correria-{time.strftime('%Y-%m-%d-%H%M%S', t)}{'-' + reason if reason else ''}.zip"


def stash(folder, data, maximum, now=None, reason=""):
    """Grava um .zip em pasta e fica com os `maximum` mais novos (0: todos) do mesmo jeito: os automáticos (sem motivo) e os de antes de uma mudança (com motivo)
    contam à parte, e uma cópia automática nunca tira a de antes. Devolve o nome."""
    os.makedirs(folder, exist_ok=True)
    name = name_of_file(now, reason)
    full_path = os.path.join(folder, name)
    tmp = f"{full_path}.{os.getpid()}.{secrets.token_hex(4)}.tmp"  # dois ao mesmo tempo não gravam no mesmo .tmp
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.chmod(tmp, 0o600)
    os.replace(tmp, full_path)
    from_before = bool(reason)
    for stale in kept_copies.surplus([x["nome"] for x in list_items(folder) if bool(NAME_RE.match(x["nome"]).group(3)) == from_before], maximum, made=name):
        _remove(os.path.join(folder, stale))
    return name


def list_items(folder):
    """Os .zip de pasta, do mais novo para o mais velho: [{nome, em (AAAA-MM-DDTHH:MM:SS), tamanho, motivo}]."""
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    out = []
    for n in names:
        m = NAME_RE.match(n)
        if not m:
            continue
        h = m.group(2)
        try:
            st = os.stat(os.path.join(folder, n))
        except OSError:
            continue
        out.append({"nome": n, "em": f"{m.group(1)}T{h[:2]}:{h[2:4]}:{h[4:]}", "tamanho": st.st_size, "motivo": REASONS.get(m.group(3) or "", ""),
                    "_ordem": (m.group(1), h, st.st_mtime_ns)})  # dois no mesmo segundo: o gravado por último é o mais novo
    out.sort(key=lambda x: x.pop("_ordem"), reverse=True)
    return out


def open_(folder, name):
    """Os bytes de um .zip de pasta, pelo nome (só os nomes que o app mesmo dá)."""
    if not NAME_RE.match(str(name or "")):
        raise DataError("Não achei esse backup.")
    try:
        with open(os.path.join(folder, name), "rb") as f:
            return f.read()
    except OSError:
        raise DataError("Não achei esse backup.") from None
