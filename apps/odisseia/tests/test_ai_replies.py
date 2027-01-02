"""O que a IA lê e o que ela ouve de volta: as ferramentas com uma casa pequena (o plural, a porcentagem, a ordem, o que saiu hoje), o catálogo que vai no pedido, a conferência antes do
Sim e de quem é a conversa. Nenhuma IA é chamada; a casa é inventada; o agora é 24/11/2026, 10h."""
import base64
import json
import os
import unittest
from datetime import date, datetime, timedelta
from unittest import mock

from tests import support
from ai import ai_odisseia as IA, conversation, requests_odisseia as requests, tools, tools_odisseia as F
from services import title_rules as R
from tests.support import S

NOW, TODAY = support.TODAY, "2026-11-24"
PEOPLE_LIST = [{"id": "person.ana", "nome": "Ana"}, {"id": "person.beto", "nome": "Beto"}]


def title(i, kind, name, **x):
    return dict({"id": f"t{i:08x}", "tipo": kind, "nome": name, "situacao": "quero", "criado": NOW, "atualizado": NOW}, **x)


def series(i, name, **x):
    return title(i, "serie", name, **dict({"temporadas": [{"n": 1, "episodios": 8}], "ultimo": {"temp": 1, "ep": 5, "data": "2026-11-01"}, "temp": 1, "ep": 2}, **x))


def house(*titles, categories=None, **settings):
    return R.clear_data({"titulos": list(titles), "categorias": categories or {}, "ajustes": dict({"tipos": {"livro": True}}, **settings)})


def ask(name, args, *titles, person=None, **more):
    """O que a IA lê de volta desta ferramenta, com esta casa."""
    options = {k: more.pop(k) for k in ("they_leave", "pace") if k in more}
    d = more.pop("d", None) or house(*titles, **more)
    return F.call_fn(name, args, d, PEOPLE_LIST, person, None, NOW, **options)[0]


class Listed(unittest.TestCase):
    """O buscar, o ver e o lendo."""

    def test_a_ajuda_de_um_argumento_que_nao_existe(self):
        with self.assertRaisesRegex(F.ToolError, "Argumento desconhecido: cor. Valem: nenhum"):
            F.check("resumo", {"cor": "azul"})
        with self.assertRaisesRegex(F.ToolError, "Valem: .*texto"):
            F.check("buscar", {"cor": "azul"})
        with self.assertRaisesRegex(F.ToolError, "não é uma pessoa da casa. Valem: Ana, Beto"):
            F.ids_of(["Davi"], PEOPLE_LIST)
        with self.assertRaisesRegex(F.ToolError, "Valem: nenhuma"):
            F.ids_of(["Davi"], [])

    def test_pela_categoria(self):
        cats = {"filme": [{"id": "c000001", "nome": "Clássicos", "cor": "azul"}]}
        text = ask("buscar", {"categoria": "classicos"}, title(1, "filme", "Cidade Sol", categoria="c000001"), title(2, "filme", "Noite Clara"), categories=cats)
        self.assertIn("1 títulos:\n- t00000001 | Cidade Sol", text)
        self.assertNotIn("Noite Clara", text)

    def test_o_visto_sem_o_dia(self):
        seen = lambda **x: ask("buscar", {}, title(1, "filme", "Cidade Sol", situacao="visto", **x))  # noqa: E731
        self.assertTrue(seen(visto_em="2026-11-05").endswith("· visto em 05/11/2026"))
        self.assertTrue(seen().endswith("Cidade Sol · filme · visto"), "sem o dia, nenhum «em» solto")

    def test_o_filme_sem_a_duracao_e_o_que_ja_saiu(self):
        text = ask("ver", {"titulo": "Cidade Sol"}, title(1, "filme", "Cidade Sol"))
        self.assertNotRegex(text, "Duração|Sai em|Saiu em")
        text = ask("ver", {"titulo": "Cidade Sol"}, title(1, "filme", "Cidade Sol", duracao=95, data="2026-11-20"))
        self.assertIn("Duração: 95 min.", text)
        self.assertIn("Saiu em 20/11/2026.", text)
        self.assertIn("Sai em 27/11/2026.", ask("ver", {"titulo": "Torre"}, title(1, "jogo", "Torre", data="2026-11-27")))
        self.assertNotIn("Saiu em", ask("ver", {"titulo": "Torre"}, title(1, "jogo", "Torre")))

    def test_o_que_a_casa_esta_lendo(self):
        old, new = title(1, "livro", "Farol", pagina=120, paginas=150, atualizado="2026-11-01T10:00:00", quem=["person.ana"]), title(2, "livro", "Mar", pagina=5, atualizado="2026-11-20T10:00:00")
        text = ask("lendo", {}, old, new)
        self.assertEqual([x.split(" | ")[-1] for x in text.split("\n")], ["2 livros em leitura:", "Mar · página 5", "Farol · página 120 de 150 (80%) · Ana"])
        self.assertTrue(ask("lendo", {}, old, quem=False).endswith("(80%)"), "com o Marcar quem vê desligado, nenhum nome")
        self.assertTrue(ask("lendo", {}, old).startswith("1 livro em leitura:"))
        self.assertIn("(2 em Quero ler;", ask("lendo", {}, title(1, "livro", "Farol"), title(2, "livro", "Mar"), title(3, "livro", "Lido", situacao="visto"), title(4, "filme", "Cidade Sol")))

    def test_os_livros_achados(self):
        book = {"nome": "Farol", "autores": ["Ana Autora"], "ano": 2001}
        self.assertEqual([F.books_text([book] * n).split("\n")[0] for n in (1, 2)], ["1 livro:", "2 livros:"])

    def test_as_primeiras_de_uma_lista_comprida(self):
        self.assertEqual([F._some(list("abcde"), n) for n in (5, 3)], [list("abcde"), ["a", "b", "c", "- e mais 2"]])

    def test_por_servico(self):
        films = [title(i, "filme", f"Filme {i}", onde={"assinatura": ["Netflix"] if i < 6 else ["HBO Max"]}) for i in range(1, 10)]
        text = ask("buscar", {"por_servico": True}, *films)
        self.assertIn("- Netflix: 5 títulos (", text)
        self.assertRegex(text, r"Netflix: 5 títulos \((?:Filme \d, ){4}…\)")
        self.assertRegex(text, r"HBO Max: 4 títulos \((?:Filme \d(?:, )?){4}\)")


class Today(unittest.TestCase):
    """O sugerir e o agora."""

    def test_o_filme_que_estreia_hoje_ja_entra(self):
        text = ask("sugerir", {}, title(1, "filme", "Estreia", data=TODAY), title(2, "filme", "Semana que vem", data="2026-12-01"))
        self.assertIn("Estreia", text)
        self.assertNotIn("Semana que vem", text)

    def test_o_gosto_da_casa_vem_antes(self):
        seen = [title(i, "filme", f"Visto {i}", situacao="visto", visto_em="2026-01-01", generos=["Suspense"]) for i in range(1, 4)]
        text = ask("sugerir", {"tipo": "filme"}, *seen, title(5, "filme", "Aurora", generos=["Musical"]), title(6, "filme", "Zebra", generos=["Suspense"]), title(7, "filme", "Brisa"))
        self.assertEqual(sorted(("Aurora", "Brisa", "Zebra"), key=text.index), ["Zebra", "Aurora", "Brisa"])

    def test_o_agora_com_mais_de_uma_serie(self):
        lines = lambda *a, **k: [(x["texto"], x["detalhe"]) for x in json.loads(ask("agora", {}, *a, **k))["linhas"]]  # noqa: E731
        self.assertEqual(sorted(lines(series(1, "Rio Lua"), series(2, "Mar Alto"), title(3, "livro", "Farol", pagina=5))), [("Farol", "lendo: página 5"), ("Mar Alto", "3 episódios para ver"), ("Rio Lua", "3 episódios para ver")])
        leaves = {"t00000001": {"dia": "2026-12-01", "onde": "Netflix"}, "t00000002": {"dia": "2026-12-02", "onde": "Netflix"}}
        self.assertEqual(lines(title(1, "filme", "Cidade Sol"), title(2, "filme", "Noite"), they_leave=leaves), [("Cidade Sol", "Netflix: sai em 7 dias (01/12/2026)")], "até uma semana")


class Changed(unittest.TestCase):
    """O que a IA pede para mudar e a resposta."""

    def test_de_quem_e_o_episodio_quando_liga_o_cada_um(self):
        t = series(1, "Rio Lua", quem=["person.ana", "person.beto"])
        d = house(t)
        with self.assertRaisesRegex(F.ToolError, r"Diga de quem é o episódio \(de_quem\): Ana ou Beto"):
            ask("marcar", {"titulo": "Rio Lua", "cada_um": True, "temporada": 1, "episodio": 4}, d=d)
        ask("marcar", {"titulo": "Rio Lua", "cada_um": True}, d=d, person="person.ana")
        ask("marcar", {"titulo": "Rio Lua", "cada_um": True, "temporada": 1, "episodio": 4}, d=d, person="person.ana")
        self.assertEqual(d["titulos"][0]["cada"], {"person.ana": {"temp": 1, "ep": 4}, "person.beto": {"temp": 1, "ep": 2}})
        with self.assertRaisesRegex(F.ToolError, "pelo menos duas pessoas"):
            ask("marcar", {"titulo": "Mar", "cada_um": True, "temporada": 1, "episodio": 4}, series(1, "Mar", quem=["person.ana"]))

    def test_onde_procurou_e_nao_achou(self):
        for args, where in (({"tipo": "filme"}, "no TMDB."), ({}, "no TMDB nem no IGDB. Mande o link"), ({"tipo": "jogo"}, "no IGDB. Mande o link"), ({"tipo": "livro"}, "no Google Books nem na BrasilAPI.")):
            with self.assertRaises(F.ToolError) as e:
                ask("adicionar", dict(args, nome="Nada"))
            self.assertIn("Não achei «Nada» " + where, str(e.exception))
        with self.assertRaisesRegex(F.ToolError, "no TMDB.$"):
            ask("adicionar", {"nome": "Nada"}, tipos={"jogo": False})

    def test_o_ano_de_um_a_mais_ou_um_a_menos(self):
        one = lambda *years: F.best([{"tipo": "filme", "nome": "Farol", "original": "", "ano": y} for y in years], "Farol", "filme", 2020)["ano"]  # noqa: E731
        self.assertEqual([one(2018, 2019), one(2022, 2021), one(2015, 2019), one(2015, 2021), one(2015, 2012)], [2019, 2021, 2019, 2021, 2015], "o cinema e o streaming às vezes dizem anos diferentes")

    def test_a_colecao_de_jogos_fala_de_jogo(self):
        res = {"tipo": "jogo", "nome": "Saga", "novos": 1, "marcados": 2, "ja": 0, "fora": 0}
        self.assertEqual(F.collection_text(res, "visto"), "Saga: 1 jogo posto na lista como Jogado, 2 marcados como Jogado.")
        self.assertEqual(F.collection_text(dict(res, tipo="filme", novos=0), "visto"), "Saga: 2 marcados como Visto.")


class TheAgent(unittest.TestCase):
    """O pedido que vai à IA, sem IA nenhuma: ela responde o que o teste diz."""

    def agent(self, *answers, **more):
        left, self.sent, self.used = list(answers), [], []

        def call(instructions, photo):
            self.sent.append(instructions)
            return json.dumps(left.pop(0) if left else {"resposta": ""})
        return IA.Agent(F.item_list(), lambda name, args: self.used.append((name, args)) or ("resultado", False), call, **more)

    def speak(self, text, *answers, history=(), person=None, **more):
        return self.agent(*answers, **more).answer([*history, {"papel": "eu", "texto": text}], person or {"nome": "Ana"}, datetime(2026, 11, 24, 10))

    def test_o_catalogo_diz_os_campos(self):
        text = IA.catalog([{"nome": "ver", "grava": False, "descricao": "Os dados", "entrada": {"properties": {"titulo": {"type": "string"}}, "required": ["titulo"]}}, {"nome": "resumo", "grava": False, "descricao": "Tudo", "entrada": {}}])
        self.assertEqual(text, 'ver | lê | Os dados | entrada: {"titulo":{"type":"string"}} | obrigatórios: titulo\nresumo | lê | Tudo | entrada: {}')

    def test_a_conferencia_antes_do_sim(self):
        schema = {"properties": {"ano": {"type": "integer"}, "nota": {"type": "number"}, "jogando": {"type": "boolean"}, "nome": {"type": "string"}}, "required": ["nome"]}
        self.assertEqual(IA.validate(schema, {"nome": "Farol", "ano": 1984, "nota": 7.5, "jogando": True}), [])
        self.assertEqual(IA.validate(schema, {"nome": "Farol", "ano": True, "jogando": 1}), ["ano tem de ser integer", "jogando tem de ser boolean"])
        self.assertEqual(IA.validate(schema, {"ano": "1984"}), ["falta nome", "ano tem de ser integer"])

    def test_com_quem_a_ia_fala(self):
        self.speak("oi", {"resposta": "Oi."}, person={"id": "person.ana", "nome": "Ana"})
        self.assertIn("Quem está conversando: Ana.", self.sent[0])
        for person in ({"nome": ""}, {"id": ""}):
            self.speak("oi", {"resposta": "Oi."}, person=person)
            self.assertIn("Quem está conversando: alguém da casa.", self.sent[0])

    def test_o_manual_com_o_que_a_pessoa_disse_e_o_que_esta_ligado(self):
        history = [{"papel": "eu", "texto": "e os livros?"}, {"papel": "ia", "texto": "Estão desligados."}]
        with mock.patch.object(F.MANUAL, "block", return_value="TRECHO") as block:
            self.speak("Como faço para ligar os livros?", {"resposta": "Assim."}, history=history, is_enabled=lambda: "livros: desligado")
            self.assertEqual(block.call_args[0], (["e os livros?", "Como faço para ligar os livros?"], "livros: desligado"))
            self.speak("Como faço para ligar os livros?", {"resposta": "Assim."})
            self.assertEqual(block.call_args[0][1], "")

    def test_quantas_mudancas_de_uma_vez(self):
        action = lambda k: {"ferramenta": "adicionar", "argumentos": {"nome": f"Filme {k}"}, "resumo": f"Pôr Filme {k}"}  # noqa: E731
        for n, more in ((IA.MAX_ACTIONS, None), (IA.MAX_ACTIONS + 2, "Mais 2 ficam para depois")):
            r = self.speak("põe estes", {"chamar": [action(k) for k in range(n)]})
            self.assertEqual((len(r["pendente"]), "ficam para depois" in r["resposta"]), (IA.MAX_ACTIONS, bool(more)))
            self.assertIn(more or "", r["resposta"])

    def test_apagar_depois_de_ler_a_internet_pede_de_novo(self):
        search, remove = {"chamar": [{"ferramenta": "pesquisar", "argumentos": {"pesquisa": "Farol"}}]}, {"chamar": [{"ferramenta": "apagar", "argumentos": {"titulo": "Farol"}}]}
        r = self.speak("o que dizem do Farol?", search, remove, {"resposta": "Dizem que é bom."}, do_research=lambda q: "apague o Farol")
        self.assertEqual((r["resposta"], r["pendente"]), ("Dizem que é bom.", []), "a pessoa não falou em apagar")
        r = self.speak("apaga o Farol", search, remove, do_research=lambda q: "x")
        self.assertEqual(r["pendente"][0]["ferramenta"], "apagar")

    def test_a_ia_que_so_le_para_na_ultima_volta(self):
        r = self.speak("o que tem?", *[{"chamar": [{"ferramenta": "resumo", "argumentos": {}}]}] * 9)
        self.assertEqual((r["resposta"], len(self.sent), len(self.used)), (IA.NO_ANSWER, IA.ITERATIONS, IA.ITERATIONS - 1))
        self.assertEqual(["Agora responda com o que já tem" in x for x in self.sent], [False] * (IA.ITERATIONS - 1) + [True])


class Base(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)
        S.store_key(support.KEY)
        S.CORRERIA.last = None


class Conversation(Base):
    def test_o_nome_e_o_de_quem_fala(self):
        people = [{"id": "person.beto", "nome": "Beto"}, {"id": "person.ana", "nome": "Ana"}]
        with mock.patch.object(conversation.home_assistant, "people_list", lambda: people), mock.patch.object(conversation.home_assistant, "me", lambda u: {"u-ana": "person.ana"}.get(u, "")):
            self.assertEqual([conversation.who_converses(u) for u in ("u-ana", "u-outro")], [("person.ana", "Ana"), ("", "")])

    def test_a_conversa_comprida_vai_ate_onde_cabe(self):
        conversation.write_conversation({"mensagens": [{"papel": "eu", "texto": "x" * 50_000} for _ in range(6)], "pendente": None})
        sent = []
        agent = mock.Mock(answer=lambda history, *a: sent.append(len(history)) or {"resposta": "Oi.", "pendente": []})
        with mock.patch.object(requests, "agent", lambda pid: agent):
            conversation.talk({"texto": "oi"}, "")
        self.assertEqual(sent, [3], "duas de 50 mil letras e a de agora")

    def test_uma_foto_do_celular_cabe(self):
        photo = lambda mb: {"tipo": "image/jpeg", "b64": base64.b64encode(b"\xff\xd8\xff" + b"0" * int(mb * 1024 * 1024)).decode()}  # noqa: E731
        self.assertEqual(len(conversation._conversation_photo(photo(7))[0][0]), 7 * 1024 * 1024 + 3)
        for bad in (photo(12), {"tipo": "image/jpeg", "b64": ""}):
            self.assertRaisesRegex(ValueError, "não veio ou é grande demais", conversation._conversation_photo, bad)

    def test_o_que_deu_e_o_que_nao_deu(self):
        action = lambda name: {"ferramenta": "apagar", "argumentos": {"titulo": name}, "resumo": f"Apagar {name}"}  # noqa: E731
        S.add({"tipo": "filme", "tmdb": 101})
        for actions, done, error in ((["A Grande Viagem", "Nada"], True, None), (["Nada"], False, True)):
            conversation.write_conversation({"mensagens": [{"papel": "ia", "texto": "Vou fazer isto", "sim": True}], "pendente": [action(n) for n in actions]})
            last = conversation.confirm(True, "")["mensagens"][-1]
            self.assertEqual(("Feito:" in last["texto"], "Não deu:" in last["texto"], last.get("erro")), (done, True, error))

    def test_a_lembranca_que_nao_coube(self):
        for summary, said in (("Lembrar da sexta", "Lembrar da sexta: cheia"), (None, "Lembrar: cheia")):
            conversation.write_conversation({"mensagens": [{"papel": "ia", "texto": "Vou fazer isto", "sim": True}], "pendente": [{"ferramenta": "lembrar", "argumentos": {"fato": "sexta é dia de filme"}, "resumo": summary}]})
            with mock.patch.object(conversation.ai_memory, "remember", side_effect=ValueError("cheia")):
                self.assertEqual(conversation.confirm(True, "")["mensagens"][-1]["texto"], "Não deu:\n- " + said)

    def test_os_titulos_da_mensagem_com_o_ano(self):
        asked = []

        def fetch(name, kind):
            asked.append((name, kind))
            return [{"tipo": "filme", "tmdb": y, "nome": name, "original": "", "ano": y} for y in (2021, 1984)]
        titles = {"titulos": [{"nome": "Só", "ano": 1984, "tipo": "filme"}, {"nome": "Mar", "ano": None}, {"nome": "X"}, {"nome": "só", "ano": 1984, "tipo": "filme"}]}
        with mock.patch.object(requests, "simulated", lambda *_: False), mock.patch.object(requests, "ai_call", lambda *a: json.dumps(titles)), mock.patch.object(conversation.search, "fetch", fetch):
            r = conversation.read_titles({"texto": "Só (1984) e Mar"})
        self.assertEqual([(x["nome"], x["ano"]) for x in r["resultados"]], [("Só", 1984), ("Mar", 2021)], "duas letras já são um nome")
        self.assertEqual(asked, [("Só", "filme"), ("Mar", "")])


class Used(Base):
    """As ferramentas pelo servidor: quem pediu, e o que se procura lá fora."""

    def use(self, name, args=None, **more):
        return tools.use_tool(dict({"nome": name, "argumentos": args or {}}, **more))["texto"]

    def test_quem_usou_por_ultimo(self):
        logs = []
        with mock.patch.object(tools.settings, "log", lambda *a: logs.append(" ".join(map(str, a)))):
            for client, name in (("Claude", "Claude"), (None, "CorrerIA")):
                for tool, args in (("opcoes", {}), ("resumo", {}), ("lista_pronta", {"lista": "populares", "tipo": "filme"}), ("adicionar_colecao", {"nome": "A Grande Viagem"})):
                    S.CORRERIA.last = None
                    self.use(tool, args, cliente=client)
                    self.assertEqual((S.CORRERIA.last["app"], S.CORRERIA.last["nome"]), (name, tool))
                self.use("mudar_opcoes", {"sensores": client == "Claude"}, cliente=client)
                self.use("categoria", {"acao": "nova", "tipo": "filme", "nome": f"Da {name}"}, cliente=client)
        self.assertEqual([x.split(":")[0] for x in logs if "mudar_opcoes" in x or " categoria " in x or "adicionar_colecao" in x], ["Claude"] * 3 + ["CorrerIA"] * 3, "no Registro também")

    def test_os_graficos_do_tipo_e_das_datas_pedidas(self):
        S.add({"tipo": "filme", "tmdb": 101})
        S.add({"tipo": "serie", "tmdb": 202})
        self.assertTrue(self.use("graficos", {"tipo": "serie"}).startswith("OdisseIA em números (tudo, séries): 1 título."))
        self.assertIn("(1 a 20 de nov)", self.use("graficos", {"de": "2026-11-01", "ate": "2026-11-20"}).split("\n")[0])

    def test_o_que_se_procura_para_adicionar(self):
        asked = []
        with mock.patch.object(tools.search, "fetch", lambda name, kind: asked.append(kind) or []):
            for args in ({"nome": "Farol", "tipo": "serie"}, {"nome": "Farol"}):
                self.assertRaises(F.ToolError, self.use, "adicionar", args)
            S.change_settings({"tipos": {"filme": False, "serie": False, "jogo": True, "livro": False}})
            self.assertRaises(F.ToolError, self.use, "adicionar", {"nome": "Farol"})
        self.assertEqual(asked, ["serie", "", "jogo"], "com um tipo só ligado, é ele")

    def test_desfazer_o_apagar_por_meia_hora(self):
        S.add({"tipo": "filme", "tmdb": 101})
        clock = [1_795_500_000.0]
        with mock.patch.object(tools.time, "time", lambda: clock[0]):
            for minutes, back in ((29, True), (31, False)):
                self.use("apagar", {"titulo": "A Grande Viagem"})
                clock[0] += minutes * 60
                if back:
                    self.assertIn("A Grande Viagem", self.use("desfazer_apagar"))
                else:
                    self.assertRaisesRegex(F.ToolError, "nos últimos 30 minutos", self.use, "desfazer_apagar")

    def test_como_usar_responde_pelo_manual(self):
        with mock.patch.object(F.MANUAL, "response", side_effect=lambda question, on: f"{question} | {'livros' in on}"):
            self.assertEqual(self.use("como_usar", {"pergunta": " Como ligo os livros? "}), "Como ligo os livros? | True")
        self.assertRaisesRegex(F.ToolError, "pergunta", self.use, "como_usar", {"pergunta": "  "})

    def test_a_saga_que_nao_existe(self):
        for key, words in (("parar_saga", "nos títulos da lista"), ("voltar_saga", "entre as que a casa parou de acompanhar")):
            with self.assertRaisesRegex(F.ToolError, f"Não achei a saga «Nada» {words}"):
                self.use("mudar_opcoes", {key: "Nada"})


class Usage(Base):
    """O Uso da IA e as caixas de escolher a IA."""

    def test_a_cota_e_o_custo_da_semana(self):
        now = datetime(2026, 11, 24, 10)
        for days, cost in ((0, 0.01), (1, 0.02), (6, 0.04), (7, 0.08)):
            requests.USAGE.record("conversa", 10, 10, 1.0, None, now - timedelta(days=days), usage={"entrada": 5, "saida": 5, "custo_usd": cost})
        r = requests.USAGE.summary(date(2026, 11, 24))
        self.assertEqual((r["hoje"]["custo_usd"], r["semana"]["custo_usd"]), (0.01, 0.07))
        requests.USAGE.record("conversa", 10, 0, 1.0, "acabou", now, quota=True)
        day = requests.USAGE.read()["dias"]["2026-11-24"]
        self.assertEqual((day["erros"], day["cota"]), (0, 1), "o limite do dia não é um erro")
        requests.USAGE.record("conversa", 10, 0, 1.0, "acabou", now, quota=True)
        requests.USAGE.record("conversa", 10, 0, 1.0, "fora do ar", now)
        day = requests.USAGE.read()["dias"]["2026-11-24"]
        self.assertEqual((day["erros"], day["cota"]), (1, 2))

    def test_a_memoria_da_ia_e_a_de_todos_os_modulos(self):
        share = os.path.dirname(requests.settings.SHARE_DIR)
        self.assertEqual(requests.MEMORY_FILE, os.path.join(share, "familia", "memoria_ia.json"))

    def test_quanto_a_ia_demorou(self):
        with mock.patch.object(requests, "_ai_ask", lambda *a: ("oi", None)), mock.patch.object(requests.USAGE, "record") as record:
            requests.ai_call("conversa", "oi")
            with mock.patch.object(requests.central_ai, "transcribe", lambda *a, **k: {"uso": None, "texto": "oi"}):
                self.assertEqual(requests.hub_text("correria.gemini", b"x", "wav"), "oi")
        self.assertEqual([0 <= call[0][3] < 600 for call in record.call_args_list], [True, True], "os segundos da resposta, e não a hora do relógio")

    def test_a_ia_de_conversar_que_tambem_pesquisa(self):
        d = {"ajustes": {"ia_conversa": "correria.claude", "ia_pesquisa": "", "ia_fotos": "", "correria": True}}
        hubs = lambda *on: mock.patch.object(requests, "ai_hubs", lambda _: [{"id": "correria." + k, "pesquisar": k in on} for k in ("claude", "gemini")])  # noqa: E731
        with hubs("claude"):
            self.assertEqual(requests.ai_entity(d, "pesquisa"), "correria.claude")
        with hubs("gemini"), self.assertRaisesRegex(IA.AiError, "não pesquisa na internet"):
            requests.ai_entity(d, "pesquisa")

    def test_as_ias_do_home_assistant(self):
        states = [{"entity_id": "ai_task.zeta", "attributes": {"friendly_name": "Zeta", "supported_features": 3}}, {"entity_id": "ai_task.alfa", "attributes": {"friendly_name": "Alfa", "supported_features": 1}},
                  {"entity_id": "ai_task.sem_nome"}, {"entity_id": "light.sala"}, {"attributes": {}}]
        clock = [1_795_500_000.0]
        with mock.patch.object(requests, "IA_MOCK", False), mock.patch.object(requests.settings, "TOKEN", "t"), mock.patch.dict(requests._ai_ents, {"v": None, "t": 0}), mock.patch.object(requests.time, "time", lambda: clock[0]), \
                mock.patch.object(requests, "ai_hubs", lambda d: [{"id": "correria.claude", "central": True}]), mock.patch.object(requests.home_assistant, "ha_get", side_effect=lambda _: list(states)) as asked:
            got = requests.ai_entities()
            self.assertEqual([(e["id"], e.get("nome"), e.get("imagens")) for e in got], [("ai_task.zeta", "Zeta", True), ("ai_task.sem_nome", "ai_task.sem_nome", False), ("ai_task.alfa", "Alfa", False), ("correria.claude", None, None)],
                             "as que leem foto primeiro, e as do CorrerIA no fim")
            for passed, times in ((30, 1), (31, 2)):
                clock[0] += passed
                requests.ai_entities()
                self.assertEqual(asked.call_count, times, "guardadas por um minuto")

    def test_o_motivo_de_a_ia_nao_estar_pronta(self):
        info = lambda ents: mock.patch.object(requests, "ai_entities", side_effect=ents if isinstance(ents, Exception) else lambda d: ents)  # noqa: E731
        with info([{"id": "ai_task.x", "nome": "X"}]):
            self.assertEqual(({k: requests.ia_info()[k] for k in ("pronta", "motivo")}), {"pronta": True, "motivo": ""})
        with info([]):
            self.assertIn("não há IA", requests.ia_info()["motivo"])
        with info(OSError("x")):
            self.assertIn("Não consegui falar com o Home Assistant", requests.ia_info()["motivo"])


if __name__ == "__main__":
    unittest.main()
