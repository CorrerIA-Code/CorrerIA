"""title_rules.py: limpar o que chega, achar um título, criar, mudar, o próximo episódio e as categorias (as mesmas regras da
tela e do CorrerIA)."""
import unittest

from tests import support  # noqa: F401 (põe o app no caminho)
from services import number_options, title_rules as R
from integrations import tmdb as T

NOW = "2026-11-24T10:00:00"


def series(**extra):
    det = T.details(dict(support.SERIES[202]), "serie")
    det.update(extra)
    return det


def movie(n=101):
    return T.details(dict(support.MOVIES[n]), "filme")


class TestRules(unittest.TestCase):
    def data(self):
        return R.clear_data({})

    def test_limpar_dados_tira_o_que_nao_vale(self):
        d = R.clear_data({"rev": "x", "titulos": [{"id": "t00000001", "tipo": "filme", "nome": "  Um  ", "quem": ["person.ana", "x"], "nota": 9,
                                                     "situacao": "vendo", "capa": "../x.jpg", "visto_em": "ontem", "onde": {"link": "http://x", "assinatura": ["A", "", 3]},
                                                     "categoria": "c000001"},
                                                    {"id": "t00000001", "tipo": "filme", "nome": "Repetido"}, {"id": "zz", "tipo": "filme", "nome": "x"},
                                                    {"id": "t00000002", "tipo": "disco", "nome": "x"}, {"id": "t00000003", "tipo": "serie", "nome": ""},
                                                    {"id": "t00000004", "tipo": "serie", "nome": "S", "temp": 3, "ep": 0, "situacao": "abandonado", "categoria": "c000001",
                                                     "temporadas": [{"n": 2, "episodios": 5}, {"n": 1, "episodios": 4}, {"n": 0, "episodios": 9}, "x"]}, 5],
                              "categorias": {"filme": [{"id": "c000001", "nome": " Família "}, {"id": "c000001", "nome": "Repetida"}, {"id": "x", "nome": "y"}, {"id": "c000002", "nome": ""}],
                                             "serie": "x"},
                              "ajustes": {"cor": "Azul!", "cor_dia": False, "correria": "sim"}})
        self.assertEqual([t["id"] for t in d["titulos"]], ["t00000001", "t00000004"])
        t = d["titulos"][0]
        self.assertEqual((t["nome"], t["quem"], t["situacao"], t["capa"], t["visto_em"], t["categoria"]), ("Um", ["person.ana"], "quero", "", None, "c000001"))
        self.assertNotIn("nota", t, "0.3.0: a nota saiu")
        self.assertEqual(t["onde"], {"assinatura": ["A", "3"], "gratis": [], "alugar": [], "comprar": [], "link": ""})
        s = d["titulos"][1]
        self.assertEqual(([x["n"] for x in s["temporadas"]], s["temp"], s["ep"], s["situacao"], s["categoria"]), ([1, 2], 0, 0, "quero", ""),
                         "o Vendo e o Abandonado viram Quero ver; a categoria de filme numa série sai")
        self.assertEqual(d["categorias"], {"filme": [{"id": "c000001", "nome": "Família", "cor": "vermelho"}], "serie": [], "jogo": [], "livro": []}, "sem cor, a primeira livre")
        self.assertEqual(d["ajustes"], {"cor": "lilas", "cor_dia": False, "quem": True, "correria": False, "tipos": {"filme": True, "serie": True, "jogo": True, "livro": False}, "cat_unicas": False,
                                        "ia": True, "ia_conversa": "", "ia_fotos": "", "ia_pesquisa": "", "fala": "", "sensores": False, "historico": True,
                                        "novidades": False, "nov_cada": 7, "nov_hora": "10:00", "nov_aviso": False, "nov_para": [], "nov_grandes": True, "ser_aviso": False, "ser_saida": False, "ser_hora": "10:00", "ser_para": [], "servicos": {}, "servicos_gerencia": [], "sai_aviso": False, "sai_hora": "10:00", "sai_para": [],
                                        **{"loja_" + k: False for k in R.STORES}, "precos": False, "pre_cada": 1, "pre_hora": "10:00", "pre_aviso": False, "pre_para": [],
                                        "gratis": False, "gra_aviso": False, "gra_para": [], **R.gamerpower.settings_of({}), "graficos_ordem": [], "graficos_ocultos": [],
                                        "relatorio_ordem": [], "relatorio_ocultos": [], "agora_ordem": [], "agora_ocultos": [], "backup_auto": True, "sagas": False, "sagas_fora": [],
                                        **{k: spec.start for k, spec in number_options.NUMBERS.items()}})
        # A IA de cada uso só aceita uma tarefa de IA; Usar IA começa ligado
        aj = R.clear_data({"ajustes": {"ia": False, "ia_conversa": "ai_task.gemini", "ia_fotos": "camera.x", "ia_pesquisa": 3}})["ajustes"]
        self.assertEqual((aj["ia"], aj["ia_conversa"], aj["ia_fotos"], aj["ia_pesquisa"]), (False, "ai_task.gemini", "", ""))
        self.assertEqual(R.clear_data({"ajustes": {"tipos": {"filme": False, "serie": False, "jogo": False}}})["ajustes"]["tipos"], {"filme": True, "serie": True, "jogo": True, "livro": False}, "nunca todos desligados")
        self.assertEqual(R.clear_data({"ajustes": {"tipos": {"filme": False, "serie": False}}})["ajustes"]["tipos"], {"filme": False, "serie": False, "jogo": True, "livro": False}, "os jogos de uma casa de antes começam ligados")
        self.assertEqual(R.clear_data({"ajustes": {"tipos": {"filme": False}}})["ajustes"]["tipos"], {"filme": False, "serie": True, "jogo": True, "livro": False})
        f = R.clean_title({"id": "t00000009", "tipo": "filme", "nome": "F", "colecao": {"id": 7, "nome": " Saga ", "capa": "/s.jpg"}})
        self.assertEqual(f["colecao"], {"id": 7, "nome": "Saga", "capa": "/s.jpg"})
        self.assertIsNone(R.clean_title({"id": "t00000009", "tipo": "filme", "nome": "F", "colecao": {"id": "x"}})["colecao"])
        self.assertEqual(d["rev"], 0)
        self.assertEqual(R.clear_data(None)["titulos"], [])

    def test_criar_e_achar(self):
        d = self.data()
        t, new_item = R.create(d, series(), "quero", ["person.ana"], NOW)
        self.assertTrue(new_item)
        self.assertRegex(t["id"], r"^t[0-9a-f]{8}$")
        self.assertEqual((t["situacao"], t["quem"], t["temp"], t["fim"], t["categoria"]), ("quero", ["person.ana"], 0, False, ""))
        self.assertEqual([s["n"] for s in t["temporadas"]], [1, 2], "a temporada 0 (especiais) fica de fora")
        self.assertEqual(t["onde"]["assinatura"], ["Cine Lumen"])
        self.assertEqual(R.clean_title(t), t, "o que o app cria é o que ele guarda")
        once_more, new_item = R.create(d, series(), "quero", [], NOW)
        self.assertFalse(new_item)
        self.assertIs(once_more, t)
        f, _ = R.create(d, movie(), "quero", [], NOW)
        self.assertEqual((f["duracao"], f["colecao"]["id"]), (132, 301))
        self.assertIs(R.find(d, t["id"]), t)
        self.assertIs(R.find(d, "mar de estrelas"), t)
        self.assertIs(R.find(d, "SEA OF STARS"), t)
        self.assertIs(R.find(d, "grande"), f)
        with self.assertRaisesRegex(R.RuleError, "Nenhum título"):
            R.find(d, "nada disso")
        with self.assertRaisesRegex(R.RuleError, "Diga qual"):
            R.find(d, "")
        R.create(d, dict(movie(103), nome="Mar Aberto", original=""), "quero", [], NOW)
        with self.assertRaisesRegex(R.RuleError, "Mais de um título"):
            R.find(d, "mar")
        with self.assertRaisesRegex(R.RuleError, "tipo"):
            R.create(d, {"tipo": "disco"}, "quero", [], NOW)
        with self.assertRaisesRegex(R.RuleError, "situação"):
            R.create(d, dict(series(), tmdb=999), "vendo", [], NOW)

    def test_mudar(self):
        d = self.data()
        c = R.change_categories(d, {"acao": "nova", "tipo": "serie", "nome": "Para ver a dois"})
        t, _ = R.create(d, series(), "quero", [], NOW)
        R.do_change(t, {"temp": 1, "ep": 2}, None, NOW)
        self.assertEqual((t["temp"], t["ep"], t["situacao"]), (1, 2, "quero"), "0.3.0: continua Quero ver")
        self.assertTrue(R.in_progress(t))
        self.assertEqual(R.still_missing(t), 3, "T1 E3, T2 E1 e T2 E2 já saíram")
        for fields, error in (({"temp": 3, "ep": 1}, "não tem a temporada 3"), ({"temp": 1, "ep": 9}, "tem 3 episódios"), ({"temp": "1", "ep": 1}, "números"),
                             ({"categoria": "c999999"}, "Categoria desconhecida: valem Para ver a dois"), ({"situacao": "vendo"}, "situação"),
                             ({"quem": ["ana"]}, "person"), ({"quem": ["person.zeca"]}, "não está na casa"), ("x", "objeto")):
            with self.assertRaisesRegex(R.RuleError, error):
                R.do_change(t, fields, {"person.ana"}, NOW, d["categorias"]["serie"])
        R.do_change(t, {"categoria": c["id"], "notas": "boa", "quem": ["person.ana", "person.ana"]}, {"person.ana"}, NOW, d["categorias"]["serie"])
        self.assertEqual((t["categoria"], t["notas"], t["quem"]), (c["id"], "boa", ["person.ana"]))
        self.assertEqual(R.category_name(d, t), "Para ver a dois")
        R.do_change(t, {"categoria": ""}, None, NOW)
        self.assertEqual(t["categoria"], "")
        R.do_change(t, {"situacao": "visto"}, None, NOW)
        self.assertEqual((t["situacao"], t["visto_em"], t["temp"], t["ep"]), ("visto", "2026-11-24", 2, 2), "Visto vai até o último que saiu")
        self.assertFalse(R.in_progress(t))
        R.do_change(t, {"situacao": "quero"}, None, NOW)
        self.assertIsNone(t["visto_em"])
        R.do_change(t, {"temp": 0, "ep": 5}, None, NOW)
        self.assertEqual((t["temp"], t["ep"]), (0, 0))
        f, _ = R.create(d, movie(), "quero", [], NOW)
        with self.assertRaisesRegex(R.RuleError, "só numa série"):
            R.do_change(f, {"temp": 1, "ep": 1}, None, NOW)
        R.do_change(f, {"situacao": "visto"}, None, NOW)
        self.assertEqual(f["visto_em"], "2026-11-24")

    def test_proximo_episodio(self):
        d = self.data()
        t, _ = R.create(d, series(), "quero", [], NOW)
        self.assertEqual(R.following(t), (1, 1))
        R.next_ep(t, NOW)
        self.assertEqual((t["temp"], t["ep"], t["situacao"]), (1, 1, "quero"))
        R.next_ep(t, NOW)
        R.next_ep(t, NOW)
        R.next_ep(t, NOW)
        self.assertEqual((t["temp"], t["ep"]), (2, 1), "do fim da temporada para a seguinte")
        R.next_ep(t, NOW)
        with self.assertRaisesRegex(R.RuleError, "todos os episódios que saíram.*27/11/2026"):
            R.next_ep(t, NOW)
        self.assertEqual(R.still_missing(t), 0)
        c, _ = R.create(d, T.details(dict(support.SERIES[204]), "serie"), "quero", [], NOW)
        R.next_ep(c, NOW)
        self.assertEqual(c["situacao"], "quero")
        R.next_ep(c, NOW)
        self.assertEqual((c["situacao"], c["visto_em"]), ("visto", "2026-11-24"), "o último episódio de uma série que acabou: Visto")
        f, _ = R.create(d, movie(), "quero", [], NOW)
        with self.assertRaisesRegex(R.RuleError, "só numa série"):
            R.next_ep(f, NOW)
        self.assertIsNone(R.still_missing(f))
        without = dict(c, temporadas=[], temp=0, ep=0)
        self.assertIsNone(R.following(without))
        outside = dict(c, temp=5, ep=1, temporadas=[{"n": 1, "episodios": 2}, {"n": 7, "episodios": 2}])
        self.assertEqual(R.following(outside), (7, 1))
        self.assertIsNone(R.following(dict(outside, temp=9)))
        self.assertTrue(R.is_released(dict(c, ultimo=None), 9, 9))

    def test_o_proximo_de_hoje_ja_saiu(self):
        """A revisão: no dia em que o próximo episódio sai, ele já vale. O laço só lê o TMDB de novo em até 20 horas, e o
        Próximo episódio recusava o de hoje («o próximo sai em» hoje)."""
        t, _ = R.create(self.data(), series(), "quero", [], NOW)
        R.do_change(t, {"temp": 2, "ep": 2}, None, NOW)  # o último que saiu é o T2 E2; o próximo, o T2 E3 em 27/11/2026
        with self.assertRaisesRegex(R.RuleError, "o próximo sai em 27/11/2026"):
            R.next_ep(t, NOW)
        self.assertFalse(R.is_released(t, 2, 3))
        self.assertTrue(R.is_released(t, 2, 3, "2026-11-27"))
        R.next_ep(t, "2026-11-27T21:00:00")
        self.assertEqual((t["temp"], t["ep"]), (2, 3))
        with self.assertRaisesRegex(R.RuleError, "todos os episódios que saíram"):
            R.next_ep(t, "2026-11-28T08:00:00")  # o T2 E4 ainda não tem data
        self.assertFalse(R.is_released(dict(t, proximo=dict(t["proximo"], data="")), 2, 3, "2026-11-27"), "sem a data, não saiu")
        with self.assertRaisesRegex(R.RuleError, "A situação vale quero ou visto"):
            R.do_change(t, {"situacao": ["visto"]}, None, NOW)

    def test_categorias_unicas(self):
        """Uma lista só para todos os tipos: ao ligar, as de mesmo nome viram uma e os títulos vão junto; o que muda vale em todos; ao desligar, cada
        tipo fica com a sua cópia."""
        d = R.clear_data({"titulos": [{"id": "t00000001", "tipo": "filme", "nome": "Farol", "categoria": "c000001"},
                                        {"id": "t00000002", "tipo": "serie", "nome": "Mar", "categoria": "c000002"},
                                        {"id": "t00000003", "tipo": "jogo", "nome": "Ilha", "categoria": "c000003"}],
                            "categorias": {"filme": [{"id": "c000001", "nome": "Favoritos", "cor": "azul"}],
                                           "serie": [{"id": "c000002", "nome": "favoritos", "cor": "rosa"}, {"id": "c000004", "nome": "A dois", "cor": "verde"}],
                                           "jogo": [{"id": "c000003", "nome": "Em família", "cor": "ouro"}]}})
        self.assertFalse(d["ajustes"]["cat_unicas"])
        R.unique_categories(d, True)
        names = [c["nome"] for c in d["categorias"]["filme"]]
        self.assertEqual(names, ["Favoritos", "A dois", "Em família"])
        for k in R.KINDS:
            self.assertEqual(d["categorias"][k], d["categorias"]["filme"], k)
        self.assertEqual([t["categoria"] for t in d["titulos"]], ["c000001", "c000001", "c000003"], "a série foi para a Favoritos que ficou")
        R.unique_categories(d, True)  # de novo, nada muda
        # nova (sem tipo), editar e apagar valem em todos
        c = R.change_categories(d, {"acao": "nova", "nome": "Clássicos"})
        self.assertTrue(all(any(x["id"] == c["id"] for x in d["categorias"][k]) for k in R.KINDS))
        with self.assertRaisesRegex(R.RuleError, "já existe"):
            R.change_categories(d, {"acao": "nova", "tipo": "livro", "nome": "a dois"})
        R.change_categories(d, {"acao": "editar", "id": "c000003", "nome": "Família", "cor": "lilas"})
        self.assertTrue(all(next(x for x in d["categorias"][k] if x["id"] == "c000003") == {"id": "c000003", "nome": "Família", "cor": "lilas"} for k in R.KINDS))
        self.assertEqual(R.find_category(d, "livro", "família"), "c000003")
        with self.assertRaisesRegex(R.RuleError, "não é uma categoria da casa"):
            R.find_category(d, "filme", "Nada")
        R.change_categories(d, {"acao": "apagar", "id": "c000001"})
        self.assertTrue(all(not any(x["id"] == "c000001" for x in d["categorias"][k]) for k in R.KINDS))
        self.assertEqual([t["categoria"] for t in d["titulos"]], ["", "", "c000003"])
        # gravado e lido de novo, continua uma lista só
        d2 = R.clear_data(d)
        self.assertTrue(d2["ajustes"]["cat_unicas"])
        self.assertEqual(d2["categorias"]["serie"], d2["categorias"]["jogo"])
        # desligar: cada tipo com a sua cópia e ids diferentes; o título segue a do tipo dele
        R.unique_categories(d2, False)
        ids = [c["id"] for k in R.KINDS for c in d2["categorias"][k]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual([c["nome"] for c in d2["categorias"]["jogo"]], [c["nome"] for c in d2["categorias"]["filme"]])
        game = next(t for t in d2["titulos"] if t["tipo"] == "jogo")
        self.assertEqual(R.category_name(d2, game), "Família")
        R.change_categories(d2, {"acao": "editar", "id": game["categoria"], "nome": "Só dos jogos"})
        self.assertEqual([c["nome"] for c in d2["categorias"]["filme"] if c["nome"] == "Só dos jogos"], [], "separadas de novo")
        self.assertEqual(R.clear_data(d2)["titulos"][2]["categoria"], game["categoria"])

    def test_categorias(self):
        d = self.data()
        a = R.change_categories(d, {"acao": "nova", "tipo": "filme", "nome": " Família "})
        self.assertRegex(a["id"], r"^c[0-9a-f]{6}$")
        b = R.change_categories(d, {"acao": "nova", "tipo": "filme", "nome": "Clássicos"})
        f, _ = R.create(d, movie(), "quero", [], NOW)
        f["categoria"] = a["id"]
        for body, error in (({"acao": "nova", "tipo": "disco", "nome": "x"}, "tipo"), ({"acao": "nova", "tipo": "filme", "nome": " "}, "Escreva"),
                            ({"acao": "nova", "tipo": "filme", "nome": "FAMÍLIA"}, "já existe"), ({"acao": "renomear", "id": b["id"], "nome": "familia"}, "já existe"),
                            ({"acao": "renomear", "id": b["id"], "nome": ""}, "Escreva"), ({"acao": "apagar", "id": "c000000"}, "não existe"),
                            ({"acao": "voar", "id": a["id"]}, "desconhecida")):
            with self.assertRaisesRegex(R.RuleError, error):
                R.change_categories(d, body)
        R.change_categories(d, {"acao": "renomear", "id": a["id"], "nome": "Em família"})
        self.assertEqual(R.category_name(d, f), "Em família")
        self.assertEqual(R.find_category(d, "filme", "em familia"), a["id"])
        self.assertEqual(R.find_category(d, "filme", ""), "")
        with self.assertRaisesRegex(R.RuleError, "Valem: Em família, Clássicos"):
            R.find_category(d, "filme", "Terror")
        with self.assertRaisesRegex(R.RuleError, "Crie em Mais › Categorias"):
            R.find_category(d, "serie", "Terror")
        R.change_categories(d, {"acao": "apagar", "id": a["id"]})
        self.assertEqual((f["categoria"], [c["nome"] for c in d["categorias"]["filme"]]), ("", ["Clássicos"]), "apagar tira dos títulos")
        for i in range(80):
            R.change_categories(d, {"acao": "nova", "tipo": "filme", "nome": f"C{i}"})
        self.assertEqual(len(d["categorias"]["filme"]), 81, "sem máximo")

    def test_data_br(self):
        self.assertEqual(R.br_date("2026-11-27"), "27/11/2026")
        self.assertEqual(R.br_date("logo"), "logo")
