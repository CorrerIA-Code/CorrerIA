"""As linhas e os cartões mostram tudo (o nome, de quem é a conta, quando vence e o valor), sem o «…» e sem uma coisa em cima da outra: nas linhas do
Caixa, dos Fixos, dos Avisos e do Resumo, no Caixa do mês, na barra lateral e no título dos Fixos. E os textos do dinheiro: «Faltou» quando sai
mais do que entra, o sinal na frente do R$ e o R$ colado no número.

Dados inventados (Ana, Beto, Banco Azul...); 02/11/2026."""
import unittest

from tests.screen_base import Screen, base, sync_playwright
from services import calc  # noqa: E402

LONG = "Banco Cooperativo dos Servidores do Norte e do Nordeste Paulista"  # 64 letras
BANKS = [
    {"id": "b-azul", "nome": "Banco Azul", "cor": "#56AEFF", "contas": [
        {"id": "k-ana", "pessoa": "Ana", "cartao": True, "fechamento": 5, "vencimento": 12}]},
    {"id": "b-comp", "nome": LONG, "cor": "#4CD3A5", "contas": [{"id": "k-comp", "pessoa": "Beto", "cartao": True, "fechamento": 25, "vencimento": 5}]},
]
NAME = "Mensalidade da escola de música das crianças"


def entry(id, description, value, data, paid=True, kind="despesa", **more):
    return dict(id=id, tipo=kind, descricao=description, valor=value, data=data, pago=paid, categoria=more.pop("categoria", "c-educacao"), **more)


ENTRY_LIST = [
    entry("l-sal", "Salário", 9000, "2026-11-01", kind="receita", categoria="c-salario", conta="k-ana"),
    entry("l-esc", NAME, 1234.56, "2026-11-02", False, conta="k-ana", parcela="8/10"),
    entry("l-cond", "Condomínio", 2680, "2026-11-01", False, conta="k-ana", categoria="c-moradia"),
    entry("l-far", "Farmácia", 90, "2026-10-20", False, conta="k-ana", cartao=True, categoria="c-saude"),
    entry("l-pos", "Posto", 210, "2026-10-28", False, conta="k-ana", cartao=True, categoria="c-transporte"),
    entry("l-liv", "Livraria", 60, "2026-10-10", False, conta="k-comp", cartao=True),
]
RECURRINGS = [
    dict(id="r-sal", tipo="receita", descricao="Salário", valor=119000, dia=5, inicio="2026-01", conta="k-ana", categoria="c-salario"),
    dict(id="r-esc", tipo="despesa", descricao=NAME, valor=1234.56, dia=10, inicio="2026-01", conta="k-comp", cartao=True, categoria="c-educacao"),
]
INVS = [
    dict(id="i-cdb", nome="CDB do " + LONG, tipo="cdb", banco="b-comp", pessoa="Beto", valor=50000, indexador="cdi", taxa=112, vencimento="2026-11-03",
         inicio="2026-01-05", atualizado="2026-10-30"),
    dict(id="i-lci", nome="LCI Azul", tipo="lci", banco="b-azul", pessoa="Ana", valor=8000, indexador="cdi", taxa=95, vencimento="2027-06-01",
         inicio="2026-01-05", atualizado="2026-10-30"),
]

# os textos das linhas que não cabem: cortados pelo «…», ou maiores que a caixa deles
CLIPPED = """(sel) => [...document.querySelectorAll(sel)].filter(e => e.getClientRects().length).filter(e => {
  const c = getComputedStyle(e);
  return (e.scrollWidth > e.clientWidth + 1 && c.display !== 'inline') || (c.textOverflow === 'ellipsis' && c.whiteSpace === 'nowrap'); })
  .map(e => e.textContent.trim().slice(0, 40))"""
# o texto de um elemento em cima do de outro (pelas letras, não pela caixa): [[um, outro]]
ON_TOP = """([linhas, um, outro]) => { const letras = e => { const r = document.createRange(); r.selectNodeContents(e); return [...r.getClientRects()]; };
  return [...document.querySelectorAll(linhas)].filter(l => l.getClientRects().length).flatMap(l => {
    const a = l.querySelector(um), b = l.querySelector(outro); if (!a || !b) return [];
    const bate = letras(a).some(x => letras(b).some(y => x.left < y.right - 1 && y.left < x.right - 1 && x.top < y.bottom - 3 && y.top < x.bottom - 3));
    return bate ? [[a.textContent.trim().slice(0, 30), b.textContent.trim()]] : []; }); }"""


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestRows1192(Screen):
    def width(self, w, h=900):
        self.pg.set_viewport_size({"width": w, "height": h})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
        self.js("(T.render(), true)")
        self.wait()
        self.js("(T.adjustTexts(), true)")

    def box(self, **more):
        self.open_(base(bancos=BANKS, lancamentos=ENTRY_LIST, **more), ui={"tab": "caixa", "descAberto": None})

    def clipped(self, sel):
        return self.pg.evaluate(CLIPPED, sel)

    def on_top(self, rows, one, other):
        return self.pg.evaluate(ON_TOP, [rows, one, other])

    def rectangle(self, sel):
        return self.js(f"(r => ({{x: r.left, y: r.top, w: r.width, h: r.height, d: r.right, b: r.bottom}}))(document.querySelector({sel!r}).getBoundingClientRect())")

    # ---- o Caixa
    def test_as_linhas_do_caixa_inteiras(self):
        self.box()
        for w in (320, 390, 1000, 1280):
            self.width(w)
            self.assertGreaterEqual(self.account("#app .entry"), 5)
            self.assertEqual(self.clipped("#app .entry-t b, #app .entry-t span, #app .entry-d b, #app .cash-group-t b"), [], f"{w} px: nada cortado")
            self.assertEqual(self.on_top("#app .entry", ".entry-t b", ".entry-d b"), [], f"{w} px: o nome fora de cima do valor")
            self.assertEqual(self.on_top("#app .entry", ".entry-t span", ".entry-d .tag"), [], f"{w} px: a frase fora de cima da situação")
            self.assertFalse(self.js("document.documentElement.scrollWidth > innerWidth"), w)
        self.width(390)
        t = self.text('#app .entry[data-id="l-esc"]')
        self.assertIn(NAME, t)
        self.assertIn("Educação · Banco Azul · Ana · parcela 8/10", " ".join(t.split()), "de quem é e qual parcela, sem abrir")

    def test_no_celular_a_frase_passa_por_baixo_do_valor(self):
        self.box()
        self.width(390)
        # sem a situação embaixo do valor (paga), a frase de uma linha só ocupa a largura do nome e do valor
        sentence, value = self.rectangle('#app .entry[data-id="l-sal"] .entry-t > span'), self.rectangle('#app .entry[data-id="l-sal"] .entry-d > b')
        self.assertAlmostEqual(sentence["d"], value["d"], delta=1.5)
        self.assertGreaterEqual(sentence["y"], value["b"] - 4, "embaixo do valor")
        # numa palavra que não cabe ao lado do valor, o valor desce (a palavra não se parte)
        self.width(320)
        name, value = self.rectangle('#app .entry[data-id="l-cond"] .entry-t > b'), self.rectangle('#app .entry[data-id="l-cond"] .entry-d > b')
        self.assertLess(name["h"], 30, "Condomínio numa linha só")
        self.assertTrue(value["y"] >= name["b"] - 2 or value["x"] >= name["x"] + 60)

    def test_uma_coluna_ate_1199_e_duas_dali_em_diante(self):
        self.box()
        columns = "new Set([...document.querySelectorAll('#app .cash-group .cash-it')].map(e => Math.round(e.getBoundingClientRect().left)).filter(Boolean)).size"
        for w, n in ((1000, 1), (1199, 1), (1200, 2), (1280, 2)):
            self.width(w)
            if n == 1:
                self.assertLessEqual(self.js("[...document.querySelectorAll('#app .cash-it')].filter(e => getComputedStyle(e).display !== 'contents').length"), 0, w)
            else:
                self.assertGreaterEqual(self.js(columns), 1, w)
                self.assertEqual(self.js("getComputedStyle(document.querySelector('#app .cash-items')).gridTemplateColumns.split(' ').length"), 2, w)

    # ---- a fatura
    def test_a_fatura_diz_o_banco_e_embaixo_de_quem_e_quando_vence(self):
        self.box()
        fat = '#app .entry.invoice[data-v^="k-ana|"]'
        self.assertEqual(self.text(fat + " .entry-t > b"), "Fatura Banco Azul")
        self.assertEqual(self.text(fat + " .invoice-opener").strip(), "Ana · vence 12/11 · 2 compras")
        self.assertNotIn("toque", self.screen(), "a seta diz que abre")
        turnover = "getComputedStyle(document.querySelector('" + fat + " .invoice-opener svg')).transform"
        self.assertEqual(self.js(f"document.querySelector('{fat}').getAttribute('aria-expanded')"), "false")
        self.assertEqual(self.js(turnover), "none", "fechada, a seta para o lado")
        self.click(fat)
        self.pg.wait_for_timeout(250)
        self.assertEqual(self.js(f"document.querySelector('{fat}').getAttribute('aria-expanded')"), "true")
        self.assertIn("matrix(0, 1, -1, 0", self.js(turnover), "aberta, para baixo")
        # quem ouve a tela sabe de qual cartão é o botão de pagar
        self.assertIn("Banco Azul · Ana", self.js("document.querySelector('#app button.watched[data-a=\"fatura-pagar\"][data-v^=\"k-ana|\"]').getAttribute('aria-label')"))

    # ---- o Agora
    def test_resumo_e_avisos_inteiros(self):
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_LIST, recorrencias=RECURRINGS))
        for w in (320, 390, 1280):
            self.width(w)
            self.assertEqual(self.clipped("#app .hl-v, #app .op-t b, #app .op-t span"), [], f"{w} px")
            self.assertIn("CDB do " + LONG, self.screen(), w)

    def test_o_aviso_que_vence_amanha_mostra_o_valor(self):
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_LIST))
        row = self.js("[...document.querySelectorAll('#app .op')].find(e => /Vence amanhã/.test(e.textContent)).innerText")
        self.assertRegex(row, r"R\$ 5\d\.\d{3}")
        self.assertNotIn("1 dia", row, "«1 dias» repetia o «Vence amanhã»")

    def test_caixa_do_mes_com_o_valor_embaixo_do_nome(self):
        much = [dict(ENTRY_LIST[0], valor=119000), dict(ENTRY_LIST[2], valor=198765, pago=True), dict(ENTRY_LIST[1], valor=43210)]
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=much))
        for w in (320, 390, 1000, 1100, 1280, 1440):
            self.width(w)
            self.assertEqual(self.on_top("#app .cash-view-l", ".cash-view-k", ".cash-view-v"), [], f"{w} px: o valor fora de cima do nome")
            self.assertEqual(self.on_top("#app .cash-view-l", ".cash-view-s", ".cash-view-v"), [], f"{w} px: e da previsão")
            self.assertEqual(self.clipped("#app .cash-view-v"), [], w)
            ent, leaves = self.rectangle("#app .cash-view-l.incoming .cash-view-v"), self.rectangle("#app .cash-view-l.outgoing .cash-view-v")
            if abs(self.rectangle("#app .cash-view-l.incoming")["y"] - self.rectangle("#app .cash-view-l.outgoing")["y"]) < 2:
                self.assertAlmostEqual(ent["y"], leaves["y"], delta=1.5, msg=f"{w} px: os dois na mesma altura")

    # ---- os Fixos
    def test_fixos_o_valor_do_titulo_desce_quando_nao_cabe(self):
        self.open_(base(bancos=BANKS, recorrencias=RECURRINGS))
        self.go_to_more("caixa")
        tit, val = '#app .more-head .more-t > h2', '#app .more-head .more-t > .more-aside'
        self.width(320)
        a, b = self.rectangle(tit), self.rectangle(val)
        self.assertGreaterEqual(b["y"], a["b"] - 4, "em 320, o valor embaixo de Recebimentos")
        self.assertEqual(self.on_top("#app .more-head", "h2", ".more-aside"), [])
        self.assertEqual(self.clipped("#app .op-t b, #app .op-t span, #app .more-head h2"), [])
        self.width(390)
        self.assertEqual(self.on_top("#app .more-head", "h2", ".more-aside"), [])
        self.assertEqual(self.clipped("#app .op-t b, #app .op-t span"), [])
        self.assertIn(NAME, self.screen())
        self.width(1280)
        a, b = self.rectangle(tit), self.rectangle(val)
        self.assertLess(abs((a["y"] + a["b"]) - (b["y"] + b["b"])) / 2, 4, "com espaço, os dois na mesma linha")

    # ---- a barra lateral
    def test_barra_lateral_com_um_banco_de_nome_comprido(self):
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_LIST))
        for w in (1000, 1280, 1920):
            self.width(w)
            side = self.rectangle("#sidebar")
            nums = self.js("[...document.querySelectorAll('#sidebar .sl-num')].map(e => Math.round(e.getBoundingClientRect().right))")
            self.assertGreaterEqual(len(nums), 2)
            self.assertEqual(len(set(nums)), 1, f"{w} px: os valores alinhados")
            self.assertLess(nums[0], side["d"] - 8, f"{w} px: dentro da barra")


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestMoney1192(Screen):
    def test_sinal_na_frente_e_o_zero_sem_sinal(self):
        self.open_(base())
        self.assertEqual(self.js("[T.brl(-5), T.brl(-5, 0), T.brl(-0.001), T.brl(-0.4, 0), T.brl(1234.5), T.brlG(-2200)]"),
                         ["−R$ 5,00", "−R$ 5", "R$ 0,00", "R$ 0", "R$ 1.234,50", "−R$ 2.200"])
        # o servidor escreve igual (o Relatório, o PDF, os avisos e a conversa)
        self.assertEqual([calc.fmt_brl(-5, 2), calc.fmt_brl(-5, 0), calc.fmt_brl(-0.001, 2), calc.fmt_brl(-0.4, 0), calc.fmt_brl(1234.5, 2)],
                         ["−R$ 5,00", "−R$ 5", "R$ 0,00", "R$ 0", "R$ 1.234,50"])
        # com os valores escondidos, nem o sinal aparece
        self.assertEqual(self.js("(T.S.oculto = true, [T.brl(-5), T.brl(5)])"), self.js("[T.brl(5), T.brl(-5)]"))
        self.js("(T.S.oculto = false, true)")

    def test_o_r_cifrao_nao_fica_sozinho_no_fim_da_linha(self):
        self.open_(base())
        self.assertEqual(self._raw("[T.brl(5), T.brl(-5), T.usdRequest(5)]"), ["R$\u00a05,00", "−R$\u00a05,00", self._raw("T.usdRequest(5)")])
        self.assertTrue(self._raw("T.usdRequest(5)").startswith("US$\u00a0"))
        # e o que se cola num campo continua lido como número
        for t in ("R$\u00a01.234,50", "R$ 1.234,50", "1.234,50"):
            self.assertEqual(self.js("T.moneyNum(a)", t), 1234.5, t)
        for t, n in (("1.250", 1250), ("-1.250", -1250), ("0.123", 0.123), ("12.345.678", 12345678), ("7.5", 7.5)):
            self.assertEqual(self.js("T.moneyNum(a)", t), n, "o ponto do milhar, e o das casas de um número menor que 1")
        for t in ("−R$ 50", "-R$ 50", "R$ -50", "−50"):
            self.assertEqual(calc.num_br(t), -50, t)

    def test_faltou_quando_sai_mais_do_que_entra(self):
        missing = [dict(ENTRY_LIST[0], valor=1000), dict(ENTRY_LIST[2], valor=3200, pago=True)]
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=missing))
        self.assertEqual(self.text("#app .cash-view-l.under .cash-view-k").strip(), "Faltou")
        self.assertEqual(self.text("#app .cash-view-l.under .cash-view-v"), "R$ 2.200", "a palavra já diz o sinal")
        self.go_to("caixa")
        self.assertRegex(" ".join(self.screen().split()), r"Faltou R\$ 2\.200")
        self.assertNotIn("Sobrou", self.screen())
        self.click('#app [data-a="cx-modo"][data-v="fluxo"]')
        self.assertRegex(" ".join(self.screen().split()), r"Faltou por mês, em média")
        # e com sobra, como sempre
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=[dict(ENTRY_LIST[0], valor=3200), dict(ENTRY_LIST[2], valor=1000, pago=True)]))
        self.assertEqual((self.text("#app .cash-view-l.under .cash-view-k").strip(), self.text("#app .cash-view-l.under .cash-view-v")), ("Sobrou", "R$ 2.200"))


SALARY = dict(RECURRINGS[0], id="r-sal", valor=5000, descontos=[{"id": "d1", "descricao": "INSS", "valor": 500}])
PLAN_DATA = dict(id="r-plano", tipo="despesa", descricao="Plano de saúde", valor=300, dia=5, inicio="2026-01", conta="k-ana", categoria="c-saude", vinculo="r-sal")
ASSETS = {"ligado": True, "hoje": 12000, "total": 12000, "itens": 7, "perda_ano": 1700, "categorias": [{"id": "eletronicos", "nome": "Eletrônicos", "hoje": 12000, "taxa": 20, "itens": 7}], "comodos": []}
MILES = {"id": "bn-voa", "tipo": "milhas", "nome": "Voa Mais", "pessoa": "Ana", "origem": "", "saldo": 12300, "saldo_em": "2026-10-01", "nivel": "Prata",
          "proximo": {"nivel": "Ouro", "pede": 25000, "tem": 3200, "unidade": "milhas"}, "usos": []}


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestNumbers1192(Screen):
    def test_o_liquido_do_salario_e_um_so(self):
        """Nos Fixos e no Caixa, o que cai na conta: sem os descontos e sem os gastos que saem dele."""
        self.open_(base(bancos=BANKS, recorrencias=[SALARY, PLAN_DATA]))
        self.go_to("caixa")
        self.click('#app [data-a="cx-modo"][data-v="lista"]')
        self.assertIn("2 descontos · líquido R$ 4.200", self.text("#app .desc-tog"))
        self.go_to_more("caixa")
        self.assertEqual(self.text('#fixos-rec .bank-row[data-id="r-sal"] .op-n small'), "líquido R$ 4.200")
        # sem o gasto ligado, só os descontos; sem nada, o valor padrão
        self.open_(base(bancos=BANKS, recorrencias=[SALARY, dict(PLAN_DATA, fim="2026-10")]), ui={"tab": "mais", "maisTela": "caixa"})
        self.assertEqual(self.text('#fixos-rec .bank-row[data-id="r-sal"] .op-n small'), "líquido R$ 4.500", "o gasto que já acabou não conta")
        self.open_(base(bancos=BANKS, recorrencias=[dict(SALARY, descontos=[]), PLAN_DATA]), ui={"tab": "mais", "maisTela": "caixa"})
        self.assertEqual(self.text('#fixos-rec .bank-row[data-id="r-sal"] .op-n small'), "líquido R$ 4.700", "só o gasto ligado")
        self.open_(base(bancos=BANKS, recorrencias=[dict(SALARY, descontos=[])]), ui={"tab": "mais", "maisTela": "caixa"})
        self.assertEqual(self.text('#fixos-rec .bank-row[data-id="r-sal"] .op-n small'), "padrão")

    def test_datas_curtas_com_o_zero(self):
        self.open_(base())
        self.assertEqual(self.js("[T.monthDay('2026-11-05'), T.monthDay('2027-01-31'), T.monthDay('2026-12-09')]"), ["05/11", "31/01", "09/12"])

    def test_valores_escondidos(self):
        """Com o olho fechado some o dinheiro da casa (também o saldo de um benefício); o preço de fora fica."""
        balance = {"id": "bn-loja", "nome": "Saldo da loja", "origem": "", "tipo": "saldo", "total": 75, "moeda": "BRL", "renova": "mes", "desde": "2026-01-20", "usos": []}
        promos = {"ligado": True, "conferindo": False, "atualizado": "2026-11-02T08:01:00-03:00", "aparelhos": ["celular"], "servicos": [], "fora": [], "promocoes": [
            {"id": "p1", "servico": "cine", "nome": "Cine Lua", "url": "https://example.com", "plano": "Padrão", "preco": 9.9, "meses": 0, "normal": 29.9, "ate": "", "quem": "",
             "visto": "2026-11-01", "paga": 29.9}]}
        self.open_(base(bancos=BANKS, recorrencias=[SALARY], beneficios=[balance]), ui={"tab": "inicio"}, promos=promos)
        self.assertIn("Saldo da loja (R$ 75) até", self.screen())
        self.js("(T.S.oculto = true, T.render(), true)")
        self.addCleanup(lambda: self.js("(T.S.oculto = false, true)"))
        screen = " ".join(self.screen().split())
        self.assertIn("Saldo da loja (R$ •••••) até", screen)
        self.assertNotIn("R$ 75", screen)
        self.assertIn("Cine Lua: R$ 9,90 por mês", screen, "o preço da loja não é segredo")
        self.js("(T.S.ui.tab = 'mais', T.S.ui.maisTela = 'beneficios', T.render(), true)")
        screen = " ".join(self.screen().split())
        self.assertIn("R$ 9,90 de R$ 29,90", screen)
        self.assertIn("você paga R$ •••••", screen, "o que a casa paga, sim")
        self.assertIn("restam R$ •••••", screen)

    def test_milhas_com_o_ponto_ao_digitar(self):
        self.open_(base(bancos=BANKS, beneficios=[MILES]), ui={"tab": "mais", "maisTela": "beneficios"})
        self.click('#beneficios .miles-row [data-a="ben-editar"]')
        fields = "['fben-balance', 'fben-asks', 'fben-has'].map(i => document.getElementById(i).value)"
        self.assertEqual(self.js(fields), ["12.300", "25.000", "3.200"])
        self.assertIn("O que se junta", self.sheet_text())
        self.type_in("#fben-balance", "1234567")
        self.assertEqual(self.js(fields)[0], "1.234.567")
        self.click('#sheets [data-a="fben-salvar"]:not([data-mais])')
        self.wait()
        b = self.data()["beneficios"][0]
        self.assertEqual((b["saldo"], b["proximo"]["pede"], b["proximo"]["tem"], b["saldo_em"]), (1234567, 25000, 3200, "2026-11-02"))
        # só abrir e salvar não muda o saldo nem a data dele
        self.click('#beneficios .miles-row [data-a="ben-editar"]')
        self.click('#sheets [data-a="fben-salvar"]:not([data-mais])')
        self.wait()
        self.assertEqual(self.data()["beneficios"][0], b)
        # e o Resgatei
        self.click('#beneficios .miles-row [data-a="ben-usar"]')
        self.type_in("#fben-used", "10500")
        self.assertEqual(self.js("document.getElementById('fben-used').value"), "10.500")
        self.click('#sheets [data-a="fben-usou"]')
        self.wait()
        self.assertEqual(self.data()["beneficios"][0]["usos"][-1]["qtd"], 10500)


if __name__ == "__main__":
    unittest.main()
