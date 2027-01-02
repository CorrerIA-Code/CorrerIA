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

    def test_the_question_that_did_not_get_there(self):
        """As Opções diziam «Nenhum item no InventarIA», como se a casa não tivesse nada."""
        said = "Não consegui perguntar ao InventarIA agora. Tento de novo em alguns minutos."
        self.assertEqual(self.see("homeSilent(null)"), {"tem": True, "total": 0, "itens": {}, "aviso": said})
        known = "{tem: true, aviso: '', total: 128, itens: {Café: {txt: 'Tem 2'}}}"
        self.assertEqual(self.see(f"homeSilent({known})"), {"tem": True, "total": 128, "itens": {"Café": {"txt": "Tem 2"}}, "aviso": said}, "o que já se sabia fica na lista")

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
