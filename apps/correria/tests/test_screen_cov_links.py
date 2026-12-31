"""O que a casa liga nas Configurações › Integrações, em cada estado: o Uso da IA, as caixas de som, a voz, o Mandar do celular, a Alexa, os
MCPs de fora, o Programar e as Encomendas; e a leitura que falha, com o Tentar de novo no lugar. Dados inventados."""
import unittest

from tests.screen_states import Drawings, Screens

APPS = "e.apps = ['gerencia', 'economia', 'resolvia'].map(a => ({ app: a, nome: a, ferramentas: true })); "
INTEGRA = APPS + "S.tela = 'opcoes'; "


class InEachState(Drawings):
    def usage(self, kinds, by, **k):
        """As linhas do Custo do mês: [nome, o resto]."""
        self.drawing(INTEGRA + "e.uso_ia = { hoje: {}, semana: {}, mes: {}, dias: [{ dia: '2026-12-28', chamadas: 1 }], ultimas: [] }; S.usoPor = x.por; e.custo_ia = { hoje: 1, semana: 1, mes: 1, ...x };", "#uso", {"tipos": kinds, "por": by, **k})
        return self.pg.evaluate("[...document.querySelectorAll('.usage-cost li b')].map(b => b.textContent)")

    def test_cada_gasto_da_ia_diz_o_app_e_o_que_foi(self):
        names = {"conversa": "CorrerIA: Conversa por chat", "conversa:claude": "CorrerIA: Conversa por chat (Claude API)", "fala:memoria:gemini:escrever a gravação": "MemorIA: escrever a gravação (Gemini API)",
                 "fala:correria:gemini": "CorrerIA: Passar a fala para texto (Gemini API)", "fala:resolvia": "ResolvIA: passar a fala para texto (Gemini API)", "sentido:economia": "EconomIA: reconhecer o mesmo produto nas lojas e ofertas",
                 "sentido:memoria": "MemorIA: comparar textos pelo sentido", "busca:inventario:claude": "InventarIA: pesquisa na internet (Claude API)", "busca:inventario": "InventarIA: pesquisa na internet",
                 "direta:gerencia:claude:ler holerite": "GerencIA: Ler holerite (Claude API)", "direta:novoapp": "novoapp: pedidos antigos sem descrição (Claude API)", "sem jeito": "sem jeito"}
        for kind, name in names.items():
            self.assertEqual(self.usage([{"tipo": kind, "usd": 1}], "linha"), [name.replace(" (Gemini API)", " (Gemini)").replace(" (Claude API)", " (Claude)") if kind.split(":")[0] in ("fala", "busca", "direta") and kind != "fala:correria:gemini" else name])
        self.assertEqual(self.usage([{"tipo": "direta:novoapp", "usd": 1}, {"tipo": "conversa", "usd": 2}], "app"), ["CorrerIA", "novoapp"])
        self.assertEqual(self.usage([{"tipo": "direta:novoapp", "usd": 1}, {"tipo": "sem jeito", "usd": 2}, {"tipo": "direta:gerencia:claude:ler holerite", "usd": 3}], "tipo"), ["Ler holerite", "sem jeito", "Pedidos antigos sem descrição (novoapp)"])
        self.assertEqual(self.usage([{"tipo": "sentido:economia", "usd": 1}, {"tipo": "conversa", "usd": 2}, {"tipo": "whatsapp", "usd": 3, "ia": "chatgpt"}], "ia"), ["ChatGPT API", "Pedidos antigos, sem o nome da IA", "Gemini API"])
        self.assertEqual(self.usage([{"tipo": "conversa", "usd": 1}], "um_que_nao_existe"), ["CorrerIA: Conversa por chat"])

    def test_o_custo_e_os_tokens(self):
        t = [{"tipo": "conversa:claude", "usd": 0.001, "entrada": 900, "cache_lida": 50, "saida": 50, "chamadas": 1, "buscas": 1}, {"tipo": "pesquisa", "usd": 0, "chamadas": 2, "buscas": 3}]
        self.usage(t, "linha", mes=0.001, sem_preco=["Modelo A"])
        read_data = self.redraw("#uso")
        for x in ("Custo do mês do Claude API", "menos de 1 centavo", "1 mil tokens · 1 pedido · 1 busca", "0 tokens · 2 pedidos · 3 buscas", "Sem preço na tabela: Modelo A. O custo dele não está somado."):
            self.assertIn(x, read_data)
        self.usage(t, "linha", sem_preco=["Modelo A", "Modelo B"])
        self.assertIn("Sem preço na tabela: Modelo A e Modelo B. O custo deles não está somado.", self.redraw("#uso"))

    def redraw(self, sel):
        return self.pg.evaluate("s => document.querySelector(s).innerText.replace(/\\u2060/g, '').replace(/\\s+/g, ' ').replace(/ ([.,:;!?])/g, '$1')", sel)

    def test_as_caixas_de_som(self):
        before = INTEGRA + "S.caixasPedidas = true; e.caixas = { on: true, onde: ['c1'], que: ['remedio', 'ronda_atrasada'], sino: false, de: '22:00', ate: '07:00' }; const C1 = { id: 'c1', nome: 'Echo da sala', sino: true }; S.caixas = { caixas: [C1], pode: ['remedio', 'ronda', 'ronda_atrasada'] }; "
        self.table("#caixas", [
            ("S.caixas = null;", ["Procurando as caixas da casa…"]),
            ("S.caixas = { caixas: [], pode: [] };", ["Nenhuma caixa no Home Assistant."], ["Testar"]),
            ("", ["Echo da sala", "Sininho antes", "O nome do remédio nunca é dito.", "o horário do aviso das Rondas", "Testar na caixa"], ["Sem resposta agora", "saiu do Home Assistant"]),
            ("C1.fora = true; e.caixas.onde.push('c9');", ["Sem resposta agora: Echo da sala.", "Uma caixa escolhida saiu do Home Assistant."]),
            ("e.caixas.onde = [];", ["Escolha onde falar.", "Testar na caixa"], ["Como a Alexa avisa"]),
            ("S.caixas.pode = [];", ["Falta o que falar: ligue as Rondas ou o CronologIA."], ["nunca é dito"]),
            ("e.caixas.de = '21:00';", ["De", "Até", "Salvar"]),
            ("e.caixas.de = e.caixas.ate = '';", ["Nenhum"], ["Salvar"]),
            ("S.caixas.caixas.push({ id: 'c2', nome: 'Echo do quarto' }); e.caixas.onde.push('c2');", ["Testar nas caixas"]),
            (self.without_home(), None),
        ], before)

    def test_a_voz_do_home_assistant(self):
        before = INTEGRA + "const V = e.voz = { ...e.voz, ligado: true }; "
        self.table("#voz", [
            ("V.disponivel = false;", ["Só dentro do Home Assistant."], ["Como configurar"]),
            ("V.versao_velha = '2025.1.0';", ["Precisa do Home Assistant 2026.12 ou mais novo. O seu é o 2025.1.0."]),
            ("V.erro = 'O Home Assistant recusou.';", ["O Home Assistant recusou."]),
            ("", ["Falta confirmar no Home Assistant", "confirme o CorrerIA, no alto da tela", "Nenhum módulo ligado."]),
            ("V.ligada = true;", ["Falta escolher na IA da voz"], ["no alto da tela"]),
            ("V.caiu = true;", ["Sem ligação · Confira se o CorrerIA continua"]),
            ("V.pergunta = new Date().toISOString(); V.muda = true; V.apps = [{ id: 'economia', nome: 'EconomIA' }, { id: 'gerencia', nome: 'GerencIA', fora: true }]; e.registro_mcp = [{ quem: 'Voz do Home Assistant', em: V.pergunta, texto: 'Leite na lista', app: 'EconomIA' }, { quem: 'Voz do Home Assistant (sala)', em: V.pergunta, texto: 'Luz acesa' }, { quem: 'Claude', em: V.pergunta, texto: 'Outra' }];",
             ["Ligado · Última pergunta", "Por voz, nada é apagado.", "A caixa responde a quem perguntar", "Mudou por voz (2)"], ["Como configurar"]),
            (self.without_home() + "window.parent.correriaSite = window.parent.correriaSite;", ["Perguntar aos módulos por voz"]),
        ], before)
        self.drawing(before + "S.leuAberto = { 'voz-mudou': true }; V.pergunta = 'x'; e.registro_mcp = [{ quem: 'Voz do Home Assistant', em: new Date().toISOString(), texto: 'Leite na lista', app: 'EconomIA' }, { quem: 'Voz do Home Assistant (sala)', em: new Date().toISOString(), texto: 'Luz acesa' }];")
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('.was-read[data-v=voz-mudou] .t')].map(x => x.textContent)"), ["Leite na lista · EconomIA", "Luz acesa"])
        self.drawing("delete S.leuAberto;")

    def test_o_mandar_do_celular(self):
        before = INTEGRA + "e.celular = { on: true, onde: [{ id: 'compras', nome: 'Lista de compras' }], bloco: '' }; S.celPedidos = true; S.celBlocos = null; "
        self.table("#celular", [
            ("e.celular.onde = [];", ["Nenhum módulo ligado para guardar."]),
            ("", ["No aviso «Onde guardar?», toque no lugar."], ["Bloco do MemorIA"]),
            ("e.celular.onde.push({ id: 'memoria', nome: 'MemorIA' });", ["Bloco do MemorIA", "Abrindo…"]),
            ("e.celular.onde.push({ id: 'memoria', nome: 'MemorIA' }); S.celBlocos = [{ id: 'b0', nome: 'Do celular' }, { id: 'b1', nome: 'Receitas' }]; e.celular.bloco = 'b1';", ["Do celular", "Receitas"], ["Abrindo…"]),
            (self.without_home(), ["no celular com o aplicativo CorrerIA."], ["Home Assistant"]),
        ], before)
        screen = "S.tela = 'celular'; S.cel = { itens: [{ id: 'i1', nome: 'Bolo de cenoura', em: new Date().toISOString(), site: 'exemplo.com', url: 'https://exemplo.com/bolo', texto: 'Uma receita da Ana' }], onde: [], janelas: [] }; "
        self.table("#app", [
            ("S.cel = null;", ["Do celular", "Abrindo…"]),
            ("S.cel.itens = [];", ["Nada para guardar."]),
            ("", ["Bolo de cenoura", "exemplo.com", "Guardar", "O que não for guardado sai daqui em 7 dias."]),
        ], screen)
        self.table("#window", [
            ("S.celG = { id: 'saiu' };", ["Isso já foi guardado ou saiu da lista."]),
            ("", ["Onde guardar?", "Uma receita da Ana", "exemplo.com", "Nenhum módulo ligado para guardar."]),
            ("S.form['cel-nome'] = 'Bolo'; S.cel.itens[0].url = ''; S.cel.itens[0].texto = 'Bolo de cenoura'; S.cel.onde = [{ id: 'compras', nome: 'Lista de compras' }]; S.cel.janelas = [{ v: 'cronologia:compromisso', app: 'cronologia', nome: 'Compromisso' }, { v: 'resolvia:tarefa', app: 'resolvia', nome: 'Tarefa' }];",
             ["Lista de compras", "Compromisso", "Tarefa"], ["Uma receita", "Nenhum módulo"]),
            ("S.cel.onde = [{ id: 'compras', nome: 'Lista de compras' }]; S.celG.indo = 'compras';", ["Guardando…"]),
        ], screen + "S.janela = 'cel-guardar'; S.celG = { id: 'i1' }; ")
        self.drawing("S.cel = null; S.celG = null;")

    def test_a_alexa(self):
        before = INTEGRA + "S.alexaUrl = ''; S.alexaListasPedidas = true; S.alexaListas = null; e.alexa = { ligada: true, conta: 'Ana', listas: {}, tarefas: 'l1', compras: true }; "
        self.table("#alexa", [
            ("e.alexa = { ligada: false };", ["Entrar na Amazon"], ["Endereço da página final"]),
            ("e.alexa = { ligada: false, erro: 'O login venceu.' };", ["O login venceu."]),
            ("e.alexa = { ligada: false }; S.alexaUrl = 'https://www.amazon.com/exemplo'; S.alexaIndo = true;", ["abra a página da Amazon", "Ligando…"]),
            ("", ["Na conta de Ana.", "Igualar a lista de compras", "Igualar a lista de tarefas com", "Abrindo…", "As listas do ResolvIA."]),
            ("e.alexa.conta = ''; e.alexa.listas = { tarefas: 'A lista saiu do ResolvIA.' }; S.alexaListas = [{ id: 'l1', nome: 'Casa' }]; e.apps = e.apps.filter(a => a.app !== 'economia');", ["Mande recado e áudio em Mais › Alexa", "Nenhuma", "Casa", "A lista saiu do ResolvIA."], ["Na conta de", "lista de compras"]),
            ("e.apps = [];", ["Sair da conta"], ["lista de tarefas"]),
        ], before)
        self.drawing("S.alexaIndo = false; S.alexaUrl = '';")
        screen = """S.tela = 'alexa'; e.alexa = { ligada: true }; S.alFala = ''; localStorage.setItem('correria-alexa', '["e1","saiu"]'); S.alOnde = null;
            S.alexa = { audio: true, avisos: [], aparelhos: [{ id: 'e1', nome: 'Sala', online: false }, { id: 'g1', nome: 'Casa toda', tipo: 'grupo', online: true }] }; """
        self.table("#app", [
            ("S.alexa = null;", ["Abrindo…"]),
            ("S.alexa.aparelhos = [];", ["Nenhuma Alexa nesta conta da Amazon."]),
            ("", ["Sem internet agora: Sala.", "Gravar", "Enviar", "Nenhum alarme."], ["Para gravar"]),
            ("localStorage.setItem('correria-alexa', '{}'); S.alexa.audio = false;", ["Para gravar, escreva o Endereço da casa na internet"], ["Sem internet agora"]),
            ("localStorage.setItem('correria-alexa', 'não é uma lista');", ["Sala", "Casa toda"], ["Sem internet agora"]),
            ("S.alFala = 'ouvindo';", ["Gravando. Fale até 2 minutos.", "Enviar gravação", "Cancelar"]),
            ("S.alFala = 'mandando';", ["Enviando…"]),
            ("S.alexa.avisos = [{ id: 'a1', tipo: 'alarme', quando_txt: '07:00', nome: 'Escola', onde: 'Sala', ligado: true }, { id: 'a2', tipo: 'timer', onde: 'Cozinha', ligado: false }];", ["07:00 Alarme Escola · Sala", "Timer Timer · Cozinha · desligado"], ["Nenhum alarme"]),
        ], screen)
        self.assertEqual(self.pg.evaluate("document.querySelectorAll('[data-a=alexa-apagar]').length"), 1, "o timer não se apaga por aqui")
        self.drawing(screen + "S.alSino = true;")
        self.assertEqual(self.pg.get_attribute('[data-a="alexa-sino"]', "aria-checked"), "true")
        self.drawing("S.alexa = null; S.alSino = false; localStorage.removeItem('correria-alexa'); S.alOnde = null;")

    def test_os_mcps_de_fora(self):
        F = "const F = (nome, muda, sempre) => ({ nome, titulo: nome, muda, sempre }); "
        before = INTEGRA + F + "S.aba = 'mcp'; S.mcpsPedidos = true; S.mcps = []; "
        self.table("#mcps", [
            ("S.mcps = null;", ["Abrindo…"], ["Novo MCP"]),
            ("", ["Nenhum MCP.", "Novo MCP", "como o do Home Assistant"]),
            (self.without_home(), ["de outro serviço que tenha um MCP."], ["Home Assistant"]),
            ("S.mcps = [{ id: 'm1', nome: 'Casa', lendo: true, fora: [], ferramentas: [] }, { id: 'm2', nome: 'Notas', fora: ['b'], ferramentas: [F('a'), F('b')] }, { id: 'm3', nome: 'Fotos', todos: true, fora: [], ferramentas: [F('a'), F('b')] }, { id: 'm4', nome: 'Mapas', erro: 'O MCP não respondeu.', fora: [], ferramentas: [] }];",
             ["Lendo as ferramentas…", "1 ferramenta · só quem administra usa", "2 ferramentas · a casa toda usa", "O MCP não respondeu."]),
        ], before)
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('[data-a=mc-ler]')].map(b => b.dataset.v)"), ["m4"], "o Tentar de novo só no que falhou")

    def test_o_programar_no_computador(self):
        prog = """S.progPedido = true; S.pgOutro = false; S.pgNovo = null; const agora = Date.now() / 1000, ped = p => ({ id: 'p1', estado: 'pronto', programa: 'claude', projeto_nome: 'Site', pedido: 'Arruma o total', inicio: agora - 5000, fim: agora - 100, passos: [], enviar: [], ...p });
            const dia = (d, h) => { const x = new Date(); x.setDate(x.getDate() + d); x.setHours(h, 30, 0, 0); return x.getTime() / 1000; };
            const M = { id: 'm1', nome: 'Computador da Ana', ligado: true, projetos: [{ id: 'j1', nome: 'Site' }], programas: { claude: { tem: true, logado: true, limites: { '5h': { resta: 5, volta: agora - 60 }, semana: { resta: 25, volta: dia(3, 9) } } }, agy: { tem: true, logado: true, limites: {} }, codex: { tem: true, logado: false } } };
            const P = S.prog = { maquinas: [M], fora: [], ia: 'auto', pedidos: [], https: true, endereco: '', porta: 8098 }; e.prog = { tem: true }; """
        self.table("#app", [
            ("S.prog = null;", ["Abrindo…"]),
            ("P.maquinas = [];", ["Nenhum computador."]),
            ("", ["5 horas resta 5%", "Semana resta 25% volta", "O limite aparece depois do primeiro pedido.", "Sem conta. No computador, abra o terminal e rode codex login", "Com mais limite"], ["volta às", "Pedidos"]),
            ("M.programas.claude = { tem: true, logado: true, limites: {}, unread: true };", ["Não consegui ler o limite. Atualize o Claude Code neste computador. Os pedidos continuam funcionando."], ["5 horas"]),
            ("M.programas.claude.limites = { '5h': { resta: 80, volta: dia(1, 8) } }; delete M.programas.agy; M.velho = true;", ["resta 80% volta amanhã, 08:30", "Lendo…", "O ajudante deste computador é de outra versão."], ["Quem faz"]),
            ("M.programas.claude.limites = { semana: { resta: 80, volta: agora + 1 } };", ["volta"]),
            ("M.programas.claude.logado = false; M.programas.agy = { tem: false }; P.ia = 'codex';", ["Não instalado neste computador.", "Nenhum programa pronto neste computador."]),
            ("P.fora = ['j1'];", ["Nenhum projeto liberado."], ["Novo pedido"]),
            ("M.ligado = false;", ["Desligado. Ligue o computador para mandar um pedido."], ["Novo pedido", "Nenhum projeto"]),
            ("P.maquinas.push({ ...M, id: 'm2', nome: 'O de Beto', projetos: [{ id: 'j2', nome: 'Loja' }] }); S.pgNovo = { projeto: 'j2', programa: 'claude' };", ["Site (Computador da Ana)", "Loja (O de Beto)"]),
            ("P.pedidos = [ped({ texto: 'Pronto, *3 testes* passaram.', erro: 'Um teste ficou de fora.', tem_dif: true, inicio: agora - 200 }), ped({ id: 'p2', inicio: agora - 7300, fim: agora - 100, enviar: [{ repo: 'site', n: 1 }] }), ped({ id: 'p3', inicio: agora - 110, enviar: [{ repo: 'site', n: 2 }, { repo: 'loja', n: 1 }] })];",
             ["Pronto Claude Code · Site · 2 min", "Pronto, 3 testes passaram.", "Um teste ficou de fora.", "Ver o que mudou", "2 h 0 min", "1 mudança gravada em site.", "3 mudanças gravadas em site e loja.", "menos de 1 min"], ["Parar"]),
            ("P.pedidos = [ped({ estado: 'fazendo', fim: 0, passos: [{ t: 'passo', texto: 'Lendo o carrinho' }, { t: 'fala', texto: 'Achei o erro.' }] }), ped({ id: 'p2', estado: 'fazendo', parando: true, fim: 0 }), ped({ id: 'p3', estado: 'pede', fim: 0, pede: { sim: null, motivo: 'apagar um arquivo', comando: 'rm velho.txt', k: 'x' } }), ped({ id: 'p4', estado: 'pede', pede: { sim: true } })];",
             ["Lendo o carrinho", "Achei o erro.", "Parando…", "Posso apagar um arquivo?", "Esperando você"]),
        ], prog + "S.tela = 'programar'; ")
        self.table("#programar", [
            ("S.prog = null;", ["Abrindo…"]),
            ("", ["Computador da Ana Ligado", "Projetos liberados", "IA de início", "Novo computador"], ["baixe o ajudante"]),
            ("M.ligado = false; M.velho = true; M.projetos = []; S.pgOutro = true;", ["Desligado · baixe o ajudante de novo", "Baixar o ajudante"], ["Projetos liberados"]),
        ], prog + INTEGRA)
        for js, is_valid in (("P.https = false;", "http://127.0.0.1:8098"), ("", ""), ("P.endereco = 'https://casa.exemplo.com';", "https://casa.exemplo.com")):
            self.drawing(prog + INTEGRA + "P.maquinas = []; " + js)
            self.assertEqual(self.pg.input_value("#program-end"), is_valid)
        # no fim da Conversa: só o que anda e o que acabou há menos de meia hora
        t = self.drawing(prog + "P.pedidos = [ped({ id: 'p9', pedido: 'De ontem', fim: agora - 90000 }), ped({})];")
        self.assertIn("Arruma o total", t)
        self.assertNotIn("De ontem", t)
        # o que mudou, e o que não coube
        dialog = prog + "S.tela = 'programar'; S.janela = 'prog-dif'; S.pgV = { mudou: [{ nome: 'total.js', mais: 2, menos: 1 }], dif: x }; "
        self.assertIn("total.js +2 −1 Abrindo…", self.drawing(dialog, "#window"))
        self.assertTrue(self.drawing(dialog, "#window", "").endswith("total.js +2 −1"))
        t = self.drawing(dialog, "#window", "diff --git a b\n+novo\n-velho\n igual\n\n" + "x\n" * 4000)
        self.assertIn("Mostrar mais 6 linhas", t, "o resto vem no toque")
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('.program-difference span')].slice(0, 5).map(s => s.className)"), ["t", "m", "n", "", ""])
        self.drawing("S.prog = null; S.pgV = null; S.pgOutro = false;")

    def test_as_encomendas_e_o_procurar(self):
        screen = "S.tela = 'encomendas'; e.emails = { on: true, entregas_on: true, entregas: ['loja.exemplo.com'] }; S.enc = { inventario: true, itens: [{ id: 'n1', nome: 'Encomenda', grupo: 'chegou', frase: 'Chegou ontem', de: 'Loja' }] }; "
        self.table("#app", [
            ("S.enc = null;", ["Abrindo…"]),
            ("", ["Nenhuma encomenda a caminho.", "Chegaram", "Guardar"], ["Escolha as lojas"]),
            ("e.emails.entregas = []; S.enc = { itens: [] };", ["Escolha as lojas em Mais › Configurações › Integrações › Conta do Google."]),
            ("S.enc.itens[0].guardado = true; S.enc.itens.push({ id: 'n2', nome: 'Fone', grupo: 'atrasada', frase: 'Era para ontem', de: 'Loja' });", ["Atrasadas", "Loja · No InventarIA"], ["Nenhuma encomenda", "Guardar"]),
        ], screen)
        self.table("#window", [
            ("", ["Abrindo…"]),
            ("S.encG.comodos = [];", ["Nenhum cômodo no InventarIA."]),
            ("S.encG.comodos = [{ id: 'Sala', nome: 'Sala' }, { id: 'Consumíveis', nome: 'Consumíveis' }]; S.encG.comodo = 'Sala'; S.encG.indo = true; S.form['enc-nome'] = 'Fone';", ["Sala", "Consumíveis", "Guardando…"]),
        ], screen + "S.janela = 'enc-guardar'; S.encG = { id: 'n1', comodo: '', comodos: null }; ")
        self.drawing("S.enc = S.encG = null;")
        proc = "S.tela = 'procurar'; e.procurar = { on: true, apps: ['GerencIA', 'EconomIA'].map(n => ({ app: n.toLowerCase().replace('ia', 'ia'), nome: n })) }; S.busca.casa = 'luz'; "
        r = lambda n, **k: {"vez": 1, "itens": [{"nome": f"Conta {i}", "diz": "R$ 9" if i else "", "href": "/app/x" if i else ""} for i in range(n)], "total": n, **k}  # noqa: E731
        before = proc + "S.proc = { texto: 'luz', vez: 1, de: x };"
        self.assertIn("Procurando…", self.drawing(before, "#find-body", {"gerencia": r(2, total=5)}))
        self.assertIn("Mais 3 no GerencIA. Escreva mais uma palavra.", self.drawing(before, "#find-body", {"gerencia": r(2, total=5)}))
        self.assertIn("EconomIA não respondeu.", self.drawing(before, "#find-body", {"gerencia": r(1), "economia": r(0, erro=True)}))
        self.assertIn("GerencIA e EconomIA não responderam.", self.drawing(before, "#find-body", {"gerencia": r(0, erro=True), "economia": r(0, erro=True)}))
        self.assertIn("Nada", self.drawing(before, "#find-body", {"gerencia": r(0), "economia": r(0)}))
        self.assertIn("Escreva o nome de uma coisa", self.drawing(proc + "S.proc = null;", "#find-body"))
        self.drawing("e.ia_on = false; " + proc.replace("S.busca.casa = 'luz'; ", ""))
        self.assertIn("Gráficos", self.pg.inner_text(".header-screen .go-back"), "com a IA desligada, volta aos Gráficos")

    def test_o_saiu_e_esqueceu_ligado(self):
        before = APPS + "S.tela = 'opcoes'; S.aba = 'opcoes'; S.saiuPedido = true; e.avisos.saiu = { on: true, conta: ['luzes'], para: [], fora: ['luz.b'] }; S.saiu = { agora: [], sem: [] }; "
        self.table("#left-notice", [
            ("S.saiu = null;", ["Olhando a casa…"]),
            ("S.saiu.ninguem = true;", ["Falta a localização: ligue no app do Home Assistant de cada celular."]),
            ("S.saiu.mudas = ['Ana'];", ["Sem notícia de Ana agora. Enquanto isso, o aviso não sai."]),
            ("S.saiu.sem = ['Beto'];", ["Beto não tem localização"]),
            ("S.saiu.sem = ['Ana', 'Beto'];", ["Ana e Beto não têm localização"]),
            ("S.saiu.agora = [{ id: 'luz.a', nome: 'Luz da sala', tipo: 'luzes' }, { id: 'luz.b', nome: 'Cafeteira', tipo: 'um_tipo_novo' }];", ["Luz da sala", "Cafeteira", "Desmarque o que pode ficar assim."], ["Nada."]),
            ("e.avisos.saiu.conta = [];", ["O que conta"], ["Ligado ou aberto agora"]),
        ], before)
        self.drawing("S.saiu = null;")


class WhenFails(Screens):
    # onde aparece: o que põe a tela lá e começa a ler, o pedido e o que se lê depois
    READINGS = [
        (INTEGRA + "S.aba = 'mcp'; S.mcpsPedidos = false; S.mcps = null;", "**/api/mcps", {"mcps": []}, "#mcps", "Nenhum MCP."),
        (INTEGRA + "e.caixas = { on: true, onde: [], que: [] }; S.caixasPedidas = false; S.caixas = null;", "**/api/caixas", {"caixas": [], "pode": []}, "#caixas", "Nenhuma caixa"),
        (INTEGRA + "e.alexa = { ligada: true, listas: {} }; S.alexaListasPedidas = false; S.alexaListas = null;", "**/api/alexa/listas", {"listas": [{"id": "l1", "nome": "Casa"}]}, "#alexa", "Nenhuma Casa"),
        (INTEGRA + "e.celular = { on: true, onde: [{ id: 'memoria', nome: 'MemorIA' }], bloco: '' }; S.celPedidos = false; S.celBlocos = null;", "**/api/celular/blocos", {"blocos": [{"id": "b1", "nome": "Receitas"}]}, "#celular", "Receitas"),
        (INTEGRA + "S.aba = 'opcoes'; e.avisos.saiu.on = true; S.saiuPedido = false; S.saiu = null;", "**/api/saiu", {"agora": [], "sem": []}, "#left-notice", "Nada."),
    ]
    # as que abrem numa tela própria, pelo Mais
    SCREEN_LIST = [
        ("tela-alexa", "e.alexa = { ligada: true }; S.alexa = null;", "**/api/alexa", {"aparelhos": [], "avisos": []}, "Nenhuma Alexa"),
        ("tela-encomendas", "e.emails = { on: true, entregas_on: true }; S.enc = null;", "**/api/encomendas", {"itens": []}, "Nenhuma encomenda"),
        ("tela-celular", "e.celular = { on: true, onde: [] }; S.cel = null;", "**/api/celular", {"itens": [], "onde": [], "janelas": []}, "Nada para guardar."),
        ("tela-programar", "e.prog = { tem: true }; S.prog = null;", "**/api/programar", {"maquinas": [], "pedidos": [], "fora": []}, "Nenhum computador."),
    ]

    def one_time(self, route, correct):
        """O pedido falha até o defeito passar: devolve quem faz passar."""
        falls = [True]
        self.pg.route(route, lambda r: r.fulfill(status=500, json={"erro": "A casa não respondeu."}) if falls[0] else r.fulfill(json=correct))
        return lambda: falls.__setitem__(0, False)

    def test_a_leitura_que_falha_diz_e_tenta_de_novo_no_lugar(self):
        self.open_()
        for js, route, correct, where, after in self.READINGS:
            with self.subTest(route):
                passed = self.one_time(route, correct)
                self.drawing(js, "#app")
                self.sees(where, "A casa não respondeu.", "Tentar de novo")
                passed()
                self.pg.click(f"{where} [data-a='de-novo']")
                self.pg.wait_for_function("([s, t]) => document.querySelector(s).innerText.replace(/\\s+/g, ' ').includes(t)", arg=[where, after])
                self.assertNotIn("A casa não respondeu.", self.pg.inner_text(where))

    def test_a_tela_que_nao_carrega(self):
        self.open_()
        for a, js, route, correct, after in self.SCREEN_LIST:
            with self.subTest(a):
                passed = self.one_time(route, correct)
                self.drawing(js, "#app")
                self.play(a)
                self.sees("#app", "A casa não respondeu.", "Tentar de novo")
                passed()
                self.pg.click("#app [data-a='de-novo']")
                self.sees("#app", after)
                self.assertNotIn("A casa não respondeu.", self.pg.inner_text("#app"))

    def test_o_programar_pelo_mais_le_o_computador(self):
        """Aberto direto pelo Mais, sem passar pelas Configurações, ficava em «Abrindo…» para sempre."""
        self.open_(before=lambda pg: (self.replace("**/api/estado", lambda e: e["prog"].update(tem=True), pg),
                                     self.answer("**/api/programar", {"maquinas": [{"id": "m1", "nome": "Computador da Ana", "ligado": False, "projetos": [], "programas": {}}], "pedidos": [], "fora": [], "ia": "auto"}, pg)))
        self.pg.click('.header-bts [data-a="mais"]')
        self.pg.click('.more-list [data-a="tela-programar"]')
        self.sees("#app", "Computador da Ana", "Desligado.")

    def test_as_mudancas_que_nao_passam(self):
        """O erro do servidor aparece no aviso, e a tela fica como estava."""
        self.open_()
        self.sent_items("**/api/{encomendas,celular,mcps,alexa,programar,chegadas}/**", "Agora não deu.")
        self.drawing("S.tela = 'encomendas'; e.emails = { on: true, entregas_on: true }; S.enc = { itens: [{ id: 'n1', nome: 'Encomenda', grupo: 'hoje', frase: 'Hoje', de: 'Loja' }] }; S.alexa = { aparelhos: [{ id: 'e1', nome: 'Sala', online: true }], avisos: [] }; S.alOnde = ['e1'];")
        for a, ds in (("enc-chegou", {"v": "n1"}), ("alexa-comecar", {}), ("enc-tirar", {"v": "n1"})):
            self.pg.evaluate("window.__avisos = []")
            self.play(a, **ds)
            self.saw("Agora não deu.")
        self.sees("#app", "Chega hoje")


if __name__ == "__main__":
    unittest.main()
