"""As novidades da versão, no Sobre: o que o CHANGELOG.md diz da versão que está rodando e das anteriores (o release-notes.js é a mesma leitura
nos apps em Node). Na imagem, o CHANGELOG.md fica ao lado do server.py (o Dockerfile copia); no computador e nos testes, uma pasta acima."""
import os
import re

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # a pasta app
ALL_PLACES = (os.path.join(HERE, "CHANGELOG.md"), os.path.join(HERE, "..", "CHANGELOG.md"))
HOW_MANY_LIST = 6  # a que está rodando e as cinco de antes


def _clean(t):
    """Uma linha só, sem as crases e com o nome de cada link; o **negrito** fica, para a tela. O R$ não se separa do número no fim da linha."""
    t = re.sub(r"\s+", " ", re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t).replace("`", "")).strip()
    return re.sub(r"\$ (?=[-−]?\d)", "$\u00a0", t)


def separate(text, how_many_of=HOW_MANY_LIST):
    """[{"versao": "1.2.3", "itens": ["**Nome**: o que mudou"]}], da mais nova para a mais velha."""
    versions, is_open = [], False
    for row in str(text or "").splitlines():
        m = re.match(r"##\s+(\d[\d.]*)", row)
        if m:
            if len(versions) == how_many_of:
                break
            versions.append({"versao": m[1], "itens": []})
        elif versions and row.strip():
            items, m = versions[-1]["itens"], re.match(r"\s*[-*]\s+(.*)$", row)
            if m or not is_open:
                items.append(m[1] if m else row)
            else:  # a linha quebrada continua o item
                items[-1] += " " + row
        is_open = bool(versions and row.strip() and not row.startswith("##"))
    for v in versions:
        v["itens"] = [x for x in map(_clean, v["itens"]) if x]
    return [v for v in versions if v["itens"]]


def read(places=ALL_PLACES, how_many_of=HOW_MANY_LIST):
    """As versões do CHANGELOG.md; [] sem o arquivo: o cartão não aparece."""
    for file in places:
        try:
            with open(file, encoding="utf-8") as f:
                return separate(f.read(), how_many_of)
        except (OSError, UnicodeDecodeError):
            continue
    return []
