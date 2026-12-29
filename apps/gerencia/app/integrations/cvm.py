"""A cota dos fundos de investimento, pelos dados abertos da CVM (dados.cvm.gov.br), sem chave: o informe diário (um .zip por mês, refeito todo dia,
com a cota de todos os fundos do país) e o cadastro, para achar o fundo pelo nome ou pelo CNPJ. Desde a Resolução 175, quem tem cota é a classe, com
CNPJ próprio, e às vezes a subclasse, com um código. As pastas vêm da tabela dos endereços; o arquivo, da lista que cada pasta mostra; e as colunas, do
cabeçalho, porque a CVM já mudou os nomes uma vez. Aqui só se baixa e se lê, linha por linha; quem guarda e decide quando é o fund_quotas.py."""
import http.client
import os
import re
import tempfile
import unicodedata
import urllib.error
import urllib.request
import zipfile
import zlib

from data import tables

BASE = os.environ.get("GERENCIA_CVM", "")  # só para testes: sem ele, as pastas vêm da tabela
DAILY, REGISTRY = "cvm_daily", "cvm_registry"  # na service-addresses.json
_FOLDERS = {DAILY: "DOC/INF_DIARIO/DADOS", REGISTRY: "CAD/DADOS"}  # no servidor dos testes
USUAL_REGISTRY = "registro_fundo_classe.zip"
FILE_LINK = re.compile(r"""href=["']?([\w.-]{5,80}\.zip)["'\s>]""", re.I)  # só um nome, e nunca outro endereço
CHUNK = 256 * 1024
MAX_DOWNLOAD = 80 * 1024 * 1024  # o mês tem uns 12 MB
MAX_READ = 600 * 1024 * 1024  # e uns 60 MB aberto
MAX_LINE, MAX_PAGE = 8192, 1024 * 1024
DATE_RE = re.compile(rb"^\d{4}-\d{2}-\d{2}$")
SUBCLASS_RE = re.compile(r"^[A-Z0-9]{1,30}$")
NO_ANSWER = "A CVM não respondeu. O GerencIA tenta de novo mais tarde."
STRANGE = "O arquivo da CVM veio diferente do esperado."


class Erro(Exception):
    """O que deu errado, numa frase para a tela."""


def clean_cnpj(v):
    """Só os 14 números; "" se não são 14."""
    n = re.sub(r"\D", "", str(v or ""))
    return n if len(n) == 14 else ""


def clean_subclass(v):
    s = str(v or "").strip().upper()
    return s if SUBCLASS_RE.match(s) else ""


def _folder(name):
    return f"{BASE}/{_FOLDERS[name]}" if BASE else tables.address(name)


def list_files(name, timeout=20):
    """Os .zip que a pasta da CVM mostra. Vazio quando ela não abre ou não é mais uma lista: aí vale o nome de sempre."""
    try:
        with urllib.request.urlopen(urllib.request.Request(_folder(name) + "/", headers={"User-Agent": "Mozilla/5.0"}), timeout=timeout) as r:
            return sorted(set(FILE_LINK.findall(r.read(MAX_PAGE).decode("utf-8", "replace"))))
    except (OSError, ValueError, http.client.HTTPException) as e:
        if isinstance(e, urllib.error.HTTPError):
            e.close()
        return []


def daily_url(month, files):
    """O endereço do informe diário de um mês (AAAA-MM), pela lista da pasta; "" quando ela diz que o mês ainda não existe."""
    digits = month.replace("-", "")
    usual = f"inf_diario_fi_{digits}.zip"
    of_month = [f for f in files if re.search(rf"(?<!\d){digits}(?!\d)", f)]
    if usual not in of_month and len(of_month) == 1:
        usual = of_month[0]
    elif not of_month and any(re.search(r"(?<!\d)20\d{4}(?!\d)", f) for f in files):
        return ""
    return f"{_folder(DAILY)}/{usual}"


def registry_url(files):
    """O endereço do cadastro das classes. O histórico e o dicionário das colunas não servem."""
    others = [f for f in files if "classe" in f.lower() and not re.search(r"hist|meta", f, re.I)]
    return f"{_folder(REGISTRY)}/{others[0] if USUAL_REGISTRY not in files and len(others) == 1 else USUAL_REGISTRY}"


def download(url, since="", timeout=30):
    """(o arquivo num temporário, o Last-Modified). (None, since) quando não mudou desde lá; (None, "") quando ele não existe."""
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "*/*", **({"If-Modified-Since": since} if since else {})}
    out = tempfile.TemporaryFile()  # noqa: SIM115
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
            size = 0
            while chunk := r.read(CHUNK):
                size += len(chunk)
                if size > MAX_DOWNLOAD:
                    raise Erro(STRANGE)
                out.write(chunk)
            expected = r.headers.get("Content-Length")
            if expected and expected.isdigit() and int(expected) != size:
                raise Erro(NO_ANSWER)
            out.seek(0)
            return out, str(r.headers.get("Last-Modified") or "")[:60]
    except urllib.error.HTTPError as e:
        e.close()
        out.close()
        if e.code in (304, 404):
            return None, since if e.code == 304 else ""
        raise Erro(NO_ANSWER) from None
    except (OSError, ValueError, http.client.HTTPException):
        out.close()
        raise Erro(NO_ANSWER) from None
    except BaseException:
        out.close()
        raise


def rows(file, wanted):
    """As linhas de um CSV de dentro do .zip, em listas de bytes; a primeira é o cabeçalho. wanted: o jeito do nome; o .zip com um CSV só não precisa dele."""
    try:
        with zipfile.ZipFile(file) as z:
            names = [n for n in z.namelist() if n.lower().endswith(".csv")]
            name = names[0] if len(names) == 1 else next((n for n in names if re.search(wanted, n, re.I)), None)
            if not name:
                raise Erro(STRANGE)
            with z.open(name) as f:
                read = 0
                while line := f.readline(MAX_LINE):
                    read += len(line)
                    if read > MAX_READ:
                        raise Erro(STRANGE)
                    yield line.rstrip(b"\r\n").split(b";")
    except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError):
        raise Erro(STRANGE) from None


# De cada coluna: os nomes que ela já teve, o de agora primeiro, e o jeito do nome, para o dia em que a CVM mudar de novo
CNPJ = ("CNPJ_FUNDO_CLASSE", "CNPJ_CLASSE", "CNPJ_FUNDO"), r"CNPJ_.*(CLASSE|FUNDO)"
SUBCLASS = ("ID_SUBCLASSE",), r"(ID|CD|COD|CODIGO).*SUBCLASSE"
DAY = ("DT_COMPTC",), r"(DT|DATA)_(COMPT|REF|COTA|QUOTA).*"
QUOTA = ("VL_QUOTA", "VL_COTA"), r"(VL|VALOR)_(DA_)?(QUOTA|COTA)"
CLASS_ID = ("ID_REGISTRO_CLASSE",), r"ID_(?!SUB).*CLASSE"
CLASS_TYPE = ("TIPO_CLASSE",), r"(TIPO|TP)_.*CLASSE"
NAME = ("DENOMINACAO_SOCIAL",), r"(DENOMINACAO|DENOM|NOME).*"
STATE = ("SITUACAO",), r"(SITUACAO|SIT)(_.*)?"


def _columns(header, *wanted, optional=()):
    """A posição de cada coluna. Um nome novo só vale quando uma coluna só tem aquele jeito: na dúvida, o arquivo não serve."""
    plain = ["".join(c for c in unicodedata.normalize("NFKD", h.decode("latin-1")) if not unicodedata.combining(c)).strip().strip('"').upper() for h in header]
    out = []
    for names, pattern in wanted:
        position = next((plain.index(n) for n in names if n in plain), None)
        if position is None:
            alike = [i for i, c in enumerate(plain) if re.fullmatch(pattern, c)]
            position = alike[0] if len(alike) == 1 else None
        if position is None and (names, pattern) not in optional:
            raise Erro(STRANGE)
        out.append(position)
    return out


def read_quotas(file, wanted, today):
    """{(cnpj, subclasse): {preco, em}}: a cota mais nova de cada fundo pedido. A cota zero e a de um dia que não chegou não valem."""
    lines = rows(file, "inf_diario")
    i_cnpj, i_sub, i_date, i_quota = _columns(next(lines, []), CNPJ, SUBCLASS, DAY, QUOTA, optional=[SUBCLASS])
    last = max(x for x in (i_cnpj, i_sub, i_date, i_quota) if x is not None)
    numbers = {}
    for cnpj, _sub in wanted:  # no arquivo, o CNPJ vem com a pontuação
        numbers[cnpj.encode()] = cnpj
        numbers[f"{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:]}".encode()] = cnpj
    limit, out, mixed = today.encode(), {}, set()
    for p in lines:
        cnpj = numbers.get(p[i_cnpj]) if len(p) > last else None
        if not cnpj:
            continue
        key = (cnpj, p[i_sub].decode("ascii", "replace").strip().upper() if i_sub is not None else "")
        day = p[i_date]
        if key not in wanted or not DATE_RE.match(day) or day > limit or (key in out and out[key]["em"] > day.decode()):
            continue
        try:
            quota = round(float(p[i_quota]), 10)
        except ValueError:
            continue
        if not 0 < quota < 1e12:
            continue
        if key in out and out[key]["em"] == day.decode():
            if i_sub is None and out[key]["preco"] != quota:  # duas cotas no mesmo dia: há subclasses, e a coluna delas mudou de nome
                mixed.add(key)
            continue
        out[key] = {"preco": quota, "em": day.decode()}
    if mixed:
        raise Erro(STRANGE)
    return out


def read_registry(file):
    """[(cnpj, subclasse, nome)] dos fundos com informe diário que existem hoje; a subclasse vem antes da classe dela, que quase nunca tem cota própria."""
    text = lambda b: " ".join(b.decode("latin-1").split())  # noqa: E731
    subs = {}
    lines = rows(file, "subclasse")
    i_class, i_id, i_name, i_state = _columns(next(lines, []), CLASS_ID, SUBCLASS, NAME, STATE)
    for p in lines:
        if len(p) > max(i_class, i_id, i_name, i_state) and not p[i_state].startswith(b"Cancel") and clean_subclass(text(p[i_id])):
            subs.setdefault(p[i_class], []).append((clean_subclass(text(p[i_id])), text(p[i_name])[:150]))
    out = []
    lines = rows(file, r"(?<!sub)classe")
    i_class, i_cnpj, i_type, i_name, i_state = _columns(next(lines, []), CLASS_ID, CNPJ, CLASS_TYPE, NAME, STATE)
    for p in lines:
        if len(p) <= max(i_class, i_cnpj, i_type, i_name, i_state) or b"FIF" not in p[i_type] or p[i_state].startswith(b"Cancel"):
            continue
        cnpj, name = clean_cnpj(text(p[i_cnpj]).zfill(14)), text(p[i_name])[:150]
        if cnpj and name:
            out += [(cnpj, sub, f"{name} · {sub_name}") for sub, sub_name in subs.get(p[i_class], [])] + [(cnpj, "", name)]
    return out
