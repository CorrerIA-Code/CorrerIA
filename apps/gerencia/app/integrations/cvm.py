"""A cota dos fundos de investimento, pelos dados abertos da CVM (dados.cvm.gov.br), sem chave: o informe diário (um .zip por mês, refeito todo dia,
com a cota de todos os fundos do país) e o cadastro, para achar o fundo pelo nome ou pelo CNPJ. Desde a Resolução 175, quem tem cota é a classe, com
CNPJ próprio, e às vezes a subclasse, com um código. Aqui só se baixa e se lê, linha por linha; quem guarda e decide quando é o fund_quotas.py."""
import http.client
import os
import re
import tempfile
import urllib.error
import urllib.request
import zipfile
import zlib

BASE = os.environ.get("GERENCIA_CVM", "https://dados.cvm.gov.br/dados/FI")
REGISTRY = "CAD/DADOS/registro_fundo_classe.zip"
CHUNK = 256 * 1024
MAX_DOWNLOAD = 80 * 1024 * 1024  # o mês tem uns 12 MB
MAX_READ = 600 * 1024 * 1024  # e uns 60 MB aberto
MAX_LINE = 8192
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


def daily_path(month):
    """O arquivo do informe diário de um mês (AAAA-MM)."""
    return f"DOC/INF_DIARIO/DADOS/inf_diario_fi_{month.replace('-', '')}.zip"


def download(path, since="", base=None, timeout=30):
    """(o arquivo num temporário, o Last-Modified). (None, since) quando não mudou desde lá; (None, "") quando ele não existe."""
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "*/*", **({"If-Modified-Since": since} if since else {})}
    out = tempfile.TemporaryFile()  # noqa: SIM115
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{base or BASE}/{path}", headers=headers), timeout=timeout) as r:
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


def rows(file, name_part):
    """As linhas de um CSV de dentro do .zip, em listas de bytes; a primeira é o cabeçalho."""
    try:
        with zipfile.ZipFile(file) as z:
            name = next((n for n in z.namelist() if name_part in n and n.lower().endswith(".csv")), None)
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


def _columns(header, *names):
    """A posição de cada coluna; o nome pode ter mudado de FUNDO para FUNDO_CLASSE, e a subclasse não existia."""
    found = {c.decode("ascii", "replace").strip().upper(): i for i, c in enumerate(header)}
    out = []
    for options in names:
        position = next((found[o] for o in options if o in found), None)
        if position is None and None not in options:
            raise Erro(STRANGE)
        out.append(position)
    return out


def read_quotas(file, wanted, today):
    """{(cnpj, subclasse): {preco, em}}: a cota mais nova de cada fundo pedido. A cota zero e a de um dia que não chegou não valem."""
    lines = rows(file, "inf_diario_fi_")
    i_cnpj, i_sub, i_date, i_quota = _columns(next(lines, []), ("CNPJ_FUNDO_CLASSE", "CNPJ_FUNDO"), ("ID_SUBCLASSE", None), ("DT_COMPTC",), ("VL_QUOTA",))
    last = max(x for x in (i_cnpj, i_sub, i_date, i_quota) if x is not None)
    numbers = {}
    for cnpj, _sub in wanted:  # no arquivo, o CNPJ vem com a pontuação
        numbers[cnpj.encode()] = cnpj
        numbers[f"{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:]}".encode()] = cnpj
    limit, out = today.encode(), {}
    for p in lines:
        cnpj = numbers.get(p[i_cnpj]) if len(p) > last else None
        if not cnpj:
            continue
        key = (cnpj, p[i_sub].decode("ascii", "replace").strip().upper() if i_sub is not None else "")
        day = p[i_date]
        if key not in wanted or not DATE_RE.match(day) or day > limit or (key in out and out[key]["em"] >= day.decode()):
            continue
        try:
            quota = float(p[i_quota])
        except ValueError:
            continue
        if 0 < quota < 1e12:
            out[key] = {"preco": round(quota, 10), "em": day.decode()}
    return out


def read_registry(file):
    """[(cnpj, subclasse, nome)] dos fundos com informe diário que existem hoje; a subclasse vem antes da classe dela, que quase nunca tem cota própria."""
    text = lambda b: " ".join(b.decode("latin-1").split())  # noqa: E731
    subs = {}
    lines = rows(file, "registro_subclasse")
    i_class, i_id, i_name, i_state = _columns(next(lines, []), ("ID_REGISTRO_CLASSE",), ("ID_SUBCLASSE",), ("DENOMINACAO_SOCIAL",), ("SITUACAO",))
    for p in lines:
        if len(p) > max(i_class, i_id, i_name, i_state) and not p[i_state].startswith(b"Cancel") and clean_subclass(text(p[i_id])):
            subs.setdefault(p[i_class], []).append((clean_subclass(text(p[i_id])), text(p[i_name])[:150]))
    out = []
    lines = rows(file, "registro_classe")
    i_class, i_cnpj, i_type, i_name, i_state = _columns(next(lines, []), ("ID_REGISTRO_CLASSE",), ("CNPJ_CLASSE",), ("TIPO_CLASSE",), ("DENOMINACAO_SOCIAL",), ("SITUACAO",))
    for p in lines:
        if len(p) <= max(i_class, i_cnpj, i_type, i_name, i_state) or b"FIF" not in p[i_type] or p[i_state].startswith(b"Cancel"):
            continue
        cnpj, name = clean_cnpj(text(p[i_cnpj]).zfill(14)), text(p[i_name])[:150]
        if cnpj and name:
            out += [(cnpj, sub, f"{name} · {sub_name}") for sub, sub_name in subs.get(p[i_class], [])] + [(cnpj, "", name)]
    return out
