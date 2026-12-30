"""Os códigos dos aplicativos das lojas de jogos (shared/tables/store-codes.json), que o robô lê dos projetos abertos (tools/tables/robot/app_codes.py). Aqui se confere a
tabela: a que não passa inteira não entra. São só códigos: o endereço de cada loja fica no game_stores.py."""
import base64
import re

UUID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
VERSION = r"\d{1,6}(?:\.\d{1,8}){1,3}"
SHAPES = {
    "epic": {"cliente": r"[0-9a-f]{32}", "segredo": r"[0-9a-f]{32}"},
    "gog": {"cliente": r"\d{10,25}", "segredo": r"[0-9a-f]{64}"},
    "xbox": {"cliente": UUID},
    "amazon": {"aparelho": r"A[0-9A-Z]{9,15}", "versao": VERSION, "programa": VERSION, "sistema": VERSION, "chave": UUID},
    "ea": {"cliente": r"[A-Z][A-Z0-9_]{3,40}", "consulta": r"[A-Z][A-Z0-9-]{3,40}"},
    "ubisoft": {"aplicativo": UUID},
    "psn": {"acesso": r"[A-Za-z0-9+/]{40,120}={0,2}", "compras": r"[0-9a-f]{64}"},
}
PSN_PAIR = re.compile(rf"({UUID}):[A-Za-z0-9]{{8,40}}")


def psn_client(access):
    """O código do aplicativo, de dentro do acesso («código:segredo», em base64); "" quando não é um."""
    try:
        m = PSN_PAIR.fullmatch(base64.b64decode(access, validate=True).decode("ascii"))
    except ValueError:
        return ""
    return m.group(1) if m else ""


def check_table(data):
    """Confere a tabela inteira; levanta ValueError no primeiro erro."""
    for store, fields in SHAPES.items():
        codes = data.get(store) if isinstance(data, dict) else None
        if not isinstance(codes, dict) or not all(isinstance(codes.get(field), str) and re.fullmatch(shape, codes[field]) for field, shape in fields.items()):
            raise ValueError(f"os códigos das lojas: {store}")
    if not psn_client(data["psn"]["acesso"]):
        raise ValueError("os códigos das lojas: o acesso da PlayStation")
