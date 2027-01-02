"""O agente da Conversa (ai/ai_correria.py) com uma IA de roteiro e módulos de mentira: o que a IA recebe, o que é feito na hora, o que espera o Sim, o arquivo e a rodada que traz outro módulo."""
import copy
import unittest
import unittest.mock as mock
from datetime import datetime

from ai import ai_correria as I

NOW = datetime(2026, 12, 25, 10, 0)
ANA = {"id": "person.ana", "nome": "Ana"}
NAMES = {"resolvia": "ResolvIA", "gerencia": "GerencIA", "memoria": "MemorIA", "economia": "EconomIA", "casa": "Casa", "site": "Site"}
PHOTO = {"nome": "foto.jpg", "tipo": "image/jpeg", "b64": "eA=="}


def tool(i, **k):
    app, _, name = i.partition("_")
    return {"id": i, "nome": name, "titulo": name.capitalize(), "descricao": f"Faz {name}", "app": {"app": app, "nome": NAMES[app]}, "grava": False, "entrada": {"type": "object", "properties": {}}, **k}


def call(i, **args):
    return {"ferramenta": i, "argumentos": args}


class Tools:
    """Os módulos de mentira: devolvem o que says diz (ou «feito») e guardam o que receberam."""

    def __init__(self, *items):
        self.items, self.used, self.says = items, [], {}

    def every_one(self):
        return list(self.items)

    def find(self, i, items=None):
        return next((f for f in (self.items if items is None else items) if f["id"] == i), None)

    def instructions(self, *a, **k):
        return ""

    def use(self, f, args, person, client, attachment=None, refusal=None):
        self.used.append((f["id"], attachment))
        return self.says.get(f["id"], ("feito", False))


class Base(unittest.TestCase):
    def ask(self, text, items, *answers, scope=None, photo=None, history=(), says=None, **k):
        """Uma mensagem com a IA que responde este roteiro (a última resposta se repete). scope: (os módulos, as ferramentas) que vieram."""
        self.tools, self.asked, self.steps, self.info = Tools(*items), [], [], {}
        self.tools.says = says or {}
        script = list(answers)

        def ai(instructions):
            self.asked.append(instructions)
            return copy.deepcopy(script.pop(0) if len(script) > 1 else script[0])
        agent = I.Agent(self.tools, ai, lambda *a: None, **{x: k.pop(x) for x in ("do_research", "read") if x in k})
        change = k.pop("esc", {})

        def choose(every_one, *a, **b):
            came = (scope[0], set(scope[1])) if scope else ({f["app"]["app"] for f in items}, {f["id"] for f in every_one})
            return {"apps": came[0], "ids": came[1], "filtrou": bool(scope), "motivo": "teste", **change}
        with mock.patch.object(I.E, "choose", choose):
            return agent.answer([*history, {"papel": "eu", "texto": text}], ANA, k.pop("channel", "correria"), "CorrerIA", NOW, photo="foto JPG" if photo else "", attachment=photo, step=self.steps.append, info=self.info, **k)

    def listed(self, n=-1):
        """As ferramentas que a IA recebeu na rodada."""
        return [x for x in (row.split(" | ")[0] for row in self.asked[n].split("\n") if row.count(" | ") >= 2) if "_" in x and " " not in x]


SAYS = {"chamar": [], "resposta": "ok"}


class TheWords(unittest.TestCase):
    def test_the_module_it_asked_for(self):
        """O nome inteiro, ou as cinco primeiras letras; um nome de três letras também é um módulo."""
        names, missing = {"gerencia": "GerencIA", "mcp_x": "Hue"}, ["gerencia", "mcp_x"]
        for said, found in (("gerencia", "gerencia"), ("GerencIA", "gerencia"), ("geren", "gerencia"), ("gerenciador", "gerencia"), ("gere", None), ("Hue", "mcp_x"), ("hu", None), ("", None), ("cronologia", None), (5, None)):
            self.assertEqual(I.app_request({"app": said}, missing, names), found, said)

    def test_the_words_that_count(self):
        """As de quatro letras e os números; sem nenhuma, todas as de duas."""
        for text, words in (("Comprar leite e 3 gatos de pano", ["comprar", "leite", "3", "gatos", "pano"]), ("pão de mel", ["pao", "de", "mel"]), ("nova tarefa", ["nova", "tarefa"]), ("sol e chá", ["sol", "cha"]), ("tarefa para gato", ["gato"])):
            self.assertEqual(I._words(text), words)

    def test_the_words_of_the_person(self):
        """Três de cada quatro; «pagar» e «pagarei» são a mesma."""
        for text, its, same in (("azul verde roxo cinza", {"azul", "verde", "roxo"}, True), ("azul verde roxo", {"azul", "verde"}, False), ("azul verde roxo cinza", {"azul"}, False), ("pagar", {"pagarei"}, True),
                                ("pagarei", {"pagar"}, True), ("pagos", {"pagarei"}, False), ("", {"azul"}, False)):
            self.assertEqual(I._of_person(text, its), same, (text, its))

    def test_the_numbers(self):
        for text, got in (("1.234.567", [1234567]), ("1.234", [1234]), ("10.5", [10.5]), ("1.234,56 e 3", [1234.56, 3]), ("R$ 12,50", [12.5]), (None, [])):
            self.assertEqual(I._numbers(text), got, text)
        self.assertEqual(list(I._money({"valor": True, "preco": "R$ 12,50", "total": "muito", "nome": 5, "itens": [{"valor": 3}]})), [12.5, 3.0])

    def test_what_is_made_without_the_yes(self):
        """Só a criação pedida com todas as letras, fora do dinheiro e dos módulos de fora, com o valor que a pessoa disse."""
        new = tool("resolvia_criar_tarefa", grava=True)
        text = "cria a tarefa comprar racao de 12 reais"
        for f, args, made in ((new, {"titulo": "Comprar ração"}, True), (None, {"titulo": "Comprar ração"}, False), ({**new, "grava": False}, {"titulo": "Comprar ração"}, False), ({**new, "apaga": True}, {"titulo": "Comprar ração"}, False),
                              ({**new, "app": {"app": "gerencia"}}, {"titulo": "Comprar ração"}, False), ({**new, "app": {"app": "x", "mcp": True}}, {"titulo": "Comprar ração"}, False),
                              (new, {"titulo": "Comprar ração", "valor": 12}, True), (new, {"titulo": "Comprar ração", "valor": 13}, False), (new, {"titulo": "Comprar ração", "valor": 12.5}, False)):
            self.assertEqual(I.creates_instantly(f, args, text), made, args)

    def test_the_line_of_a_tool(self):
        f = tool("resolvia_criar", grava=True, entrada={"properties": {"titulo": {"type": "string"}}, "required": ["titulo"]})
        self.assertEqual(I.catalog([f, tool("resolvia_ver", entrada={})]), 'resolvia_criar | grava | ResolvIA: Faz criar | entrada: {"titulo":{"type":"string"}} | obrigatórios: titulo\nresolvia_ver | lê | ResolvIA: Faz ver | entrada: {}')

    def test_what_a_change_needs(self):
        """O que é opcional pode vir vazio; um objeto dentro do outro e cada item da lista também são conferidos."""
        day = {"type": "object", "properties": {"dia": {"type": "string"}}, "required": ["dia"]}
        schema = {"properties": {"nome": {"type": "string"}, "livre": True, "quando": day, "itens": {"type": "array", "items": day}, "marcas": {"type": "array"}}}
        for args, failures in (({"nome": None, "livre": 5, "marcas": ["a"]}, 0), ({"nome": 5}, 1), ({"quando": {"dia": "x"}, "itens": [{"dia": "x"}]}, 0), ({"quando": {}}, 1), ({"itens": [{"dia": "x"}, {}]}, 1)):
            self.assertEqual(len(I.validate(schema, args)), failures, args)


class WhatTheAiGets(Base):
    def test_the_rules_it_needs(self):
        """A regra do manual só com uma ferramenta de manual; a da nota de compra, só com as duas do EconomIA e a de ler na lista."""
        manual, receipt = "Pergunta de como usar um módulo", "uma nota ou cupom de compra"
        self.ask("oi", [tool("resolvia_como_usar"), tool("resolvia_ver")], SAYS)
        self.assertIn(manual, self.asked[0])
        self.ask("oi", [tool("resolvia_ver")], SAYS)
        self.assertNotIn(manual, self.asked[0])
        read, buy, other = tool("economia_ler_arquivo", anexo=["image/jpeg"]), tool("economia_comprei", grava=True), tool("resolvia_ver")
        for items, ids, has in (([read, buy], None, True), ([read, other], None, False), ([buy, other], None, False), ([read, buy, other], ["economia_comprei"], False)):
            self.ask("oi", items, SAYS, photo=PHOTO, scope=(set(), ids) if ids else None)
            self.assertEqual(receipt in self.asked[0], has)

    def test_the_file_that_was_read(self):
        """O que já foi lido vai com a mensagem do arquivo; sem arquivo à mão, não."""
        for photo, read, has in ((PHOTO, {"x": "um bolo"}, True), (PHOTO, {}, False), (None, {"x": "um bolo"}, False)):
            self.ask("oi", [tool("resolvia_ver")], SAYS, photo=photo, read_data=read)
            self.assertEqual("O arquivo já foi lido nesta conversa" in self.asked[0], has)

    def test_who_reads_the_file(self):
        """A leitura daqui só com um arquivo, e nunca no WhatsApp nem no Telegram."""
        read = lambda attachment, question: "um bolo"  # noqa: E731
        for k, has in (({"photo": PHOTO, "read": read}, True), ({"read": read}, False), ({"photo": PHOTO}, False), ({"photo": PHOTO, "read": read, "channel": "telegram"}, False)):
            self.ask("oi", [tool("resolvia_ver")], SAYS, **k)
            self.assertEqual(("arquivo_ler" in self.listed(), "chame arquivo_ler" in self.asked[0]), (has, has), k)

    def test_the_conversation(self):
        """A foto fica na última mensagem da pessoa; uma mensagem sem nada não aparece, e a que só tem o arquivo aparece."""
        history = [{"papel": "eu", "texto": "primeira"}, {"papel": "eu"}, {"papel": "eu", "anexo": "nota.pdf"}, {"papel": "ia", "texto": "certo", "usou": [5, {"ferramenta": "resolvia_ver", "argumentos": {"dia": "hoje"}}, {"argumentos": {}}]}]
        self.ask("e agora?", [tool("resolvia_ver")], SAYS, photo=PHOTO, history=history)
        talk = self.asked[0].split("é a que você responde agora):\n")[1].split("\n\n")[0]
        self.assertEqual(talk, 'Pessoa: primeira\nPessoa [anexou nota.pdf]: \nIA [usou: resolvia_ver {"dia":"hoje"}]: certo\nPessoa [anexou foto JPG]: e agora?')

    def test_the_note_of_the_message(self):
        """Na nota só vai o que é desta mensagem: as regras de sempre ficam no começo, que a IA guarda."""
        agent = I.Agent(Tools(), None, print)
        items = [tool("resolvia_como_usar")]
        history = [{"papel": "ia", "usou": [5, {"ferramenta": "resolvia_ver"}, {}]}]
        note = agent.direct_note(ANA, NOW, history, items, {"resolvia_como_usar"}, photo="foto JPG")
        self.assertIn("A pessoa mandou um arquivo há pouco (foto JPG)", note)
        self.assertNotIn("Pergunta de como usar um módulo", note)
        self.assertTrue(note.endswith("A sua resposta anterior usou: resolvia_ver {}"))

    def test_the_modules_that_did_not_come(self):
        """Só o módulo com alguma ferramenta de fora entra no «mais ferramentas»: nem o que veio inteiro, nem a pesquisa."""
        items = [tool("resolvia_ver"), tool("memoria_ver"), tool("gerencia_ver"), tool("gerencia_lancar", grava=True)]
        self.ask("oi", items, SAYS, scope=({"resolvia", "internet", "sumiu"}, ["memoria_ver", "gerencia_ver"]), do_research=lambda q: "")
        more = next(row for row in self.asked[0].split("\n") if row.startswith(I.MORE_ID))
        self.assertIn("(gerencia: GerencIA)", more)
        self.assertEqual(self.info["apps"], ["ResolvIA"])
        self.ask("oi", items, SAYS, scope=({"resolvia", "memoria", "gerencia"}, []))
        self.assertNotIn(I.MORE_ID, self.listed())
        self.ask("oi", items, SAYS, scope=({"resolvia"}, []), esc={"filtrou": False})
        self.assertNotIn(I.MORE_ID, self.listed())


class WhatItDoes(Base):
    CREATE = tool("resolvia_criar", grava=True, anexo=["image/jpeg"], anexo_opcional=True)

    def test_the_house_and_the_rest(self):
        """Na hora: o que foi feito, com o que a IA resumiu ou o título, e sem a conta das que ficaram quando nenhuma ficou."""
        light = tool("casa_comando", grava=True, direto=True)
        r = self.ask("acende", [light], {"chamar": [dict(call("casa_comando", pedido="acenda a luz"), resumo="Acender a luz")] * 8, "resposta": ""}, says={"casa_comando": ("Luz acesa.", False)})
        self.assertEqual((r["resposta"], len(r["feitos"]), self.steps[-1]), ("Feito!\n" + "\n".join(["- Luz acesa."] * 8), 8, "Fazendo na casa…"))
        self.assertEqual((r["feitos"][0]["resumo"], r["feitos"][0]["resultado"]), ("Acender a luz", "Luz acesa."))
        r = self.ask("acende", [light], {"chamar": [call("casa_comando", pedido="acenda a luz")] * 9, "resposta": ""}, says={"casa_comando": (None, False)})
        self.assertIn("(Mais 1 ficam para depois", r["resposta"])
        self.assertEqual((r["feitos"][0]["resumo"], r["feitos"][0]["resultado"]), ("Comando", ""))

    def test_the_photos_go_once(self):
        """A primeira criação leva as fotos; a segunda, não. Sem foto, nada sai da conversa."""
        two = {"chamar": [call("resolvia_criar", titulo="comprar ração"), call("resolvia_criar", titulo="lavar carro")], "resposta": ""}
        text = "cria as tarefas comprar ração e lavar carro"
        r = self.ask(text, [self.CREATE], two, photo=PHOTO)
        self.assertEqual(([a for _, a in self.tools.used], r.get("fotos_usadas"), self.steps[-1]), ([PHOTO, None], True, "Fazendo no ResolvIA…"))
        r = self.ask(text, [self.CREATE], two)
        self.assertEqual(([a for _, a in self.tools.used], "fotos_usadas" in r), ([None, None], False))
        r = self.ask(text, [tool("resolvia_criar", grava=True)], two, photo=PHOTO)
        self.assertEqual(([a for _, a in self.tools.used], "fotos_usadas" in r), ([None, None], False))

    def test_what_waits_for_the_yes(self):
        """Oito esperam sem conta de sobra; com nove, diz quantas ficaram."""
        change = tool("resolvia_mudar", grava=True)
        for n, more in ((8, False), (9, True)):
            r = self.ask("muda tudo", [change], {"chamar": [dict(call("resolvia_mudar"), resumo="Mudar")] * n, "resposta": ""})
            self.assertEqual((len(r["pendente"]), "(Mais" in r["resposta"]), (8, more))

    def test_the_change_that_takes_the_file(self):
        """O arquivo sai da conversa com a mudança que o leva, ou depois de lido; uma mudança qualquer não o gasta."""
        must, may, no = (tool("resolvia_mudar", grava=True, **k) for k in ({"anexo": ["image/jpeg"]}, {"anexo": ["image/jpeg"], "anexo_opcional": True}, {}))
        change = {"chamar": [call("resolvia_mudar")], "resposta": ""}
        for f, photo, spent in ((must, None, True), (must, PHOTO, True), (may, None, False), (may, PHOTO, True), (no, PHOTO, False), (no, None, False)):
            self.assertEqual(self.ask("muda", [f], change, photo=photo).get("arquivo", False), spent, (f.get("anexo"), bool(photo)))
        read = tool("resolvia_ler_arquivo", anexo=["image/jpeg"])
        self.assertTrue(self.ask("muda", [no, read], {"chamar": [call("resolvia_ler_arquivo")]}, change, photo=PHOTO).get("arquivo"))


class WhatItReads(Base):
    READ, FILE = tool("resolvia_ver"), tool("resolvia_ler_arquivo", anexo=["image/jpeg"])

    def test_a_common_reading_with_a_file_at_hand(self):
        """A consulta comum não recebe o arquivo, não conta como lida dele e não segura a ordem para a casa."""
        light = tool("casa_comando", grava=True, direto=True)
        kept = {}
        r = self.ask("acende", [self.READ, light], {"chamar": [call("resolvia_ver")]}, {"chamar": [call("casa_comando", pedido="acenda a luz")]}, photo=PHOTO, read_data=kept)
        self.assertEqual((self.tools.used[0], r["pendente"], kept), (("resolvia_ver", None), [], {}))
        self.assertIn("Consultando o ResolvIA…", self.steps)
        r = self.ask("o que é isto?", [self.READ], {"chamar": [call("resolvia_ver")]}, {"chamar": [], "resposta": "Na foto há um bolo."}, photo=PHOTO)
        self.assertEqual(r["resposta"], I.NO_PHOTO)

    def test_the_file_is_read_once(self):
        """A leitura fica guardada na conversa; a que deu errado não, e a IA não pode dizer que viu."""
        says = {"chamar": [], "resposta": "Na foto há um bolo."}
        kept = {}
        r = self.ask("o que é isto?", [self.FILE], {"chamar": [call("resolvia_ler_arquivo")]}, says, photo=PHOTO, read_data=kept, says={"resolvia_ler_arquivo": ("um bolo", False)})
        self.assertEqual((r["resposta"], list(kept.values()), self.tools.used), ("Na foto há um bolo.", ["um bolo"], [("resolvia_ler_arquivo", PHOTO)]))
        self.assertIn("Lendo o arquivo no ResolvIA…", self.steps)
        kept = {}
        r = self.ask("o que é isto?", [self.FILE], {"chamar": [call("resolvia_ler_arquivo")]}, says, photo=PHOTO, read_data=kept, says={"resolvia_ler_arquivo": ("caiu", True)})
        self.assertEqual((r["resposta"], kept), (I.NO_PHOTO, {}))
        self.ask("o que é isto?", [self.FILE], {"chamar": [call("resolvia_ler_arquivo")]}, SAYS)
        self.assertIn("Consultando o ResolvIA…", self.steps)

    def test_the_screen_to_open(self):
        """O botão Abrir sai do manual, e não de um texto parecido que outra ferramenta devolveu."""
        text = "Ligue em Mais › Configurações › Avisos."
        for f, error, shows in ((tool("resolvia_como_usar"), False, True), (tool("resolvia_ver"), False, False), (tool("resolvia_como_usar"), True, False)):
            r = self.ask("como ligo?", [f], {"chamar": [call(f["id"])]}, {"chamar": [], "resposta": text}, says={f["id"]: ("Telas: Mais › Configurações › Avisos", error)})
            self.assertEqual("telas" in r, shows, (f["id"], error))

    def test_the_link_the_person_sent(self):
        """Só abre o link que está na conversa: o que a IA monta não sai."""
        page = tool("site_abrir", internet=True)
        for link, opens in (("https://loja.exemplo/a", 1), ("https://loja.exemplo/b", 0)):
            self.ask("abre https://loja.exemplo/a", [page], {"chamar": [call("site_abrir", link=link)]}, SAYS)
            self.assertEqual(len(self.tools.used), opens, link)

    def test_what_came_from_an_email(self):
        """Uma linha torta no que a resposta de antes usou não derruba a conversa."""
        r = self.ask("oi", [self.READ], SAYS, history=[{"papel": "ia", "texto": "a", "usou": [5, {"ferramenta": "x"}]}])
        self.assertEqual(r["resposta"], "ok")


class TheModuleThatCameLater(Base):
    ITEMS = [tool("resolvia_ver"), tool("gerencia_ver"), tool("gerencia_lancar", grava=True)]

    def test_one_more_round(self):
        """Trazer um módulo dá uma rodada a mais, uma vez: cinco no lugar de quatro."""
        read = {"chamar": [call("resolvia_ver")]}
        self.ask("oi", self.ITEMS, read, scope=({"resolvia"}, []))
        self.assertEqual(len(self.asked), I.ITERATIONS)
        self.ask("oi", self.ITEMS, {"chamar": [call(I.MORE_ID, app="gerencia")]}, read, scope=({"resolvia"}, []))
        self.assertEqual((len(self.asked), "gerencia_lancar" in self.listed(0), "gerencia_lancar" in self.listed(1)), (I.ITERATIONS + 1, False, True))

    def test_a_reading_does_not_bring_the_rest(self):
        """Ler uma ferramenta do módulo não traz as outras dele; ler o arquivo por ele, sim."""
        self.ask("oi", self.ITEMS, {"chamar": [call("gerencia_ver")]}, SAYS, scope=(set(), ["gerencia_ver"]))
        self.assertNotIn("gerencia_lancar", self.listed())
        items = [tool("gerencia_ler_arquivo", anexo=["image/jpeg"]), *self.ITEMS]
        self.ask("oi", items, {"chamar": [call("gerencia_ler_arquivo")]}, SAYS, scope=(set(), ["gerencia_ler_arquivo"]), photo=PHOTO)
        self.assertIn("gerencia_lancar", self.listed())

    def test_what_does_not_exist(self):
        """O módulo e a ferramenta que não existem voltam para a IA com o que vale."""
        self.ask("oi", self.ITEMS, {"chamar": [call(I.MORE_ID, app="netflix"), call("inventada_ver")]}, SAYS, scope=({"resolvia"}, []))
        self.assertIn("ERRO: esse módulo não está entre os que faltam (gerencia)", self.asked[1])
        self.assertIn("inventada_ver → ERRO: essa ferramenta não existe", self.asked[1])

    def test_what_goes_back_to_the_engine(self):
        """O motor direto recebe cada chamada com o resultado e se deu errado."""
        given = []

        class Engine:
            letters = 0

            def choose(self, *a):
                return {"apps": {"resolvia"}, "ids": set(), "filtrou": True, "motivo": ""}

            def web_search(self, channel):
                return False

            def start(self, *a, **k):
                pass

            def iteration(self, back, last):
                given.append([(text.split(":")[0][:6], error) for _, text, error in back])
                return [{"chamar": [call(I.MORE_ID, app="netflix"), call(I.MORE_ID, app="gerencia")]}, SAYS][len(given) - 1]
        self.ask("oi", self.ITEMS, SAYS, engine=Engine())
        self.assertEqual(given, [[], [("ERRO", True), ("Pronto", False)]])


if __name__ == "__main__":
    unittest.main()
