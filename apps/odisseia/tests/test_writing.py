"""OdisseIA: o título escrito à mão, sem TMDB, IGDB nem fonte de livros, de cada tipo; repetido, mudado e recusado. Títulos inventados."""
import unittest

from tests import support
from tests.support import S, ask_for


class WriteOut(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = support.Server.do_upload()

    def setUp(self):
        support.clear()
        d = S.read()
        d["ajustes"]["tipos"] = {"filme": True, "serie": True, "jogo": True, "livro": True}
        S.save_titles(d)

    def write_out(self, **c):
        return ask_for(self.base, "POST", "/api/titulo", dict({"acao": "escrever"}, **c))

    def test_cada_tipo(self):
        cases = {"filme": ({"duracao": "95"}, {"duracao": 95}), "serie": ({"temporadas": "2", "episodios": "8"}, {"temporadas": [{"n": 1, "episodios": 8}, {"n": 2, "episodios": 8}]}),
                 "jogo": ({"plataformas": "PC, Switch"}, {"plataformas": ["PC", "Switch"]}), "livro": ({"autores": "Ana Autora, Beto Escritor", "paginas": "210"}, {"autores": ["Ana Autora", "Beto Escritor"], "paginas": 210})}
        for kind, (goes, comes) in cases.items():
            with self.subTest(tipo=kind):
                st, r = self.write_out(tipo=kind, nome="  Rio Lua ", ano="1998", generos="Drama, Comédia, Drama", sinopse="Uma casa na beira do rio.", **goes)
                self.assertEqual((st, r["novo"]), (200, True))
                t = next(x for x in S.read()["titulos"] if x["tipo"] == kind)
                self.assertEqual((t["nome"], t["ano"], t["generos"], t["sinopse"], t["situacao"]), ("Rio Lua", 1998, ["Drama", "Comédia"], "Uma casa na beira do rio.", "quero"))
                self.assertEqual({k: t[k] for k in comes}, comes)
                self.assertFalse(S.R.ref(t), "sem o número de uma fonte: a conferência de cada dia não o toca")
        # a série anda como as outras
        series = next(x for x in S.read()["titulos"] if x["tipo"] == "serie")
        self.assertEqual(S.R.following(series), (1, 1))

    def test_repetido_mudado_e_recusado(self):
        self.assertEqual(self.write_out(tipo="filme", nome="Rio Lua")[0], 200)
        self.assertEqual(self.write_out(tipo="filme", nome="rio  lúa"), (400, {"erro": "rio lúa já está na lista."}))
        self.assertEqual(self.write_out(tipo="filme", nome="Rio Lua", ano="2001")[0], 200, "de outro ano, é outro")
        self.assertEqual(self.write_out(tipo="filme", nome=" ")[1], {"erro": "Escreva o nome."})
        self.assertEqual(self.write_out(tipo="disco", nome="Rio Sol")[1], {"erro": "Escolha o tipo."})
        self.assertEqual(self.write_out(id="t99999999", nome="Rio Sol")[1], {"erro": "Esse título não está mais na lista."})
        # mudar: a série com menos episódios do que a casa já viu começa de novo
        series = self.write_out(tipo="serie", nome="Mar Alto", temporadas="2", episodios="8")[1]["titulo"]
        d = S.read()
        next(x for x in d["titulos"] if x["id"] == series["id"]).update(temp=2, ep=3)
        S.save_titles(d)
        st, r = self.write_out(id=series["id"], nome="Mar Alto e Fundo", temporadas="1", episodios="6")
        self.assertEqual((st, r["novo"], r["titulo"]["nome"], r["titulo"]["temp"], r["titulo"]["ep"]), (200, False, "Mar Alto e Fundo", 0, 0))
        # sem dizer as temporadas, o episódio marcado pela conversa fica
        loose = self.write_out(tipo="serie", nome="Rio Sol")[1]["titulo"]
        ask_for(self.base, "POST", "/api/titulo", {"acao": "mudar", "id": loose["id"], "campos": {"temp": 2, "ep": 3}})
        r = self.write_out(id=loose["id"], nome="Rio Sol", ano="2020")[1]["titulo"]
        self.assertEqual((r["ano"], r["temp"], r["ep"]), (2020, 2, 3))
        # o que veio de uma busca não se escreve por cima
        S.store_key(support.KEY)
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"}, "")
        tmdb = next(x for x in S.read()["titulos"] if x.get("tmdb") == 101)
        self.assertEqual(self.write_out(id=tmdb["id"], nome="Outro")[1], {"erro": "Os dados desse título vêm de uma busca."})
