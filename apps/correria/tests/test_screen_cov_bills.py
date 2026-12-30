"""As contas de fora e os avisos em cada estado: o Gemini Notebook, a Conta do Google, a do Outlook, os e-mails do governo, o YouTube, o
Aprovar no celular, os Avisos e os quadros que a casa montou. Dados inventados."""
import unittest

from tests.screen_states import Drawings

APPS = "e.apps = ['gerencia', 'cronologia'].map(a => ({ app: a, nome: a, ferramentas: true })); "
INTEGRA = APPS + "S.tela = 'opcoes'; "
OPTIONS = INTEGRA + "S.aba = 'opcoes'; S.rondas = []; S.rondasPedidas = true; "
CALENDARS = "e.agendas = { disponivel: true, google_agenda: { on: true, itens: [] }, google_tarefas: { on: false, itens: [] }, outlook: { on: true, itens: [] } }; "


class InEachState(Drawings):
    def test_o_gemini_notebook(self):
        before = INTEGRA + "S.nbAberto = true; S.nbLista = null; S.nbNegou = false; const n = e.notebook = { ligado: true, cliente: '••••.com', conectado: true, notebook: { id: 'n1', nome: 'Casa' }, fontes: 1, cheio_em: 0, enviar: { resumo: true }, ultimos: [] }; "
        today = "new Date().toISOString()"
        self.table("#notebook", [
            ("n.cliente = '';", ["Modo pessoal", "ID do cliente"], ["Entrar com o Google"]),
            ("n.conectado = false;", ["Falta entrar com o Google", "Concluir"], ["Não deu"]),
            ("n.conectado = false; n.erro = 'Não deu para entrar.';", ["Não deu para entrar."]),
            ("n.notebook = { id: '' };", ["Conectado · escolha o notebook", "Ver meus notebooks", "Criar notebook"], ["Ative a"]),
            ("delete n.notebook; S.nbNegou = true; S.nbLista = [];", ["Nenhum notebook seu.", "Ative a API do Gemini Notebook"]),
            ("", ["Conectado · Casa · 1 fonte", "1 de 50 fontes", "Restam 49", "Últimos envios", "Nada enviado."]),
            ("n.fontes = 60; delete n.ultimos;", ["60 de 300 fontes", "Restam 240", "Nada enviado."]),
            ("n.fontes = 301;", ["301 de 600 fontes", "Restam 299"]),
            ("n.fontes = 50;", ["50 de 50 fontes Cheio"], ["está cheio com"]),
            ("n.fontes = 1; n.cheio = true; n.cheio_em = 1;", ["1 de 1 fontes Cheio", "O notebook está cheio com 1 fonte: apague", "Criar notebook novo"]),
            ("n.fontes = 40; n.cheio = true; n.cheio_em = 40; n.erro = 'O Google recusou.'; S.nbLista = [{ id: 'n1', nome: 'Casa' }, { id: 'n2', nome: 'Obra' }];", ["cheio com 40 fontes", "O Google recusou.", "Obra"]),
            (f"n.ultimos = [{{ titulo: 'Dezembro', estado: 'enviado', origem: 'resumo', em: {today} }}, {{ titulo: 'Receita', estado: 'erro', motivo: 'O Google não respondeu.', origem: 'conversa:ana', em: {today} }}, {{ titulo: 'Bloco', estado: 'novo_estado', origem: 'memoria/bloco', em: 'sem data' }}, {{ titulo: 'Outra', estado: 'erro', em: {today} }}];",
             ["Últimos envios (4)"]),
        ], before)
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('.nb-last li')].map(l => l.textContent.replace(/\\s+/g, ' ').replace(/hoje \\d\\d:\\d\\d/, 'agora').trim())"),
                         ["DezembroEnviado Resumo do mês · agora", "ReceitaNão enviado Conversa · agoraO Google não respondeu.", "Bloco MemorIA ·", "OutraNão enviado · agora"])
        for sources, hue in ((10, "ok"), (36, "notice"), (46, "error")):
            self.drawing(before + f"n.fontes = {sources};")
            self.assertEqual(self.pg.evaluate("document.querySelector('#notebook .yt-quota').className"), "yt-quota " + hue, sources)
        self.drawing("S.nbAberto = S.nbLista = null; S.nbNegou = false;")

    def test_a_conta_do_google_e_a_do_outlook(self):
        before = INTEGRA + CALENDARS + "e.google.conta = { conectado: true, cliente: '••••.com', email: 'an…@exemplo.com' }; "
        self.table("#google", [
            ("", ["Google Agenda", "Conectado · an…@exemplo.com", "Procurando…", "Sair da conta"], ["Quais agendas"]),
            ("e.google.conta = { conectado: false };", ["ID do cliente"], ["Conectado"]),
            ("e.google.conta = { conectado: false }; e.google.ligado = true;", ["Falta entrar com o Google"]),
            ("e.agendas.google_agenda.falta = true;", ["Falta permitir o Google Agenda"]),
            ("e.agendas.google_agenda.falta = true; e.agendas.google_tarefas = { on: true, falta: true, itens: [] };", ["Falta permitir o Google Agenda e o Google Tasks", "Falta permitir o Google Tasks"]),
            ("e.agendas.google_agenda.erro = 'Ative a agenda.'; e.agendas.google_agenda.link = ['Ativar', 'https://exemplo.com/ativar'];", ["Ative a agenda. Ativar"], ["Procurando…"]),
            ("e.agendas.google_agenda.erro = 'O Google não respondeu.';", ["O Google não respondeu."]),
            ("e.agendas.google_agenda.itens = [{ id: 'a', nome: 'Família', sim: true, grava: true, erro: 'Saiu da conta.' }, { id: 'b', nome: 'Feriados', sim: false }];", ["Família: Saiu da conta.", "Quais agendas", "As que têm o olho são só para ver."]),
            ("e.agendas.google_agenda.itens = [{ id: 'a', nome: 'Família', sim: true, grava: true }];", ["Quais agendas"], ["só para ver"]),
            ("e.agendas.google_tarefas = { on: true, itens: [{ id: 'a', nome: 'Compras', sim: true, grava: true }] };", ["Quais listas", "O Google guarda só o dia do prazo, sem a hora."]),
            ("e.agendas.disponivel = false; delete e.google.ligado;", ["Listas em planilhas"], ["Google Agenda"]),
        ], before)
        self.table("#outlook", [
            ("e.outlook = { conectado: true, email: '' };", ["Conectado", "Sair da conta", "Atualizar agora"], ["Conectado ·"]),
            ("e.outlook = { conectado: true, email: 'an…@exemplo.com' };", ["Conectado · an…@exemplo.com"]),
            ("e.outlook = { conectado: true, email: 'x' }; e.agendas.outlook.falta = true;", ["Registros de aplicativo"], ["Conectado"]),
            ("e.agendas.outlook.on = false;", ["Agenda do Outlook"], ["Registros de aplicativo", "Conectado"]),
            ("e.agendas.disponivel = false;", None),
        ], before)

    def test_os_emails_do_governo(self):
        # nos Gráficos, com a IA desligada: cada e-mail com o que ele diz e os botões
        def gov(asks="null", **x):
            return self.drawing(APPS + f"e.ia_on = false; S.tela = 'agora'; S.agEm = Date.now(); S.ag = {{ apps: [], em_dia: [], paginas: [] }}; S.casaG = []; S.govPede = {asks}; e.emails = {{ on: true, itens: [{{ id: 'g1', titulo: 'IPVA', de: 'fazenda.exemplo.gov.br', dia: '2026-12-20', botoes: ['contas'], feito: [], ...x }}] }};", "#gov-emails", x)
        self.assertIn("Vence logo. R$ 830,00, vence em 15/01/2027.", gov(resumo="Vence logo.", valor=830, vencimento="2027-01-15"))
        self.assertIn("Até 31/01/2027.", gov(vencimento="2027-01-31"))
        self.assertIn("R$ 90,00.", gov(valor=90))
        self.assertIn("28/12/2026, às 09:30. Posto do bairro", gov(data="2026-12-28", hora="09:30", local="Posto do bairro", botoes=["agenda"]))
        self.assertIn("28/12/2026, sem a hora", gov(data="2026-12-28", botoes=["agenda"]))
        self.assertIn("Nas contas Dispensar", gov(feito=["contas"]))
        questions = [("contas", True, {"valor": 830, "vencimento": "2027-01-15"}, "Pôr IPVA nas contas do GerencIA: R$ 830,00, vence em 15/01/2027?"), ("contas", True, {"valor": 830}, "R$ 830,00, com a data de hoje?"),
                     ("contas", False, {}, "Tirar IPVA das contas do GerencIA?"), ("calendario", False, {}, "Tirar IPVA do calendário do CronologIA?"), ("calendario", True, {"vencimento": "2027-01-15"}, "Pôr IPVA no calendário do CronologIA, em 15/01/2027?"),
                     ("agenda", True, {"data": "2026-12-28", "hora": "09:30"}, "Pôr IPVA na agenda do CronologIA, em 28/12/2026, às 09:30?"), ("agenda", False, {}, "Tirar IPVA da agenda do CronologIA?")]
        for where, by, x, sentence in questions:
            self.assertIn(sentence, gov(f"{{ id: 'g1', onde: '{where}', por: {str(by).lower()} }}", **x))
        self.assertIn("Pondo…", gov("{ id: 'g1', onde: 'contas', por: true, indo: true }"))
        self.assertIn("Tirando…", gov("{ id: 'g1', onde: 'contas', por: false, indo: true }"))
        self.assertIsNone(self.drawing("S.govPede = null; e.ia_on = false; e.emails = { on: true, itens: [] }; S.tela = 'agora';", "#gov-emails"))

    def test_o_aprovar_no_celular(self):
        G = "S.avisoPessoas = { pessoas: [{ id: 'p.ana', nome: 'Ana', eu: true, celular: true, cor: 'verde' }, { id: 'p.beto', nome: 'Beto', celular: false }, { id: 'p.caio', nome: 'Caio', sem_login: true }] }; "
        before = OPTIONS + "e.mcp.ligado = true; e.casa.ligado = true; e.aprovar = { ligado: true, para: [] }; S.avisoPessoas = undefined; "
        self.table("#aprovar", [
            ("", ["Procurando as pessoas da casa…"]),
            ("S.avisoPessoas = null;", ["Não consegui ver as pessoas da casa."]),
            ("S.avisoPessoas = { erro: 'O Home Assistant não respondeu.' };", ["O Home Assistant não respondeu."]),
            (G, ["Quem conectou a IA", "Ana", "Beto sem celular", "Caio sem login"], ["Sem celular para", "Quem aprovava saiu"]),
            (G + "delete e.mcp.conexoes; delete e.aprovar.para;", ["Quem conectou a IA"], ["Sem login para"]),
            (G + "e.mcp.conexoes = [{ pessoa: 'Beto', nome: 'Claude' }, { pessoa: 'Caio', nome: 'Gemini' }, { pessoa: 'Ana', so_ver: true }];", ["Sem login para Caio", "Sem celular para Beto"]),
            (G + "e.aprovar.para = ['p.saiu'];", ["Quem aprovava saiu do Home Assistant. Escolha outra pessoa."]),
            (G + "S.avisoPessoas.pessoas[0].eu = false;", ["Sua conta não está ligada a uma pessoa no Home Assistant"]),
            (G + "S.avisoPessoas.pessoas[0].celular = false;", ["Testar no meu celular"]),
            (G + "e.aprovar = undefined;", ["Aprovar no celular"], ["Quem aprova"]),
            ("e.casa.ligado = false;", None),
        ], before)
        self.drawing("S.avisoPessoas = null;")

    def test_os_avisos(self):
        before = OPTIONS + "e.central = {}; S.avisoPessoas = { pessoas: [{ id: 'p.ana', nome: 'Ana', eu: true, celular: true }] }; S.chegPedido = S.despPedido = S.saiuPedido = true; S.cheg = null; S.desp = null; S.despOutro = false; "
        self.table("#avisos", [
            ("", ["Módulo parado", "avisa no sino do Home Assistant.", "Chegou em casa", "Despertador de amanhã"], ["Modelo novo de IA"]),
            (self.without_home(), ["avisa quem administra o site.", "Chegou em casa"], ["Correção urgente", "Saiu e esqueceu ligado"]),
            (self.without_home() + "e.avisos.saiu.on = e.avisos.urgente = true;", ["Chegou em casa"], ["O que conta"]),
            ("e.central = { claude: { chave: 'x' } }; e.avisos.modelo = true;", ["Quando sai um modelo do Claude, ou 30 dias antes de o escolhido sair do ar, avisa"]),
            ("e.central = { claude: { chave: 'x' }, gemini: { chave: 'x' }, chatgpt: { chave: 'x' } };", ["Quando sai um modelo do Claude, do Gemini ou do ChatGPT, ou 30 dias antes de o escolhido sair do ar, avisa"]),
            ("e.avisos.chegada.on = true;", ["Abrindo…"]),
            ("e.avisos.chegada.on = true; S.cheg = { on: true, lista: [], pessoas: [], lugares: [] };", ["Nenhuma chegada.", "Nova chegada"], ["Testar no meu celular"]),
            ("e.avisos.chegada.on = true; S.cheg = { on: true, lista: [{ id: 'c1', nome: 'Beto', onde: 'Escola', quando: 'seg a sex, até 12:40', recebe: ['Ana'], agora: { tem: false, texto: 'Sem localização' } }], pessoas: [], lugares: [] };",
             ["Avisa Ana", "Sem localização", "Beto: o CorrerIA não vê a localização.", "Testar no meu celular"]),
            ("e.avisos.desp = { on: true, hora: '21:00', folga: 45, para: ['p.ana'] }; S.desp = { sem: ['p.ana'] };", ["Quanto antes do compromisso", "Salvar", "Ana: o CorrerIA não vê o despertador."]),
            ("e.avisos.desp = { on: true, hora: '21:00', folga: 60, para: [] }; S.avisoPessoas = null;", ["1 hora e meia"], ["o CorrerIA não vê"]),
            ("e.apps = [];", ["Chegou em casa"], ["Módulo parado", "Despertador"]),
        ], before)
        self.drawing("S.cheg = S.desp = S.avisoPessoas = null;")

    def test_a_tela_cheia_o_youtube_e_as_rondas(self):
        self.table("#tela-cheia", [
            ("e.painel = '';", None),
            ("e.cheia = false;", ["Usar a Tela cheia"], ["Recolher a Conversa sozinha"]),
            ("e.painel_cabecalho = true; delete e.youtube; delete e.visita;", ["Recolher a Conversa sozinha", "YouTube"], ["Chrome virtual", "Visita em casa"]),
            ("e.painel_cabecalho = true; e.youtube.ligado = true; e.chrome = { disponivel: true, ligado: true }; e.visita = { pode: true, ligada: true };", ["Chrome virtual", "Visita em casa"]),
            ("e.painel_cabecalho = true; e.youtube.ligado = true; delete e.chrome;", ["YouTube"], ["Chrome virtual"]),
        ], OPTIONS + "e.painel = '/app/cronologia?painel=1'; e.cheia = true; ")
        yt = INTEGRA + "e.painel = '/app/cronologia?painel=1'; e.cheia = true; e.painel_cabecalho = true; e.youtube = { ligado: true, chave: '••••1234', cota: { limite: 100 } }; "
        self.table("#youtube", [
            ("", ["Chave ••••1234 · funcionando", "0 de 100 buscas", "Restam 100", "Como criar outra chave", "Apagar"]),
            ("e.youtube.cota.usadas = 99; S.ytComoAberto = true;", ["99 de 100 buscas", "Resta 1"]),
            ("e.youtube.cota.usadas = 100;", ["Acabou"]),
            ("delete e.youtube.cota;", ["funcionando"], ["Usado hoje"]),
            ("e.youtube.chave = '';", ["Sem a chave, cole o link do vídeo."], ["funcionando", "Apagar"]),
        ], yt)
        self.drawing("S.ytComoAberto = false;")
        round_ = OPTIONS + "e.rondas = { ligado: true, escolha: true, celular: true, hora: '09:00', para: [] }; S.rondaUltAberta = true; S.editor = null; S.editorPedido = true; S.avisoPessoas = null; "
        self.table("#rondas", [
            ("", ["Ligue o prazo de cada ronda em Mais › Rondas.", "Nenhuma ronda."]),
            ("e.rondas.prazos = { casa: 7 }; S.rondas = [{ id: 'casa', nome: 'Ronda da casa' }]; e.rondas.historico = [{ ronda: 'casa', em: '2026-12-27T10:05:00', pessoa: 'Ana' }, { ronda: 'saiu', em: 'sem data' }, { ronda: 'casa', onde: 'Sala', em: '2026-12-26T09:00:00' }];",
             ["Últimas rondas (3)", "Ronda da casa 27/12/2026 10:05 · Ana", "saiu", "Sala 26/12/2026 09:00"], ["O prazo de cada ronda", "Nenhuma ronda"]),
            ("e.rondas.ligado = false;", ["Usar as Rondas"], ["Modo avançado"]),
            ("e.apps = [];", None),
        ], round_)
        self.drawing("S.rondaUltAberta = false; S.rondas = null;")
        self.table("#app", [
            ("S.rondas = null;", ["Rondas"], ["Nenhuma ronda disponível"]),
            ("S.rondas = [];", ["Nenhuma ronda disponível."]),
            ("S.rondas = [{ id: 'r1', nome: 'Ronda da garagem', sem_onde: true, etapas: [{ grupo: 'Carro' }] }, { id: 'r2', nome: 'Ronda do jardim', resumo: 'As plantas e a água.', etapas: [{ grupo: 'Plantas', titulo: 'Rega' }, { grupo: 'Plantas', titulo: 'Poda' }], livre: true }]; e.rondas.prazos = { r1: 40 };",
             ["Ronda da garagem Carro · 1 pergunta", "Lembrar desta ronda", "Salvar", "As plantas e a água. Plantas · 2 perguntas"]),
        ], APPS + "S.tela = 'rondas'; e.rondas = { ligado: true, escolha: true }; ")

    def test_os_quadros_e_o_que_cada_um_mostra(self):
        def sub(js, l="{ id: 'q1', nome: 'Um', pronta: 'fotos', sensores: [] }"):
            self.drawing(APPS + f"S.tela = 'quadros'; e.painel = '/painel'; e.cheia = true; e.quadro = {{ disponivel: true, ligado: true, usar: true, listas: [{{ ligada: true, ...{l} }}], modelos: [], tempos: [60], trocas: {{}} }}; {js}")
            return self.pg.evaluate("document.querySelector('.board-list .board-opener > span:last-of-type').textContent")
        photos = "e.quadro.fotos = "
        self.assertEqual(sub(""), "Copiando as fotos do álbum.")
        self.assertEqual(sub(photos + "{ copiando: true, n: 3, total: 9 };"), "Copiando as fotos do álbum: 3 de 9.")
        self.assertEqual(sub(photos + "{ erro: 'O álbum saiu do ar.' };"), "O álbum saiu do ar.")
        self.assertEqual(sub(photos + "{ erro: 'O álbum saiu do ar.', n: 1 };"), "O álbum saiu do ar. A foto guardada continua na Tela cheia.")
        self.assertEqual(sub(photos + "{ erro: 'O álbum saiu do ar.', n: 7 };"), "O álbum saiu do ar. As 7 fotos guardadas continuam na Tela cheia.")
        self.assertEqual(sub(photos + "{ erro: 'O álbum saiu do ar.', parou: true };"), "O álbum saiu do ar. Se o Google Fotos não voltar, use a Pasta da casa.")
        for folder, said in (("n: 0", "Nenhuma foto na pasta."), ("n: 1", "1 foto na pasta."), ("n: 1200, fora: { formato: 1, tamanho: 2, estragadas: 1 }",
                             "1.200 fotos na pasta. 1 foto em HEIC ou outro formato ficou de fora: salve em JPEG. 2 fotos grandes demais ficaram de fora. 1 arquivo não abriu.")):
            self.assertEqual(sub(photos + "{ origem: 'pasta', " + folder + " };"), said)
        self.assertEqual(sub(photos + "{ n: 1 };"), "1 foto do álbum.")
        self.assertEqual(sub(photos + "{ n: 7 };"), "7 fotos do álbum, em ordem aleatória.")
        self.assertEqual(sub("", "{ id: 'q1', nome: 'Um', sensores: [{ id: 's.a' }] }"), "1 sensor.")
        self.assertEqual(sub("", "{ id: 'q1', nome: 'Um', pronta: 'energia', sensores: [] }"), "Automático: a Energia do Home Assistant.")
        self.assertEqual(sub("", "{ id: 'q1', nome: 'Um', pronta: 'tempo', sensores: [] }"), "A previsão dos próximos dias.")
        self.assertEqual(sub("e.quadro.placar_off = true;", "{ id: 'q1', nome: 'Um', pronta: 'placar', sensores: [] }"), "Desligado no CronologIA.")
        self.assertEqual(sub("e.quadro.modelos = [{ tipo: 'contas', sub: 'O que vence.', disponivel: false, porque: 'Ligue o GerencIA.' }];", "{ id: 'q1', nome: 'Um', pronta: 'contas', sensores: [] }"), "Ligue o GerencIA.")


if __name__ == "__main__":
    unittest.main()
