# What the CronologIA of a visual test keeps (in the banco, cronologia.db; shared/database.js), read from outside while it runs. guardado(DATA) is what
# the cronologia.json had; guardado(DATA, "uso_ia"), the other documents. Nothing saved: FileNotFoundError.
import json, os, sqlite3

# the top keys that are lists; the other tables are {id: value}
ALL_LISTS = {("dados", "carros"), ("dados", "carros_saidos"), ("apagados", "itens"), ("voos", "voos"), ("uso_ia", "ultimas"),
          ("dados", "lancamentos"), ("dados", "recorrencias")}  # the GerencIA beside this one (guardado(pasta, app="gerencia"))


def kept(folder, doc="dados", app="cronologia"):
    file = f"{folder}/{app}.db"
    if not os.path.exists(file):  # an app that keeps files, or that could not make the banco
        with open(f"{folder}/{app if doc == 'dados' else doc}.json", encoding="utf-8") as f:
            return json.load(f)
    con = sqlite3.connect(f"file:{file}?mode=ro", uri=True, timeout=10)
    try:
        con.execute("BEGIN")
        out = {}
        for key, data in con.execute("SELECT chave, dados FROM geral WHERE doc = ? ORDER BY ordem", (doc,)).fetchall():
            v = json.loads(data)
            if key.startswith("@") and isinstance(v, dict) and set(v) == {"tabela"}:
                key = key[1:]
                rows = con.execute(f"SELECT id, dados FROM {v['tabela']} ORDER BY ordem").fetchall()
                v = [json.loads(d) for _, d in rows] if (doc, key) in ALL_LISTS else {i: json.loads(d) for i, d in rows}
            out[key] = v
        if not out:
            raise FileNotFoundError(f"{doc}: nothing in {file}")
        return out
    finally:
        con.close()


def if_any(folder, doc="dados"):
    """The same, {} while nothing is saved."""
    try:
        return kept(folder, doc)
    except FileNotFoundError:
        return {}
