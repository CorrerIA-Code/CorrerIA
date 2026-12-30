"""As Configurações › Integrações, WhatsApp e MCP em cada estado: a IA (no Home Assistant, direta e sem nenhuma), as chaves, os limites
dos apps, o Falar, as IAs conectadas e o endereço que não chega. Dados inventados."""
import unittest

from tests.screen_states import Drawings, Screens

MODELS = "[{ id: 'mod-1', nome: 'Claude Um', compara: 'o mais capaz', indicado: true }, { id: 'mod-2', nome: 'Claude Dois' }]"


class InEachState(Drawings):
    def test_quem_responde_na_conversa(self):
        site = self.without_home()
        self.table("#ia", [
            # no site, sem nenhuma IA: com ou sem uma chave guardada
            (site + "e.ias = { lista: [] }; e.apps = [{ app: 'gerencia', nome: 'GerencIA', ferramentas: true }];", ["Nenhuma IA · Cole a chave do Claude, do Gemini, do ChatGPT ou do OpenRouter mais abaixo."], ["Home Assistant"]),
            (site + "e.ias = { lista: [] }; e.apps = [{ app: 'gerencia', nome: 'GerencIA', ferramentas: true }]; e.conversa_ia = { opcoes: [{ id: 'ha', nome: 'A da casa' }, { id: 'claude', nome: 'Claude API' }] };",
             ["Nenhuma IA · Escolha uma na lista abaixo.", "Para conversar"], ["Padrão do Home Assistant"]),
            # a direta, com e sem o nome do modelo
            ("e.conversa_ia = { escolhida: 'claude', opcoes: [{ id: 'claude', nome: 'Claude API', modelo: 'Claude Um' }] };", ["Pronta para conversar · Claude API, com o Claude Um."]),
            ("e.conversa_ia = { escolhida: 'claude', opcoes: [{ id: 'claude', nome: 'Claude API' }] };", ["Pronta para conversar · Claude API."], ["com o Claude Um"]),
            # a escolhida que saiu do Home Assistant e a que respondeu
            ("e.ias.escolhida = 'ai_task.saiu'; e.ia = {};", ["A IA escolhida não está mais no Home Assistant · Usando a padrão. Escolha outra abaixo."]),
            ("e.ias = { lista: [{ id: 'ai_task.uma', nome: 'IA da Ana' }] }; e.ia = { ok: true, em: new Date().toISOString() };", ["Usando IA da Ana, que respondeu"], ["simulada"]),
            ("e.ia = { ok: false, erro: 'Sem cota hoje.' }; e.ias = { lista: [] };e.apps = [{ app: 'gerencia', nome: 'GerencIA', ferramentas: true }];", ["IA do Home Assistant · Sem cota hoje."]),
            # sem app com ferramentas nem IA, o cartão não aparece
            ("e.ias = { lista: [] };", None),
        ], "S.tela = 'opcoes'; ")

    def test_as_chaves_e_os_modelos(self):
        before = f"S.tela = 'opcoes'; const M = {MODELS}; "
        self.table("#ch-claude", [
            ("e.central.claude = {};", ["Com a chave, o Claude pode responder na Conversa.", "Entre no Claude Console."], ["Modelo", "Apagar"]),
            ("e.central.claude = { chave: '••••1234', modelo: 'mod-1', modelos: M, saiu: { de: 'Zero', para: 'Um' } };", ["Chave ••••1234 · funcionando", "O Zero saiu do ar, e o Um entrou no lugar.", "Como criar outra chave", "Apagar"], ["Entre no Claude Console."]),
            # o modelo que a lista não tem mais aparece pelo id
            ("e.central.claude = { chave: '••••1234', modelo: 'mod-9', novo: true, mais_novo: 'mod-9', modelos: M };", ["Troca sozinho quando sai um novo do mesmo tipo.", "mod-9 · o mais novo"]),
            ("S.chTesta.claude = 'mod-2'; S.chComo = { claude: true }; e.central.claude = { chave: '••••1234', modelo: 'mod-1', modelos: M };", ["Testando o Claude Dois…", "Entre no Claude Console."]),
        ], before)
        self.drawing("delete S.chTesta.claude; delete S.chComo;")

    def test_as_chaves_para_os_apps(self):
        today = "quando: new Date().toISOString()"
        before = "S.tela = 'opcoes'; e.central.claude = { chave: '••••1234', modelos: [] }; S.chUsado = true; "
        self.table("#central", [
            ("e.central.usado = [];", ["Dividir com os outros módulos", "Perguntas hoje", "0 de 200 perguntas", "Restam 200", "Nenhum módulo usou."]),
            # o de maior uso é o que conta no limite; um serviço que esta tela ainda não conhece aparece com o nome dele
            (f"e.central.usado = [{{ nome: 'EconomIA', servico: 'gerar', hoje: 3, {today} }}, {{ nome: 'InventarIA', servico: 'gerar', hoje: 150, {today} }}, {{ nome: 'MemorIA', servico: 'gerar', {today} }}, {{ nome: 'OdisseIA', servico: 'buscar', hoje: 1, {today} }}, {{ nome: 'OdisseIA', servico: 'traduzir', {today} }}];",
             ["150 de 200 perguntas (InventarIA)", "Restam 50", "1 de 30 pesquisas (OdisseIA)", "3 vezes hoje", "1 vez hoje", "traduzir", "Quem usou (5)"]),
            ("e.central.apps = false;", ["Dividir com os outros módulos"], ["Limite de cada módulo"]),
            ("e.central.claude = {};", None),
        ], before)

    def test_o_falar(self):
        self.table("#falar", [
            (self.without_home() + "e.fala_tela = {};", ["Sem fala para texto", "Cole a chave do Gemini ou do ChatGPT mais abaixo."], ["Home Assistant Cloud"]),
            ("e.fala_tela = { sem_motor: true };", ["Sem fala para texto · Veja abaixo como ligar.", "Home Assistant Cloud"]),
            ("e.config.whatsapp = true; e.fala = { pronta: false, motivo: 'O motor não aceita o áudio do WhatsApp.' };", ["Pronto para ouvir", "Áudios do WhatsApp · O motor não aceita o áudio do WhatsApp."]),
            ("e.fala_tela = { pronta: true, escolha_sumiu: true, opcoes: [{ id: 'correria.gemini', nome: 'Gemini' }] }; e.fala_escolha = 'correria.gemini';", ["O escolhido não foi encontrado: usando o automático."], ["O áudio vai para o Google."]),
            ("e.fala_tela = { pronta: true, opcoes: [{ id: 'correria.gemini', nome: 'Gemini', aviso: 'O áudio vai para o Google.' }] }; e.fala_escolha = 'correria.gemini';", ["Transcreve com a fala para texto do Home Assistant.", "O áudio vai para o Google."]),
        ], "S.tela = 'opcoes'; ")

    def test_as_ias_conectadas(self):
        before = "S.tela = 'opcoes'; S.aba = 'mcp'; e.mcp = { ligado: true, pedidos: [], conexoes: [] }; "
        self.table("#mcp", [
            ("e.mcp.conexoes = [{ id: 'c1', nome: '', saiu: true }];", ["Quem aprovou não está mais no Home Assistant, e esta IA não entra mais."], ["Leu nos últimos"]),
            ("e.mcp.conexoes = [{ id: 'c1', nome: 'Claude', pessoa: 'Ana' }];", ["Ana", "Leu nos últimos 7 dias (0)"], ["usou"]),
            ("S.leuAberto = { c1: true }; e.mcp.conexoes = [{ id: 'c1', nome: 'Claude', pessoa: 'Ana', leu: { desde: '2026-12-20', apps: [{ nome: 'GerencIA', itens: [['Resumo', 3], ['Contas', 1]] }] } }];",
             ["Leu nos últimos 7 dias (4)", "Resumo (3 vezes) · Contas", "Contado desde 20/12."]),
            ("delete e.webhook; e.mcp.url = 'https://correria.casa-exemplo.com.br/mcp';", ["Sem certificado", "Na IA, em Conectores, adicione um conector personalizado"]),
        ], before)
        # o endereço do túnel: o IP que o servidor disse, o da barra do navegador e, sem nenhum dos dois, o que falta trocar
        for ip, host, has in (("192.168.1.20", "", "http://192.168.1.20:8444"), ("", "", "http://127.0.0.1:8444")):
            self.assertIn(has, self.drawing(before + "e.webhook.tunel = { ligado: true, porta: 8444, ip: x };", "=document.querySelector('#f-tunnel').value", ip))
        self.assertIn("hostname: correria.seu-dominio.com.br", self.drawing(before + "e.webhook.tunel = { ligado: true };", "=document.querySelector('#f-tunnel').value"))

    def test_o_endereco_que_nao_chega(self):
        """O Duck DNS e outro serviço dizem coisas diferentes para fazer."""
        before = "S.tela = 'opcoes'; S.aba = 'whatsapp'; e.config.whatsapp = true; const de = (h, s) => { e.config.endereco = 'https://' + h; e.webhook.https = true; e.webhook.saude = { [h]: s }; }; "
        self.table("#webhook", [
            ("de('casa-exemplo.duckdns.org', { existe: false });", ["O endereço não existe na internet · Confira o nome aqui e no app Duck DNS."]),
            ("de('casa-exemplo.com.br', { existe: false });", ["O endereço não existe na internet · Confira o nome."], ["no app Duck DNS."]),
            ("de('casa-exemplo.duckdns.org', { leva: '203.0.113.9', casa: '203.0.113.7' });", ["A casa está no 203.0.113.7, e o endereço leva ao 203.0.113.9. Reinicie o app Duck DNS"]),
            ("de('casa-exemplo.com.br', { leva: '203.0.113.9', casa: '203.0.113.7' });", ["Confira o serviço que atualiza o endereço."]),
        ], before)

    def test_os_avisos_do_alto(self):
        self.table("#app", [
            ("S.tela = 'agora'; S.agEm = Date.now(); S.ag = { apps: [], paginas: [{ linhas: [{ urgente: { corrigido: '2026.12.4', seguranca: true } }] }] };", ["Atualize o Home Assistant hoje: a 2026.12.4 corrige uma falha de segurança grave."]),
            ("S.tela = 'agora'; S.agEm = Date.now(); S.ag = { apps: [], paginas: [{ linhas: [{ urgente: { corrigido: '2026.12.4' } }] }] };", ["a 2026.12.4 corrige um problema grave."]),
            ("S.ag = null; e.dados = { voltou: '2026-12-20T10:00:00' };", ["O arquivo dos dados estragou. Voltei à versão de"]),
            ("e.dados = { voltou: '2026-12-20T10:00:00', de: 'das conversas' };", ["O arquivo das conversas estragou."]),
        ])


class WhatIsTapped(Screens):
    def test_o_nome_da_ia_escolhida_no_aviso(self):
        """As duas listas de onde vem o nome (as diretas e as do Home Assistant); sem ele, a padrão."""
        self.open_()
        did_send = self.sent_items("**/api/config", {})
        self.drawing("S.tela = 'opcoes'; e.conversa_ia = { escolhida: 'ha', opcoes: [{ id: 'claude', nome: 'Claude API' }] };")
        for sel, value, sentence in (("#f-ia", "claude", "IA para conversar: Claude API"), ("#f-ia-pesquisa", "claude", "IA para pesquisar na internet: Claude API"),
                                  ("#f-ia-fotos", "", "IA para ler fotos e PDFs: igual à de conversar")):
            self.pg.evaluate("""([s, v]) => { const T = window.CORRERIA_TESTE; T.S.tela = 'opcoes'; T.S.e.conversa_ia = { opcoes: [{ id: 'claude', nome: 'Claude API' }] }; T.render();
                const el = document.querySelector(s); el.value = v; el.dispatchEvent(new Event('change', { bubbles: true })); }""", [sel, value])
            self.saw(sentence)
        self.assertEqual(len(did_send), 3)

    def test_a_lista_de_modelos_que_nao_marca_o_visto(self):
        """O que saiu, já visto, some do alto; se o servidor não respondeu, fica para a próxima vez, sem erro na tela."""
        self.open_()
        saw = self.sent_items("**/api/central/vistos", "O servidor caiu.")
        self.drawing(f"S.tela = 'opcoes'; e.central.claude = {{ chave: '••••1234', modelo: 'mod-1', modelos: {MODELS}, linhas: ['O Claude Um saiu.'] }};")
        self.pg.evaluate("document.querySelector('#f-ch-claude-model').dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true })) || window.__selectSheet.open(document.querySelector('#f-ch-claude-model'))")
        self.pg.wait_for_selector(".ss-wrap .ss-opt")
        self.sees(".ss-wrap", "Melhor custo-benefício", "Troca sozinho quando sai um novo do mesmo tipo.")
        self.when(lambda: saw)
        self.assertEqual(saw, [{"provedor": "claude"}])

    def test_pelo_nome_o_tunel_diz_o_que_trocar(self):
        self.previous_url, self.__class__.url = self.url, self.url.replace("127.0.0.1", "localhost")
        self.addCleanup(lambda: setattr(self.__class__, "url", self.previous_url))
        self.open_()
        self.assertIn("http://IP-do-Home-Assistant:8444", self.drawing("S.tela = 'opcoes'; S.aba = 'mcp'; e.mcp = { ligado: true }; e.webhook.tunel = { ligado: true, porta: 8444 };", "=document.querySelector('#f-tunnel').value"))


if __name__ == "__main__":
    unittest.main()
