"""O que a tela diz quando a resposta não vem: a busca que o reinício parou, a pergunta ao InventarIA que não chegou e a foto que não abre. Roda as funções da página."""
import json
import unittest

from page_functions import HAS_NODE, on_screen


@unittest.skipUnless(HAS_NODE, "sem o Node")
class Waiting(unittest.TestCase):
    def see(self, run):
        return on_screen({"cfg": {}, "run": run})[0]

    def test_the_search_that_the_restart_stopped(self):
        """A janela ficava em «Procurando as avaliações…» para sempre, com o Avaliar de novo apagado."""
        self.assertEqual(self.see("whileWaiting({estado: 'novo'})"), {"estado": "erro", "msg": "A busca parou no meio, porque o EconomIA reiniciou. Toque em Avaliar de novo."})
        self.assertEqual(self.see("whileWaitingBrands({estado: '', item: 'Café'})")["estado"], "erro")
        for going in ("buscando", "pronto", "erro"):
            self.assertEqual(self.see(f"[whileWaiting({{estado: '{going}'}}), whileWaitingBrands({{estado: '{going}'}})]"), [{"estado": going}] * 2)

    def asking(self, name, answers, steps, cfg=None):
        """A pergunta `name` com as respostas dadas (None é a que não chegou); `steps` é o que a casa faz, e o que o teste lê vem de `seen`."""
        return on_screen({"cfg": {"lista": [{"produto": "Café"}], **(cfg or {})}, "run": """(async () => { const answers = %s, sent = [], told = [], seen = []; MODE = 'addon';
          renderList = renderScreenOffers = renderFoodPeople = () => {}; toastAlone = (t) => told.push(t); setTimeout = () => 0;
          sendJson = (route, body) => { sent.push(body); const a = answers.shift(); return a ? Promise.resolve(a) : Promise.reject(new TypeError('Failed to fetch')); };
          const q = %s, rest = async () => { for (let i = 0; i < 12; i++) await null; }; %s; return {seen, told, asked: sent.length, last: sent[sent.length - 1]}; })()""" % (json.dumps(answers), name, steps)})[0]

    def test_the_question_that_did_not_get_there(self):
        """As Opções diziam «Nenhum item no InventarIA», como se a casa não tivesse nada. Agora, a mesma frase nas quatro perguntas, e o que já se sabia fica."""
        for name, on, whom in (("AT_HOME", "casa", "perguntar ao InventarIA"), ("ITEM_PHOTOS", "fotos", "perguntar ao InventarIA"), ("ALLERGIES", "alergia", "perguntar ao CronologIA"), ("GENERICS", "generico", "ver a tabela da Anvisa")):
            said = f"Não consegui {whom} agora. Tento de novo em alguns minutos."
            r = self.asking(name, [None, {"ligado": True, "total": 128, "itens": {"Café": {"txt": "Tem 2"}}}, None],
                            "for (let i = 0; i < 3; i++) { q.ask(true); await rest(); seen.push([q.data.aviso, Object.keys(q.data.itens)]); }", {"repor": {on: True}})
            self.assertEqual(r["seen"], [[said, []], ["", ["Café"]], [said, ["Café"]]], name)

    def test_when_the_list_asks(self):
        full = {"tem": True, "total": 3, "itens": {"Chá": {"txt": "Tem 1, na Copa"}}}
        off = self.asking("AT_HOME", [full], "q.ask(true); await rest()", {"repor": {"sem_casa": True}})
        self.assertEqual(off["asked"], 0, "com a chave desligada, ninguém pergunta")
        r = self.asking("AT_HOME", [full] * 4, "q.ask(); q.ask(); await rest(); q.ask(); await rest(); seen.push(sent.length); state.lista.push({produto: 'Chá'}); q.ask(); await rest(); seen.push(sent.length); q.expires(); q.ask(); await rest()",
                        {"repor": {"casa": True}})
        self.assertEqual((r["seen"], r["asked"]), ([1, 2], 3), "uma por vez, e de novo só quando a lista muda ou passam os cinco minutos")
        self.assertEqual(r["told"], ["Chá: tem 1, na Copa."], "o que acabou de entrar e já existe em casa, uma vez só")
        r = self.asking("AT_HOME", [full] * 3, "q.ask(); state.lista.push({produto: 'Chá'}); await rest()", {"repor": {"casa": True}})
        self.assertEqual((r["asked"], r["last"]), (2, {"nomes": ["Café", "Chá"]}), "a lista que mudou no meio pergunta de novo")
        r = self.asking("AT_HOME", [full] * 2, "q.isWaiting = true; q.ask(); await rest(); seen.push(sent.length); q.isWaiting = false; q.ask(true); await rest()", {"repor": {"casa": True}})
        self.assertEqual((r["seen"], r["asked"]), ([0], 1), "ligada agora, só depois de gravar")
        r = self.asking("ALLERGIES", [{"ligado": True, "falta": 2, "itens": {}}, {"ligado": True, "itens": {}}], "q.ask(); await rest()")
        self.assertEqual(r["asked"], 2, "a que veio pela metade pede o resto")

    def test_several_photos(self):
        """Uma que não abria deixava todas de fora."""
        send = "(shrinks = (f) => f === 'x' ? Promise.reject(new Error()) : Promise.resolve(f), shrinksAll({}).catch(e => e.message))"
        for files, want in ((["a", "b"], {"fotos": ["a", "b"], "fora": ""}), (["a", "x", "b"], {"fotos": ["a", "b"], "fora": "1 foto não abriu e ficou de fora. Use JPG ou PNG."}),
                            (["x", "a", "x"], {"fotos": ["a"], "fora": "2 fotos não abriram e ficaram de fora. Use JPG ou PNG."}),
                            (["x"], "Não consegui abrir essa foto. Use JPG ou PNG."), (["x", "x"], "Não consegui abrir essas fotos. Use JPG ou PNG.")):
            self.assertEqual(self.see(send.format(files)), want)

    def reading(self, answers, closes_at=99):
        """A espera com as respostas dadas, uma por pergunta: o que ela avisou, na ordem. None é a conexão que caiu; a que passa do fim repete a última."""
        return self.see("""(async () => { const answers = %s, said = [], queue = []; let asked = 0;
          setTimeout = (f) => queue.push(f); READ_TRIES = 2;
          getJson = () => { const a = answers[Math.min(asked++, answers.length - 1)]; return a ? Promise.resolve(a) : Promise.reject(new TypeError('Failed to fetch')); };
          awaitReading('l1', {isCurrent: () => asked < %d, part: (n, of) => said.push(n + ' de ' + of), ready: (j) => said.push('pronto ' + j.itens), failure: (w) => said.push(w)});
          while (queue.length) { queue.shift()(); await new Promise((ok) => setImmediate_(ok)); }
          return [asked, said]; })()""".replace("setImmediate_(ok)", "Promise.resolve().then(() => Promise.resolve()).then(() => Promise.resolve()).then(ok)") % (json.dumps(answers), closes_at))

    def test_the_ai_reading_photos(self):
        """A lista, o encarte e os cupons esperam do mesmo jeito (api/ai-reading.js)."""
        going, done = {"status": "lendo"}, {"status": "pronto", "itens": 3}
        part = [{"status": "lendo", "partes": [n, 3]} for n in range(3)]
        self.assertEqual(self.reading([going, None, done]), [3, ["pronto 3"]], "cai e volta")
        self.assertEqual(self.reading([part[0], part[0], part[1], part[1], part[1], part[2], done]), [7, ["1 de 3", "1 de 3", "2 de 3", "2 de 3", "2 de 3", "3 de 3", "pronto 3"]], "cada parte lida recomeça a espera")
        self.assertEqual(self.reading([going]), [3, ["A leitura demorou demais. Tente de novo."]])
        self.assertEqual(self.reading([{"status": "erro", "erro": "A IA não leu."}]), [1, ["A IA não leu."]])
        asked, said = self.reading([None])
        self.assertEqual(asked, 3)
        self.assertRegex(said[0], "^Sem conexão")
        self.assertEqual(self.reading([going, done], closes_at=2), [2, []], "a caixa que fechou larga a leitura")


if __name__ == "__main__":
    unittest.main()
