"""Onde cada estado mostra a nota do consumidor (NFC-e) pela chave, da lista do ENCAT, o encontro das secretarias da Fazenda. A tabela guarda o endereço que os módulos abrem
e o que o ENCAT dizia quando ele foi escolhido: quando o do ENCAT muda, o novo entra sozinho, se é do governo do próprio estado. O resto vira issue."""
import html
import json
import re
import unicodedata

import fetch
import links

SOURCE = "https://nfce.encat.org/consulte-sua-nota-qr-code-versao-2-0/"
NAME = "Consulta da nota em cada estado"
STATES = {"acre": "AC", "alagoas": "AL", "amapa": "AP", "amazonas": "AM", "bahia": "BA", "ceara": "CE", "distrito federal": "DF", "espirito santo": "ES", "goias": "GO", "maranhao": "MA", "mato grosso": "MT",
          "mato grosso do sul": "MS", "minas gerais": "MG", "para": "PA", "paraiba": "PB", "parana": "PR", "pernambuco": "PE", "piaui": "PI", "rio de janeiro": "RJ", "rio grande do norte": "RN",
          "rio grande do sul": "RS", "rondonia": "RO", "roraima": "RR", "santa catarina": "SC", "sao paulo": "SP", "sergipe": "SE", "tocantins": "TO"}
ADDRESS = re.compile(r"(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})(/[\w./-]{0,150})?\??", re.I | re.A)


def _plain(cell):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", cell)).split())


def _key(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c)).strip()


def read_page(text):
    """{estado: o endereço de produção, como está escrito}. A tabela só de homologação, que é a de teste das lojas, fica de fora."""
    found = {}
    for table in re.findall(r"(?s)<table.*?</table>", text):
        rows = [[_plain(c) for c in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", row)] for row in re.findall(r"(?s)<tr.*?</tr>", table)]
        if not rows or len(rows[0]) < 2 or "PRODUÇÃO" not in rows[0][1].upper():
            continue
        for cells in rows[1:]:
            state = STATES.get(_key(cells[0])) if len(cells) > 1 else None
            if not state or state in found:
                raise fetch.WrongPage(f"não entendi a linha «{' | '.join(cells)[:80]}»")
            found[state] = cells[1]
    if len(found) != len(STATES):
        raise fetch.WrongPage(f"achei {len(found)} dos 27 estados")
    return found


def government_address(written, state):
    """(o domínio, o caminho) de um endereço do governo deste estado; None no que não é."""
    m = ADDRESS.fullmatch(written.strip())
    host = m.group(1).lower() if m else ""
    return (host, m.group(2) or "/") if host.endswith(f".{state.lower()}.gov.br") else None


def choose(written, state, visitor):
    """O endereço para a tabela: com https, se ele abre assim; senão, com http, que o navegador troca quando dá."""
    host, path = government_address(written, state)
    secure = f"https://{host}{path}"
    return secure if visitor.look(secure)[0] == links.OPENED else f"http://{host}{path}"


def update(table, today, get=fetch.page, visitor=None):
    """(a tabela nova ou None, [o que mudou], {estado: o endereço que não encaixa})."""
    states, changed, refused = dict(table["data"]["estados"]), [], {}
    for state, written in read_page(get(SOURCE)).items():
        if written == states[state]["encat"]:
            continue
        if not government_address(written, state):
            refused[state] = written
            continue
        states[state] = {"consulta": choose(written, state, visitor or links.Visitor()), "encat": written}
        changed.append(f"{state}: {states[state]['consulta']}")
    return ({**table, "updated": today, "data": {**table["data"], "estados": states}} if changed else None), changed, refused


def dump(table):
    """Um estado por linha: a mudança aparece no git."""
    line, data = (lambda value: json.dumps(value, ensure_ascii=False)), table["data"]
    head = "".join(f'"{k}": {line(table[k])},\n' for k in ("name", "updated", "source", "about"))
    rows = ",\n".join(f'{line(state)}: {line(row)}' for state, row in sorted(data["estados"].items()))
    return f'{{\n{head}"data": {{\n"nacional": {line(data["nacional"])},\n"estados": {{\n{rows}\n}}\n}}\n}}\n'
