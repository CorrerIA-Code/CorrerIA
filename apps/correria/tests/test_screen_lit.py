"""A tela em Lit: a pintura muda só o que mudou. O campo, o vídeo e a linha de uma lista continuam os mesmos elementos, e o que uma pessoa, a IA ou outro
app escreve sai como texto em toda tela. Pessoas e valores inventados."""
import json
import unittest

from tests.screen_states import Screens

PAYLOAD = "<img src=x onerror=\"window.ENTERED = (window.ENTERED || 0) + 1\"><b>oi</b>"
APPS = "e.apps = [{ app: 'gerencia', nome: 'GerencIA', ferramentas: true, anexos: ['foto'], guarda: [] }];"
TALK = APPS + "S.ch.msgs = [{ papel: 'eu', texto: 'oi' }, { papel: 'ia', texto: x }];"
SCREENS = ["", "conversas", "agora", "rondas", "ronda-escolha", "encomendas", "alexa", "programar", "celular", "procurar", "relatorio", "ano", "quadros", "mais", "sobre", "opcoes"]


class SameElement(Screens):
    def test_the_question_box_keeps_the_text_and_the_cursor(self):
        self.open_()
        self.drawing(APPS)
        self.pg.click("#ch-txt")
        self.pg.keyboard.type("quanto gastei")
        r = self.pg.evaluate("""() => { const box = document.activeElement, T = window.CORRERIA_TESTE, before = [...document.querySelectorAll('#ch-pri')]; box.setSelectionRange(3, 5);
            T.S.ch.msgs = [{ papel: 'ia', texto: 'Chegou agora' }]; T.render();
            return [box.id, box === document.activeElement, box === document.querySelector('#ch-txt'), box.value, box.selectionStart, box.selectionEnd, before[0] === document.querySelector('#ch-pri'), before[0].dataset.a]; }""")
        self.assertEqual(r, ["ch-txt", True, True, "quanto gastei", 3, 5, True, "ch-enviar"])

    def test_the_round_button_follows_the_box_without_scrolling_the_talk(self):
        self.open_()
        self.drawing(APPS + "e.fala_tela = { pronta: true, opcoes: [] }; S.ch.msgs = Array.from({ length: 30 }, (_, i) => ({ papel: 'ia', texto: 'Mensagem ' + i }));")
        self.pg.evaluate("() => scrollTo(0, 0)")
        action = "() => [document.querySelector('#ch-pri').dataset.a, scrollY]"
        self.assertEqual(self.pg.evaluate(action), ["ch-falar", 0])
        self.pg.evaluate("() => { const t = document.querySelector('#ch-txt'); t.value = 'oi'; t.dispatchEvent(new Event('input', { bubbles: true })); }")
        self.assertEqual(self.pg.evaluate(action), ["ch-enviar", 0])
        self.pg.evaluate("() => { const t = document.querySelector('#ch-txt'); t.value = ''; t.dispatchEvent(new Event('input', { bubbles: true })); }")
        self.assertEqual(self.pg.evaluate(action), ["ch-falar", 0])

    def test_a_row_that_moves_takes_its_element(self):
        self.open_(width=1280, height=900)
        self.drawing("""S.tela = 'ronda-editor'; S.editor = { catalogo: [], comodos: [], max: { pergunta: 200, quando: 160, pedido: 300 } };
            S.ed = { id: '', nome: 'Garagem', etapas: ['Luz', 'Porta', 'Gás'].map(t => ({ titulo: t, pergunta: t + ' em ordem?', aberta: true })) };""")
        r = self.pg.evaluate("""() => { const T = window.CORRERIA_TESTE, rows = () => [...document.querySelectorAll('.rounds-stage')], last = rows()[2]; last.querySelector('textarea').focus();
            const field = document.activeElement; T.S.ed.etapas.unshift(T.S.ed.etapas.pop()); T.render();
            return [rows()[0] === last, field === document.activeElement, field.value, field.id, rows().length]; }""")
        self.assertEqual(r, [True, True, "Gás em ordem?", "rd-p-0", 3])

    def test_a_field_that_stops_folding_loses_the_arrow(self):
        """O Onde guardar? abre com «Abrindo…», e o título dele só fecha enquanto não há o que escolher."""
        self.open_()
        base = "S.tela = 'celular'; S.cel = { itens: [], onde: [], janelas: [], nunca: false }; S.janela = 'cel-guardar'; S.celG = { id: 'i1', nome: 'Bolo' };"
        self.drawing(base + "S.cel.itens = [{ id: 'i1', nome: 'Bolo', em: '2026-01-05T10:00:00' }];")
        arrow = "() => [document.querySelectorAll('#phone-where > .fold-field').length, document.querySelectorAll('#phone-where > b > .arrow').length]"
        self.assertEqual(self.pg.evaluate(arrow), [1, 1])
        self.pg.evaluate("() => { const T = window.CORRERIA_TESTE; T.S.cel.onde = [{ id: 'memoria', app: 'memoria', nome: 'MemorIA', faz: 'Guardar' }]; T.render(); T.render(); }")
        self.assertEqual(self.pg.evaluate(arrow), [0, 0])

    def test_the_unread_number_changes_by_hand_and_in_the_next_paint(self):
        self.open_()
        self.drawing(APPS + "S.tela = 'mais'; S.ch.lista = [{ id: 'c1', titulo: 'Bolo', atualizada: '2026-01-05T10:00:00', mensagens: 1 }]; S.ch.conversa = null; S.ch.novas = {};")
        read = """n => { const T = window.CORRERIA_TESTE; T.S.tela = 'conversas'; T.S.ch.novas = n ? { c1: n } : {}; T.render(); const b = document.querySelector('#conv-body .n-behind'); return [b.hidden, b.textContent, b.getAttribute('aria-label')]; }"""
        self.assertEqual(self.pg.evaluate(read, 2), [False, "2", "2 mensagens não lidas"])
        self.assertEqual(self.pg.evaluate(read, 120), [False, "99+", "120 mensagens não lidas"])
        self.assertEqual(self.pg.evaluate(read, 0), [True, "", None])


class OnlyText(Screens):
    def test_the_answer_of_the_ai_with_the_marks_of_whatsapp(self):
        self.open_()
        look = "=document.querySelectorAll('.ch-msg.ai-mark .ch-bubble')[0].innerHTML.replace(/<!--.*?-->/g, '')"
        doc = "https://docs.google.com/document/d/abc_d-1/edit"
        for text, markup in [
            ("*O total _de hoje_ é* 10", "<p><b>O total <i>de hoje</i> é</b> 10</p>"),
            ("_em *Mercado* mesmo_.", "<p><i>em <b>Mercado</b> mesmo</i>.</p>"),
            ("*a _b* c_ d", "<p><b>a <i>b</i></b><i> c</i> d</p>"),
            ("nome_do_arquivo e 2*3", "<p>nome_do_arquivo e 2*3</p>"),
            ("Um\nDois\n\n- *Café*\n- Pão", "<p>Um<br>Dois</p><ul><li><b>Café</b></li><li>Pão</li></ul>"),
            (f"Veja {doc}#gid=3 aqui", f'<p>Veja <a target="_blank" rel="noopener noreferrer" href="{doc}#gid=3">Abrir no Google</a> aqui</p>'),
            ("<b>oi</b> *<i>*", "<p>&lt;b&gt;oi&lt;/b&gt; <b>&lt;i&gt;</b></p>"),
        ]:
            with self.subTest(text):
                self.assertEqual(self.drawing(TALK, look, text), markup)

    def test_nothing_becomes_markup_in_any_screen(self):
        """Todo texto do estado, com uma etiqueta no fim: em nenhuma tela ela vira elemento."""
        self.open_(width=1280, height=900)
        poison = """const own = /^(id|app|tela|painel|href|url|versao|ic|icone|tipo|tom|estado|grupo|cor|fill|em|quando|hora|data|dia|criado|atualizada|origem|papel|estilo|vis|bloco|pronta|usuario|provedor|em_dia|modelo|escolhida|link|sinal|cond)$/;
            const mark = (v, k) => typeof v === 'string' ? (own.test(k) || /^\\d{4}-\\d\\d|^https?:|^\\d\\d:\\d\\d$/.test(v) ? v : v + x) : Array.isArray(v) ? v.map(y => mark(y, k)) : v && typeof v === 'object' ? Object.fromEntries(Object.entries(v).map(([q, y]) => [q, mark(y, q)])) : v;
            Object.assign(e, mark(JSON.parse(JSON.stringify(e)), ''));
            S.ch.msgs = [{ papel: 'eu', texto: x, anexo: x }, { papel: 'ia', texto: x, app: x, arquivo: x, fontes: [{ url: 'https://exemplo.com.br', titulo: x }], outros: [{ app: 'gerencia', nome: x }] }];
            S.ch.lista = [{ id: 'c1', titulo: x, trecho: x, atualizada: '2026-01-05T10:00:00', mensagens: 2 }];
            S.proc = { vez: 1, de: { gerencia: { vez: 1, total: 1, itens: [{ nome: x, diz: x, href: '/app/x' }] } } }; S.busca = { casa: 'bolo' };"""
        for screen in SCREENS:
            for tab in (["apps", "whatsapp", "mcp", "dados", "aparencia", "opcoes"] if screen == "opcoes" else [""]):
                with self.subTest(f"{screen} {tab}"):
                    self.drawing(APPS + poison + f"S.tela = {json.dumps(screen)}; S.aba = {json.dumps(tab or 'apps')};", x=PAYLOAD)
                    self.assertEqual(self.pg.evaluate("() => [document.querySelectorAll('img[src=\"x\"]').length, window.ENTERED || 0, document.body.innerText.includes('[object Object]')]"), [0, 0, False])


if __name__ == "__main__":
    unittest.main()
