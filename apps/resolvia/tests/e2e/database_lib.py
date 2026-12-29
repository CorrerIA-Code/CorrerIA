# What the ResolvIA of a visual test keeps (in the banco, resolvia.db; shared/database.js), read from outside while it runs. guardado(DATA) is what the
# resolvia.json had; guardado(DATA, "uso_ia"), the other documents. Nothing saved: FileNotFoundError.
import json, os, sqlite3

# the top keys that are lists; the other tables are {id: value}
LISTAS = {("dados", "consertos"), ("apagados", "itens"), ("historico_itens", "feitas"), ("uso_ia", "ultimas")}


def guardado(pasta, doc="dados", app="resolvia"):
    arq = f"{pasta}/{app}.db"
    if not os.path.exists(arq):  # an app that keeps files, or that could not make the banco
        with open(f"{pasta}/{app if doc == 'dados' else doc}.json", encoding="utf-8") as f:
            return json.load(f)
    con = sqlite3.connect(f"file:{arq}?mode=ro", uri=True, timeout=10)
    try:
        con.execute("BEGIN")
        out = {}
        for chave, dados in con.execute("SELECT chave, dados FROM geral WHERE doc = ? ORDER BY ordem", (doc,)).fetchall():
            v = json.loads(dados)
            if chave.startswith("@") and isinstance(v, dict) and set(v) == {"tabela"}:
                chave = chave[1:]
                linhas = con.execute(f"SELECT id, dados FROM {v['tabela']} ORDER BY ordem").fetchall()
                v = [json.loads(d) for _, d in linhas] if (doc, chave) in LISTAS else {i: json.loads(d) for i, d in linhas}
            out[chave] = v
        if not out:
            raise FileNotFoundError(f"{doc}: nothing in {arq}")
        return out
    finally:
        con.close()
