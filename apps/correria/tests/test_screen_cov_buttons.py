"""Os botões, um por um: o que cada toque manda ao servidor, o aviso que a pessoa lê e o que falta preencher antes. Pessoas, aparelhos e
pedidos inventados (Ana, Beto)."""
import json
import unittest

from tests.screen_states import Taps

PEOPLE_LIST = "S.avisoPessoas = { pessoas: [{ id: 'ana', nome: 'Ana', eu: true, celulares: ['x'] }, { id: 'beto', nome: 'Beto', celulares: ['y'] }] };"
NO_NOTICE = "S.avisoPessoas = { pessoas: [{ id: 'beto', nome: 'Beto', celulares: ['y'] }] };"
PROG = """S.tela = 'programar'; S.pgOutro = false; S.pgNovo = { projeto: '', programa: '' }; e.prog = { tem: true };
  S.prog = { fora: ['j2'], ia: 'auto', https: true, endereco: '', porta: 8098, maquinas: [{ id: 'm1', nome: 'Computador da Ana', ligado: true,
      projetos: [{ id: 'j1', nome: 'Site' }, { id: 'j2', nome: 'Antigo' }], programas: { claude: { tem: true, logado: true, limites: {} } } }],
    pedidos: [{ id: 'q1', estado: 'pronto', programa: 'claude', projeto_nome: 'Site', pedido: 'Arruma o total', inicio: 1, fim: 2, passos: [], enviar: [], tem_dif: true, mudou: [{ nome: 'total.py', mais: 2, menos: 1 }] }] };"""
ALEXA = """S.tela = 'alexa'; S.alFala = ''; e.alexa = { ligada: true, compras: true, tarefas: 'lista-1' }; S.alOnde = ['a1'];
  S.alexa = { audio: true, aparelhos: [{ id: 'a1', nome: 'Cozinha', online: true }, { id: 'g1', nome: 'A casa toda', tipo: 'grupo', online: true }],
    avisos: [{ id: 'v1', tipo: 'alarme', aparelho: 'a1', onde: 'Cozinha', ligado: true, hora: '07:00', repete: [1], quando_txt: 'seg às 07:00' }] };"""
ENC = """S.tela = 'encomendas'; e.emails = { ...e.emails, on: true, entregas_on: true };
  S.enc = { inventario: true, itens: [{ id: 'e1', nome: 'Encomenda', loja: 'Loja da Ana', grupo: 'chegou', situacao: 'chegou' }] };"""

LOGINS = {"todos": True, "logins": [{"id": "ana", "nome": "Ana", "admin": True, "pode": True}, {"id": "beto", "nome": "Beto", "pode": True}]}
ACCESS = f"S.acesso = JSON.parse('{json.dumps(LOGINS)}');"


class EachKey(Taps):
    def test_liga_e_desliga_e_diz_o_que_fez(self):
        self.open_()
        op = "S.tela = 'opcoes'; "
        self.taps([
            (op + "e.visita = { ligada: true };", "visita-ligar", {}, {"config": {"visita_on": False}}, "Visita em casa desligada"),
            (op + "e.visita = null;", "visita-ligar", {}, {"config": {"visita_on": True}}, "Visita em casa ligada"),
            (op + "e.youtube = { ligado: true };", "yt-ligar", {}, {"config": {"youtube_on": False}}, "YouTube desligado"),
            (op + "e.chrome = { ligado: true, disponivel: true };", "chrome-ligar", {}, {"config": {"chrome_on": False}}, "Chrome virtual desligado"),
            (op + "e.conversa_ia = { sentido: { ligado: true } };", "ia-sentido", {}, {"config": {"sentido": False}}, "Ajuda do Gemini desligada"),
            (op + "e.conversa_ia = null;", "ia-sentido", {}, {"config": {"sentido": True}}, "Ajuda do Gemini ligada"),
            (op + "e.central = { apps: false };", "central-ligar", {}, {"config": {"central_apps": True}}, "Os outros módulos usam as chaves daqui"),
            (op + "e.central = { apps: true };", "central-ligar", {}, {"config": {"central_apps": False}}, "Os outros módulos não usam mais as chaves daqui"),
            (op + "e.procurar = null;", "procurar-ligar", {}, {"config": {"procurar_on": True}}, "Procurar na casa toda ligado"),
            (op + "e.procurar = { on: true, apps: [] };", "procurar-ligar", {}, {"config": {"procurar_on": False}}, "Procurar na casa toda desligado"),
            (op + "e.emails = { ...e.emails, entregas_on: true };", "entregas-ligar", {}, {"emails/mudar": {"entregas_on": False}}, "Encomendas por e-mail desligadas"),
            (op + "e.alexa = { ligada: true, compras: true };", "alexa-compras", {}, {"config": {"alexa_compras": False}}, "Lista de compras da Alexa desligada"),
            (op + "e.alexa = { ligada: true, tarefas: 'l1' };", "alexa-tarefas", {"v": ""}, {"config": {"alexa_tarefas": ""}}, "Lista de tarefas da Alexa desligada"),
            (op + "e.alexa = { ligada: true, tarefas: 'l1' };", "alexa-tarefas", {"v": "l1"}, {}, ""),
            (op + "e.voz = null;", "voz", {}, {"voz/mudar": {"on": True}}, "Perguntar por voz ligado"),
            (op + "e.caixas = { on: true, onde: [], que: ['ronda'] };", "caixas-ligar", {}, {"config": {"falar_on": False}}, "Falar nas caixas da casa desligado"),
            (op + "e.caixas = { on: true, onde: [], que: ['ronda'] };", "caixa-que", {"v": "ronda"}, {"config": {"falar_que": []}}, ""),
            (op + "e.caixas = { on: true, onde: [], que: [] }; S.caixas = { caixas: [] };", "caixa-como", {"v": ""}, {"config": {"falar_sino": False}}, "A Alexa só fala"),
            (op + "e.caixas = { on: true, onde: [], que: [] }; S.caixas = { caixas: [] };", "caixas-testar", {}, {"caixas/testar": {}}, "!Nenhuma caixa respondeu."),
            (op + ACCESS, "acesso-todos", {"v": ""}, {"acesso": {"todos": False}}, "Só quem você escolher abre o CorrerIA", LOGINS),
            (op + ACCESS, "acesso-todos", {"v": "1"}, {}, ""),
            (op + ACCESS, "acesso-quem", {"v": "beto"}, {"acesso": {"quem": []}}, "Beto não abre mais o CorrerIA", LOGINS),
            (op + ACCESS, "acesso-quem", {"v": "ana"}, {}, ""),
            (op + "e.voz = { ligado: true, muda: true, apps: [{ id: 'casa', nome: 'A casa' }, { id: 'economia', nome: 'EconomIA', fora: true }] };", "voz-app", {"v": "casa"}, {"voz/mudar": {"fora": ["casa", "economia"]}}, "A casa não responde mais por voz"),
            (op + "e.voz = { ligado: true, muda: true, apps: [{ id: 'casa', nome: 'A casa' }, { id: 'economia', nome: 'EconomIA', fora: true }] };", "voz-app", {"v": "economia"}, {"voz/mudar": {"fora": []}}, "EconomIA responde por voz"),
            (op, "celular-bloco", {"v": "b9"}, {"config": {"mandar_bloco": "b9"}}, "As folhas vão para Do celular"),
            (op + "S.celBlocos = [{ id: 'b1', nome: 'Folhas da Ana' }];", "celular-bloco", {"v": "b1"}, {"config": {"mandar_bloco": "b1"}}, "As folhas vão para Folhas da Ana"),
        ])

    def test_o_aviso_ligado_comeca_com_quem_esta_na_tela(self):
        self.open_()
        op = "S.tela = 'opcoes'; "
        for a, k, to in (("aviso-modelo", "modelo_aviso", "modelo_para"), ("aviso-saiu", "saiu_aviso", "saiu_para"), ("aviso-desp", "desp_on", "desp_para")):
            for before, more in (("e.avisos = null;" + PEOPLE_LIST, {to: ["ana"]}), ("e.avisos = {};" + NO_NOTICE, {}),
                                ("e.avisos = { para: ['beto'], saiu: { para: ['beto'] }, desp: { para: ['beto'] } };" + PEOPLE_LIST, {})):
                self.taps([(op + before, a, {}, {"config": {k: True, **more}}, "")])
        self.taps([
            (op + "e.avisos = null;", "modelo-pessoa", {"v": "ana"}, {"config": {"modelo_para": ["ana"]}}, ""),
            (op + "e.avisos = { para: ['ana'] };", "modelo-pessoa", {"v": "ana"}, {"config": {"modelo_para": []}}, ""),
            (op + "e.aprovar = null;", "aprovar-pessoa", {"v": "ana"}, {"config": {"aprovar_para": ["ana"]}}, ""),
        ])

    def test_o_que_falta_escrever(self):
        self.open_()
        op = "S.tela = 'opcoes'; "
        self.taps([
            (op, "yt-chave-salvar", {}, {}, "Cole a chave do YouTube."),
            (op, "ch-salvar", {"v": "claude"}, {}, "Cole a chave do Claude."),
            (op, "nb-cliente", {}, {}, "Cole o ID e a chave secreta do cliente."),
            (op, "nb-concluir", {}, {}, "Cole o endereço que você copiou da barra."),
            (PROG + "S.prog.maquinas[0].projetos.push({ id: 'j3', nome: 'Loja' });", "prog-enviar", {}, {}, "Escolha um projeto."),
            (PROG + "S.pgNovo.projeto = 'j1';", "prog-enviar", {}, {}, "Escreva o que fazer."),
            (PROG + "S.pgV = S.prog.pedidos[0]; S.janela = 'prog-mais';", "prog-mais-enviar", {}, {}, "Escreva o que fazer."),
            (ALEXA, "alexa-mandar", {}, {}, "Escreva o que a Alexa vai falar."),
            (ALEXA + "S.alOnde = [];", "alexa-mandar", {}, {}, "Escolha uma Alexa."),
            (ALEXA + "S.alOnde = [];", "alexa-gravar", {}, {}, "Escolha uma Alexa."),
        ])


class TheDialogs(Taps):
    def test_programar(self):
        self.open_()
        self.taps([
            (PROG, "prog-dif", {"v": "q1"}, {"programar/diferenca": {"id": "q1"}}, "!O computador não respondeu."),
            (PROG, "prog-tirar", {"v": "m1"}, {"programar/tirar": {"id": "m1"}}, "Computador tirado"),
            (PROG, "prog-tirar", {"v": "m1"}, {"programar/tirar": {"id": "m1"}}, "!Não deu para tirar agora."),
            (PROG, "prog-fora", {"v": "j2"}, {"programar/opcoes": {"fora": []}}, ""),
            (PROG, "prog-fora", {"v": "j1"}, {"programar/opcoes": {"fora": ["j2", "j1"]}}, ""),
        ])
        self.assertEqual(self.drawing(PROG, "=S.pgOutro || false"), False)
        self.play("prog-outro")
        self.assertTrue(self.pg.evaluate("window.CORRERIA_TESTE.S.pgOutro"))

    def test_alexa(self):
        self.open_()
        self.taps([
            (ALEXA, "alexa-sair", {}, {"alexa/sair": {}}, "!A Amazon não respondeu."),
            (ALEXA, "alexa-sair", {}, {"alexa/sair": {}}, "Alexa desligada. Tire o CorrerIA dos aparelhos da sua conta, no site da Amazon.", {"ligada": False}),
            (ALEXA, "alexa-sair", {}, {"alexa/sair": {}}, "Alexa desligada", {"na_amazon": True}),
            (ALEXA, "alexa-apagar", {"v": "v1"}, {"alexa/apagar-alarme": {"id": "v1"}}, "Alarme apagado"),
            (ALEXA + "delete S.alexa.avisos[0].repete;", "alexa-apagar", {"v": "v1"}, {"alexa/apagar-alarme": {"id": "v1"}}, "Alarme apagado"),
        ])
        self.assertEqual(self.pg.locator("#toast button").count(), 0, "um alarme sem a repetição não tem como voltar igual")
        # o alarme novo: com uma Alexa só, ela já vem; o dia tocado duas vezes sai
        self.drawing(ALEXA + "S.alSino = false;")
        self.play("alexa-sino")
        self.play("alexa-novo")
        self.assertEqual(self.pg.evaluate("window.CORRERIA_TESTE.S.al.onde"), "a1")
        for d in (1, 3, 1):
            self.play("alexa-dia", v=str(d))
        self.assertEqual(self.pg.evaluate("[window.CORRERIA_TESTE.S.al.dias, window.CORRERIA_TESTE.S.alSino]"), [[3], True])
        self.play("janela-fechar")  # mudou: pergunta antes
        self.sees("#leave", "Salvar as mudanças?")
        self.pg.click('[data-a="sair-descartar"]')
        self.pg.wait_for_selector("#window", state="detached")

    def test_a_encomenda_que_chegou(self):
        self.open_()
        rooms = {"r": "O InventarIA não respondeu."}
        self.api("**/api/encomendas/comodos", get=lambda r: rooms["r"])
        self.taps([(ENC, "enc-voltar", {"v": "e1"}, {"encomendas/mudar": {"id": "e1", "acao": "nao_chegou"}}, "De volta às encomendas a caminho", {"itens": []})])
        self.drawing(ENC)
        self.play("enc-guardar", v="não existe")
        self.assertEqual(self.pg.locator("#window").count(), 0)
        self.play("enc-guardar", v="e1")
        self.sees("#enc-comodos", "O InventarIA não respondeu.")
        rooms["r"] = {"comodos": [{"id": "c1", "nome": "Sala"}]}
        self.pg.click("#enc-comodos button")
        self.sees("#enc-comodos", "Sala")
        self.assertEqual(self.pg.input_value("#f-parcel-name"), "", "«Encomenda» não é o nome do item")
        self.pg.click('[data-a="enc-guardar-ok"]')
        self.saw("Escreva o nome do item.")
        self.pg.fill("#f-parcel-name", "Cafeteira")
        self.pg.click('[data-a="enc-guardar-ok"]')
        self.saw("Escolha o cômodo.")
        self.pg.click('[data-a="enc-comodo"]')
        self.pg.unroute("**/api/**")
        did_send = self.sent_items("**/api/encomendas/mudar", "O InventarIA não guardou.")
        self.pg.click('[data-a="enc-guardar-ok"]')
        self.saw("O InventarIA não guardou.")
        self.assertEqual(self.pg.input_value("#f-parcel-name"), "Cafeteira", "a janela fica, com o que foi escrito")
        self.assertEqual(did_send, [{"id": "e1", "acao": "guardar", "nome": "Cafeteira", "comodo": "c1"}])

    def test_o_que_falta_nas_janelas(self):
        """O MCP sem o endereço, o alarme sem a Alexa e a chegada que o servidor recusa: a janela fica aberta, com o que foi escrito."""
        self.open_()
        arrival = """S.tela = 'opcoes'; S.aba = 'opcoes'; S.janela = 'chegada'; S.cheg = { pessoas: [{ id: 'beto', nome: 'Beto' }], lugares: [{ id: 'zone.home', nome: 'Casa' }], lista: [] };
            S.chg = { id: '', pessoa: 'beto', lugar: 'zone.home', ate: '12:40', dias: [1], para: ['ana'], descansa: true, orig: '' };"""
        self.taps([
            ("S.tela = 'opcoes'; S.aba = 'mcp'; S.mcps = []; S.janela = 'mcp-fora'; S.mc = { id: '', nome: 'Notas da Ana', url: '', token: '', assunto: '', fora: [], direto: [], ferramentas: [], orig: '' };", "mc-salvar", {}, {}, "Cole o endereço do MCP."),
            (ALEXA + "S.al = { onde: '', hora: '07:00', dias: [], orig: '' }; S.janela = 'alexa-alarme';", "alexa-criar", {}, {}, "Escolha uma Alexa."),
            (ALEXA + "S.al = { onde: 'a1', hora: '07:00', dias: [], orig: '' }; S.janela = 'alexa-alarme';", "alexa-criar", {}, {"alexa/alarme": {"onde": ["a1"], "hora": "07:00", "dias": []}}, "!A Amazon não respondeu."),
            (arrival, "chegada-salvar", {}, {"chegadas/salvar": {"id": "", "pessoa": "beto", "lugar": "zone.home", "ate": "12:40", "dias": [1], "para": ["ana"], "descansa": True}}, "!Essa chegada já existe."),
        ])
        self.sees("#window", "Beto", "Casa")
        self.assertEqual(self.pg.input_value("#arrival-until"), "12:40")

    def test_a_tela_que_nao_atualiza_fica_com_o_que_tinha(self):
        """A leitura que falhou com a lista na tela: a frase e o Tentar de novo por cima, e a lista de antes embaixo."""
        self.open_()
        cel = "S.tela = 'celular'; e.celular = { on: true, onde: [] }; S.cel = { onde: [], janelas: [], itens: [{ id: 'x1', nome: 'Receita da Ana', em: '2026-01-05T10:00:00' }] };"
        for js, a, route, stays in ((ALEXA, "tela-alexa", "alexa", "Cozinha"), (PROG, "tela-programar", "programar", "Computador da Ana"), (ENC, "tela-encomendas", "encomendas", "Chegaram"), (cel, "tela-celular", "celular", "Receita da Ana")):
            with self.subTest(a):
                self.fail_now(f"**/api/{route}", "Não veio agora.")
                self.drawing(js + "S.tela = '';")
                self.play(a)
                self.sees("#app", "Não veio agora.", "Tentar de novo", stays)

    def test_o_recado_gravado_que_nao_grava(self):
        """O microfone fechado diz por quê; o Cancelar no meio joga fora o que foi gravado, e nada vai para a Alexa."""
        self.open_()
        did_send = self.sent_items("**/api/alexa/audio", {})
        self.drawing(ALEXA)
        self.pg.evaluate("""() => { const c = new AudioContext(), d = c.createMediaStreamDestination(); window.__erro = 'NotFoundError';
            Object.defineProperty(navigator, 'mediaDevices', { value: { getUserMedia: async () => { if (window.__erro) throw new DOMException('x', window.__erro); await window.__espera; return d.stream; } } }); }""")
        self.pg.click('[data-a="alexa-gravar"]')
        self.saw("Não achei um microfone neste aparelho.")
        self.pg.wait_for_selector('[data-a="alexa-gravar"]:not([disabled])')
        self.pg.evaluate("window.__erro = ''")
        self.pg.click('[data-a="alexa-gravar"]')
        self.pg.click('[data-a="alexa-parar"]')
        self.pg.wait_for_selector('[data-a="alexa-mandar"]')
        # saiu da tela com o microfone ainda abrindo: ele fecha assim que abre
        self.pg.evaluate("() => { window.__espera = new Promise(ok => { window.__abre = ok; }); }")
        self.pg.click('[data-a="alexa-gravar"]')
        self.play("mais")
        self.pg.evaluate("window.__abre()")
        self.pg.wait_for_function("window.CORRERIA_TESTE.S.tela === 'mais' && !window.CORRERIA_TESTE.S.alFala")
        self.assertEqual(did_send, [])

    def test_pular_a_ronda(self):
        self.open_()
        self.taps([
            ("", "ronda-pular", {"v": "casa"}, {"rondas/pular": {"ronda": "casa", "onde": [""]}}, "Pulada: vence de novo em 7 dias", {"volta": 7}),
            ("", "ronda-pular", {"v": "casa"}, {"rondas/pular": {"ronda": "casa", "onde": [""]}}, "Pulada: vence de novo em 1 dia", {"volta": 1}),
            ("", "ronda-dias", {"r": "casa", "v": "1"}, {"config": {"ronda_prazo": {"ronda": "casa", "dias": 1}}}, "Aviso depois de 1 dia sem ronda", {}),
            ("", "ronda-pular", {"v": "casa", "onde": '["Sala"]'}, {"rondas/pular": {"ronda": "casa", "onde": ["Sala"]}}, "!Esta ronda não vence."),
        ])

    def test_o_aviso_do_celular_abre_o_lugar_certo(self):
        """O toque no aviso leva o endereço pelo Home Assistant; cada um abre a tela dele, e o mesmo não abre duas vezes."""
        self.outside_page()
        is_enabled = "e.procurar = { on: true, apps: ['gerencia'] }; e.prog = { tem: true }; e.emails = { on: true, entregas_on: true }; e.celular = { on: true };"
        for full_path, screen in (("/procurar", "procurar"), ("/programar", "programar"), ("/encomendas", "encomendas"), ("/celular/x1", "celular"), ("/celular", "celular"),
                              ("/mcp", "opcoes"), ("/rondas/", "ronda-escolha"), ("/agora", "agora"), ("/mais", "mais")):
            with self.subTest(full_path):
                self.inside.evaluate("js => { const S = window.CORRERIA_TESTE.S; S.tela = ''; new Function('S', 'e', js)(S, S.e); }", is_enabled)
                self.goes(full_path)
                self.inside.wait_for_function("t => window.CORRERIA_TESTE.S.tela === t", arg=screen)
        self.inside.evaluate("window.CORRERIA_TESTE.S.tela = 'sobre'")
        self.goes("/mais")
        self.goes("")
        self.assertEqual(self.inside.evaluate("window.CORRERIA_TESTE.S.tela"), "sobre")
        self.goes("/ir/Mais/Configura%C3%A7%C3%B5es/MCP")
        self.inside.wait_for_function("window.CORRERIA_TESTE.S.tela === 'opcoes' && window.CORRERIA_TESTE.S.aba === 'mcp'")

    def outside_page(self):
        """O app num quadro, com a página do Home Assistant em volta."""
        import tests.test_screen as T
        self.open_(before=lambda pg: pg.route("**/fora", lambda r: r.fulfill(body='<iframe src="/" style="width:400px;height:800px"></iframe>', content_type="text/html")))
        self.pg.goto(self.url.rstrip("/") + "/fora")
        self.inside = T.wait_board(self.pg, lambda u: u.rstrip("/") == self.url.rstrip("/"))
        self.inside.wait_for_selector("#ch-txt")

    def goes(self, full_path):
        self.pg.evaluate("p => document.querySelector('iframe').contentWindow.postMessage({ type: 'home-assistant/properties', route: { path: p } }, '*')", full_path)


if __name__ == "__main__":
    unittest.main()
