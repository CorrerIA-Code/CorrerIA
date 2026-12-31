"""Os nomes que a tela sugere e que mudam quando a empresa muda (programas de milhas, níveis de conta e clubes de loja), da tabela suggested-names. O que a pessoa já
escreveu fica como está."""
import re

TABLE = "suggested-names"
NETWORK = re.compile(r"[a-z0-9]+(?: [a-z0-9]+)*")


def _is_name(value):
    return isinstance(value, str) and 2 <= len(value) <= 40 and value == value.strip() and value.isprintable() and "<" not in value


def check_table(data):
    """Confere a tabela ({"milhas": [nomes], "niveis": [nomes], "garantia_meses": 12, "clubes": [{redes, nome}]}); levanta ValueError."""
    if not isinstance(data, dict):
        raise ValueError("os nomes sugeridos")
    for key in ("milhas", "niveis"):
        names = data.get(key)
        if not isinstance(names, list) or not 1 <= len(names) <= 60 or not all(map(_is_name, names)) or len({n.lower() for n in names}) != len(names):
            raise ValueError(f"os nomes de {key}")
    months = data.get("garantia_meses")
    if type(months) is not int or not 1 <= months <= 120:
        raise ValueError("os meses da garantia do cartão")
    clubs = data.get("clubes")
    if not isinstance(clubs, list) or not 1 <= len(clubs) <= 200 or not all(isinstance(c, dict) and (c.get("nome") == "" or _is_name(c.get("nome"))) for c in clubs):
        raise ValueError("os clubes")
    networks = [n for c in clubs for n in (c.get("redes") if isinstance(c.get("redes"), list) and c["redes"] else [None])]
    if not all(isinstance(n, str) and 4 <= len(n) <= 40 and NETWORK.fullmatch(n) for n in networks) or len(set(networks)) != len(networks):
        raise ValueError("a rede de um clube")
