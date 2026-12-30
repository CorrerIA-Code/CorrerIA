"""A tela em Lit: o que se pinta de novo é o mesmo elemento. O campo em que se escreve fica, com o cursor; o que o app põe depois de desenhar (o ícone e o
escolhido no título, o campo que fecha) não se soma nem fica velho; o aviso que saiu volta; e nada do que uma pessoa escreve vira marcação."""
import unittest

from tests.screen_base import BANKS, Screen, base

PAYLOAD = '<img src=x onerror="window.ENTROU=1">'
ENTRIES = [{"id": f"l{n}", "tipo": "despesa", "descricao": f"{name} {PAYLOAD}", "valor": 10 + n, "data": f"2026-11-0{n}", "pago": True, "conta": "k-ana", "obs": PAYLOAD}
               for n, name in enumerate(("Padaria", "Feira", "Farmácia"), 1)]
DATA = base(
    bancos=[dict(BANKS[0], nome=f"Azul {PAYLOAD}"), BANKS[1]], lancamentos=ENTRIES,
    recorrencias=[{"id": "r1", "tipo": "despesa", "descricao": f"Luz {PAYLOAD}", "valor": 90, "dia": 10, "inicio": "2026-01", "conta": "k-ana"}],
    investimentos=[{"id": "i1", "nome": f"CDB {PAYLOAD}", "tipo": "cdb", "banco": "b-azul", "valor": 1000, "data_valor": "2026-11-02", "indexador": "cdi_pct", "taxa": 100,
                    "liquidez": "diaria", "titular": "terceiros", "terceiro": f"Beto {PAYLOAD}"}],
    beneficios=[{"id": "b1", "nome": f"Sala {PAYLOAD}", "tipo": "vantagem", "origem": "conta:k-ana", "obs": PAYLOAD}],
    metas=[{"id": "m1", "tipo": "outro", "ganha": f"Viagem {PAYLOAD}", "valor": 100, "origem": "conta:k-ana"}])


class LitRepaint(Screen):
    def test_search_field_is_the_same_while_typing(self):
        self.open_(DATA)
        for go, field in ((lambda: self.go_to("inicio"), '#app .home-search input'), (lambda: self.go_to("caixa"), "#cash-q"), (lambda: self.go_to("investimentos"), "#q"),
                          (lambda: self.go_to_more("bancos"), '[data-busca="mais-bancos"]'), (lambda: self.go_to_more("config"), '[data-busca="config"]')):
            go()
            with self.subTest(field=field):
                self.pg.click(field)
                self.js(f"(window.__field = document.querySelector('{field}'), true)")
                self.pg.keyboard.type("xyzw")
                self.wait()
                self.assertEqual(self.js(f"""(() => {{ const i = document.querySelector('{field}'), before = i === window.__field; i.setSelectionRange(1, 1); T.render();
                    const d = document.querySelector('{field}'); return [before, d === i, document.activeElement === d, d.value, d.selectionStart]; }})()"""), [True, True, True, "xyzw", 1])
                self.pg.keyboard.press("Control+a")
                self.pg.keyboard.press("Backspace")
                self.assertTrue(self.js(f"document.querySelector('{field}') === window.__field"), "vazio de novo, o mesmo campo")

    def test_usage_bar_touched_is_the_same_button(self):
        self.open_(DATA)
        self.go_to_more("config", "integracoes")
        self.pg.wait_for_selector("#uso-ia .usage-bar")
        self.assertEqual(self.js("""(() => { const first = () => document.querySelector('#uso-ia .usage-bar'), bar = first(); bar.focus(); bar.click();
            return [bar === first(), document.activeElement === bar, bar.getAttribute('aria-pressed'), document.querySelectorAll('#uso-ia .usage-cap').length]; })()"""), [True, True, "true", 1])

    def test_the_same_notice_twice_is_read_twice(self):
        self.open_(DATA)
        self.assertEqual(self.js("""(() => { const text = () => document.querySelector('#toast .toast-t'); T.toast('Salvo'); const first = text(); T.toast('Salvo');
            return [first === text(), text().textContent, document.querySelectorAll('#toast .toast-t').length]; })()"""), [False, "Salvo", 1])
        self.js("(T.toast(a, { rotulo: a, fazer: () => { window.UNDONE = (window.UNDONE || 0) + 1; } }), true)", PAYLOAD)
        self.assertEqual(self.js("[document.querySelector('#toast').textContent, document.querySelectorAll('#toast img').length]"), [PAYLOAD * 2, 0], "texto, nunca marcação")
        self.pg.click("#toast .toast-a")
        self.assertEqual(self.js("[window.UNDONE, document.querySelector('#toast').className]"), [1, ""])

    def test_title_decorations_do_not_pile_up(self):
        self.open_(DATA)
        self.js("(T.openEntry(null, { tipo: 'despesa' }), true)")
        self.wait()
        titles = """[...document.querySelectorAll('#sheets .form-field > .lbl')].map(t => [t.querySelectorAll(':scope > svg').length, t.querySelectorAll(':scope > .fl-auto').length,
            t.textContent.replace(/\\s+/g, ' ').trim(), t.parentElement.dataset.fold || ''])"""
        before = self.js(titles)
        self.assertGreater(len(before), 3)
        self.js("(T.renderSheet(), T.renderSheet(), true)")
        self.assertEqual(self.js(titles), before, "um ícone e um escolhido em cada título, os mesmos depois de duas pinturas")
        self.assertTrue(all(n == 1 and auto <= 1 for n, auto, _, _ in before), before)
        self.click('#sheets [data-a="lf-tipo"][data-v="receita"]')
        self.assertEqual(self.js("""[...document.querySelectorAll('#sheets .fold-c')].filter(c => c.dataset.fold.startsWith('c:')).filter(c =>
            !c.querySelector(':scope > .lbl').textContent.includes(c.dataset.fold.slice(2))).length"""), 0, "o título que mudou leva a chave dele")

    def test_error_cleared_by_typing_comes_back(self):
        self.open_(DATA)
        self.js("(T.openInvest('i1'), true)")
        self.wait()
        for _ in range(2):
            self.click('#sheets [data-a="ap-ok"]')
            self.assertEqual(self.js("[document.querySelectorAll('#sheets .msg-error').length, !!document.querySelector('#sheets .prefix.error'), document.querySelector('#apply-v').getAttribute('aria-invalid')]"),
                             [1, True, "true"])
            self.type_in("#apply-v", "1")
            self.assertEqual(self.js("[!!document.querySelector('#sheets .prefix.error'), document.querySelector('#apply-v').getAttribute('aria-invalid')]"), [False, None])
            self.type_in("#apply-v", "")
        self.type_in("#apply-v", "12345")
        self.assertEqual(self.text('#sheets [data-a="ap-ok"]'), "Aplicar R$ 123")
        self.assertEqual(self.account('#sheets [data-a="ap-ok"] svg'), 1, "o ícone fica ao escrever o valor")

    def test_open_month_of_a_date_stays_open(self):
        self.open_(DATA)
        self.js("(T.openEntry(null, { tipo: 'despesa' }), true)")
        self.wait()
        self.click('#sheets [data-dc="lf-data"] [data-a="dc-cal"]')
        self.js("(T.renderSheet(), true)")
        self.assertEqual(self.account('#sheets [data-dc="lf-data"] .cal'), 1)
        self.click('#sheets [data-dc="lf-data"] .cal-d[data-v="2026-11-20"]')
        self.assertEqual(self.js("[document.getElementById('lf-data').value, T.LF.data, document.querySelectorAll('#sheets [data-dc=\"lf-data\"] > .lbl').length]"), ["2026-11-20", "2026-11-20", 1])

    def test_busy_button_gets_its_label_back(self):
        self.open_(DATA)
        self.go_to_more("invest")
        r = self.js("""(async () => { const b = document.querySelector('[data-a="indices-atualizar"]'), before = b.innerText.trim(), real = T.api.refreshIndices;
            let ok; T.api.refreshIndices = () => new Promise(r => { ok = r; }); b.click(); const busy = [b.disabled, b.innerText.trim()];
            ok(T.S.d); await new Promise(r => setTimeout(r, 60)); T.api.refreshIndices = real; const d = document.querySelector('[data-a="indices-atualizar"]');
            return [before, busy, d.disabled, d.innerText.trim(), d.querySelectorAll('svg').length]; })()""")
        self.assertEqual(r, ["Atualizar agora", [True, "Buscando…"], False, "Atualizar agora", 1])

    def test_what_a_person_writes_never_becomes_markup(self):
        self.open_(DATA)
        screens = [("agora", "T.goTo('inicio')"), ("caixa", "T.goTo('caixa')"), ("fluxo", "(T.S.ui.cxModo = 'fluxo', T.render())"), ("investimentos", "T.goTo('investimentos')"),
                 *((t, f"T.goTo('mais', null, '{t}')") for t in ("bancos", "caixa", "beneficios", "graficos")),
                 ("lançamento", "T.openEntry('l1')"), ("banco", "T.openBank('b-azul')"), ("investimento", "T.openInvestment('i1')"), ("aplicar", "T.openInvest('i1')"),
                 ("benefício", "T.openBenefit('b1')"), ("aviso", f"T.toast({PAYLOAD!r})"),
                 ("conversa", f"(T.openChat(), T.CH.msgs = [{{ id: '1', papel: 'ia', texto: {('**Oi** ' + PAYLOAD)!r} }}, {{ id: '2', papel: 'eu', texto: {PAYLOAD!r} }}], T.renderSheet())")]
        for name, show in screens:
            with self.subTest(screen=name):
                self.js(f"(T.closeSheet(true), {show}, true)")
                self.wait()
                self.assertEqual(self.js("[document.querySelectorAll('img[src=\"x\"]').length, window.ENTROU || 0]"), [0, 0])
                self.assertIn("<img src=x onerror=", self.js("document.body.textContent + [...document.querySelectorAll('input, textarea')].map(i => i.value).join(' ')"))
                self.assertNotIn("[object Object]", self.js("document.body.innerText"))
        self.assertEqual(self.js("document.querySelector('#sheets .ch-msg.ai-mark b').textContent"), "Oi", "o negrito da IA continua negrito")

    def test_a_row_moved_by_the_keyboard_keeps_the_focus(self):
        """O Lit aproveita as linhas que já estão lá: o foco vai para a do cartão levado, e não fica na que tomou o lugar."""
        self.open_(DATA)
        self.go_to_more("graficos")
        self.click("#app .order-end")
        names = "[...document.querySelectorAll('#sheets .ord-name')].map(n => n.textContent)"
        before = self.js(names)
        self.pg.focus("#sheets .ord-line:nth-child(1) .sw")
        self.pg.keyboard.press("Alt+ArrowDown")
        self.pg.wait_for_function("window.accessibility.spoken.endsWith(': 2 de ' + document.querySelectorAll('#sheets .ord-line').length)")
        self.assertEqual(self.js(names), [before[1], before[0], *before[2:]])
        self.assertEqual(self.js("document.activeElement.getAttribute('aria-label')"), f"Mostrar {before[0]}")

    def test_a_row_deleted_by_the_keyboard_leaves_the_focus_in_the_list(self):
        self.open_(DATA)
        self.js("(T.api._mem = ['A feira é no sábado', 'Padaria é Alimentação', 'O aluguel vence no dia 5'].map((texto, n) => ({ id: 'm' + n, texto })), true)")
        self.go_to_more("config", "integracoes")
        self.pg.wait_for_selector("#memoria-ia .password-l:nth-child(3)")
        rows = "[...document.querySelectorAll('#memoria-ia .password-l b')].map(b => b.textContent)"
        here = "document.activeElement.closest('.password-l')?.querySelector('b').textContent"
        before = self.js(rows)
        self.pg.focus("#memoria-ia .password-l:nth-child(2) button")
        for left, focused in (([before[0], before[2]], before[2]), ([before[0]], before[0])):
            self.pg.keyboard.press("Alt+Delete")
            self.pg.wait_for_function(f"document.querySelectorAll('#memoria-ia .password-l').length === {len(left)}")
            self.pg.wait_for_function(f"(n => {here} === n)", arg=focused)
            self.assertEqual(self.js(rows), left)

    def test_a_piece_in_the_wrong_place_says_where_it_goes(self):
        for piece in ("attrs", "classes", "renderInto", "renderAtEnd"):
            with self.subTest(piece=piece):
                self.assertEqual(self.js(f"""(() => {{ const app = window.GERENCIA_TESTE; try {{ app.draw(app.html`<p>${{app.{piece}({{}})}}</p>`, document.createElement('div')); return ''; }}
                    catch (e) {{ return e.message; }} }})()"""), f"{piece}(…) vai no lugar de um atributo")

    def test_an_attribute_that_may_be_missing(self):
        """null tira o atributo, e o botão travado só solta na pintura do lugar em que ele está."""
        self.assertEqual(self.js("""(() => { const app = window.GERENCIA_TESTE, box = document.createElement('div'), other = document.createElement('div'); document.body.append(box, other);
            const show = title => app.draw(app.html`<button ${app.attrs({ title, disabled: false })}>Ir</button>`, box); show('um'); const b = box.querySelector('button'), first = b.title;
            app.travar(b); app.draw('nada', other); const locked = b.disabled; show(null); const r = [first, locked, b.disabled, b.hasAttribute('title')]; box.remove(); other.remove(); return r; })()"""),
                         ["um", True, False, False])


if __name__ == "__main__":
    unittest.main()
