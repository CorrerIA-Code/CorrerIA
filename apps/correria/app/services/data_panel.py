"""Os Dados do CorrerIA (Configurações › Dados): exportar, o backup na pasta share, importar, as versões anteriores e o Começar do zero.

É um .zip com os arquivos de /data e um `correria.json` dizendo de que app e de que versão é. Leva TUDO, também o token da Meta, a chave
secreta e as conversas: por isso fica com a permissão só do dono do arquivo, e a tela avisa para guardar como uma senha."""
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
FILES = ("config.json", "conversas.json", "mcp.json", "rondas.json", "rondas_minhas.json", "ronda_pulos.json", "lembrancas.json", "uso_ia.json", "youtube.json", "custo_ia.json", "planilhas.json", "emails_gov.json", "agendas.json", "rastreio.json", "paginas.json", "assuntos.json", "radio.json")
# O que o Começar do zero apaga: as conversas, as rondas, o Uso da IA, as encomendas, as páginas vigiadas, os assuntos acompanhados, as rádios favoritas e as escolhas das planilhas, dos e-mails do governo e das agendas (o
# login do Google, a chave do rastreio e o que chegou por e-mail saem junto, pelo servidor, e nunca entram no arquivo). Ficam as configurações e as IAs
# conectadas. A Memória da IA não é daqui (é de todos os apps, na pasta share): não entra no arquivo nem é apagada.
DO_ZERO = ("conversas.json", "rondas.json", "rondas_minhas.json", "ronda_pulos.json", "uso_ia.json", "planilhas.json", "emails_gov.json", "agendas.json", "rastreio.json", "paginas.json", "assuntos.json", "radio.json")
MISNAMED = {"emails_gov.json": "gov_mailbox.json"}  # o nome errado com que umas versões de 29/12/2026 puseram no backup
MANIFESTO = "correria.json"
MAX_ZIP = 30 * 1024 * 1024       # o arquivo que chega
MAX_FILE = 25 * 1024 * 1024   # cada arquivo dentro dele, aberto
# Os erros do Importar iguais nos 8 apps
IS_NOT = "Este arquivo não é um backup do CorrerIA. Escolha o arquivo de um Exportar ou de um backup."
INCOMPLETE = "O arquivo está incompleto ou não é um backup. Baixe de novo e tente outra vez."
MAX_BACKUPS, MAX_VERSIONS = 10, 3
NAME_RE = re.compile(r"^correria-(\d{4}-\d{2}-\d{2})-(\d{6})(?:-([a-z]+))?\.zip$")
REASONS = {"importar": "antes de importar", "restaurar": "antes de restaurar", "zero": "antes de começar do zero",
           "antiga": "de quando o CorrerIA estava numa versão antiga"}


class DataError(ValueError):
    """O que dizer à pessoa."""


def _open_file(full_path):
    with open(full_path, "rb") as f:
        return f.read()


def build_zip(data_dir, version, now_iso, outside=(), read=_open_file):
    """O .zip com os arquivos que existem em data_dir (menos os de `fora`: os que não abriram). ler(caminho) dá o que há em cada um (alguns moram no
    banco). Devolve os bytes."""
    exit_ = io.BytesIO()
    inside = []
    with zipfile.ZipFile(exit_, "w", zipfile.ZIP_DEFLATED) as z:
        for name in (n for n in FILES if n not in outside):
            with contextlib.suppress(OSError):
                z.writestr(name, read(os.path.join(data_dir, name)))
                inside.append(name)
        z.writestr(MANIFESTO, json.dumps({"app": "correria", "nome": "CorrerIA", "versao": version, "gravado_em": now_iso, "arquivos": inside},
                                         ensure_ascii=False))
    return exit_.getvalue()


def _do_zip(z, name):
    """O texto de um arquivo do .zip, com o tamanho conferido antes de ler: um .zip de poucos KB pode abrir em GB."""
    if z.getinfo(name).file_size > MAX_FILE:
        raise DataError(f"Um arquivo do backup passa de {MAX_FILE // 1048576} MB, o máximo para importar.")
    return z.read(name).decode("utf-8")


def read_zip(data):
    """Confere um .zip do CorrerIA e devolve ({arquivo: texto}, manifesto). DataError diz o que há de errado."""
    if not data or len(data) > MAX_ZIP:
        raise DataError(f"O arquivo passa de {MAX_ZIP // 1048576} MB, o máximo para importar." if data else "Escolha o arquivo do backup.")
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        names = z.namelist()
        if MANIFESTO not in names:
            raise DataError(IS_NOT)
        man = json.loads(_do_zip(z, MANIFESTO))
        if not isinstance(man, dict) or man.get("app") != "correria":
            raise DataError(IS_NOT)
        files = {}
        for name in FILES:
            no_zip = name if name in names else MISNAMED.get(name)
            if no_zip not in names:
                continue
            text = _do_zip(z, no_zip)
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
            if z.getinfo(name).file_size > MAX_FILE:
                return None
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
    """Grava um .zip em pasta e fica com os `maximo` mais novos do mesmo jeito: os automáticos (sem motivo) e os de antes de uma mudança (com motivo)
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
    for stale in [x["nome"] for x in list_items(folder) if bool(NAME_RE.match(x["nome"]).group(3)) == from_before][maximum:]:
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
