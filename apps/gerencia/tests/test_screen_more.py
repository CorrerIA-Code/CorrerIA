"""A tela do GerencIA nas áreas Início, Mais e navegação, testada num Chromium de verdade (sem servidor).

Confere o que a pessoa vê e faz: boas-vindas e exemplo, os cards e avisos do Início com os números batendo com os
dados, Mais (o menu e as telas: bancos, categorias, fixos, Configurações, Sobre), dicas de economia, abas e o que fica guardado,
barra lateral no computador, o Voltar do celular com janelas umas sobre as outras, conflito ao salvar, avisos e
números longos. Os cálculos puros ficam em tests/test_screen.py; a base e os ajudantes, em tests/screen_base.py.
Para andar rápido, as animações do CSS ficam desligadas nestes testes (o comportamento é o mesmo).

Um teste marcado com @unittest.expectedFailure mostra um defeito achado (comentário "BUG"): quando for corrigido,
ele passa a "unexpected success" e o marcador sai.

Dados sempre inventados (Ana, Beto, Carla, Banco Azul, Banco Verde): nunca nomes, bancos ou valores reais.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

from tests.base import ROOT, temp_folder
from tests.screen_base import Screen, base, spaces, BANKS

def brl0(v):
    """Como o app mostra um valor sem centavos (R$ 1.234)."""
    return "R$ " + f"{int(v + 0.5):,}".replace(",", ".")

def yields_month(v, r):
    """O rendimento de um mês de quem rende r ao ano."""
    return max(0.0, v * ((1 + r) ** (1 / 12) - 1))

# ---------------------------------------------------------------------------------------------------------------
# dados de exemplo (inventados)

# o caixa de novembro: entrou 5.000 e saiu 1.200; a luz de outubro atrasou, a internet vence em 3 dias e a academia em 6
ENTRY_DATA = [
    {"id": "l-sal", "tipo": "receita", "descricao": "Salário", "valor": 5000, "data": "2026-11-01", "pago": True, "conta": "k-verde", "categoria": "c-salario"},
    {"id": "l-alug", "tipo": "despesa", "descricao": "Aluguel", "valor": 1200, "data": "2026-11-01", "pago": True, "conta": "k-verde", "categoria": "c-moradia"},
    {"id": "l-luz", "tipo": "despesa", "descricao": "Luz", "valor": 150, "data": "2026-10-30", "pago": False, "categoria": "c-contas"},
    {"id": "l-net", "tipo": "despesa", "descricao": "Internet", "valor": 100, "data": "2026-11-05", "pago": False, "categoria": "c-contas"},
    {"id": "l-acad", "tipo": "despesa", "descricao": "Academia", "valor": 90, "data": "2026-11-08", "pago": False, "categoria": "c-saude"},
]

# valores de hoje (02/11/2026): o valor de hoje é o próprio valor
INV_CDB = {"id": "i-cdb", "nome": "CDB Azul", "banco": "b-azul", "tipo": "cdb", "valor": 10000, "data_valor": "2026-11-02", "indexador": "cdi_pct",
           "taxa": 100, "liquidez": "vencimento", "vencimento": "2027-11-03", "titular": "meu"}
INV_TES = {"id": "i-tes", "nome": "Tesouro Verde", "banco": "b-verde", "tipo": "tesouro", "valor": 4000, "data_valor": "2026-11-02", "indexador": "selic_mais",
           "taxa": 0, "liquidez": "diaria", "titular": "meu"}
INV_CARLA = {"id": "i-carla", "nome": "Poupança da Carla", "banco": "b-verde", "tipo": "poupanca", "valor": 2500, "data_valor": "2026-11-02",
             "indexador": "poupanca", "taxa": 0, "liquidez": "diaria", "titular": "terceiros", "terceiro": "Carla"}
INVS = [INV_CDB, INV_TES, INV_CARLA]
MY_YIELD = yields_month(10000, 0.1365) + yields_month(4000, 0.1375)  # CDI 13,65% e Selic 13,75% (índices da base)

# bens do InventarIA como o servidor entrega (/api/bens), inventados
ASSETS = {"ok": True, "hoje": 30000, "registrado": 36000, "perde_ano": 4200, "n": 12, "versao": "1.18.0",
        "categorias": [{"id": "eletronicos", "nome": "Eletrônicos", "taxa": 20, "registrado": 16000, "hoje": 12000, "n": 5},
                       {"id": "moveis", "nome": "Móveis", "taxa": 10, "registrado": 20000, "hoje": 18000, "n": 7}],
        "comodos": [{"id": "sala", "nome": "Sala", "hoje": 20000, "n": 8}, {"id": "quarto", "nome": "Quarto", "hoje": 10000, "n": 4}]}

# fixos: salário, aluguel, internet no cartão, IPTU uma vez por ano e uma academia que parou em outubro
RECURRINGS = [
    {"id": "r-sal", "tipo": "receita", "descricao": "Salário", "valor": 5000, "dia": 5, "inicio": "2026-01", "conta": "k-verde", "categoria": "c-salario"},
    {"id": "r-alug", "tipo": "despesa", "descricao": "Aluguel", "valor": 1200, "dia": 10, "inicio": "2026-01", "conta": "k-verde", "categoria": "c-moradia"},
    {"id": "r-net", "tipo": "despesa", "descricao": "Internet", "valor": 100, "dia": 15, "inicio": "2026-01", "conta": "k-ana", "cartao": True, "categoria": "c-contas"},
    {"id": "r-iptu", "tipo": "despesa", "descricao": "IPTU", "valor": 800, "dia": 1, "inicio": "2026-02", "freq": "anual", "categoria": "c-impostos"},
    {"id": "r-acad", "tipo": "despesa", "descricao": "Academia", "valor": 90, "dia": 3, "inicio": "2025-01", "fim": "2026-10", "categoria": "c-saude"},
]

# uma assinatura com plano anual mais barato e a dica como o servidor entrega (/api/dicas), com o preço já conferido
SPOTIFY = {"id": "r-spot", "tipo": "despesa", "descricao": "Spotify", "valor": 23.9, "dia": 22, "inicio": "2026-01", "conta": "k-ana", "cartao": True,
           "categoria": "c-assinaturas"}
_SUBS = {"chave": "r:r-spot", "rid": "r-spot", "origem": "fixo", "servico": "spotify", "nome": "Spotify", "descricao": "Spotify", "valor": 23.9, "freq_anual": False,
        "conta": "k-ana", "cartao": True, "categoria": "c-assinaturas", "dia": 22, "fonte": "https://www.spotify.com/br-pt/premium/", "dominio": "spotify.com",
        "conferido": "2026-10-18", "status": "ok", "texto": "Dá para economizar no plano anual.", "plano": "Premium Individual", "moeda": "BRL",
        "mensal": 23.9, "anual": 239, "pct": 16.7, "economia_ano": 47.8, "preco_anual": 239, "estimado": False}
SPOTIFY_HINT = "anual:r:r-spot"
TIPS = {"dicas": [dict(_SUBS, id=SPOTIFY_HINT)], "assinaturas": [_SUBS], "conferindo": False,
         "catalogo": ["Nabu Casa", "Claude", "Spotify", "Microsoft 365", "Deezer"], "dolar": None}

# restaurantes: outubro bem acima da média de julho a setembro
RESTAURANTS = [{"id": f"rest{m}", "tipo": "despesa", "descricao": "Restaurante", "valor": v, "data": f"2026-{m:02d}-15", "pago": True, "categoria": "c-restaurantes"}
                for m, v in ((7, 400), (8, 450), (9, 500), (10, 900))]

NO_ANIMATION = "*, *::before, *::after { transition: none !important; animation: none !important; }"

# ---------------------------------------------------------------------------------------------------------------
class MoreScreen(Screen):
    """A base da tela com ajudantes a mais e sem animações."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.pg.add_style_tag(content=NO_ANIMATION)
        cls.pg.set_default_timeout(5000)  # um clique que não acha o botão falha logo, sem esperar 30 s

    def open_(self, d=None, ui=None, assets=None, promos=None):
        # um pedido de dicas (ou das promoções) agendado por um teste anterior não entra no meio deste
        self.js("(clearTimeout(T.tipsSchedule), clearTimeout(T.tipsTimer), clearTimeout(T.promosTimer), true)")
        super().open_(d, ui, assets, promos)

    def wait_for_notice(self, part, ms=3000):
        """Espera o aviso (toast) com este texto e devolve o texto inteiro."""
        self.pg.wait_for_function("t => { const e = document.getElementById('toast'); return e.classList.contains('on') && e.textContent.includes(t); }",
                                  arg=part, timeout=ms)
        return self.notice()

    def kept(self):
        """O que a tela guardou no aparelho (localStorage): abas, filtros e modos."""
        return self.js("JSON.parse(localStorage.getItem('gerencia.ui') || '{}')")

    def replace_api(self, name, js_body):
        """Troca uma função da api por uma falsa (JavaScript) até o fim do teste."""
        self.js("(window.__api0 = window.__api0 || {}, (a[0] in window.__api0) || (window.__api0[a[0]] = T.api[a[0]]), "
                "T.api[a[0]] = new Function('return (' + a[1] + ')')(), true)", [name, js_body])
        self.addCleanup(lambda: self.js("(T.api[a] = window.__api0[a], delete window.__api0[a], true)", name))

    def pairs(self, sel):
        """[rótulo, valor] de cada coluna (span + b), pelo texto de verdade (sem as maiúsculas do CSS)."""
        return self.js("[...document.querySelectorAll(a)].map(d => [d.querySelector('span').textContent.trim(), d.querySelector('b').textContent.trim()])", sel)

    def row(self, sel, contains):
        """O texto do primeiro elemento que contém este texto (como aparece, com os espaços juntados), ou None."""
        return self.js("(e => e ? e.innerText.replace(/\\s+/g, ' ').trim() : null)([...document.querySelectorAll(a[0])].find(e => e.innerText.includes(a[1])))",
                       [sel, contains])

    def scoreboard_label(self):
        return self.js("document.querySelector('.scoreboard-num').getAttribute('aria-label')")

    def visible(self, sel):
        return self.pg.locator(sel).first.is_visible() if self.account(sel) else False

    def clipped(self, sel):
        """[(texto, scrollWidth, clientWidth)] dos elementos cujo conteúdo não cabe (número cortado)."""
        return self.js("[...document.querySelectorAll(a)].filter(e => e.scrollWidth > e.clientWidth + 1).map(e => [e.textContent, e.scrollWidth, e.clientWidth])", sel)

# ---------------------------------------------------------------------------------------------------------------
class TestWelcomeAndSample(MoreScreen):
    def test_sem_dados_mostra_boas_vindas_com_os_caminhos_para_comecar(self):
        self.open_(base())
        self.assertIn("Vamos começar", self.screen())
        buttons = [t.strip() for t in self.texts(".intro button")]
        self.assertEqual(buttons, ["Cadastrar salário e gastos fixos", "Cadastrar investimento", "Ler fatura ou print com IA", "Importar backup", "Ver com dados de exemplo"])
        self.assertEqual(self.account(".scoreboard-cols"), 0, "sem números ainda")
        # Num cartão, com uma frase, e ele não dobra
        self.assertEqual([self.account(".card.intro .maislead, .card.intro p"), self.account(".card.intro.fold")], [1, 0])

    def test_boas_vindas_sem_o_botao_de_ia_com_a_ia_desligada(self):
        self.open_(base(ajustes={"ia": False}))
        self.assertFalse(self.visible('.intro [data-a="ia"]'), "Ler fatura ou print com IA some com a IA desligada")
        self.assertTrue(self.visible('.intro [data-a="novo-inv"]'))

    def test_ver_com_dados_de_exemplo_carrega_e_avisa_que_e_exemplo(self):
        self.open_(base())
        self.click('[data-a="carregar-exemplo"]')
        self.assertEqual(self.wait_for_notice("Exemplo"), "Exemplo carregado")
        d = self.data()
        self.assertTrue(d["exemplo"])
        self.assertTrue(d["investimentos"] and d["lancamentos"] and d["recorrencias"] and d["bancos"], "investimentos, caixa e bancos de exemplo")
        self.assertIn("Patrimônio", self.js("document.querySelector('.scoreboard-header').textContent"))
        self.assertIn("Exemplo. Para usar os seus valores, apague o exemplo.", self.text(".example"))
        self.assertTrue(self.visible('.example [data-a="apagar-exemplo"]'))

    def test_apagar_exemplo_pede_confirmacao_e_volta_ao_comeco(self):
        self.open_(base())
        self.click('[data-a="carregar-exemplo"]')
        self.click('[data-a="apagar-exemplo"]')
        self.assertEqual(self.sheet(), "Apagar exemplo?")
        self.click('.dialog-footer [data-a="confirmar"]')
        d = self.data()
        self.assertEqual((d["exemplo"], d["bancos"], d["investimentos"], d["lancamentos"], d["recorrencias"]), (False, [], [], [], []))
        self.assertEqual(self.wait_for_notice("Exemplo apagado"), "Exemplo apagado")
        self.assertIn("Vamos começar", self.screen())
        self.assertEqual(self.account(".example"), 0, "sem o aviso de exemplo")

    def test_cancelar_apagar_exemplo_mantem_os_dados(self):
        self.open_(base())
        self.click('[data-a="carregar-exemplo"]')
        n = len(self.data()["investimentos"])
        self.click('[data-a="apagar-exemplo"]')
        self.click('.dialog-footer [data-a="fechar"]')
        self.assertIsNone(self.sheet())
        self.assertEqual(len(self.data()["investimentos"]), n)
        self.assertTrue(self.data()["exemplo"])

# ---------------------------------------------------------------------------------------------------------------
class TestStartScreen(MoreScreen):
    def test_so_com_caixa_o_placar_mostra_o_saldo_e_o_mes(self):
        self.open_(base(bancos=BANKS, lancamentos=ENTRY_DATA))
        self.assertEqual(self.scoreboard_label(), "Saldo em caixa de R$ 3.800")
        self.assertEqual(self.pairs(".scoreboard-cols > div"), [["Entrou", "R$ 5.000"], ["Saiu", "R$ 1.200"], ["Sobrou", "R$ 3.800"]])

    def test_o_gasto_previsto_acompanha_a_virada_do_dia_e_do_mes(self):
        """O app aberto de um dia para o outro, sem nada mudar nos dados: a previsão é pedida de novo, e a do mês que acabou some."""
        self.replace_api("previsao", "async () => ({ mes: GERENCIA_TESTE.compToday(), previsto: 1000 + ++window.__asked, media: 0 })")
        self.addCleanup(lambda: self.pg.clock.set_fixed_time("2026-11-02T10:00:00-03:00"))
        inv = {"id": "i1", "nome": "CDB Azul", "banco": BANKS[0]["id"], "tipo": "cdb", "valor": 1000, "data_valor": "2026-11-02", "indexador": "cdi_pct", "taxa": 100, "liquidez": "diaria"}
        self.pg.clock.set_fixed_time("2026-11-29T10:00:00-03:00")
        self.js("(window.__asked = 0, true)")
        self.open_(base(bancos=BANKS, lancamentos=ENTRY_DATA, investimentos=[inv]))
        draw = lambda: (self.js("(T.render(), true)"), self.wait(), self.text("#cash-forecast"))[-1]
        self.assertEqual((draw(), draw()), ("Gasto previsto no mês R$ 1.001",) * 2, "no mesmo dia, um pedido só")
        self.pg.clock.set_fixed_time("2026-11-30T10:00:00-03:00")
        draw()
        self.assertEqual(draw(), "Gasto previsto no mês R$ 1.002", "outro dia, outra conta")
        self.pg.clock.set_fixed_time("2026-12-01T00:10:00-03:00")
        self.js("(T.api.previsao = () => new Promise(() => {}), true)")
        self.js("(T.render(), true)")
        self.assertEqual(self.account("#cash-forecast"), 0, "a de novembro não fica em dezembro enquanto a nova não chega")

    def test_1_98_gasto_previsto_no_mes(self):
        """No cartão do Caixa do Agora, a previsão de gastos do mês (a conta vem do servidor) contra a média."""
        inv = {"id": "i1", "nome": "CDB Azul", "banco": BANKS[0]["id"], "tipo": "cdb", "valor": 1000, "data_valor": "2026-11-02", "indexador": "cdi_pct", "taxa": 100, "liquidez": "diaria"}
        self.open_(base(bancos=BANKS, lancamentos=ENTRY_DATA, investimentos=[inv]))
        self.assertEqual(self.account("#cash-forecast"), 0, "na prévia e sem a conta do servidor, sem a linha")
        self.js("(T.S.previsaoRev = T.S.d.rev, T.S.previsao = a, T.render())", {"mes": "2026-11", "previsto": 2300.4, "media": 2000})
        self.assertEqual(self.text("#cash-forecast"), "Gasto previsto no mês R$ 2.300 · 15% acima da média")
        self.js("(T.S.previsao = a, T.render())", {"mes": "2026-11", "previsto": 900, "media": 0})
        self.assertEqual(self.text("#cash-forecast"), "Gasto previsto no mês R$ 900")
        self.js("(T.S.previsao = a, T.render())", {"mes": "2026-11", "previsto": 900, "media": 1000})
        self.assertEqual(self.text("#cash-forecast"), "Gasto previsto no mês R$ 900 · 10% abaixo da média")
        self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"))
        # No celular, a previsão colada no Saldo hoje; no computador, na mesma linha, o saldo à direita
        speakers = '[...document.querySelectorAll(".cash-card-footers > *")].map(e => { const r = e.getBoundingClientRect(); return [r.top, r.bottom, r.left, r.right]; })'
        (p, s) = self.pg.evaluate(speakers)
        self.assertLess(p[1] - p[0], 40, "a previsão sem os 50 px")
        self.assertAlmostEqual(s[0], p[1], delta=1)
        self.pg.set_viewport_size({"width": 1280, "height": 900})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": 390, "height": 844}))
        self.pg.wait_for_timeout(150)
        # Com o Fim do mês ao lado (meia largura), uma embaixo da outra, coladas; sozinho na linha, lado a lado
        (p, s) = self.pg.evaluate(speakers)
        self.assertAlmostEqual(s[0], p[1], delta=1)
        self.js("(T.S.d.ajustes.agora_ocultos = ['fim'], T.render(), true)")
        self.pg.wait_for_timeout(150)
        (p, s) = self.pg.evaluate(speakers)
        self.assertAlmostEqual((p[0] + p[1]) / 2, (s[0] + s[1]) / 2, delta=1, msg="na mesma linha")
        self.assertLess(p[3], s[3])
        end = self.pg.evaluate('(() => { const b = document.querySelector(".cash-balance-footer"), r = b.getBoundingClientRect(), t = b.querySelector("span").getBoundingClientRect(); return [r.right - t.right, t.left - r.left]; })()')
        self.assertLess(end[0], end[1], "o Saldo hoje à direita")

    def test_rende_por_mes_e_em_1_ano_abrem_a_evolucao(self):
        inv = {"id": "i1", "nome": "CDB Azul", "banco": BANKS[0]["id"], "tipo": "cdb", "valor": 10000, "data_valor": "2026-11-02", "indexador": "cdi_pct", "taxa": 100, "liquidez": "diaria"}
        self.open_(base(bancos=BANKS, investimentos=[inv]), ui={"tab": "investimentos"})
        self.click('#inv-evolucao > .rot')  # a Evolução fechada
        self.go_to("inicio")
        rows = self.texts('#app [data-a="inv-modo"][data-v="evolucao"]')
        self.assertEqual([l.split("\n")[0] for l in rows], ["Rende por mês", "Seu dinheiro em 1 ano"])
        self.click('#app [data-a="inv-modo"][data-v="evolucao"]')
        self.assertEqual(self.js("T.S.ui.tab"), "investimentos")
        self.assertFalse(self.js("document.getElementById('inv-evolucao').classList.contains('folded')"), "1.127.0: leva à seção Evolução, aberta")
        self.click('#inv-evolucao > .rot')  # fechada de novo, como estava

    def test_aviso_de_conta_atrasada_com_o_valor(self):
        self.open_(base(bancos=BANKS, lancamentos=ENTRY_DATA))
        self.assertEqual(self.row("#app .op", "atrasada"), "Uma conta atrasada Luz R$ 150")

    def test_aviso_do_que_vence_em_ate_5_dias(self):
        self.open_(base(bancos=BANKS, lancamentos=ENTRY_DATA))
        self.assertEqual(self.row("#app .op", "próximos 5 dias"), "Vence nos próximos 5 dias Internet R$ 100",
                         "a internet vence em 3 dias; a academia, em 6, fica de fora")

    def test_compras_atrasadas_no_cartao_viram_um_aviso_so_da_fatura(self):
        entry = [{"id": "c1", "tipo": "despesa", "descricao": "Farmácia", "valor": 120, "data": "2026-10-01", "conta": "k-ana", "cartao": True, "pago": False},
                {"id": "c2", "tipo": "despesa", "descricao": "Mercado", "valor": 180, "data": "2026-10-03", "conta": "k-ana", "cartao": True, "pago": False}]
        self.open_(base(bancos=BANKS, lancamentos=entry))
        self.assertEqual(self.row("#app .op", "atrasada"), "Uma conta atrasada Fatura Banco Azul · Ana R$ 300", "a fatura de 12/10 com as duas compras")

    def test_tocar_no_aviso_de_atrasada_abre_o_caixa_no_a_pagar(self):
        self.open_(base(bancos=BANKS, lancamentos=ENTRY_DATA))
        self.pg.locator("#app .op", has_text="atrasada").first.click()
        self.wait()
        u = self.js("T.S.ui")
        self.assertEqual((u["tab"], u["cxModo"], u["cxFiltro"], u["cxMes"]), ("caixa", "lista", "pendentes", None))

    def test_patrimonio_e_so_o_seu_sem_o_dinheiro_de_terceiros(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.assertEqual(self.scoreboard_label(), "Patrimônio de R$ 14.000", "10.000 + 4.000; os 2.500 da Carla ficam de fora")
        self.assertEqual(self.pairs(".scoreboard-cols > div"), [["Investimentos", "2"], ["Bancos", "2"], ["Por mês", "+" + brl0(MY_YIELD)]])

    def test_dinheiro_de_terceiros_fora_do_inicio(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.assertNotIn("Dinheiro de terceiros", self.text("#app"))
        self.assertEqual(self.account('#app [data-a="pessoa"]'), 0)

    def test_1_69_rende_por_mes_so_o_seu(self):
        # antes, sem nada seu, a linha virava "Rende por mês, de terceiros"; agora conta só o seu
        third_parties_only = [dict(i, titular="terceiros", terceiro="Carla") for i in INVS]
        self.open_(base(bancos=BANKS, investimentos=third_parties_only))
        self.assertIsNone(self.row(".hl-row", "Rende por mês"), "sem nada seu, sem a linha")
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.assertEqual(self.texts('.hl-row .hl-k')[0], "Rende por mês", "com o seu, só o seu")

    def test_destaques_batem_com_os_investimentos(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.assertIn(brl0(MY_YIELD), self.row(".hl-row", "Rende por mês"))
        self.assertEqual(self.row(".hl-row", "Melhor rendimento"), "Melhor rendimento Tesouro Verde 13,75% Selic")
        self.assertEqual(self.row(".hl-row", "Maior banco"), "Maior banco Banco Azul 61% R$ 10.000", "10.000 de 16.500")
        self.assertEqual(self.row(".hl-row", "Vence primeiro"), "Vence primeiro CDB Azul 03/11/2027 R$ 10.000", "a mais de 90 dias: mostra a data")

    def test_card_do_caixa_do_mes_com_saldo_de_hoje_e_do_fim_do_mes(self):
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_DATA))
        card = self.row(".cash-card", "Caixa de")
        self.assertTrue(card.startswith("Caixa de novembro"), card)
        # As linhas do extrato (o test_screen_now confere o resto)
        self.assertEqual(self.js("[...document.querySelectorAll('.cash-card .cash-view-l')].map(l => [l.querySelector('.cash-view-k').textContent, l.querySelector('.cash-view-v').textContent])"),
                         [["Entrou", "R$ 5.000"], ["Saiu", "R$ 1.200"], ["Sobrou", "R$ 3.800"]])
        self.assertIn("+ R$ 190 a pagar", card, "internet e academia de novembro")
        self.assertIn("Saldo hoje R$ 3.800 · fim do mês R$ 3.460", card, "3.800 menos luz, internet e academia")

    def test_1_149_fim_do_mes(self):
        color = """(sel, v) => { const e = document.createElement('i'); e.style.color = `var(${v})`; document.querySelector('#app').append(e);
          const c = getComputedStyle(e).color; e.remove(); return getComputedStyle(document.querySelector(sel)).color === c; }"""
        for invs in ([], INVS):
            self.open_(base(bancos=BANKS, investimentos=invs, lancamentos=ENTRY_DATA))
            self.assertEqual(self.text("#fim-mes .end-hero"), "Vai sobrar\nR$ 3.610\nFaltam 28 dias", "entra 5.000, sai 1.200 e 190 a pagar")
            self.assertEqual(self.text("#fim-mes .rot-t"), "Fim de novembro")
            self.assertEqual(self.texts("#fim-mes .end-bk"), ["Entra\nR$ 5.000", "Sai\nR$ 1.390"])
            self.assertEqual(self.texts("#fim-mes .end-b small"), ["R$ 5.000 já entrou", "R$ 1.200 já saiu · R$ 190 a pagar"])
            self.assertTrue(self.js("document.querySelector('#fim-mes').classList.contains('leftover')"))
            self.assertTrue(self.pg.evaluate(f"({color})('#fim-mes .end-v', '--good')"), "sobra: o verde")
            order = self.js("""(() => { const t = s => document.querySelector(s)?.getBoundingClientRect().top;
              return [t('#app .scoreboard'), t('#ini-resumo') ?? t('#home-q'), t('#fim-mes'), t('#app .card.notices')]; })()""")
            # O alto fixo (o placar, o Procurar e o Resumo) e, logo depois, o primeiro dos cartões de baixo
            self.assertLess(order[0], order[1])
            self.assertLess(order[1], order[2], "o primeiro depois do alto")
            self.assertLess(order[2], order[3], "antes dos avisos")
        wid = self.js("[...document.querySelectorAll('#fim-mes .end-rail i')].map(i => Math.round(parseFloat(i.style.width)))")
        self.assertEqual(wid, [100, 0, 24, 4, 0], "a escala é o maior: o que entra (5.000); sai 1.200 e 190")
        # com o dia a dia que ainda deve vir (o servidor), falta: o vermelho e a seta para baixo
        self.js("(T.S.previsaoRev = T.S.d.rev, T.S.previsao = a, T.render())", {"mes": "2026-11", "previsto": 5590, "media": 3000, "dia_a_dia": 4000})
        self.assertEqual(self.text("#fim-mes .end-hero"), "Vai faltar\nR$ 390\nFaltam 28 dias")
        self.assertEqual(self.texts("#fim-mes .end-bk")[1], "Sai\nR$ 5.390")
        self.assertEqual(self.texts("#fim-mes .end-b small")[1], "R$ 1.200 já saiu · R$ 190 a pagar · R$ 4.000 do dia a dia")
        self.assertTrue(self.js("document.querySelector('#fim-mes').classList.contains('missing')"))
        self.assertTrue(self.pg.evaluate(f"({color})('#fim-mes .end-v', '--danger-ink')"), "falta: o vermelho das letras, em cima do clarinho")
        self.assertEqual(self.js("document.querySelectorAll('#fim-mes .end-rail.day, #fim-mes .end-rail .day').length"), 1)
        # fecha pelo título; fechado, o resultado ao lado do nome
        self.assertFalse(self.visible("#fim-mes .end-rv"))
        self.click("#fim-mes > .rot")
        self.assertEqual(self.text("#fim-mes .end-rv"), "−R$ 390")
        self.assertFalse(self.visible("#fim-mes .end-hero"))
        self.click("#fim-mes > .rot")
        self.assertTrue(self.visible("#fim-mes .end-hero"))
        for w in (390, 320):
            self.pg.set_viewport_size({"width": w, "height": 800})
            self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"), w)
        self.pg.set_viewport_size({"width": 390, "height": 844})
        # sem nada no mês, sem o cartão
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.assertEqual(self.account("#fim-mes"), 0)

    def test_1_149_1_sem_vao_embaixo_do_fim_do_mes(self):
        self.pg.set_viewport_size({"width": 1440, "height": 900})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": 390, "height": 844}))
        for invs in ([], INVS):
            self.open_(base(bancos=BANKS, investimentos=invs, lancamentos=ENTRY_DATA))
            self.js("(document.querySelector('#app .card.notices').style.minHeight = '2400px', true)")  # avisos bem compridos
            # Os cartões de baixo em linhas de dois; a linha seguinte começa logo embaixo da do Fim do mês
            gap = self.js("""(() => { const f = document.querySelector('[data-agora=fim]'), r = f.getBoundingClientRect();
              const prox = [...document.querySelectorAll('#app .home-c')].find(c => c.getBoundingClientRect().top > r.top + 1);
              return Math.round(prox.getBoundingClientRect().top - Math.max(r.bottom, ...[...document.querySelectorAll('#app .home-c')]
                .filter(c => Math.abs(c.getBoundingClientRect().top - r.top) < 1).map(c => c.getBoundingClientRect().bottom))); })()""")
            self.assertLessEqual(gap, 20, f"o cartão seguinte logo embaixo do Fim do mês ({'só caixa' if not invs else 'com o placar'})")

    def test_1_156_avisos_por_ultimo_em_duas_colunas(self):
        invs = [dict(INV_CDB, vencimento="2026-10-01", data_valor="2026-08-01"), dict(INV_CDB, id="i-cdb2", nome="CDB Verde", vencimento="2026-11-03")]
        self.pg.set_viewport_size({"width": 1440, "height": 900})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": 390, "height": 844}))
        self.open_(base(bancos=BANKS, investimentos=invs, lancamentos=ENTRY_DATA))
        r = self.js("""(() => { const g = document.querySelector('#app .home-cards'), av = document.querySelector('#app .home-c > .card.notices');
          const ops = [...av.querySelectorAll(':scope > .op')].map(o => { const b = o.getBoundingClientRect(); return [Math.round(b.left), Math.round(b.top), getComputedStyle(o).borderRightWidth]; });
          const fundo = Math.max(...[...document.querySelectorAll('#app .scoreboard, #app .hl, #app .home-c:not([data-agora=avisos]) > *')].map(c => c.getBoundingClientRect().bottom));
          return {abaixo: av.getBoundingClientRect().top >= fundo, larg: Math.round(g.getBoundingClientRect().width - av.getBoundingClientRect().width), ops}; })()""")
        self.assertTrue(r["abaixo"], "os Avisos depois de todos os outros cartões")
        self.assertLessEqual(r["larg"], 1, "na largura toda")
        ops = r["ops"]
        self.assertGreaterEqual(len(ops), 3)
        self.assertEqual(ops[0][1], ops[1][1], "os dois primeiros na mesma linha")
        self.assertGreater(ops[1][0], ops[0][0], "um ao lado do outro")
        self.assertGreater(ops[2][1], ops[0][1], "o terceiro na linha de baixo")
        self.assertEqual(ops[0][2], "1px", "a linha fina em pé entre as colunas")
        self.assertEqual(ops[1][2], "0px")
        if len(ops) % 2:
            self.assertEqual(ops[-1][2], "0px", "o último sozinho na coluna da esquerda, sem a linha")
        # no celular, uma coluna só
        self.pg.set_viewport_size({"width": 390, "height": 844})
        lefts = self.js("[...document.querySelectorAll('#app .card.notices > .op')].map(o => Math.round(o.getBoundingClientRect().left))")
        self.assertEqual(len(set(lefts)), 1, "no celular, um embaixo do outro")

    def test_1_156_resumo_num_cartao_que_fecha(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.assertEqual(self.text("#ini-resumo > .rot"), "Resumo")
        self.assertTrue(self.js("document.querySelector('#ini-resumo').matches('section.card')"), "um cartão, com a borda dos outros")
        self.assertGreater(self.account("#ini-resumo .hl-row"), 3, "os destaques dentro dele")
        self.assertEqual(self.account("#app .hl-row"), self.account("#ini-resumo .hl-row"), "nenhum destaque solto")
        self.click("#ini-resumo > .rot")
        self.assertTrue(self.js("document.querySelector('#ini-resumo').classList.contains('folded')"))
        self.assertFalse(self.pg.locator("#ini-resumo .hl-row").first.is_visible(), "fechado, só o título")
        self.assertIn("ini-resumo", self.js("localStorage.getItem('gerencia.fechadas') || ''"), "o aparelho lembra")
        # o Fechar tudo do Agora também fecha e abre o Resumo
        self.click("#ini-resumo > .rot")
        self.assertTrue(self.pg.locator("#ini-resumo .hl-row").first.is_visible())

    def test_1_148_o_caixa_logo_antes_dos_avisos(self):
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_DATA))
        order = self.js("""(() => { const t = e => e.getBoundingClientRect().top;
          return [t(document.querySelector('#app .hl')), t(document.querySelector('#app .cash-card')), t(document.querySelector('#app .card.notices .op'))]; })()""")
        self.assertLess(order[0], order[1], "no celular, os destaques antes do Caixa do mês")
        self.assertLess(order[1], order[2], "e o Caixa logo antes dos Avisos")

    def test_investimento_que_vence_em_breve_avisa(self):
        self.open_(base(bancos=BANKS, investimentos=[dict(INV_CDB, vencimento="2026-11-20")]))
        self.assertIsNone(self.row("#app .op", "Vence em"), "1.69.0: 18 dias antes, sem aviso")
        self.assertIn("em 18 dias", self.row(".hl-row", "Vence primeiro"), "o destaque continua")
        self.open_(base(bancos=BANKS, investimentos=[dict(INV_CDB, vencimento="2026-11-03")]))
        self.assertEqual(self.row("#app .op", "Vence amanhã"), "Vence amanhã CDB Azul · decida para onde vai o dinheiro R$ 10.000")

    def test_investimento_vencido_avisa(self):
        self.open_(base(bancos=BANKS, investimentos=[dict(INV_CDB, vencimento="2026-10-01")]))
        self.assertEqual(self.row("#app .op", "venceu"), "Um investimento venceu CDB Azul")

    def test_valor_sem_atualizar_ha_mais_de_2_meses_avisa(self):
        stopped = {"id": "din", "nome": "Cofre", "tipo": "dinheiro", "valor": 300, "data_valor": "2026-01-01", "indexador": "parado"}
        self.open_(base(bancos=BANKS, investimentos=[dict(INV_CDB, data_valor="2026-08-01"), stopped]))
        self.assertIn("CDB Azul está sem atualizar há mais de 2 meses", self.row("#app .op", "Atualize os valores"),
                      "só o CDB: dinheiro parado não precisa atualizar")

    # (era bug: o aviso Índices abria a aba de Mais que estivesse aberta)
    def test_tocar_nos_indices_abre_mais_invest_nos_indices(self):
        self.open_(base(bancos=BANKS, investimentos=[INV_CDB]), ui={"maisTela": "bancos"})
        self.js("(Object.assign(T.S.d.indices, {fonte: 'bcb', auto: true, atualizado_em: '2026-10-28T09:00:00-03:00'}), T.render(), true)")  # parados: no aviso
        self.assertIn("Índices sem atualizar", self.row("#app .op", "Índices"))
        self.pg.locator("#app .op", has_text="Índices").first.click()
        self.wait()
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.maisTela]"), ["mais", "invest"])
        self.assertTrue(self.visible("#indices"), "a seção Índices de mercado (Mais › Invest) na tela")
        self.go_back()
        self.assertEqual((self.js("T.S.ui.tab"), self.text(".header h1")), ("inicio", "Agora"), "o Voltar volta para a Agora, de onde veio")

    def test_bens_do_inventaria_somam_no_patrimonio(self):
        self.open_(base(bancos=BANKS, investimentos=INVS), assets=ASSETS)
        self.assertEqual(self.scoreboard_label(), "Patrimônio de R$ 44.000")
        self.assertEqual(self.pairs(".scoreboard-cols > div")[:2], [["Investido", "R$ 14.000"], ["Bens", "R$ 30.000"]])
        self.assertEqual(self.row(".hl-row", "Bens da casa"), "Bens da casa 12 itens no InventarIA R$ 30.000 perdem ≈ R$ 4.200/ano")

    def test_bens_desligados_nao_somam_nem_aparecem(self):
        self.open_(base(bancos=BANKS, investimentos=INVS, ajustes={"bens": False}), assets=ASSETS)
        self.assertEqual(self.scoreboard_label(), "Patrimônio de R$ 14.000")
        self.assertIsNone(self.row(".hl-row", "Bens da casa"))

    def test_esconder_valores_vale_em_todas_as_telas_e_fica_guardado(self):
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_DATA))
        self.addCleanup(lambda: self.js("(T.S.oculto = false, localStorage.setItem('gerencia.oculto', 'false'), true)"))
        self.click('.header-line [data-a="olho"]')
        self.assertEqual(self.scoreboard_label(), "Patrimônio de R$ •••••")
        self.assertNotIn("14.000", self.screen())
        self.go_to("caixa")
        self.assertIn("R$ •••••", self.screen())
        self.assertNotIn("5.000", self.screen())
        self.assertEqual(self.js("localStorage.getItem('gerencia.oculto')"), "true")

# ---------------------------------------------------------------------------------------------------------------
class TestMoreBanks(MoreScreen):
    def open_banks(self, d=None):
        self.open_(d or base(bancos=BANKS), ui={"tab": "mais", "maisTela": "bancos"})

    def bank(self, id_):
        return next(b for b in self.data()["bancos"] if b["id"] == id_)

    def test_lista_os_bancos_com_pessoas_cartoes_e_investimentos(self):
        self.open_banks(base(bancos=BANKS, investimentos=INVS))
        # Sem a linha «2 bancos · 3 contas · 2 cartões» embaixo do título
        self.assertEqual(self.account("#app .sync"), 0)
        # As pessoas, os cartões e os investimentos ficam no Editar banco
        self.assertEqual(self.row(".bank-row", "Banco Azul"), "B Banco Azul")
        self.assertEqual(self.row(".bank-row", "Banco Verde"), "B Banco Verde")

    def test_1_157_abrir_tudo_com_um_cartao_so(self):
        """A tela tem um cartão só, e o botão aparece ao lado do Procurar."""
        self.open_banks()
        self.assertEqual(self.account(".more-panel > .card.fold"), 1)
        sel = '.search-line > .fold-all-button[data-cabecas=".card > .more-head"]'
        self.assertTrue(self.visible(sel), "com um cartão que fecha, o Abrir tudo à vista")
        self.assertEqual(self.pg.locator(sel).inner_text().strip(), "Fechar tudo")
        self.click(sel)
        self.pg.wait_for_function("() => document.querySelector('#bancos.folded, #bancos > .more-head[aria-expanded=\"false\"]')")
        self.assertEqual(self.pg.locator(sel).inner_text().strip(), "Abrir tudo")
        self.click(sel)  # aberto de novo (o aparelho lembra, e os outros testes usam o cartão)
        self.assertEqual(self.pg.locator(sel).inner_text().strip(), "Fechar tudo")

    def tab(self, v, i=0):
        """Editar banco: as abas de cada pessoa (Conta, Cartões, Global)."""
        self.click(f'.page-sheet [data-a="bc-aba"][data-i="{i}"][data-v="{v}"]')

    def test_1_68_abas_conta_cartoes_global(self):
        self.open_banks(base(bancos=BANKS, investimentos=INVS))
        self.click('.bank-row[data-id="b-azul"]')
        self.assertEqual(self.texts('.page-sheet .account-ed >> nth=0 >> .bank-account-tabs button'), ["Conta", "Cartões", "Global"])
        self.assertEqual(self.texts('.page-sheet .account-ed >> nth=0 >> .bank-account-tabs button.on'), ["Conta"], "abre na Conta")
        content = lambda: self.js("""[...document.querySelectorAll('.page-sheet .account-ed')[0].querySelectorAll('[data-nivel], [data-a^="bc-"]:not([data-a="bc-aba"]):not([data-a="bc-rm"]):not([data-a="bc-nivel"]), [data-a="ben-identificar"]')]
            .map(e => e.dataset.nivel || e.dataset.a + (e.dataset.k ? ':' + e.dataset.k : ''))""")  # noqa: E731
        self.assertEqual(content(), ["nivel", "meta_nivel", "ben-identificar"], "Conta: o nível, o próximo nível e os benefícios")
        self.tab("cartoes")
        self.assertEqual(content(), ["bc-debito", "bc-cartao", "cartao_nivel", "bc-adic"], "Cartões: débito, crédito (com o nível e o limite) e o adicional")
        # O débito e o crédito cada um no seu grupo; o que é do crédito (fecha, vence, nível, limite, adicional) dentro do dele
        groups = """[...document.querySelectorAll('.page-sheet .account-ed')[0].querySelectorAll('.bank-account-group')].map(g => [g.dataset.grupo,
            [...g.querySelectorAll('.bank-account-op [data-fbc], .bank-account-op [data-nivel], .bank-account-op [data-a^="bc-"]:not([data-a="bc-nivel"])')].map(e => e.dataset.fbc || e.dataset.nivel || e.dataset.a)])"""
        self.assertEqual(self.js(groups), [["debito", []], ["credito", ["fechamento", "vencimento", "cartao_nivel", "limite", "bc-adic"]]])
        bx = self.js("[...document.querySelectorAll('.page-sheet .account-ed')[0].querySelectorAll('.bank-account-group')].map(g => { const r = g.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right), Math.round(r.top), Math.round(r.bottom)]; })")
        self.assertTrue(bx[0][:2] == bx[1][:2] and bx[1][2] > bx[0][3], f"os dois grupos da mesma largura, um embaixo do outro ({bx})")
        self.tab("global")
        self.assertEqual(content(), ["bc-global:debito_global", "bc-global:credito_global"], "Global: débito e crédito global")
        self.assertEqual(self.texts('.page-sheet .account-ed >> nth=1 >> .bank-account-tabs button.on'), ["Conta"], "cada pessoa com a sua aba")
        self.assertEqual(self.account('.page-sheet .account-ed >> nth=0 >> .bank-account-tabs .bank-account-dot'), 1, "o ponto na aba Cartões: tem cartão de crédito")
        self.click('.page-sheet [data-a="bc-global"][data-k="debito_global"][data-i="0"]')
        self.assertEqual(self.account('.page-sheet .account-ed >> nth=0 >> .bank-account-tabs .bank-account-dot'), 2, "e na Global, com um global ligado")
        wid = self.js("[...document.querySelectorAll('.page-sheet .account-ed')[0].querySelectorAll('.bank-account-tabs button')].map(b => Math.round(b.getBoundingClientRect().width))")
        self.assertEqual(len(set(wid)), 1, f"as abas do mesmo tamanho ({wid})")
        self.click('[data-a="b-salvar"]:not([data-mais])')
        self.assertNotIn("_aba", self.bank("b-azul")["contas"][0], "a aba não é gravada")
        self.assertEqual(self.bank("b-azul")["contas"][0]["debito_global"], "USD")

    def test_1_74_campos_que_fecham(self):
        """Em Editar banco, Cor, Observação e Página de ofertas fecham num toque no título (fechados, o escolhido ou o escrito ao lado). O aparelho
        lembra. (o Toque para cadastrar saiu do Mais › Bancos)"""
        self.open_banks()
        # (o que fica fechado é do aparelho: não passa para os outros testes desta página)
        self.addCleanup(lambda: self.js("(localStorage.removeItem('gerencia.campos'), T.FIELDS_F = null, true)"))
        self.click('[data-a="banco"][data-id="b-verde"]')
        for k in ("banco-cor", "banco-obs", "banco-ofertas"):
            self.assertEqual(self.account(f'.page-sheet .fold-c[data-fold="{k}"] > .lbl[aria-expanded="true"]'), 1, k)
        self.fill_in('#b-obs', "Agência 1234\nGerente Carla")
        self.click('.page-sheet .fold-c[data-fold="banco-cor"] > .lbl')
        self.click('.page-sheet .fold-c[data-fold="banco-obs"] > .lbl')
        self.assertEqual(self.account('.page-sheet [data-a="b-cor"]:visible'), 0, "a cor fechada")
        self.assertEqual(self.account('.page-sheet .fold-c[data-fold="banco-cor"] .color-val:visible'), 1, "com a cor escolhida ao lado do título")
        self.assertEqual(self.account('.page-sheet #b-obs:visible'), 0)
        self.js("(T.renderSheet(), true)")
        self.assertEqual(self.text('.page-sheet .fold-c[data-fold="banco-obs"] .fl-val'), "· Agência 1234", "a primeira linha da observação")
        self.click('[data-a="b-salvar"]:not([data-mais])')
        self.assertEqual(self.bank("b-verde")["obs"], "Agência 1234\nGerente Carla", "fechada, a observação continua")
        self.assertEqual(sorted(self.js("JSON.parse(localStorage.getItem('gerencia.campos'))")), ["banco-cor", "banco-obs"], "o aparelho lembra")
        self.js("(T.FIELDS_F = null, T.render(), true)")
        self.click('[data-a="banco"][data-id="b-verde"]')
        self.assertTrue(self.js("document.querySelector('.page-sheet .fold-c[data-fold=\"banco-obs\"]').classList.contains('shut')"))
        self.click('.page-sheet .fold-c[data-fold="banco-obs"] > .lbl')
        self.assertEqual(self.account('.page-sheet #b-obs:visible'), 1, "abre de novo num toque")

    def test_1_89_campos_de_escolha_fecham_com_o_escolhido(self):
        """Nas janelas, todo campo de escolher (os chips, as opções lado a lado, as datas) fecha pelo título, como nos outros apps; fechado, o
        escolhido ao lado (Situação · Pago). O aparelho lembra."""
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": ""})  # Em Bancos, o + já é o Novo banco
        self.addCleanup(lambda: self.js("(localStorage.removeItem('gerencia.campos'), T.FIELDS_F = null, true)"))
        self.click('#nav [data-a="novo"]')
        self.click('#sheets [data-a="lanc-novo"][data-v="despesa"]')
        status = '.page-sheet .fold-c[data-fold="c:Situação"]'
        self.assertEqual(self.account(status + ' > .lbl[role="button"][aria-expanded="true"]'), 1, "Situação fecha pelo título")
        self.assertEqual(self.account(status + ' .fl-auto:visible'), 0, "aberto, sem o escolhido no título")
        self.click(status + ' > .lbl')
        self.assertTrue(self.js(f"document.querySelector('{status}').classList.contains('shut')"))
        self.assertEqual(self.account(status + ' .seg:visible'), 0, "fechado, as opções somem")
        self.assertRegex(self.text(status + ' .fl-auto'), r"^· (Pago|A pagar)$", "fechado, o escolhido ao lado do título")
        # Sem nada escolhido, Nenhum (Sem categoria, Ninguém, Nenhuma), como nos outros apps
        self.assertEqual(self.js("[T.emptyOf('Categoria'), T.emptyOf('Quem paga'), T.emptyOf('Conta'), T.emptyOf('Banco')]"), ["Sem categoria", "Ninguém", "Nenhuma", "Nenhum"])
        data = '.page-sheet .fold-c[data-fold="c:Data da compra"], .page-sheet .fold-c[data-fold="c:Data"]'
        self.assertEqual(self.account(data), 1, "a data também fecha")
        self.assertEqual(sorted(self.js("JSON.parse(localStorage.getItem('gerencia.campos'))")), ["c:Situação"], "o aparelho lembra")
        self.click(status + ' > .lbl')
        self.assertEqual(self.account(status + ' .seg:visible'), 1, "abre de novo num toque")

    def test_1_108_novo_banco_no_fim_e_no_mais_do_meio(self):
        """PADROES.md: o Adicionar do meio, aqui, cria um banco; o Novo banco no fim da lista só com a lista vazia."""
        self.open_banks()
        self.assertEqual(self.account('#bancos .btn[data-a="banco"]'), 0, "com bancos, sem o Novo banco no fim")
        self.assertEqual(self.pg.get_attribute("#nav .add", "aria-label"), "Adicionar: novo banco")
        self.click("#nav .add")
        self.assertEqual(self.sheet(), "Novo banco")
        self.open_banks(base(bancos=[]))
        self.assertEqual(self.text('#bancos .btn[data-a="banco"]'), "Novo banco", "sem nenhum, o Novo banco no fim")

    def test_cadastrar_banco_com_pessoa_e_cartao(self):
        self.open_banks()
        self.click("#nav .add")  # Com bancos, o + da barra (Novo banco) cria
        self.assertEqual(self.sheet(), "Novo banco")
        self.fill_in("#b-name", "Banco Roxo")
        self.assertEqual(self.pg.input_value('[data-fbc="pessoa"]'), "Ana", "começa com quem está usando o app")
        self.tab("cartoes")
        self.click('.page-sheet [data-a="bc-cartao"][data-i="0"]')
        self.fill_in('[data-fbc="fechamento"]', "3")
        self.fill_in('[data-fbc="vencimento"]', "10")
        self.click('[data-a="b-salvar"]:not([data-mais])')
        self.assertIsNone(self.sheet(), "salvou e fechou")
        purple = next(b for b in self.data()["bancos"] if b["nome"] == "Banco Roxo")
        self.assertEqual([(c["pessoa"], c["cartao"], c["fechamento"], c["vencimento"]) for c in purple["contas"]], [("Ana", True, 3, 10)])
        self.assertEqual(self.wait_for_notice("Banco"), "Banco cadastrado")
        self.assertIsNotNone(self.row(".bank-row", "Banco Roxo"), "já aparece na lista")

    def test_1_57_tem_cartao_de_debito(self):
        # cada conta diz se tem cartão de débito (de começo, tem); sem ele, a despesa sem o cartão de crédito é Pix
        self.open_banks()
        self.click("#nav .add")  # Com bancos, o + da barra (Novo banco) cria
        self.fill_in("#b-name", "Banco Roxo")
        self.tab("cartoes")
        deb = '.page-sheet [data-a="bc-debito"][data-i="0"]'
        self.assertIn("on", self.pg.get_attribute(deb, "class"), "de começo, com cartão de débito")
        self.assertEqual(self.js("[...document.querySelectorAll('.page-sheet .account-ed .line-sw b')].map(b => b.textContent)")[:2],
                         ["Tem cartão de débito?", "Tem cartão de crédito?"], "o débito antes do crédito")
        self.click(deb)
        self.assertNotIn("on", self.pg.get_attribute(deb, "class"))
        self.click('.page-sheet [data-a="bc-cartao"][data-i="0"]')
        self.click('[data-a="b-salvar"]:not([data-mais])')
        purple = next(b for b in self.data()["bancos"] if b["nome"] == "Banco Roxo")
        self.assertEqual([(c["debito"], c["cartao"]) for c in purple["contas"]], [(False, True)])
        self.assertEqual(self.row(".bank-row", "Banco Roxo"), "B Banco Roxo")
        blue = next(b for b in self.data()["bancos"] if b["id"] == "b-azul")
        self.assertNotIn("debito", blue["contas"][0], "as de antes continuam com débito, sem nada gravado")
        # ligado de novo, volta a não gravar nada
        self.click(f'.bank-row[data-id="{purple["id"]}"]')
        self.tab("cartoes")
        self.click(deb)
        self.click('[data-a="b-salvar"]:not([data-mais])')
        self.assertNotIn("debito", next(b for b in self.data()["bancos"] if b["nome"] == "Banco Roxo")["contas"][0])

    def test_1_62_cartoes_globais(self):
        # débito global e crédito global, cada um com a moeda (Dólar de começo); o de crédito diz se tem adicional
        self.open_banks()
        self.click("#nav .add")  # Com bancos, o + da barra (Novo banco) cria
        self.fill_in("#b-name", "Banco Roxo")
        labels = lambda: self.js("[...document.querySelectorAll('.page-sheet .account-ed .line-sw b')].map(b => b.textContent)")  # noqa: E731
        self.tab("global")
        self.assertEqual(labels(), ["Tem cartão de débito global?", "Tem cartão de crédito global?"], "na aba Global")
        self.assertEqual(self.account(".page-sheet .bank-account-currency"), 0, "desligados: sem moeda")
        self.click('.page-sheet [data-a="bc-global"][data-k="debito_global"]')
        self.click('.page-sheet [data-a="bc-global"][data-k="credito_global"]')
        self.assertEqual(self.texts('.page-sheet .bank-account-currency button.on'), ["Dólar", "Dólar"], "de começo, em dólar")
        # Cada um no seu grupo, com a moeda e o adicional dele (o do débito também)
        self.assertEqual(labels(), ["Tem cartão de débito global?", "Tem cartão adicional?", "Tem cartão de crédito global?", "Tem cartão adicional?"])
        self.assertEqual(self.js("[...document.querySelectorAll('.page-sheet .bank-account-group')].map(g => [g.dataset.grupo, g.querySelectorAll('.bank-account-op .bank-account-currency').length, g.querySelectorAll('.bank-account-op [data-a=\"bc-global-adic\"]').length])"),
                         [["debito_global", 1, 1], ["credito_global", 1, 1]], "a moeda e o adicional dentro do grupo de cada cartão")
        # Embaixo da Moeda, a cotação de hoje do Banco Central
        self.pg.wait_for_selector(".page-sheet .bank-account-exchange")
        self.assertRegex(self.texts(".page-sheet .bank-account-exchange")[0], r"^Dólar hoje: R\$\s5,0400 · Banco Central, \d\d/\d\d$")
        self.click('.page-sheet [data-a="bc-moeda"][data-k="credito_global"][data-v="EUR"]')
        self.assertEqual([t.split(":")[0] for t in self.texts(".page-sheet .bank-account-exchange")], ["Dólar hoje", "Euro hoje"])
        self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"))
        self.click('.page-sheet [data-a="bc-global-adic"][data-k="credito_global_adicional"]')
        # Ligado, pede para quem é (logo abaixo, no grupo do crédito global)
        self.assertEqual(self.account('.page-sheet [data-grupo="credito_global"] .bank-account-op [data-fbc="credito_global_para"]'), 1, "Para quem, logo abaixo")
        self.fill_in('.page-sheet [data-fbc="credito_global_para"]', "Beto")
        self.click('.page-sheet [data-a="bc-global-adic"][data-k="debito_global_adicional"]')
        self.assertEqual(self.account('.page-sheet [data-grupo="debito_global"] .bank-account-op [data-fbc="debito_global_para"]'), 1, "o débito global também")
        # No quadro recuado, embaixo da chave
        rec = self.js("""[...document.querySelectorAll('.page-sheet [data-a="bc-global-adic"]')].map(sw => {
            const linha = sw.closest('.line-sw'), box = linha.nextElementSibling && linha.nextElementSibling.querySelector(':scope > .sub-box');
            return box ? [!!box.querySelector('.bank-account-to input'), Math.round(box.getBoundingClientRect().left - linha.getBoundingClientRect().left),
              Math.round(linha.closest('.bank-account-group').getBoundingClientRect().right - box.getBoundingClientRect().right)] : null; })""")
        self.assertEqual(rec, [[True, 26, 13], [True, 26, 13]], "o Para quem no quadro recuado, até a borda do grupo")
        self.fill_in('.page-sheet [data-fbc="debito_global_para"]', "Ana")
        med = self.js("[...document.querySelectorAll('.page-sheet .bank-account-currency')[0].querySelectorAll('button')].map(b => [Math.round(b.getBoundingClientRect().width), Math.round(b.getBoundingClientRect().top)])")
        self.assertTrue(len(med) == 3 and len({w for w, _ in med}) == 1 and len({t for _, t in med}) == 1, f"as moedas lado a lado, do mesmo tamanho ({med})")
        self.click('[data-a="b-salvar"]:not([data-mais])')
        purple = next(b for b in self.data()["bancos"] if b["nome"] == "Banco Roxo")["contas"][0]
        self.assertEqual({k: purple.get(k) for k in ("debito_global", "credito_global", "credito_global_adicional", "credito_global_para", "debito_global_adicional", "debito_global_para")},
                         {"debito_global": "USD", "credito_global": "EUR", "credito_global_adicional": True, "credito_global_para": "Beto",
                          "debito_global_adicional": True, "debito_global_para": "Ana"})
        # desligar o crédito global tira a moeda e o adicional
        self.click(f'.bank-row[data-id="{next(b for b in self.data()["bancos"] if b["nome"] == "Banco Roxo")["id"]}"]')
        self.tab("global")
        self.click('.page-sheet [data-a="bc-global"][data-k="credito_global"]')
        self.click('[data-a="b-salvar"]:not([data-mais])')
        purple = next(b for b in self.data()["bancos"] if b["nome"] == "Banco Roxo")["contas"][0]
        self.assertEqual(("credito_global" in purple, "credito_global_adicional" in purple, "credito_global_para" in purple, purple["debito_global"]), (False, False, False, "USD"))
        self.assertEqual((purple.get("debito_global_adicional"), purple.get("debito_global_para")), (True, "Ana"), "o do débito fica")

    def test_nivel_da_conta_do_cartao_e_o_proximo(self):
        # Banco Azul: Ana tem 10.000 (CDB Azul, dela); o próximo nível pede 25.000
        self.open_banks(base(bancos=BANKS, investimentos=INVS))
        self.click('.bank-row[data-id="b-azul"]')
        self.assertEqual(self.text('.page-sheet .level-meta[data-meta="0"]'), "Você tem R$ 10.000 investidos aqui.")
        # Os níveis em botões
        nv = lambda k, v: f'.page-sheet [data-a="bc-nivel"][data-k="{k}"][data-i="0"][data-v="{v}"]'  # noqa: E731
        self.assertEqual(self.account(".page-sheet .account-ed select"), 0, "sem caixa de seleção")
        self.tab("cartoes")
        self.assertEqual(self.account(".page-sheet .account-ed select"), 0)
        self.tab("conta")
        self.assertEqual(self.account(".page-sheet datalist#dl-niveis"), 0)
        self.assertEqual(self.texts('.page-sheet [data-nivel="nivel"][data-i="0"] .chip')[:3], ["Nenhum", "Black", "Platinum"])
        self.assertEqual(self.texts('.page-sheet [data-nivel="nivel"][data-i="0"] .chip.on'), ["Nenhum"])
        self.assertEqual(self.js("[...document.querySelectorAll('.page-sheet [data-nivel=\"nivel\"][data-i=\"0\"] .chip')].every(b => b.querySelector('svg'))"), True, "cada botão com o ícone")
        open_ = lambda k: self.click(f'.page-sheet .fold-c[data-fold="nivel:0:{k}"] > .lbl')  # noqa: E731  (cada nível fecha pelo título)
        open_("nivel")
        self.click(nv("nivel", "One"))
        self.tab("cartoes")
        open_("cartao_nivel")
        self.click(nv("cartao_nivel", "Gold"))
        self.tab("conta")
        open_("meta_nivel")
        # Outro: vira texto para escrever um nível fora da lista
        self.click(nv("meta_nivel", "__outro"))
        self.pg.wait_for_function("() => document.activeElement && document.activeElement.dataset.fbc === 'meta_nivel'")
        self.fill_in('[data-fbc="meta_nivel"][data-i="0"]', "Black Plus")
        self.fill_in('[data-fbc="meta_valor"][data-i="0"]', "25.000")
        self.assertEqual(self.text('.page-sheet .level-meta[data-meta="0"]'), "Você tem R$ 10.000 aqui; o Black Plus pede R$ 25.000. Faltam R$ 15.000.", "muda enquanto digita")
        self.click('[data-a="b-salvar"]:not([data-mais])')
        c = self.bank("b-azul")["contas"][0]
        self.assertEqual({k: c.get(k) for k in ("nivel", "cartao_nivel", "meta_nivel", "meta_valor")},
                         {"nivel": "One", "cartao_nivel": "Gold", "meta_nivel": "Black Plus", "meta_valor": 25000})
        self.assertNotIn("_outro", c, "o Outro… não é gravado")
        # aberto de novo, o nível escrito entra na lista
        self.click('.bank-row[data-id="b-azul"]')
        self.assertEqual(self.texts('.page-sheet [data-nivel="meta_nivel"][data-i="0"] .chip.on'), ["Black Plus"])
        self.go_back()
        self.assertNotIn("nivel", self.bank("b-azul")["contas"][1], "o vazio não é gravado")
        self.assertEqual(self.row(".bank-row", "Banco Azul"), "B Banco Azul", "1.141.1: na lista, só o nome")
        self.assertEqual(self.js("T.goalLevel(T.S.d.bancos.find(b => b.id === 'b-azul').contas[0], 'b-azul')"),
                         {"nome": "Black Plus", "pede": 25000, "tem": 10000, "falta": 15000})

    def test_conta_antes_do_cartao_limite_e_adicional(self):
        """O nível, o próximo nível e o que ele pede vêm antes do Tem cartão; com cartão, o limite (e quanto está livre, pelas compras ainda não
        pagas) e os cartões adicionais, com para quem e o limite de cada um."""
        entry = [{"id": "c1", "tipo": "despesa", "descricao": "Farmácia", "valor": 1200, "data": "2026-11-01", "conta": "k-ana", "cartao": True, "pago": False},
                {"id": "c2", "tipo": "receita", "descricao": "Estorno", "valor": 200, "data": "2026-11-02", "conta": "k-ana", "cartao": True, "pago": False},
                {"id": "c3", "tipo": "despesa", "descricao": "Paga", "valor": 999, "data": "2026-10-01", "conta": "k-ana", "cartao": True, "pago": True}]
        self.open_banks(base(bancos=BANKS, investimentos=INVS, lancamentos=entry))
        self.click('.bank-row[data-id="b-azul"]')
        order = self.js("""(() => { const card = document.querySelector('.page-sheet .account-ed');
            const pos = el => [...card.querySelectorAll('*')].indexOf(el);
            return [pos(card.querySelector('[data-nivel="nivel"]')), pos(card.querySelector('[data-nivel="meta_nivel"]')), pos(card.querySelector('[data-fbc="meta_valor"]'))]; })()""")
        self.assertEqual(order, sorted(order), "nível, próximo nível e pede investido (o cartão, na aba Cartões)")
        self.tab("cartoes")
        self.fill_in('[data-fbc="limite"][data-i="0"]', "5.000")
        self.assertEqual(self.text('.page-sheet .limit-available[data-lim="0"]'), "Usado R$ 1.000; disponível R$ 4.000.", "as compras não pagas menos o estorno")
        self.click('.page-sheet [data-a="bc-adic"][data-i="0"]')
        self.fill_in('[data-fba="pessoa"][data-i="0"][data-j="0"]', "Beto")
        self.fill_in('[data-fba="limite"][data-i="0"][data-j="0"]', "1.500")
        self.click('.page-sheet [data-a="bc-adic-add"][data-i="0"]')
        self.fill_in('[data-fba="pessoa"][data-i="0"][data-j="1"]', "Carla")
        # Os adicionais no quadro recuado, com a linha fina entre um e outro e o Outro adicional dentro
        self.assertEqual(self.js("""(() => { const box = document.querySelector('.page-sheet [data-grupo="credito"] .sub-op > .sub-box');
            const it = [...box.querySelectorAll(':scope > .addition-item')];
            return [it.length, it.map(x => getComputedStyle(x).borderTopStyle), !!box.querySelector(':scope > [data-a="bc-adic-add"]'),
              Math.round(box.getBoundingClientRect().left - box.closest('.bank-account-op').getBoundingClientRect().left)]; })()"""),
                         [2, ["none", "solid"], True, 26])
        self.click('.page-sheet [data-a="bc-adic-add"][data-i="0"]')  # um vazio: não é gravado
        self.click('[data-a="b-salvar"]:not([data-mais])')
        c = self.bank("b-azul")["contas"][0]
        self.assertEqual((c["limite"], [(a["pessoa"], a.get("limite")) for a in c["adicionais"]]), (5000, [("Beto", 1500), ("Carla", None)]))
        # sem cartão, o limite e os adicionais não ficam
        self.click('.bank-row[data-id="b-azul"]')
        self.tab("cartoes")
        self.click('.page-sheet [data-a="bc-cartao"][data-i="0"]')
        self.assertEqual(self.account('.page-sheet [data-fbc="limite"][data-i="0"], .page-sheet [data-a="bc-adic"][data-i="0"]'), 0)
        self.click('[data-a="b-salvar"]:not([data-mais])')
        c = self.bank("b-azul")["contas"][0]
        self.assertNotIn("limite", c)
        self.assertNotIn("adicionais", c)

    def test_1_74_adicional_com_o_mesmo_limite(self):
        """Cada adicional pode ter o mesmo limite do principal: o campo só mostra o do principal, e o limite dele não é gravado (fica mesmo_limite);
        a lista e a IA dizem."""
        self.open_banks(base(bancos=BANKS))
        self.click('.bank-row[data-id="b-azul"]')
        self.tab("cartoes")
        self.fill_in('[data-fbc="limite"][data-i="0"]', "8.000")
        self.click('.page-sheet [data-a="bc-adic"][data-i="0"]')
        self.fill_in('[data-fba="pessoa"][data-i="0"][data-j="0"]', "Beto")
        self.fill_in('[data-fba="limite"][data-i="0"][data-j="0"]', "1.500")
        self.assertEqual(self.account('.page-sheet [data-a="bc-adic-mesmo"][data-j="0"]'), 1, "Mesmo limite do principal, em cada adicional")
        self.click('.page-sheet [data-a="bc-adic-mesmo"][data-i="0"][data-j="0"]')
        lim = '.page-sheet [data-fba="limite"][data-i="0"][data-j="0"]'
        self.assertEqual((self.pg.input_value(lim), self.pg.get_attribute(lim, "readonly")), ("8.000", ""), "o do principal, só à mostra")
        self.click('[data-a="b-salvar"]:not([data-mais])')
        (a,) = self.bank("b-azul")["contas"][0]["adicionais"]
        self.assertEqual((a["pessoa"], a.get("mesmo_limite"), "limite" in a), ("Beto", True, False))
        self.click('.bank-row[data-id="b-azul"]')
        self.tab("cartoes")
        self.click('.page-sheet [data-a="bc-adic-mesmo"][data-i="0"][data-j="0"]')
        self.fill_in(lim, "2.000")
        self.click('[data-a="b-salvar"]:not([data-mais])')
        (a,) = self.bank("b-azul")["contas"][0]["adicionais"]
        self.assertEqual((a.get("limite"), "mesmo_limite" in a), (2000, False), "desligado, o limite dele de novo")

    def test_adicional_desligado_tira_os_adicionais(self):
        self.open_banks(base(bancos=BANKS))
        self.click('.bank-row[data-id="b-azul"]')
        self.tab("cartoes")
        self.click('.page-sheet [data-a="bc-adic"][data-i="0"]')
        self.fill_in('[data-fba="pessoa"][data-i="0"][data-j="0"]', "Beto")
        self.click('.page-sheet [data-a="bc-adic-rm"][data-i="0"][data-j="0"]')
        self.assertEqual(self.account('.page-sheet [data-fba="pessoa"]'), 0, "a lixeira tira")
        self.click('.page-sheet [data-a="bc-adic"][data-i="0"]')
        self.click('.page-sheet [data-a="bc-adic"][data-i="0"]')
        self.assertEqual(self.account('.page-sheet [data-fba="pessoa"]'), 0, "desligar tira todos")
        self.assertEqual(self.text('.page-sheet .limit-available[data-lim="0"]'), "", "sem limite, nada")

    def test_meta_de_um_terceiro_conta_os_investimentos_dele(self):
        banks = [{"id": "b-verde", "nome": "Banco Verde", "cor": "#4CD3A5", "contas": [
            {"id": "k-verde", "pessoa": "Ana", "cartao": False, "fechamento": 1, "vencimento": 10, "meta_nivel": "Prime", "meta_valor": 3000},
            {"id": "k-carla", "pessoa": "Carla", "cartao": False, "fechamento": 1, "vencimento": 10, "meta_nivel": "Prime", "meta_valor": 3000}]}]
        self.open_banks(base(bancos=banks, investimentos=INVS))
        self.assertEqual(self.js("T.S.d.bancos[0].contas.map(c => T.goalLevel(c, 'b-verde'))"),
                         [{"nome": "Prime", "pede": 3000, "tem": 4000, "falta": 0}, {"nome": "Prime", "pede": 3000, "tem": 2500, "falta": 500}],
                         "Ana: o Tesouro Verde (4.000, dela); Carla: a poupança dela (2.500)")

    # (era a lista do celular do <datalist>, fora do visual do app; agora as sugestões aparecem dentro da janela)
    def test_sugestoes_no_visual_do_app(self):
        self.open_banks(base(bancos=BANKS))
        self.click("#nav .add")  # Com bancos, o + da barra (Novo banco) cria
        self.assertEqual(self.account('.page-sheet input[list]'), 0, "nenhum campo com a lista do celular")
        self.pg.click("#b-name")
        self.pg.keyboard.type("bra")
        self.pg.wait_for_selector(".page-sheet .sug-box .sug-op")
        # Da lista oficial dos bancos, com o código
        self.assertEqual(self.texts(".page-sheet .sug-box .sug-op"), ["Banco do Brasil · 001", "Bradesco · 237"], "o que tem o texto em qualquer parte")
        self.pg.click(".page-sheet .sug-op >> nth=1")
        self.assertEqual(self.pg.input_value("#b-name"), "Bradesco", "o nome, sem o código")
        self.assertEqual(self.js("T.FB.nome"), "Bradesco", "o campo recebe como se fosse digitado")
        self.assertEqual(self.js("T.FB.codigo"), "237")
        self.assertEqual(self.account(".page-sheet .sug-box"), 0, "escolheu, fecha")
        # a pessoa da conta: as sugestões ficam embaixo da linha do nome
        self.pg.fill('[data-fbc="pessoa"][data-i="0"]', "")
        self.pg.keyboard.type("b")
        self.pg.wait_for_selector(".page-sheet .account-ed .sug-box")
        self.assertEqual(self.texts(".page-sheet .account-ed .sug-op"), ["Beto"])
        self.assertTrue(self.js("document.querySelector('.page-sheet .account-ed .sug-box').previousElementSibling.classList.contains('account-l')"))
        self.pg.click("#b-obs")
        self.pg.wait_for_function("() => !document.querySelector('.page-sheet .sug-box')")

    def test_o_cursor_da_janela_nao_abre_as_sugestoes(self):
        """No computador, a janela já traz o cursor no nome; a lista espera a pessoa escrever, para não cobrir o resto."""
        self.open_banks(base(bancos=BANKS))
        self.click("#nav .add")
        self.pg.wait_for_function("() => document.activeElement && document.activeElement.id === 'b-name'")
        self.pg.wait_for_timeout(250)
        self.assertEqual(self.account(".page-sheet .sug-box"), 0, "o cursor sozinho não abre a lista")
        self.pg.keyboard.type("bra")
        self.pg.wait_for_selector(".page-sheet .sug-box .sug-op")
        self.assertEqual(len(self.texts(".page-sheet .sug-box .sug-op")), 2, "escreveu sem clicar no campo, e ela abre")

    def test_banco_sem_nome_nao_salva(self):
        self.open_banks()
        self.click("#nav .add")  # Com bancos, o + da barra (Novo banco) cria
        self.click('[data-a="b-salvar"]:not([data-mais])')
        self.assertEqual(self.sheet(), "Novo banco", "a janela continua aberta")
        self.assertEqual(self.text(".page-sheet .msg-error"), "Dê um nome ao banco.")
        self.assertEqual(len(self.data()["bancos"]), 2)

    def test_banco_com_nome_repetido_nao_salva(self):
        self.open_banks()
        self.click("#nav .add")  # Com bancos, o + da barra (Novo banco) cria
        self.fill_in("#b-name", "banco azul")
        self.click('[data-a="b-salvar"]:not([data-mais])')
        self.assertEqual(self.text(".page-sheet .msg-error"), "Já existe um banco com esse nome.", "sem diferença de maiúsculas")
        self.assertEqual(len(self.data()["bancos"]), 2)

    def test_dia_do_cartao_so_aceita_numeros_e_fica_dentro_do_mes(self):
        self.open_banks()
        self.click('[data-a="banco"][data-id="b-verde"]')
        self.tab("cartoes")
        self.click('.page-sheet [data-a="bc-cartao"][data-i="0"]')
        self.type_in('[data-fbc="fechamento"]', "4x5")
        self.assertEqual(self.pg.input_value('[data-fbc="fechamento"]'), "45", "letras não entram")
        self.type_in('[data-fbc="vencimento"]', "12")
        self.click('[data-a="b-salvar"]:not([data-mais])')
        c = self.bank("b-verde")["contas"][0]
        self.assertEqual((c["cartao"], c["fechamento"], c["vencimento"]), (True, 31, 12), "dia 45 vira o último dia possível (31)")

    def test_editar_banco_troca_a_cor_e_adiciona_pessoa(self):
        self.open_banks()
        self.click('[data-a="banco"][data-id="b-verde"]')
        self.assertEqual(self.sheet(), "Editar banco")
        self.click('.page-sheet [data-a="b-cor"][data-v="#FF77A9"]')
        self.click('.page-sheet [data-a="bc-add"]')
        self.fill_in('[data-fbc="pessoa"][data-i="1"]', "Carla")
        self.click('[data-a="b-salvar"]:not([data-mais])')
        green = self.bank("b-verde")
        self.assertEqual((green["cor"], [c["pessoa"] for c in green["contas"]]), ("#FF77A9", ["Ana", "Carla"]))
        self.assertEqual(self.wait_for_notice("Banco"), "Banco salvo")
        self.assertEqual(self.js("document.querySelector('[data-a=\"banco\"][data-id=\"b-verde\"] .home').style.getPropertyValue('--c')"), "#FF77A9",
                         "a cor nova na lista")

    def test_excluir_banco_pede_confirmacao_e_solta_investimentos_e_lancamentos(self):
        entry = [{"id": "c1", "tipo": "despesa", "descricao": "Farmácia", "valor": 120, "data": "2026-10-01", "conta": "k-ana", "cartao": True, "pago": True}]
        self.open_banks(base(bancos=BANKS, investimentos=[INV_CDB], lancamentos=entry))
        self.click('[data-a="banco"][data-id="b-azul"]')
        self.click('.page-sheet [data-a="b-excluir"]')
        self.assertEqual(self.sheet(), "Apagar banco?")
        self.assertIn("1 investimento e 1 lançamento ficam sem banco. Dá para escolher outro depois.", self.sheet_text())
        self.click('.dialog-footer [data-a="confirmar"]')
        d = self.data()
        self.assertEqual([b["nome"] for b in d["bancos"]], ["Banco Verde"])
        self.assertEqual(d["investimentos"][0]["banco"], "")
        self.assertEqual((d["lancamentos"][0]["conta"], d["lancamentos"][0]["cartao"]), ("", False), "a compra perde a conta e o cartão que sumiram")
        self.assertEqual(self.wait_for_notice("Banco"), "Banco apagado")

    def test_desfazer_o_banco_apagado_devolve_as_contas_e_os_investimentos(self):
        entry = [{"id": "c1", "tipo": "despesa", "descricao": "Farmácia", "valor": 120, "data": "2026-10-01", "conta": "k-ana", "cartao": True, "pago": True}]
        self.open_banks(base(bancos=BANKS, investimentos=[INV_CDB], lancamentos=entry))
        before = self.data()
        self.click('[data-a="banco"][data-id="b-azul"]')
        self.click('.page-sheet [data-a="b-excluir"]')
        self.click('.dialog-footer [data-a="confirmar"]')
        self.wait_for_notice("Banco")
        self.click('#toast .toast-a')
        self.wait_for_notice("Desfeito")
        d = self.data()
        for k in ("bancos", "investimentos", "lancamentos"):
            self.assertEqual(d[k], before[k], k)

    # BUG: a confirmação "Apagar banco?" é aberta de dentro de "Editar banco", mas o Cancelar fecha tudo em vez de voltar para o banco. Igual nas
    # outras confirmações abertas de uma janela (Apagar categoria?, Restaurar esta versão?, Apagar lançamento?).
    def test_cancelar_a_exclusao_volta_para_editar_banco_sem_apagar(self):
        self.open_banks()
        self.click('[data-a="banco"][data-id="b-azul"]')
        self.click('.page-sheet [data-a="b-excluir"]')
        self.click('.dialog-footer [data-a="fechar"]')
        self.assertEqual(len(self.data()["bancos"]), 2, "nada apagado")
        self.assertEqual(self.sheet(), "Editar banco")

# ---------------------------------------------------------------------------------------------------------------
class TestMoreCash(MoreScreen):
    def open_box(self, d):
        self.open_(d, ui={"tab": "mais", "maisTela": "caixa"})

    def open_cats(self, d):
        self.open_(d, ui={"tab": "mais", "maisTela": "categorias"})

    def test_nova_categoria_de_gasto_com_cor(self):
        # A tela Categorias, sem a Nova categoria no fim; o + de baixo cria uma
        self.open_cats(base())
        self.assertEqual(self.text("#app .header h1"), "Categorias")
        self.assertEqual(self.account('[data-a="categoria-nova"]'), 0)
        self.assertEqual(self.js("[...document.querySelectorAll('#app .more-panel > section.card')].map(c => [c.id, c.querySelector('.more-head h2').textContent])"),
                         [["categorias", "Gastos"], ["categorias-rec", "Recebimentos"]], "os gastos e os recebimentos em cartões separados")
        self.assertEqual(self.pg.get_attribute("#nav .add", "aria-label"), "Adicionar: nova categoria")
        self.click("#nav .add")
        self.assertEqual(self.sheet(), "Nova categoria")
        self.assertEqual(self.text('.page-sheet [data-a="cat-tipo"].on'), "Gasto", "a Nova categoria começa em Gasto")
        # O Limite por mês embaixo do tipo
        self.assertEqual(self.js("[...document.querySelectorAll('#sheets .dialog-body > .form-field')].map(c => c.querySelector('#cat-nome') ? 'nome' : c.querySelector('[data-a=\"cat-tipo\"]') ? 'tipo' : c.querySelector('#cat-limit') ? 'limite' : c.matches('[data-fold=\"cat-cor\"]') ? 'cor' : '?')"),
                         ["nome", "tipo", "limite", "cor"])
        self.fill_in("#cat-nome", "Viagens")
        self.click('.page-sheet [data-a="cat-cor"][data-v="#3CCBDA"]')
        self.click('[data-a="cat-salvar"]:not([data-mais])')
        self.assertIsNone(self.sheet())
        new_one = self.data()["categorias"][-1]
        self.assertEqual((new_one["nome"], new_one["tipo"], new_one["cor"]), ("Viagens", "despesa", "#3CCBDA"))
        self.assertEqual(self.wait_for_notice("Categoria"), "Categoria criada")
        self.assertEqual(self.pg.locator('#categorias [data-a="categoria"]', has_text="Viagens").count(), 1)

    def test_1_157_sem_nenhuma_a_nova_categoria_no_cartao(self):
        # o PADROES.md, «Nova coisa no fim da lista»: sem nenhuma do tipo, a Nova categoria no cartão dele, no tipo dele
        # (os Recebimentos nunca ficam vazios: o Salário é fixo)
        self.open_cats(base(categorias=[{"id": "c-x", "nome": "Freela", "tipo": "receita", "cor": "#3CCBDA"}]))
        self.assertEqual(self.account('#categorias-rec [data-a="categoria-nova"]'), 0)
        self.click('#categorias [data-a="categoria-nova"][data-v="despesa"]')
        self.assertEqual(self.text('.page-sheet [data-a="cat-tipo"].on'), "Gasto")

    def test_1_157_o_salario_e_fixo(self):
        # O Salário volta quando falta, com o nome de sempre; na janela, o nome travado e sem o Apagar; só a cor muda
        cats = [{"id": "c-salario", "nome": "Ordenado", "tipo": "despesa", "cor": "#3CCBDA"}, {"id": "c-x", "nome": "Mercado", "tipo": "despesa", "cor": "#F2C14E"}]
        self.open_cats(base(categorias=cats))
        salt = next(c for c in self.js("T.S.d.categorias") if c["id"] == "c-salario")
        self.assertEqual((salt["nome"], salt["tipo"]), ("Salário", "receita"))
        self.click('[data-a="categoria"][data-id="c-salario"]')
        self.assertEqual(self.sheet(), "Editar categoria")
        self.assertTrue(self.js("document.querySelector('#cat-nome').readOnly"))
        self.assertEqual(self.account('.page-sheet [data-a="cat-excluir"]'), 0, "sem o Apagar")
        self.assertIn("Esta categoria é dos Descontos na fonte", self.sheet_text())
        self.click('.page-sheet [data-a="cat-cor"][data-v="#F2C14E"]')
        self.click('[data-a="cat-salvar"]:not([data-mais])')
        c = next(x for x in self.data()["categorias"] if x["id"] == "c-salario")
        self.assertEqual((c["nome"], c["cor"]), ("Salário", "#F2C14E"))
        # sem o Salário nos dados: volta, antes do primeiro recebimento
        self.open_cats(base(categorias=[{"id": "c-x", "nome": "Mercado", "tipo": "despesa", "cor": "#F2C14E"}, {"id": "c-r", "nome": "Freela", "tipo": "receita", "cor": "#62B5FF"}]))
        self.assertEqual([c["id"] for c in self.js("T.S.d.categorias")], ["c-x", "c-salario", "c-r"])

    def test_categoria_sem_nome_nao_salva(self):
        self.open_cats(base())
        n = len(self.data()["categorias"])
        self.click("#nav .add")
        self.click('.page-sheet [data-a="cat-tipo"][data-v="receita"]')
        self.click('[data-a="cat-salvar"]:not([data-mais])')
        self.assertEqual(self.text(".page-sheet .msg-error"), "Dê um nome.")
        self.assertEqual(len(self.data()["categorias"]), n)

    def test_editar_categoria_mostra_quantos_usam_e_troca_nome_e_cor(self):
        entry = [{"id": "m1", "tipo": "despesa", "descricao": "Feira", "valor": 80, "data": "2026-11-01", "pago": True, "categoria": "c-mercado"}]
        rec = [{"id": "r-m", "tipo": "despesa", "descricao": "Cesta", "valor": 200, "dia": 3, "inicio": "2026-01", "categoria": "c-mercado"}]
        self.open_cats(base(lancamentos=entry, recorrencias=rec))
        self.click('[data-a="categoria"][data-id="c-mercado"]')
        self.assertEqual(self.sheet(), "Editar categoria")
        self.assertIn("2 lançamentos usam esta categoria.", self.sheet_text())
        self.fill_in("#cat-nome", "Supermercado")
        self.click('.page-sheet [data-a="cat-cor"][data-v="#F2C14E"]')
        self.click('[data-a="cat-salvar"]:not([data-mais])')
        c = next(x for x in self.data()["categorias"] if x["id"] == "c-mercado")
        self.assertEqual((c["nome"], c["cor"]), ("Supermercado", "#F2C14E"))
        self.assertEqual(self.wait_for_notice("Categoria"), "Categoria salva")

    def test_apagar_categoria_deixa_os_lancamentos_sem_categoria(self):
        entry = [{"id": "m1", "tipo": "despesa", "descricao": "Feira", "valor": 80, "data": "2026-11-01", "pago": True, "categoria": "c-mercado"},
                {"id": "o1", "tipo": "despesa", "descricao": "Cinema", "valor": 40, "data": "2026-11-01", "pago": True, "categoria": "c-lazer"}]
        rec = [{"id": "r-m", "tipo": "despesa", "descricao": "Cesta", "valor": 200, "dia": 3, "inicio": "2026-01", "categoria": "c-mercado"}]
        self.open_cats(base(lancamentos=entry, recorrencias=rec))
        self.click('[data-a="categoria"][data-id="c-mercado"]')
        self.click('.page-sheet [data-a="cat-excluir"]')
        self.assertEqual(self.sheet(), "Apagar categoria?")
        self.assertIn("Os lançamentos dela ficam sem categoria.", self.sheet_text())
        self.click('.dialog-footer [data-a="confirmar"]')
        d = self.data()
        self.assertNotIn("c-mercado", [c["id"] for c in d["categorias"]])
        self.assertEqual([l["categoria"] for l in d["lancamentos"]], ["", "c-lazer"], "só os dela ficam sem categoria")
        self.assertEqual(d["recorrencias"][0]["categoria"], "", "o fixo também")
        self.assertEqual(self.wait_for_notice("Categoria"), "Categoria apagada")

    def test_1_108_novo_fixo_no_fim_e_no_mais_do_meio(self):
        """PADROES.md: o Adicionar do meio, aqui, um fixo (a despesa em Todo mês); o Novo fixo no fim da lista saiu."""
        self.open_box(base(bancos=BANKS, recorrencias=RECURRINGS))
        # Sem o Novo fixo no fim dos fixos
        self.assertEqual(self.account('#fixos [data-a="fixo-novo"]'), 0)
        self.assertEqual(self.pg.get_attribute("#nav .add", "aria-label"), "Adicionar: novo fixo")
        self.click("#nav .add")
        self.assertEqual(self.text('.page-sheet [data-a="lf-set"][data-k="repete"].on'), "Todo mês")

    def test_fixos_separados_com_o_total_por_mes_e_sem_os_parados(self):
        self.open_box(base(bancos=BANKS, recorrencias=RECURRINGS))
        # Um cartão para cada, com o total por mês no título; os de uma vez por ano no cartão deles, com os encerrados no fim
        self.assertEqual(self.text("#app .header h1"), "Fixos")
        self.assertEqual(self.account("#app #categorias"), 0, "as categorias têm a tela delas")
        self.assertEqual(self.js("[...document.querySelectorAll('#app .more-panel > section.card')].map(c => [c.id, c.querySelector('.more-head h2').textContent, (c.querySelector('.more-aside') || {}).textContent || ''])"),
                         [["fixos-rec", "Recebimentos", "R$ 5.000 por mês"], ["fixos", "Gastos", "R$ 1.300 por mês"], ["fixos-ano", "Uma vez por ano", ""]])
        self.assertEqual(self.account("#app .more-panel .panel-intro"), 0, "sem a frase de cima")
        self.assertIn("Todo dia 15 · Banco Azul · Ana · cartão", self.row("#fixos .bank-row", "Internet"))
        self.assertIn("Todo ano, 1 de fevereiro", self.row("#fixos-ano .bank-row", "IPTU"))
        self.assertIsNone(self.row("#app .bank-row", "Academia"), "parou em outubro: sai da lista")
        self.assertEqual(self.text('#fixos-ano [data-a="recolher"]'), "Encerrados (1)")
        self.click('#fixos-ano [data-a="recolher"]')
        self.assertIn("até out/26", self.row('#fixos-ano [data-rec="fixos-encerrados"] .bank-row', "Academia"))
        self.click('#fixos-ano [data-a="recolher"]')
        self.assertEqual(self.account('#fixos-ano [data-rec="fixos-encerrados"] .bank-row'), 0, "fecha de novo")

    def test_1_142_o_fixo_da_conta_de_luz_pela_projecao(self):
        """O fixo de R$ 0 ligado à Conta de luz vale o lançamento do mês (a projeção pelo consumo), no valor, nos Gastos e no total; sem «R$ -0 por
        mês»."""
        rec = [{"id": "r-luz", "tipo": "despesa", "descricao": "Luz", "valor": 0.3, "dia": 10, "inicio": "2026-01"}]
        entry = [{"id": "l-luz", "tipo": "despesa", "descricao": "Luz", "valor": 187.6, "data": "2026-11-10", "pago": False,
                 "recorrencia": "r-luz", "competencia": "2026-11",
                 "obs": "Energia: 40,0 kWh até o dia 2 (R$ 12,51) · projeção do mês: 600,0 kWh (R$ 187,60)"}]
        self.open_box(base(lancamentos=entry, recorrencias=rec))
        self.assertIn("R$ 188", self.row("#fixos .bank-row", "Luz"))
        self.assertIn("projeção", self.row("#fixos .bank-row", "Luz"))
        self.assertEqual(self.js("document.querySelector('#fixos .more-aside').textContent"), "R$ 188 por mês")
        # sem o lançamento do mês com a energia: o valor padrão, e o que arredonda para zero sai sem o sinal
        self.open_box(base(recorrencias=rec))
        self.assertIn("padrão", self.row("#fixos .bank-row", "Luz"))
        self.assertEqual(self.js("document.querySelector('#fixos .more-aside').textContent"), "R$ 0 por mês", "sem o «R$ -0»")

    def test_1_143_1_o_valor_da_luz_travado(self):
        """Com a Conta de luz ligada, o valor deste mês do fixo dela não se escreve até ser pago; marcado como pago, abre; A pagar de novo, volta o
        do mês; o Todos os meses não leva a projeção para o valor padrão."""
        rec = [{"id": "r-luz", "tipo": "despesa", "descricao": "Luz", "valor": 0.3, "dia": 10, "inicio": "2026-01"}]
        entry = [{"id": "l-luz", "tipo": "despesa", "descricao": "Luz", "valor": 187.6, "data": "2026-11-10", "pago": False,
                 "recorrencia": "r-luz", "competencia": "2026-11",
                 "obs": "Energia: 40,0 kWh até o dia 2 (R$ 12,51) · projeção do mês: 600,0 kWh (R$ 187,60)"}]
        self.addCleanup(lambda: self.js("(T.S.luzFixo = '', true)"))
        open_ = lambda lid: (self.js("(T.openEntry(a), true)", lid), self.wait())
        lock = lambda: self.js("(e => e.readOnly)(document.querySelector('#lf-value'))")
        # sem a Conta de luz ligada: o valor se escreve como sempre
        self.open_box(base(lancamentos=entry, recorrencias=rec))
        self.js("(T.S.luzFixo = '', true)")
        open_("l-luz")
        self.assertFalse(lock())
        self.assertEqual(self.account(".page-sheet .lf-power"), 0)
        self.js("(T.closeSheet(), true)")
        self.wait()
        # ligada: travado, com o porquê
        self.js("(T.S.luzFixo = 'r-luz', true)")
        open_("l-luz")
        self.assertTrue(lock())
        self.assertEqual(self.account(".page-sheet .prefix.is-locked"), 1)
        self.assertIn("Vem do consumo de energia", self.text(".page-sheet .lf-power .help-text"))
        self.assertEqual(self.js("document.querySelector('#lf-value').value"), "187,60")
        # Pago: abre para pôr o valor da conta; A pagar de novo: volta o do mês
        self.click('.page-sheet [data-a="lf-pago"][data-v="1"]')
        self.assertFalse(lock())
        self.type_in("#lf-value", "21040")
        self.assertEqual(self.js("T.LF.valor"), 210.4)
        self.click('.page-sheet [data-a="lf-pago"][data-v=""]')
        self.assertTrue(lock())
        self.assertEqual(self.js("T.LF.valor"), 187.6)
        # Todos os meses travado: o valor padrão do fixo fica, a projeção do mês também
        self.click('.dialog-footer [data-a="lf-salvar"][data-v="todos"]')
        d = self.data()
        self.assertEqual(next(r for r in d["recorrencias"] if r["id"] == "r-luz")["valor"], 0.3)
        self.assertEqual(next(x for x in d["lancamentos"] if x["id"] == "l-luz")["valor"], 187.6)
        # no começo do mês a projeção é zero: travado, salva mesmo assim (o consumo põe o valor depois)
        open_("l-luz")
        self.js("(T.LF.valor = 0, T.LF.descricao = 'Luz de casa', true)")
        self.click('.dialog-footer [data-a="lf-salvar"][data-v="este"]')
        self.wait()
        self.assertEqual(self.js("JSON.stringify(T.LF.erros)"), "{}", "sem o Coloque o valor")
        self.assertEqual(next(x for x in self.data()["lancamentos"] if x["id"] == "l-luz")["descricao"], "Luz de casa")
        # pago com o valor da conta
        open_("l-luz")
        self.click('.page-sheet [data-a="lf-pago"][data-v="1"]')
        self.type_in("#lf-value", "19990")
        self.click('.dialog-footer [data-a="lf-salvar"][data-v="este"]')
        x = next(x for x in self.data()["lancamentos"] if x["id"] == "l-luz")
        self.assertEqual((x["valor"], x["pago"]), (199.9, True))
        open_("l-luz")
        self.assertFalse(lock(), "pago: o consumo não muda mais")
        self.js("(T.closeSheet(), true)")
        self.wait()
        # O mês que vem também (o toque no Fixos abre ele), com a estimativa pelo consumo deste mês
        self.click('#fixos [data-a="fixo"][data-id="r-luz"]')
        self.wait()
        self.assertEqual(self.js("T.LF.competencia"), "2026-12")
        self.assertTrue(lock())
        self.assertEqual(self.js("document.querySelector('#lf-value').value"), "199,90", "a estimativa: o deste mês")
        self.assertIn("quando o mês começar", self.text(".page-sheet .lf-power .help-text"))
        self.assertIn("O valor vem do consumo de energia.", self.text(".page-sheet .notice-fixed"))
        self.assertNotIn("Valor de cada", self.text(".page-sheet .notice-fixed"))
        self.click('.page-sheet [data-a="lf-pago"][data-v="1"]')
        self.assertFalse(lock(), "pago, abre")
        self.click('.page-sheet [data-a="lf-pago"][data-v=""]')
        self.assertTrue(lock())
        self.assertEqual(self.js("T.LF.valor"), 199.9)
        self.js("(T.closeSheet(), true)")
        self.wait()
        # um mês que passou e ficou a pagar: travado também
        open_("v:r-luz:2026-10")
        self.assertTrue(lock())
        self.assertIn("Vem do consumo de energia", self.text(".page-sheet .lf-power .help-text"))
        self.js("(T.closeSheet(), true)")
        self.wait()
        # um recebimento com o mesmo fixo não é a conta de luz
        self.assertFalse(self.js("T.lockedElectricity({id: 'x', tipo: 'receita', recorrencia: 'r-luz', pago: false})"))

    def test_tocar_no_fixo_abre_o_do_proximo_mes(self):
        self.open_box(base(bancos=BANKS, recorrencias=RECURRINGS))
        self.click('#fixos [data-a="fixo"][data-id="r-alug"]')
        self.assertEqual(self.sheet(), "Despesa")
        self.assertEqual(self.js("[T.LF.competencia, T.LF.data, T.LF.valor]"), ["2026-12", "2026-12-10", 1200])
        self.assertEqual([t.strip() for t in self.texts(".dialog-footer .btn")], ["", "Salvar só este mês", "Salvar todos os meses"], "1.135.0: a lixeira na frente")

# ---------------------------------------------------------------------------------------------------------------
class TestIntegrations(MoreScreen):
    def open_int(self, d=None, assets=None):
        self.open_(d or base(bancos=BANKS, investimentos=[INV_CDB]), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"}, assets=assets)
        self.did_load()

    def did_store(self):
        """Espera o campo da Conta de luz ser guardado (250 ms depois do change) e o pedido voltar: o «Guardado» que chega
        depois passa por cima do aviso que o teste lê."""
        self.pg.wait_for_function("!window.GERENCIA_TESTE.enT")
        self.pg.evaluate("async () => { try { await window.GERENCIA_TESTE.enRequest; } catch (e) { /* ok */ } }")
        self.wait()

    def did_load(self):
        """Espera os cartões das Integrações terminarem de carregar: cada um redesenha a tela (e uma janela aberta) quando
        chega, e um redesenho no meio de um fill do Playwright perde o que foi escrito (a senha que voltava «Nenhum»)."""
        self.pg.wait_for_function("""(() => { const S = window.GERENCIA_TESTE.S;
          return !S.usoPedido && !S.iaPedido && !S.senhasPedido && !S.energiaPedido && !S.cotacoesPedido && !S.cambioPedido
            && !S.avisoPedido && !S.emailsPedido; })()""")
        self.wait()

    def test_desligar_usar_ia_some_com_os_botoes_de_ia(self):
        self.open_int()
        self.click('#ia [data-a="ajuste"][data-k="ia"]')
        self.assertFalse(self.data()["ajustes"]["ia"])
        self.assertEqual(self.account("#app .sync"), 0, "1.111.0: sem a linha «IA desligada» embaixo do título")
        self.assertIn("A IA lê as faturas e os recibos, ouve você, conversa e atualiza os saldos e os preços das dicas.", self.text("#ia"))
        self.assertEqual((self.account("#uso-ia"), self.account("#ai-incoming")), (0, 0), "somem o Uso da IA e a escolha da IA")
        self.go_to("caixa")
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.sheet(), "Nova despesa")
        self.assertEqual(self.account(".imp-tile"), 0, "sem Colar mensagem, Fatura e Digitalizar")
        self.click('.dialog-header [data-a="fechar"]')
        self.go_to("inicio")
        self.click('#nav [data-a="novo"]')
        self.assertFalse(self.visible('.choices [data-a="ia"]'), "Ler com IA some do Adicionar")

    # ---- a Memória da IA: o cartão em Integrações, logo depois do IA; uma memória só, compartilhada por todos os apps
    def test_memoria_da_ia(self):
        self.open_()
        self.go_to_more("config", "integracoes")
        self.pg.wait_for_selector("#memoria-ia .mem-list .password-l")
        ids = self.js("[...document.querySelectorAll('#app section.card, #tela section.card, section.card')].map(s => s.id)")
        self.assertEqual(ids.index("memoria-ia"), ids.index("ia") + 1, ids)
        self.assertEqual(self.text("#memoria-ia h2"), "Memória da IA")
        self.assertEqual(self.text("#memoria-ia .panel-intro"), "O que você escreve aqui a IA lembra em toda conversa, em todos os módulos.")
        self.assertEqual(self.js("[document.querySelectorAll('#memoria-ia .more-head svg').length > 0, document.querySelectorAll('#memoria-ia .lbl svg').length, [...document.querySelectorAll('#memoria-ia .btn')].every(b => b.querySelector('svg'))]"), [True, 1, True])
        self.assertEqual(self.js("[...document.querySelectorAll('#memoria-ia .password-l')].map(l => l.querySelector('b').textContent)"), ["Padaria é sempre da categoria Alimentação"])
        self.assertIn("GerencIA · Ana", self.text("#memoria-ia .password-l small"))
        self.fill_in("#mem-texto", "A feira da casa é sempre no sábado de manhã, e o pão é o da padaria da esquina, nunca o do mercado")
        self.assertTrue(self.js("(() => { const t = document.querySelector('#mem-texto'); return t.scrollHeight <= t.clientHeight + 1 && t.offsetHeight > 60; })()"), "o campo cresce com o texto, sem rolagem dentro dele")
        self.fill_in("#mem-texto", "A feira é no sábado")
        self.click('#memoria-ia [data-a="mem-add"]')
        self.pg.wait_for_function("document.querySelectorAll('#memoria-ia .password-l').length === 2")
        self.assertEqual(self.pg.input_value("#mem-texto"), "", "o campo fica vazio para a próxima")
        self.click('#memoria-ia [data-a="mem-del"]')
        self.pg.wait_for_function("document.querySelectorAll('#memoria-ia .password-l').length === 1")
        self.assertEqual(self.js("document.querySelector('#memoria-ia .password-l b').textContent"), "A feira é no sábado")
        box = self.js("[Math.round(document.querySelector('#mem-texto').getBoundingClientRect().height), Math.round(document.querySelector('.mem-save').getBoundingClientRect().height)]")
        self.assertEqual(box[0], box[1], "o campo e o botão com a mesma altura")
        self.assertTrue(self.js("document.documentElement.scrollWidth <= window.innerWidth"), "nada passa da largura")
        # a memória é da IA: com Usar IA desligado, o cartão some
        self.js("(T.S.d.ajustes.ia = false, T.render(), true)")
        self.assertEqual(self.js("document.querySelectorAll('#memoria-ia').length"), 0)

    # ---- Senhas dos PDFs (as senhas ficam no servidor; a tela só vê o nome e o fim escondido)
    def passwords(self):
        return self.js("[...document.querySelectorAll('#senhas-pdf .password-l')].map(l => [l.querySelector('b').textContent, l.querySelector('small').textContent])")

    def dialog_closed(self):
        """Espera a janela fechar e o Voltar que ela deu no histórico chegar (antes dele, uma janela nova fecharia junto)."""
        # (até 15 s: a senha vai ao servidor antes de a janela fechar, e o GitHub às vezes demora mais que 5 s)
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.TOP_SHEET && !(history.state && history.state.g)", timeout=15000)
        self.wait()

    def open_password(self):
        """Abre a Nova senha e espera o foco ir para o Nome (60 ms depois, no computador): um fill nesse meio-tempo
        escrevia a senha no Nome (o teste da senha que voltava «Nenhum» no GitHub)."""
        self.click('#senhas-pdf [data-a="senha-nova"]')
        self.pg.wait_for_function("document.activeElement && document.activeElement.id === 'password-form-name'")

    def new_password(self, name, password):
        self.open_password()
        self.fill_in("#password-form-name", name)
        self.fill_in("#password-form-value", password)
        self.click('#sheets [data-a="senha-salvar"]:not([data-mais])')
        self.dialog_closed()

    def test_1_158_o_preco_a_cada_e_quem_recebe(self):
        """Com a IA, o Buscar o preço a cada (de início, Nunca) e, com ele, o Avisar no celular com o Quem recebe e o Testar."""
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.pg.wait_for_selector("#energia .energy-every")
        self.did_load()
        self.assertEqual(self.texts('#energia [data-a="en-cada"]'), ["Nunca", "7 dias", "15 dias", "30 dias", "Outro"])
        self.assertEqual(self.texts('#energia [data-a="en-cada"].on'), ["Nunca"])
        self.assertEqual(self.account('#energia [data-k="en_aviso"]'), 0, "sem o A cada, sem o aviso")
        self.click('#energia [data-a="en-cada"][data-v="15"]')
        self.pg.wait_for_selector('#energia [data-k="en_aviso"]')
        self.assertEqual(self.data()["ajustes"]["en_cada"], 15)
        self.assertEqual(self.pg.locator('#energia [data-k="en_aviso"]').get_attribute("aria-checked"), "false", "o aviso começa desligado")
        self.click('#energia [data-k="en_aviso"]')
        self.pg.wait_for_selector('#energia .sub-op .sub-op .who-p, #energia .sub-op .sub-op .note-text')
        self.assertTrue(self.data()["ajustes"]["en_aviso"])
        self.assertEqual(self.account('#energia [data-a="aviso-testar"][data-v="energia"]'), 1, "o Testar manda o aviso da luz")
        self.click('#energia [data-a="en-cada"][data-v="0"]')
        self.pg.wait_for_function("!document.querySelector('#energia [data-k=\"en_aviso\"]')")
        self.assertEqual(self.data()["ajustes"]["en_cada"], 0)
        self.open_(base(bancos=BANKS, ajustes={"ia": False}), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.pg.wait_for_selector("#energia #en-preco")
        self.assertEqual(self.account("#energia .energy-every"), 0, "sem a IA, a busca não existe")

    def test_1_164_procurar_os_beneficios_sozinho(self):
        """Em Opções › Benefícios, o Procurar sozinho (de início, desligado); ligado, o Horário, o A cada (7, 15 ou 30 dias) e Quem recebe, num
        quadro recuado; sem a IA, o cartão some."""
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "config", "maisAba": "opcoes"})
        self.pg.wait_for_selector("#op-ben")
        key = self.pg.locator('#op-ben [data-k="ben_auto"]')
        self.assertEqual(key.get_attribute("aria-checked"), "false", "de início, desligado")
        self.assertEqual(self.account("#op-ben [data-ben-hora]"), 0)
        self.click('#op-ben [data-k="ben_auto"]')
        self.pg.wait_for_selector("#op-ben [data-ben-hora]")
        self.assertTrue(self.data()["ajustes"]["ben_auto"])
        self.assertEqual(self.texts('#op-ben [data-a="ben-dias"]'), ["7 dias", "15 dias", "30 dias", "Outro"])
        self.assertEqual(self.texts('#op-ben [data-a="ben-dias"].on'), ["30 dias"])
        self.click('#op-ben [data-a="ben-dias"][data-v="7"]')
        self.pg.wait_for_function("() => document.querySelector('#op-ben [data-a=\"ben-dias\"][data-v=\"7\"]').classList.contains('on')")
        self.assertEqual(self.data()["ajustes"]["ben_dias"], 7)
        self.pg.select_option("#op-ben [data-ben-hora]", "21:30")
        self.pg.locator("#op-ben [data-ben-hora]").dispatch_event("change")
        self.pg.wait_for_function("() => true")
        self.wait()
        self.assertEqual(self.data()["ajustes"]["ben_hora"], "21:30")
        self.assertEqual(self.account('#op-ben [data-a="aviso-testar"][data-v="beneficios"]'), 1, "o Testar manda o aviso dos benefícios")
        self.open_(base(bancos=BANKS, ajustes={"ia": False}), ui={"tab": "mais", "maisTela": "config", "maisAba": "opcoes"})
        self.pg.wait_for_selector("#op-caixa, #op-invest, #perda-bens")
        self.assertEqual(self.account("#op-ben"), 0, "sem a IA, o Procurar sozinho não existe")

    def test_1_201_avisar_da_conta_que_vence(self):
        """Em Opções › Fluxo de caixa, o Avisar no celular (de início, desligado): o Horário e os dias antes em botões, com o Outro, e Quem recebe,
        num quadro recuado."""
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "config", "maisAba": "opcoes"})
        self.pg.wait_for_selector("#op-caixa")
        aj = lambda *ks: [self.data()["ajustes"][k] for k in ks]  # noqa: E731
        on = lambda action: self.texts(f'#op-caixa [data-a="{action}"].on')  # noqa: E731
        self.assertEqual(self.pg.locator('#op-caixa [data-k="conta_aviso"]').get_attribute("aria-checked"), "false", "de início, desligado")
        self.assertEqual(self.account('#op-caixa [data-a="aviso-hora"], #op-caixa [data-a="aviso-pessoa"]'), 0)
        self.click('#op-caixa [data-k="conta_aviso"]')
        self.pg.wait_for_selector('#op-caixa .who-p.on')
        self.assertEqual(aj("conta_aviso", "conta_aviso_para", "conta_aviso_hora", "conta_aviso_dias"), [True, ["person.ana"], "09:00", 1], "começa com quem está usando")
        self.assertEqual(self.texts('#op-caixa .sub-box .lbl, #op-caixa .sub-box .form-field > label'), ["Horário", "Quantos dias antes", "Quem recebe"])
        # o horário
        self.assertEqual(self.texts('#op-caixa [data-a="aviso-hora"]'), ["08:00", "09:00", "12:00", "18:00", "Outro"])
        self.assertEqual((on("aviso-hora"), self.account('#op-caixa select[data-aviso-hora]')), (["09:00"], 0))
        self.click('#op-caixa [data-a="aviso-hora"][data-v="18:00"]')
        self.assertEqual((on("aviso-hora"), aj("conta_aviso_hora")), (["18:00"], ["18:00"]))
        self.click('#op-caixa [data-a="aviso-hora"]:last-child')
        self.assertEqual((on("aviso-hora"), aj("conta_aviso_hora"), self.pg.locator('#op-caixa select[data-aviso-hora]').input_value()), (["Outro"], ["20:00"], "20:00"))
        self.pg.select_option('#op-caixa select[data-aviso-hora]', "06:30")
        self.wait()
        self.assertEqual((on("aviso-hora"), aj("conta_aviso_hora")), (["Outro"], ["06:30"]))
        self.click('#op-caixa [data-a="aviso-hora"].on')
        self.assertEqual(aj("conta_aviso_hora"), ["06:30"], "tocar no Outro de novo não muda o horário")
        self.js("(T.S.d.ajustes.conta_aviso_hora = '07:15', T.render(), true)")
        self.assertEqual((on("aviso-hora"), self.pg.locator('#op-caixa select[data-aviso-hora]').input_value()), (["Outro"], "07:15"), "o que veio do CorrerIA entra na caixa")
        self.click('#op-caixa [data-a="aviso-hora"][data-v="08:00"]')
        self.assertEqual((aj("conta_aviso_hora"), self.account('#op-caixa select[data-aviso-hora]')), (["08:00"], 0))
        # quantos dias antes
        self.assertEqual((self.texts('#op-caixa [data-a="conta-dias"]'), on("conta-dias")), (["No dia", "1 dia", "2 dias", "3 dias", "5 dias", "Outro"], ["1 dia"]))
        self.click('#op-caixa [data-a="conta-dias"][data-v="0"]')
        self.assertEqual((on("conta-dias"), aj("conta_aviso_dias")), (["No dia"], [0]))
        self.wait_for_notice("No dia")
        self.click('#op-caixa [data-a="conta-dias"]:last-child')
        field = self.pg.locator('#op-caixa [data-outro-dias]')
        self.assertEqual((on("conta-dias"), field.input_value(), field.get_attribute("aria-label"), self.text('#op-caixa .other-n')), (["Outro"], "10", "Quantos dias antes", "dias antes"))
        for v, stays, notice in (("31", 10, "Use de 1 a 30 dias."), ("0", 10, "Use de 1 a 30 dias."), ("7", 7, "7 dias antes"), ("1", 1, "1 dia antes")):
            with self.subTest(dias=v):
                field.fill(v)
                field.dispatch_event("change")
                self.wait_for_notice(notice)
                self.assertEqual(aj("conta_aviso_dias"), [stays])
        self.assertEqual((on("conta-dias"), self.account('#op-caixa [data-outro-dias]')), (["1 dia"], 0), "o número de um dos botões marca o botão")
        # quem recebe e o Testar
        self.click('#op-caixa [data-a="aviso-pessoa"][data-v="person.beto"]')
        self.assertEqual(aj("conta_aviso_para", "inv_aviso_para"), [["person.ana", "person.beto"], []])
        self.assertEqual(self.account('#op-caixa [data-a="aviso-testar"][data-v="contas"]:not([disabled])'), 1)
        self.click('#op-caixa [data-k="conta_aviso"]')
        self.assertEqual((aj("conta_aviso"), self.account('#op-caixa .sub-op')), ([False], 0))

    def test_1_201_avisar_do_investimento_que_vence(self):
        """Em Opções › Investimentos, a chave, com o horário, quantos dias antes e o Quem recebe."""
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "config", "maisAba": "opcoes"})
        self.pg.wait_for_selector("#op-invest")
        self.assertIn("Os investimentos que vencem: uns dias antes e no dia.", self.text("#op-invest"))
        self.assertEqual(self.account('#op-invest .sub-op'), 0, "de início, desligado")
        self.click('#op-invest [data-k="inv_aviso"]')
        self.pg.wait_for_selector('#op-invest .who-p.on')
        self.assertEqual([self.data()["ajustes"][k] for k in ("inv_aviso", "inv_aviso_para", "conta_aviso", "conta_aviso_para")], [True, ["person.ana"], False, []])
        self.assertEqual(self.texts('#op-invest .sub-box .form-field > label, #op-invest .sub-box .lbl'), ["Horário", "Quantos dias antes", "Quem recebe"])
        self.click('#op-invest [data-a="aviso-pessoa"][data-v="person.ana"]')
        self.assertEqual(self.data()["ajustes"]["inv_aviso_para"], [])
        self.assertEqual(self.account('#op-invest [data-a="aviso-testar"][data-v="investimentos"]'), 1)

    def test_1_101_conta_de_luz_pelo_consumo(self):
        """O cartão Conta de luz: o fixo, o medidor, o preço do kWh (pela IA ou escrito) e o percentual a mais; ligado, mostra os dois, o que já deu
        até hoje e a projeção do mês."""
        recurring = {"id": "r-luz", "tipo": "despesa", "descricao": "Conta de luz", "valor": 200, "dia": 10, "inicio": "2026-01"}
        self.open_(base(bancos=BANKS, recorrencias=[recurring]), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.pg.wait_for_selector("#energia #energy-fixed")
        self.did_load()
        self.assertEqual(self.text("#energia h2"), "Conta de luz")
        self.assertEqual(self.pg.locator("#energia [data-a='en-ligar']").get_attribute("aria-checked"), "false")
        self.click('#energia [data-a="en-ligar"]')
        self.pg.wait_for_function("document.body.innerText.includes('Antes de ligar, escolha o fixo')")
        self.pg.select_option("#energy-fixed", "r-luz")
        self.pg.wait_for_function("document.querySelector('#energy-fixed').value === 'r-luz'")
        self.pg.select_option("#energy-sensor", "sensor.energia_da_casa")
        self.pg.wait_for_function("document.querySelector('#energy-sensor').value === 'sensor.energia_da_casa'")
        self.did_store()
        self.assertEqual(self.account("#energy-account"), 0)
        # com a IA, o preço vem da busca (e continua um campo que se pode mudar)
        self.click('#energia [data-a="en-buscar"]')
        self.pg.wait_for_function("document.body.innerText.includes('Diga a cidade')")
        self.pg.fill("#en-onde", "Cidade Exemplo, EX")
        self.click('#energia [data-a="en-buscar"]')
        self.pg.wait_for_function("document.querySelector('#en-preco').value === '0,98'")
        self.assertIn("Distribuidora Exemplo · bandeira verde", self.text("#energy-tariff"))
        self.pg.fill("#en-extra", "20")
        self.pg.dispatch_event("#en-extra", "change")
        self.did_store()  # o campo é guardado 250 ms depois e a tela é redesenhada: só então o toque no Ligar
        self.click('#energia [data-a="en-ligar"]')
        self.pg.wait_for_selector("#energy-account", timeout=15000)
        self.assertEqual(self.pg.locator("#energia [data-a='en-ligar']").get_attribute("aria-checked"), "true")
        labels = self.js("[...document.querySelectorAll('#energy-account span')].map(x => x.textContent.replace(/ \\(dia \\d+\\)/, ''))")
        self.assertEqual(labels, ["Até hoje", "Projeção do mês"], "os dois à vista")
        self.assertEqual(self.text("#energy-current").replace("\xa0", " "), "R$ 141,12")
        self.assertRegex(self.text("#energy-proj").replace("\xa0", " "), r"^R\$ [\d.]+,\d\d$")
        speakers = [self.pg.locator(f"#energy-account > div:nth-child({i})").bounding_box() for i in (1, 2)]
        self.assertEqual(round(speakers[0]["width"]), round(speakers[1]["width"]))
        self.assertEqual(round(self.pg.locator('#energia [data-a="en-atualizar"]').bounding_box()["height"]), 50)
        self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"))
        # desligado, a conta parada sai da tela, e o fixo, o medidor e o preço continuam escolhidos; religado, ela volta
        self.click('#energia [data-a="en-ligar"]')
        self.pg.wait_for_selector("#energy-account", state="detached", timeout=15000)
        self.assertTrue(self.pg.input_value("#energy-fixed") and self.pg.input_value("#energy-sensor") and self.pg.input_value("#en-preco"))
        self.click('#energia [data-a="en-ligar"]')
        self.pg.wait_for_selector("#energy-account", timeout=15000)
        # sem a IA: sem a busca, o campo livre
        self.open_(base(bancos=BANKS, recorrencias=[recurring], ajustes={"ia": False}), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.pg.wait_for_selector("#energia #en-preco")
        self.assertEqual((self.account('#energia [data-a="en-buscar"]'), self.account("#en-onde")), (0, 0))
        self.pg.fill("#en-preco", "1,05")
        self.pg.dispatch_event("#en-preco", "change")
        self.did_store()
        self.assertEqual(self.pg.evaluate("document.querySelector('#toast').textContent"), "Guardado")

    def test_1_133_1_fixo_criado_depois_aparece_na_conta_de_luz(self):
        """O Fixo (a conta de luz) lista os fixos de agora: um fixo criado com as Configurações já abertas aparece, pelo nome; uma receita e um que
        acabou, não."""
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.pg.wait_for_selector("#energia #energy-fixed")
        self.did_load()
        self.assertEqual(self.js("[...document.querySelectorAll('#energy-fixed option')].map(o => o.textContent)"), ["Escolha"])
        new_ones = [{"id": "r-luz", "tipo": "despesa", "descricao": "Luz Exemplo", "valor": 0.01, "dia": 10, "inicio": "2026-01"},
                 {"id": "r-agua", "tipo": "despesa", "descricao": "Água", "valor": 80, "dia": 5, "inicio": "2026-01"},
                 {"id": "r-sal", "tipo": "receita", "descricao": "Salário", "valor": 5000, "dia": 5, "inicio": "2026-01"},
                 {"id": "r-velho", "tipo": "despesa", "descricao": "Aluguel antigo", "valor": 900, "dia": 1, "inicio": "2000-01", "fim": "2001-01"}]
        self.js("T.persist(d => { d.recorrencias.push(...a); })", new_ones)
        self.wait()
        self.assertEqual(self.js("[...document.querySelectorAll('#energy-fixed option')].map(o => o.textContent)"), ["Escolha", "Água", "Luz Exemplo"])
        self.pg.select_option("#energy-fixed", "r-luz")
        # o campo é guardado 250 ms depois e a tela redesenhada: espera aqui, para não cair no meio do teste seguinte
        self.pg.wait_for_function("window.GERENCIA_TESTE.S.energia && window.GERENCIA_TESTE.S.energia.fixo === 'r-luz'")
        self.did_store()
        self.assertEqual(self.pg.locator("#energy-fixed").input_value(), "r-luz")

    def test_1_99_cotacoes_da_b3(self):
        """O cartão Cotações da B3: a chave da brapi (só o fim volta), o Atualizar agora e o Tirar a chave; vale sem a IA."""
        role = dict(INV_CDB, id="p1", tipo="acoes", ticker="BOLA3", qtd=10)
        self.open_(base(bancos=BANKS, investimentos=[INV_CDB, role], ajustes={"ia": False}), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.pg.wait_for_selector("#cotacoes #brapi-token")
        self.did_load()
        self.assertEqual(self.text("#cotacoes h2"), "Cotações da B3")
        self.assertEqual(self.pg.get_attribute("#cotacoes .panel-intro a", "href"), "https://brapi.dev")
        self.click('#cotacoes [data-a="cot-salvar"]')
        # o aviso some em 3,2 s: com a máquina ocupada, o texto do aviso (que fica até o próximo) é o que vale
        self.pg.wait_for_function("(document.querySelector('#toast') || {}).textContent?.includes('Cole a chave da brapi')")
        self.pg.fill("#brapi-token", "chave-de-teste-abcd")
        self.js("(T.render(), true)")  # Outro cartão que termina de carregar redesenha a tela; a chave colada fica
        self.assertEqual(self.pg.locator("#brapi-token").input_value(), "chave-de-teste-abcd")
        self.click('#cotacoes [data-a="cot-salvar"]')
        self.pg.wait_for_selector("#quotes-status")
        self.assertEqual(self.text("#quotes-status"), "Chave ••••abcd · 1 investimento com código · toque em Atualizar agora")
        self.assertNotIn("chave-de-teste", self.pg.inner_text("#cotacoes"))
        speakers = [self.pg.locator(f'#cotacoes [data-a="{a}"]').bounding_box() for a in ("cot-atualizar", "cot-apagar")]
        self.assertEqual((round(speakers[0]["height"]), round(speakers[0]["width"])), (round(speakers[1]["height"]), round(speakers[1]["width"])))
        self.click('#cotacoes [data-a="cot-atualizar"]')
        self.pg.wait_for_function("document.querySelector('#quotes-status').textContent.includes('atualizado em')")
        self.click('#cotacoes [data-a="cot-apagar"]')
        self.pg.wait_for_selector("#cotacoes #brapi-token")
        self.did_load()
        self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"))

    def test_senhas_dos_pdfs_comeca_vazio_e_some_sem_ia(self):
        self.open_int()
        self.pg.wait_for_selector("#senhas-pdf .note-text")
        self.assertEqual(self.text("#senhas-pdf h2"), "Senhas dos PDFs")
        self.assertEqual(self.text("#senhas-pdf .note-text"), "Nenhuma senha cadastrada.")
        self.assertEqual(self.account('#senhas-pdf [data-a="senha-nova"]'), 1)
        self.open_(base(bancos=BANKS, ajustes={"ia": False}), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.assertEqual(self.account("#senhas-pdf"), 0, "sem a IA, as senhas não servem para nada")

    def test_1_127_1_a_senha_fecha_e_o_nome_nao(self):
        self.open_int()
        self.open_password()
        self.assertEqual(self.account('.page-sheet .form-field:has(#password-form-name).fold-c'), 0, "o nome do que se cria não fecha")
        self.fill_in("#password-form-value", "12345")
        self.click('.page-sheet .form-field:has(#password-form-value) > label')
        self.assertEqual(self.account('.page-sheet .form-field:has(#password-form-value).shut'), 1)
        self.assertEqual(self.text('.page-sheet .form-field:has(#password-form-value) > label .fl-val'), "· ••••", "a senha nunca aparece")
        # Com um campo só, o botão aparece
        self.assertEqual(self.js("[...document.querySelectorAll('.page-sheet .fold-all-button')].filter(b => b.offsetParent).map(b => b.getAttribute('aria-label') || b.textContent.trim())"),
                         ["Abrir tudo"], "um campo só, fechado: o Abrir tudo")
        self.click('.page-sheet .form-field:has(#password-form-value) > label')  # aberto de novo (o aparelho lembra, e os outros testes escrevem nele)
        self.assertEqual(self.account('.page-sheet .form-field:has(#password-form-value).shut'), 0)

    def test_cadastrar_senha_mostra_so_o_fim(self):
        self.open_int()
        self.open_password()
        self.assertEqual(self.sheet(), "Nova senha")
        self.pg.wait_for_function("document.activeElement && document.activeElement.id === 'password-form-name'")
        self.fill_in("#password-form-name", "CPF da Ana")
        self.fill_in("#password-form-value", "12345")
        self.click('#sheets [data-a="senha-salvar"]:not([data-mais])')
        self.dialog_closed()
        self.assertEqual(self.wait_for_notice("Senha guardada"), "Senha guardada")
        self.assertEqual(self.passwords(), [["CPF da Ana", "••••45"]])
        self.assertNotIn("12345", self.js("document.body.innerHTML"), "a senha nunca vai para a tela")
        self.new_password("Beto", "987")
        self.assertEqual(self.passwords(), [["CPF da Ana", "••••45"], ["Beto", "••••"]], "curta: nada à mostra")
        self.assertEqual(self.clipped("#senhas-pdf .password-l b"), [])

    def test_1_163_adicionar_e_abrir_outro_na_nova_senha(self):
        """A Nova senha guarda e fica aberta, limpa, sem entrada nova no histórico; o Adicionar verde depois fecha."""
        self.open_int()
        self.open_password()
        self.assertEqual(self.texts('#sheets .dialog-footer .btn'), ["Adicionar e abrir outro", "Adicionar"])
        h = self.js("history.length")
        self.fill_in("#password-form-name", "CPF da Ana")
        self.fill_in("#password-form-value", "12345")
        self.click('#sheets [data-a="senha-salvar"][data-mais]')
        self.assertEqual(self.wait_for_notice("Adicionado. Pode adicionar o próximo."), "Adicionado. Pode adicionar o próximo.")
        self.assertEqual((self.sheet(), self.pg.input_value("#password-form-name"), self.pg.input_value("#password-form-value"), self.js("history.length")),
                         ("Nova senha", "", "", h), "a janela fica, limpa, sem entrada a mais")
        self.assertEqual(self.passwords(), [["CPF da Ana", "••••45"]])
        self.fill_in("#password-form-name", "Beto")
        self.fill_in("#password-form-value", "98765")
        self.click('#sheets [data-a="senha-salvar"]:not([data-mais])')
        self.dialog_closed()
        self.assertEqual(self.passwords(), [["CPF da Ana", "••••45"], ["Beto", "••••65"]])

    def test_sem_senha_nao_salva_e_o_aviso_sai_ao_digitar(self):
        self.open_int()
        self.open_password()
        self.fill_in("#password-form-name", "CPF da Ana")
        self.click('#sheets [data-a="senha-salvar"]:not([data-mais])')
        self.assertEqual(self.text("#sheets .msg-error"), "Digite a senha.")
        self.assertEqual(self.sheet(), "Nova senha", "continua aberta")
        self.assertEqual(self.pg.input_value("#password-form-name"), "CPF da Ana", "o nome não se perde")
        self.type_in("#password-form-value", "1")
        self.assertEqual(self.account("#sheets .msg-error"), 0, "ao digitar, o aviso sai")
        self.assertEqual(self.js("document.activeElement.id"), "password-form-value", "sem perder o cursor")
        self.assertEqual(self.passwords(), [])

    def test_erro_do_servidor_aparece_na_janela(self):
        self.open_int()
        self.replace_api("passwordNew", "async () => { throw new Error('Já são 20 senhas. Apague uma antes.'); }")
        self.open_password()
        self.fill_in("#password-form-value", "12345")
        self.click('#sheets [data-a="senha-salvar"]:not([data-mais])')
        self.pg.wait_for_selector("#sheets .msg-error")
        self.assertEqual(self.text("#sheets .msg-error"), "Já são 20 senhas. Apague uma antes.")

    def test_apagar_senha(self):
        self.open_int()
        self.new_password("CPF da Ana", "12345")
        self.new_password("Beto", "98765")
        self.click('#senhas-pdf [data-a="senha-apagar"]', 1)
        self.wait_for_notice("Senha apagada")
        self.assertEqual(self.passwords(), [["CPF da Ana", "••••45"]])
        self.assertEqual(self.js("document.querySelector('#senhas-pdf [data-a=\"senha-apagar\"]').getAttribute('aria-label')"), "Apagar a senha CPF da Ana")

    def test_voltar_do_celular_fecha_a_nova_senha_e_fica_nas_integracoes(self):
        self.open_int()
        self.open_password()
        self.fill_in("#password-form-value", "12345")
        self.go_back()
        # Mudou, o Voltar pergunta antes, e a janela fica
        self.assertEqual(self.js("document.querySelectorAll('.leave-backdrop').length"), 1, "Salvar as mudanças?")
        self.assertEqual(self.levels_list(), 1, "a janela continua aberta")
        # O Voltar de novo, com a pergunta aberta, fecha a janela sem salvar
        self.go_back()
        self.assertEqual((self.js("document.querySelectorAll('.leave-backdrop').length"), self.levels_list()), (0, 0), "o Voltar de novo fecha a janela")
        # o X com mudança também pergunta; o Descartar fecha sem salvar
        self.open_password()
        self.fill_in("#password-form-value", "12345")
        self.click('.dialog-header [data-a="fechar"]')
        self.click('[data-a="sair-descartar"]')
        self.assertEqual(self.levels_list(), 0, "Descartar fecha a janela")
        self.assertEqual((self.js("T.S.ui.maisTela"), self.js("T.S.ui.maisAba")), ("config", "integracoes"), "continua nas Integrações")
        self.assertEqual(self.passwords(), [], "sem salvar")

    def test_salvar_as_mudancas_tocar_fora_continua_e_salvar_salva(self):
        """O PADROES.md, «Mudanças sem salvar»: tocar fora da pergunta continua editando; tocar na caixa da pergunta não
        faz nada; o Salvar dela toca no Salvar da janela."""
        self.open_int()
        self.open_password()
        self.fill_in("#password-form-value", "12345")
        self.click('.dialog-header [data-a="fechar"]')
        self.pg.locator(".leave-box h3, .leave-box").first.click(position={"x": 5, "y": 5})
        self.wait()
        self.assertEqual(self.account(".leave-backdrop"), 1, "um toque dentro da caixa não fecha a pergunta")
        self.pg.mouse.click(5, 5)  # fora da pergunta
        self.wait()
        self.assertEqual((self.account(".leave-backdrop"), self.levels_list()), (0, 1), "continua editando, com a janela aberta")
        self.assertEqual(self.pg.input_value("#password-form-value"), "12345")
        self.click('.dialog-header [data-a="fechar"]')
        self.click('[data-a="sair-salvar"]')
        self.pg.wait_for_function("document.querySelectorAll('#senhas-pdf .password-l').length === 1")
        self.assertEqual(self.levels_list(), 0)

    # ---- CorrerIA (WhatsApp, Claude e Gemini leem e gravam pelas ferramentas)
    def test_correria_comeca_desligado_e_mostra_o_ultimo_uso(self):
        self.open_int()
        self.assertEqual(self.text("#correria h2"), "CorrerIA")
        self.assertIn("Veja e mude as finanças pela Conversa do CorrerIA, pelo WhatsApp ou por outra IA.", self.text("#correria"))
        self.assertEqual(self.account("#correria .panel-intro"), 0, "sem o texto de cima (T7)")
        self.assertEqual(self.account("#correria .status"), 0)
        self.click('#correria [data-a="ajuste"][data-k="correria"]')
        self.assertTrue(self.data()["ajustes"]["correria"])
        self.assertNotRegex(self.text("#correria"), "Ligad|Desligad|Claude|Gemini")
        self.assertEqual(self.text("#correria .status"), "Nenhum pedido. Faça um pedido na Conversa do CorrerIA.")
        self.js("(T.S.correriaUltimo = { app: 'CorrerIA', em: new Date(Date.now() - 60000).toISOString() }, T.render(), true)")
        self.assertRegex(self.text("#correria .status"), r"^CorrerIA perguntou hoje às \d\d:\d\d\.$")
        self.assertFalse(self.js("document.querySelector('#correria .status').classList.contains('manual')"))
        self.js("(T.S.correriaUso = { app: 'Claude', nome: 'lancar', em: new Date().toISOString() }, T.render(), true)")
        self.assertRegex(self.text("#correria .status"), r"^Claude usou hoje às \d\d:\d\d\.$", "o mais recente")

    def test_correria_sem_a_ia_continua(self):
        self.open_(base(bancos=BANKS, ajustes={"ia": False, "correria": True}), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.assertEqual(self.account("#correria"), 1, "as ferramentas não precisam da IA daqui")
        self.assertNotIn("Fotos e PDFs", self.text("#correria"), "o que precisa da IA some com ela")

    def test_falar_so_aparece_com_a_ia_ligada(self):
        self.open_(base(bancos=BANKS, investimentos=[INV_CDB]))
        self.addCleanup(lambda: self.js("(T.S.voz = null, true)"))
        self.js("(T.S.voz = { pronta: true, nome: 'Fala de teste', opcoes: [] }, T.render(), true)")
        self.assertGreater(self.account('.header [data-a="falar"]'), 0, "o microfone no alto")
        self.open_(base(bancos=BANKS, investimentos=[INV_CDB], ajustes={"ia": False}))
        self.assertEqual(self.account('[data-a="falar"]'), 0)

    def test_uso_da_ia_com_hoje_7_dias_e_o_mes(self):
        self.js("(T.S.usoSel = null, true)")
        self.open_int()
        self.pg.wait_for_selector("#uso-ia .usage-tile")
        tiles = self.js("[...document.querySelectorAll('#uso-ia .usage-tile')].map(t => [t.querySelector('.uk').textContent, t.querySelector('.v').textContent])")
        self.assertEqual(tiles, [["Hoje", "5"], ["7 dias", "16"], ["Este mês", "38"]])
        self.assertEqual(self.account("#uso-ia .usage-bar"), 7, "uma barra por dia")
        self.assertEqual(self.account("#uso-ia .usage-cap"), 0, "o de hoje já está no quadrinho Hoje")
        self.click("#uso-ia .usage-bar", 3)
        self.assertEqual(self.js("document.querySelector('#uso-ia .usage-cap').textContent"), "Sex, 30/10: 2 pedidos, 1 com erro.", "tocar num dia mostra o dele")
        # a chamada com erro diz o motivo, embaixo dela
        self.assertEqual(self.js("[...document.querySelectorAll('#uso-ia .usage-last li')].map(li => (li.querySelector('.usage-reason') || {}).textContent || '')"),
                         ["", "", "", "", "O Home Assistant recusou o pedido: 429 Too Many Requests: limite de uso atingido"])

    ALL_SENSORS = "[...document.querySelectorAll('#sensores > .sub-op > .sub-box.sensor-list .sensor-row code')].map(c => c.textContent)"

    def test_ligar_os_sensores(self):
        self.open_int()
        self.assertIn("O que o GerencIA acompanha aparece no Home Assistant, para usar em painéis e automações.", self.text("#sensores"))
        self.assertEqual(self.account("#sensores .panel-intro"), 0, "sem o texto de cima (T6)")
        self.assertEqual(self.js(self.ALL_SENSORS), [], "desligados: sem a lista")
        self.click('#sensores [data-a="ajuste"][data-k="sensores"]')
        self.assertTrue(self.data()["ajustes"]["sensores"])
        # Como no ResolvIA, Criar sensores e, num quadro embaixo da chave, cada sensor numa linha com o que mostra
        self.assertIn("Criar sensores", self.text("#sensores"))
        item_list = self.js(self.ALL_SENSORS)
        self.assertEqual(item_list[:3], ["sensor.gerencia_patrimonio", "sensor.gerencia_meu", "sensor.gerencia_terceiros"])
        self.assertIn("binary_sensor.gerencia_conta_vencida", item_list)
        # O fim do mês e a renda comprometida, depois do que saiu no mês
        i = item_list.index("sensor.gerencia_saidas_mes")
        self.assertEqual(item_list[i + 1:i + 3], ["sensor.gerencia_saldo_previsto_mes", "sensor.gerencia_renda_comprometida"])
        rows = self.js("[...document.querySelectorAll('#sensores .sensor-row')].map(r => [r.querySelector('span').textContent, parseFloat(getComputedStyle(r).borderTopWidth)])")
        self.assertTrue(all(t for t, _ in rows) and rows[0][1] == 0 and all(b > 0 for _, b in rows[1:]), rows)

    # (era bug: desligados, a nota do sensor de IA aparecia; ligados, listavam _ia_hoje e _bens mesmo sem a IA e sem o InventarIA)
    def test_sensores_so_falam_dos_que_o_app_cria(self):
        sens = {"corrigir": True, "sensores": True}
        self.open_int()
        self.click('#sensores [data-a="ajuste"][data-k="sensores"]')
        item_list = self.js(self.ALL_SENSORS)
        self.assertIn("sensor.gerencia_fatura_banco_azul_beto", item_list)
        self.assertIn("sensor.gerencia_ia_hoje", item_list)
        self.assertNotIn("sensor.gerencia_bens", item_list, "sem o InventarIA, sem o sensor dos bens")
        self.open_int(base(bancos=BANKS, investimentos=[INV_CDB], ajustes=sens), assets=ASSETS)
        item_list = self.js(self.ALL_SENSORS)
        self.assertTrue({"sensor.gerencia_ia_hoje", "sensor.gerencia_bens"} <= set(item_list), "com o InventarIA, o dos bens")
        self.open_int(base(bancos=BANKS, investimentos=[INV_CDB], ajustes=dict(sens, ia=False)), assets=ASSETS)
        item_list = self.js(self.ALL_SENSORS)
        self.assertTrue({"sensor.gerencia_fatura_banco_azul_ana", "sensor.gerencia_fatura_banco_azul_beto", "sensor.gerencia_bens"} <= set(item_list), "a fatura de cada cartão")
        self.assertNotIn("sensor.gerencia_ia_hoje", item_list, "com a IA desligada, sem o sensor da IA")
        self.assertIn("a fatura do Banco Azul", self.text("#sensores"))

    # O nome do sensor da fatura na tela é o mesmo que o servidor cria (acentos, sem pessoa, nome repetido)
    def test_sensor_da_fatura_igual_ao_do_servidor(self):
        from integrations import shared_data as I
        banks = [{"id": "b1", "nome": "Banco Ômega", "contas": [{"id": "k-1", "pessoa": "Zé", "cartao": True}, {"id": "k-2", "pessoa": "", "cartao": True},
                                                                 {"id": "k-3", "pessoa": "Ana", "cartao": False}]},
                  {"id": "b2", "nome": "Banco Ômega", "contas": [{"id": "conta-B7", "pessoa": "Zé", "cartao": True}]}]
        self.open_int(base(bancos=banks, ajustes={"corrigir": True, "sensores": True}))
        awaited = [e for e in I.bill_sensors({"bancos": banks, "lancamentos": [], "recorrencias": []}) if "_fatura_" in e]
        self.assertEqual(awaited, ["sensor.gerencia_fatura_banco_omega_ze", "sensor.gerencia_fatura_banco_omega", "sensor.gerencia_fatura_banco_omega_ze_tab7"])
        self.assertEqual([e for e in self.js(self.ALL_SENSORS) if "_fatura_" in e], awaited)

    # (era bug: o quadro mandava para Mais › Invest, que não tinha as categorias do InventarIA)
    def test_bens_sem_item_com_valor_nao_manda_para_mais_invest(self):
        empty = {"ok": True, "hoje": 0, "registrado": 0, "perde_ano": 0, "n": 0, "categorias": [], "comodos": []}
        self.open_int(assets=empty)
        t = self.text("#bens")
        self.assertIn("R$ 0 em 0 itens do InventarIA no patrimônio.", t)
        self.assertNotIn("perde ou valoriza", t)
        self.go_to_more("config", "opcoes")
        self.assertEqual(self.account("#perda-bens"), 0, "não há o quadro Valor dos bens por ano")
        self.open_int(assets=ASSETS)
        self.assertIn("Quanto cada categoria perde ou valoriza por ano fica em Opções.", self.text("#bens"))
        # O Valor dos bens por ano fica em Configurações › Opções; o Opções do quadro leva até ele
        self.click('#bens [data-ancora="perda-bens"]')
        self.assertEqual(self.account("#perda-bens"), 1)
        self.assertEqual(self.js("T.S.ui.maisAba"), "opcoes")
        self.go_to_more("invest")
        self.assertEqual(self.account("#perda-bens"), 0, "saiu de Mais › Invest")

    def test_contas_no_cronologia_mostra_quando_foi_usada(self):
        self.open_int()
        self.addCleanup(lambda: self.js("(T.S.integracaoUltimo = null, true)"))
        self.assertIn("Nenhum módulo conectou.", self.text("#outros-apps"))
        self.js("(T.S.integracaoUltimo = { app: 'CronologIA', em: '2026-11-02T09:15:00-03:00' }, T.render(), true)")
        self.assertIn("CronologIA usou hoje às 09:15.", self.text("#outros-apps"))

    def test_desligar_o_cronologia_esconde_o_estado_da_ligacao(self):
        self.open_int()
        self.click('#outros-apps [data-a="ajuste"][data-k="integracao"]')
        self.assertFalse(self.data()["ajustes"]["integracao"])
        t = self.text("#outros-apps")
        # O integracao.json serve também o InventarIA: o cartão diz os dois
        self.assertEqual(self.text("#outros-apps h2"), "Integrações com outros módulos")
        self.assertIn("O CronologIA, o InventarIA e o OdisseIA usam os dados daqui.", t)
        self.assertNotIn("Nenhum módulo conectou.", t)

    def test_bens_do_inventaria_ligado_mostra_o_total_e_a_perda_em_mais_invest(self):
        self.open_int(assets=ASSETS)
        self.assertIn("R$ 30.000 em 12 itens do InventarIA no patrimônio.", self.text("#bens"))
        self.assertTrue(self.visible('#bens [data-a="bens-atualizar"]'))
        self.go_to_more("config", "opcoes")
        self.assertEqual(self.js("[...document.querySelectorAll('#perda-bens .assets-tx input')].map(i => [i.dataset.bensTaxa, i.value])"),
                         [["moveis", "10"], ["eletronicos", "20"]], "a perda por ano de cada categoria, da que vale mais para a que vale menos")

    def test_bens_desligado_some_da_carteira_e_da_perda_de_valor(self):
        self.open_int(base(bancos=BANKS, investimentos=[INV_CDB], ajustes={"bens": False}), assets=ASSETS)
        self.assertIn("Os itens do InventarIA entram no patrimônio, ao lado dos investimentos.", self.text("#bens"))
        self.assertEqual(self.account('#bens [data-a="bens-atualizar"]'), 0)
        self.go_to_more("config", "opcoes")
        self.assertEqual(self.account("#perda-bens"), 0, "sem bens, sem a tabela de perda de valor")
        self.go_to("investimentos")
        self.assertEqual(self.account(".invest-ro"), 0, "sem o cartão Bens da casa na Carteira")

    def test_inventaria_fora_do_ar_oferece_tentar_de_novo(self):
        self.open_int(assets={"ok": False, "motivo": "O InventarIA não respondeu."})
        self.assertIn("O InventarIA não respondeu.", self.text("#bens"))
        self.assertEqual(self.text('#bens [data-a="bens-atualizar"]').strip(), "Tentar de novo")

# ---------------------------------------------------------------------------------------------------------------
class TestAppearanceAndData(MoreScreen):
    def theme_here(self):
        return self.js("localStorage.getItem('gerencia.tema')")

    def test_tema_claro_e_escuro(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "aparencia"})
        self.assertIn("Cada aparelho guarda a sua escolha.", self.text("#tema"))
        self.assertEqual(self.text("#cor .panel-intro"), "Vale para todos os aparelhos.", "1.82.0: os mesmos textos dos outros apps")
        self.click('[data-a="tema"][data-v="claro"]')
        self.assertEqual((self.js("document.documentElement.dataset.theme"), self.theme_here()), ("light", '"claro"'))
        self.assertEqual(self.js("document.querySelector('[data-a=\"tema\"][data-v=\"claro\"]').getAttribute('aria-checked')"), "true")
        self.click('[data-a="tema"][data-v="escuro"]')
        self.assertEqual((self.js("document.documentElement.dataset.theme"), self.theme_here()), ("dark", '"escuro"'))
        self.assertEqual(self.data()["ajustes"]["tema"], "auto", "o tema é deste aparelho: a casa não muda")

    def test_tema_de_antes_vale_ate_escolher_aqui(self):
        """Quem tinha escolhido o tema antes (gravado nos dados) continua com ele até escolher neste aparelho."""
        self.open_(base(ajustes={"tema": "claro"}), ui={"tab": "mais", "maisTela": "config", "maisAba": "aparencia"})
        self.assertEqual(self.js("document.documentElement.dataset.theme"), "light")
        self.assertEqual(self.js("document.querySelector('[data-a=\"tema\"][data-v=\"claro\"]').getAttribute('aria-checked')"), "true")
        self.js("(localStorage.setItem('gerencia.tema', '\"escuro\"'), T.applyTheme(), true)")
        self.assertEqual(self.js("document.documentElement.dataset.theme"), "dark", "o deste aparelho vale mais")
        self.js("(localStorage.setItem('gerencia.tema', '\"lixo\"'), T.applyTheme(), true)")
        self.assertEqual(self.js("document.documentElement.dataset.theme"), "light", "um valor estranho fica de fora")

    def test_tema_automatico_segue_o_sistema(self):
        self.open_(base(ajustes={"tema": "escuro"}), ui={"tab": "mais", "maisTela": "config", "maisAba": "aparencia"})
        self.addCleanup(lambda: self.pg.emulate_media(color_scheme="null"))
        background = lambda: self.js("getComputedStyle(document.body).backgroundColor")
        self.pg.emulate_media(color_scheme="light")
        fixed_dark = background()
        self.click('[data-a="tema"][data-v="auto"]')
        self.assertEqual(self.theme_here(), '"auto"')
        light = background()
        self.pg.emulate_media(color_scheme="dark")
        self.wait()
        dark_tone = background()
        self.assertNotEqual(light, dark_tone, "o fundo muda com o tema do sistema")
        self.assertEqual(dark_tone, fixed_dark, "no escuro do sistema, igual ao tema Escuro")

    # ---- Cor do app e Cor do dia (o relógio parado em 02/11/2026: a cor do dia é o Laranja)
    def accent_mark(self):
        return self.js("document.documentElement.style.getPropertyValue('--accent')")

    def is_marked(self):
        """As etiquetas de cor marcadas (o nome)."""
        return self.js("[...document.querySelectorAll('#cor .tsw[aria-checked=\"true\"]')].map(b => b.textContent.trim())")

    def day_color_key(self):
        return self.js("document.querySelector('#cor [data-a=\"ajuste\"][data-k=\"cor_dia\"]').getAttribute('aria-checked')")

    def test_cor_do_dia_ligada_por_padrao(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "aparencia"})
        self.assertEqual(self.row("#cor .line-sw", "Cor do dia"), "Cor do dia Muda a cor do módulo todo dia.")
        self.assertEqual(self.day_color_key(), "true")
        self.assertEqual(self.accent_mark(), "#FFA23E", "02/11/2026: Laranja, no app todo")
        self.assertEqual(self.is_marked(), ["Laranja"], "a cor do dia é a marcada")

    def test_quem_ja_tinha_escolhido_uma_cor_tambem_fica_com_a_do_dia(self):
        self.open_(base(ajustes={"cor": "#8BD45F"}), ui={"tab": "mais", "maisTela": "config", "maisAba": "aparencia"})
        self.assertEqual((self.day_color_key(), self.accent_mark(), self.is_marked()), ("true", "#FFA23E", ["Laranja"]))

    def test_cor_do_dia_muda_todo_dia_pela_paleta(self):
        self.open_(base())
        days = {"2026-11-02": "#FFA23E", "2026-11-03": "#F2C14E", "2026-11-10": "#FF77A9", "2026-11-11": "#FF5A4F"}
        self.assertEqual({d: self.js("T.hexOfDay(T.pData(a))", d) for d in days}, days, "Laranja, Ouro; Rosa e de volta ao Vermelho")
        self.assertNotIn("grafite", self.js("T.DAY_COLORS"), "sem as neutras")

    def test_cor_do_app(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "aparencia"})
        self.click('[data-a="cor"][data-v="#8BD45F"]')
        self.assertEqual((self.data()["ajustes"]["cor"], self.data()["ajustes"]["cor_dia"]), ("#8BD45F", False), "escolher uma cor desliga a Cor do dia")
        self.assertEqual(self.accent_mark(), "#8BD45F", "a cor vale no app todo")
        self.assertEqual(self.is_marked(), ["Verde"])
        self.assertEqual(self.day_color_key(), "false")

    def test_escolher_a_propria_cor_do_dia_tambem_desliga(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "aparencia"})
        self.click('[data-a="cor"][data-v="#FFA23E"]')
        self.assertEqual((self.data()["ajustes"]["cor"], self.data()["ajustes"]["cor_dia"]), ("#FFA23E", False))
        self.assertEqual((self.day_color_key(), self.accent_mark()), ("false", "#FFA23E"), "fica com ela, mesmo amanhã")

    def test_ligar_a_cor_do_dia_volta_para_ela_e_desligar_volta_para_a_escolhida(self):
        self.open_(base(ajustes={"cor": "#8BD45F", "cor_dia": False}), ui={"tab": "mais", "maisTela": "config", "maisAba": "aparencia"})
        self.assertEqual((self.day_color_key(), self.accent_mark(), self.is_marked()), ("false", "#8BD45F", ["Verde"]))
        self.click('#cor [data-a="ajuste"][data-k="cor_dia"]')
        self.assertIs(self.data()["ajustes"]["cor_dia"], True)
        self.assertEqual((self.day_color_key(), self.accent_mark(), self.is_marked()), ("true", "#FFA23E", ["Laranja"]))
        self.click('#cor [data-a="ajuste"][data-k="cor_dia"]')
        self.assertEqual((self.data()["ajustes"]["cor_dia"], self.data()["ajustes"]["cor"]), (False, "#8BD45F"))
        self.assertEqual((self.accent_mark(), self.is_marked()), ("#8BD45F", ["Verde"]))

    def change_clock(self, when):
        self.pg.clock.set_fixed_time(when)
        self.addCleanup(lambda: self.pg.clock.set_fixed_time("2026-11-02T10:00:00-03:00"))

    def test_a_meia_noite_a_cor_muda_sem_recarregar(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "aparencia"})
        self.change_clock("2026-11-02T23:59:00-03:00")
        self.js("(window.dispatchEvent(new Event('focus')), true)")
        self.wait()
        self.assertEqual(self.accent_mark(), "#FFA23E", "ainda é dia 2")
        self.change_clock("2026-11-03T00:00:30-03:00")
        self.js("(window.dispatchEvent(new Event('focus')), true)")
        self.wait()
        self.assertEqual((self.accent_mark(), self.is_marked()), ("#F2C14E", ["Ouro"]), "dia 3: Ouro, também marcado em Aparência")

    def test_voltar_para_o_app_no_outro_dia_troca_a_cor(self):
        self.open_(base(bancos=BANKS))
        self.change_clock("2026-11-04T08:00:00-03:00")
        self.js("(document.dispatchEvent(new Event('visibilitychange')), true)")
        self.wait()
        self.assertEqual(self.accent_mark(), "#8BD45F", "dia 4: Verde, em qualquer tela")
        self.assertIn('fill="var(--accent)"', self.js("document.querySelector('.app-ic').outerHTML"), "o ícone do app segue a cor")

    def test_com_a_cor_do_dia_desligada_o_dia_nao_muda_a_cor(self):
        self.open_(base(ajustes={"cor": "#8BD45F", "cor_dia": False}))
        self.change_clock("2026-11-03T00:00:30-03:00")
        self.js("(window.dispatchEvent(new Event('focus')), true)")
        self.wait()
        self.assertEqual(self.accent_mark(), "#8BD45F")

    def test_criar_backup_avisa_onde_ficou(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.click('[data-a="backup"]')
        self.assertEqual(self.wait_for_notice("Backup"), "Backup salvo em share/gerencia/gerencia-2026-11-02.zip")

    def test_lista_os_backups_da_pasta(self):
        """Criar backup e Ver backups lado a lado; a lista na janela Backups."""
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.assertEqual(self.account("#backup .bk-row"), 0, "sem a lista no cartão")
        speakers = self.js("[...document.querySelectorAll('#backup .bk-actions .btn')].map(b => { const r = b.getBoundingClientRect(); return [b.textContent.trim(), Math.round(r.top), Math.round(r.width)]; })")
        self.assertEqual(([c[0] for c in speakers], speakers[0][1:]), (["Criar backup", "Ver backups"], speakers[1][1:]), "lado a lado, do mesmo tamanho")
        self.click('[data-a="ver-backups"]')
        self.assertEqual(self.sheet(), "Backups")
        self.pg.wait_for_selector(".bk-row")
        rows = self.js("[...document.querySelectorAll('.bk-row')].map(r => [r.querySelector('b').textContent, r.querySelector('span').textContent])")
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0], ["02/11/2026 às 07:00", "178 KB · gerencia-2026-11-02-2105.zip"], "o mais novo primeiro")

    def test_a_lista_mostra_todos_os_backups(self):
        """Com mais de 10 guardados (a casa escolhe quantos), os outros sumiam da lista, sem dizer."""
        self.replace_api("backups", "async () => ({ disponivel: true, backups: Array.from({ length: 14 }, (_, i) => ({ nome: `gerencia-${i}.zip`, "
                         "quando: `2026-10-${31 - i}T07:00:00-03:00`, tamanho: 1000 })) })")
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.click('[data-a="ver-backups"]')
        self.pg.wait_for_selector(".bk-row")
        self.assertEqual(self.account(".bk-row"), 14)

    def test_restaurar_backup_pede_confirmacao_e_troca_os_dados(self):
        self.replace_api("restoreBackup", "async (nome) => { window.__restaurado = nome; return { bancos: [{ id: 'b-lilas', nome: 'Banco Lilás', cor: '#B79BFF', "
                                           "contas: [] }], investimentos: [], lancamentos: [], recorrencias: [] }; }")
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.click('[data-a="ver-backups"]')
        self.pg.wait_for_selector(".bk-row")
        self.click('[data-a="bk-restaurar"]')
        self.assertEqual(self.sheet(), "Restaurar backup?")
        self.assertIn("gerencia-2026-11-02-2105.zip", self.sheet_text())
        self.assertIsNone(self.js("window.__restaurado || null"), "antes de confirmar, nada muda")
        self.click('.dialog-footer [data-a="confirmar"]')
        self.assertEqual(self.wait_for_notice("Backup"), "Backup restaurado")
        self.assertEqual(self.js("window.__restaurado"), "gerencia-2026-11-02-2105.zip")
        self.assertEqual([b["nome"] for b in self.data()["bancos"]], ["Banco Lilás"])

    def test_versoes_anteriores_lista_e_pede_confirmacao_para_restaurar(self):
        self.open_(base(bancos=BANKS, investimentos=[INV_CDB]), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.click('[data-a="versoes"]')
        self.assertEqual(self.sheet(), "Versões anteriores")
        self.pg.wait_for_selector(".version-row")
        self.assertEqual(self.account(".version-row"), 3, "as 3 mais recentes")
        self.assertIn("1 investimento · R$ 10.000 · automática", self.text(".version-row"))
        self.click('.version-row [data-a="restaurar"]')
        self.assertEqual(self.sheet(), "Restaurar esta versão?")

    def test_apagar_tudo_pede_confirmacao_e_mantem_categorias_e_preferencias(self):
        self.open_(base(bancos=BANKS, investimentos=[INV_CDB], lancamentos=ENTRY_DATA, recorrencias=RECURRINGS, ajustes={"tema": "escuro"}),
                   ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.js("T.persist(d => { d.categorias.push(a); })", {"id": "c-viagens", "nome": "Viagens", "tipo": "despesa", "cor": "#E04B8A"})
        self.wait()
        self.click('[data-a="apagar-tudo"]')
        self.assertEqual(self.sheet(), "Apagar tudo?")
        self.assertIn(f"Saem {len(ENTRY_DATA)} lançamentos, {len(RECURRINGS)} fixos, 1 investimento e 2 bancos. Uma cópia fica em Versões anteriores.", self.sheet_text())
        # O pedido avisa o servidor (zerar), que guarda a cópia de antes na hora
        self.js("(() => { const s = T.api.save; window.__zerar = []; T.api.save = (c) => { window.__zerar.push(c.zerar === true); return s.call(T.api, c); }; })()")
        self.click('.dialog-footer [data-a="confirmar"]')
        d = self.data()
        self.assertEqual((d["bancos"], d["investimentos"], d["lancamentos"], d["recorrencias"]), ([], [], [], []))
        self.assertIn("c-viagens", [c["id"] for c in d["categorias"]], "as categorias continuam")
        self.assertEqual(d["ajustes"]["tema"], "escuro", "as preferências continuam")
        self.assertEqual(self.wait_for_notice("apagado"), "Tudo apagado")
        self.assertEqual(self.js("window.__zerar"), [True])
        self.assertNotIn("_zerar", d)

# ---------------------------------------------------------------------------------------------------------------
class TestTips(MoreScreen):
    def open_tips(self, d, ui=None, subscriptions=True):
        """Abre com estes dados e as dicas que o servidor entregou (o preço do Spotify já conferido na página oficial)."""
        self.open_(d, ui=ui)
        self.js("(T.S.dicas = a, T.render(), true)", TIPS if subscriptions else dict(TIPS, dicas=[], assinaturas=[]))
        self.wait()

    def test_dica_de_plano_anual_aparece_no_inicio_com_a_economia_real(self):
        self.open_tips(base(bancos=BANKS, recorrencias=[SPOTIFY]))
        card = self.row(".card.tips", "Dicas")
        self.assertIsNotNone(card, "o quadro de dicas aparece")
        self.assertIn("Spotify no plano anual R$ 239 por ano em vez de R$ 23,90 por mês, 2 meses grátis.", card)
        real = self.js("T.actualEconomia(23.9, 239)")
        self.assertGreater(real["real"], 10)
        self.assertEqual(self.js("[...document.querySelector('.card.tips .tip-v').childNodes].find(n => n.nodeType === 3 && n.data.trim()).textContent"), brl0(real["real"]),
                         "a economia real: o desconto menos o que o dinheiro renderia")
        self.assertIn(f"Você ganha {brl0(real['desconto'])} de desconto e deixa de ganhar {brl0(real['rende'])} de rendimento", card)
        self.assertIn("Preço conferido em spotify.com em 18/10/2026", card)
        # Mudar para anual e Agora não dividem a linha, do mesmo tamanho
        ws = self.js("[...document.querySelectorAll('.card.tips .tip-actions .btn')].map((b) => Math.round(b.getBoundingClientRect().width))")
        self.assertTrue(len(ws) == 2 and abs(ws[0] - ws[1]) <= 1, ws)

    def test_agora_nao_dispensa_a_dica(self):
        self.open_tips(base(bancos=BANKS, recorrencias=[SPOTIFY]))
        self.click(f'[data-a="dica-fora"][data-v="{SPOTIFY_HINT}"]')
        self.assertEqual(self.data()["ajustes"]["dicas_fora"], [SPOTIFY_HINT])
        self.assertEqual(self.account(".card.tips"), 0)
        self.assertEqual(self.wait_for_notice("Dica"), "Dica dispensada")

    def test_mostrar_dispensadas_traz_a_dica_de_volta(self):
        self.open_tips(base(bancos=BANKS, recorrencias=[SPOTIFY], ajustes={"dicas_fora": [SPOTIFY_HINT]}), ui={"tab": "mais", "maisTela": "invest"})
        self.assertEqual(self.text('[data-a="dicas-voltar"]').strip(), "Mostrar dispensadas (1)")
        self.click('[data-a="dicas-voltar"]')
        self.assertEqual(self.data()["ajustes"]["dicas_fora"], [])
        self.assertEqual(self.wait_for_notice("Dicas"), "Dicas de volta")
        self.go_to("inicio")
        self.assertIn("Spotify no plano anual", self.text(".card.tips"))

    def test_mudar_para_anual_abre_a_janela_com_o_preco_e_a_data(self):
        self.open_tips(base(bancos=BANKS, recorrencias=[SPOTIFY]))
        self.click(f'[data-a="dica-anual"][data-v="{SPOTIFY_HINT}"]')
        self.assertEqual(self.sheet(), "Spotify no plano anual")
        self.assertEqual(self.pg.input_value("#da-value"), "239,00", "o preço da página oficial")
        self.assertEqual(self.pg.input_value("#da-data"), "2026-11-22", "a próxima cobrança, no dia 22")
        self.assertIn("Você economiza", self.text("#da-savings"))

    def test_confirmar_o_anual_para_o_mensal_e_cria_o_fixo_anual(self):
        self.open_tips(base(bancos=BANKS, recorrencias=[SPOTIFY]))
        self.click(f'[data-a="dica-anual"][data-v="{SPOTIFY_HINT}"]')
        self.click('[data-a="da-ok"]')
        self.assertIsNone(self.sheet())
        monthly, yearly = self.data()["recorrencias"]
        self.assertEqual(monthly["fim"], "2026-10", "o mensal para antes de novembro")
        self.assertEqual((yearly["descricao"], yearly["valor"], yearly["freq"], yearly["inicio"], yearly["dia"], yearly["conta"], yearly["cartao"]),
                         ("Spotify", 239, "anual", "2026-11", 22, "k-ana", True))
        self.assertEqual(self.wait_for_notice("anual"), "Pronto: agora é anual")

    def test_dica_de_categoria_acima_da_media(self):
        self.open_tips(base(lancamentos=RESTAURANTS), subscriptions=False)
        card = self.row(".card.tips", "Dicas")
        self.assertIn("Restaurantes acima da média Em outubro foram R$ 900, R$ 450 a mais que a média de julho a setembro.", card)
        self.assertEqual(self.js("[...document.querySelector('.card.tips .tip-v').childNodes].filter(n => n.nodeType === 3).map(n => n.data).join('')"), "+R$ 450")

    def test_ver_categorias_e_agora_nao_da_dica_de_categoria(self):
        self.open_tips(base(lancamentos=RESTAURANTS), subscriptions=False)
        self.click('.card.tips [data-a="dica-cat"]')
        # As Categorias com o período delas; outubro é o Mês passado
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.cxModo, T.S.ui.catPer]"), ["caixa", "categorias", "passado"])
        self.assertIn("Gastos em outubro", self.screen(), "o Caixa por categoria de outubro")
        self.assertEqual(self.texts('#app [data-a="cat-per"].on'), ["Mês passado"])
        self.go_to("inicio")
        self.click('.card.tips [data-a="dica-fora"]')
        self.assertEqual(self.wait_for_notice("Dica"), "Dica dispensada")
        self.assertEqual(self.data()["ajustes"]["dicas_fora"], ["cat:c-restaurantes:2026-10"])
        self.assertEqual(self.account(".card.tips"), 0, "sem outra dica, o cartão some")

    def test_dicas_desligadas_nas_opcoes_somem_do_inicio(self):
        self.open_tips(base(bancos=BANKS, recorrencias=[SPOTIFY], lancamentos=RESTAURANTS, ajustes={"dicas": False}))
        self.assertEqual(self.account(".card.tips"), 0)

    def test_com_a_ia_desligada_a_dica_de_categoria_continua(self):
        self.open_tips(base(lancamentos=RESTAURANTS, ajustes={"ia": False}), ui={"tab": "mais", "maisTela": "invest"}, subscriptions=False)
        self.assertEqual(self.account("#dicas"), 0, "sem a IA, o cartão dos planos anuais some")
        self.go_to("inicio")
        self.assertIn("Restaurantes acima da média", self.text(".card.tips"), "não usa IA")

    # (era bug: com a IA desligada a dica de plano anual continuava no Início)
    def test_com_a_ia_desligada_a_dica_de_plano_anual_some_do_inicio(self):
        self.open_tips(base(bancos=BANKS, recorrencias=[SPOTIFY], ajustes={"ia": False}))
        self.assertNotIn("plano anual", self.screen())

    # (era bug: com a IA desligada, o Início dizia que estava conferindo os preços, que só a IA confere)
    def test_com_a_ia_desligada_o_inicio_nao_diz_que_confere_precos(self):
        verifying = dict(TIPS, dicas=[], assinaturas=[dict(_SUBS, status="conferindo", texto="Conferindo na página oficial…")], conferindo=True)
        for ia, board in ((True, 1), (False, 0)):
            with self.subTest(ia=ia):
                self.open_(base(bancos=BANKS, recorrencias=[SPOTIFY], ajustes={"corrigir": True, "ia": ia}))
                self.js("(T.S.dicas = a, T.render(), true)", verifying)
                self.assertEqual(self.account(".card.tips .tip-confirm"), board)
        self.assertNotIn("Conferindo", self.screen())

# ---------------------------------------------------------------------------------------------------------------
LIGHT = "rgb(250, 250, 250)"  # O fundo do tema do Home Assistant (fora dele, o do tema padrão)

class TestThemedReport(MoreScreen):
    """O relatório de patrimônio (uma página do servidor) abre no tema que o app está usando; no papel, branco."""
    # o fundo claro da página (cinza bem claro, com os cartões brancos, como no relatório do ResolvIA)

    def url(self, theme_name):
        self.open_(base(bancos=BANKS, ajustes={"tema": theme_name}))
        self.js("(T.applyTheme(), true)")
        return self.js("T.relQuery(true)")  # A parte do relatório na tela do app, no tema dele

    def test_app_escuro_abre_o_relatorio_escuro(self):
        self.assertIn("tema=escuro", self.url("escuro"))

    def test_app_claro_abre_o_relatorio_claro(self):
        self.assertIn("tema=claro", self.url("claro"))

    def background(self, theme_name, print_css=False, schema="light", ha=None):
        """A cor de fundo do relatório de verdade (gerado pelo server.py) num Chromium."""
        import os
        from tests.base import import_server
        S = import_server()
        d = S.empty()
        d["investimentos"] = [{"id": "1", "nome": "CDB Azul", "valor": 1000, "indexador": "parado"}]
        file = os.path.join(temp_folder(), "relatorio.html")
        with open(file, "wb") as f:
            f.write(S.generate_report(d, theme_name))
        pg = self.ctx.new_page()
        try:
            if ha is not None:  # aberto dentro do Home Assistant, com este modo escuro
                pg.add_init_script(f"window.parent = {{ document: {{ querySelector: s => s === 'home-assistant' ? {{ hass: {{ themes: {{ darkMode: {str(ha).lower()} }} }} }} : null }} }};")
            media = {"media": "print" if print_css else "screen", "color_scheme": schema}
            pg.emulate_media(**media)
            pg.goto("file://" + file)
            # de novo depois de abrir: o file:// troca o processo da página, e com a medida do app.js (tools/screen_coverage.py)
            # a sessão do Profiler volta para a mídia de sempre e o papel (print) se perdia
            pg.emulate_media(**media)
            return pg.evaluate("getComputedStyle(document.body).backgroundColor")
        finally:
            pg.close()

    def test_relatorio_escuro_e_claro_na_tela(self):
        self.assertEqual(self.background("escuro"), "rgb(17, 17, 17)")
        self.assertEqual(self.background("claro", schema="dark"), LIGHT, "o tema do app vale mais que o do aparelho")

    def test_relatorio_automatico_segue_o_aparelho(self):
        self.assertEqual(self.background(None, schema="dark"), "rgb(17, 17, 17)")
        self.assertEqual(self.background(None, schema="light"), LIGHT)

    def test_relatorio_automatico_dentro_do_home_assistant_segue_o_tema_dele(self):
        self.assertEqual(self.background(None, schema="light", ha=True), "rgb(17, 17, 17)", "HA escuro com o aparelho claro")
        self.assertEqual(self.background(None, schema="dark", ha=False), LIGHT, "HA claro com o aparelho escuro")

    def test_relatorio_no_celular_nao_corta_o_valor(self):
        """390 px com um valor de milhão: o banco vai embaixo do nome e a página não rola para o lado."""
        import os
        from tests.base import import_server
        S = import_server()
        d = S.empty()
        d["bancos"] = [{"id": "b", "nome": "Corretora Norte"}]
        d["investimentos"] = [{"id": "1", "nome": "Tesouro Selic 2029 com nome comprido", "banco": "b", "valor": 1218500, "indexador": "parado", "tipo": "tesouro"}]
        file = os.path.join(temp_folder(), "relatorio.html")
        with open(file, "wb") as f:
            f.write(S.generate_report(d, "escuro"))
        pg = self.ctx.new_page()
        try:
            pg.set_viewport_size({"width": 390, "height": 844})
            pg.goto("file://" + file)
            self.assertFalse(pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"), "nada sai da tela")
            self.assertEqual(pg.inner_text(".invest td small"), "Tesouro · Corretora Norte")
            self.assertFalse(pg.locator(".invest td:nth-child(2)").is_visible(), "a coluna Banco some no celular")
            pg.set_viewport_size({"width": 1100, "height": 800})
            self.assertTrue(pg.locator(".invest td:nth-child(2)").is_visible(), "no computador, a coluna Banco volta")
            self.assertEqual(pg.inner_text(".invest td small"), "Tesouro")
        finally:
            pg.close()

    def test_relatorio_botoes_no_celular(self):
        """390 px: Voltar e Baixar PDF do mesmo tamanho, lado a lado; nada sai da tela. A casa toda, sem o Todos, Meus e De terceiros."""
        import os
        from tests.base import import_server
        S = import_server()
        d = S.empty()
        d["investimentos"] = [{"id": "1", "nome": "CDB Azul", "valor": 1000, "indexador": "parado"},
                              {"id": "2", "nome": "Poupança do Beto", "valor": 1218500, "indexador": "parado", "titular": "terceiros", "terceiro": "Beto"}]
        file = os.path.join(temp_folder(), "relatorio.html")
        www = "file:///" + os.path.join(ROOT, "app", "www", "").replace("\\", "/").lstrip("/")
        with open(file, "wb") as f:  # com a letra do app, como na página do servidor
            f.write(S.generate_report(d, "escuro").replace(b"<head>", b'<head><base href="' + www.encode() + b'">', 1))
        pg = self.ctx.new_page()
        try:
            pg.set_viewport_size({"width": 390, "height": 844})
            pg.goto("file://" + file)
            self.assertFalse(pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"))
            speakers = pg.evaluate("[...document.querySelectorAll('.meter-bar a')].map(a => { const r = a.getBoundingClientRect(); return [a.textContent, Math.round(r.width), Math.round(r.top), Math.round(r.height)] })")
            self.assertEqual([c[0] for c in speakers], ["Voltar", "Baixar PDF"])
            self.assertEqual(speakers[0][1:], speakers[1][1:], "mesmo tamanho e alinhados")
            self.assertEqual(pg.evaluate("[...document.querySelectorAll('.meter-bar a > svg.i, section > h2 .hic > svg.i')].length"), 2 + pg.evaluate("document.querySelectorAll('section > h2').length"), "1.72.0: Voltar, Baixar PDF e cada seção com o ícone")
            self.assertEqual(pg.locator("nav").count(), 0)
            self.assertEqual([h.split("\n")[0] for h in pg.locator("h2").all_inner_texts()], ["Seu dinheiro", "De Beto", "Por banco"])
            self.assertEqual(spaces(pg.inner_text(".overview")), "Patrimônio\nR$ 1.000,00\nDe terceiros\nR$ 1.218.500,00")
            leeway = pg.evaluate("""[...document.querySelectorAll('.overview > div')].map(c => { const r = document.createRange(); r.selectNodeContents(c.querySelector('b'));
              return Math.round(c.getBoundingClientRect().right - r.getBoundingClientRect().right); })""")
            self.assertGreaterEqual(min(leeway), 12, f"o número, mesmo de um milhão, dentro do cartão: {leeway}")
            # o cabeçalho dos relatórios dos apps: o ícone, o app, o título e a linha de baixo, sem nada cortado
            self.assertEqual(pg.inner_text(".header h1"), "Relatório")
            self.assertEqual(pg.inner_text(".header .app"), "GerencIA · finanças")
            self.assertEqual(" ".join(pg.inner_text(".brand-mark").split()), "CorrerIA Code DESENVOLVIMENTO DE SOFTWARES")
            self.assertEqual(pg.evaluate("document.querySelector('main').lastElementChild.className"), "brand-mark", "a marca é a última coisa")
            self.assertNotEqual(pg.evaluate("getComputedStyle(document.querySelector('.brand-mark .bolt')).transform"), "none", "o raio inclinado, como no Sobre")
            self.assertTrue(pg.inner_text(".header p").startswith("2 investimentos · "))
            box = pg.evaluate("(c => { const r = c.getBoundingClientRect(), i = c.querySelector('.ic').getBoundingClientRect(); return [r.left, r.right, i.width] })(document.querySelector('.header'))")
            self.assertEqual(box[2], 52, "o ícone inteiro")
            self.assertLessEqual(box[1], 390 - 16 + 0.5, "o cabeçalho cabe na tela")
        finally:
            pg.close()

    def test_relatorio_escuro_imprime_em_branco(self):
        self.assertEqual(self.background("escuro", print_css=True, schema="dark"), "rgb(255, 255, 255)")

class TestTipOptions(MoreScreen):
    """Mais › Configurações › Opções › Dicas de economia: conferir sozinho no horário e avisar no celular de quem for
    escolhido (as pessoas da casa no Home Assistant), como o aviso de prazos do ResolvIA."""

    PEOPLE_LIST = [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True}, {"id": "person.beto", "nome": "Beto", "celular": False, "eu": False}]

    def replace_api(self, method, js):
        self.js(f"(window.__od_{method} = window.__od_{method} || T.api.{method}, T.api.{method} = {js}, true)")
        self.addCleanup(lambda: self.js(f"(T.api.{method} = window.__od_{method}, T.S.avisoPessoas = undefined, T.S.avisoPedido = null, true)"))

    def open_options(self, settings=None, people_list=None):
        self.replace_api("avisoPessoas", f"async () => ({json.dumps({'pessoas': self.PEOPLE_LIST if people_list is None else people_list})})")
        self.js("(T.S.avisoPessoas = undefined, T.S.avisoPedido = null, true)")
        self.open_(base(bancos=BANKS, ajustes=settings or {}))
        self.go_to_more("config", "opcoes")

    def test_com_a_ia_e_as_dicas(self):
        self.open_options()
        self.assertEqual(self.texts("#op-dicas .line-sw b"), ["Conferir sozinho", "Avisar no celular"])
        self.assertEqual(self.text("#op-dicas .line-sw span"), "O GerencIA confere cada assinatura nova assim que você a põe.")
        self.assertEqual(self.texts("#op-dicas .op-freq button"), ["Toda semana", "A cada 15 dias", "Todo mês", "Outro"])
        self.assertEqual(self.texts("#op-dicas .op-freq button.on"), ["Todo mês"], "começa em todo mês (como antes)")
        self.assertEqual(self.account("#op-dicas .who-p"), 0, "o aviso começa desligado")

    def test_some_sem_a_ia_ou_sem_as_dicas(self):
        for settings in ({"ia": False}, {"dicas": False}):
            with self.subTest(ajustes=settings):
                self.open_options(settings)
                self.assertEqual(self.account("#op-dicas"), 0)

    def test_conferir_sozinho_desligado(self):
        self.open_options()
        self.click('#op-dicas [data-k="dicas_auto"]')
        self.assertIs(self.data()["ajustes"]["dicas_auto"], False)
        self.assertEqual(self.text("#op-dicas .line-sw span"), "O GerencIA confere cada assinatura nova assim que você a põe.")
        self.assertEqual(self.account("#op-dicas .op-freq"), 0)

    def test_de_quanto_em_quanto_tempo(self):
        """Como as escolhas do ResolvIA: toda semana, a cada 15 dias ou todo mês (no lugar do horário, que o app do
        Home Assistant no Android mostrava vazio)."""
        self.open_options()
        self.click('#op-dicas [data-a="dicas-freq"][data-v="quinzena"]')
        self.assertEqual(self.data()["ajustes"]["dicas_freq"], "quinzena")
        self.assertEqual(self.texts("#op-dicas .op-freq button.on"), ["A cada 15 dias"])
        self.assertEqual(self.pg.get_attribute('#op-dicas [data-v="quinzena"]', "aria-checked"), "true")
        self.assertEqual(self.account('#op-dicas input[type="time"]'), 0)
        widths = self.js("[...document.querySelectorAll('#op-dicas .op-freq button')].map(b => [Math.round(b.getBoundingClientRect().width), b.scrollWidth > b.clientWidth])")
        self.assertEqual(len({l for l, _ in widths}), 1, f"os três do mesmo tamanho: {widths}")
        self.assertFalse(any(c for _, c in widths), "nenhum texto cortado")

    def test_avisar_comeca_com_quem_esta_usando(self):
        self.open_options()
        self.click('#op-dicas [data-k="dicas_aviso"]')
        self.pg.wait_for_selector("#op-dicas .who-p.on")
        self.assertIs(self.data()["ajustes"]["dicas_aviso"], True)
        self.assertEqual(self.data()["ajustes"]["dicas_para"], ["person.ana"])
        self.assertEqual(self.texts("#op-dicas .who-p"), ["Ana", "Beto\nsem celular"])
        self.assertEqual(self.texts("#op-dicas .who-p.on"), ["Ana"])
        self.assertEqual(self.texts("#op-dicas .line-sw > div > span")[1], "Avisa quando aparece uma dica nova.")

    def test_quem_recebe(self):
        self.open_options({"dicas_aviso": True, "dicas_para": ["person.ana"]})
        self.pg.wait_for_selector("#op-dicas .who-p")
        self.click('#op-dicas [data-a="aviso-pessoa"][data-v="person.beto"]')
        self.assertEqual(self.data()["ajustes"]["dicas_para"], ["person.ana", "person.beto"])
        self.assertEqual(self.text("#op-dicas .note-text"), "Sem celular para Beto: ligue o celular à pessoa no Home Assistant.")
        self.click('#op-dicas [data-a="aviso-pessoa"][data-v="person.ana"]')
        self.click('#op-dicas [data-a="aviso-pessoa"][data-v="person.beto"]')
        self.assertEqual(self.data()["ajustes"]["dicas_para"], [])
        self.assertEqual(self.pg.locator("#op-dicas .note-text").count(), 0, "ninguém escolhido: sem a frase óbvia")

    def test_testar_no_meu_celular(self):
        self.open_options({"dicas_aviso": True, "dicas_para": ["person.ana"]})
        self.replace_api("testNotice", "async () => ({ enviados: 1 })")
        self.pg.wait_for_selector('#op-dicas [data-a="aviso-testar"]:not([disabled])')
        self.click('#op-dicas [data-a="aviso-testar"]')
        self.assertEqual(self.wait_for_notice("Aviso"), "Aviso enviado para o seu celular.")

    def test_testar_o_aviso_das_faturas(self):
        # O Avisar no celular das Faturas por e-mail também tem o Testar no meu celular
        self.replace_api("testNotice", "async (tipo) => { window._tipo = tipo; return { enviados: 1 }; }")
        self.replace_api("avisoPessoas", f"async () => ({json.dumps({'pessoas': self.PEOPLE_LIST})})")
        self.js("(T.S.avisoPessoas = undefined, T.S.avisoPedido = null, true)")
        self.open_(base(bancos=BANKS, ajustes={"email": True, "email_aviso": True, "email_para": ["person.ana"]}))
        self.go_to_more("config", "opcoes")
        b = '#op-email [data-a="aviso-testar"]'
        self.pg.wait_for_selector(f'{b}:not([disabled])')
        self.assertEqual(self.text(b), "Testar no meu celular")
        self.click(b)
        self.assertEqual(self.wait_for_notice("Aviso"), "Aviso enviado para o seu celular.")
        self.assertEqual(self.js("window._tipo"), "email", "o aviso das faturas, não o das dicas")

    def test_testar_com_erro_do_servidor(self):
        self.open_options({"dicas_aviso": True, "dicas_para": ["person.ana"]})
        self.replace_api("testNotice", "async () => { throw new Error('O aviso não chegou ao celular.') }")
        self.pg.wait_for_selector('#op-dicas [data-a="aviso-testar"]:not([disabled])')
        self.click('#op-dicas [data-a="aviso-testar"]')
        self.assertEqual(self.wait_for_notice("não chegou"), "O aviso não chegou ao celular.")

    def test_testar_inativo_sem_celular(self):
        without = [dict(p, celular=False) for p in self.PEOPLE_LIST]
        self.open_options({"dicas_aviso": True, "dicas_para": ["person.ana"]}, people_list=without)
        self.pg.wait_for_selector("#op-dicas .who-p")
        b = self.pg.locator('#op-dicas [data-a="aviso-testar"]')
        self.assertTrue(b.is_disabled())
        self.assertIsNone(b.get_attribute("title"), "1.171.0: no celular o title não aparece")
        self.assertEqual(self.text("#op-dicas .op-why"), "Nenhum celular ligado a você no Home Assistant.")

    def test_no_site_os_avisos_ligam_em_a_sua_conta(self):
        # No site, nada manda ligar o celular no Home Assistant
        self.js("(window.parent = { correriaSite: { base: 'site', apps: [], pessoa: 'Ana', conta: '#' } }, true)")
        self.addCleanup(lambda: self.js("(window.parent = window, true)"))
        ana, beto = self.PEOPLE_LIST
        my_one = "Nenhum aparelho seu recebe avisos. Na lista de módulos, toque em A sua conta e ligue."
        for people_list, notes_list in (([dict(ana, celular=False), beto], ["Sem celular para Beto: cada um liga os avisos no próprio aparelho, em A sua conta.", my_one]),
                               ([beto], ["Sem celular para Beto: cada um liga os avisos no próprio aparelho, em A sua conta.", my_one]),
                               ([], ["Nenhuma pessoa cadastrada no site.", my_one]), ([ana], [])):
            self.open_options({"dicas_aviso": True, "dicas_para": ["person.beto"]}, people_list=people_list)
            self.pg.wait_for_function("() => { const n = document.querySelector('#op-dicas .note-text'); return !n || !n.textContent.includes('Procurando'); }")
            self.assertEqual(self.texts("#op-dicas .note-text"), notes_list)
            self.js("(T.S.d.ajustes.op_aviso = true, true)")
            self.assertEqual(my_one in self.js("T.opportunityOptions()"), bool(notes_list), "o aviso das oportunidades diz o mesmo")

    def test_fora_do_home_assistant(self):
        self.replace_api("avisoPessoas", "async () => ({ pessoas: null, erro: 'Fora do Home Assistant não dá para avisar no celular.' })")
        self.js("(T.S.avisoPessoas = undefined, T.S.avisoPedido = null, true)")
        self.open_(base(bancos=BANKS, ajustes={"dicas_aviso": True}))
        self.go_to_more("config", "opcoes")
        self.pg.wait_for_function("() => !document.querySelector('#op-dicas .note-text').textContent.includes('Procurando')")
        self.assertEqual(self.text("#op-dicas .note-text"), "Fora do Home Assistant não dá para avisar no celular.")
        self.assertTrue(self.pg.locator('#op-dicas [data-a="aviso-testar"]').is_disabled())

    def test_sem_pessoas_e_pedido_que_falha(self):
        self.open_options({"dicas_aviso": True}, people_list=[])
        self.pg.wait_for_function("() => !document.querySelector('#op-dicas .note-text').textContent.includes('Procurando')")
        self.assertEqual(self.text("#op-dicas .note-text"), "Nenhuma pessoa da casa no Home Assistant.")
        self.replace_api("avisoPessoas", "async () => ({ pessoas: null })")
        self.js("(T.S.avisoPessoas = undefined, T.S.avisoPedido = null, T.render(), true)")
        self.pg.wait_for_function("() => !document.querySelector('#op-dicas .note-text').textContent.includes('Procurando')")
        self.assertEqual(self.text("#op-dicas .note-text"), "Não consegui ver as pessoas da casa.")
        # O pedido que nem chegou diz o que houve, com o Tentar de novo
        self.replace_api("avisoPessoas", "async () => { throw new Error('O GerencIA parou.') }")
        self.js("(T.S.avisoPessoas = undefined, T.S.avisoPedido = null, T.render(), true)")
        self.pg.wait_for_selector('#op-dicas [data-a="falta-de-novo"]')
        self.assertEqual(self.text("#op-dicas .status"), "O GerencIA parou.")

class TestShortcutsToMore(MoreScreen):
    """Os atalhos do Início para um quadro de Mais abrem a tela (e a aba de Configurações) onde ele está."""

    def shortcut(self, anchor):
        self.open_(base(bancos=BANKS), ui={"maisTela": "", "maisAba": "aparencia"})
        # o botão entra e é tocado no mesmo passo (a tela pode se redesenhar no meio e levar o botão embora)
        self.js("(document.querySelector('#app').insertAdjacentHTML('beforeend', `<button id=at data-a=tab data-v=mais data-ancora=${a}>x</button>`), document.getElementById('at').click(), true)", anchor)
        self.wait()
        return self.js("[T.S.ui.maisTela, T.S.ui.maisAba]")

    def test_dicas_abre_mais_invest(self):  # As Dicas de economia foram para o Invest, depois das Oportunidades
        self.assertEqual(self.shortcut("dicas"), ["invest", "aparencia"])
        self.assertTrue(self.visible("#dicas"))

    def test_indices_abre_mais_invest(self):
        self.assertEqual(self.shortcut("indices"), ["invest", "aparencia"])

    def test_ia_abre_configuracoes_nas_integracoes(self):
        self.assertEqual(self.shortcut("ia"), ["config", "integracoes"])
        self.assertTrue(self.visible("#ia"))

    def test_ancora_desconhecida_abre_o_menu(self):
        self.assertEqual(self.shortcut("outra"), ["", "aparencia"])
        self.assertEqual(self.account("#app .menu-row"), 9, "1.157.0: com as Categorias; 1.159.0: com os Gráficos")

class TestMoreMenu(MoreScreen):
    """Mais é um menu (como no InventarIA): uma linha por função, cada uma com a sua tela, e Configurações e Sobre por último.
    Numa tela, "‹ Mais" no alto, o Voltar do celular e arrastar para a direita voltam ao menu; Mais fica marcado embaixo."""

    ROWS = [("Bancos", "Quem tem conta e os cartões."), ("Fixos", "Os gastos e recebimentos de todo mês."),
              ("Categorias", "O nome e a cor de cada categoria."),
              ("Índices e oportunidades", "O CDI e a Selic, onde investir e como economizar."), ("Benefícios", "Salas VIP, créditos e vantagens dos seus planos e cartões."),
              ("Gráficos", "Fluxo de caixa, gastos e patrimônio."), ("Relatório", "Patrimônio, benefícios e oportunidades, em PDF."),
              ("Configurações", "Integrações, dados, aparência e opções."), ("Sobre", "CorrerIA Code, os módulos e o GitHub.")]
    # tela: (título, os quadros que ela tem)
    SCREEN_LIST = {"bancos": ("Bancos", ["bancos"]), "caixa": ("Fixos", ["fixos"]), "categorias": ("Categorias", ["categorias", "categorias-rec"]),
             "invest": ("Índices e oportunidades", ["indices", "oportunidades", "avista", "dicas"]), "beneficios": ("Benefícios", ["beneficios", "ben-cartoes", "metas"]), "config": ("Configurações", ["outros-apps", "bens", "correria", "ia", "memoria-ia", "falar", "uso-ia", "email", "senhas-pdf", "compras", "openfinance", "energia", "salario-hora", "cotacoes", "fundos", "sensores"]),
             "sobre": ("Sobre", ["por-que", "os-apps"])}

    def no_menu(self):
        return self.js("[T.S.ui.tab, T.S.ui.maisTela, document.querySelector('#app .header h1').textContent, !!document.querySelector('#app .menu-list')]") == ["mais", "", "Mais", True]

    def is_marked(self):
        return self.js("[...document.querySelectorAll('#nav [aria-current=\"page\"]')].map(e => e.dataset.v)")

    def test_as_linhas_do_menu_na_ordem_com_configuracoes_e_sobre_por_ultimo(self):
        self.open_(base(bancos=BANKS))
        self.go_to("mais")
        self.assertTrue(self.no_menu())
        rows = self.js("[...document.querySelectorAll('#app .menu-row')].map(r => [r.querySelector('b').textContent, r.querySelector('.mb > span').textContent])")
        self.assertEqual([tuple(x) for x in rows], self.ROWS)
        self.assertEqual(self.js("[...document.querySelectorAll('#app .menu-row')].map(r => r.dataset.v || r.dataset.a)"),
                         ["bancos", "caixa", "categorias", "invest", "beneficios", "graficos", "relatorio", "config", "sobre"])
        self.assertEqual(self.account("#app .menu-row .more-ic svg"), 9, "cada linha com o ícone no quadradinho")
        # Um cartão, com a linha fina entre as linhas e nenhuma no fim
        box = self.js("(() => { const u = getComputedStyle(document.querySelector('#app .menu-list')); const rs = [...document.querySelectorAll('#app .menu-row')].map(r => getComputedStyle(r)); return [u.borderTopWidth, parseFloat(u.borderRadius) > 0, rs[0].borderTopWidth, rs[1].borderTopWidth, rs[rs.length - 1].borderBottomWidth]; })()")
        self.assertEqual(box, ["1px", True, "0px", "1px", "0px"])
        # o balão do Conversar é o redondo dos outros apps, sem os pontinhos
        self.assertEqual(self.js("T.P.chat.split('<path').length - 1"), 1)
        self.assertEqual(self.account("#app .uplink"), 0, "no menu não há ‹ Mais")
        self.assertEqual(self.account("#app .sync"), 0, "nem a linha embaixo do título")
        self.assertEqual(self.account("#app .more-tab-row"), 0, "as abas ficaram em Configurações")
        self.assertEqual(self.is_marked(), ["mais"])
        self.assertEqual(self.account('#nav [data-v="mais"] svg circle'), 3, "o ícone de Mais são três pontos")

    def test_com_bens_a_linha_do_invest_fica_igual(self):
        # O Valor dos bens por ano foi para Configurações › Opções; a linha do Invest não fala mais dele
        car = {"id": "carro", "nome": "Carro", "tipo": "bens", "valor": 30000, "data_valor": "2026-11-02", "indexador": "deprecia", "taxa": 15, "categoria_bem": "veiculos"}
        self.open_(base(bancos=BANKS, investimentos=[car]), ui={"tab": "mais"})
        self.assertEqual(self.row("#app .menu-row", "Índices"), "Índices e oportunidades O CDI e a Selic, onde investir e como economizar.")

    def test_cada_linha_abre_a_sua_tela_com_mais_no_alto(self):
        self.open_(base(bancos=BANKS))
        for screen, (title, boards) in self.SCREEN_LIST.items():
            with self.subTest(screen):
                self.go_to("mais")
                self.click(f'#app .menu-row[data-v="{screen}"]')
                self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.maisTela, history.state && history.state.tela]"), ["mais", screen, screen])
                self.assertEqual(self.text("#app .header h1"), title)
                self.assertEqual(self.text("#app .header .uplink").strip(), "Mais")
                self.assertEqual(self.js("[...document.querySelectorAll('#app .more-panel > section.card')].map(s => s.id)"), boards)
                self.assertEqual(self.is_marked(), ["mais"], "Mais continua marcado embaixo")
                self.assertEqual(self.account("#app .menu-list"), 0)

    def test_configuracoes_em_abas_e_a_aba_fica_guardada(self):
        self.open_(base(bancos=BANKS))
        self.go_to_more("config")
        self.assertEqual([t.strip() for t in self.texts("#app .more-tab-row button")], ["Integrações", "Dados", "Aparência", "Opções"])
        for tab, boards in (("dados", ["exportar", "backup", "tabelas", "importar", "versoes", "onde", "zerar"]), ("aparencia", ["tema", "cor"]),
                             ("opcoes", ["op-inicio", "op-dicas", "op-caixa", "op-invest", "op-graficos", "op-oport", "op-ben", "op-acesso"])):
            self.click(f'#app .more-tab-row [data-v="{tab}"]')
            self.assertEqual(self.js("[...document.querySelectorAll('#app .more-panel > section.card')].map(s => s.id)"), boards)
            self.assertEqual(self.js("document.querySelector('#app .more-tab-row [aria-selected=\"true\"]').dataset.v"), tab)
        self.assertEqual(self.text("#app .header h1"), "Configurações", "trocar de aba não troca de tela")
        self.go_to("inicio")
        self.go_to_more("config")
        self.assertEqual(self.js("T.S.ui.maisAba"), "opcoes", "volta na última aba")
        self.assertEqual(self.kept()["maisAba"], "opcoes")

    def test_adicionar_so_com_o_mais(self):
        # Em todos os apps da família: o botão do meio só com o +, o nome no aria-label, no meio da barra
        self.open_(base(bancos=BANKS))
        self.assertEqual(self.js("document.querySelector('#nav .add').textContent.trim()"), "")
        self.assertEqual(self.js("document.querySelector('#nav .add').getAttribute('aria-label')"), "Adicionar")
        middle = self.js("""(() => { const c = (e) => { const r = e.getBoundingClientRect(); return r.top + r.height / 2; };
          return Math.abs(c(document.querySelector('#nav .add .pill')) - c(document.querySelector('#nav [data-v="inicio"]'))); })()""")
        self.assertLessEqual(middle, 3, "o + no meio da barra")
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.sheet(), "Adicionar")

    def test_atalho_no_celular(self):
        # Opções › Atalho no celular: o caminho do app no Home Assistant e o Copiar; fora do Home Assistant, nada
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "config", "maisAba": "opcoes"})
        self.assertEqual(self.account("#op-atalho"), 0, "fora do Home Assistant, sem o cartão")
        self.js("(T.S.atalho = '/app/a1b2c3d4_gerencia', T.render(), true)")
        self.addCleanup(lambda: self.js("(T.S.atalho = null, true)"))
        self.assertEqual(self.js("document.querySelector('#op-shortcut-c').value"), "/app/a1b2c3d4_gerencia")
        self.assertIn("Gerenciar atalhos", self.text("#op-atalho .instructions"))
        self.assertEqual(self.js("[...document.querySelectorAll('#app .more-panel > section.card')].map(s => s.id).pop()"), "op-atalho", "por último")
        self.click('#op-atalho [data-a="copiar"]')
        self.pg.wait_for_function("() => /Copiado|Toque e segure/.test(document.querySelector('#toast') ? document.querySelector('#toast').textContent : '')")
        self.assertEqual(self.js("document.activeElement.id"), "op-shortcut-c", "o texto fica selecionado")
        self.assertFalse(self.js("document.documentElement.scrollWidth > innerWidth"), "nada sai da tela")
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
        for w in (390, 320):  # o caminho inteiro à vista, sem cortar
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.assertTrue(self.js("(e => e.scrollWidth <= e.clientWidth)(document.querySelector('#op-shortcut-c'))"), f"{w} px: o caminho cortado")

    def test_1_57_1_campos_de_texto_guardam_o_tamanho(self):
        # text-areas.js (o mesmo arquivo dos outros apps): aumentado, o campo volta do mesmo tamanho na próxima vez
        self.open_(base(bancos=BANKS))
        self.js("""(() => { const t = document.createElement('textarea'); t.id = 'tz-teste'; document.body.append(t); return true; })()""")
        self.pg.wait_for_function("document.getElementById('tz-teste').style.resize === 'vertical'")
        self.js("(document.getElementById('tz-teste').style.height = '230px', true)")
        self.pg.wait_for_timeout(700)
        self.js("(document.getElementById('tz-teste').remove(), true)")
        self.js("""(() => { const t = document.createElement('textarea'); t.id = 'tz-teste'; document.body.append(t); return true; })()""")
        self.pg.wait_for_function("document.getElementById('tz-teste').style.height === '230px'")
        self.js("(document.getElementById('tz-teste').remove(), true)")

    def test_versoes_anteriores_explicam_quando_guardam(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.assertEqual(self.text("#versoes .panel-intro"), "O GerencIA guarda uma cópia sozinho enquanto você usa e antes de importar, restaurar ou começar do zero.")

    def test_mais_no_alto_volta_ao_menu(self):
        self.open_(base(bancos=BANKS))
        self.go_to_more("bancos")
        self.click("#app .uplink")
        self.assertTrue(self.no_menu())
        self.pg.wait_for_function("!(history.state && history.state.tela)")
        self.assertEqual(self.is_marked(), ["mais"])
        colors = self.js("""(() => { const c = s => getComputedStyle(document.querySelector(s)).color;
          return [document.querySelector('#app .foot b').textContent, c('#app .foot b .ai-mark') === c('.brand-mark span'), c('#app .foot b .ai-mark') !== c('#app .foot b')]; })()""")
        self.assertEqual(colors, ["GerencIA", True, True], "o «IA» do rodapé na cor da marca")

    def test_voltar_do_celular_volta_ao_menu(self):
        self.open_(base(bancos=BANKS))
        for screen in self.SCREEN_LIST:
            with self.subTest(screen):
                self.go_to_more(screen)
                self.go_back()
                self.assertTrue(self.no_menu())
                self.assertEqual(self.kept()["maisTela"], "", "o menu fica guardado")

    def test_voltar_com_uma_janela_aberta_fecha_so_a_janela(self):
        self.open_(base(bancos=BANKS))
        self.go_to_more("bancos")
        self.click('#bancos [data-a="banco"][data-id="b-azul"]')
        self.assertEqual(self.sheet(), "Editar banco")
        self.go_back()
        self.assertEqual((self.sheet(), self.text("#app .header h1")), (None, "Bancos"), "fechou a janela e ficou em Bancos")
        self.click('#bancos [data-a="banco"][data-id="b-verde"]')
        self.click('.dialog-header [data-a="fechar"]')
        self.assertEqual(self.text("#app .header h1"), "Bancos", "o X também fica em Bancos")
        self.go_back()
        self.assertTrue(self.no_menu(), "o Voltar seguinte volta ao menu")

    def test_mais_embaixo_numa_tela_volta_ao_menu(self):
        self.open_(base(bancos=BANKS))
        self.go_to_more("caixa")
        self.go_to("mais")
        self.assertTrue(self.no_menu())

    def test_sair_pela_barra_de_baixo_e_o_voltar_nao_cai_na_tela(self):
        self.open_(base(bancos=BANKS))
        self.go_to_more("invest")
        self.go_to("caixa")
        self.pg.wait_for_function("!(history.state && history.state.tela)")
        self.assertEqual(self.text("#app .header h1"), "Caixa")
        self.go_to("mais")
        self.assertTrue(self.no_menu(), "Mais abre o menu, não a última tela")

    def test_atalho_do_inicio_volta_para_o_inicio_e_mais_no_alto_vai_ao_menu(self):
        self.open_(base(bancos=BANKS, investimentos=[INV_CDB]))
        self.js("(Object.assign(T.S.d.indices, {fonte: 'bcb', auto: true, atualizado_em: '2026-10-28T09:00:00-03:00'}), T.render(), true)")  # parados: no aviso
        self.pg.locator("#app .op", has_text="Índices").first.click()
        self.wait()
        self.assertEqual(self.text("#app .header h1"), "Índices e oportunidades")
        self.click("#app .uplink")
        self.assertTrue(self.no_menu())

    def test_caixa_diz_quantos_fixos_e_categorias(self):
        self.open_(base(bancos=BANKS, recorrencias=RECURRINGS), ui={"tab": "mais", "maisTela": "caixa"})
        # Sem a linha «4 fixos · N categorias» (ou «Nenhum fixo») embaixo do título
        self.assertEqual(self.account("#app .sync"), 0)
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "caixa"})
        self.assertEqual(self.account("#app .sync"), 0)

    def test_relatorio_e_uma_tela_do_mais(self):
        """O Relatório de patrimônio é uma tela do Mais, com o ‹ Mais, o Baixar PDF em cima e a parte do servidor embaixo."""
        self.open_(base(bancos=BANKS), ui={"tab": "mais"})
        self.click('#app .menu-row[data-v="relatorio"]')
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.maisTela]"), ["mais", "relatorio"])
        self.assertEqual(self.text("#app .uplink").strip(), "Mais")
        self.assertEqual(self.text("#app .report-tools").strip(), "Baixar PDF")
        self.assertEqual(self.js("document.getElementById('report-body').shadowRoot.querySelector('p').textContent"), "Na prévia, o relatório não abre.")
        self.click("#app .uplink")
        self.assertTrue(self.no_menu(), "o ‹ Mais volta ao menu")

    def test_1_189_apontamento_de_horas_no_financeiro(self):
        d = base(bancos=BANKS)
        self.open_(d, ui={"tab": "mais", "relAba": "graficos"})
        self.click('#app .menu-row[data-v="relatorio"]')
        self.assertEqual(self.js("document.querySelectorAll('#app [data-a=relgr-horas]').length"), 0, "sem o Salário por hora, sem a chave")
        d["ajustes"]["hora_on"] = True
        self.open_(d, ui={"tab": "mais", "relAba": "graficos"})
        self.click('#app .menu-row[data-v="relatorio"]')
        self.assertEqual(self.js("document.querySelector('#app [data-a=relgr-horas]').getAttribute('aria-checked')"), "false", "desligada de início")
        self.assertEqual(self.js("document.querySelector('#app .report-tools a').getAttribute('href')"), "relatorio-graficos.pdf")
        self.assertIn("Apontamento de horas", self.text("#app .report-hours"))
        self.click('#app [data-a="relgr-horas"]')
        self.assertEqual(self.js("document.querySelector('#app [data-a=relgr-horas]').getAttribute('aria-checked')"), "true")
        self.assertEqual(self.js("document.querySelector('#app .report-tools a').getAttribute('href')"), "relatorio-graficos.pdf?horas=1", "o PDF com as horas")

    def test_1_143_relatorio_de_oportunidades_e_uma_tela_do_mais(self):
        """O Mostrar (Tudo, Benefícios, Oportunidades) nos Filtros. É a aba Benefícios e oportunidades do Relatório."""
        self.open_(base(bancos=BANKS), ui={"tab": "mais"})
        self.click('#app .menu-row[data-v="relatorio"]')
        self.assertEqual(self.texts("#app .rel-abas [role=tab]"), ["Patrimônio", "Financeiro", "Benefícios e oportunidades"], "1.166.0: a dos gráficos no meio; 1.174.0: chamada Financeiro")
        self.assertEqual(self.js("document.querySelector('#app .rel-abas [aria-selected=true]').dataset.v"), "patrimonio")
        self.click('#app .rel-abas [data-v="ob"]')
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.maisTela, T.S.ui.relAba, history.state && history.state.tela]"), ["mais", "relatorio", "ob", "relatorio"])
        self.assertEqual(self.text("#app .header h1"), "Relatório")
        self.assertEqual(self.js("document.querySelector('#app .rel-abas [aria-selected=true]').dataset.v"), "ob")
        self.assertEqual(self.text("#app .uplink").strip(), "Mais")
        self.assertEqual(self.texts("#app .report-who button"), ["Tudo", "Benefícios", "Oportunidades"])
        self.assertEqual(self.js("[...document.querySelectorAll('#app .report-who button')].map(b => b.getAttribute('aria-pressed'))"), ["true", "false", "false"])
        self.assertIn("Baixar PDF", self.text("#app .report-tools"))
        self.assertEqual(self.js("document.querySelector('#app .report-tools a').getAttribute('href')"), "relatorio-oportunidades.pdf?mostrar=tudo")
        self.assertEqual(self.js("document.getElementById('report-body').shadowRoot.querySelector('p').textContent"), "Na prévia, o relatório não abre.")
        self.click('#app .report-who button[data-v="oportunidades"]')
        self.assertEqual(self.js("document.querySelector('#app .report-tools a').getAttribute('href')"), "relatorio-oportunidades.pdf?mostrar=oportunidades")
        self.assertEqual(self.js("document.querySelector('#app .report-who .on').dataset.v"), "oportunidades")
        self.click("#filters-relob")
        self.assertEqual(self.text("#filters-relob .grouping-val"), "· Oportunidades", "fechado, o Filtros diz o escolhido")
        self.click("#filters-relob")
        for w in (390, 320):
            self.pg.set_viewport_size({"width": w, "height": 700})
            self.pg.wait_for_timeout(200)
            self.pg.evaluate("() => window.semCorte && window.semCorte.conferir(document)")  # O no-clipping.js confere de novo quando a largura muda
            self.assertLessEqual(self.js("document.documentElement.scrollWidth"), w, "o Mostrar cabe")
            self.assertLessEqual(self.js("(b => b.scrollWidth - b.clientWidth)(document.querySelector('#app .report-who [data-v=oportunidades] span'))"), 0, "o Oportunidades cabe no botão")
        self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT})
        # a aba fica guardada: de volta ao Relatório, a mesma; o caminho de antes (relob) abre nela
        self.click('#app .rel-abas [data-v="patrimonio"]')
        self.assertEqual(self.js("document.querySelector('#app .report-tools a').getAttribute('href')"), "relatorio.pdf")
        self.js("T.goTo('mais', null, 'relob')")
        self.assertEqual(self.js("[T.S.ui.maisTela, T.S.ui.relAba]"), ["relatorio", "ob"])
        self.assertIn("relatorio-oportunidades.pdf?", self.js("document.querySelector('#app .report-tools a').getAttribute('href')"))
        self.click("#app .uplink")
        self.assertTrue(self.no_menu())

    def test_nada_passa_da_largura_no_celular_estreito(self):
        self.pg.set_viewport_size({"width": 320, "height": 700})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
        self.open_(base(bancos=BANKS, investimentos=INVS, recorrencias=RECURRINGS))
        width = "document.documentElement.scrollWidth"
        self.go_to("mais")
        self.assertLessEqual(self.js(width), 320, "o menu")
        for screen in self.SCREEN_LIST:
            with self.subTest(screen):
                self.go_to_more(screen)
                self.assertLessEqual(self.js(width), 320)

class TestMoreAbout(MoreScreen):
    """Mais › Sobre, a última linha do menu: quem faz os apps (CorrerIA Code) e por que o nome, os sete apps da família,
    cada um com a sua linha e o link para o GitHub (este marcado com a versão), e Meu GitHub. A mesma página do CronologIA."""

    GH = "https://github.com/CorrerIA-Code"

    @classmethod
    def page_of(cls, app):
        """A página de cada módulo, no repositório que tem todos."""
        return f"{cls.GH}/CorrerIA" + ("" if app == "correria" else f"/tree/main/apps/{app}")

    APPS = [("CronologIA", "cronologia", "Agenda, remédios, rotinas e recompensas."),
            ("ResolvIA", "resolvia", "Listas de tarefas com prazos, pontos e repetição."),
            ("GerencIA", "gerencia", "Caixa, contas, cartões, investimentos, metas e benefícios."),
            ("InventarIA", "inventaria", "Itens, garantias, notas, manuais, consumíveis e bens."),
            ("EconomIA", "economia", "Lista de compras com o melhor preço perto de você."),
            ("MemorIA", "memoria", "Cadernos de anotação que abrem na hora certa."),
            ("OdisseIA", "odisseia", "Filmes, séries, jogos e livros, e onde assistir."),
            ("CorrerIA", "correria", "Pergunte e peça a qualquer módulo, aqui ou no WhatsApp.")]

    def version(self):
        """A versão do config.yaml (a mesma do app.js e do server.py)."""
        with open(os.path.join(ROOT, "config.yaml"), encoding="utf-8") as f:
            return re.search(r'^version:\s*"?([\d.]+)', f.read(), re.M).group(1)

    def open_about(self):
        self.open_(base(bancos=BANKS))
        self.go_to_more("sobre")

    def test_a_ultima_linha_do_menu_com_o_icone_de_informacao(self):
        self.open_(base(bancos=BANKS))
        self.go_to("mais")
        last = self.pg.locator("#app .menu-row").last
        self.assertEqual((last.get_attribute("data-a"), last.get_attribute("data-v")), ("mais-tela", "sobre"))
        self.assertEqual(" ".join(last.inner_text().split()), "Sobre CorrerIA Code, os módulos e o GitHub.")
        self.assertEqual(self.js("document.querySelector('#app .menu-row[data-v=\"sobre\"] .more-ic svg').innerHTML.replace(/<!--.*?-->/g, '')"),
                         self.js("(d => (d.innerHTML = T.ic('info'), d.firstChild.innerHTML))(document.createElement('div'))"), "o ícone de informação")

    def test_o_alto_com_o_nome_o_que_faz_e_o_lema(self):
        self.open_about()
        self.assertEqual(self.js("[T.S.ui.maisTela, history.state && history.state.tela]"), ["sobre", "sobre"])
        self.assertEqual((self.text("#app .header h1"), self.text("#app .uplink").strip()), ("Sobre", "Mais"))
        self.assertEqual((self.account("#app .sync"), self.account("#app .foot")), (0, 0), "a versão já está em Este app: sem a linha do alto nem o rodapé")
        self.assertEqual(self.js("document.querySelector('.sb-name').innerHTML"), "Correr<span>IA</span> Code", "o IA na cor de destaque")
        self.assertEqual(self.js("getComputedStyle(document.querySelector('.sb-name span')).color"),
                         self.js("getComputedStyle(document.querySelector('.header .brand span')).color"), "a mesma cor do IA de GerencIA no alto")
        self.assertEqual(self.js("document.querySelector('.sb-what').textContent"), "desenvolvimento de softwares")
        self.assertEqual(self.js("getComputedStyle(document.querySelector('.sb-what')).textTransform"), "uppercase")
        self.assertEqual(self.text(".sb-motto"), "Feito na correria, rodado pela IA.")
        self.assertEqual(self.js("getComputedStyle(document.querySelector('.sb-motto')).fontStyle"), "italic")
        self.assertEqual(self.account(".about-top .sb-bolt svg"), 1, "o raio")

    def test_por_que_correria(self):
        self.open_about()
        self.assertEqual(self.text("#por-que .more-head h2"), "Por que CorrerIA?")
        self.assertEqual(self.text("#por-que .sb-txt"), "Porque eu sou um programador sem tempo: vivo na correria. Então eu uso a IA para rodar tudo isso aqui. "
                                                         "Ela escreve, testa e publica; eu dou as ideias e reclamo dos botões tortos.")

    def test_os_sete_apps_cada_um_com_a_linha_e_o_github(self):
        self.open_about()
        self.assertEqual(self.text("#os-apps .more-head h2"), "Os módulos")
        # Os cartões do Sobre fecham pelo título, e o aparelho lembra; o Fechar tudo fica no alto
        self.js("(T.closedList().add('os-apps'), T.render(), true)")
        self.addCleanup(lambda: self.js("(T.closedList().delete('os-apps'), true)"))
        self.assertEqual(self.js("[...document.querySelectorAll('.sb-page .card')].map(c => [c.classList.contains('folded'), c.querySelector('.more-head').getAttribute('aria-expanded')])"),
                         [[False, 'true'], [True, 'false']])
        self.pg.wait_for_selector(".sb-page > .fold-all-line > .fold-all-button:not([hidden])")
        self.click("#os-apps .more-head")
        self.assertTrue(self.js("document.querySelector('#os-apps .sb-apps').offsetHeight > 0"))
        rows = self.js("[...document.querySelectorAll('#os-apps .sb-app')].map(a => [a.querySelector('.sb-wm').textContent, a.getAttribute('href'), a.querySelector('.mb > span').textContent])")
        self.assertEqual([tuple(x) for x in rows], [(n, self.page_of(r), t) for n, r, t in self.APPS])
        self.assertEqual(self.js("[...document.querySelectorAll('#os-apps .sb-wm')].map(w => w.innerHTML.replace(/<!--.*?-->/g, ''))"),
                         [f"{n[:-2]}<span>IA</span>" for n, _, _ in self.APPS], "o IA de cada nome na cor de destaque, sem espaço no meio")
        self.assertEqual(self.account("#os-apps .sb-app .more-ic svg"), 8, "cada app com o seu ícone")

    def test_este_app_marcado_com_a_versao(self):
        self.open_about()
        v = self.version()
        self.assertEqual(self.js("T.VERSION"), v, "a mesma versão do config.yaml")
        here = self.pg.locator("#os-apps .sb-app.here")
        self.assertEqual(here.count(), 1)
        self.assertEqual(here.get_attribute("href"), self.page_of("gerencia"))
        self.assertEqual(self.texts("#os-apps .sb-here"), [f"Este módulo · v{v}"])

    def test_os_oito_links_abrem_fora_e_meu_github(self):
        self.open_about()
        links = self.js("[...document.querySelectorAll('#app .sb-page a')].map(a => [a.getAttribute('href'), a.target, a.rel])")
        report = links.pop(8)
        self.assertRegex(report[0], r"^https://github\.com/CorrerIA-Code/CorrerIA/issues/new\?template=bug_report\.yml&module=GerencIA&version=[\d.]+&device=\S+&environment=\S+$")
        self.assertEqual(report[1:], ["_blank", "noopener"])
        self.assertEqual(links, [[self.page_of(r), "_blank", "noopener"] for _, r, _ in self.APPS] + [[self.GH, "_blank", "noopener"]])
        gh = self.pg.locator("#app a.sb-github")
        self.assertEqual((gh.inner_text().strip(), gh.get_attribute("class")), ("Meu GitHub", "btn pri is-wide sb-github"))
        self.assertEqual(self.js("[...document.querySelectorAll('#app .sb-page a')].some(a => a.closest('[data-a]'))"), False, "um toque abre o link, não uma ação do app")

    def test_voltar_e_mais_no_alto_voltam_ao_menu(self):
        self.open_about()
        self.go_back()
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.maisTela, !!document.querySelector('#app .menu-list')]"), ["mais", "", True], "o Voltar do celular")
        self.click('#app .menu-row[data-v="sobre"]')
        self.click("#app .uplink")
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.maisTela, !!document.querySelector('#app .menu-list')]"), ["mais", "", True], "o ‹ Mais")
        self.pg.wait_for_function("!(history.state && history.state.tela)")

    def test_fica_guardado_e_reabre_em_sobre(self):
        self.open_about()
        self.assertEqual(self.kept()["maisTela"], "sobre")
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "sobre"})
        self.assertEqual(self.text("#app .header h1"), "Sobre")

    def test_de_320_px_ao_computador_nada_passa_da_borda(self):
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
        for w in (320, 390, 1280):
            with self.subTest(w):
                self.pg.set_viewport_size({"width": w, "height": 844})
                self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "sobre"})
                self.assertLessEqual(self.js("document.documentElement.scrollWidth"), w)
                outside = self.js("""(() => { const p = document.querySelector('.sb-page').getBoundingClientRect();
                  return [...document.querySelectorAll('.sb-page .about-top, .sb-page .card, .sb-page .sb-app, .sb-page .sb-github, .sb-page .sb-app b')]
                    .filter(x => { const b = x.getBoundingClientRect(); return b.left < p.left - 1 || b.right > p.right + 1; }).length; })()""")
                self.assertEqual(outside, 0)
                gh, card = self.js("[document.querySelector('.sb-github').getBoundingClientRect().width, document.querySelector('#os-apps').getBoundingClientRect().width]")
                self.assertAlmostEqual(gh, card, delta=1, msg="Meu GitHub da largura dos cartões")
                height, source = self.js("(x => [x.getBoundingClientRect().height, parseFloat(getComputedStyle(x).fontSize)])(document.querySelector('.sb-what'))")
                self.assertLess(height, source * 2, "desenvolvimento de softwares numa linha só")
                self.assertLess(self.js("document.querySelector('.sb-name').getBoundingClientRect().height"), 60, "CorrerIA Code numa linha só")

    def test_tema_claro_e_escuro(self):
        colors = {}
        for theme_name in ("claro", "escuro"):
            self.open_(base(bancos=BANKS, ajustes={"corrigir": True, "tema": theme_name}))
            self.go_to_more("sobre")
            colors[theme_name] = self.js("[getComputedStyle(document.body).backgroundColor, getComputedStyle(document.querySelector('.about-top')).backgroundColor, getComputedStyle(document.querySelector('.sb-name')).color]")
        self.assertNotEqual(colors["claro"][0], colors["escuro"][0])
        self.assertEqual(colors["claro"][1:], ["rgb(255, 255, 255)", "rgb(18, 24, 32)"], "no claro, o cartão branco e o nome escuro")
        self.assertEqual(colors["escuro"][1:], ["rgb(28, 28, 28)", "rgb(238, 242, 246)"], "no escuro, o cartão escuro (o do tema do Home Assistant) e o nome claro")

class TestVersionNews1199(MoreScreen):
    """No Sobre, logo abaixo do cartão CorrerIA Code, o que mudou na versão que está rodando e, numa linha que dobra, nas cinco de antes (o
    release_notes.py)."""
    NEW_LIST = [{"versao": "1.199.0", "itens": ["**Caixa**: os gastos contra os do mês passado.", "Um <i>assim</i> e um ** sozinho."]},
             {"versao": "1.198.0", "itens": ["**Fixos**: a busca."]}, {"versao": "1.197.0", "itens": ["O **Falar** pelo Gemini."]}]

    def about(self, new_list=None):
        clean = "(delete window.GERENCIA_NOVIDADES, T.S.novidades = null, T.S.novAntes = false, true)"
        self.js(clean)
        self.addCleanup(lambda: self.js(clean))
        self.js("(window.GERENCIA_NOVIDADES = a, true)", self.NEW_LIST if new_list is None else new_list)
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "sobre"})
        self.wait()

    def test_o_cartao_logo_abaixo_da_correria_code(self):
        self.about()
        self.assertEqual(self.js("[...document.querySelectorAll('.sb-page > :is(.about-top, .card)')].map(e => e.id || e.classList[0])"), ["about-top", "novidades", "por-que", "os-apps"])
        self.assertEqual(self.text("#novidades .more-head h2"), "Novidades da versão")
        self.assertIn('d="m3 11 18-5v12L3 14v-3z"', self.js("document.querySelector('#novidades .more-ic svg').innerHTML"), "o megafone")
        self.assertEqual(self.texts("#novidades .news-v"), ["Versão 1.199.0"])
        self.assertEqual(self.js("[...document.querySelectorAll('#novidades .news-l > li')].map(l => l.innerHTML.replace(/<!--.*?-->/g, ''))"),
                         ["<b>Caixa</b>: os gastos contra os do mês passado.", "Um &lt;i&gt;assim&lt;/i&gt; e um ** sozinho."], "o nome em negrito, e o resto como texto")
        measurement = self.js("""(() => { const c = (s, p) => getComputedStyle(document.querySelector('#novidades ' + s), p), v = c('.news-v'), l = c('.news-l > li'), u = c('.news-l');
          const cor = n => { const e = document.createElement('i'); e.style.color = `var(${n})`; document.body.append(e); const x = getComputedStyle(e).color; e.remove(); return x; };
          return [[v.fontSize, v.fontWeight, v.color === cor('--text-2')], [l.fontSize, l.lineHeight, l.color === cor('--text')], u.rowGap, c('.news-l > li', '::marker').color === cor('--accent-text')]; })()""")
        self.assertEqual(measurement, [["14px", "500", True], ["15px", "23.25px", True], "8px", True])

    def test_as_versoes_anteriores_dobram(self):
        self.about()
        row = "#news-before"
        self.assertEqual((self.text(row), self.js("document.querySelector('#news-before').getAttribute('aria-expanded')"), self.account(".news-old")), ("Versões anteriores", "false", 0))
        end = "Math.round(document.querySelector('#novidades').getBoundingClientRect().bottom - document.querySelector(a).getBoundingClientRect().bottom)"
        self.assertAlmostEqual(self.js(end, row + " > span"), 20, delta=3, msg="fechada, o respiro de sempre no fim do cartão")
        self.click(row)
        self.assertEqual(self.js("document.querySelector('#news-before').getAttribute('aria-expanded')"), "true")
        self.assertEqual(self.texts("#novidades .news-old .news-v"), ["Versão 1.198.0", "Versão 1.197.0"])
        self.assertEqual(self.texts("#novidades .news-old li"), ["Fixos: a busca.", "O Falar pelo Gemini."])
        self.js("(T.render(), true)")
        self.assertEqual(self.account(".news-old"), 1, "a tela que se desenha de novo não fecha")
        self.click(row)
        self.assertEqual(self.account(".news-old"), 0)

    def test_fecha_pelo_titulo_como_os_outros(self):
        self.about()
        self.addCleanup(lambda: self.js("(T.closedList().delete('novidades'), true)"))
        self.click("#novidades .more-head")
        self.assertEqual(self.js("[document.querySelector('#novidades').classList.contains('folded'), document.querySelector('#novidades .news-l').getClientRects().length]"), [True, 0])
        self.click("#novidades .more-head")
        self.assertEqual(self.js("document.querySelector('#novidades .news-l').getClientRects().length"), 1)

    def test_uma_versao_so_e_nenhuma(self):
        self.about(self.NEW_LIST[:1])
        self.assertEqual((self.account("#novidades"), self.account("#news-before")), (1, 0))
        self.about([])
        self.assertEqual((self.account("#novidades"), self.account("#por-que")), (0, 1), "sem versões, sem o cartão")

    def test_nada_passa_da_largura(self):
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
        long = [{"versao": "1.199.0", "itens": ["**Um nome comprido**: https://exemplo.com/um-endereco-que-nao-tem-espaco-nenhum-para-quebrar-a-linha-no-celular"]}] * 2
        for w in (320, 390, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.about(long)
            self.click("#news-before")
            self.assertLessEqual(self.js("document.documentElement.scrollWidth"), w)
            self.assertEqual(self.js("[...document.querySelectorAll('#novidades *')].filter(e => e.scrollWidth > e.clientWidth + 1 && e.clientWidth).length"), 0, w)

    def test_a_previa_mostra_as_de_verdade(self):
        """O build_preview.py põe na página o que o servidor diria (o novidades.ler do CHANGELOG.md)."""
        with tempfile.TemporaryDirectory() as folder:
            exit_ = os.path.join(folder, "p.html")
            subprocess.run([sys.executable, os.path.join(ROOT, "tools", "build_preview.py"), exit_], check=True, capture_output=True)
            with open(exit_, encoding="utf-8") as f:
                m = re.search(r"window\.GERENCIA_NOVIDADES = (\[.*?\]);</script>", f.read())
        from shared import release_notes
        self.assertEqual(json.loads(m.group(1).replace("<\\/", "</")), release_notes.read())

class TestAutoBackup1199(MoreScreen):
    """A chave Criar backup sozinho no cartão Backup na pasta share, ligada de início; quem faz é o servidor (test_news)."""

    def test_a_chave_ligada_de_inicio(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        row = "#backup .line-sw"
        self.assertEqual(self.js(f"(e => [e.querySelector('b').textContent.trim(), e.querySelector('span').textContent, e.previousElementSibling.matches('.bk-actions')])(document.querySelector('{row}'))"),
                         ["Criar backup sozinho", "Um por semana.", True], "embaixo dos botões")
        self.assertIn('d="M16 14v2.2l1.6 1"', self.js(f"document.querySelector('{row} b svg').innerHTML"), "o calendar-clock")
        self.assertAlmostEqual(self.js(f"document.querySelector('{row} b').getBoundingClientRect().top - document.querySelector('#backup .bk-actions').getBoundingClientRect().bottom"), 18, delta=.5)
        key = f'{row} .sw[data-k="backup_auto"]'
        self.assertEqual(self.js(f"document.querySelector('{key}').getAttribute('aria-checked')"), "true")
        self.click(key)
        self.assertEqual((self.data()["ajustes"]["backup_auto"], self.js(f"document.querySelector('{key}').getAttribute('aria-checked')")), (False, "false"))
        self.click(key)
        self.assertIs(self.data()["ajustes"]["backup_auto"], True)

    def test_com_os_dados_que_nao_abriram(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.assertEqual(self.js("[...document.querySelectorAll('#backup .bk-actions .btn, #backup .sw')].map(b => b.disabled)"), [False, False, False])
        self.js("(T.S.d.dados = { nao_abriu: true }, T.render(), true)")
        self.assertTrue(self.js("document.querySelector('#backup .sw').disabled"), "como o Criar backup")

class TestNavigation(MoreScreen):
    def setUp(self):
        self.js("(localStorage.removeItem('gerencia.ui'), true)")

    def new_expense_with_paste(self):
        """Nova despesa (pelo Adicionar do Caixa) e, por cima dela, Colar mensagem: duas janelas."""
        self.open_(base(bancos=BANKS), ui={"tab": "caixa"})
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.sheet(), "Nova despesa", "no Caixa, o Adicionar já abre a despesa")
        self.click('.imp-tile[data-ini="texto"]')
        self.assertEqual((self.sheet(), self.levels_list()), ("Colar mensagem", 2))

    def test_janela_aberta_logo_depois_de_fechar_outra_fica_aberta(self):
        """Salvou uma janela e já abriu outra, antes do Voltar que a primeira deu no histórico chegar: a nova fica
        aberta (antes, esse Voltar atrasado fechava a nova), e o Voltar do celular fecha só ela."""
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.js("(T.openNewPassword(), new Promise(r => setTimeout(r, 30)))")
        self.js("(T.closeSheet(), T.openNewPassword(), new Promise(r => setTimeout(r, 300)))")
        self.assertEqual((self.sheet(), self.js("history.state && history.state.g")), ("Nova senha", 1), "aberta e no histórico")
        self.go_back()
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.TOP_SHEET")
        self.assertEqual((self.js("T.S.ui.maisTela"), self.js("history.state && history.state.tela")), ("config", "config"), "fecha só a janela")
        # fechou também antes do Voltar chegar: nada sobra no histórico e a tela continua
        self.js("(T.openNewPassword(), new Promise(r => setTimeout(r, 30)))")
        self.js("(T.closeSheet(), T.openNewPassword(), T.closeSheet(), new Promise(r => setTimeout(r, 300)))")
        self.assertEqual((self.levels_list(), self.js("T.S.ui.maisTela"), self.js("history.state && history.state.tela")), (0, "config", "config"))

    def test_menu_de_baixo_troca_de_aba(self):
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_DATA))
        for tab, title in (("caixa", "Caixa"), ("investimentos", "Investimentos"), ("mais", "Mais"), ("inicio", "Agora")):
            self.go_to(tab)
            self.assertEqual(self.js("document.querySelector('.header h1').textContent"), title)
            self.assertEqual(self.js("document.querySelector('#nav [aria-current=\"page\"]').dataset.v"), tab, "a aba aberta fica marcada")

    def test_aba_filtros_e_modos_ficam_guardados(self):
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_DATA))
        self.go_to("caixa")
        self.click('[data-a="cx-modo"][data-v="fluxo"]')
        self.go_to("investimentos")
        self.click('[data-a="filtro"][data-v="meus"]')
        self.go_to_more("config", "dados")
        g = self.kept()
        self.assertEqual((g["tab"], g["cxModo"], g["filtro"], g["maisTela"], g["maisAba"]), ("mais", "fluxo", "meus", "config", "dados"))

    def test_descontar_ir_e_ocultar_bens_nao_ficam_guardados(self):
        car = {"id": "carro", "nome": "Carro", "tipo": "bens", "valor": 30000, "data_valor": "2026-11-02", "indexador": "deprecia", "taxa": 15, "categoria_bem": "veiculos"}
        self.open_(base(bancos=BANKS, investimentos=[INV_CDB, car]), ui={"tab": "investimentos", "gAnos": 10})
        self.click('[data-a="g"][data-k="gIR"]')
        self.click('[data-a="g"][data-k="gSemBens"]')
        self.assertEqual(self.js("[T.S.ui.gIR, T.S.ui.gSemBens]"), [True, True], "ligados na tela")
        g = self.kept()
        self.assertNotIn("gIR", g)
        self.assertNotIn("gSemBens", g)
        self.assertEqual(g["gAnos"], 10, "o resto fica guardado")

    def test_voltar_do_celular_fecha_so_a_janela_de_cima(self):
        self.new_expense_with_paste()
        self.go_back()
        self.assertEqual((self.sheet(), self.levels_list()), ("Nova despesa", 1))
        self.go_back()
        self.assertEqual(self.levels_list(), 0)

    def test_voltar_com_tres_janelas_fecha_uma_de_cada_vez(self):
        self.new_expense_with_paste()
        self.js("(T.openSheet(() => ({ titulo: 'Terceira', corpo: '<p>três</p>' }), null, true), true)")
        self.assertEqual((self.sheet(), self.levels_list()), ("Terceira", 3))
        self.go_back()
        self.assertEqual((self.sheet(), self.levels_list()), ("Colar mensagem", 2))
        self.go_back()
        self.assertEqual((self.sheet(), self.levels_list()), ("Nova despesa", 1))
        self.go_back()
        self.assertEqual(self.levels_list(), 0)

    def test_x_volta_para_a_janela_de_baixo(self):
        self.new_expense_with_paste()
        self.click('.dialog-header [data-a="fechar"]')
        self.assertEqual((self.sheet(), self.levels_list()), ("Nova despesa", 1))

    def test_tocar_fora_volta_para_a_janela_de_baixo(self):
        # Sem o Cancelar no pé; o toque fora fecha só a de cima, como o X
        self.new_expense_with_paste()
        self.pg.mouse.click(5, 5)
        self.assertEqual((self.sheet(), self.levels_list()), ("Nova despesa", 1))

    def test_o_que_foi_digitado_na_janela_de_baixo_continua_ao_voltar(self):
        self.open_(base(bancos=BANKS), ui={"tab": "caixa"})
        self.click('#nav [data-a="novo"]')
        self.type_in("#lf-value", "4590")
        self.fill_in("#lf-desc", "Padaria do bairro")
        self.click('.imp-tile[data-ini="texto"]')
        self.go_back()
        self.assertEqual((self.pg.input_value("#lf-value"), self.pg.input_value("#lf-desc")), ("45,90", "Padaria do bairro"))

    def test_fundo_escuro_fecha_a_janela(self):
        self.open_(base(bancos=BANKS, investimentos=[INV_CDB]))
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.sheet(), "Adicionar")
        self.pg.locator("#sheets .veil").click(position={"x": 20, "y": 20})
        self.wait()
        self.assertEqual(self.levels_list(), 0)

    def test_salvar_na_janela_de_cima_fecha_todas(self):
        self.replace_api("aiRead", "async () => ({ lancamentos: [{ tipo: 'despesa', descricao: 'Padaria', valor: 12.5, data: '2026-11-02', categoria: 'c-restaurantes', "
                                  "parcela_atual: 0, parcelas_total: 0, cartao: false, banco: '', situacao: 'feito', confianca: 'alta' }], investimentos: [] })")
        self.new_expense_with_paste()
        self.fill_in("#ia-txt", "padaria 12,50")
        self.click('[data-a="ia-ler"]')
        self.pg.wait_for_selector('[data-a="ia-salvar"]')
        self.click('[data-a="ia-salvar"]')
        self.assertEqual(self.levels_list(), 0, "fechou as duas janelas")
        self.assertEqual([(l["descricao"], l["valor"]) for l in self.data()["lancamentos"]], [("Padaria", 12.5)])
        self.assertEqual(self.wait_for_notice("IA"), "1 lançamento pela IA")

    def test_busca_no_invest_filtra_e_limpa(self):
        self.open_(base(bancos=BANKS, investimentos=INVS), ui={"tab": "investimentos"})
        self.fill_in("#q", "carla")
        self.assertEqual(self.texts(".invest .invest-name"), ["Poupança da Carla"], "acha pela pessoa")
        self.fill_in("#q", "banco verde")
        self.assertEqual(sorted(self.texts(".invest .invest-name")), ["Poupança da Carla", "Tesouro Verde"], "acha pelo banco")
        self.fill_in("#q", "nada disso")
        self.assertIn("Nada com esse nome. Tente outra palavra.", self.screen())
        self.click('[data-a="busca-limpar"]')
        self.assertEqual(self.account(".invest"), 3)
        self.assertEqual(self.js("document.activeElement.id"), "q", "o cursor continua na busca")

    def test_digitar_na_busca_filtra_a_carteira(self):
        self.open_(base(bancos=BANKS, investimentos=INVS), ui={"tab": "investimentos"})
        self.fill_in("#q", "cdb")
        self.assertEqual(self.texts(".invest .invest-name"), ["CDB Azul"])

# ---------------------------------------------------------------------------------------------------------------
class TestComputer(MoreScreen):
    """Com 1000 px ou mais: barra lateral, ações no alto à direita e janelas no meio."""
    WIDTH, HEIGHT = 1200, 800

    def test_barra_lateral_no_lugar_do_menu_de_baixo(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.assertTrue(self.visible("#sidebar"))
        self.assertFalse(self.visible("#nav"))
        self.assertEqual([t.strip() for t in self.texts(".top-acts .btn, .top-acts .ia-top")], ["Adicionar"], "as ações no alto à direita (1.174.0: sem o Ler com IA, que fica no Adicionar)")
        names = self.js("[...document.querySelectorAll('#sidebar .side-nav .side-link span:first-of-type')].map(s => s.textContent)")
        self.assertEqual(names, ["Agora", "Caixa", "Investimentos", "Gráficos", "Relatório", "Mais"],
                         "1.120.0: o Relatório também na barra; 1.127.1: sem o Buscar; 1.145.0: o de oportunidades e benefícios é uma aba do Relatório; 1.159.0: os Gráficos acima dele")
        self.click('#sidebar [data-a="tab"][data-v="mais"]')
        self.assertEqual(self.js("[...document.querySelectorAll('#sidebar [aria-current=\"page\"]')].map(e => e.textContent.trim())"), ["Mais"], "a seção aberta marcada")
        self.click('#app .menu-row[data-v="config"]')
        self.assertEqual(self.js("[...document.querySelectorAll('#sidebar [aria-current=\"page\"]')].map(e => e.textContent.trim())"), ["Mais"],
                         "numa tela de Mais, Mais continua marcado")
        up, h1 = self.pg.locator("#app .uplink").bounding_box(), self.pg.locator("#app .header h1").bounding_box()
        self.assertLess(up["y"] + up["height"], h1["y"] + 8, "‹ Mais em cima do título")
        self.assertLess(abs(up["x"] - h1["x"]), 12, "alinhado com o título")

    def test_caixa_na_barra_lateral_sem_o_numero(self):
        # O Caixa da barra lateral sem o número das contas atrasadas
        self.open_(base(bancos=BANKS, lancamentos=ENTRY_DATA))
        self.assertEqual(self.text('#sidebar [data-v="caixa"]'), "Caixa")
        self.assertEqual(self.account('#sidebar [data-v="caixa"] .side-badge'), 0, "1.192.0: o número em vermelho é só o do Agora")
        self.assertEqual(self.account('#sidebar [data-a="buscar"]'), 0, "sem investimentos, sem o Buscar")

    def test_bancos_e_pessoas_na_barra_lateral_abrem_a_carteira_filtrada(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.assertEqual(self.js("[...document.querySelectorAll('#sidebar [data-a=\"lado-banco\"] .sl-name')].map(s => s.textContent)"), ["Banco Azul", "Banco Verde"])
        self.click('#sidebar [data-a="lado-banco"][data-v="b-verde"]')
        u = self.js("T.S.ui")
        self.assertEqual((u["tab"], u["filtro"], u["banco"]), ("investimentos", "todos", "b-verde"))
        self.assertEqual(sorted(self.texts(".invest .invest-name")), ["Poupança da Carla", "Tesouro Verde"])
        self.click('#sidebar [data-a="pessoa"][data-v="Carla"]')
        self.assertEqual(self.texts(".invest .invest-name"), ["Poupança da Carla"])
        self.assertEqual(self.js("[...document.querySelectorAll('#sidebar [aria-current=\"page\"]')].map(e => e.querySelector('.sl-name').textContent)"), ["Carla"],
                         "só a pessoa aberta fica marcada")

    def test_o_nome_inteiro_na_barra_lateral(self):
        """O banco e a pessoa de nome comprido passam para a linha de baixo, com o ícone no meio e o valor inteiro."""
        bank = "Banco Cooperativo dos Trabalhadores do Vale"
        self.open_(base(bancos=[dict(BANKS[0], nome=bank), *BANKS[1:]], investimentos=INVS))
        self.assertIn(bank, self.js("[...document.querySelectorAll('#sidebar [data-a=\"lado-banco\"] .sl-name')].map(s => s.textContent)"))
        for broad in (False, True):
            if broad:
                self.js("(document.head.insertAdjacentHTML('beforeend', '<style>* { letter-spacing: .3px !important }</style>'), true)")
            self.assertEqual(self.js("""[...document.querySelectorAll('#sidebar .side-item')].flatMap(l => { const c = l.getBoundingClientRect();
              return [...l.querySelectorAll('span, b')].filter(e => { const r = e.getBoundingClientRect(); return r.width && (e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflowX !== 'visible' || r.right > c.right + 1 || r.bottom > c.bottom + 1); })
                .map(e => e.className + ': ' + e.textContent.trim()); })"""), [], f"nada cortado nem para fora da linha (letra larga: {broad})")

    def test_tecla_barra_abre_a_busca(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        # Com um Procurar na tela, o cursor vai para ele; a dica «/» some com o cursor nele
        self.pg.keyboard.press("/")
        self.wait()
        self.assertEqual(self.js("[T.S.ui.tab, document.activeElement.id]"), ["inicio", "home-q"])
        self.js("(document.activeElement.blur(), Object.assign(T.S.ui, { tab: 'mais', maisTela: 'sobre' }), T.render(), true)")
        self.pg.keyboard.press("/")
        self.wait()
        self.assertEqual(self.js("[T.S.ui.tab, document.activeElement.id]"), ["investimentos", "q"], "sem um Procurar na tela, os Investimentos")
        hint = "getComputedStyle(document.querySelector('#app .search kbd')).display !== 'none'"
        self.pg.set_viewport_size({"width": 1280, "height": 900})
        self.js("(Object.assign(T.S.ui, { tab: 'investimentos' }), T.render(), true)")
        self.wait()  # no computador, a tela abre com o cursor no Procurar
        self.js("(document.activeElement.blur(), true)")
        before = self.js(hint)
        self.pg.keyboard.press("/")
        self.assertEqual([before, self.js("document.activeElement.id"), self.js("document.activeElement.value"), self.js(hint)], [True, "q", "", False])

    def test_janelas_abrem_no_meio_da_tela(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.click('.top-acts [data-a="novo"]')
        self.assertEqual(self.sheet(), "Adicionar")
        f = self.pg.locator("#sheets .page-sheet").bounding_box()
        middle = 272 + (self.WIDTH - 272) / 2
        self.assertAlmostEqual(f["x"] + f["width"] / 2, middle, delta=20, msg="no meio do espaço ao lado da barra")
        self.assertAlmostEqual(f["y"] + f["height"] / 2, self.HEIGHT / 2, delta=40, msg="no meio da altura, não presa embaixo")

class TestAddFromTop(MoreScreen):
    """Em toda tela, o laranja do alto diz só Adicionar, com a ação de cada tela; como o add_button do CorrerIA, o aria-label diz «Adicionar: <a
    coisa>» e o title, a coisa (abrindo a escolha, os dois «Adicionar»)."""
    WIDTH, HEIGHT = 1280, 800

    SCREEN_LIST = [
        ({"tab": "inicio"}, "Adicionar", "Adicionar", "Adicionar"),
        ({"tab": "caixa"}, "Adicionar: nova despesa", "Nova despesa", "Nova despesa"),
        ({"tab": "caixa", "cxFiltro": "entradas"}, "Adicionar: novo recebimento", "Novo recebimento", "Novo recebimento"),
        ({"tab": "investimentos"}, "Adicionar: novo investimento", "Novo investimento", "Novo investimento"),
        ({"tab": "mais"}, "Adicionar", "Adicionar", "Adicionar"),
        ({"tab": "mais", "maisTela": "bancos"}, "Adicionar: novo banco", "Novo banco", "Novo banco"),
        ({"tab": "mais", "maisTela": "caixa"}, "Adicionar: novo fixo", "Novo fixo", "Nova despesa"),
        ({"tab": "mais", "maisTela": "categorias"}, "Adicionar: nova categoria", "Nova categoria", "Nova categoria"),
        ({"tab": "mais", "maisTela": "invest"}, "Adicionar", "Adicionar", "Adicionar"),
        ({"tab": "mais", "maisTela": "beneficios"}, "Adicionar", "Adicionar", "Adicionar"),  # Escolhe Benefício ou Oportunidade
        ({"tab": "mais", "maisTela": "graficos"}, "Adicionar", "Adicionar", "Adicionar"),
        ({"tab": "mais", "maisTela": "relatorio"}, "Adicionar", "Adicionar", "Adicionar"),
        ({"tab": "mais", "maisTela": "config", "maisAba": "integracoes"}, "Adicionar", "Adicionar", "Adicionar"),
        ({"tab": "mais", "maisTela": "sobre"}, "Adicionar", "Adicionar", "Adicionar"),
    ]

    def test_o_botao_do_alto_diz_sempre_adicionar(self):
        for ui, label, title, dialog in self.SCREEN_LIST:
            with self.subTest(**{k: str(v) for k, v in ui.items()}):
                self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_DATA), ui=ui)
                b = self.pg.locator('#app .top-acts [data-a="novo"]')
                self.assertTrue(b.is_visible(), "o botão do alto à vista")
                self.assertEqual(b.inner_text().strip(), "Adicionar", "o texto é sempre Adicionar")
                self.assertEqual((b.get_attribute("aria-label"), b.get_attribute("title")), (label, title))
                self.assertEqual((self.pg.get_attribute("#nav .add", "aria-label"), self.pg.get_attribute("#nav .add", "title")), (label, title),
                                 "o + da barra (no celular) diz o mesmo")
                b.click()
                self.wait()
                self.assertEqual(self.sheet(), dialog, "a ação de cada tela")
                self.js("(T.closeSheet(true), true)")

# ---------------------------------------------------------------------------------------------------------------
class TestReopen(MoreScreen):
    """O que fica guardado ao fechar e abrir o app de novo (recarrega a página)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.UI0 = cls.pg.evaluate("window.__UI0")

    def reopen(self, kept):
        self.pg.evaluate("u => localStorage.setItem('gerencia.ui', JSON.stringify(u))", kept)
        self.addCleanup(lambda: self.pg.evaluate("() => localStorage.removeItem('gerencia.ui')"))
        self.pg.evaluate("() => history.replaceState(null, '')")  # a entrada de antes, sem tela de Mais
        self.pg.reload()
        self.pg.wait_for_function("window.GERENCIA_TESTE && window.GERENCIA_TESTE.S && window.GERENCIA_TESTE.S.d")
        self.pg.evaluate("u => { window.__UI0 = u; }", self.UI0)
        self.pg.add_style_tag(content=NO_ANIMATION)
        self.wait()

    def test_reabrir_volta_na_aba_e_nos_modos_guardados(self):
        self.reopen({"tab": "caixa", "cxModo": "fluxo", "gAnos": 10, "maisTela": "", "maisAba": "dados", "filtro": "terc"})
        u = self.js("T.S.ui")
        self.assertEqual((u["tab"], u["cxModo"], u["gAnos"], u["maisAba"], u["filtro"]), ("caixa", "fluxo", 10, "dados", "terc"))
        self.assertEqual(self.js("document.querySelector('.header h1').textContent"), "Caixa")
        self.assertEqual(self.js("T.iso(T.today())"), "2026-11-02", "o relógio continua parado")

    def test_reabrir_numa_tela_de_mais_volta_nela_e_o_voltar_vai_ao_menu(self):
        self.reopen({"tab": "mais", "maisTela": "config", "maisAba": "aparencia"})
        self.assertEqual((self.text(".header h1"), self.text(".more-tab-row button.on").strip()), ("Configurações", "Aparência"))
        self.go_back()
        self.assertEqual((self.text(".header h1"), self.js("T.S.ui.maisTela")), ("Mais", ""))

    def test_quem_estava_numa_aba_antiga_de_mais_cai_no_lugar_novo(self):
        """Até a 1.25, Mais era em abas (maisAba): Dados, Integrações, Aparência e Opções viraram abas de Configurações;
        Bancos, Caixa e Invest, telas do menu."""
        for stale, screen, title, tab in (("dados", "config", "Configurações", "dados"), ("opcoes", "config", "Configurações", "opcoes"),
                                         ("invest", "invest", "Índices e oportunidades", "integracoes"), ("bancos", "bancos", "Bancos", "integracoes")):
            with self.subTest(stale):
                self.reopen({"tab": "mais", "maisAba": stale})
                u = self.js("T.S.ui")
                self.assertEqual((u["maisTela"], u["maisAba"], self.text(".header h1")), (screen, tab, title))
        self.reopen({"tab": "caixa", "maisAba": "aparencia"})
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.maisTela, T.S.ui.maisAba]"), ["caixa", "", "aparencia"], "fora de Mais, Mais abre no menu")

    def test_reabrir_descontar_ir_e_ocultar_bens_comecam_desligados(self):
        self.reopen({"tab": "investimentos", "gAnos": 10, "gIR": True, "gSemBens": True})
        self.assertEqual(self.js("[T.S.ui.gIR, T.S.ui.gSemBens, T.S.ui.gAnos]"), [False, False, 10])

# ---------------------------------------------------------------------------------------------------------------
class TestNoticeNumberConflict(MoreScreen):
    def other_device_saves(self):
        """Outro aparelho grava um banco a mais."""
        self.js("""T.api.save({ rev: T.S.d.rev, bancos: T.S.d.bancos.concat([{ id: 'b-lilas', nome: 'Banco Lilás', cor: '#B79BFF',
            contas: [{ id: 'k-lilas', pessoa: 'Carla', cartao: false, fechamento: 1, vencimento: 10 }] }]), investimentos: T.S.d.investimentos,
            ajustes: T.S.d.ajustes, exemplo: false, lancamentos: T.S.d.lancamentos, recorrencias: T.S.d.recorrencias, categorias: T.S.d.categorias }).then(() => true)""")

    def register_purple_bank(self):
        self.click("#nav .add")  # Com bancos, o + da barra (Novo banco) cria
        self.fill_in("#b-name", "Banco Roxo")
        self.click('[data-a="b-salvar"]:not([data-mais])')

    def test_conflito_ao_salvar_junta_os_dois(self):
        """Não é preciso salvar de novo (os outros casos no test_screen_two_devices)."""
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "bancos"})
        self.other_device_saves()
        self.register_purple_bank()
        self.assertEqual(self.wait_for_notice("Banco"), "Banco cadastrado")
        self.assertIsNone(self.sheet())
        self.assertEqual([b["nome"] for b in self.data()["bancos"]], ["Banco Azul", "Banco Verde", "Banco Lilás", "Banco Roxo"])
        self.assertIsNotNone(self.row(".bank-row", "Banco Lilás"), "a lista já mostra o que mudou")

    def test_erro_ao_salvar_avisa_e_nao_muda_nada(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.replace_api("save", "async () => { throw new Error('Sem conexão.'); }")
        self.click('#sensores [data-a="ajuste"][data-k="sensores"]')
        self.assertEqual(self.wait_for_notice("salvar"), "Não consegui salvar. Sem conexão.")
        self.assertFalse(self.data()["ajustes"]["sensores"])
        self.assertEqual(self.pg.get_attribute('#sensores [data-k="sensores"]', "aria-checked"), "false", "a chave continua desligada")

    def test_numeros_longos_cabem_nos_destaques_do_inicio(self):
        self.open_(base(bancos=BANKS, investimentos=[dict(INV_CDB, valor=987654321.98), INV_TES]))
        self.assertGreater(self.account(".hl-n"), 3)
        self.assertEqual(self.clipped(".hl-n"), [], "nenhum número cortado")

    def test_numeros_longos_cabem_na_carteira_sem_cobrir_o_nome(self):
        self.open_(base(bancos=BANKS, investimentos=[dict(INV_CDB, valor=987654321.98), INV_TES]), ui={"tab": "investimentos"})
        self.assertEqual(self.js("document.querySelector('.invest-value').textContent"), "R$ 987.654.321,98")
        self.assertEqual(self.clipped(".invest-value"), [])
        name, value = self.pg.locator(".invest .invest-name").first.bounding_box(), self.pg.locator(".invest .invest-value").first.bounding_box()
        self.assertLessEqual(name["x"] + name["width"], value["x"] + 1, "o nome termina antes do valor")

    def test_numeros_grandes_do_placar_nao_se_sobrepoem(self):
        # uma casa com muito dinheiro: 12 milhões investidos e 4,5 milhões em bens
        self.open_(base(bancos=BANKS, investimentos=[dict(INV_CDB, valor=12345678.9)]), assets=dict(ASSETS, hoje=4567890, n=300))
        cols = self.js("""[...document.querySelectorAll('.scoreboard-cols > div')].map(d => { const r = document.createRange(); r.selectNodeContents(d.querySelector('b'));
            const t = r.getBoundingClientRect(), c = d.getBoundingClientRect(); return [t.left, t.right, c.left, c.right]; })""")
        self.assertEqual(len(cols), 3)
        for k, (tl, tr, cl, cr) in enumerate(cols):
            self.assertGreaterEqual(tl, cl - 0.5, f"o número {k + 1} começa dentro da coluna")
            self.assertLessEqual(tr, cr + 0.5, f"o número {k + 1} termina dentro da coluna")
        self.assertLessEqual(self.js("document.querySelector('.scoreboard').scrollWidth"), self.js("document.querySelector('.scoreboard').clientWidth") + 1, "o placar cabe na tela")

    def test_os_dois_numeros_do_par_ficam_do_mesmo_tamanho_e_cabem(self):
        self.open_(base(bancos=BANKS, investimentos=[INV_CDB]), assets=dict(ASSETS, hoje=876543210.55, perde_ano=4321, n=1200))
        self.click('.hl-row[data-a="bens"]')
        self.assertEqual(self.sheet(), "Bens da casa")
        self.assertIn("Por categoria", self.sheet_text())
        self.js("(T.adjustTexts(), true)")
        self.assertEqual(self.clipped(".page-sheet .stat-duo b"), [])
        sizes = self.js("[...document.querySelectorAll('.page-sheet .stat-duo > div > b')].map(b => getComputedStyle(b).fontSize)")
        self.assertEqual(len(set(sizes)), 1, f"Hoje e Perdem por ano do mesmo tamanho ({sizes})")

if __name__ == "__main__":
    unittest.main()
