"""A área Investimentos da tela (app/www/app.js) num Chromium de verdade: o que a pessoa vê e faz.

Carteira (filtros, cartões, busca), Evolução e Divisão (escopo, horizonte, IR, aporte, gráficos), o que fica guardado e o que começa desligado,
esconder valores, o formulário de investimento (cada tipo e rendimento, erros, editar, duplicar, excluir, imagens), os índices, os vencimentos, os
bens da casa (InventarIA) e a barra lateral do computador. Os cálculos puros (annual_rate, today_value, totais, projetar...) já estão em
tests/test_screen.py; aqui os valores esperados são feitos à mão (com os índices de exemplo: CDI 13,65%, Selic 13,75%, IPCA 4,5%, TR 0,1% a.m.).

Base e ajudantes em tests/screen_base.py (relógio parado em 02/11/2026 10:00, tela de 390 px). Dados inventados. Os testes marcados com
@unittest.expectedFailure ("BUG:...") descrevem o comportamento certo de algo que hoje está errado."""
import base64
import unittest
from decimal import Decimal, ROUND_HALF_UP

from tests.screen_base import Screen, base, spaces, BANKS, INDEX

CDI, SELIC, IPCA, TR = 13.65, 13.75, 4.5, 0.1
TODAY_ISO = "2026-11-02"


# ---------------------------------------------------------------------------------------------------- contas à mão
def rate(indexer, t=0.0):
    """A taxa ao ano, como no DOCS.md ("Rendimento no padrão de mercado")."""
    cdi, selic, ipca, tr, t = CDI / 100, SELIC / 100, IPCA / 100, TR / 100, t / 100
    return {"cdi_pct": cdi * t, "cdi_mais": (1 + cdi) * (1 + t) - 1, "pre": t, "ipca_mais": (1 + ipca) * (1 + t) - 1,
            "selic_mais": (1 + selic) * (1 + t) - 1, "poupanca": (1.005 * (1 + tr)) ** 12 - 1, "estimado": t, "deprecia": -t}.get(indexer, 0.0)


def yields_month(v, r):
    return max(0.0, v * ((1 + r) ** (1 / 12) - 1))


def brl(v, homes=2):
    """Como o app escreve dinheiro: R$ 12.345,67 (ou R$ 12.346 sem centavos)."""
    q = Decimal(repr(v)).quantize(Decimal(1) if homes == 0 else Decimal("0.01"), rounding=ROUND_HALF_UP)
    return "R$ " + f"{q:,.{homes}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def inv(id_, name, value, indexer, rate_=0, **more):
    d = {"id": id_, "nome": name, "valor": value, "indexador": indexer, "taxa": rate_, "data_valor": TODAY_ISO, "tipo": "cdb",
         "banco": "", "liquidez": "vencimento", "vencimento": None, "titular": "meu", "terceiro": "", "obs": ""}
    d.update(more)
    return d


# Todos com o valor de hoje (data_valor = hoje): o valor de hoje é o próprio valor.
CDB = inv("cdb", "CDB Azul 2028", 10000, "cdi_pct", 110, banco="b-azul", vencimento="2028-03-15")
LCI = inv("lci", "LCI Verde", 5000, "cdi_pct", 90, banco="b-verde", tipo="lci", vencimento="2027-06-01", obs="resgatar em março")
TES = inv("tes", "Tesouro Selic", 2000, "selic_mais", 0, banco="b-azul", tipo="tesouro", liquidez="diaria")
DIN = inv("din", "Dinheiro em casa", 300, "parado", tipo="dinheiro", liquidez="diaria")
SAVINGS_ACC = inv("poup", "Poupança do Beto", 1500, "poupanca", banco="b-verde", tipo="poupanca", liquidez="diaria", titular="terceiros", terceiro="Beto")
BOX = inv("cx", "Caixinha da Carla", 800, "cdi_pct", 100, banco="b-azul", tipo="caixinha", liquidez="diaria", titular="terceiros", terceiro="Carla")
INVS = [CDB, LCI, TES, DIN, SAVINGS_ACC, BOX]
# total 19.600 · meus 17.300 (CDB, LCI, Tesouro, Dinheiro) · de terceiros 2.300 (Beto 1.500, Carla 800)
YIELDS = {i["id"]: yields_month(i["valor"], rate(i["indexador"], i["taxa"])) for i in INVS}
# os mesmos com o valor de maio: o valor de hoje já rendeu (para conferir com totais)
OLD_INVS = [dict(i, data_valor="2026-05-04") for i in INVS]

PRE = inv("pre", "CDB Prefixado", 10000, "pre", 12, banco="b-azul")  # 10.000 a 12% a.a. 11.200 em 1 ano, 17.623 em 5

# os bens da casa como o servidor devolve (/api/bens): 7 itens, 12.000 hoje, perdem 1.700 por ano
ASSETS = {"ok": True, "hoje": 12000, "registrado": 15000, "perde_ano": 1700, "n": 7, "versao": "1.17.0",
        "categorias": [{"id": "moveis", "nome": "Móveis", "taxa": 10, "hoje": 7000, "registrado": 9000, "n": 4},
                       {"id": "eletronicos", "nome": "Eletrônicos", "taxa": 20, "hoje": 5000, "registrado": 6000, "n": 3}],
        "comodos": [{"id": "sala", "nome": "Sala", "hoje": 8000, "n": 4}, {"id": "quarto", "nome": "Quarto", "hoje": 4000, "n": 3}]}
# bens em N anos: 7.000 × 0,9^N + 5.000 × 0,8^N
ASSETS_1, ASSETS_5, ASSETS_10 = 7000 * 0.9 + 5000 * 0.8, 7000 * 0.9 ** 5 + 5000 * 0.8 ** 5, 7000 * 0.9 ** 10 + 5000 * 0.8 ** 10

# uma imagem PNG de 1 × 1 pixel
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg==")

SAVE = '[data-a="f-salvar"]:not([data-mais])'


class _InvestScreen(Screen):
    """Ajudantes da área Investimentos."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # sem as animações (janela que sobe, plaquinhas): o Playwright não precisa esperar cada clique "parar de mexer"
        cls.pg.add_style_tag(content="*, *::before, *::after { transition: none !important; animation: none !important; }")

    # A Carteira, a Evolução e a Divisão são seções da mesma tela; os números (stat) são os da seção em uso
    sec = "evolucao"
    SCOPE = {"tudo": "todos", "meu": "meus", "terc": "terc"}  # o «De quem» dos gráficos é o Filtros

    def invest(self, d=None, ui=None, assets=None):
        """Abre o app na aba Invest; ui pode dizer a seção (sec) e o «De quem» dos gráficos (escopo), que viram o Filtros."""
        u = {"tab": "investimentos"}
        u.update(ui or {})
        self.sec = u.pop("sec", "evolucao")
        if "escopo" in u:
            u["filtro"] = self.SCOPE[u.pop("escopo")]
        self.open_(d if d is not None else base(bancos=BANKS, investimentos=INVS), ui=u, assets=assets)

    def no_groups(self):
        """A Carteira sem os grupos (de início, por banco): a ordem de antes, do maior para o menor valor."""
        self.click('#app [data-a="inv-agrupar"][data-v="nenhum"]')

    def names(self):
        """Os nomes dos cartões da Carteira, na ordem da tela (sem o cartão dos bens da casa)."""
        return self.texts('#app .invest:not(.invest-ro) .invest-name')

    def summary(self):
        # A soma dos investimentos só quando ela não é o total do título (com os bens da casa na conta)
        total = '#app .summary-list b'
        return self.text('#app .summary-list span'), self.text(total if self.account(total) else '#inv-carteira > .rot b')

    def stat(self):
        """Os pares de números (Hoje e Em N anos; Total e Rende por mês): [(rótulo, valor, nota)]."""
        return [tuple(x) for x in self.js(f"[...document.querySelectorAll('#app #inv-{self.sec} .stat-duo > div')].map(d => "
                                          "[d.querySelector('span').textContent, d.querySelector('b').textContent, d.querySelector('small')?.textContent || ''])")]

    def comps(self):
        """As linhas da Divisão: [(nome, detalhe, valor, %)]."""
        return [tuple(x) for x in self.js("[...document.querySelectorAll('#app .composition')].map(c => [c.querySelector('.nm b').textContent, "
                                          "c.querySelector('.sub').textContent, [...c.querySelector('.vl').childNodes].find(n => n.nodeType === 3 && n.data.trim()).textContent, c.querySelector('.vl small').textContent])")]

    def mode(self, m):
        """Vai à seção (aberta)."""
        self.sec = m
        if self.js(f"document.getElementById('inv-{m}').classList.contains('folded')"):
            self.click(f'#inv-{m} > .rot')

    def scope(self, e):
        self.click(f'#app [data-a="filtro"][data-v="{self.SCOPE[e]}"]')

    def new_item(self, d=None, ui=None):
        """Abre o Novo investimento pelo Adicionar da aba Invest."""
        self.invest(d if d is not None else base(bancos=BANKS), ui)
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.sheet(), "Novo investimento")

    def edit(self, id_):
        self.click(f'#app .invest[data-id="{id_}"]')
        self.assertEqual(self.sheet(), "Editar investimento")

    def was_saved(self, name=None):
        """O investimento salvo (pelo nome; sem nome, o último)."""
        invs = self.data()["investimentos"]
        return invs[-1] if name is None else next(i for i in invs if i["nome"] == name)

    def visible(self, label):
        """O campo do formulário com esse rótulo está à mostra?"""
        loc = self.pg.locator(f'.page-sheet .form-field:has(> .lbl:text-is("{label}"))')
        return loc.count() > 0 and loc.first.is_visible()

    def tc(self, sel):
        """O texto como está no HTML (sem as maiúsculas do CSS e mesmo dentro de um detalhe fechado), espaços juntados."""
        return self.js("[...document.querySelectorAll(a)].map(e => e.textContent.replace(/\\s+/g, ' ').trim())", sel)

    def scoreboard(self):
        """O placar do Início: o rótulo (aria-label) e as colunas [(rótulo, valor)]."""
        return (spaces(self.pg.get_attribute(".scoreboard-num", "aria-label")),
                [tuple(x) for x in self.js("[...document.querySelectorAll('.scoreboard-cols > div')].map(d => [...d.children].map(c => c.textContent))")])

    def stored_ui(self):
        return self.js("JSON.parse(localStorage.getItem('gerencia.ui') || '{}')")

    def fits(self, sel):
        """Nenhum número cortado: a largura do texto cabe na caixa."""
        return self.js("[...document.querySelectorAll(a)].every(e => e.scrollWidth <= e.clientWidth + 1)", sel)


# ---------------------------------------------------------------------------------------------------------------
class TestWallet(_InvestScreen):
    def test_sem_investimentos_mostra_como_comecar(self):
        self.invest(base(bancos=BANKS))
        self.assertIn("Nenhum investimento.", self.text("#app .empty-text"))
        self.assertEqual(self.account("#q"), 0, "sem busca nem abas sem investimentos")
        self.click('#app [data-a="novo-inv"]')
        self.assertEqual(self.sheet(), "Novo investimento")

    def test_numeros_do_topo_batem_com_totais(self):
        """O total da Carteira em Todos, Meus e Terceiros e o placar do Início são os de totais (valores que já renderam)."""
        self.invest(base(bancos=BANKS, investimentos=OLD_INVS))
        t = self.js("T.totalsList()")
        self.assertGreater(t["meu"], 17300, "os valores de maio já renderam")
        for filter_sel, k, n in (("todos", "total", 6), ("meus", "meu", 4), ("terc", "terc", 2)):
            with self.subTest(filtro=filter_sel):
                self.click(f'#app [data-a="filtro"][data-v="{filter_sel}"]')
                txt, total = self.summary()
                self.assertEqual(total, brl(t[k], 0))
                self.assertTrue(txt.startswith(f"{n} investimentos · rende ≈ "), txt)
        self.go_to("inicio")
        self.assertEqual(spaces(self.pg.get_attribute(".scoreboard-num", "aria-label")), f"Patrimônio de {brl(t['meu'], 0)}", "o patrimônio é só o seu")
        self.assertEqual(self.account('#app .card:has-text("Dinheiro de terceiros")'), 0, "o dinheiro de terceiros fica no Invest, fora do Início")

    def test_filtros_todos_meus_e_terceiros(self):
        self.invest()
        self.no_groups()
        self.assertEqual(self.tc('#app [data-a="filtro"]'), ["Todos 6", "Meus 4", "De terceiros 2"])
        self.assertEqual(self.names(), ["CDB Azul 2028", "LCI Verde", "Tesouro Selic", "Poupança do Beto", "Caixinha da Carla", "Dinheiro em casa"],
                         "do maior para o menor valor")
        self.assertEqual(self.summary(), (f"6 investimentos · rende ≈ {brl(sum(YIELDS.values()), 0)}/mês", "R$ 19.600"))
        self.click('#app [data-a="filtro"][data-v="meus"]')
        self.assertEqual(self.names(), ["CDB Azul 2028", "LCI Verde", "Tesouro Selic", "Dinheiro em casa"])
        self.assertEqual(self.summary()[1], "R$ 17.300")
        self.click('#app [data-a="filtro"][data-v="terc"]')
        self.assertEqual(self.names(), ["Poupança do Beto", "Caixinha da Carla"])
        self.assertEqual(self.summary()[1], "R$ 2.300")
        self.assertEqual(self.tc('#app [data-a="filtro"].on'), ["De terceiros 2"])
        # O Filtros num cartão, com a borda dos cartões
        self.assertEqual(self.pg.locator("#app > .card.upper-list > .grouping.filters").count(), 1)  # (o Horizonte, outro, dentro da Evolução)
        self.assertEqual(self.pg.evaluate("getComputedStyle(document.querySelector('#app .card.upper-list')).borderTopStyle"), "solid")

    def test_filtro_por_pessoa(self):
        self.invest()
        self.no_groups()
        self.click('#app [data-a="filtro"][data-v="terc"]')
        self.assertEqual(self.texts('#app [data-a="pessoa-f"]'), ["Todas as pessoas", "Beto", "Carla"])
        self.click('#app [data-a="pessoa-f"][data-v="Carla"]')
        self.assertEqual(self.names(), ["Caixinha da Carla"])
        self.assertEqual(self.summary()[1], "R$ 800")
        self.click('#app [data-a="filtro"][data-v="todos"]')
        self.click('#app [data-a="filtro"][data-v="terc"]')
        self.assertEqual(self.names(), ["Poupança do Beto", "Caixinha da Carla"], "trocar o filtro esquece a pessoa")
        self.assertEqual(self.text('#app [data-a="pessoa-f"].on'), "Todas as pessoas")
        # com uma pessoa só, não há o que escolher
        self.invest(base(bancos=BANKS, investimentos=[CDB, SAVINGS_ACC]), ui={"filtro": "terc"})
        self.assertEqual(self.account('#app [data-a="pessoa-f"]'), 0)

    def test_filtro_por_banco(self):
        self.invest()
        self.no_groups()
        self.assertEqual(self.texts('#app [data-a="banco-f"]'), ["Todos os bancos", "Banco Azul", "Banco Verde", "Sem banco"])
        self.click('#app [data-a="banco-f"][data-v="b-verde"]')
        self.assertEqual(self.names(), ["LCI Verde", "Poupança do Beto"])
        self.assertEqual(self.summary()[1], "R$ 6.500")
        self.click('#app [data-a="filtro"][data-v="terc"]')
        self.assertEqual(self.names(), ["Poupança do Beto"], "o banco vale junto com Terceiros")
        self.click('#app [data-a="banco-f"]:text-is("Todos os bancos")')
        self.assertEqual(self.names(), ["Poupança do Beto", "Caixinha da Carla"])

    # (era bug)
    def test_filtro_sem_banco_mostra_so_os_sem_banco(self):
        self.invest()
        self.click('#app [data-a="banco-f"]:text-is("Sem banco")')
        self.assertEqual(self.names(), ["Dinheiro em casa"], "só o que não tem banco")
        self.assertEqual(self.text('#app [data-a="banco-f"].on'), "Sem banco", "o chip fica marcado")

    def test_cartao_mostra_nome_valor_banco_taxa_dono_e_vencimento(self):
        self.invest()
        c = '#app .invest[data-id="cdb"]'
        self.assertEqual(self.text(c + " .invest-name"), "CDB Azul 2028")
        self.assertEqual(self.text(c + " .invest-value"), "R$ 10.000,00")
        self.assertEqual(self.text(c + " .invest-meta"), "Banco Azul · Ana · CDB", "o Banco Azul tem a Ana e o Beto: de quem é a conta (1.52)")
        self.assertEqual(self.texts(c + " .tag"), ["110% do CDI", "Meu", "Vence 15/03/2028"])
        self.assertEqual(self.texts(c + " .invest-footer span"), [f"≈ {brl(YIELDS['cdb'])} por mês", "valor de 02/11"])
        self.assertEqual(self.js("getComputedStyle(document.querySelector(a)).getPropertyValue('--c').trim()", c), "#56AEFF", "a cor do banco")

    def test_etiqueta_de_liquidez(self):
        self.invest(base(bancos=BANKS, investimentos=[
            TES, inv("venc", "CDB sem data", 900, "pre", 12, banco="b-azul"),
            inv("velho", "CDB vencido", 800, "pre", 12, banco="b-azul", vencimento="2026-10-01"), DIN,
            inv("moto", "Moto", 7000, "deprecia", 15, tipo="bens", categoria_bem="veiculos", liquidez="diaria")]))
        cases = {"tes": ["Liquidez diária"], "venc": ["No vencimento"], "velho": ["Venceu 01/10/2026"], "din": [], "moto": []}
        for id_, liq in cases.items():
            with self.subTest(id_):
                tags = self.texts(f'#app .invest[data-id="{id_}"] .tag')[2:]
                self.assertEqual(tags, liq)
        self.assertEqual(self.account('#app .invest[data-id="velho"] .tag.warning'), 1, "vencido em destaque")
        self.assertEqual(self.text('#app .invest[data-id="din"] .invest-meta'), "Em espécie")
        self.assertEqual(self.text('#app .invest[data-id="din"] .invest-footer span'), "Não rende")

    def test_valor_desatualizado_fica_em_vermelho(self):
        self.invest(base(bancos=BANKS, investimentos=[
            inv("velho", "CDB antigo", 1000, "pre", 12, data_valor="2025-08-01"), inv("novo", "CDB recente", 1000, "pre", 12, data_valor="2026-10-20"),
            inv("parado", "Cofre", 1000, "parado", data_valor="2025-08-01", tipo="dinheiro")]))
        data = lambda i: self.pg.locator(f'#app .invest[data-id="{i}"] .invest-footer span').nth(1)
        self.assertEqual(data("velho").inner_text(), "valor de 01/08/25", "de outro ano, com o ano")
        self.assertEqual(data("novo").inner_text(), "valor de 20/10")
        color = lambda i: data(i).get_attribute("style") or ""
        self.assertIn("danger", color("velho"), "mais de 2 meses sem atualizar")
        self.assertNotIn("danger", color("novo"))
        self.assertNotIn("danger", color("parado"), "dinheiro parado não precisa atualizar")


# ---------------------------------------------------------------------------------------------------------------
class TestWalletGroupBy1157(_InvestScreen):
    """O Agrupar por no cartão do Filtros; cada grupo um cartão que fecha, com a soma; o Abrir tudo no título da Carteira."""

    def groups(self):
        return [tuple(x) for x in self.js("[...document.querySelectorAll('#inv-carteira .invest-group > .cash-group-h')].map(h => "
                                          "[h.querySelector('.cash-group-t b').textContent, h.querySelector('.cash-group-t span').textContent])")]

    def of_group(self, name, sel):
        return self.js("(([n, s]) => [...[...document.querySelectorAll('#inv-carteira .invest-group')].find(g => g.querySelector('.cash-group-t b').textContent === n)"
                       ".querySelectorAll(s)].map(e => e.textContent.trim()))(a)", [name, sel])

    def test_por_banco_quem_e_nenhum(self):
        self.invest(ui={"sec": "carteira"})
        self.assertEqual(self.tc('#app .card.upper-list [data-a="inv-agrupar"]'), ["Banco", "De quem", "Vencimento", "Nenhum"])
        self.assertEqual(self.tc('#app [data-a="inv-agrupar"].on'), ["Banco"], "de início, por banco")
        self.assertEqual(self.groups(), [("Banco Azul", "3 investimentos"), ("Banco Verde", "2 investimentos"), ("Sem banco", "1 investimento")])
        self.assertEqual(self.of_group("Banco Azul", ".cash-group-v"), ["R$ 12.800"], "a soma do grupo")
        self.assertEqual(self.names(), ["CDB Azul 2028", "Tesouro Selic", "Caixinha da Carla", "LCI Verde", "Poupança do Beto", "Dinheiro em casa"])
        self.click('#app [data-a="inv-agrupar"][data-v="quem"]')
        self.assertEqual(self.groups(), [("Meus", "4 investimentos"), ("Beto", "1 investimento"), ("Carla", "1 investimento")])
        self.assertEqual(self.js("JSON.parse(localStorage.getItem('gerencia.agrupar')).invest"), "quem", "o aparelho lembra")
        # No Nenhum, a Carteira toda num grupo só, Investimentos, com quantos e a soma, e o Abrir tudo no título da Carteira
        self.click('#app [data-a="inv-agrupar"][data-v="nenhum"]')
        self.assertEqual(self.groups(), [("Investimentos", "6 investimentos")])
        self.assertEqual(self.of_group("Investimentos", ".cash-group-v"), [self.text("#inv-carteira > .rot > b")], "a soma é a da Carteira")
        self.assertEqual(self.names(), ["CDB Azul 2028", "LCI Verde", "Tesouro Selic", "Poupança do Beto", "Caixinha da Carla", "Dinheiro em casa"])
        b = "#inv-carteira > .rot > .fold-all-button.dt-rot"
        self.pg.wait_for_selector(b + ":not([hidden])")
        self.click(b)
        self.pg.wait_for_function("document.querySelectorAll('#inv-carteira .invest-group.is-closed').length === 1")
        self.assertEqual(self.names(), [], "fechado, sem os cartões")
        self.assertIn("nenhum:todos", self.js("JSON.parse(localStorage.getItem('gerencia.inv-grupos'))"), "o aparelho lembra")
        self.click('#inv-carteira [data-a="inv-grupo"][data-v="nenhum:todos"]')
        self.assertEqual(len(self.names()), 6)

    def test_por_vencimento(self):
        invs = INVS + [inv("v1", "CDB Vencido", 100, "pre", 10, vencimento="2026-10-01"), inv("v2", "LCA Novembro", 200, "pre", 10, vencimento="2026-11-20"),
                       inv("v3", "CDB Dezembro", 300, "pre", 10, vencimento="2026-12-10")]
        self.invest(base(bancos=BANKS, investimentos=invs), ui={"sec": "carteira"})
        self.click('#app [data-a="inv-agrupar"][data-v="vencimento"]')
        self.assertEqual([g[0] for g in self.groups()], ["Venceu", "Este mês", "Mês que vem", "Nos próximos 12 meses", "Mais tarde", "Sem vencimento"])
        self.assertEqual(self.of_group("Nos próximos 12 meses", ".invest-name"), ["LCI Verde"])
        self.assertEqual(self.of_group("Venceu", ".invest-name"), ["CDB Vencido"])
        self.assertEqual(self.of_group("Mês que vem", ".invest-name"), ["CDB Dezembro"])

    def test_os_grupos_fecham_e_o_abrir_tudo_no_titulo(self):
        self.invest(ui={"sec": "carteira"})
        b = "#inv-carteira > .rot > .fold-all-button.dt-rot"
        self.pg.wait_for_selector(b + ":not([hidden])")
        self.assertEqual(self.pg.get_attribute(b, "aria-label"), "Fechar tudo")
        self.click('#inv-carteira [data-a="inv-grupo"][data-v="banco:b-verde"]')
        self.assertEqual(self.tc("#inv-carteira .invest-group.is-closed .cash-group-t b"), ["Banco Verde"])
        self.assertEqual(len(self.names()), 4, "fechado, sem os cartões")
        self.click(b)
        self.pg.wait_for_function("document.querySelectorAll('#inv-carteira .invest-group:not(.is-closed)').length === 0")
        self.assertFalse(self.js("document.getElementById('inv-carteira').classList.contains('folded')"), "o toque no botão não fecha a Carteira")
        self.assertEqual(self.pg.get_attribute(b, "aria-label"), "Abrir tudo")
        self.click(b)
        self.pg.wait_for_function("document.querySelectorAll('#inv-carteira .invest-group.is-closed').length === 0")
        self.assertEqual(len(self.names()), 6)


class TestSearch(_InvestScreen):
    def test_busca_por_nome_banco_pessoa_tipo_e_observacao(self):
        self.invest()
        cases = {"azul 2028": ["CDB Azul 2028"], "2028 cdb": ["CDB Azul 2028"], "beto poupança": ["Poupança do Beto"], "verde": ["LCI Verde", "Poupança do Beto"], "carla": ["Caixinha da Carla"],
                 "Tesouro": ["Tesouro Selic"], "poupança": ["Poupança do Beto"], "março": ["LCI Verde"], "CDB": ["CDB Azul 2028"]}
        for q, awaited in cases.items():
            with self.subTest(q=q):
                self.fill_in("#q", q)
                self.assertEqual(self.names(), awaited)
                self.assertTrue(self.summary()[0].startswith(f"{len(awaited)} investimento"))

    # (era bug)
    def test_busca_sem_acento(self):
        self.invest()
        self.fill_in("#q", "poupanca")
        self.assertEqual(self.names(), ["Poupança do Beto"])
        self.fill_in("#q", "marco")
        self.assertEqual(self.names(), ["LCI Verde"], "a observação também")

    def test_digitar_na_busca_filtra_a_carteira(self):
        self.invest()
        self.pg.click("#q")
        self.pg.keyboard.type("cdb")
        self.wait()
        self.assertEqual(self.names(), ["CDB Azul 2028"])
        self.assertEqual((self.js("document.activeElement.id"), self.pg.input_value("#q")), ("q", "cdb"), "o cursor continua na busca")

    def test_limpar_a_busca(self):
        self.invest()
        self.fill_in("#q", "verde")
        self.click('#app [data-a="busca-limpar"]')
        self.assertEqual(len(self.names()), 6)
        self.assertEqual((self.pg.input_value("#q"), self.js("document.activeElement.id")), ("", "q"))
        self.fill_in("#q", "verde")
        self.pg.press("#q", "Escape")
        self.wait()
        self.assertEqual((self.js("T.S.ui.busca"), len(self.names())), ("", 6), "Esc também limpa")

    def test_busca_dentro_do_filtro(self):
        self.invest(ui={"filtro": "meus"})
        self.fill_in("#q", "azul")
        self.assertEqual(self.names(), ["CDB Azul 2028", "Tesouro Selic"], "a Caixinha da Carla é do Banco Azul, mas de terceiros")
        self.fill_in("#q", "carla")
        self.assertIn("Nada com esse nome. Tente outra palavra.", self.text("#app .empty-text"))


# ---------------------------------------------------------------------------------------------------------------
class TestEvolution(_InvestScreen):
    def test_hoje_de_cada_escopo_bate_com_totais(self):
        """O «De quem» dos gráficos é o Filtros (Todos, Meus e Terceiros), sem uma escolha só deles."""
        self.invest(base(bancos=BANKS, investimentos=OLD_INVS))
        self.assertEqual(self.account('#app [data-k="gEscopo"]'), 0)
        t = self.js("T.totalsList()")
        for esc, k in (("tudo", "total"), ("meu", "meu"), ("terc", "terc")):
            with self.subTest(esc):
                self.scope(esc)
                self.assertEqual(self.stat()[0][:2], ("Hoje", brl(t[k], 0)))

    def test_em_n_anos_bate_com_a_conta(self):
        self.invest(base(bancos=BANKS, investimentos=[PRE]), ui={"sec": "evolucao", "gAnos": 5})
        self.assertEqual(self.stat(), [("Hoje", "R$ 10.000", ""), ("Em 5 anos", brl(10000 * 1.12 ** 5, 0), "+R$ 7.623 de rendimento")])
        self.assertIn("rendimento médio de 12% a.a.", self.text("#app .note-text"))
        self.assertIn("CDI 13,65%, IPCA 4,5%", self.text("#app .note-text"))

    def test_horizonte_de_1_2_5_e_10_anos(self):
        self.invest(base(bancos=BANKS, investimentos=[PRE]), ui={"sec": "evolucao"})
        self.assertEqual(self.texts('#app [data-k="gAnos"]'), ["1 ano", "2 anos", "5 anos", "10 anos"])
        for years, label_text in ((1, "Em 1 ano"), (2, "Em 2 anos"), (10, "Em 10 anos")):
            with self.subTest(anos=years):
                self.click(f'#app [data-k="gAnos"][data-v="{years}"]')
                self.assertEqual(self.stat()[1][:2], (label_text, brl(10000 * 1.12 ** years, 0)))
                self.assertEqual(self.account("#app .table tbody tr"), years, "uma linha por ano na tabela")
                self.assertEqual(self.text('#app [data-k="gAnos"].on'), "1 ano" if years == 1 else f"{years} anos")

    def test_horizonte_outro(self):
        self.invest(base(bancos=BANKS, investimentos=[PRE]), ui={"sec": "evolucao"})
        self.click('#app [data-a="g-anos-outro"]')
        self.assertEqual(self.sheet(), "Horizonte da projeção")
        self.assertEqual(self.texts('.page-sheet [data-a="g-anos-pre"]'), ["3 anos", "15 anos", "20 anos", "25 anos", "30 anos", "40 anos"])
        self.assertEqual(self.pg.input_value("#horizon-years"), "20", "começa em 20 quando o de agora é um dos fixos")
        self.click('.page-sheet [data-a="g-anos-pre"][data-v="30"]')
        self.assertIsNone(self.sheet())
        self.assertEqual(self.text('#app [data-a="g-anos-outro"]'), "30 anos")
        self.assertEqual(self.stat()[1][:2], ("Em 30 anos", brl(10000 * 1.12 ** 30, 0)))
        self.assertEqual(self.account("#app .table tbody tr"), 30)
        # de novo: abre com o de agora; digitar e Enter
        self.click('#app [data-a="g-anos-outro"]')
        self.assertEqual(self.pg.input_value("#horizon-years"), "30")
        self.pg.fill("#horizon-years", "7")
        self.pg.press("#horizon-years", "Enter")
        self.wait()
        self.assertIsNone(self.sheet())
        self.assertEqual(self.stat()[1][0], "Em 7 anos")
        self.assertEqual(self.stored_ui().get("gAnos"), 7, "o horizonte fica guardado")

    def test_horizonte_outro_fora_da_faixa_nao_muda(self):
        self.invest(base(bancos=BANKS, investimentos=[PRE]), ui={"sec": "evolucao", "gAnos": 5})
        self.click('#app [data-a="g-anos-outro"]')
        for v in ("0", "101", "", "abc"):  # Campo de texto; o que não é dígito sai ao digitar
            with self.subTest(v=v):
                self.pg.fill("#horizon-years", v)
                self.click('.page-sheet [data-a="g-anos-ok"]')
                self.assertEqual(self.notice(), "Escolha de 1 a 100 anos.")
                self.assertEqual(self.sheet(), "Horizonte da projeção", "a janela fica aberta")
                self.assertEqual(self.js("T.S.ui.gAnos"), 5)
        # Campo de texto, sem as setas do navegador; o que não é dígito sai ao digitar
        self.assertEqual(self.js("(e => [e.type, e.inputMode])(document.querySelector('#horizon-years'))"), ["text", "numeric"])
        self.pg.fill("#horizon-years", "")
        self.pg.type("#horizon-years", "-3a")
        self.assertEqual(self.pg.input_value("#horizon-years"), "3")

    def test_descontar_imposto_de_renda(self):
        """CDB de 10.000 a 12% por 1 ano: 1.200 de rendimento, 17,5% de IR (mais de 360 dias) = 10.990. LCI é isenta:."""
        lci = dict(PRE, id="lci", nome="LCI Prefixada", tipo="lci")
        self.invest(base(bancos=BANKS, investimentos=[PRE, lci]), ui={"sec": "evolucao", "gAnos": 1})
        self.assertEqual(self.stat()[1][:2], ("Em 1 ano", "R$ 22.400"))
        self.assertEqual(self.account('#app [data-k="gIR"].on'), 0, "começa desligado")
        self.click('#app [data-k="gIR"]')
        self.assertEqual(self.stat()[1], ("Em 1 ano, líquido", "R$ 22.190", "+R$ 2.190 de rendimento"))
        self.assertEqual(self.account('#app [data-k="gIR"].on'), 1)
        self.click('#app [data-k="gIR"]')
        self.assertEqual(self.stat()[1][:2], ("Em 1 ano", "R$ 22.400"))

    def test_aporte_por_mes_entra_na_projecao_so_do_meu(self):
        ap = {"id": "ap1", "tipo": "despesa", "aporte": True, "descricao": "Aporte", "valor": 500, "dia": 6, "inicio": "2026-01", "categoria": "c-investimentos"}
        self.invest(base(bancos=BANKS, investimentos=[PRE, SAVINGS_ACC], recorrencias=[ap]), ui={"sec": "evolucao", "escopo": "meu", "gAnos": 1})
        self.assertEqual(self.texts("#app .contribution-info > *"), ["R$ 500,00", "Todo dia 6."])
        self.assertEqual(self.texts("#app .btns-2 .btn"), ["Mudar o aporte", "Outro aporte"])
        f = 1.12 ** (1 / 12)
        with_contribution = 11200 + 500 * (f ** 12 - 1) / (f - 1)  # 12 aportes de 500 rendendo 12% a.a.
        self.assertEqual(self.stat()[1], ("Em 1 ano", brl(with_contribution, 0), f"+{brl(with_contribution - 16000, 0)} de rendimento"))
        self.assertIn("Investido + aportes", self.text("#app .leg"))
        self.scope("terc")
        self.assertIn("Aportes contam só nos seus investimentos.", self.text("#app #inv-aporte"))
        self.assertEqual(self.stat()[1][1], brl(1500 * (1 + rate("poupanca")), 0), "o dinheiro de terceiros sem aporte")
        self.assertNotIn("Investido + aportes", self.text("#app .leg"))

    def test_1_148_horizonte_no_alto_e_o_aporte_numa_secao(self):
        ap = {"id": "ap1", "tipo": "despesa", "aporte": True, "descricao": "Aporte", "valor": 500, "dia": 6, "inicio": "2026-01", "categoria": "c-investimentos"}
        self.invest(base(bancos=BANKS, investimentos=[PRE, SAVINGS_ACC], recorrencias=[ap]), ui={"gAnos": 1})
        first = self.js("document.querySelector('#inv-evolucao > .rot').nextElementSibling.className")
        self.assertIn("upper-list", first, "o cartão do Horizonte logo depois do título")
        self.assertEqual(self.text('#filters-horizonte'), "Horizonte")
        self.assertEqual(self.account('#inv-evolucao .card.upper-list .filters-body .chips.c5 .chip'), 5)
        self.assertEqual(self.account('#inv-evolucao .ctrl'), 0, "o Horizonte de antes, embaixo do gráfico, saiu")
        top = self.js("[document.querySelector('#inv-evolucao .card.upper-list').getBoundingClientRect().bottom, document.querySelector('#ch-evo').getBoundingClientRect().top]")
        self.assertLess(top[0], top[1], "o Horizonte acima do gráfico")
        # fechado, o escolhido ao lado do nome (o aparelho lembra)
        self.click('#filters-horizonte')
        self.assertEqual(self.text('#inv-evolucao .grouping-val'), "· 1 ano")
        self.assertEqual(self.account('#inv-evolucao .chips.c5'), 0)
        self.click('#filters-horizonte')
        self.click('#app [data-a="g"][data-k="gAnos"][data-v="5"]')
        self.assertEqual(self.stat()[1][0], "Em 5 anos")
        # o Aporte por mês, a seção logo embaixo da Evolução
        ids = self.js("[...document.querySelectorAll('#app section.card.invest-sec')].map(c => c.id)")
        self.assertEqual(ids.index("inv-aporte"), ids.index("inv-evolucao") + 1)
        self.assertEqual(self.text('#inv-aporte > .rot .rot-t'), "Aporte por mês")
        self.assertEqual(self.texts("#inv-aporte .contribution-info > *"), ["R$ 500,00", "Todo dia 6."])
        self.assertEqual(self.account('#inv-evolucao [data-a^="aporte-"]'), 0, "nada do aporte dentro da Evolução")
        # a Divisão: o Agrupar por no mesmo cartão do filtro
        self.assertEqual(self.account('#inv-divisao > .card.upper-list > .grouping #grouping-divisao'), 1)

    def test_sem_aporte_oferece_cadastrar(self):
        self.invest(base(bancos=BANKS, investimentos=[PRE]), ui={"sec": "evolucao"})
        self.assertIn("Nenhum. Cadastre uma conta a pagar do tipo Aporte, todo mês.", self.text("#app #inv-aporte"))
        self.click('#app [data-a="aporte-novo"]')
        self.assertEqual(self.sheet(), "Novo aporte")

    def contribution_bars(self):
        """[mês, [(altura, opacidade)...]] de cada barra do gráfico do Aporte por mês, pela ordem dos meses."""
        return self.js("""(() => { const s = document.querySelector('#inv-aporte svg.g-svg'); if (!s) return null;
          const meses = [...s.querySelectorAll('text')].filter(t => t.getAttribute('text-anchor') === 'middle' && /^[a-zç]{3}$/.test(t.textContent));
          return meses.map(t => { const x = +t.getAttribute('x');
            return [t.textContent, [...s.querySelectorAll('rect')].filter(r => Math.abs(+r.getAttribute('x') + +r.getAttribute('width') / 2 - x) < 1)
              .map(r => [Math.round(+r.getAttribute('height')), r.getAttribute('opacity') || '1'])]; }); })()""")

    def test_1_177_aporte_por_mes_num_grafico(self):
        ap = {"id": "ap1", "tipo": "despesa", "aporte": True, "descricao": "Aporte", "valor": 500, "dia": 6, "inicio": "2026-08", "categoria": "c-investimentos"}
        paid_items = [{"id": f"apl-{m}", "tipo": "despesa", "aporte": True, "recorrencia": "ap1", "competencia": f"2026-{m}", "descricao": "Aporte", "valor": 500, "data": f"2026-{m}-06",
                  "pago": True, "categoria": "c-investimentos"} for m in ("08", "09")]
        loose = {"id": "apl-x", "tipo": "despesa", "aporte": True, "descricao": "Aporte: CDB Prefixado", "valor": 300, "data": "2026-09-20", "pago": True,
                  "categoria": "c-investimentos"}
        self.invest(base(bancos=BANKS, investimentos=[PRE], recorrencias=[ap], lancamentos=paid_items + [loose]))
        self.assertEqual(self.texts("#inv-aporte .contribution-info > *"), ["R$ 500,00", "Todo dia 6."], "o valor do aporte fixo continua no alto")
        self.assertEqual(self.js("document.querySelector('#inv-aporte svg.g-svg').getAttribute('aria-label')"),
                         "Aporte de cada mês: ago, R$ 500 (aplicado R$ 500); set, R$ 800 (aplicado R$ 800); out, R$ 500 (a aplicar R$ 500); nov, R$ 500 (a aplicar R$ 500)",
                         "quem não vê o gráfico ouve os números dele")
        b = self.contribution_bars()
        self.assertEqual([m for m, _ in b], ["ago", "set", "out", "nov"], "do primeiro mês com aporte até o de agora")
        ago, set_, out, nov = [x for _, x in b]
        self.assertEqual(len(ago), 1, "agosto, aplicado")
        self.assertEqual(ago[0][1], "1")
        self.assertGreater(set_[0][0], ago[0][0], "setembro com o aporte avulso: 800")
        self.assertEqual([o for _, o in out], ["0.45"], "outubro, a aplicar: mais claro")
        self.assertEqual([o for _, o in nov], ["0.45"])
        self.assertEqual(self.texts("#inv-aporte .leg span"), ["Aplicado", "A aplicar", "Aporte fixo"])
        self.assertEqual(self.js("[...document.querySelectorAll('#inv-aporte svg line[stroke-dasharray]')].length"), 1, "a linha tracejada do aporte fixo")
        self.assertIn("R$ 500", self.js("document.querySelector('#inv-aporte svg.g-svg').textContent"), "o valor na linha")
        self.assertEqual(self.texts("#inv-aporte .btns-2 .btn"), ["Mudar o aporte", "Outro aporte"], "os botões embaixo do gráfico")
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": 390, "height": 844}))
        for w in (390, 320):
            self.pg.set_viewport_size({"width": w, "height": 800})
            self.pg.wait_for_timeout(200)
            self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"), w)
        self.pg.set_viewport_size({"width": 390, "height": 844})
        self.pg.wait_for_timeout(200)
        # só um mês com aporte: ainda sem o gráfico
        self.invest(base(bancos=BANKS, investimentos=[PRE], recorrencias=[dict(ap, inicio="2026-11")]))
        self.assertIsNone(self.contribution_bars())
        self.assertEqual(self.text("#inv-aporte .g-no-data"), "O gráfico aparece depois de 2 meses de aportes.")
        # sem aporte fixo, o gráfico dos que já foram lançados e o convite para cadastrar um
        self.invest(base(bancos=BANKS, investimentos=[PRE], lancamentos=paid_items))
        self.assertEqual([m for m, _ in self.contribution_bars()], ["ago", "set", "out", "nov"])
        self.assertEqual(self.texts("#inv-aporte .leg span"), ["Aplicado", "A aplicar"], "sem a linha do aporte fixo")
        self.assertIn("Nenhum aporte fixo. Cadastre uma conta a pagar do tipo Aporte, todo mês.", self.text("#inv-aporte"))

    def test_grafico_desenha_as_linhas_e_a_legenda(self):
        self.invest(base(bancos=BANKS, investimentos=[PRE]), ui={"sec": "evolucao"})
        classes = lambda: self.js("[...document.querySelectorAll('#ch-evo svg path')].map(p => p.getAttribute('class'))")
        self.assertEqual(classes(), ["a-proj", "l-apl", "l-real", "l-proj"])
        self.assertEqual(self.texts("#app .leg span"), ["Projetado", "Valor investido", "Em dinheiro de hoje"])
        self.assertEqual(self.js("document.querySelector('#ch-evo svg').getAttribute('width') == document.querySelector('#ch-evo').clientWidth"), True,
                         "o gráfico ocupa a largura do cartão")
        hist = [{"d": "2026-05-04", "total": 8000, "meu": 8000, "terceiros": 0}, {"d": "2026-08-03", "total": 9000, "meu": 9000, "terceiros": 0}]
        self.invest(base(bancos=BANKS, investimentos=[PRE], historico=hist), ui={"sec": "evolucao"})
        self.assertIn("l-hist", classes(), "a linha do que foi registrado")
        self.assertIn("hoje", self.js("[...document.querySelectorAll('#ch-evo svg text')].map(t => t.textContent)"))
        self.assertEqual(self.texts("#app .leg span")[0], "Registrado")

    def test_tocar_no_grafico_mostra_os_valores(self):
        self.invest(base(bancos=BANKS, investimentos=[PRE]), ui={"sec": "evolucao", "gAnos": 5})
        svg = self.pg.locator("#ch-evo svg")
        w = svg.bounding_box()["width"]
        svg.click(position={"x": w - 11, "y": 100})
        self.assertEqual(self.text("#ch-evo .tip").split("\n"),
                         ["nov/31 · projetado", "R$ 17.623", "Projetado", "R$ 10.000", "Valor investido", brl(10000 * 1.12 ** 5 / 1.045 ** 5, 0), "Em dinheiro de hoje"])
        svg.click(position={"x": float(self.js("document.querySelector('#ch-evo svg line.grid').getAttribute('x1')")) + 2, "y": 100})  # o começo da escala
        self.assertEqual(self.text("#ch-evo .tip").split("\n")[:3], ["Hoje", "R$ 10.000", "Projetado"])

    def test_tabela_por_ano(self):
        self.invest(base(bancos=BANKS, investimentos=[PRE]), ui={"sec": "evolucao", "gAnos": 5})
        self.click("#app details.card summary")
        self.assertEqual(self.texts("#app .table thead th"), ["Quando", "Projetado", "Rendeu", "Em dinheiro de hoje"])
        rows = self.js("[...document.querySelectorAll('#app .table tbody tr')].map(r => [...r.cells].map(c => c.textContent))")
        awaited = [[f"nov/{27 + k - 1}", brl(10000 * 1.12 ** k, 0), brl(10000 * 1.12 ** k - 10000, 0), brl(10000 * 1.12 ** k / 1.045 ** k, 0)] for k in range(1, 6)]
        self.assertEqual(rows, awaited)


# ---------------------------------------------------------------------------------------------------------------
class TestSplit(_InvestScreen):
    def test_divisao_por_banco(self):
        self.invest(ui={"sec": "divisao"})
        self.assertEqual(self.texts('#app [data-k="gAgrup"]'), ["Banco", "De quem", "Tipo", "Liquidez"])
        self.assertEqual(self.text('#app [data-k="gAgrup"].on'), "Banco")
        blue = YIELDS["cdb"] + YIELDS["tes"] + YIELDS["cx"]
        green = YIELDS["lci"] + YIELDS["poup"]
        self.assertEqual(self.comps(), [("Banco Azul", f"3 investimentos · ≈ {brl(blue, 0)}/mês", "R$ 12.800", "65,3%"),
                                        ("Banco Verde", f"2 investimentos · ≈ {brl(green, 0)}/mês", "R$ 6.500", "33,2%"),
                                        ("Sem banco", "1 investimento · ≈ R$ 0/mês", "R$ 300", "1,5%")])
        self.assertEqual(self.stat(), [("Total", "R$ 19.600", ""), ("Rende por mês", brl(sum(YIELDS.values()), 0), "")])
        parts = self.js("[...document.querySelectorAll('#app .stack i')].map(i => +i.style.flexGrow)")
        self.assertEqual([round(p, 4) for p in parts], [round(12800 / 19600, 4), round(6500 / 19600, 4), round(300 / 19600, 4)], "a barra na proporção")

    def test_divisao_com_tudo_em_zero(self):
        """A primeira ação, ainda sem cotação: o Total dizia R$ 1."""
        self.invest(base(bancos=BANKS, investimentos=[{"id": "ac", "nome": "ACME3", "tipo": "acoes", "ticker": "ACME3", "qtd": 10, "banco": "b-azul", "valor": 0, "data_valor": "2026-11-02"}]), ui={"sec": "divisao"})
        self.assertEqual(self.stat()[0], ("Total", "R$ 0", ""))
        self.assertEqual([c[2:] for c in self.comps()], [("R$ 0", "0,0%")])

    def test_divisao_por_dono_tipo_e_liquidez(self):
        self.invest(ui={"sec": "divisao"})
        cases = {"dono": [("Seu", "R$ 17.300", "88,3%"), ("Beto", "R$ 1.500", "7,7%"), ("Carla", "R$ 800", "4,1%")],
                 "tipo": [("CDB", "R$ 10.000", "51,0%"), ("LCI/LCA", "R$ 5.000", "25,5%"), ("Tesouro", "R$ 2.000", "10,2%"),
                          ("Poupança", "R$ 1.500", "7,7%"), ("Caixinha", "R$ 800", "4,1%"), ("Dinheiro", "R$ 300", "1,5%")],
                 "liq": [("Só no vencimento", "R$ 15.000", "76,5%"), ("Liquidez diária", "R$ 4.600", "23,5%")]}
        for grouping, awaited in cases.items():
            with self.subTest(grouping):
                self.click(f'#app [data-k="gAgrup"][data-v="{grouping}"]')
                self.assertEqual([(n, v, p) for n, _, v, p in self.comps()], awaited)

    def test_tocar_numa_parte_mostra_o_valor(self):
        self.invest(ui={"sec": "divisao"})
        self.assertEqual(self.text("#app .stack-cap"), "")
        self.click('#app .composition[data-v="b-verde"]')
        self.assertEqual(self.text("#app .stack-cap"), "Banco Verde · R$ 6.500 · 33,2%")
        self.assertEqual(self.account('#app .composition.on[data-v="b-verde"]'), 1)
        self.click('#app .stack i[data-v="b-azul"]')
        self.assertEqual(self.text("#app .stack-cap"), "Banco Azul · R$ 12.800 · 65,3%", "na barra também")
        self.click('#app .stack i[data-v="b-azul"]')
        self.assertEqual(self.text("#app .stack-cap"), "", "tocar de novo desmarca")
        self.click('#app .composition[data-v="b-verde"]')
        self.click('#app [data-k="gAgrup"][data-v="tipo"]')
        self.assertEqual(self.text("#app .stack-cap"), "", "trocar o agrupamento desmarca")

    def test_maior_banco_do_inicio_abre_a_divisao(self):
        self.open_(base(bancos=BANKS, investimentos=INVS), ui={"tab": "inicio", "gAgrup": "tipo", "filtro": "meus"})
        row = '#app .hl-row[data-a="graf-comp"]'
        self.assertEqual(self.texts(row + " .hl-k, " + row + " .hl-v"), ["Maior banco", "Banco Azul"])
        self.assertEqual(self.text(row + " .hl-n"), "65%\nR$ 12.800")
        self.click(row)
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.gAgrup, T.S.ui.filtro]"), ["investimentos", "banco", "todos"])
        self.assertFalse(self.js("document.getElementById('inv-divisao').classList.contains('folded')"), "a Divisão aberta")
        self.assertEqual(self.comps()[0][0], "Banco Azul")


# ---------------------------------------------------------------------------------------------------------------
# Divisão › Liquidez › Vencimentos: quando o dinheiro libera, por ano ou por mês, com o valor de hoje. Na 1.66.0, a
# coluna Imediato: liquidez diária (mesmo com data), sem vencimento ou já vencido
STALE = inv("velho", "CDB que já venceu", 3000, "cdi_pct", 100, banco="b-azul", vencimento="2026-10-01")
TEN = inv("dez", "CDB de dezembro", 4000, "cdi_pct", 105, banco="b-verde", vencimento="2026-12-10")
LCA = inv("lca", "LCA Verde", 7000, "cdi_pct", 92, banco="b-verde", tipo="lci", vencimento="2027-09-20")
IPCA35 = inv("ipca", "Tesouro IPCA+ 2035", 9000, "ipca_mais", 6.5, banco="b-azul", tipo="tesouro", vencimento="2035-05-15")
SELIC29 = inv("selic29", "Tesouro Selic 2029", 6000, "selic_mais", 0, banco="b-azul", tipo="tesouro", liquidez="diaria", vencimento="2029-03-01")
WITH_DATE = INVS + [STALE, TEN, LCA, IPCA35, SELIC29]
# Imediato = 3.000 (já venceu) + 6.000 (Selic 2029, diária) + 2.000 (Tesouro Selic) + 1.500 (Poupança) + 800 (Caixinha) + 300 (Dinheiro)
#          = 13.600 em 6 · 2026 = 4.000 · 2027 = 5.000 (LCI) + 7.000 · 2028 = 10.000 (CDB) · 2035 = 9.000 · todos = 48.600 em 11


class TestDueDates(_InvestScreen):
    CARD = "#app .due-card"

    def liq(self, invs=WITH_DATE, **ui):
        self.invest(base(bancos=BANKS, investimentos=invs), ui=dict({"sec": "divisao", "gAgrup": "liq"}, **ui))

    def cap(self):
        return self.text(self.CARD + " .due-cap")

    def item_list(self):
        """As linhas: (nome, banco · tipo, valor, quando)."""
        return [tuple(x) for x in self.js("[...document.querySelectorAll('#app .due-it')].map(c => [c.querySelector('.nm b').textContent, "
                                          "c.querySelector('.sub').textContent, [...c.querySelector('.vl').childNodes].find(n => n.nodeType === 3 && n.data.trim()).textContent, c.querySelector('.vl small').textContent])")]

    def bars(self):
        """As colunas: (v do data-v, aria-label, apertada, desligada)."""
        return [tuple(x) for x in self.js("[...document.querySelectorAll('#app .due-bar')].map(b => [b.dataset.v, b.getAttribute('aria-label'), "
                                          "b.getAttribute('aria-pressed'), b.disabled])")]

    def assert_fit(self, q):
        """Cada texto cabe na sua coluna: os nomes do eixo e os valores em cima das colunas."""
        f = self.js(f"[...document.querySelectorAll('{q}')].map(e => {{ const r = document.createRange(); r.selectNodeContents(e); "
                    "return [r.getBoundingClientRect().width, (e.tagName === 'SMALL' ? e.parentElement : e).getBoundingClientRect().width]; })")
        self.assertTrue(f and all(t <= c + 0.5 for t, c in f), f)

    def test_so_na_liquidez_e_so_com_alguma_data(self):
        self.liq(gAgrup="banco")
        self.assertEqual(self.account(self.CARD), 0, "por banco, não")
        self.click('#app [data-k="gAgrup"][data-v="liq"]')
        self.assertEqual(self.account(self.CARD), 1)
        self.assertEqual(self.text(self.CARD + " .g-heading"), "Vencimentos")
        self.assertEqual(self.comps()[0][0], "Só no vencimento", "a divisão por liquidez continua igual, em cima")
        for invs, why in (([TES, DIN, SAVINGS_ACC, BOX], "nenhum com data"), ([TES, SELIC29], "só de liquidez diária, mesmo com data"),
                             ([STALE, TES], "só o que já venceu")):
            self.liq(invs)
            self.assertEqual(self.account(self.CARD), 0, f"{why}: tudo imediato, não aparece")
        self.liq(escopo="terc")
        self.assertEqual(self.account(self.CARD), 0, "De terceiros: só os deles, e nenhum tem data")

    def test_por_ano(self):
        self.liq()
        self.assertEqual(self.texts(self.CARD + ' [data-k="ano"]'), ["Por ano", "Por mês"])
        self.assertEqual(self.text(self.CARD + ' [data-k="ano"].on'), "Por ano")
        self.assertEqual(self.cap(), "Todos · R$ 48.600 · 11 investimentos")
        self.assertEqual(self.bars(), [("imediato", "Imediato: R$ 13.600, 6 investimentos", "false", False),
                                         ("2026", "2026: R$ 4.000, 1 investimento", "false", False), ("2027", "2027: R$ 12.000, 2 investimentos", "false", False),
                                         ("2028", "2028: R$ 10.000, 1 investimento", "false", False), ("2035", "2035: R$ 9.000, 1 investimento", "false", False)])
        self.assertEqual(self.pg.locator(self.CARD + " .due-bar small").all_inner_texts(), ["13,6\xa0mil", "4\xa0mil", "12\xa0mil", "10\xa0mil", "9\xa0mil"],
                         "o valor em cima de cada coluna (o espaço que não quebra)")
        self.assertEqual(self.texts(self.CARD + " .due-axis span"), ["Imediato", "2026", "2027", "2028", "2035"], "o imediato e os anos com vencimento")
        self.assertEqual(self.texts(self.CARD + " .due-axis .hoje"), ["2026"], "este ano em destaque")
        heights = self.js("[...document.querySelectorAll('#app .due-bar i')].map(i => parseFloat(i.style.height))")
        self.assertEqual(heights, [80] + [round(v / 13600 * 80) for v in (4000, 12000, 10000, 9000)], "na proporção do maior")
        self.assertEqual(self.item_list(), [("CDB que já venceu", "Banco Azul · Ana · CDB", "R$ 3.000", "venceu 01/10/2026"),
                                        ("Tesouro Selic 2029", "Banco Azul · Ana · Tesouro", "R$ 6.000", "liquidez diária"),
                                        ("Tesouro Selic", "Banco Azul · Ana · Tesouro", "R$ 2.000", "liquidez diária"),
                                        ("Poupança do Beto", "Banco Verde · Poupança", "R$ 1.500", "liquidez diária"),
                                        ("Caixinha da Carla", "Banco Azul · Ana · Caixinha", "R$ 800", "liquidez diária"),
                                        ("Dinheiro em casa", "Sem banco · Dinheiro", "R$ 300", "liquidez diária"),
                                        ("CDB de dezembro", "Banco Verde · CDB", "R$ 4.000", "vence 10/12/2026"),
                                        ("LCI Verde", "Banco Verde · LCI/LCA", "R$ 5.000", "vence 01/06/2027"),
                                        ("LCA Verde", "Banco Verde · LCI/LCA", "R$ 7.000", "vence 20/09/2027"),
                                        ("CDB Azul 2028", "Banco Azul · Ana · CDB", "R$ 10.000", "vence 15/03/2028"),
                                        ("Tesouro IPCA+ 2035", "Banco Azul · Ana · Tesouro", "R$ 9.000", "vence 15/05/2035")],
                         "os imediatos (o que já venceu primeiro, depois do maior para o menor) e depois em ordem de data")
        self.assertEqual(self.account('#app .due-it .vl small.warning'), 1, "o que já venceu em vermelho")
        self.assertTrue(self.fits(self.CARD + " .due-it .vl"), "nenhum número cortado")
        self.assert_fit(self.CARD + " .due-axis span")
        self.assert_fit(self.CARD + " .due-bar small")

    def test_sem_vencimento_e_imediato_e_bens_ficam_de_fora(self):
        prev = inv("prev", "Previdência", 5000, "cdi_pct", 100, banco="b-verde")  # Só no vencimento, sem data
        today_ = inv("hj", "CDB que vence hoje", 2500, "cdi_pct", 100, banco="b-verde", vencimento="2026-11-02")
        home = inv("casa", "Terreno", 80000, "deprecia", 0, tipo="bens", liquidez="diaria")
        self.liq([CDB, prev, today_, home])
        self.assertEqual([b[:2] for b in self.bars()], [("imediato", "Imediato: R$ 7.500, 2 investimentos"), ("2028", "2028: R$ 10.000, 1 investimento")])
        self.assertEqual([(n, q) for n, _, _, q in self.item_list()], [("Previdência", "sem vencimento"), ("CDB que vence hoje", "vence hoje"),
                                                                  ("CDB Azul 2028", "vence 15/03/2028")], "o terreno não é dinheiro livre")

    def test_tocar_numa_coluna_mostra_o_valor_e_os_dela(self):
        self.liq()
        self.click(self.CARD + ' .due-bar[data-v="2027"]')
        self.assertEqual(self.cap(), "2027 · R$ 12.000 · 2 investimentos")
        self.assertEqual([n for n, *_ in self.item_list()], ["LCI Verde", "LCA Verde"])
        self.assertEqual([p for _, _, p, _ in self.bars()], ["false", "false", "true", "false", "false"])
        self.assertEqual(self.account(self.CARD + " .due-chart.sel"), 1, "as outras colunas apagadas")
        self.click(self.CARD + ' .due-bar[data-v="2027"]')
        self.assertEqual(self.cap(), "Todos · R$ 48.600 · 11 investimentos", "tocar de novo desmarca")
        self.assertEqual(len(self.item_list()), 11)
        self.click(self.CARD + ' .due-bar[data-v="imediato"]')
        self.assertEqual(self.cap(), "Imediato · R$ 13.600 · 6 investimentos")
        self.assertEqual(len(self.item_list()), 6)
        self.click(self.CARD + ' [data-k="ano"]:text-is("Por mês")')
        self.assertEqual(self.text(self.CARD + " .month-name"), "2026", "com o Imediato marcado, o Por mês abre o primeiro ano com vencimento")

    def test_por_mes(self):
        self.liq()
        self.click(self.CARD + ' .due-bar[data-v="2027"]')
        self.click(self.CARD + ' [data-k="ano"]:text-is("Por mês")')
        self.assertEqual(self.text(self.CARD + ' [data-k="ano"].on'), "Por mês")
        self.assertEqual(self.text(self.CARD + " .month-name"), "2027", "abre o ano marcado")
        self.assertEqual(self.texts(self.CARD + " .due-axis span"), ["jun", "set"], "só os meses com vencimento; o Imediato fica no primeiro ano")
        self.assertEqual(self.bars(), [("2027-06", "Junho de 2027: R$ 5.000, 1 investimento", "false", False),
                                         ("2027-09", "Setembro de 2027: R$ 7.000, 1 investimento", "false", False)])
        self.assertEqual(self.pg.locator(self.CARD + " .due-bar small").all_inner_texts(), ["5\xa0mil", "7\xa0mil"], "com poucas colunas, o valor em cima")
        self.assertEqual(self.cap(), "2027 · R$ 12.000 · 2 investimentos")
        self.click(self.CARD + ' .due-bar[data-v="2027-09"]')
        self.assertEqual(self.cap(), "Setembro de 2027 · R$ 7.000 · 1 investimento")
        self.assertEqual([n for n, *_ in self.item_list()], ["LCA Verde"])
        # ‹ › passam pelos anos com vencimento (2028 e depois 2035, sem os do meio)
        self.click(self.CARD + ' [aria-label="Próximo ano com vencimento"]')
        self.assertEqual((self.text(self.CARD + " .month-name"), self.cap()), ("2028", "2028 · R$ 10.000 · 1 investimento"), "trocar de ano desmarca o mês")
        self.assertEqual(self.texts(self.CARD + " .due-axis span"), ["mar"])
        self.click(self.CARD + ' [aria-label="Próximo ano com vencimento"]')
        self.assertEqual(self.text(self.CARD + " .month-name"), "2035")
        self.assertTrue(self.pg.locator(self.CARD + ' [aria-label="Próximo ano com vencimento"]').is_disabled(), "o último")
        for _ in range(3):
            self.click(self.CARD + ' [aria-label="Ano anterior com vencimento"]')
        self.assertEqual(self.text(self.CARD + " .month-name"), "2026")
        self.assertTrue(self.pg.locator(self.CARD + ' [aria-label="Ano anterior com vencimento"]').is_disabled(), "o primeiro")
        self.assertEqual(self.js("getComputedStyle(document.querySelector('#app [aria-label=\"Ano anterior com vencimento\"]')).opacity"), "0.3", "e apagada")
        self.assertEqual(self.bars(), [("imediato", "Imediato: R$ 13.600, 6 investimentos", "false", False),
                                         ("2026-12", "Dezembro de 2026: R$ 4.000, 1 investimento", "false", False)], "no primeiro ano, o Imediato antes")
        self.assertEqual(self.texts(self.CARD + " .due-axis span"), ["Imediato", "dez"])
        self.assertEqual(self.cap(), "2026 · R$ 4.000 · 1 investimento", "o que já venceu em outubro está no Imediato, não no mês")
        self.click(self.CARD + ' .due-bar[data-v="imediato"]')
        self.assertEqual((self.cap(), len(self.item_list())), ("Imediato · R$ 13.600 · 6 investimentos", 6))
        self.assert_fit(self.CARD + " .due-axis span")
        self.assert_fit(self.CARD + " .due-bar small")
        self.click(self.CARD + ' [data-k="ano"]:text-is("Por ano")')
        self.assertEqual((self.account(self.CARD + " .month-name"), self.cap()), (0, "Todos · R$ 48.600 · 11 investimentos"))

    def test_por_mes_este_mes_em_destaque(self):
        nov = inv("nov", "CDB de novembro", 2000, "cdi_pct", 100, banco="b-verde", vencimento="2026-11-20")
        self.liq([TES, nov, TEN, LCA], gVenc="2026")
        self.assertEqual(self.texts(self.CARD + " .due-axis span"), ["Imediato", "nov", "dez"])
        self.assertEqual(self.texts(self.CARD + " .due-axis .hoje"), ["nov"])
        self.liq([TES, LCA], gVenc="2027")
        self.assertEqual(self.texts(self.CARD + " .due-axis span"), ["Imediato", "set"], "nada vence neste ano: o Imediato vai para o primeiro ano com vencimento")

    def test_por_mes_com_muitos_meses(self):
        months = [inv(f"m{m}", f"CDB mês {m}", 1000 * m, "cdi_pct", 100, vencimento=f"2027-{m:02d}-10") for m in range(1, 13)]
        self.liq(months + [TES], gVenc="2027")
        self.assertEqual(len(self.bars()), 13, "o Imediato e os 12 meses")
        self.assertEqual(self.texts(self.CARD + " .due-bar small"), [], "muitas colunas: o valor fica no toque")
        self.assertEqual(self.account(self.CARD + " .due-axis.dense"), 1)
        self.assert_fit(self.CARD + " .due-axis span")

    def test_o_que_ja_venceu_fica_no_imediato(self):
        old = inv("antigo", "CDB de 2025", 2000, "cdi_pct", 100, banco="b-azul", vencimento="2025-04-10")
        self.liq([CDB, LCI, old])
        self.assertEqual(self.texts(self.CARD + " .due-axis span"), ["Imediato", "2027", "2028"], "sem coluna para 2025")
        self.assertEqual(self.item_list()[0][3], "venceu 10/04/2025")
        self.click(self.CARD + ' [data-k="ano"]:text-is("Por mês")')
        self.assertEqual(self.text(self.CARD + " .month-name"), "2027", "o primeiro ano com vencimento")
        self.assertEqual(self.pg.locator(self.CARD + ' [aria-label="Ano anterior com vencimento"]').is_disabled(), True)

    def test_ano_guardado_e_ano_que_sumiu(self):
        self.liq()
        self.click(self.CARD + ' [data-k="ano"]:text-is("Por mês")')
        self.assertEqual(self.text(self.CARD + " .month-name"), "2026")
        self.click(self.CARD + ' [aria-label="Próximo ano com vencimento"]')
        self.assertEqual(self.stored_ui().get("gVenc"), "2027", "fica guardado, como os outros filtros")
        self.liq(gVenc="2031")
        self.assertEqual(self.text(self.CARD + " .month-name"), "2026", "um ano sem vencimento volta para o próximo")

    def test_muitos_anos_sem_o_valor_em_cima(self):
        years = [inv(f"a{a}", f"CDB {a}", 1000, "cdi_pct", 100, vencimento=f"{a}-01-15") for a in range(2027, 2036)]
        self.liq(years + [TES])
        self.assertEqual(len(self.bars()), 10)
        self.assertEqual(self.texts(self.CARD + " .due-bar small"), [], "10 colunas: o valor fica no toque")
        self.assertEqual(self.texts(self.CARD + " .due-axis span"), ["Imediato"] + [f"’{a % 100}" for a in range(2027, 2036)], "o ano com dois números")
        self.assert_fit(self.CARD + " .due-axis span")
        self.click(self.CARD + ' .due-bar[data-v="2030"]')
        self.assertEqual(self.cap(), "2030 · R$ 1.000 · 1 investimento")
        self.liq(years[:7] + [TES])
        self.assertEqual(len(self.texts(self.CARD + " .due-bar small")), 8, "até 8 colunas, com o valor em cima")
        self.assertEqual(self.texts(self.CARD + " .due-axis span")[1:3], ["2027", "2028"], "e o ano inteiro")
        self.assert_fit(self.CARD + " .due-bar small")
        self.assert_fit(self.CARD + " .due-axis span")

    def test_tocar_na_linha_abre_o_investimento(self):
        self.liq()
        self.click('#app .due-it[data-id="lca"]')
        self.assertEqual(self.sheet(), "Editar investimento")
        self.assertEqual(self.pg.input_value('.page-sheet #f-nome'), "LCA Verde")

    def test_olho_esconde_os_valores(self):
        self.liq()
        self.click('#app [data-a="olho"]')
        self.assertEqual(self.cap(), "Todos · R$ ••••• · 11 investimentos")
        self.assertEqual(set(self.texts(self.CARD + " .due-bar small")), {"•••"})
        self.assertEqual({v for _, _, v, _ in self.item_list()}, {"R$ •••••"})


class TestDueDates320(TestDueDates):
    """Os mesmos no celular pequeno (320 px): cada nome e cada valor cabem na sua coluna, e nada passa da largura."""
    WIDTH = 320

    def test_nada_passa_da_largura(self):
        for ui in ({}, {"gVenc": "2027"}):
            self.liq(**ui)
            self.assertEqual(self.js("document.documentElement.scrollWidth"), 320, ui)


# ---------------------------------------------------------------------------------------------------------------
class TestStoredAndDisabled(_InvestScreen):
    def test_filtros_e_abas_ficam_guardados(self):
        self.invest()
        self.click('#app [data-a="filtro"][data-v="terc"]')
        self.mode("divisao")
        self.click('#app [data-k="gAgrup"][data-v="tipo"]')
        self.mode("evolucao")
        self.click('#app [data-k="gAnos"][data-v="10"]')
        ui = self.stored_ui()
        self.assertEqual({k: ui.get(k) for k in ("tab", "filtro", "gAgrup", "gAnos")}, {"tab": "investimentos", "filtro": "terc", "gAgrup": "tipo", "gAnos": 10})
        self.assertFalse({"invModo", "gEscopo"} & set(ui), "1.127.0: sem o menu e sem o «De quem» próprio dos gráficos")

    def test_descontar_ir_e_ocultar_bens_nao_ficam_guardados(self):
        self.invest(base(bancos=BANKS, investimentos=INVS), ui={"sec": "evolucao"}, assets=ASSETS)
        self.click('#app [data-k="gIR"]')
        self.click('#app [data-k="gSemBens"]')
        self.assertEqual(self.js("[T.S.ui.gIR, T.S.ui.gSemBens]"), [True, True], "ligados agora")
        ui = self.stored_ui()
        self.assertNotIn("gIR", ui)
        self.assertNotIn("gSemBens", ui)

    def test_reabrir_o_app_comeca_sem_ir_e_sem_ocultar_bens(self):
        """Mesmo que tenham ficado guardados (versões até a 1.23.0 guardavam), ao abrir os dois começam desligados; o resto volta."""
        self.invest()
        kept = {"tab": "investimentos", "filtro": "terc", "invModo": "evolucao", "gEscopo": "meu", "gAnos": 10, "gAgrup": "tipo", "gIR": True, "gSemBens": True}
        self.js("(localStorage.setItem('gerencia.ui', JSON.stringify(a)), true)", kept)
        p2 = self.ctx.new_page()
        try:
            p2.on("pageerror", lambda e: self.errors.append(str(e)))
            p2.add_init_script("window.GERENCIA_DEMO = true; window.GERENCIA_TESTE = true;")
            p2.goto(INDEX)
            p2.wait_for_function("window.GERENCIA_TESTE && window.GERENCIA_TESTE.S && window.GERENCIA_TESTE.S.d && document.querySelector('#app .seg')")
            ui = p2.evaluate("() => { const u = window.GERENCIA_TESTE.S.ui; return [u.gIR, u.gSemBens, u.filtro, u.invModo, u.gEscopo, u.gAnos, u.gAgrup]; }")
            self.assertEqual(ui, [False, False, "terc", None, None, 10, "tipo"], "o invModo e o gEscopo de antes da 1.127.0 saem")
            self.assertEqual(p2.locator('[data-k="gIR"]').count(), 1)
            self.assertEqual(p2.locator('[data-k="gIR"].on').count(), 0, "a chave aparece desligada")
        finally:
            p2.close()


# ---------------------------------------------------------------------------------------------------------------
class TestHideValues(_InvestScreen):
    def test_olho_esconde_os_valores_da_carteira(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.js("(localStorage.setItem('gerencia.oculto', 'false'), true)")
        self.click('#app [data-a="olho"]')
        self.assertTrue(self.js("JSON.parse(localStorage.getItem('gerencia.oculto'))"), "fica guardado")
        self.go_to("investimentos")
        self.assertEqual(set(self.texts("#app .invest-value")), {"R$ •••••"})
        self.assertEqual(self.summary(), ("6 investimentos · rende ≈ R$ •••••/mês", "R$ •••••"))
        self.assertNotRegex(" ".join(self.texts("#app .invest-footer")), r"\d+,\d\d", "nenhum valor no pé dos cartões")

    def test_olho_esconde_evolucao_divisao_e_grafico(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.click('#app [data-a="olho"]')
        self.go_to("investimentos")
        self.mode("evolucao")
        self.assertEqual({v for _, v, _ in self.stat()}, {"R$ •••••"})
        axis = self.js("[...document.querySelectorAll('#ch-evo svg text')].map(t => t.textContent).filter(t => t !== 'hoje' && !/^(\\d{4}|[a-z]{3}\\/\\d\\d)$/.test(t))")
        self.assertTrue(axis and set(axis) == {"•••"}, f"os números do eixo também ({axis})")
        self.mode("divisao")
        self.assertEqual({v for _, _, v, _ in self.comps()}, {"R$ •••••"})


# ---------------------------------------------------------------------------------------------------------------
class TestForm(_InvestScreen):
    def test_novo_na_aba_invest_ja_vem_com_a_pessoa_filtrada(self):
        self.new_item(base(bancos=BANKS, investimentos=INVS), ui={"filtro": "terc", "pessoa": "Carla"})
        self.assertEqual(self.text(".page-sheet .owner-seg button.on"), "De terceiros")
        self.assertEqual(self.pg.input_value('.page-sheet [data-f="terceiro"]'), "Carla")

    def test_criar_cdb_no_percentual_do_cdi(self):
        self.new_item()
        self.assertEqual(self.text('.page-sheet [data-a="f-tipo"].on'), "CDB")
        self.assertEqual(self.text('.page-sheet [data-a="f-idx"].on'), "% do CDI")
        self.assertEqual(self.pg.input_value('.page-sheet [data-f="taxa"]'), "100")
        self.assertEqual(self.text('.page-sheet [data-a="f-banco"].on'), "Banco Azul · Ana", "o primeiro banco, na conta de quem usa o app")
        self.fill_in("#f-nome", "CDB Azul 2029")
        self.type_in("#f-value", "1000000")
        self.assertEqual(self.pg.input_value("#f-value"), "10.000,00", "os números entram como centavos")
        self.fill_in('.page-sheet [data-f="taxa"]', "120")
        self.assertEqual(self.text("#adjust-rate"), f"≈ 16,38% ao ano hoje, com CDI de 13,65% · rende ≈ {brl(yields_month(10000, 0.1638))} por mês")
        self.click(SAVE)
        self.assertEqual(self.notice(), "Investimento cadastrado")
        self.assertIsNone(self.sheet())
        i = self.was_saved("CDB Azul 2029")
        self.assertEqual({k: i[k] for k in ("tipo", "banco", "valor", "data_valor", "indexador", "taxa", "liquidez", "vencimento", "titular", "terceiro")},
                         {"tipo": "cdb", "banco": "b-azul", "valor": 10000, "data_valor": TODAY_ISO, "indexador": "cdi_pct", "taxa": 120,
                          "liquidez": "vencimento", "vencimento": None, "titular": "meu", "terceiro": ""})
        self.assertEqual(self.names(), ["CDB Azul 2029"], "aparece na Carteira")

    def test_rendimentos_com_taxa(self):
        cases = [("cdi_mais", "1,5", ["CDI +", "% a.a."], "≈ 15,35% ao ano hoje, com CDI de 13,65%", 1.5, "CDI + 1,5% a.a."),
                 ("ipca_mais", "6", ["IPCA +", "% a.a."], "≈ 10,77% ao ano hoje, com IPCA de 4,5%", 6, "IPCA + 6% a.a."),
                 ("pre", "13,5", ["% a.a."], "≈ 13,5% ao ano hoje, com taxa fixa", 13.5, "13,5% a.a. pré"),
                 ("selic_mais", None, ["Selic +", "% a.a."], "≈ 13,75% ao ano hoje, com Selic de 13,75%", 0, "Selic")]
        for idx, typed, pref, help_, saves, label in cases:
            with self.subTest(idx):
                self.new_item()
                self.click(f'.page-sheet [data-a="f-idx"][data-v="{idx}"]')
                self.assertEqual(self.texts('.page-sheet .prefix:has([data-f="taxa"]) span'), pref)
                self.assertEqual(self.pg.input_value('.page-sheet [data-f="taxa"]'), "0" if idx == "selic_mais" else "", "a taxa começa vazia (Selic + 0)")
                if typed:
                    self.fill_in('.page-sheet [data-f="taxa"]', typed)
                self.assertEqual(self.text("#adjust-rate"), help_)
                self.fill_in("#f-nome", "Teste " + idx)
                self.type_in("#f-value", "100000")
                self.click(SAVE)
                self.assertIsNone(self.sheet(), "salvou (Selic + 0 vale)")
                i = self.was_saved()
                self.assertEqual((i["indexador"], i["taxa"]), (idx, saves))
                self.assertEqual(self.texts(f'#app .invest[data-id="{i["id"]}"] .tag.rate'), [label])

    def test_rendimentos_sem_taxa(self):
        self.new_item()
        self.click('.page-sheet [data-a="f-tipo"][data-v="poupanca"]')
        self.assertEqual(self.text('.page-sheet [data-a="f-idx"].on'), "Poupança")
        self.assertEqual(self.account('.page-sheet [data-f="taxa"]'), 0, "poupança não pede taxa")
        self.assertEqual(self.text('.page-sheet [data-k="liquidez"].on'), "Diária")
        # Selic acima de 8,5%: 0,5% ao mês + TR → (1,005 × 1,001)^12 − 1 = 7,45% a.a.
        self.assertAlmostEqual(rate("poupanca") * 100, 7.45, places=2)
        self.assertEqual(self.text("#adjust-rate"), "≈ 7,45% ao ano hoje, com Selic de 13,75% e TR de 0,1% a.m.")
        self.type_in("#f-value", "100000")
        self.click(SAVE)
        self.assertEqual({k: self.was_saved()[k] for k in ("tipo", "indexador", "taxa", "liquidez")}, {"tipo": "poupanca", "indexador": "poupanca", "taxa": 0, "liquidez": "diaria"})
        # sem rendimento
        self.new_item()
        self.click('.page-sheet [data-a="f-idx"][data-v="parado"]')
        self.assertEqual(self.account('.page-sheet [data-f="taxa"]'), 0)
        self.assertEqual(self.text("#adjust-rate"), "O valor fica parado, sem render.")
        self.type_in("#f-value", "50000")
        self.click(SAVE)
        i = self.was_saved()
        self.assertEqual((i["indexador"], i["taxa"]), ("parado", 0))
        self.assertEqual(self.texts(f'#app .invest[data-id="{i["id"]}"] .invest-footer span')[0], "Não rende")

    def test_ouro_vem_com_estimado_de_10(self):
        self.new_item()
        self.click('.page-sheet [data-a="f-tipo"][data-v="ouro"]')
        self.assertEqual(self.text('.page-sheet [data-a="f-idx"].on'), "Estimado")
        self.assertEqual(self.pg.input_value('.page-sheet [data-f="taxa"]'), "10")
        self.assertEqual(self.text("#adjust-rate"), "Estimativa sua, ≈ 10% a.a. Entra na projeção, mas o valor de hoje não é corrigido sozinho.")
        self.fill_in("#f-nome", "Ouro 10 g")
        self.type_in("#f-value", "860000")
        self.click(SAVE)
        i = self.was_saved("Ouro 10 g")
        self.assertEqual((i["tipo"], i["indexador"], i["taxa"], i["liquidez"], i["valor"]), ("ouro", "estimado", 10, "diaria", 8600))
        self.assertEqual(self.texts('#app .invest[data-id="%s"] .tag.rate' % i["id"]), ["≈ 10% a.a. estimado"])

    def test_dinheiro_so_pede_nome_e_valor(self):
        self.new_item()
        self.click('.page-sheet [data-a="f-tipo"][data-v="dinheiro"]')
        for label_text in ("Banco", "Rendimento", "Liquidez"):
            self.assertFalse(self.visible(label_text), f"sem {label_text}")
        self.assertFalse(self.pg.locator("#f-venc").is_visible(), "sem vencimento")
        self.assertEqual(self.pg.get_attribute("#f-nome", "placeholder"), "Ex.: Dinheiro em casa")
        self.fill_in("#f-nome", "Cofre")
        self.type_in("#f-value", "150000")
        self.click(SAVE)
        i = self.was_saved("Cofre")
        self.assertEqual((i["tipo"], i["banco"], i["indexador"], i["taxa"], i["vencimento"]), ("dinheiro", "", "parado", 0, None))
        self.assertEqual(self.text(f'#app .invest[data-id="{i["id"]}"] .invest-meta'), "Em espécie")

    # (era bug)
    def test_sem_nome_dinheiro_e_bens_nao_levam_banco_no_nome(self):
        for kind, name in (("dinheiro", "Dinheiro"), ("bens", "Bens")):
            with self.subTest(kind):
                self.new_item()
                self.click(f'.page-sheet [data-a="f-tipo"][data-v="{kind}"]')
                self.type_in("#f-value", "100000")
                self.click(SAVE)
                self.assertEqual(self.was_saved()["nome"], name)

    def test_1_99_papel_da_bolsa_com_codigo_e_quantidade(self):
        """Nas Ações e no Fundo imobiliário, o Código na bolsa e a Quantidade; com os dois, o valor pode ficar vazio (vem da cotação)."""
        self.new_item()
        self.assertEqual(self.account("#f-paper"), 0, "só nos papéis da bolsa")
        self.click('.page-sheet [data-a="f-tipo"][data-v="acoes"]')
        self.assertEqual(self.text("#adjust-paper"), "Com o código e a quantidade, o valor se atualiza sozinho pela cotação.")
        self.fill_in("#f-ticker", "bo")
        self.click(SAVE)
        self.assertIn("O código é como PETR4 ou MXRF11.", self.texts(".page-sheet .msg-error"))
        self.fill_in("#f-ticker", "bola3f")
        self.click(SAVE)
        self.assertIn("Coloque a quantidade.", self.texts(".page-sheet .msg-error"))
        self.fill_in("#f-quantity", "12,5")
        self.click(SAVE)
        inv = self.was_saved()
        self.assertEqual((inv["ticker"], inv["qtd"], inv["valor"], inv["tipo"]), ("BOLA3", 12.5, 0, "acoes"))
        self.edit(inv["id"])
        self.fill_in("#f-quantity", "1.250")
        self.click(SAVE)
        self.assertEqual(self.was_saved()["qtd"], 1250, "com o ponto do milhar, como no extrato")
        self.edit(inv["id"])
        self.fill_in("#f-quantity", "12,5")
        self.click(SAVE)
        # editar: a cotação que o servidor guardou continua e a dica diz o preço; outro tipo tira o código
        self.js("(T.S.d.investimentos[0].cotacao = { preco: 10.5, em: '2026-11-02' }, T.S.d.investimentos[0].valor = 131.25, T.render())")
        self.edit(inv["id"])
        self.assertEqual((self.pg.input_value("#f-ticker"), self.pg.input_value("#f-quantity")), ("BOLA3", "12,5"))
        self.assertEqual(self.text("#adjust-paper"), "BOLA3 a R$ 10,50: o valor acompanha a cotação.")
        self.click(SAVE)
        self.assertEqual(self.was_saved()["cotacao"], {"preco": 10.5, "em": "2026-11-02"})
        self.edit(inv["id"])
        self.click('.page-sheet [data-a="f-tipo"][data-v="cdb"]')
        self.click(SAVE)
        self.assertNotIn("ticker", self.was_saved())
        self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"))

    def test_sem_nome_usa_o_tipo_e_o_banco(self):
        self.new_item()
        self.click('.page-sheet [data-a="f-tipo"][data-v="lci"]')
        self.click('.page-sheet [data-a="f-banco"][data-v="b-verde"]')
        self.type_in("#f-value", "100000")
        self.click(SAVE)
        self.assertEqual((self.was_saved()["nome"], self.was_saved()["banco"]), ("LCI/LCA Banco Verde", "b-verde"))

    def test_bens_por_categoria(self):
        self.new_item()
        self.click('.page-sheet [data-a="f-tipo"][data-v="bens"]')
        for label_text in ("Banco", "Rendimento", "Liquidez"):
            self.assertFalse(self.visible(label_text), f"sem {label_text}")
        self.assertTrue(self.visible("Categoria"))
        self.assertEqual(self.text('.page-sheet [data-k="categoria_bem"].on'), "Outros")
        help_ = lambda: self.text('.page-sheet .form-field:has(> .lbl:text-is("Categoria")) .help-text')
        self.assertEqual(help_(), "Perde 10% por ano. As taxas ficam em Configurações › Opções.")
        self.click('.page-sheet [data-k="categoria_bem"][data-v="imoveis"]')
        self.assertEqual(help_(), "Mantém o valor. As taxas ficam em Configurações › Opções.")
        self.click('.page-sheet [data-k="categoria_bem"][data-v="veiculos"]')
        self.assertEqual(help_(), "Perde 15% por ano. As taxas ficam em Configurações › Opções.")
        self.fill_in("#f-nome", "Moto")
        self.type_in("#f-value", "6000000")
        self.click(SAVE)
        i = self.was_saved("Moto")
        self.assertEqual({k: i.get(k) for k in ("tipo", "indexador", "taxa", "categoria_bem", "banco", "liquidez", "vencimento")},
                         {"tipo": "bens", "indexador": "deprecia", "taxa": 15, "categoria_bem": "veiculos", "banco": "", "liquidez": "diaria", "vencimento": None})
        c = f'#app .invest[data-id="{i["id"]}"]'
        self.assertEqual(self.text(c + " .invest-meta"), "Bens · Veículos")
        self.assertEqual(self.texts(c + " .tag.rate"), ["perde 15% a.a."])
        self.assertEqual(self.texts(c + " .invest-footer span")[0], f"perde ≈ {brl(60000 * (1 - 0.85 ** (1 / 12)))} por mês")

    # (era bug: com Corrigir valores pelo rendimento desligado, a ajuda dizia que o valor ia mudar daqui para a frente)
    def test_ajuda_do_valor_segue_corrigir_valores(self):
        self.new_item()
        self.assertEqual(self.text("#adjust-value"), "O saldo de hoje; o rendimento conta daqui para a frente.")
        self.click('.page-sheet [data-a="f-tipo"][data-v="bens"]')
        self.assertEqual(self.text("#adjust-value"), "O valor de hoje; a taxa da categoria conta daqui para a frente.")
        self.new_item(base(bancos=BANKS, ajustes={"corrigir": False}))
        self.assertEqual(self.text("#adjust-value"), "O saldo de hoje.")
        self.click('.page-sheet [data-a="f-tipo"][data-v="bens"]')
        self.assertEqual(self.text("#adjust-value"), "O valor de hoje.")

    def test_bens_separado_por_categoria(self):
        self.new_item()
        self.click('.page-sheet [data-a="f-tipo"][data-v="bens"]')
        self.click('.page-sheet [data-a="f-dividir"][data-v="1"]')
        self.assertEqual(self.account(".page-sheet [data-fparte]"), 15, "uma linha por categoria")
        self.assertIsNotNone(self.pg.get_attribute("#f-value", "readonly"), "o total é a soma")
        self.type_in('.page-sheet [data-fparte="imoveis"]', "50000000")
        self.type_in('.page-sheet [data-fparte="moveis"]', "2000000")
        self.assertEqual(self.pg.input_value("#f-value"), "520.000,00")
        self.assertEqual(self.text("#parts-sum"), "Total: R$ 520.000,00. As taxas ficam em Configurações › Opções.")
        self.fill_in("#f-nome", "Casa da praia")
        self.click(SAVE)
        i = self.was_saved("Casa da praia")
        self.assertEqual([(p["categoria"], p["valor"], p["taxa"]) for p in i["partes"]], [("imoveis", 500000, 0), ("moveis", 20000, 10)])
        self.assertEqual((i["valor"], i["taxa"], i["categoria_bem"]), (520000, 0.38, "varias"), "taxa = média pesada pelo valor")
        self.assertEqual(self.text(f'#app .invest[data-id="{i["id"]}"] .invest-meta'), "Bens · 2 categorias")
        # reabrir: as partes voltam
        self.edit(i["id"])
        self.assertEqual([self.pg.input_value(f'.page-sheet [data-fparte="{k}"]') for k in ("imoveis", "moveis", "veiculos")], ["500.000,00", "20.000,00", ""])

    def test_erro_sem_valor(self):
        self.new_item()
        self.click(SAVE)
        self.assertEqual(self.texts(".page-sheet .msg-error"), ["Coloque o valor."])
        self.assertEqual(self.account('.page-sheet .prefix.error:has(#f-value)'), 1)
        self.assertEqual(self.notice(), "Falta preencher 1 campo")
        self.assertEqual(self.sheet(), "Novo investimento")
        self.assertEqual(self.data()["investimentos"], [])

    def test_erro_sem_taxa(self):
        self.new_item()
        self.click('.page-sheet [data-a="f-idx"][data-v="ipca_mais"]')
        self.type_in("#f-value", "100000")
        self.click(SAVE)
        self.assertEqual(self.texts(".page-sheet .msg-error"), ["Coloque a taxa."])
        self.assertEqual(self.notice(), "Falta preencher 1 campo")
        self.assertEqual(self.data()["investimentos"], [])

    def test_erro_de_terceiros_sem_dizer_de_quem(self):
        self.new_item()
        self.click('.page-sheet [data-a="f-set"][data-k="titular"][data-v="terceiros"]')
        self.assertEqual(self.pg.get_attribute('.page-sheet [data-f="terceiro"]', "placeholder"), "De quem? Ex.: Carla, Pedro, condomínio")
        self.click(SAVE)
        self.assertEqual(sorted(self.texts(".page-sheet .msg-error")), ["Coloque o valor.", "Diga de quem é."])
        self.assertEqual(self.notice(), "Falta preencher 2 campos")

    def test_de_terceiros_salva_o_dono(self):
        self.new_item(base(bancos=BANKS, investimentos=[SAVINGS_ACC]))
        self.click('.page-sheet [data-a="f-set"][data-k="titular"][data-v="terceiros"]')
        self.assertEqual(self.texts('.page-sheet [data-a="f-set"][data-k="terceiro"]'), ["Beto"], "quem já tem dinheiro aqui")
        self.click('.page-sheet [data-a="f-set"][data-k="terceiro"][data-v="Beto"]')
        self.assertEqual(self.pg.input_value('.page-sheet [data-f="terceiro"]'), "Beto")
        self.type_in("#f-value", "100000")
        self.fill_in("#f-nome", "CDB do Beto")
        self.click(SAVE)
        self.assertEqual((self.was_saved("CDB do Beto")["titular"], self.was_saved("CDB do Beto")["terceiro"]), ("terceiros", "Beto"))
        # digitado, sem os espaços
        self.new_item()
        self.click('.page-sheet [data-a="f-set"][data-k="titular"][data-v="terceiros"]')
        self.fill_in('.page-sheet [data-f="terceiro"]', "  Carla ")
        self.type_in("#f-value", "100000")
        self.fill_in("#f-nome", "CDB da Carla")
        self.click(SAVE)
        i = self.was_saved("CDB da Carla")
        self.assertEqual((i["titular"], i["terceiro"]), ("terceiros", "Carla"))
        self.assertIn("De Carla", self.texts(f'#app .invest[data-id="{i["id"]}"] .tag'))

    def test_vencimento_e_liquidez(self):
        self.new_item()
        self.assertEqual(self.text('.page-sheet [data-k="liquidez"].on'), "No vencimento", "CDB: no vencimento")
        self.fill_in("#f-venc", "2027-05-10")
        self.type_in("#f-value", "100000")
        self.fill_in("#f-nome", "CDB com data")
        self.click(SAVE)
        self.assertEqual((self.was_saved()["vencimento"], self.was_saved()["liquidez"]), ("2027-05-10", "vencimento"))
        self.assertIn("Vence 10/05/2027", self.texts('#app .invest .tag'))
        self.new_item()
        self.click('.page-sheet [data-a="f-set"][data-k="liquidez"][data-v="diaria"]')
        self.fill_in("#f-venc", "2027-05-10")
        self.type_in("#f-value", "100000")
        self.click(SAVE)
        self.assertEqual((self.was_saved()["vencimento"], self.was_saved()["liquidez"]), ("2027-05-10", "diaria"))
        self.assertIn("Liquidez diária", self.texts('#app .invest .tag'))

    def test_trocar_o_tipo_traz_os_padroes_mas_mantem_o_rendimento_escolhido(self):
        self.new_item()
        on = lambda: (self.text('.page-sheet [data-a="f-idx"].on'), self.pg.input_value('.page-sheet [data-f="taxa"]'), self.text('.page-sheet [data-k="liquidez"].on'))
        self.click('.page-sheet [data-a="f-tipo"][data-v="lci"]')
        self.assertEqual(on(), ("% do CDI", "90", "No vencimento"))
        self.click('.page-sheet [data-a="f-tipo"][data-v="tesouro"]')
        self.assertEqual(on(), ("Selic +", "0", "Diária"))
        self.click('.page-sheet [data-a="f-idx"][data-v="pre"]')
        self.fill_in('.page-sheet [data-f="taxa"]', "13")
        self.click('.page-sheet [data-a="f-tipo"][data-v="cdb"]')
        self.assertEqual(on(), ("Prefixado", "13", "No vencimento"), "o rendimento escolhido fica; a liquidez é a do tipo")

    def test_banco_novo_no_formulario(self):
        self.new_item()
        self.click('.page-sheet [data-a="f-nb"]')
        self.click('.page-sheet [data-a="f-nbok"]')
        self.assertEqual(self.texts(".page-sheet .msg-error"), ["Dê um nome."])
        self.fill_in('.page-sheet [data-f="nb-nome"]', "banco verde")
        self.click('.page-sheet [data-a="f-nbok"]')
        self.assertEqual(self.text('.page-sheet [data-a="f-banco"].on'), "Banco Verde", "um banco que já existe é reaproveitado")
        self.assertEqual(self.js("T.F.bancosNovos.length"), 0)
        self.click('.page-sheet [data-a="f-nb"]')
        self.fill_in('.page-sheet [data-f="nb-nome"]', "Banco Roxo")
        self.click('.page-sheet [data-a="f-nbcor"][data-v="#B99BFF"]')
        self.click('.page-sheet [data-a="f-nbok"]')
        self.assertEqual(self.text('.page-sheet [data-a="f-banco"].on'), "Banco Roxo")
        self.type_in("#f-value", "100000")
        self.click(SAVE)
        purple = next(b for b in self.data()["bancos"] if b["nome"] == "Banco Roxo")
        self.assertEqual((purple["cor"], self.was_saved()["banco"]), ("#B99BFF", purple["id"]))

    def test_salvar_e_adicionar_outro(self):
        self.new_item()
        self.click('.page-sheet [data-a="f-set"][data-k="titular"][data-v="terceiros"]')
        self.fill_in('.page-sheet [data-f="terceiro"]', "Carla")
        self.click('.page-sheet [data-a="f-tipo"][data-v="lci"]')
        self.click('.page-sheet [data-a="f-banco"][data-v="b-verde"]')
        self.fill_in("#f-nome", "LCI da Carla")
        self.type_in("#f-value", "300000")
        self.click('.page-sheet [data-a="f-salvar"][data-mais]')
        self.assertEqual(self.notice(), "Adicionado. Pode adicionar o próximo.")
        self.assertEqual(self.sheet(), "Novo investimento", "a janela continua aberta")
        self.assertEqual(len(self.data()["investimentos"]), 1)
        self.assertEqual((self.pg.input_value("#f-nome"), self.pg.input_value("#f-value"), self.js("document.activeElement.id")), ("", "", "f-nome"))
        self.assertEqual(self.js("[T.F.tipo, T.F.banco, T.F.titular, T.F.terceiro]"), ["lci", "b-verde", "terceiros", "Carla"], "o próximo começa igual")


# ---------------------------------------------------------------------------------------------------------------
class TestEdit(_InvestScreen):
    """Abrir um investimento: editar, duplicar, excluir e as imagens guardadas."""

    def test_banco_com_duas_pessoas_um_botao_por_pessoa(self):
        """Onde se escolhe o banco, um banco com mais de uma pessoa aparece uma vez por pessoa; o investimento guarda a conta, e o próximo nível de
        cada pessoa conta os investimentos dela."""
        self.invest()
        ana_before = self.js("T.investedInAccount(T.S.d.bancos[0].contas[0], 'b-azul')")
        self.edit("cdb")
        self.assertEqual(self.texts('.page-sheet [data-a="f-banco"]')[:3], ["Banco Azul · Ana", "Banco Azul · Beto", "Banco Verde"])
        self.click('.page-sheet [data-a="f-banco"][data-conta="k-beto"]')
        self.assertEqual(self.text('.page-sheet [data-a="f-banco"].on'), "Banco Azul · Beto")
        self.click('.page-sheet [data-a="f-salvar"]')
        cdb = next(i for i in self.data()["investimentos"] if i["id"] == "cdb")
        self.assertEqual((cdb["banco"], cdb["conta"]), ("b-azul", "k-beto"))
        self.assertEqual(self.js("T.investedInAccount(T.S.d.bancos[0].contas[1], 'b-azul')"), self.js("T.todayValue(T.S.d.investimentos.find(i => i.id === 'cdb'))"),
                         "os 10 mil contam para o Beto")
        self.assertEqual(round(self.js("T.investedInAccount(T.S.d.bancos[0].contas[0], 'b-azul')"), 2),
                         round(ana_before - self.js("T.todayValue(T.S.d.investimentos.find(i => i.id === 'cdb'))"), 2), "e saem da Ana")
        self.assertEqual(self.text('#app .invest[data-id="cdb"] .invest-meta'), "Banco Azul · Beto · CDB", "o card diz de quem é a conta")
        self.edit("cdb")
        self.assertEqual(self.text('.page-sheet [data-a="f-banco"].on'), "Banco Azul · Beto", "aberto de novo, a conta escolhida")

    def test_editar_abre_com_os_dados(self):
        self.invest()
        self.edit("cdb")
        self.assertEqual(self.pg.input_value("#f-nome"), "CDB Azul 2028")
        self.assertEqual(self.pg.input_value("#f-value"), "10.000,00")
        self.assertEqual(self.pg.input_value('.page-sheet [data-f="taxa"]'), "110")
        self.assertEqual(self.pg.input_value("#f-venc"), "2028-03-15")
        self.assertEqual([self.text('.page-sheet [data-a="f-banco"].on'), self.text('.page-sheet [data-k="liquidez"].on')], ["Banco Azul · Ana", "No vencimento"],
                         "o Banco Azul tem a Ana e o Beto: o CDB (meu, de antes, sem a conta) fica na de quem usa o app")
        self.assertEqual(self.texts(".page-sheet .dialog-footer .btn"), ["", "Duplicar", "Salvar"])
        self.assertEqual(self.account('.page-sheet .dialog-footer [data-a="f-excluir"]'), 1, "1.135.0: a lixeira no pé, só o ícone")
        self.assertEqual(self.texts(".page-sheet .invest-actions .btn"), ["Aplicar mais", "Transferir"])
        self.assertEqual(self.account(".page-sheet .imp-field"), 0, "editar não tem os quadrinhos da IA")
        self.invest(base(bancos=BANKS, investimentos=[CDB]))
        self.edit("cdb")
        self.assertEqual(self.texts(".page-sheet .invest-actions .btn"), ["Aplicar mais"], "Transferir só com outro investimento")

    def test_1_74_campos_que_fecham(self):
        """Banco, Tipo, Rendimento, Vencimento e Imagens guardadas fecham num toque no título; fechados, o escolhido ao lado (o aparelho lembra). A
        Observação tem o ícone e a seta no fim, como eles."""
        self.addCleanup(lambda: self.js("(localStorage.removeItem('gerencia.campos'), T.FIELDS_F = null, true)"))
        self.invest()
        self.edit("cdb")
        keys = ["inv-banco", "inv-tipo", "inv-rend", "inv-venc", "inv-fotos"]
        for k in keys:
            self.click(f'.page-sheet .fold-c[data-fold="{k}"] > .lbl')
        vals = self.js("[...document.querySelectorAll('.page-sheet .fold-c.shut > .lbl .fl-val')].map(e => e.textContent)")
        self.assertEqual(vals, ["· Banco Azul · Ana", "· CDB", "· 110% do CDI", "· 15 mar 2028", "· 22,5% a 15%", "· Nenhuma"], "1.93.2: sem imagens, «Nenhuma» ao lado")
        self.assertEqual(self.account('.page-sheet [data-a="f-banco"]:visible') + self.account('.page-sheet [data-a="f-tipo"]:visible') + self.account('.page-sheet [data-a="f-idx"]:visible'), 0)
        self.assertEqual(self.account('.page-sheet [data-f="taxa"]:visible') + self.account('.page-sheet [data-dc="f-venc"] .date-choice-ch:visible') + self.account('.page-sheet [data-a="f-foto-add"]:visible'), 0)
        self.assertEqual(sorted(self.js("JSON.parse(localStorage.getItem('gerencia.campos'))")), sorted(keys), "o aparelho lembra")
        obs = '.page-sheet [data-a="f-obs"]'
        self.assertEqual(self.account(obs + ' svg.field-ic'), 1, "a Observação com o ícone")
        self.assertEqual(self.js(f"getComputedStyle(document.querySelector('{obs}'), '::after').width"), "20px", "e a seta no fim")
        self.click('[data-a="f-salvar"]')
        self.assertEqual(self.was_saved("CDB Azul 2028")["taxa"], 110, "fechados, os dados continuam")
        self.edit("cdb")
        self.assertEqual(self.account('.page-sheet .fold-c.shut'), 6, "abre como ficou; o Imposto de renda começa fechado")
        self.click('.page-sheet .fold-c[data-fold="inv-rend"] > .lbl')
        self.assertEqual(self.pg.input_value('.page-sheet [data-f="taxa"]'), "110")

    def test_editar_salva_no_mesmo_investimento(self):
        self.invest(base(bancos=BANKS, investimentos=[dict(CDB, criado_em="2026-01-10T12:00:00.000Z"), LCI]))
        self.edit("cdb")
        self.fill_in('.page-sheet [data-f="taxa"]', "120")
        self.click(SAVE)
        self.assertEqual(self.notice(), "Investimento salvo")
        invs = self.data()["investimentos"]
        self.assertEqual([i["id"] for i in invs], ["cdb", "lci"])
        self.assertEqual((invs[0]["taxa"], invs[0]["criado_em"], invs[0]["valor"]), (120, "2026-01-10T12:00:00.000Z", 10000))
        self.assertEqual(self.texts('#app .invest[data-id="cdb"] .tag.rate'), ["120% do CDI"])

    def test_mudar_o_valor_poe_a_data_de_hoje(self):
        self.invest(base(bancos=BANKS, investimentos=[dict(PRE, data_valor="2026-08-03")]))
        self.edit("pre")
        self.assertEqual(self.pg.input_value("#f-data"), "2026-08-03")
        self.type_in("#f-value", "1234567")
        self.assertEqual(self.pg.input_value("#f-data"), TODAY_ISO, "o valor novo é o de hoje")
        self.click(SAVE)
        self.assertEqual((self.was_saved()["valor"], self.was_saved()["data_valor"]), (12345.67, TODAY_ISO))

    def test_usar_o_valor_corrigido(self):
        """10.000 a 12% desde 03/08/2026 (segunda): 62 dias úteis até 02/11/2026 (13 semanas, 65 de segunda a sexta, menos
        07/09, 12/10 e Finados, que desde a 1.165.0 não são dias úteis)."""
        self.invest(base(bancos=BANKS, investimentos=[dict(PRE, data_valor="2026-08-03")]))
        self.edit("pre")
        today = 10000 * 1.12 ** (62 / 252)
        self.assertEqual(" ".join(self.text("#adjust-value").split()), f"Hoje: ≈ {brl(today)}, corrigido desde 03/08/2026. Usar este valor")
        # Fecham com o Valor atual
        field = '.page-sheet .form-field:has(> label[for="f-value"])'
        self.assertEqual(self.account(f'{field} #adjust-value'), 1)
        self.click(f'{field} > .lbl')
        self.assertFalse(self.pg.is_visible("#adjust-value"))
        self.assertFalse(self.pg.is_visible('.page-sheet [data-a="f-usar-est"]'))
        self.assertEqual(" ".join(self.text(f"{field} > .lbl").replace("·", " · ").split()), "Valor atual · R$ 10.000,00")
        self.click(f'{field} > .lbl')
        self.click('.page-sheet [data-a="f-usar-est"]')
        self.assertEqual((self.pg.input_value("#f-value"), self.pg.input_value("#f-data")), (brl(today)[3:], TODAY_ISO))
        self.click(SAVE)
        self.assertEqual(self.was_saved()["valor"], round(today, 2))

    def test_o_nome_vem_primeiro(self):
        self.invest()
        self.edit("cdb")
        order = self.js("""[...document.querySelectorAll('.dialog-body > .form-field')].map(c => (c.querySelector(':scope > .lbl, :scope > label') || {}).textContent || '').map(t => t.trim().split('·')[0].trim())""")
        self.assertEqual(order[:2], ["Nome", "De quem"])

    def test_duplicar(self):
        self.invest()
        self.edit("cdb")
        self.click('.page-sheet [data-a="f-duplicar"]')
        self.assertEqual(self.sheet(), "Duplicar investimento")
        self.assertEqual(self.pg.input_value("#f-nome"), "CDB Azul 2028 (cópia)")
        self.assertEqual(self.account('.page-sheet [data-a="f-excluir"]'), 0)
        self.click(SAVE)
        invs = self.data()["investimentos"]
        self.assertEqual(len(invs), 7)
        backup = invs[-1]
        self.assertNotEqual(backup["id"], "cdb")
        self.assertEqual((backup["nome"], backup["valor"], backup["taxa"], backup["banco"]), ("CDB Azul 2028 (cópia)", 10000, 110, "b-azul"))
        self.assertEqual(self.was_saved("CDB Azul 2028")["id"], "cdb", "o original continua")

    def test_excluir_pede_confirmacao(self):
        self.invest()
        self.edit("lci")
        self.click('.page-sheet [data-a="f-excluir"]')
        self.assertEqual(self.sheet(), "Apagar investimento?")
        self.assertIn("LCI Verde sai da lista e dos gráficos. Uma cópia fica em Versões anteriores.", self.sheet_text())
        self.assertEqual(self.texts(".page-sheet .dialog-footer .btn"), ["Cancelar", "Apagar"])
        self.click('.page-sheet [data-a="fechar"]:text-is("Cancelar")')
        self.assertIn("LCI Verde", [i["nome"] for i in self.data()["investimentos"]], "cancelar não exclui")
        self.assertEqual(self.sheet(), "Editar investimento", "Cancelar volta para o investimento")
        self.click('.page-sheet [data-a="f-excluir"]')
        self.click('.page-sheet [data-a="confirmar"]')
        self.assertEqual(self.notice(), "Investimento apagado")
        self.assertNotIn("LCI Verde", [i["nome"] for i in self.data()["investimentos"]])
        self.assertNotIn("LCI Verde", self.names())

    # BUG: o "Apagar investimento?" abre no lugar do formulário; Cancelar (ou o Voltar) fecha tudo e a pessoa perde a
    # edição, em vez de voltar para o investimento (AGENTS.md: "Uma janela aberta de dentro de outra volta para ela no Voltar
    # do celular, no X e no Cancelar"). Reproduzir: abrir um investimento, tocar na lixeira, Cancelar: cai na Carteira.
    def test_cancelar_a_exclusao_volta_para_o_investimento(self):
        self.invest()
        self.edit("lci")
        self.click('.page-sheet [data-a="f-excluir"]')
        self.click('.page-sheet [data-a="fechar"]:text-is("Cancelar")')
        self.assertEqual(self.sheet(), "Editar investimento")


    # imagens do investimento (só guardam, sem IA)
    def test_miniaturas_ver_e_remover(self):
        self.invest(base(bancos=BANKS, investimentos=[dict(CDB, fotos=["a.jpg", "b.jpg"])]))
        self.edit("cdb")
        self.assertEqual(self.pg.get_attribute(".page-sheet .picture img >> nth=0", "data-v"), "a.jpg")
        self.assertEqual(self.account(".page-sheet .picture img"), 2)
        self.assertEqual(self.text('.page-sheet [data-a="f-foto-add"]'), "Guardar")
        self.click('.page-sheet .picture img[data-v="a.jpg"]')
        self.assertEqual((self.sheet(), self.levels_list()), ("Imagem", 2), "abre por cima do investimento")
        self.go_back()
        self.assertEqual((self.sheet(), self.levels_list()), ("Editar investimento", 1), "o Voltar retorna ao investimento")
        self.click('.page-sheet [data-a="f-foto-rm"][data-v="a.jpg"]')
        self.assertEqual(self.js("[...document.querySelectorAll('.page-sheet .picture img')].map(i => i.dataset.v)"), ["b.jpg"])
        self.click(SAVE)
        self.assertEqual(self.was_saved()["fotos"], ["b.jpg"])

    def test_guardar_imagem(self):
        self.new_item()
        with self.pg.expect_file_chooser() as fc:
            self.pg.click('.page-sheet [data-a="f-foto-add"]')
        fc.value.set_files(files=[{"name": "comprovante.png", "mimeType": "image/png", "buffer": PNG}])
        self.pg.wait_for_function("window.GERENCIA_TESTE.F && window.GERENCIA_TESTE.F.fotos.length === 1")
        self.wait()
        self.assertTrue(self.pg.get_attribute(".page-sheet .picture img", "src").startswith("data:image/jpeg"), "a miniatura aparece")
        self.type_in("#f-value", "100000")
        self.click(SAVE)
        photos = self.was_saved()["fotos"]
        self.assertEqual(len(photos), 1)
        self.assertTrue(photos[0].endswith(".jpg"), photos)


# ---------------------------------------------------------------------------------------------------------------
class TestIndices(_InvestScreen):
    def more_invest(self, d=None):
        self.open_(d or base(bancos=BANKS, investimentos=[CDB]), ui={"tab": "mais", "maisTela": "invest"})

    def test_editar_um_indice_a_mao(self):
        self.more_invest()
        self.assertEqual(self.texts("#indices .idx-row .vl"), ["13,65%", "13,75%", "4,5%", "0,1%"])
        self.click('#indices [data-a="indice"][data-v="cdi"]')
        self.assertEqual(self.sheet(), "CDI")
        self.assertEqual(self.pg.input_value("#i-v"), "13,65")
        self.assertIn("Mudar à mão desliga a atualização pelo Banco Central.", self.sheet_text())
        self.fill_in("#i-v", "14,15")
        self.click('.page-sheet [data-a="i-salvar"]')
        self.assertEqual(self.notice(), "Índice atualizado")
        self.assertIsNone(self.sheet())
        ind = self.js("T.S.d.indices")
        self.assertEqual((ind["cdi"], ind["fonte"], ind["auto"]), (14.15, "manual", False))
        self.assertEqual(self.text("#indices .idx-row .vl"), "14,15%")
        self.assertEqual(self.text("#indices .status"), "Valores digitados à mão em 02/11/2026.")
        self.go_to("investimentos")
        self.assertEqual(self.texts('#app .invest[data-id="cdb"] .invest-footer span')[0], f"≈ {brl(yields_month(10000, 0.1415 * 1.1))} por mês", "o investimento rende pelo índice novo")

    def test_indice_invalido_nao_muda(self):
        self.more_invest()
        self.click('#indices [data-a="indice"][data-v="ipca"]')
        self.assertEqual(self.sheet(), "IPCA em 12 meses")
        self.fill_in("#i-v", "abc")
        self.click('.page-sheet [data-a="i-salvar"]')
        self.assertEqual(self.notice(), "Valor inválido")
        self.assertEqual(self.sheet(), "IPCA em 12 meses")
        self.assertEqual(self.js("T.S.d.indices.ipca"), 4.5)

    def test_atualizar_sozinho_liga_e_desliga(self):
        # Em Configurações › Opções › Investimentos
        self.open_(base(bancos=BANKS, investimentos=[CDB]), ui={"tab": "mais", "maisTela": "config", "maisAba": "opcoes"})
        self.js("T.api.indices({ auto: false }).then(d => { T.S.d = T.normalize(d); T.render(); return true; })")
        key = '#op-invest [data-a="indices-auto"]'
        self.assertEqual(self.pg.get_attribute(key, "aria-checked"), "false")
        self.click(key)
        self.assertEqual((self.pg.get_attribute(key, "aria-checked"), self.js("T.S.d.indices.auto")), ("true", True))
        self.click(key)
        self.assertEqual((self.pg.get_attribute(key, "aria-checked"), self.js("T.S.d.indices.auto")), ("false", False))
        self.more_invest()
        self.assertEqual(self.account('#indices [data-a="indices-auto"]'), 0, "não fica mais nos Índices de mercado")


# ---------------------------------------------------------------------------------------------------------------
class TestDueDatesAndOwner(_InvestScreen):
    def test_vence_primeiro_no_inicio(self):
        cases = [("2026-11-02", "hoje", True), ("2026-11-03", "amanhã", True), ("2026-11-22", "em 20 dias", True),
                 ("2027-01-15", "em 74 dias", False), ("2027-06-01", "01/06/2027", False)]
        for due_d, txt, alert in cases:
            with self.subTest(due_d):
                self.open_(base(bancos=BANKS, investimentos=[dict(CDB, vencimento=due_d)]))
                n = self.pg.locator('#app .hl-row:has(.hl-k:text-is("Vence primeiro")) .hl-n')
                self.assertEqual(n.evaluate("e => [...e.childNodes].find(n => n.nodeType === 3 && n.data.trim()).textContent"), txt)
                self.assertEqual("warning" in n.get_attribute("class"), alert, "em destaque até 30 dias")

    def test_avisos_de_vencimento(self):
        # O aviso só na véspera (e no dia), não 30 dias antes
        self.open_(base(bancos=BANKS, investimentos=[dict(CDB, vencimento="2026-11-12"), dict(LCI, vencimento="2026-10-01")]))
        self.assertEqual(self.account('#app .op:has-text("Vence em")'), 0, "em 10 dias: ainda não")
        self.open_(base(bancos=BANKS, investimentos=[dict(CDB, vencimento="2026-11-03"), dict(LCI, vencimento="2026-10-01")]))
        av = self.pg.locator('#app .op:has-text("Vence amanhã")')
        self.assertEqual(av.locator(".op-t span").inner_text(), "CDB Azul 2028 · decida para onde vai o dinheiro")
        self.assertEqual(self.text('#app .op:has-text("venceu") .op-t'), "Um investimento venceu\nLCI Verde")
        self.open_(base(bancos=BANKS, investimentos=[dict(CDB, vencimento="2026-09-15"), dict(LCI, vencimento="2026-10-01")]))
        self.assertEqual(self.text('#app .op:has-text("venceram") .op-t b'), "2 investimentos venceram")
        self.click('#app .op:has-text("venceram")')
        self.assertEqual(self.sheet(), "Editar investimento", "tocar abre o investimento")

    def test_aviso_de_valores_desatualizados(self):
        self.open_(base(bancos=BANKS, investimentos=[dict(CDB, data_valor="2026-08-01"), dict(LCI, data_valor="2026-07-01"), dict(DIN, data_valor="2025-01-01")]))
        self.assertEqual(self.text('#app .op:has-text("Atualize os valores") .op-t span'), "2 investimentos estão sem atualizar há mais de 2 meses",
                         "dinheiro parado não conta")
        self.open_(base(bancos=BANKS, investimentos=[dict(CDB, data_valor="2026-08-01"), LCI]))
        self.assertEqual(self.text('#app .op:has-text("Atualize os valores") .op-t span'), "CDB Azul 2028 está sem atualizar há mais de 2 meses")

    def test_etiqueta_do_dono(self):
        no_name = inv("sn", "Fundo sem dono", 700, "cdi_pct", 100, banco="b-azul", tipo="fundo", titular="terceiros", terceiro="  ")
        self.invest(base(bancos=BANKS, investimentos=[CDB, SAVINGS_ACC, no_name]))
        owner = lambda i: self.pg.locator(f'#app .invest[data-id="{i}"] .tag.mine, #app .invest[data-id="{i}"] .tag.third').inner_text()
        self.assertEqual([owner("cdb"), owner("poup"), owner("sn")], ["Meu", "De Beto", "De Terceiros"])
        self.click('#app [data-a="filtro"][data-v="terc"]')
        self.assertEqual(self.texts('#app [data-a="pessoa-f"]'), ["Todas as pessoas", "Beto", "Terceiros"])


# ---------------------------------------------------------------------------------------------------------------
class TestHomeAssets(_InvestScreen):
    def test_bem_em_partes_perde_por_mes_somando_as_partes(self):
        """Cada parte perde na sua taxa (como no valor de hoje e na Evolução), não na média pesada sobre o total."""
        parts = [{"categoria": "imoveis", "valor": 500000, "taxa": 0}, {"categoria": "veiculos", "valor": 60000, "taxa": 15},
                  {"categoria": "moveis", "valor": 20000, "taxa": 10}]
        home = inv("casa", "Casa e carro", 580000, "deprecia", 1.9, tipo="bens", partes=parts)
        self.invest(base(bancos=BANKS, investimentos=[home]))
        awaited = 60000 * (1 - 0.85 ** (1 / 12)) + 20000 * (1 - 0.9 ** (1 / 12))
        self.assertIn(f"perde ≈ {brl(awaited)} por mês", self.text('#app .invest[data-id="casa"] .invest-footer'))

    def test_cartao_dos_bens_na_carteira(self):
        self.invest(assets=ASSETS)
        for filter_sel, n in (("todos", 1), ("meus", 1), ("terc", 0)):
            with self.subTest(filter_sel):
                self.click(f'#app [data-a="filtro"][data-v="{filter_sel}"]')
                self.assertEqual(self.account("#app .invest-ro"), n)
        self.click('#app [data-a="filtro"][data-v="meus"]')
        c = "#app .invest-ro"
        self.assertEqual((self.text(c + " .invest-name"), self.text(c + " .invest-value"), self.text(c + " .invest-meta")), ("Bens da casa", "R$ 12.000,00", "InventarIA · 7 itens"))
        self.assertEqual(self.texts(c + " .tag"), ["Só leitura", "Meu"])
        self.assertEqual(self.texts(c + " .invest-footer span"), ["perde ≈ R$ 141,67 por mês", "o valor muda no InventarIA"])
        self.assertEqual(self.summary()[1], "R$ 17.300", "os bens não entram no total dos investimentos")

    def test_cartao_dos_bens_some_com_banco_ou_busca(self):
        self.invest(assets=ASSETS)
        self.click('#app [data-a="banco-f"][data-v="b-azul"]')
        self.assertEqual(self.account("#app .invest-ro"), 0, "com um banco escolhido")
        self.click('#app [data-a="banco-f"]:text-is("Todos os bancos")')
        self.fill_in("#q", "cdb")
        self.assertEqual(self.account("#app .invest-ro"), 0, "a busca não é dele")
        self.fill_in("#q", "bens")
        self.assertEqual((self.account("#app .invest-ro"), self.names()), (1, []), "buscar bens acha o cartão")

    def test_janela_bens_da_casa(self):
        self.invest(assets=ASSETS)
        self.click("#app .invest-ro")
        self.assertEqual(self.sheet(), "Bens da casa")
        self.assertEqual(self.texts(".page-sheet .assets-evo b"), [brl(ASSETS_1, 0), brl(ASSETS_5, 0), brl(ASSETS_10, 0)], "quanto valem em 1, 5 e 10 anos")
        self.assertEqual(self.texts(".page-sheet .stat-duo b"), ["R$ 12.000", "R$ 1.700"])
        rows = self.texts(".page-sheet .assets-l")
        self.assertEqual([l.split("\n") for l in rows], [["Móveis", "4 itens · −10% ao ano", "R$ 7.000"], ["Eletrônicos", "3 itens · −20% ao ano", "R$ 5.000"],
                                                           ["Sala", "4 itens", "R$ 8.000"], ["Quarto", "3 itens", "R$ 4.000"]])
        # A janela sem o link para a Evolução
        self.assertEqual(self.account('.page-sheet [data-a="bens-evolucao"]'), 0)

    def test_bens_de_valor_alto_cabem_no_celular_pequeno(self):
        """Quanto valem em 1, 5 e 10 anos: com a casa e o carro, o fim do número virava «…» no celular."""
        house = {"id": "imoveis", "nome": "Imóveis", "taxa": 0, "hoje": 912000, "registrado": 912000, "n": 1}
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": 390, "height": 844}))
        self.pg.set_viewport_size({"width": 320, "height": 800})
        self.invest(assets={**ASSETS, "hoje": 924000, "registrado": 927000, "n": 8, "categorias": [house, *ASSETS["categorias"]]})
        self.pg.wait_for_timeout(400)  # o ajuste de quem muda o tamanho da tela já passou: num celular, ela é pequena desde o começo
        self.click("#app .invest-ro")
        self.assertEqual(self.texts(".page-sheet .assets-evo b")[0], brl(912000 + ASSETS_1, 0))
        self.assertTrue(self.fits(".page-sheet .assets-evo b"), "nenhum número cortado")

    def test_patrimonio_com_e_sem_os_bens(self):
        my_month = brl(YIELDS["cdb"] + YIELDS["lci"] + YIELDS["tes"], 0)
        self.open_(base(bancos=BANKS, investimentos=INVS), assets=ASSETS)
        self.assertEqual(self.scoreboard(), ("Patrimônio de R$ 29.300", [("Investido", "R$ 17.300"), ("Bens", "R$ 12.000"), ("Por mês", "+" + my_month)]),
                         "17.300 seus + 12.000 em bens; terceiros fora")
        self.assertEqual(self.text('#app .hl-row[data-a="bens"]').split("\n"), ["Bens da casa", "7 itens no InventarIA", "R$ 12.000", "perdem ≈ R$ 1.700/ano"])
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.assertEqual(self.scoreboard(), ("Patrimônio de R$ 17.300", [("Investimentos", "4"), ("Bancos", "2"), ("Por mês", "+" + my_month)]))
        self.assertEqual(self.account('#app .hl-row[data-a="bens"]'), 0)

    def test_bens_de_terceiros_ficam_fora_do_patrimonio(self):
        car = inv("carro", "Carro do Beto", 30000, "deprecia", 15, tipo="bens", categoria_bem="veiculos", liquidez="diaria", titular="terceiros", terceiro="Beto")
        motorcycle = inv("moto", "Moto", 8000, "deprecia", 15, tipo="bens", categoria_bem="veiculos", liquidez="diaria")
        self.open_(base(bancos=BANKS, investimentos=INVS + [car, motorcycle]))
        pat, cols = self.scoreboard()
        self.assertEqual(pat, "Patrimônio de R$ 25.300", "17.300 + a moto; o carro do Beto fica fora")
        self.assertEqual(cols[:2], [("Investido", "R$ 17.300"), ("Bens", "R$ 8.000")])

    def test_evolucao_com_os_bens_embaixo(self):
        self.invest(assets=ASSETS, ui={"sec": "evolucao", "gAnos": 5})
        today, in5 = self.stat()
        self.assertEqual(today, ("Hoje", "R$ 19.600", "mais R$ 12.000 em bens"), "1.192.0: o número grande é o da linha")
        self.assertEqual(self.js("Math.round(T.CACHE.proj.pts[0].valor)"), 19600)
        self.assertEqual(in5[1], self.js("T.brl(T.CACHE.proj.pts.at(-1).valor, 0)"))
        self.assertRegex(in5[2], r"^\+R\$ [\d.]+ de rendimentomais R\$ [\d.]+ em bens")
        self.assertEqual(self.text("#inv-evolucao .stat-duo small span"), f"mais {brl(ASSETS_5, 0)} em bens (−{brl(12000 - ASSETS_5, 0)})")
        cx = self.js("[...document.querySelectorAll('#inv-evolucao .stat-duo b, #inv-evolucao .stat-duo small')].map(e => e.getBoundingClientRect()).map(r => [r.top, r.bottom])")
        self.assertLessEqual(cx[0][1], cx[1][0] + 1, "o número e a frase, um embaixo do outro")
        self.assertLessEqual(cx[2][1], cx[3][0] + 1)
        self.assertTrue(self.summary()[0].endswith(" · mais R$ 12.000 em bens"), "a Carteira explica a diferença entre os dois totais")
        self.assertIn("Bens", self.texts("#app .leg span"))
        self.assertEqual(self.account("#ch-evo .l-assets"), 1)
        self.assertEqual(self.tc("#app .table thead th")[-1], "Bens", "a coluna Bens na tabela por ano")
        self.scope("terc")
        self.assertEqual(self.stat()[0][:2], ("Hoje", "R$ 2.300"), "os bens são seus: fora de De terceiros")
        self.assertEqual(self.account("#ch-evo .l-assets"), 0)

    def test_ocultar_bens_na_evolucao(self):
        self.invest(ui={"sec": "evolucao"})
        self.assertEqual(self.account('#app [data-k="gSemBens"]'), 0, "sem bens, sem a chave")
        motorcycle = inv("moto", "Moto", 8000, "deprecia", 15, tipo="bens", categoria_bem="veiculos", liquidez="diaria")
        self.invest(base(bancos=BANKS, investimentos=INVS + [motorcycle]), assets=ASSETS, ui={"sec": "evolucao"})
        self.assertEqual(self.stat()[0][1:], ("R$ 27.600", "mais R$ 12.000 em bens"), "19.600 + 8.000 da moto, e os 12.000 da casa embaixo")
        self.assertEqual(self.pg.get_attribute('#app [data-k="gSemBens"]', "aria-checked"), "false", "começa desligado")
        self.click('#app [data-k="gSemBens"]')
        self.assertEqual(self.stat()[0], ("Hoje", "R$ 19.600", ""), "só os investimentos")
        self.assertEqual(self.account("#ch-evo .l-assets"), 0)
        self.assertNotIn("Bens", self.texts("#app .leg span"))
        self.assertEqual(self.pg.get_attribute('#app [data-k="gSemBens"]', "aria-checked"), "true")

    def test_ocultar_bens_na_divisao(self):
        self.invest(assets=ASSETS, ui={"sec": "divisao"})
        self.assertEqual(self.comps()[1], ("Bens da casa", "7 itens · perdem ≈ R$ 1.700/ano", "R$ 12.000", "38,0%"))
        self.assertEqual(self.stat()[0][1], "R$ 31.600")
        self.click('#app [data-k="gSemBens"]')
        self.assertNotIn("Bens da casa", [c[0] for c in self.comps()])
        self.assertEqual(self.stat()[0][1], "R$ 19.600")

    def test_so_bens_na_evolucao(self):
        """Sem investimentos seus nem aporte: só a linha dos bens perdendo valor."""
        self.invest(base(bancos=BANKS, investimentos=[SAVINGS_ACC]), assets=ASSETS, ui={"sec": "evolucao", "escopo": "meu", "gAnos": 5})
        self.assertEqual(self.stat(), [("Bens hoje", "R$ 12.000", ""), ("Em 5 anos", brl(ASSETS_5, 0), f"perdem {brl(12000 - ASSETS_5, 0)}")])
        self.assertEqual(self.texts("#app .leg span"), ["Bens"])
        self.assertEqual(self.js("[...document.querySelectorAll('#ch-evo svg path')].map(p => p.getAttribute('class'))"), ["l-assets only"])

    def test_so_bens_que_valorizam_na_evolucao(self):
        """Com os bens valorizando, o número dizia «perdem −R$ 3.315»."""
        up = {**ASSETS, "perde_ano": -600, "categorias": [dict(c, taxa=-5) for c in ASSETS["categorias"]]}
        self.invest(base(bancos=BANKS, investimentos=[SAVINGS_ACC]), assets=up, ui={"sec": "evolucao", "escopo": "meu", "gAnos": 5})
        self.assertEqual(self.stat()[1], ("Em 5 anos", brl(12000 * 1.05 ** 5, 0), f"valorizam {brl(12000 * 1.05 ** 5 - 12000, 0)}"))

    def test_somar_os_bens_desligado(self):
        self.open_(base(bancos=BANKS, investimentos=INVS, ajustes={"corrigir": True, "bens": False}), assets=ASSETS)
        self.assertEqual(spaces(self.pg.get_attribute(".scoreboard-num", "aria-label")), "Patrimônio de R$ 17.300")
        self.assertEqual(self.account('#app .hl-row[data-a="bens"]'), 0)
        self.go_to("investimentos")
        self.assertEqual(self.account("#app .invest-ro"), 0)
        self.mode("divisao")
        self.assertNotIn("Bens da casa", [c[0] for c in self.comps()])


# ---------------------------------------------------------------------------------------------------------------
class TestHowOwnerLikes(_InvestScreen):
    def test_numeros_grandes_cabem(self):
        big = inv("g", "CDB Grande", 98765432.1, "pre", 12, banco="b-azul")
        self.invest(base(bancos=BANKS, investimentos=[big, PRE]), ui={"sec": "evolucao", "gAnos": 50})
        self.assertTrue(self.fits("#app .stat-duo b"), f"Hoje e Em 50 anos inteiros: {self.stat()}")
        sizes = self.js("[...document.querySelectorAll('#app #inv-evolucao .stat-duo b')].map(b => getComputedStyle(b).fontSize)")
        self.assertEqual(len(set(sizes)), 1, f"os dois do mesmo tamanho ({sizes})")
        self.mode("carteira")
        self.assertTrue(self.fits("#app .invest-value"), self.texts("#app .invest-value"))

    def test_botoes_lado_a_lado_alinhados(self):
        box = lambda sel: self.js("[...document.querySelectorAll(a)].map(e => { const r = e.getBoundingClientRect(); return [Math.round(r.top), Math.round(r.height), Math.round(r.width)]; })", sel)
        ap = {"id": "ap1", "tipo": "despesa", "aporte": True, "descricao": "Aporte", "valor": 500, "dia": 6, "inicio": "2026-01"}
        self.invest(base(bancos=BANKS, investimentos=[PRE], recorrencias=[ap]), ui={"sec": "evolucao"})
        for sel in ("#app .btns-2 .btn", "#app .chips.c5 .chip"):
            with self.subTest(sel):
                cx = box(sel)
                self.assertGreater(len(cx), 1)
                if self.js("!!document.querySelector('#app .chips.c5.choice-two')") and sel.endswith(".chip"):
                    # No celular, os cinco não cabem numa linha com o ícone e a letra de sempre: duas colunas iguais, o último sozinho na linha (o
                    # no-clipping.js)
                    self.assertEqual(len({h for _, h, _ in cx}), 1, f"da mesma altura ({cx})")
                    self.assertEqual(len({t for t, _, _ in cx}), 3, f"em três linhas ({cx})")
                    cx = cx[:-1]
                else:
                    self.assertEqual(len({(t, h) for t, h, _ in cx}), 1, f"na mesma linha e da mesma altura ({cx})")
                self.assertLessEqual(max(w for *_, w in cx) - min(w for *_, w in cx), 1, f"da mesma largura ({cx})")
        self.click('#nav [data-a="novo"]')
        cx = box(".page-sheet .dialog-footer .btn")
        self.assertEqual(len({(t, h) for t, h, _ in cx}), 1, f"Salvar e adicionar outro e Salvar alinhados ({cx})")

    def test_ia_desligada_some_do_invest(self):
        self.invest(base(bancos=BANKS, investimentos=INVS), ui={"filtro": "terc", "pessoa": "Carla"})
        self.assertEqual(self.text("#app .ai-balances-btn"), "Atualizar investimentos de Carla com IA", "com a IA ligada")
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.texts(".page-sheet .imp-tile")[:2], ["Colar mensagem", "Escolher fotos"])
        without_ai = {"corrigir": True, "ia": False}
        self.invest(base(bancos=BANKS, investimentos=INVS, ajustes=without_ai), ui={"filtro": "terc", "pessoa": "Carla"})
        self.assertEqual(self.account("#app .ai-balances-btn"), 0)
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.account(".page-sheet .imp-field"), 0, "sem os quadrinhos da IA")
        self.invest(base(bancos=BANKS, ajustes=without_ai))
        self.assertFalse(self.pg.locator('#app .empty-text [data-a="ia"]').is_visible(), "sem o Ler print com IA")
        self.assertTrue(self.pg.locator('#app [data-a="novo-inv"]').is_visible())


# ---------------------------------------------------------------------------------------------------------------
class TestAddKnowsWhere(_InvestScreen):
    """O PADROES.md, «O Adicionar sabe onde está»: o + do Invest vem com o banco e a pessoa escolhidos nos Filtros."""

    def test_com_um_banco_escolhido_o_novo_investimento_ja_vem_nele(self):
        self.open_(base(bancos=BANKS, investimentos=INVS), ui={"tab": "investimentos", "filtro": "todos", "banco": "b-verde"})
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.sheet(), "Novo investimento")
        self.assertEqual(self.js("T.F.banco"), "b-verde")
        self.assertIn("Banco Verde", self.text('.page-sheet [data-a="f-banco"].on'))

    def test_com_uma_pessoa_de_terceiros_ja_vem_de_terceiros_dela(self):
        self.open_(base(bancos=BANKS, investimentos=INVS), ui={"tab": "investimentos", "filtro": "terc", "pessoa": "Beto", "banco": None})
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.js("[T.F.titular, T.F.terceiro]"), ["terceiros", "Beto"])

    def test_um_banco_que_saiu_nao_vem_junto(self):
        self.open_(base(bancos=BANKS, investimentos=INVS), ui={"tab": "investimentos", "filtro": "todos", "banco": "b-que-saiu"})
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.js("T.F.banco"), "b-azul", "o de sempre (o primeiro banco), não o que saiu")


# ---------------------------------------------------------------------------------------------------------------
class TestComputer(_InvestScreen):
    """Com 1000 px ou mais: barra lateral com os bancos e as pessoas."""
    WIDTH, HEIGHT = 1280, 900

    def test_1_127_1_sem_o_buscar_na_barra_lateral(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.assertEqual(self.account('#sidebar [data-a="buscar"]'), 0)
        self.assertEqual(self.js("[...document.querySelectorAll('#sidebar .side-nav > *')].map(e => e.textContent.trim())"),
                         ["Agora", "Caixa", "Investimentos", "Gráficos", "Relatório", "Mais"])

    def test_tecla_barra_abre_a_busca_em_todos(self):
        self.open_(base(bancos=BANKS, investimentos=INVS), ui={"tab": "mais", "maisTela": "sobre", "filtro": "terc", "banco": "b-verde"})  # Uma tela sem o Procurar
        self.pg.keyboard.press("/")
        self.wait()
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.filtro, T.S.ui.banco, document.activeElement.id]"), ["investimentos", "todos", None, "q"])
        self.assertEqual(len(self.names()), 6)

    def test_banco_e_pessoa_da_barra_lateral_abrem_a_carteira_filtrada(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.assertEqual([t.split("\n")[1] for t in self.texts('#sidebar [data-a="lado-banco"]')], ["Banco Azul", "Banco Verde", "Sem banco"])
        self.click('#sidebar [data-a="lado-banco"][data-v="b-verde"]')
        self.assertEqual(self.names(), ["LCI Verde", "Poupança do Beto"])
        self.assertEqual(self.pg.get_attribute('#sidebar [data-a="lado-banco"][data-v="b-verde"]', "aria-current"), "page")
        self.click('#sidebar [data-a="pessoa"][data-v="Beto"]')
        self.assertEqual(self.names(), ["Poupança do Beto"])
        self.assertEqual(self.js("[T.S.ui.filtro, T.S.ui.pessoa, T.S.ui.banco]"), ["terc", "Beto", None])

    # (era bug)
    def test_esconder_valores_tambem_no_invest(self):
        self.open_(base(bancos=BANKS, investimentos=INVS), ui={"tab": "investimentos"})
        self.assertEqual(self.account('.top-acts [data-a="olho"]'), 1)
        self.click('.top-acts [data-a="olho"]')
        self.assertEqual(set(self.texts("#app .invest-value")), {"R$ •••••"})


if __name__ == "__main__":
    unittest.main()
