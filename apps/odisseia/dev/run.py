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
porta = int(os.environ.get("PORTA", "8099"))
support.limpar()
S.guardar_chave(support.CHAVE)
S.guardar_igdb(support.IGDB_ID, support.IGDB_SEGREDO)
FALSAS = fake_stores.Falsas()
FALSAS.hoje = fake_stores.datetime.now(fake_stores.timezone.utc)
S.LJ.PEDIR = FALSAS.pedir  # nada sai para as lojas de verdade
if "--vazio" not in sys.argv:
    S.adicionar({"tipo": "serie", "tmdb": 202, "situacao": "quero"}, "person.ana")
    S.adicionar({"tipo": "filme", "tmdb": 101, "situacao": "quero"}, "person.beto")
    S.adicionar({"tipo": "serie", "tmdb": 204, "situacao": "visto"}, "person.ana")
    S.adicionar({"tipo": "filme", "tmdb": 103, "situacao": "visto"}, "")
    S.adicionar({"tipo": "jogo", "igdb": 701, "situacao": "visto"}, "person.beto")
    S.adicionar({"tipo": "jogo", "igdb": 703, "situacao": "quero"}, "person.ana")
    S.mudar_ajustes({"tipos": {"livro": True}})
    S.adicionar({"tipo": "livro", "ol": 901, "situacao": "quero"}, "person.ana")
    S.adicionar({"tipo": "livro", "ol": 902, "situacao": "visto"}, "person.beto")
    d = S.ler()
    for tipo, nome in (("filme", "Para ver em família"), ("filme", "Clássicos"), ("serie", "Para ver a dois"), ("jogo", "Para jogar junto"), ("livro", "Para ler nas férias")):
        S.R.mudar_categorias(d, {"acao": "nova", "tipo": tipo, "nome": nome})
    S.salvar_titulos(d)
    serie = next(t for t in d["titulos"] if t["tmdb"] == 202)
    S.mudar_titulo({"acao": "mudar", "id": serie["id"], "campos": {"temp": 1, "ep": 3, "categoria": d["categorias"]["serie"][0]["id"]}})
    # A Steam de mentira conectada, o Menor preço (CheapShark de mentira) e o Grátis na Epic
    S.mudar_ajustes({"loja_steam": True, "precos": True, "gratis": True})
    S.loja_conectar({"loja": "steam", "campos": {"chave": fake_stores.CHAVE_STEAM, "perfil": fake_stores.VANITY}})
    while S.LOJAS_JOB:
        time.sleep(0.05)
    S.bib_mover({"k": "rio de pedra", "para": "jogando"}, "u-ana")
    S.precos_conferir()
    S.gratis_atualizar()
srv = ThreadingHTTPServer(("127.0.0.1", porta), S.Handler)
print(f"OdisseIA em http://127.0.0.1:{porta} (dados em {S.DATA_DIR})", flush=True)
try:
    srv.serve_forever()
except KeyboardInterrupt:
    time.sleep(0)
