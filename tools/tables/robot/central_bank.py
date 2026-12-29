"""O Banco Central: os bancos e os domínios de internet de cada instituição em funcionamento, dos dados abertos dele (licença ODbL, sem chave). Pede só os campos que
usa: nem e-mail, nem telefone, nem endereço."""
import json
import re

import fetch

SOURCE = "https://dadosabertos.bcb.gov.br/dataset/relacao-de-instituicoes-em-funcionamento-no-pais"
SERVICE = "https://olinda.bcb.gov.br/olinda/servico/Instituicoes_em_funcionamento/versao/v1/odata/"
FILE_BYTES = 8 * 1024 * 1024
FEWEST_BANKS, FEWEST_DOMAINS = 80, 300  # menos do que isso, a lista veio pela metade
CNPJ = re.compile(r"\d{8}")  # o começo do CNPJ, que é o da empresa


def _rows(name, fields, get):
    try:
        rows = json.loads(get(f"{SERVICE}{name}?$format=json&$select={','.join(fields)}", FILE_BYTES))["value"]
        return [{field: str(row[field] or "").strip() for field in fields} for row in rows if CNPJ.fullmatch(str(row["CNPJ"]))]
    except (ValueError, LookupError, TypeError) as e:
        raise fetch.WrongPage("a lista do Banco Central mudou de forma") from e


def banks(get=fetch.download):
    """[{cnpj, nome, site}] dos bancos; o site como o banco escreveu lá: «WWW.EXEMPLO.COM.BR», um endereço inteiro ou vazio."""
    rows = _rows("SedesBancoComMultCE", ("CNPJ", "NOME_INSTITUICAO", "SITIO_NA_INTERNET"), get)
    if len(rows) < FEWEST_BANKS:
        raise fetch.WrongPage(f"o Banco Central mandou só {len(rows)} bancos")
    return [{"cnpj": row["CNPJ"], "nome": row["NOME_INSTITUICAO"], "site": row["SITIO_NA_INTERNET"]} for row in rows]


def verified_domains(get=fetch.download):
    """{cnpj: {domínio}} dos domínios que o Banco Central conferiu como da própria instituição, não de outra empresa do grupo."""
    found = {}
    for row in _rows("DominiosVerificados", ("CNPJ", "DOMINIO", "TIPO_DE_DOMINIO"), get):
        if re.fullmatch(r"dom[ií]nio pr[oó]prio", row["TIPO_DE_DOMINIO"].lower()):
            found.setdefault(row["CNPJ"], set()).add(row["DOMINIO"].lower())
    if len(found) < FEWEST_DOMAINS:
        raise fetch.WrongPage(f"o Banco Central mandou os domínios de só {len(found)} instituições")
    return found
