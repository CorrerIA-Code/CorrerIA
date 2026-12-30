"""A Conversa e os Roteiros em cada estado (as fontes, os links, o arquivo lido, os cômodos atrasados e os que vencem hoje), a voz, o microfone
no site e o Voltar do celular. Pessoas, cômodos e respostas inventados (Ana, Beto)."""
import unittest

from tests.screen_states import Drawings, Screens

WITH_APP = "e.apps = [{ app: 'economia', nome: 'EconomIA', ferramentas: true }]; e.ias = { lista: [{ id: 'claude', nome: 'Claude' }] }; e.fala_tela = { pronta: true }; "
ROUNDS = """S.tela = 'ronda-escolha'; e.ia_on = true; S.ch.rondaPulos = {}; S.ch.rondaUltimasDe = {}; e.rondas = { ligado: true, prazos: {}, atrasados_de: [], atrasados: [] };
  const et = [{ grupo: 'Itens' }], R = S.ch.rondas = { aberto: true, livre: '', mudos: [], lista: [{ id: 'casa', nome: 'Ronda da casa', resumo: 'Os cômodos', onde: ['Sala', 'Quarto', 'Cozinha'], etapas: [{ grupo: 'Itens' }, { grupo: 'Luzes' }] }, { id: 'noite', nome: 'Ronda da noite', sem_onde: true, etapas: et }] }; """


class InEachState(Drawings):
    def test_os_roteiros(self):
        self.table("#app", [
            ("S.ch.rondas = null;", ["Roteiros"], ["Carregando"]),
            ("R.lista = null;", ["Carregando…"]),
            ("R.lista = [];", ["Nenhuma ronda disponível."]),
            ("delete e.rondas; delete R.mudos; S.ch.rondaUltimasDe = null; S.ch.rondaPulos = null;", ["Ronda da casa", "Itens › Luzes · 2 perguntas", "Itens · 1 pergunta", "Sala", "Começar"], ["feita", "Pular", "agora: as perguntas"]),
            ("R.mudos = ['InventarIA'];", ["InventarIA não respondeu agora: as perguntas dele ficam de fora.", "Tentar de novo"]),
            ("R.mudos = ['InventarIA', 'EconomIA', 'MemorIA'];", ["InventarIA, EconomIA e MemorIA não responderam agora: as perguntas deles ficam de fora."]),
            # o que vence hoje pode ser pulado: um cômodo, vários, ou a ronda sem cômodo
            ("e.rondas.prazos = { casa: 7, noite: 7 }; S.ch.rondaUltimasDe = { casa: { Sala: 7, Quarto: 2 }, noite: { '': 7 } };",
             ["Sala feita há 7 dias", "Quarto feita há 2 dias", "Cozinha nunca feita", "Pular Sala desta vez", "Pular esta vez"], ["cômodos desta vez"]),
            ("e.rondas.prazos = { casa: 7 }; S.ch.rondaUltimasDe = { casa: { Sala: 7, Quarto: 7 }, noite: { '': 0 } };", ["Pular os 2 cômodos desta vez", "Fazer de novo feita hoje"], ["Pular esta vez"]),
            ("e.rondas.prazos = { casa: 7 }; S.ch.rondaPulos = { casa: { Sala: 1 } }; S.ch.rondaUltimasDe = { casa: { Sala: 9 } };", ["Sala pulada ontem"], ["Pular"]),
            ("R.lista[0] = { id: 'livre', nome: 'Ronda livre', livre: true, etapas: et };", ["Ronda livre", "Começar"], ["Pular", "Procurar"]),
        ], ROUNDS)
        behind = "[...document.querySelectorAll('.ch-round-op .n-behind')].map(x => x.getAttribute('aria-label') + ' ' + x.textContent)"
        for js, says in (("e.rondas.atrasados_de = [{ ronda: 'casa', onde: 'Sala' }, { ronda: 'noite', onde: '' }];", ["1 cômodo atrasado 1", "Atrasada 1"]),
                        ("e.rondas.atrasados_de = [{ ronda: 'casa', onde: 'Sala' }, { ronda: 'casa', onde: 'Quarto' }];", ["2 cômodos atrasados 2"])):
            self.assertEqual(self.drawing(ROUNDS + js, "=" + behind), says)

    def test_as_rondas_atrasadas_no_alto(self):
        top_edge = "=[...document.querySelectorAll('.header-bts [data-a=rondas]')].map(b => b.getAttribute('aria-label') + '|' + b.innerText.trim())[0]"
        rounds = WITH_APP + "e.ia_on = true; S.ch.rondas = null; S.ch.msgs = []; e.rondas = { ligado: true, atrasados: Array.from({ length: x }, (_, i) => 'r' + i) };"
        for n, name, on_button in ((0, "Roteiros", ""), (1, "Roteiros: 1 ronda atrasada", "1"), (2, "Roteiros: 2 rondas atrasadas", "2"), (120, "Roteiros: 120 rondas atrasadas", "99+")):
            self.assertEqual(self.drawing(rounds, top_edge, n), f"{name}|{on_button}")

    def test_as_mensagens(self):
        msg = "S.ch.rondas = null; S.ch.enviando = false; const ia = m => { S.ch.msgs = [{ papel: 'eu', texto: 'Oi' }, { papel: 'ia', texto: 'Pronto.', em: new Date().toISOString(), ...m }]; }; "
        self.table("#ch-lista", [
            ("ia({});", ["Oi", "Pronto."], ["Abrir", "Desfazer", "Era para outro módulo?"]),
            ("ia({ fontes: [{ url: 'https://exemplo.com/a', titulo: 'Receita da Ana' }, { url: 'https://exemplo.com/b' }, { url: 'javascript:1', titulo: 'Fora' }, {}] });", ["Receita da Ana", "https://exemplo.com/b"], ["Fora"]),
            ("ia({ abrir: { href: '/app/economia/lista' } });", ["Abrir"]),
            ("ia({ abrir: { href: 'https://exemplo.com' } });", ["Pronto."], ["Abrir"]),
            ("ia({ abrir: { texto: 'Sem o lugar' } });", ["Pronto."], ["Sem o lugar"]),
            ("ia({ desfazer: true });", ["Desfazer"]),
            ("ia({ desfazer: true, em: '2026-01-05T10:00:00' });", ["Pronto."], ["Desfazer"]),
            ("ia({ outros: [{ app: 'economia', nome: 'EconomIA' }] });", ["Era para outro módulo?", "EconomIA"]),
            ("ia({ confirmar: true });", ["Sim", "Não"]),
            ("ia({ confirmar: true }); S.ch.enviando = true;", ["Oi"], ["Não"]),
            ("ia({ arquivo: 'nota.pdf' });", ["nota.pdf"]),
            ("ia({ telas: [{ app: 'correria', nome: 'CorrerIA', caminho: ['Mais', 'Relatório'] }, { app: 'x', nome: 'X', caminho: ['Uma tela que não existe'] }] });", ["Relatório", "CorrerIA › Mais"], ["Uma tela que não existe"]),
        ], msg)
        self.drawing("S.ch.enviando = false; S.ch.msgs = [];")

    def test_o_anexo_na_caixa(self):
        with_ = WITH_APP + "S.ch.msgs = []; S.ch.anexos = [{ nome: 'nota.pdf', b64: 'data:application/pdf;base64,x' }, { nome: 'sem.txt' }]; S.ch.enviando = x; S.ch.texto = '';"
        speak = "=[...document.querySelectorAll('.ch-bar [data-a=ch-falar]')].map(b => b.disabled)"
        self.assertEqual(self.drawing(with_, speak, False), [False])
        self.assertEqual(self.drawing(with_, speak, True), [True])
        self.assertIn("nota.pdf", self.drawing(with_, ".ch-prevs", False))
        self.drawing("S.ch.anexos = []; S.ch.enviando = false;")

    def test_editar_as_perguntas(self):
        """Todas tiradas, a lista fica vazia (e não volta às prontas); o que ficou guardado estragado não derruba a tela."""
        ed = WITH_APP + "S.ch.msgs = []; S.ch.rondas = null; "
        self.table("#ch-lista", [
            ("localStorage.setItem('correria-perguntas', '[]');", ["Editar perguntas"], ["É golpe?"]),
            ("localStorage.setItem('correria-perguntas', '{ruim');", ["Editar perguntas", "É golpe?"]),
            ("localStorage.removeItem('correria-perguntas'); e.apps = [{ app: 'um-app-novo', nome: 'Novo', ferramentas: true }];", ["Resume o meu dia", "É golpe?"]),
        ], ed)
        self.assertIn("Nova pergunta", self.drawing(ed + "S.ch.editando = { lista: ['Oi?'], rascunho: '' };", "=document.querySelector('.ch-ed-new input').placeholder"))
        self.drawing("S.ch.editando = null;")


class WhatIsTapped(Screens):
    def test_o_microfone_no_site(self):
        """Sem o https, o navegador não abre o microfone: no site, a frase não fala do Home Assistant."""
        self.open_(before=lambda pg: pg.add_init_script("Object.defineProperty(window, 'isSecureContext', { value: false }); Object.defineProperty(navigator, 'mediaDevices', { value: undefined });"))
        for js, sentence in (("", "O microfone só funciona com o Home Assistant num endereço seguro (https), como o do Home Assistant Cloud."),
                          ("window.appsDoSite.site = () => ({ apps: [] });", "O microfone só funciona num endereço seguro (https).")):
            self.drawing(WITH_APP + js)
            self.play("ch-falar")
            self.saw(sentence)

    def test_a_voz_mais_natural(self):
        """Entre as vozes em português do aparelho, a do Edge ou do Chrome antes da que vem com o sistema; sem nada para ler, silêncio."""
        self.open_(before=lambda pg: pg.add_init_script("""window.__fala = []; const v = [['Voz do sistema', 'pt-BR'], ['Microsoft Ana Online (Natural)', 'pt_BR'], ['Outra do sistema', 'pt-BR'], ['English', 'en-US']].map(([name, lang]) => ({ name, lang }));
            window.SpeechSynthesisUtterance = function (t) { this.text = t; };
            Object.defineProperty(window, 'speechSynthesis', { value: { getVoices: () => v, cancel() {}, speak(u) { window.__fala.push([u.voice && u.voice.name, u.text]); } } });"""))
        self.pg.wait_for_function("window.CORRERIA_TESTE.S.ch.msgs !== null")  # a conversa que chega depois trocaria a de baixo
        for text in ("Nada vence hoje.", "👍"):
            self.pg.evaluate("t => { const T = window.CORRERIA_TESTE; T.S.ch.msgs = [{ papel: 'ia', texto: t, em: '2026-01-05T10:00:00' }]; T.render(); }", text)
            self.play("ch-ouvir")
        self.assertEqual(self.pg.evaluate("window.__fala"), [["Microsoft Ana Online (Natural)", "Nada vence hoje."]])
        self.assertEqual(self.pg.evaluate("window.CORRERIA_TESTE.S.ch.msgs.length"), 1)
        for turns_on in ("0", "1"):
            self.play("voz-alta")
            self.assertEqual(self.pg.evaluate("localStorage.getItem('correria-voz-alta')"), turns_on)

    def test_o_voltar_le_o_que_mudou_la_dentro(self):
        """Das Encomendas para as Configurações, desligar e ligar joga fora a lista: o Voltar lê de novo, sem ficar em «Abrindo…»."""
        self.open_(before=lambda pg: (self.answer("**/api/encomendas", {"itens": [], "inventario": False}, pg), self.answer("**/api/alexa", {"aparelhos": [], "avisos": []}, pg),
                                     self.answer("**/api/programar", {"maquinas": [], "pedidos": [], "fora": []}, pg)))
        self.pg.evaluate("Object.assign(window.CORRERIA_TESTE.S.e, { emails: { on: true, entregas_on: true }, alexa: { ligada: true }, prog: { tem: true } })")
        for screen, k, sentence in (("encomendas", "enc", "Nenhuma encomenda"), ("alexa", "alexa", "Nenhuma Alexa nesta conta da Amazon."), ("programar", "prog", "Nenhum computador.")):
            with self.subTest(screen):
                self.play("tela-" + screen)
                self.sees("#app", sentence)
                self.play("tela-relatorio")
                self.pg.wait_for_function("window.CORRERIA_TESTE.S.tela === 'relatorio'")
                self.pg.evaluate("k => { window.CORRERIA_TESTE.S[k] = null; history.back(); }", k)
                self.pg.wait_for_function("t => window.CORRERIA_TESTE.S.tela === t", arg=screen)
                self.sees("#app", sentence)

    def test_a_conversa_que_nao_abre(self):
        """A conversa apagada noutro aparelho: o aviso, e a lista lida de novo; se nem ela veio, fica a de antes."""
        self.open_()
        self.fail_now("**/api/conversas", "A lista não veio.")
        self.fail_now("**/api/conversa/abrir", "Essa conversa não existe mais.")
        self.drawing("S.tela = 'conversas'; S.ch.lista = [{ id: 'c1', titulo: 'Bolo da Ana', atualizada: '2026-01-05T10:00:00' }];")
        self.play("conv-abrir", v="c1")
        self.saw("Essa conversa não existe mais.")
        self.saw("A lista não veio.")
        self.sees("#app", "Bolo da Ana")

    def test_apagar_a_conversa_que_falha(self):
        self.open_()
        self.api("**/api/conversa/apagar", post="Não deu para apagar.")
        self.pg.evaluate("Object.assign(window.CORRERIA_TESTE.S.ch, { lista: [{ id: 'c1', titulo: 'Bolo da Ana', atualizada: '2026-01-05T10:00:00' }] })")
        self.play("conv-apagar", v="c1")
        self.saw("Não deu para apagar.")


if __name__ == "__main__":
    unittest.main()
