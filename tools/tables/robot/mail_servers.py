"""Os servidores de e-mail (mail-servers.json): toda semana, o robô compara a tabela com a lista aberta do Thunderbird, que é a que os programas de e-mail usam, e pergunta a
cada servidor o que ele aceita, antes de qualquer login. Não muda a tabela: diz o que uma pessoa confere."""
import imaplib
import re
import ssl

import fetch

TABLE, SOURCE = "mail-servers", "https://github.com/thunderbird/autoconfig/tree/master/ispdb"
FILE = "https://raw.githubusercontent.com/thunderbird/autoconfig/master/ispdb/{}.xml"
FILE_BYTES, TIMEOUT, TRIES = 256 * 1024, 20, 3


def reading(row):
    """O nome desta leitura no registro."""
    return f"E-mail do {row['nome']}"


def find_listed(text):
    """[(servidor, porta, aceita senha)] das entradas protegidas que o arquivo do Thunderbird traz."""
    found = []
    for block in re.findall(r'(?s)<incomingServer type="imap">(.{1,4000}?)</incomingServer>', text):
        def values(tag, block=block):
            return [v.strip() for v in re.findall(rf"<{tag}>([^<]{{1,200}})</{tag}>", block)]
        if "SSL" in values("socketType") and values("hostname") and values("port"):
            found.append((values("hostname")[0].lower(), values("port")[0], any(v.startswith("password-") for v in values("authentication"))))
    if not found:
        raise fetch.WrongPage("não achei o servidor no arquivo do Thunderbird")
    return found


def takes_password(server, port, connect=None):
    """O que o servidor diz antes do login: o LOGINDISABLED quer dizer que senha nenhuma entra."""
    connect = connect or (lambda: imaplib.IMAP4_SSL(server, port, ssl_context=ssl.create_default_context(), timeout=TIMEOUT))
    for turn in range(TRIES):
        try:
            with connect() as c:
                offers = set(c.capabilities)
                return "LOGINDISABLED" not in offers or "AUTH=PLAIN" in offers
        except (OSError, imaplib.IMAP4.error) as e:
            if turn == TRIES - 1:
                raise fetch.FetchError(f"o servidor não respondeu ({type(e).__name__})") from e
    return None


def compare(row, get=fetch.download, ask=takes_password):
    """[o que mudou no provedor, em frases]."""
    server, port, off, news = row["servidor"], row["porta"], row.get("senha") == "nao", []
    if ask(server, port) == off:
        news.append(f"{server} {'voltou a aceitar' if off else 'não aceita mais'} senha")
    if row.get("thunderbird"):
        listed = find_listed(get(FILE.format(row["thunderbird"]), FILE_BYTES).decode("utf-8", "replace"))
        mine = next((x for x in listed if x[:2] == (server, str(port))), None)
        if not mine:
            news.append(f"o Thunderbird usa {', '.join(f'{host}, porta {p}' for host, p, _ in listed)}, e a tabela diz {server}, porta {port}")
        elif mine[2] == off:
            news.append(f"na lista do Thunderbird, {server} {'voltou a aceitar' if off else 'não aceita mais'} senha")
    return news
