"""O que um título guarda, campo por campo, e o que cada mudança vale no limite: a última página, o último episódio, dois com o mesmo nome, o escrito pela casa."""
import unittest

from tests import support  # noqa: F401 (a pasta do app no caminho, e nada fora dela)
from services import title_rules as R

NOW = "2026-11-24T10:00:00"
WHERE = {"assinatura": ["Netflix"], "gratis": ["Pluto TV"], "alugar": ["Apple TV"], "comprar": [], "link": "https://www.themoviedb.org/movie/101/watch"}


def title(kind, **x):
    return R.clean_title(dict({"id": "t00000001", "tipo": kind, "nome": "Farol", "situacao": "quero", "criado": NOW}, **x))


def house(*titles, **settings):
    return R.clear_data({"titulos": list(titles), "ajustes": dict({"tipos": {"livro": True}}, **settings)})


class Kept(unittest.TestCase):
    """O que já foi lido ou escolhido volta do arquivo como estava."""

    def test_o_endereco_e_a_capa_de_cada_tipo(self):
        self.assertEqual(title("filme", onde=WHERE)["onde"], WHERE)
        game = title("jogo", igdb=701, link="https://www.igdb.com/games/torre", capa_igdb="co1torre", colecao={"id": 501, "nome": "Saga da Torre", "capa": "co2torre"})
        self.assertEqual((game["link"], game["capa_igdb"], game["colecao"]), ("https://www.igdb.com/games/torre", "co1torre", {"id": 501, "nome": "Saga da Torre", "capa": "co2torre"}))
        book = title("livro", ol=901, link="https://openlibrary.org/works/OL901W")
        self.assertEqual((book["ol"], book["link"]), (901, "https://openlibrary.org/works/OL901W"))
        for t in (title("filme"), title("jogo"), title("livro")):
            self.assertEqual((t.get("onde") or t).get("link"), "", "sem endereço, vazio")
        self.assertEqual((title("livro")["ol"], title("jogo")["capa_igdb"]), (None, ""))

    def test_o_total_de_paginas_so_e_da_casa_quando_ela_escreveu(self):
        self.assertNotIn("paginas_casa", title("livro", paginas=300), "o da fonte continua podendo mudar no Atualizar")
        self.assertIs(title("livro", paginas=300, paginas_casa=True)["paginas_casa"], True)
        self.assertNotIn("paginas_casa", title("livro", paginas_casa=True))

    def test_o_dia_para_terminar(self):
        self.assertEqual(title("livro", terminar="2027-01-31")["terminar"], "2027-01-31")
        self.assertEqual(title("livro", terminar="amanhã")["terminar"], "")
        self.assertEqual(title("livro", terminar="2027-01-31", situacao="visto")["terminar"], "", "o que já foi lido não tem dia para terminar")

    def test_acompanhando_so_o_que_a_casa_marcou(self):
        self.assertEqual([title("jogo", **x)["acompanhando"] for x in ({}, {"acompanhando": True}, {"acompanhando": True, "situacao": "visto"}, {"acompanhando": True, "jogando": True})],
                         [False, True, False, False])

    def test_a_temporada_de_um_episodio_so_e_o_episodio_especial(self):
        t = title("serie", temporadas=[{"n": 1, "episodios": 1}, {"n": 2, "episodios": 0}], proximo={"temp": 0, "ep": 2, "data": "2026-12-01"}, ultimo={"temp": 1, "ep": 1, "data": "2026-11-01"})
        self.assertEqual(t["temporadas"], [{"n": 1, "episodios": 1}])
        self.assertIsNone(t["proximo"], "o especial, da temporada 0, não é o próximo")
        self.assertEqual((t["ultimo"]["temp"], t["ultimo"]["ep"]), (1, 1))

    def test_onde_a_casa_assiste_segue_uma_das_opcoes(self):
        t = title("filme", onde={"gratis": ["Claro video"]}, plataforma="Claro video")
        self.assertEqual((R.where_options(t), t["plataforma"]), (["Claro video"], "Claro video"), "no grátis, o nome fica como a fonte diz")
        t = title("filme", onde={"assinatura": ["Claro video"]}, plataforma="Claro video")
        self.assertEqual((R.where_options(t), t["plataforma"]), (["Claro tv+"], "Claro tv+"))

    def test_o_atualizar_usa_o_nome_de_hoje_do_servico(self):
        t = title("serie", onde=WHERE)
        R.apply_details(t, {"onde": {"assinatura": ["Apple TV", "Apple TV Plus"], "alugar": ["Apple TV"]}}, NOW)
        self.assertEqual((t["onde"]["assinatura"], t["onde"]["alugar"]), (["Apple TV+"], ["Apple TV"]), "a assinatura é a Apple TV+, e a loja que aluga é a Apple TV")

    def test_a_fonte_que_nao_diz_o_nome(self):
        t, _ = R.create(house(), {"tipo": "filme", "tmdb": 55}, now=NOW)
        self.assertEqual((t["nome"], t["original"]), ("Sem nome", ""))


class Found(unittest.TestCase):
    def test_dois_com_o_mesmo_nome_pedem_o_id(self):
        d = house({"id": "t00000001", "tipo": "filme", "nome": "Farol", "ano": 2001, "criado": NOW}, {"id": "t00000002", "tipo": "filme", "nome": "Farol", "ano": 2020, "criado": NOW})
        with self.assertRaisesRegex(R.RuleError, r"Mais de um título com «farol»: Farol \(2001\) \[t00000001\]; Farol \(2020\) \[t00000002\]"):
            R.find(d, "farol")

    def test_o_livro_que_ja_esta_na_lista(self):
        d = house({"id": "t00000001", "tipo": "filme", "nome": "Farol", "criado": NOW}, {"id": "t00000002", "tipo": "livro", "nome": "Farol", "ol": 901, "isbn": "9786500000016", "criado": NOW})
        self.assertEqual([(R.of_source(d, "livro", n) or {}).get("id") for n in (901, "isbn:9786500000016", 902)], ["t00000002", "t00000002", None])

    def test_o_numero_de_um_livro(self):
        self.assertEqual([R.ref_book(n) for n in ("isbn:9786500000016", "isbn:123", "xx:9786500000016", "gb:gbRioLua01", 0)], ["isbn:9786500000016", None, None, "gb:gbRioLua01", None])

    def test_escrever_um_de_mesmo_nome_e_de_outro_ano(self):
        d = house({"id": "t00000001", "tipo": "filme", "nome": "Farol", "ano": 2001, "criado": NOW})
        with self.assertRaisesRegex(R.RuleError, "Farol já está na lista"):
            R.write_out(d, {"tipo": "filme", "nome": "Farol", "ano": 2001}, [], NOW)
        t, new = R.write_out(d, {"tipo": "filme", "nome": "Farol"}, [], NOW)
        self.assertEqual((new, t["ano"], len(d["titulos"])), (True, None, 2), "sem o ano, pode ser outro")
        with self.assertRaisesRegex(R.RuleError, "Farol já está na lista"):
            R.write_out(d, {"tipo": "filme", "nome": "Farol"}, [], NOW)


class Written(unittest.TestCase):
    """A série escrita pela casa."""

    def test_sem_dizer_quantos_episodios_nao_tem_temporadas(self):
        d = house()
        for c in ({"temporadas": "2"}, {"episodios": "8"}):
            t, _ = R.write_out(d, dict({"tipo": "serie", "nome": "Mar " + "".join(c)}, **c), [], NOW)
            self.assertEqual(t["temporadas"], [])

    def test_editar_a_serie_que_a_casa_viu_ate_o_fim(self):
        d = house({"id": "t00000001", "tipo": "serie", "nome": "Mar", "criado": NOW, "temporadas": [{"n": 1, "episodios": 8}, {"n": 2, "episodios": 8}], "temp": 2, "ep": 8})
        t, _ = R.write_out(d, {"id": "t00000001", "nome": "Mar Alto", "temporadas": "2", "episodios": "8"}, [], NOW)
        self.assertEqual((t["nome"], t["temp"], t["ep"]), ("Mar Alto", 2, 8))
        t, _ = R.write_out(d, {"id": "t00000001", "nome": "Mar Alto", "temporadas": "2", "episodios": "7"}, [], NOW)
        self.assertEqual((t["temp"], t["ep"]), (0, 0), "a temporada não tem mais esse episódio: a casa marca de novo")


class Pages(unittest.TestCase):
    def test_a_ultima_pagina(self):
        t = title("livro", paginas=320, pagina=300)
        R.do_change(t, {"pagina": 320}, None, NOW)
        self.assertEqual((t["pagina"], t["paginas_mes"]), (320, {"2026-11": 20}))
        with self.assertRaisesRegex(R.RuleError, "Esse livro tem 320 páginas"):
            R.do_change(t, {"pagina": 321}, None, NOW)

    def test_o_lido_sem_nunca_ter_marcado_a_pagina(self):
        t = title("livro", paginas=320)
        R.do_change(t, {"situacao": "visto"}, None, NOW)
        self.assertEqual((t["situacao"], t["paginas_mes"]), ("visto", {}), "a casa só disse que já leu: o mês não ganha 320 páginas")
        t = title("livro", pagina=50)
        R.do_change(t, {"situacao": "visto"}, None, NOW)
        self.assertEqual((t["situacao"], t["pagina"], t["paginas_mes"]), ("visto", 0, {}), "sem o total, não há o que somar")


class Where(unittest.TestCase):
    def test_a_plataforma_que_nao_e_um_nome(self):
        t = title("filme", onde=WHERE)
        for v in (None, 7):
            with self.assertRaisesRegex(R.RuleError, "Escolha uma destas: Netflix, Pluto TV"):
                R.do_change(t, {"plataforma": v}, None, NOW)
        self.assertEqual(t["plataforma"], "")

    def test_num_livro_nao_ha_onde_escolher(self):
        t = title("livro")
        with self.assertRaisesRegex(R.RuleError, "Esse título não tem onde escolher"):
            R.do_change(t, {"plataforma": ""}, None, NOW)
        self.assertNotIn("plataforma", t)

    def test_as_horas_por_extenso(self):
        self.assertEqual([R.hours_txt(m) for m in (45, 60, 80, 90, 600)], ["45 min", "1 hora", "1 hora", "2 horas", "10 horas"])


if __name__ == "__main__":
    unittest.main()
