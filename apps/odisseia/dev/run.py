"""O OdisseIA no computador, com o TMDB e o IGDB de mentira dos testes (títulos e jogos inventados) e Ana e Beto de exemplo.
As lojas de jogos também são as de mentira (tests/fake_stores.py): a Steam conectada, os preços e o Grátis na Epic.

    python3 dev/run.py            abre em http://127.0.0.1:8099 (a chave do TMDB de mentira já vem posta)
    python3 dev/run.py --vazio    sem nenhum título
"""
import os
import sys
import time
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests"))
import support  # noqa: E402
import fake_stores  # noqa: E402

S = support.S
port = int(os.environ.get("PORTA", "8099"))
support.clear()
S.store_key(support.KEY)
S.store_igdb(support.IGDB_ID, support.IGDB_SECRET)
FAKE_ONES = fake_stores.Fake()
FAKE_ONES.today = fake_stores.datetime.now(fake_stores.timezone.utc)
S.LJ.ASK_FOR = FAKE_ONES.ask_for  # nada sai para as lojas de verdade
if "--vazio" not in sys.argv:
    S.add({"tipo": "serie", "tmdb": 202, "situacao": "quero"}, "person.ana")
    S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"}, "person.beto")
    S.add({"tipo": "serie", "tmdb": 204, "situacao": "visto"}, "person.ana")
    S.add({"tipo": "filme", "tmdb": 103, "situacao": "visto"}, "")
    S.add({"tipo": "jogo", "igdb": 701, "situacao": "visto"}, "person.beto")
    S.add({"tipo": "jogo", "igdb": 703, "situacao": "quero"}, "person.ana")
    S.change_settings({"tipos": {"livro": True}})
    S.add({"tipo": "livro", "ol": 901, "situacao": "quero"}, "person.ana")
    S.add({"tipo": "livro", "ol": 902, "situacao": "visto"}, "person.beto")
    d = S.read()
    for kind, name in (("filme", "Para ver em família"), ("filme", "Clássicos"), ("serie", "Para ver a dois"), ("jogo", "Para jogar junto"), ("livro", "Para ler nas férias")):
        S.R.change_categories(d, {"acao": "nova", "tipo": kind, "nome": name})
    S.save_titles(d)
    series = next(t for t in d["titulos"] if t["tmdb"] == 202)
    S.change_title({"acao": "mudar", "id": series["id"], "campos": {"temp": 1, "ep": 3, "categoria": d["categorias"]["serie"][0]["id"]}})
    # A Steam de mentira conectada, o Menor preço (CheapShark de mentira) e o Grátis na Epic
    S.change_settings({"loja_steam": True, "precos": True, "gratis": True})
    S.store_connect({"loja": "steam", "campos": {"chave": fake_stores.STEAM_KEY, "perfil": fake_stores.VANITY}})
    while S.STORES_JOB:
        time.sleep(0.05)
    S.library_move({"k": "rio de pedra", "para": "jogando"}, "u-ana")
    S.prices_check()
    S.free_refresh()
srv = ThreadingHTTPServer(("127.0.0.1", port), S.Handler)
print(f"OdisseIA em http://127.0.0.1:{port} (dados em {S.DATA_DIR})", flush=True)
try:
    srv.serve_forever()
except KeyboardInterrupt:
    time.sleep(0)
