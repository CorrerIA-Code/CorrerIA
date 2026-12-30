"""Os nomes e os textos. A mesma coisa com o mesmo nome em toda tela (De quem, De terceiros, Índices e oportunidades); os grupos do Filtros com o
nome deles; a busca que não acha nada com a frase da família e o Limpar; o Começar do zero, as Versões anteriores e o Apagar banco que contam tudo
o que sai; e o ícone do assunto de cada campo.

Dados inventados (Ana, Beto, Banco Azul...); 02/11/2026."""
import unittest

from tests.screen_base import Screen, base, sync_playwright

BANKS = [
    {"id": "b-azul", "nome": "Banco Azul", "cor": "#56AEFF", "contas": [{"id": "k-ana", "pessoa": "Ana", "cartao": True, "fechamento": 25, "vencimento": 5}]},
    {"id": "b-verde", "nome": "Banco Verde", "cor": "#4CD3A5", "contas": [{"id": "k-beto", "pessoa": "Beto", "cartao": False}]},
]
INVS = [
    dict(id="i1", nome="CDB Azul", tipo="cdb", banco="b-azul", valor=10000, indexador="cdi", taxa=100, inicio="2026-01-05", atualizado="2026-10-30"),
    dict(id="i2", nome="Caixinha da Carla", tipo="cdb", banco="b-verde", valor=2000, indexador="cdi", taxa=100, titular="terceiros", terceiro="Carla",
         inicio="2026-01-05", atualizado="2026-10-30"),
    dict(id="i3", nome="Caixinha do Davi", tipo="cdb", banco="b-verde", valor=500, indexador="cdi", taxa=100, titular="terceiros", terceiro="Davi",
         inicio="2026-01-05", atualizado="2026-10-30"),
]
RECURRING = dict(id="r-alu", tipo="despesa", descricao="Aluguel", valor=1500, dia=10, inicio="2026-01", conta="k-ana", categoria="c-moradia")


def entry(id, description, value, data, paid=True, **more):
    return dict(id=id, tipo=more.pop("tipo", "despesa"), descricao=description, valor=value, data=data, pago=paid, categoria=more.pop("categoria", "c-educacao"), **more)


NOTHING = "Nada com esse nome. Tente outra palavra. Limpar"


class _Screens(Screen):
    def width(self, w, h=900):
        self.pg.set_viewport_size({"width": w, "height": h})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))

    def cleaned(self, sel):
        """O texto numa linha só."""
        return " ".join((self.text(sel) or "").split())

    def cleaned_list(self, sel):
        return [" ".join(t.split()) for t in self.texts(sel)]


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestEmptySearch(_Screens):
    """A busca que não acha nada: a mesma frase em toda tela (a dos 8 apps) e o Limpar embaixo, que traz a lista de volta."""

    def test_agora_caixa_e_investimentos(self):
        self.open_(base(bancos=BANKS, investimentos=INVS, recorrencias=[RECURRING], lancamentos=[entry("l1", "Mercado", 100, "2026-11-01")]))
        for tab, field, action, sentence in (("inicio", "#home-q", "ini-busca-limpar", NOTHING), ("investimentos", "#q", "busca-limpar", NOTHING),
                                        ("caixa", "#cash-q", "cx-busca-limpar", "Nada com esse nome em novembro. Tente outra palavra. Limpar")):
            with self.subTest(tab):
                self.go_to(tab)
                before = self.account("#app .empty-text")
                self.type_in(field, "zzz")
                self.assertEqual(self.cleaned("#app .empty-text"), sentence)
                self.assertEqual(self.js("(b => [b.className, b.querySelectorAll('svg').length])(document.querySelector('#app .empty-text .btn'))"), ["btn out", 1], "o botão de contorno")
                self.click(f'#app .empty-text [data-a="{action}"]')
                self.assertEqual(self.js("(i => [i.value, document.activeElement === i])(document.querySelector(a))", field), ["", True], "o campo limpo e com o foco")
                self.assertEqual(self.account("#app .empty-text"), before)

    def test_nas_configuracoes_e_nas_telas_do_mais(self):
        self.open_(base(bancos=BANKS, investimentos=INVS, recorrencias=[RECURRING]))
        for screen, tab, k, some_one in (("bancos", None, "mais-bancos", ".bank-row"), ("caixa", None, "mais-caixa", "section.card"), ("categorias", None, "mais-categorias", "section.card"),
                                    ("invest", None, "mais-invest", "#indices"), ("beneficios", None, "mais-beneficios", "section.card"), ("config", "opcoes", "config", "section.card")):
            with self.subTest(screen):
                self.go_to_more(screen, tab)
                nothing_val = f'#app [data-busca-nada="{k}"]'
                self.assertFalse(self.pg.locator(nothing_val).is_visible(), "com o campo vazio, a frase não aparece")
                self.type_in(f'#app input[data-busca="{k}"]', "zzz")
                self.assertEqual(self.cleaned(nothing_val), NOTHING)
                self.click(f'{nothing_val} [data-a="busca-x"]')
                self.assertFalse(self.pg.locator(nothing_val).is_visible())
                self.assertEqual(self.js("document.querySelector(a).value", f'#app input[data-busca="{k}"]'), "")
                self.assertTrue(self.pg.locator(f"#app .more-panel {some_one}").first.is_visible(), "a lista volta inteira")

    def test_so_o_filtro_diz_onde_mudar(self):
        self.open_(base(bancos=BANKS, investimentos=INVS[:1]), ui={"tab": "investimentos", "filtro": "terc"})
        self.assertEqual(self.text("#app #inv-carteira .empty-text"), "Nenhum investimento com esse filtro. Escolha outro em Filtros.")


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestScreenTitle(_Screens):
    def test_toda_tela_do_mais_tem_o_icone_do_titulo(self):
        """O título de cada tela do Mais com o ícone da linha dela no menu (a que mudou de nome também)."""
        self.open_(base(bancos=BANKS, investimentos=INVS, recorrencias=[RECURRING]))
        self.go_to("mais")
        rows = self.js("[...document.querySelectorAll('#app .menu-row')].map(b => [b.dataset.v, b.querySelector('b').textContent.trim(), b.querySelector('svg').innerHTML.replace(/<!--.*?-->/g, '')])")
        self.assertIn("Índices e oportunidades", [x[1] for x in rows])
        for screen, name, icon_name in rows:
            with self.subTest(name):
                self.js("(Object.assign(T.S.ui, { tab: 'mais', maisTela: a }), T.render(), true)", screen)
                self.wait()
                self.assertEqual(self.js("(h => [h.textContent.trim(), ((h.querySelector('.more-ic svg') || {}).innerHTML || '').replace(/<!--.*?-->/g, '')])(document.querySelector('#app .header h1'))"), [name, icon_name])


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestWhose(_Screens):
    """A mesma escolha com o mesmo nome (De quem: Todos, Meus, De terceiros) e o mesmo desenho nos Investimentos e nos Gráficos; no
    Filtros, cada grupo com o ícone e o nome."""

    def measure(self):
        return self.js("""(() => { const r = e => e.getBoundingClientRect(), g = [...document.querySelectorAll('#app .filters-body > .g-filter-g')], bs = [...document.querySelectorAll('#app .seg.report-who > button')];
          return { nomes: g.map(x => x.querySelector('.lbl').textContent), icones: g.map(x => x.querySelectorAll('.lbl > svg').length), papel: g.map(x => x.getAttribute('aria-label')),
            botoes: bs.map(b => b.querySelector('span').textContent), altos: [...new Set(bs.map(b => Math.round(r(b).height)))], largos: new Set(bs.map(b => Math.round(r(b).width))).size,
            linhas: new Set(bs.map(b => Math.round(r(b).top))).size, comIcone: bs.every(b => r(b.querySelector('svg')).width > 0), letra: [...new Set(bs.map(b => getComputedStyle(b).fontSize))],
            cortados: bs.filter(b => b.scrollWidth > b.clientWidth + 1).length, passa: document.documentElement.scrollWidth > innerWidth }; })()""")

    def test_o_mesmo_nome_e_o_mesmo_desenho_nas_duas_telas(self):
        d = base(bancos=BANKS, investimentos=INVS, recorrencias=[RECURRING], lancamentos=[entry("l1", "Mercado", 100, "2026-11-01")])
        for wid, rows in ((1280, 1), (390, 3), (320, 3)):
            self.width(wid)
            for screen, ui, names in (("investimentos", {"tab": "investimentos"}, ["De quem", "Banco"]),
                                    ("graficos", {"tab": "mais", "maisTela": "graficos"}, ["Período do caixa", "De quem"])):
                with self.subTest(screen, larg=wid):
                    self.open_(d, ui=ui)
                    m = self.measure()
                    self.assertEqual((m["nomes"], m["papel"], m["icones"]), (names, names, [1] * len(names)))
                    self.assertEqual(m["botoes"], ["Todos", "Meus", "De terceiros"])
                    self.assertEqual((m["linhas"], m["altos"], m["largos"]), (rows, [50], 1), "numa linha no computador; no celular, um embaixo do outro")
                    self.assertEqual((m["comIcone"], m["letra"], m["cortados"], m["passa"]), (True, ["14px"], 0, False))

    def test_as_pessoas_dentro_do_de_quem_e_o_escolhido_ao_lado(self):
        self.open_(base(bancos=BANKS, investimentos=INVS), ui={"tab": "investimentos"})
        self.assertEqual(self.cleaned_list('#app .report-who button'), ["Todos 3", "Meus 1", "De terceiros 2"], "quantos há de cada um")
        self.click('#app [data-a="filtro"][data-v="terc"]')
        self.assertEqual(self.texts('#app .g-filter-g[aria-label="De quem"] [data-a="pessoa-f"]'), ["Todas as pessoas", "Carla", "Davi"])
        self.assertEqual(self.js("(g => Math.round(g.querySelector('.chips').getBoundingClientRect().top - g.querySelector('.seg').getBoundingClientRect().bottom))(document.querySelector('#app .g-filter-g'))"), 8)
        self.click('#filters-invest')
        self.assertIn("· De terceiros · Todos os bancos", self.text("#app .upper-list .grouping-val"))
        self.click('#filters-invest')
        self.assertEqual(self.texts('#app .card.upper-list [data-a="inv-agrupar"]'), ["Banco", "De quem", "Vencimento", "Nenhum"])

    def test_o_relatorio_e_da_casa_toda(self):
        """Nem com os Investimentos filtrados; o De quem fica nos Gráficos e nas listas."""
        car = dict(id="i4", nome="Carro", tipo="bens", valor=40000, indexador="deprecia", taxa=15, data_valor="2026-10-30")
        d = base(bancos=BANKS, investimentos=INVS + [car], recorrencias=[RECURRING], ajustes={"hora_on": True, "hora_valor": 50})
        for wid in (1280, 390, 320):
            self.width(wid)
            for tab, groups, keys, pdf in (("patrimonio", [], ["Detalhar bens"], "relatorio.pdf"), ("graficos", [], ["Apontamento de horas"], "relatorio-graficos.pdf"),
                                             ("ob", ["Mostrar"], [], "relatorio-oportunidades.pdf?mostrar=tudo")):
                with self.subTest(tab, larg=wid):
                    self.open_(d, ui={"tab": "mais", "maisTela": "relatorio", "relAba": tab, "filtro": "terc"})
                    m = self.measure()
                    self.assertEqual((m["nomes"], self.texts("#app .report-tools .line-sw b"), m["passa"]), (groups, keys, False))
                    self.assertNotIn("De quem", self.text("#app"))
                    self.assertEqual(self.js("document.querySelector('#app [data-a=\"rel-pdf\"]').getAttribute('href')"), pdf)
            self.open_(d, ui={"tab": "mais", "maisTela": "graficos"})
            self.assertEqual(self.measure()["botoes"], ["Todos", "Meus", "De terceiros"], "nos Gráficos, continua")

    def test_o_mostrar_do_relatorio_de_beneficios(self):
        self.open_(base(bancos=BANKS, investimentos=INVS), ui={"tab": "mais", "maisTela": "relatorio"})
        self.click('#app [data-a="rel-aba"][data-v="ob"]')
        m = self.measure()
        self.assertEqual((m["nomes"], m["botoes"]), (["Mostrar"], ["Tudo", "Benefícios", "Oportunidades"]))
        self.assertEqual((m["linhas"], m["altos"], m["comIcone"], m["cortados"]), (3, [50], True, 0))


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestNames(_Screens):
    def test_o_que_o_celular_chama_de_invest_e_so_a_aba_dos_investimentos(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.assertIn("Invest", self.texts("#nav button"))
        self.go_to_more("invest")
        self.assertEqual(self.text("#app .header h1"), "Índices e oportunidades")
        for w in (320, 390):
            self.width(w)
            self.assertFalse(self.js("(h => h.scrollWidth > h.clientWidth + 1 || document.documentElement.scrollWidth > innerWidth)(document.querySelector('#app .header h1'))"), w)

    def test_a_despesa_descontada_de_um_recebimento(self):
        """«Como é pago» e «Como pagou» pareciam a mesma pergunta: o campo que liga a despesa a um recebimento diz o que faz."""
        salt = dict(id="r-sal", tipo="receita", descricao="Salário", valor=5000, dia=5, inicio="2026-01", categoria="c-salario")
        self.open_(base(bancos=BANKS, recorrencias=[salt]))
        self.js("(T.openEntry(null, { tipo: 'despesa' }), true)")
        self.wait()
        label_text = [t.split(" ·")[0].strip() for t in self.texts("#sheets .form-field > label, #sheets .form-field > .lbl")]
        self.assertIn("Descontado de", label_text)
        self.assertEqual([t for t in label_text if t.startswith("Como")], ["Como pagou"])
        self.assertEqual(self.js("[...document.querySelectorAll('#lf-linked option')].map(o => o.textContent.trim())"), ["Nenhum recebimento", "Salário (dia 5)"])
        self.js("(T.closeSheet(true), true)")

    def test_trazer_de_mensagem_ou_imagem_e_nenhuma(self):
        self.assertEqual(self.js("['Trazer de mensagem ou imagem', 'Imagens', 'Banco', 'Categoria', 'Quem recebe'].map(T.emptyOf)"), ["Nenhuma", "Nenhuma", "Nenhum", "Sem categoria", "Ninguém"])

    def test_cada_campo_com_o_icone_do_assunto(self):
        """Sem nenhuma palavra conhecida, o campo fica com o lápis: estes têm assunto."""
        r = self.js("['Liquidez', 'Vale para', 'Valor em', 'O que fazer', 'Descontado de', 'Descontos na fonte', 'De quem', 'Valor atual', 'Se cair no fim de semana ou feriado'].map(T.fieldIcon)")
        self.assertEqual(r, ["clock", "mail", "calendar", "list-checks", "percent", "percent", "user", "wallet", "calendar"])
        self.assertTrue(self.js("['clock', 'mail', 'calendar', 'list-checks', 'percent', 'user'].every(n => T.ic(n).includes('<path') || T.ic(n).includes('<circle') || T.ic(n).includes('<rect'))"), "os ícones existem")

    def test_as_frases_da_familia(self):
        sentences = self.js("""(() => { const guarda = console.warn, no_registro = []; console.warn = (...x) => no_registro.push(x.map(String).join(' '));
          try { return [T.micError(Object.assign(new Error('Could not start audio source'), { name: 'AbortError' })), no_registro]; } finally { console.warn = guarda; } })()""")
        self.assertEqual(sentences[0], "Não consegui abrir o microfone. Tente de novo.")
        self.assertEqual(len(sentences[1]), 1)
        self.assertIn("Could not start audio source", sentences[1][0], "o que o navegador disse, em inglês, fica no registro da tela")
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.assertIn("As chaves das Integrações não vão junto.", self.text("#exportar li:nth-child(4)"))
        self.assertNotIn("Remover", self._raw("T.photosFormHTML ? (T.F = { fotos: ['a.jpg'] }, '') : ''"))

    def test_salvar_o_fixo_diz_salvar(self):
        self.open_(base(bancos=BANKS, recorrencias=[RECURRING]))
        self.js("(T.openEntry('v:r-alu:2026-11'), true)")
        self.wait()
        self.assertEqual([t.strip() for t in self.texts("#sheets .dialog-footer .btn")], ["", "Salvar só este mês", "Salvar todos os meses"])
        for w, rows in ((320, 2), (360, 2), (390, 1), (430, 1), (1280, 1)):
            self.width(w)
            self.wait()
            m = self.js("[...document.querySelectorAll('#sheets .dialog-footer .btn')].map(b => (r => [Math.round(r.height), b.scrollWidth > b.clientWidth + 1, b.scrollHeight > b.clientHeight + 1, r.right > innerWidth])(b.getBoundingClientRect()))")
            self.assertEqual({tuple(x) for x in m}, {(50, False, False, False)}, f"{w}: os três com 50 px e o nome inteiro")
            self.assertEqual(self.js("new Set([...document.querySelectorAll('#sheets .dialog-footer .btn')].map(b => Math.round(b.getBoundingClientRect().top))).size"), rows, w)
            self.assertTrue(self.js("[...document.querySelectorAll('#sheets .dialog-footer .btn svg')].every(i => i.getBoundingClientRect().width > 0)"), f"{w}: com o ícone")
        self.js("(T.closeSheet(true), true)")


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestWhatLeaves(_Screens):
    """O Começar do zero, as Versões anteriores e o Apagar banco contam tudo o que muda."""

    def delete_text(self, d):
        self.open_(d, ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.click('[data-a="apagar-tudo"]')
        t = self.text("#sheets .dialog-body")
        self.js("(T.closeSheet(true), true)")
        return t

    def test_apagar_tudo_conta_tudo(self):
        ls = [entry("l1", "Mercado", 100, "2026-11-01"), entry("l2", "Padaria", 20, "2026-11-02"), entry("l3", "Aluguel", 1500, "2026-10-10", recorrencia="r-alu", competencia="2026-10", pulado=True)]
        ben = dict(id="ben1", nome="Sala VIP", tipo="vezes", total=2, renova="ano")
        self.assertEqual(self.delete_text(base(bancos=BANKS, investimentos=INVS, recorrencias=[RECURRING], lancamentos=ls, beneficios=[ben])),
                         "Saem 2 lançamentos, 1 fixo, 3 investimentos, 2 bancos e 1 benefício. Uma cópia fica em Versões anteriores.")
        # quem usa só o Caixa lia «0 investimentos e 0 bancos»
        self.assertEqual(self.delete_text(base(lancamentos=ls[:1])), "Sai 1 lançamento. Uma cópia fica em Versões anteriores.")
        self.assertEqual(self.delete_text(base(bancos=BANKS)), "Saem 2 bancos. Uma cópia fica em Versões anteriores.")
        self.assertEqual(self.delete_text(base()), "Não há nada cadastrado. Uma cópia fica em Versões anteriores.")
        self.assertEqual(self.js("T.whatGoesOut(Object.assign(T.normalize(a), { horas: [{ id: 'h1', data: '2026-11-03', horas: 4 }] }))", base(lancamentos=ls[:2])), "Saem 2 lançamentos e as horas lançadas.")

    def test_versoes_dizem_o_que_tem_dentro(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.js("""(window.__versoes = T.api.versoes, T.api.versoes = async () => [
          { nome: 'a', quando: '2026-11-02T09:00:00', motivo: 'antes-de-importar', lancamentos: 214, investimentos: 7, total: 12345.6 },
          { nome: 'b', quando: '2026-11-01T09:00:00', motivo: 'auto', lancamentos: 1, investimentos: 0, total: 0 },
          { nome: 'c', quando: '2026-10-31T09:00:00', motivo: 'auto', lancamentos: 0, investimentos: 0, total: 0 }], T.openVersions(), true)""")
        self.addCleanup(lambda: self.js("(T.closeSheet(true), T.api.versoes = window.__versoes, true)"))
        self.wait()
        self.assertEqual(self.texts("#sheets .version-row > div > span"), ["214 lançamentos · 7 investimentos · R$ 12.346 · antes de importar", "1 lançamento · automática", "vazia · automática"])

    def test_apagar_o_banco_guarda_o_vencimento_da_fatura(self):
        """As compras da fatura aberta viravam contas atrasadas (valia o dia da compra), e as pagas mudavam de mês no Caixa."""
        ls = [entry("l-liv", "Livro", 80, "2026-10-28", False, conta="k-ana", cartao=True), entry("l-mes", "Mesa", 300, "2026-10-30", False, conta="k-ana", cartao=True, obs="Da sala"),
              entry("l-pag", "Cinema", 50, "2026-09-26", True, conta="k-ana", cartao=True), entry("l-pix", "Feira", 40, "2026-11-01", True, conta="k-ana"),
              entry("l-bet", "Padaria", 12, "2026-11-01", True, conta="k-beto")]
        self.open_(base(bancos=BANKS, investimentos=INVS, recorrencias=[dict(RECURRING, inicio="2026-11")], lancamentos=ls), ui={"tab": "mais", "maisTela": "bancos"})
        before = self.js("['2026-09', '2026-10', '2026-11', '2026-12'].map(m => { const r = T.monthSummary(m); return [r.saiu, r.aSair]; }).concat([[T.cashBalance()]])")
        self.click('[data-a="banco"][data-id="b-azul"]')
        self.click('#sheets [data-a="b-excluir"]')
        self.assertEqual(self.text("#sheets .dialog-body"), "1 investimento, 4 lançamentos e 1 fixo ficam sem banco. Dá para escolher outro depois. "
                         "As compras da fatura aberta viram contas a pagar no vencimento dela.")
        self.click('#sheets [data-a="confirmar"]')
        by = {x["id"]: x for x in self.data()["lancamentos"]}
        self.assertEqual([(by[i]["data"], by[i]["cartao"], by[i]["conta"]) for i in ("l-liv", "l-mes", "l-pag")], [("2026-12-05", False, ""), ("2026-12-05", False, ""), ("2026-11-05", False, "")])
        self.assertEqual([by[i].get("obs", "") for i in ("l-liv", "l-mes", "l-pag", "l-pix")], ["Compra de 28/10/2026", "Da sala · Compra de 30/10/2026", "Compra de 26/09/2026", ""])
        self.assertEqual((by["l-pix"]["data"], by["l-pix"]["conta"], by["l-bet"]["conta"]), ("2026-11-01", "", "k-beto"), "o que não é do cartão fica no dia dele")
        after = self.js("['2026-09', '2026-10', '2026-11', '2026-12'].map(m => { const r = T.monthSummary(m); return [r.saiu, r.aSair]; }).concat([[T.cashBalance()]])")
        self.assertEqual(after, before, "o Caixa de cada mês e o saldo ficam como estavam")
        self.go_to("inicio")
        self.assertNotIn("atrasada", self.screen())

    def test_apagar_o_banco_guarda_o_vencimento_do_fixo_no_cartao(self):
        """O fixo que já caiu na fatura aberta virava conta atrasada, no dia da compra."""
        recurring = dict(id="r-str", tipo="despesa", descricao="Streaming Mais", valor=45, categoria="", conta="k-ana", cartao=True, dia=28, inicio="2026-09", fim=None, obs="")
        paid = dict(entry("l-set", "Streaming Mais", 45, "2026-09-28", True, conta="k-ana", cartao=True, recorrencia="r-str", competencia="2026-09"), fatura="2026-11-05")
        self.open_(base(bancos=BANKS, recorrencias=[recurring], lancamentos=[paid]), ui={"tab": "mais", "maisTela": "bancos"})
        account = "['2026-10', '2026-12'].map(m => { const r = T.monthSummary(m); return [r.saiu, r.aSair]; })"
        before = self.js(account)
        self.click('[data-a="banco"][data-id="b-azul"]')
        self.click('#sheets [data-a="b-excluir"]')
        self.assertEqual(self.text("#sheets .dialog-body"), "1 lançamento e 1 fixo ficam sem banco. Dá para escolher outro depois. "
                         "As compras da fatura aberta viram contas a pagar no vencimento dela.")
        self.click('#sheets [data-a="confirmar"]')
        new_item = [x for x in self.data()["lancamentos"] if x["id"] != "l-set"]
        self.assertEqual([(x["data"], x["competencia"], x["recorrencia"], x["pago"], x["conta"], x["cartao"], x["obs"]) for x in new_item],
                         [("2026-12-05", "2026-10", "r-str", False, "", False, "Compra de 28/10/2026")])
        self.assertEqual(self.js(account)[0], before[0], "outubro não ganha uma conta atrasada")
        self.go_to("inicio")
        self.assertNotIn("atrasada", self.screen())
        self.click('#toast button')
        self.wait()
        self.assertEqual([x["id"] for x in self.data()["lancamentos"]], ["l-set"], "o Desfazer tira o que o apagar lançou")
        self.assertEqual((self.data()["bancos"][0]["id"], self.data()["recorrencias"][0]["conta"]), ("b-azul", "k-ana"))

    def test_apagar_um_banco_sem_nada(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "bancos"})
        self.click('[data-a="banco"][data-id="b-verde"]')
        self.click('#sheets [data-a="b-excluir"]')
        self.assertEqual(self.text("#sheets .dialog-body"), "O banco sai da lista.")
        self.js("(T.closeSheet(true), true)")


if __name__ == "__main__":
    unittest.main()
