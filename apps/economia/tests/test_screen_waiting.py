"""O que a tela diz quando a resposta não vem: a busca que o reinício parou, a pergunta ao InventarIA que não chegou e a foto que não abre. Roda as funções da página."""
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


if __name__ == "__main__":
    unittest.main()
