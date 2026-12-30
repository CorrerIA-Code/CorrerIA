"""A tela com o estado de um servidor de outra versão (o app acabou de atualizar e a página ainda é a de antes, ou o contrário): as partes
que faltam no /api/estado não quebram nenhuma tela, e o que depende delas some ou diz que não há nada."""
import unittest

from tests.screen_states import Taps

# só o que toda versão manda; e o que sobra quando nem isso veio inteiro
LITTLE = """S.e = { versao: '1.0.0', config: {}, apps: [{ app: 'gerencia', nome: 'GerencIA', ferramentas: true }], pessoas: [], webhook: { https: true, tunel: {} }, dados: null,
  mcp: {}, quadro: { disponivel: false, listas: [] }, uso_ia: null };"""
ALMOST_NOTHING = "S.e = { versao: '1.0.0', config: {}, apps: [{ app: 'gerencia', nome: 'GerencIA', ferramentas: true }] };"
SCREEN_LIST = {"": "Conversa", "mais": "Mais", "sobre": "Sobre", "rondas": "Rondas", "quadros": "Quadros", "agora": "Gráficos", "relatorio": "Relatório", "ano": "O ano da casa",
         "encomendas": "Encomendas", "alexa": "Alexa", "programar": "Programar", "celular": "", "procurar": "Procurar", "conversas": "Conversas", "ronda-escolha": "Roteiros"}
TABS = {"apps": "Memória da IA", "whatsapp": "WhatsApp", "mcp": "MCP", "dados": "Backup", "aparencia": "Tema", "opcoes": "Rondas"}


class OtherVersion(Taps):
    def test_cada_tela_abre_com_o_que_tem(self):
        self.open_()
        for name, state in (("pouco", LITTLE), ("quase nada", ALMOST_NOTHING)):
            cases = [(f"S.tela = '{t}';", title) for t, title in SCREEN_LIST.items()] + [(f"S.tela = 'opcoes'; S.aba = '{a}';", title) for a, title in TABS.items()]
            for js, title in cases:
                with self.subTest(name, tela=js):
                    t = self.drawing(state + js)
                    self.assertIn(title, t)
                    for garbage in ("undefined", "NaN", "[object"):
                        self.assertNotIn(garbage, t)

    def test_a_conversa_sem_o_que_veio_depois(self):
        """As respostas de uma versão de antes: sem as contagens, sem as fontes e sem as perguntas do lugar."""
        self.open_()
        for message in ("{ de: 'ia', texto: 'Oi, Ana.' }", "{ de: 'ia', texto: 'Oi, Ana.', em: '2026-01-05T10:00:00' }"):
            self.assertIn("Oi, Ana.", self.drawing(ALMOST_NOTHING + f"S.ch.msgs = [{message}]; S.ch.rondas = null;"))

    def test_os_botoes_mandam_do_mesmo_jeito(self):
        self.open_()
        op = ALMOST_NOTHING + "S.tela = 'opcoes'; "
        self.taps([
            (op, "aprovar-ligar", {}, {"config": {"aprovar": True}}, "Aprovar no celular ligado"),
            (op, "caixas-ligar", {}, {"config": {"falar_on": True}}, "Falar nas caixas da casa ligado"),
            (op, "voz", {}, {"voz/mudar": {"on": True}}, "Perguntar por voz ligado"),
            (op, "aviso-modelo", {}, {"config": {"modelo_aviso": True}}, "Aviso de modelo novo ligado"),
        ])


if __name__ == "__main__":
    unittest.main()
