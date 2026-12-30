"""Tela: oportunidades de investimento (Mais › Invest) e o aviso no celular (Mais › Configurações › Opções), num
Chromium de verdade, sem servidor (a prévia, com as taxas de exemplo do oport_demo). Confere as famílias com o alvo ao
lado, as melhores taxas, o "No alvo", o equivalente em CDB, a comparação com os seus investimentos, quanto rende (em
destaque), as ofertas dos bancos cadastrados (só com a IA; a página pronta pelo nome ou a do banco), o Conferir agora, o horário com o Testar ao lado e quem recebe, como no ResolvIA, e o toque no aviso.
Os cálculos (equivalente, passes_target, compare_mine) são conferidos contra o calc.py em tests/test_screen.py.
Dados inventados (Ana, Beto, Banco Sol, Banco Azul, taxas de exemplo)."""
import unittest

from tests.base import import_server
from tests.screen_base import base, BANKS
from tests.test_screen_more import MoreScreen

INVS = [{"id": "i1", "nome": "CDB Lua 2028", "banco": "b-azul", "valor": 5000, "indexador": "cdi_pct", "taxa": 104, "tipo": "cdb", "data_valor": "2026-11-01", "titular": "meu"},
        {"id": "i2", "nome": "Tesouro IPCA+ 2035", "banco": "b-verde", "valor": 3000, "indexador": "ipca_mais", "taxa": 6.2, "tipo": "tesouro", "data_valor": "2026-11-01", "titular": "meu"},
        {"id": "i3", "nome": "Da Carla", "banco": "b-verde", "valor": 900, "indexador": "cdi_pct", "taxa": 200, "tipo": "cdb", "data_valor": "2026-11-01", "titular": "terceiros", "terceiro": "Carla"}]
PAGE = "https://www.bancosol.exemplo/investimentos"
INVEST = {"tab": "mais", "maisTela": "invest"}
# o banco com a página de ofertas (na prévia, cada banco com página dá três ofertas inventadas do Banco Sol)
SUN = {"id": "b-sol", "nome": "Banco Sol", "cor": "#FFA23E", "ofertas": PAGE, "contas": [{"id": "k-sol", "pessoa": "Ana", "cartao": False, "fechamento": 1, "vencimento": 10}]}
OPTIONS = {"tab": "mais", "maisTela": "config", "maisAba": "opcoes"}


class OpportunityScreen(MoreScreen):
    def open_invest(self, sunshine=False, **aj):
        self.open_(base(bancos=BANKS + ([SUN] if sunshine else []), investimentos=INVS, ajustes=dict({"corrigir": True}, **aj)), ui=INVEST)
        self.pg.wait_for_selector("#oportunidades .op-row")

    def group(self, g):
        """[(nome, taxa, o que vem embaixo da taxa, quanto rende perto do seu melhor, no alvo)] de uma família."""
        return self.js("""[...document.querySelectorAll(`#oportunidades .op-group[data-grupo="${a}"] .op-row`)].map(r => [
            r.querySelector('.op-t b').textContent, r.querySelector('.op-v b').textContent,
            (r.querySelector('.op-v small') || {}).textContent || '', (r.querySelector('.op-difference') || {}).textContent || '',
            r.classList.contains('exceeds')])""", g)


class TestCard(OpportunityScreen):
    def test_as_tres_familias_com_as_melhores_taxas(self):
        self.open_invest()
        self.assertEqual(self.text("#oportunidades h2"), "Oportunidades")
        self.assertEqual(self.texts("#oportunidades .op-group-h > b"), ["Pós-fixado", "Prefixado", "IPCA+"])
        self.assertEqual(self.group("pos"), [["Tesouro Selic 2031", "Selic + 0,09%", "101,5% do CDI", "R$ 28 a menos que o seu melhor", False],
                                             ["Tesouro Reserva 2036", "Selic", "100,7% do CDI", "R$ 37 a menos que o seu melhor", False]],
                         "perto do seu CDB de 104% (o de terceiros, de 200%, não conta como seu)")
        self.assertEqual(self.group("pre"), [["Tesouro Prefixado 2032", "13,71% ao ano", "", "", False],
                                             ["Tesouro Prefixado 2029", "13,42% ao ano", "", "", False]], "sem prefixado seu: sem comparação")
        self.assertEqual([r[0] for r in self.group("ipca")], ["Tesouro IPCA+ 2032", "Tesouro IPCA+ 2040", "Tesouro IPCA+ com Juros Semestrais 2045"])
        self.assertTrue(self.group("ipca")[0][3].endswith("a mais que o seu melhor"))
        self.assertIn("Tesouro Direto: taxas de hoje", self.text("#oportunidades .tip-when"))
        # Com as taxas de hoje, a bolinha verde (a dos Índices de mercado), sem o relógio
        self.assertIn("ok", self.pg.get_attribute("#oportunidades .td-st", "class"))
        self.assertEqual(self.js("getComputedStyle(document.querySelector('#oportunidades .td-st .pt')).backgroundColor"),
                         self.js("(() => { const d = document.createElement('i'); d.style.background = 'var(--good)'; document.querySelector('#oportunidades').append(d); "
                                 "const c = getComputedStyle(d).backgroundColor; d.remove(); return c; })()"))
        self.assertEqual(self.account("#oportunidades .op-nota"), 0, "1.140.0: sem o «Não é recomendação»")

    def test_alvo_marca_o_que_passou_e_fica_guardado(self):
        self.open_invest(op_ipca=6.88)
        self.assertEqual([r[4] for r in self.group("ipca")], [True, True, False], "igual ao alvo também passa")
        self.assertEqual(self.pg.input_value('[data-op-alvo="op_ipca"]'), "6,88")
        self.pg.fill('[data-op-alvo="op_pre"]', "13,5")
        self.pg.locator('[data-op-alvo="op_pre"]').dispatch_event("change")
        self.wait()
        self.assertEqual(self.data()["ajustes"]["op_pre"], 13.5)
        self.assertEqual([r[4] for r in self.group("pre")], [True, False])
        self.assertEqual(self.wait_for_notice("Alvo salvo"), "Alvo salvo")
        self.pg.fill('[data-op-alvo="op_pre"]', "")
        self.pg.locator('[data-op-alvo="op_pre"]').dispatch_event("change")
        self.wait()
        self.assertIsNone(self.data()["ajustes"]["op_pre"], "vazio: sem alvo")

    def test_alvo_fora_do_que_faz_sentido_volta(self):
        self.open_invest(op_cdi=110)
        self.pg.fill('[data-op-alvo="op_cdi"]', "900")
        self.pg.locator('[data-op-alvo="op_cdi"]').dispatch_event("change")
        self.assertEqual(self.wait_for_notice("Use um número"), "Use um número de 50 a 300.")
        self.assertEqual((self.pg.input_value('[data-op-alvo="op_cdi"]'), self.data()["ajustes"]["op_cdi"]), ("110", 110))
        self.pg.fill('[data-op-alvo="op_cdi"]', "abc")
        self.pg.locator('[data-op-alvo="op_cdi"]').dispatch_event("change")
        self.assertEqual(self.data()["ajustes"]["op_cdi"], 110)

    def test_ver_mais_e_ver_menos(self):
        self.open_invest()
        self.assertEqual(self.account("#oportunidades .op-all"), 0, "nenhuma família com mais de 3")
        self.open_invest(sunshine=True)
        self.assertEqual(self.text("#oportunidades .op-all"), "Ver mais 2")
        self.click('#oportunidades [data-a="op-todas"]')
        self.assertEqual(len(self.group("pos")), 5)
        self.assertEqual(self.text("#oportunidades .op-all"), "Ver menos")

    def test_1_131_os_grupos_fecham_com_abrir_e_fechar_tudo(self):
        # os grupos das Oportunidades fecham, com o Abrir tudo e o Fechar tudo
        self.open_invest()
        self.assertEqual(self.texts("#oportunidades .op-group-h > span"), ["2 ofertas", "2 ofertas", "3 ofertas"])
        self.click('#oportunidades [data-a="op-grupo"][data-v="pre"]')
        self.assertEqual(self.group("pre"), [], "fechado, sem as linhas")
        self.assertEqual(self.pg.get_attribute('#oportunidades [data-v="pre"]', "aria-expanded"), "false")
        self.assertEqual(len(self.group("pos")), 2, "os outros continuam abertos")
        # O Abrir tudo no título do cartão, à direita (numa tela estreita, só o ícone: o nome no aria-label)
        self.assertEqual(self.account("#oportunidades > .more-head > .fold-all-button.dt-rot"), 1)
        self.assertEqual(self.pg.get_attribute("#oportunidades .fold-all-button", "aria-label"), "Fechar tudo")
        self.click("#oportunidades .fold-all-button")
        self.pg.wait_for_function("document.querySelectorAll('#oportunidades .op-row').length === 0")
        self.assertEqual(self.pg.get_attribute("#oportunidades .fold-all-button", "aria-label"), "Abrir tudo")
        self.assertEqual(self.js("document.querySelector('#oportunidades').classList.contains('folded')"), False, "o toque no botão não fecha o cartão")
        self.click("#oportunidades .fold-all-button")
        self.pg.wait_for_function("document.querySelectorAll('#oportunidades .op-group.is-closed').length === 0")
        self.assertEqual(len(self.group("ipca")), 3)

    def test_1_131_o_x_tira_o_alvo(self):
        # um X para limpar o alvo
        self.open_invest(op_pre=13.5)
        self.assertEqual(self.account('#oportunidades .op-target-x'), 1, "só no grupo com alvo")
        self.click('#oportunidades [data-a="op-alvo-limpar"][data-k="op_pre"]')
        self.wait()
        self.assertIsNone(self.data()["ajustes"]["op_pre"])
        self.assertEqual(self.wait_for_notice("Alvo tirado"), "Alvo tirado")
        self.assertEqual(self.account('#oportunidades .op-target-x'), 0)
        self.assertEqual(self.pg.input_value('[data-op-alvo="op_pre"]'), "")

    def test_ofertas_das_paginas_com_o_equivalente_em_cdb(self):
        self.open_invest(sunshine=True, op_cdi=110)
        pos = self.group("pos")
        self.assertEqual(pos[0][:3] + pos[0][4:], ["CDB Banco Sol", "118% do CDI", "", True])
        self.assertTrue(pos[0][3].endswith("a mais que o seu melhor"))
        self.assertEqual(pos[1][:3], ["LCA Banco Sol", "94% do CDI", "como CDB de 113,9%"], "isenta: a LCA de 94% vale um CDB de 113,9% (IR de 17,5% até o vencimento)")
        self.assertIn("bancosol.exemplo · vence 06/11/2028", self.row("#oportunidades .op-row", "CDB Banco Sol"))
        self.assertEqual(self.text("#oportunidades .op-banks"), "Ofertas dos seus bancos: Banco Sol (3 ofertas).")
        self.assertEqual(self.text("#oportunidades .op-none"), "Sem página de ofertas: Banco Azul, Banco Verde.")
        cx = self.group("pos")[2]
        self.assertEqual(cx[:2], ["Caixinha (Banco Sol)", "112% do CDI"])
        self.assertIn("liquidez diária · clientes Sol Mais", self.row("#oportunidades .op-row", "Caixinha"), "a condição da taxa")

    def search(self, status="ok", offers=True):
        """O que o servidor devolve com a busca na internet (a prévia não busca: o teste põe na resposta)."""
        self.js("""(T.api._oport0 = T.api._oport0 || T.api.oportunidades, T.api.oportunidades = async () => { const r = T.oportDemo();
            if (a.ofertas) r.ofertas.push({ id: 'of:busca1', nome: 'CDB Banco Lua', origem: 'busca', fonte: 'noticias.exemplo', url: 'https://noticias.exemplo/vitrine',
              produto: 'cdb', emissor: 'Banco Lua', banco: 'Banco Azul', indexador: 'cdi_pct', taxa: 121, vencimento: '2028-12-01',
              liquidez: 'vencimento', minimo: 1000, data: '2026-11-01', trecho: 'CDB Banco Lua 121% do CDI' });
            r.busca = { status: a.status, em: new Date().toISOString(), bancos: [{ banco: 'Banco Azul', ofertas: a.ofertas ? 1 : 0 }, { banco: 'Banco Verde', ofertas: 0 }] };
            return r; }, true)""", {"status": status, "ofertas": offers})
        self.addCleanup(lambda: self.js("(T.api.oportunidades = T.api._oport0, true)"))

    def test_1_141_ofertas_pela_busca_na_internet(self):
        """Os bancos sem página vão para a busca na internet; a linha diz quantas cada um teve, e a oferta diz de qual banco e onde foi vista."""
        self.search()
        self.open_invest()
        self.assertEqual(self.text("#oportunidades .op-search"), "Pela busca na internet: Banco Azul (1 oferta), Banco Verde (nenhuma oferta).")
        self.assertEqual(self.account("#oportunidades .op-none"), 0, "no lugar do Sem página de ofertas")
        self.assertEqual(self.group("pos")[0][:2], ["CDB Banco Lua", "121% do CDI"])
        self.assertIn("Banco Azul · vista em noticias.exemplo, 01/11/2026 · vence 01/12/2028", self.row("#oportunidades .op-row", "CDB Banco Lua"))
        self.click('#oportunidades .op-search [data-a="banco"]')
        self.assertEqual(self.sheet(), "Editar banco", "o nome abre o banco")
        self.go_back()

    def test_1_141_a_busca_que_nao_deu(self):
        for st, sentence in (("sem_busca", "A IA escolhida para pesquisar não busca na internet. Escolha outra em Mais › Configurações › Integrações."),
                          ("erro_ia", "A IA não respondeu."), ("nao_confere", "As taxas achadas não bateram com as páginas."), ("sem_ofertas", "Nenhuma oferta achada.")):
            self.search(st, False)
            self.open_invest()
            self.assertEqual(self.text("#oportunidades .op-search"), "Pela busca na internet: Banco Azul, Banco Verde. " + sentence)
            self.assertEqual("error" in self.pg.get_attribute("#oportunidades .op-search", "class"), st in ("sem_busca", "erro_ia"))
        self.search("pendente", False)
        self.open_invest()
        self.assertEqual(self.text("#oportunidades .op-search"), "Pela busca na internet: Banco Azul, Banco Verde.")

    def test_a_page_that_needs_a_browser(self):
        self.open_invest()
        self.assertEqual(self.account("#oportunidades .op-nav"), 0)
        self.js("(T.api._oport1 = T.api.oportunidades, T.api.oportunidades = async (...a) => ({ ...await T.api._oport1(...a), navegador: true }), true)")
        self.addCleanup(lambda: self.js("(T.api.oportunidades = T.api._oport1, true)"))
        self.open_invest()
        self.assertIn("ligue o Leitor de página no CorrerIA, em Mais › Configurações › Integrações.", self.text("#oportunidades .op-nav"))

    def test_sem_alvo_vale_o_que_rende_mais_que_os_seus(self):
        self.open_invest(sunshine=True)
        pos = self.group("pos")
        self.assertEqual([(r[0], r[4]) for r in pos], [("CDB Banco Sol", True), ("LCA Banco Sol", True), ("Caixinha (Banco Sol)", True)],
                         "acima do seu CDB de 104%")
        self.assertIn("Melhor que os seus", self.row("#oportunidades .op-row.exceeds", "CDB Banco Sol"))
        self.assertEqual([r[4] for r in self.group("ipca")], [True, True, True], "acima do seu IPCA + 6,20%")
        self.assertEqual([r[4] for r in self.group("pre")], [False, False], "sem prefixado seu: nada")
        self.assertIn("Sem alvo, vale o que render mais que os seus.", self.text("#oportunidades .panel-intro"))

    def test_as_ofertas_vem_dos_bancos(self):
        nubank = {"id": "b-nu", "nome": "Nubank", "cor": "#8A05BE", "contas": [{"id": "k-nu", "pessoa": "Ana", "cartao": False, "fechamento": 1, "vencimento": 10}]}
        self.open_(base(bancos=[nubank, BANKS[0]], investimentos=INVS, ajustes={"corrigir": True}), ui=INVEST)
        self.pg.wait_for_selector("#oportunidades .op-row")
        self.assertEqual(self.account("#op-url, #oportunidades .op-sug, #oportunidades .op-pag"), 0, "sem lista de páginas para pôr à mão")
        self.assertEqual(self.text("#oportunidades .op-banks"), "Ofertas dos seus bancos: Nubank (3 ofertas).", "a página pronta do Nubank, pelo nome")
        self.assertEqual(self.text("#oportunidades .op-none"), "Sem página de ofertas: Banco Azul.")
        self.assertTrue(self.text("#oportunidades .panel-intro").startswith("Taxas de hoje do Tesouro Direto e dos seus bancos, perto"))
        # o banco sem página abre o formulário dele, com o campo da página
        self.click('#oportunidades .op-none [data-a="banco"]')
        self.assertEqual(self.sheet(), "Editar banco")
        self.assertEqual(self.pg.get_attribute("#b-offers", "placeholder"), "https://…")
        self.fill_in("#b-offers", "não é endereço")
        self.click('#sheets [data-a="b-salvar"]:not([data-mais])')
        self.assertEqual(self.text("#sheets .form-field .msg-error"), "Use o endereço da página, começando com https://")
        self.fill_in("#b-offers", "bancoazul.exemplo/cdb")
        self.click('#sheets [data-a="b-salvar"]:not([data-mais])')
        self.wait()
        self.assertIsNone(self.sheet())
        self.assertEqual(self.data()["bancos"][1]["ofertas"], "https://bancoazul.exemplo/cdb", "o https:// entra sozinho")
        self.pg.wait_for_function("() => (document.querySelector('#oportunidades .op-banks') || {}).textContent.includes('Banco Azul (3')")
        self.assertEqual(self.text("#oportunidades .op-banks"), "Ofertas dos seus bancos: Nubank (3 ofertas), Banco Azul (3 ofertas).")
        self.assertEqual(self.account("#oportunidades .op-none"), 0)
        # no Nubank, a página é a pronta
        self.js("(T.openBank('b-nu'), true)")
        self.assertEqual(self.pg.get_attribute("#b-offers", "placeholder"), "Automática: nubank.com.br")
        self.go_back()
        self.open_(base(bancos=[nubank], ajustes={"corrigir": True, "ia": False}), ui={"tab": "mais", "maisTela": "bancos"})
        self.js("(T.openBank('b-nu'), true)")
        self.assertEqual(self.account("#b-offers"), 0, "sem a IA, sem o campo")

    def test_igual_ao_servidor(self):
        import_server()  # com a tabela dos bancos
        from services import rate_opportunities as O
        names = ["Nubank", "Nu", "NuBank Ultravioleta", "Banco Inter", "inter", "Mercado Pago", "PagSeguro", "Pag Bank", "Interamericano", "Banco Coral", "Nuvem", ""]
        self.open_invest()
        self.assertEqual(self.js("a.map(n => T.readyPage(n))", names), [O.ready_page(n) for n in names])
        d = {"bancos": [{"id": "b1", "nome": "Nubank"}, {"id": "b2", "nome": "Banco Coral", "ofertas": "https://bancocoral.exemplo/cdb"}, {"id": "b3", "nome": "Banco Lua"},
                        {"id": "b4", "nome": "Nu Pagamentos"}, {"id": "b5", "nome": "Inter", "ofertas": "ftp://inter.co"}, {"id": "b6", "nome": " "}]}
        js = self.js("T.bankPages(a)", d)
        py = O.pages_of_banks(d)
        self.assertEqual((js["paginas"], [b["nome"] for b in js["sem"]]), py)

    def test_quanto_rende_e_o_nivel_no_banco_da_oferta(self):
        banks = [dict(BANKS[0]), {"id": "b-sol", "nome": "Banco Sol", "cor": "#FFA23E", "ofertas": PAGE, "contas": [
            {"id": "k-sol", "pessoa": "Ana", "cartao": False, "fechamento": 1, "vencimento": 10, "meta_nivel": "Black", "meta_valor": 50000}]}]
        self.open_(base(bancos=banks, investimentos=INVS, ajustes={"corrigir": True}), ui=INVEST)
        self.pg.wait_for_selector("#oportunidades .op-row")
        self.assertEqual(self.pg.input_value("[data-op-simular]"), "10.000")
        cdb = self.row("#oportunidades .op-row", "CDB Banco Sol")
        # 118% do CDI de 13,65% = 16,107% ao ano; menos 17,5% de IR = R$ 1.329 em 1 ano; o seu CDB de 104% renderia R$ 1.171
        self.assertEqual(self.js("[...document.querySelectorAll('#oportunidades .op-row')].filter(r => r.textContent.includes('CDB Banco Sol')).map(r => [...r.querySelectorAll('.op-gain > *')].map(e => [e.textContent, e.className]))[0]"),
                         [["+R$ 1.329", ""], ["em 1 ano com R$ 10 mil", ""], ["R$ 158 a mais que o seu melhor", "op-difference more-screen"]],
                         "o rendimento em destaque; a diferença para o seu melhor embaixo, em verde quando é a mais")
        self.assertEqual(self.js("(() => { const r = [...document.querySelectorAll('#oportunidades .op-row')].find(r => r.textContent.includes('CDB Banco Sol')); "
                                 "const g = r.querySelector('.op-gain'), b = g.querySelector('b'); return [Math.round(g.getBoundingClientRect().width) === Math.round(r.getBoundingClientRect().width), "
                                 "getComputedStyle(b).color === getComputedStyle(r.querySelector('.op-difference')).color, getComputedStyle(b).color !== getComputedStyle(g.querySelector('span')).color]; })()"),
                         [True, True, True], "na largura toda da linha, na cor de destaque")
        self.assertEqual(self.js("[...document.querySelectorAll('#oportunidades .op-difference')].map(e => e.textContent.includes('a mais') === e.classList.contains('more-screen'))"
                                 ".every(Boolean)"), True, "em verde só o que rende a mais")
        self.assertIn("Faltam R$ 50 mil para o Black no Banco Sol", cdb, "a oferta é do banco onde você tem uma meta de nível")
        self.assertNotIn("Faltam", self.row("#oportunidades .op-row", "Tesouro Prefixado 2032"), "no Tesouro, não")
        self.pg.fill("[data-op-simular]", "50.000")
        self.pg.locator("[data-op-simular]").dispatch_event("change")
        self.wait()
        self.assertEqual(self.data()["ajustes"]["op_simular"], 50000)
        self.assertIn("+R$ 6.644 em 1 ano com R$ 50 mil", self.row("#oportunidades .op-row", "CDB Banco Sol"))
        self.pg.fill("[data-op-simular]", "5")
        self.pg.locator("[data-op-simular]").dispatch_event("change")
        self.assertEqual(self.wait_for_notice("Use um valor"), "Use um valor a partir de R$ 100.")
        self.assertEqual(self.data()["ajustes"]["op_simular"], 50000)

    def test_com_a_ia_desligada_so_o_tesouro(self):
        self.open_invest(sunshine=True, ia=False)
        self.assertEqual(self.account("#oportunidades .op-banks, #oportunidades .op-none"), 0)
        self.assertNotIn("Banco Sol", self.text("#oportunidades"))
        self.assertTrue(self.text("#oportunidades .panel-intro").startswith("Taxas de hoje do Tesouro Direto, perto"))


class TestPages(OpportunityScreen):
    def test_conferir_agora_busca_tudo(self):
        self.open_invest()
        self.js("(window.__f = [], true)")
        self.replace_api("oportCheck", "async f => { window.__f.push(f); return T.oportDemo(); }".replace("T.", "window.GERENCIA_TESTE."))
        self.click('#oportunidades [data-a="op-conferir"]')
        self.pg.wait_for_function("() => window.__f.length === 1")
        self.assertEqual(self.js("window.__f"), [True])
        self.replace_api("oportunidades", "async () => ({ titulos: [], ofertas: [], paginas: [], tesouro: { erro: 'Não consegui ler as taxas do Tesouro Direto.', dia: '2026-10-30' }, conferindo: false })")
        self.js("(T.S.oport = undefined, T.render(), true)")
        self.pg.wait_for_function("() => (document.querySelector('#oportunidades .tip-when') || {}).textContent.includes('Não consegui')")
        self.assertEqual(self.text("#oportunidades .tip-when"), "Não consegui ler as taxas do Tesouro Direto. Taxas de 30/10/2026.")
        self.assertIn("error", self.pg.get_attribute("#oportunidades .tip-when", "class"))
        self.assertEqual(self.js("document.querySelectorAll('#oportunidades .td-st .pt').length"), 0, "no erro, o alerta no lugar da bolinha")


    def test_1_164_conferindo_o_banco_da_vez(self):
        """Conferindo, o passo da vez (o Tesouro, um banco, a busca), «2 de 3» e a barra, antes do Conferir agora."""
        self.open_invest()
        self.replace_api("oportunidades", "async () => Object.assign(window.GERENCIA_TESTE.oportDemo(), { conferindo: true, progresso: { atual: 'Banco Sol', feitos: 1, total: 3 } })")
        self.js("(T.S.oport = undefined, T.render(), true)")
        self.pg.wait_for_function("() => !!document.querySelector('#oportunidades .confirm-progress')")
        r = self.js("""(() => { const p = document.querySelector('#oportunidades .confirm-progress'); return [p.querySelector('p').textContent, p.querySelector('.program').getAttribute('aria-valuenow'),
            p.nextElementSibling && p.nextElementSibling.dataset.a]; })()""")
        self.assertEqual([" ".join(r[0].split())] + r[1:], ["Conferindo Banco Sol · 2 de 3", "33", "op-conferir"])


class TestOpportunitiesDisabled(OpportunityScreen):
    """Buscar as oportunidades, nas Opções, desliga o cartão do Invest, o aviso no celular e as assinaturas em promoção."""
    def test_desligar_some_do_invest_e_do_aviso(self):
        self.open_(base(bancos=BANKS, ajustes={"op_aviso": True}), ui=OPTIONS)
        self.assertIn("Buscar as oportunidades", self.text("#op-oport"))
        self.assertEqual(self.account('#op-oport [data-k="op_aviso"]'), 1)
        self.assertEqual(self.account("#op-oport [data-op-hora]"), 1)
        self.click('#op-oport [data-a="ajuste"][data-k="oportunidades"]')
        self.wait()
        self.assertFalse(self.data()["ajustes"]["oportunidades"])
        self.assertEqual(self.account('#op-oport [data-k="op_aviso"]'), 0, "o aviso some junto")
        self.assertEqual(self.account("#op-oport [data-op-hora]"), 0)
        self.go_to_more("invest")
        self.assertEqual(self.account("#oportunidades"), 0, "o cartão sai do Invest")
        self.assertEqual(self.account("#indices"), 1)

    def test_sem_a_ia_so_o_tesouro(self):
        self.open_(base(bancos=BANKS, ajustes={"ia": False}), ui=OPTIONS)
        t = self.text('#op-oport')
        self.assertIn("As taxas do Tesouro Direto, com o GerencIA aberto", t)
        self.assertNotIn("assinaturas em promoção, com", t)


class TestPhoneNotice(OpportunityScreen):
    def test_ligar_comeca_com_quem_esta_usando(self):
        self.open_(base(bancos=BANKS), ui=OPTIONS)
        self.assertEqual(self.text("#op-oport h2"), "Oportunidades")
        self.assertIn("As oportunidades que passam, no horário.", self.text("#op-oport"))
        self.assertEqual(self.account("#op-time"), 0)
        self.click('#op-oport [data-a="ajuste"][data-k="op_aviso"]')
        self.wait()
        self.pg.wait_for_function("() => (window.GERENCIA_TESTE.S.d.ajustes.op_para || []).length === 1")
        a = self.data()["ajustes"]
        self.assertEqual((a["op_aviso"], a["op_para"]), (True, ["person.ana"]))
        self.pg.wait_for_selector("#op-oport .who-p")
        self.assertEqual(self.pg.input_value("#op-time"), "10:00")
        self.assertEqual(self.text('#op-oport [data-a="op-testar"]'), "Testar no meu celular", "o mesmo nome dos outros avisos (padrão da família)")
        self.assertEqual(self.js("[...document.querySelectorAll('#op-oport .op-time-l > div > label')].map(l => l.textContent)"), ["Horário", "A cada"], "lado a lado")
        # O que a seção faz fica no começo dela (antes, uma nota no fim do aviso)
        self.assertEqual(" ".join(self.text("#op-oport .panel-intro").split()), "Avisa quando um investimento chega ao alvo ou, sem alvo, rende mais que os seus, e as assinaturas em promoção. Os alvos ficam em Mais › Índices e oportunidades.")
        self.assertEqual(self.account("#op-oport .sub-box .note-text"), 0, "sem a nota no quadro do aviso")
        self.assertEqual(self.pg.input_value("#op-days"), "1")

    def test_horario_quem_recebe_e_testar(self):
        self.open_(base(bancos=BANKS, ajustes={"op_aviso": True, "op_para": ["person.ana"], "op_cdi": 120}), ui=OPTIONS)
        self.pg.wait_for_selector("#op-oport .who-p")
        self.pg.fill("#op-days", "3")
        self.pg.locator("#op-days").dispatch_event("change")
        self.wait()
        self.assertEqual(self.data()["ajustes"]["op_dias"], 3)
        self.assertIn("As oportunidades que passam, a cada 3 dias, no horário.", self.text("#op-oport"))
        self.assertEqual(self.text("#op-oport .op-days > span"), "dias")
        self.pg.fill("#op-days", "90")
        self.pg.locator("#op-days").dispatch_event("change")
        self.assertEqual(self.wait_for_notice("Use de 1"), "Use de 1 a 30 dias.")
        self.assertEqual((self.pg.input_value("#op-days"), self.data()["ajustes"]["op_dias"]), ("3", 3))
        # (era um campo de hora do celular, com AM/PM; agora é a caixa de seleção do app, de meia em meia hora)
        self.assertEqual(self.js("document.querySelector('#op-time').tagName"), "SELECT")
        self.assertEqual(self.js("[...document.querySelector('#op-time').options].map(o => o.value).slice(0, 3)"), ["00:00", "00:30", "01:00"])
        self.pg.select_option("#op-time", "08:30")
        self.wait()
        self.assertEqual(self.data()["ajustes"]["op_hora"], "08:30")
        self.click('#op-oport [data-a="aviso-pessoa"][data-v="person.beto"]')
        self.wait()
        self.assertEqual(self.data()["ajustes"]["op_para"], ["person.ana", "person.beto"])
        # os botões das pessoas e o A cada do mesmo tamanho (o A cada, do tamanho do Horário)
        self.assertEqual(len(set(self.js("[...document.querySelectorAll('#op-oport .who-p')].map(b => Math.round(b.getBoundingClientRect().width))"))), 1)
        self.assertEqual(self.js("Math.round(document.querySelector('#op-days').closest('.op-days').getBoundingClientRect().width) === Math.round(document.querySelector('#op-time').getBoundingClientRect().width)"), True)
        self.click('#op-oport [data-a="op-testar"]')
        self.assertEqual(self.wait_for_notice("prévia"), "Na prévia o aviso não é enviado.")
        self.replace_api("oportTest", "async () => ({ enviados: 1, passam: 0 })")
        self.click('#op-oport [data-a="op-testar"]')
        self.assertEqual(self.wait_for_notice("celular"), "Aviso enviado para o seu celular (nada no alvo agora).")

    def test_escolher_o_alvo_leva_para_mais_invest(self):
        self.open_(base(bancos=BANKS, ajustes={"op_aviso": True, "op_para": ["person.ana"]}), ui=OPTIONS)
        self.click('#op-oport [data-a="tab"][data-ancora="oportunidades"]')
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.maisTela]"), ["mais", "invest"])
        self.pg.wait_for_selector("#oportunidades")

    def test_o_toque_no_aviso_abre_as_oportunidades(self):
        self.open_(base(bancos=BANKS), ui={"tab": "inicio"})
        self.js("(T.HA_ROUTE = '/oportunidades', T.goToHARoute(), true)")
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.maisTela]"), ["mais", "invest"])
        self.pg.wait_for_selector("#oportunidades")
        self.js("(T.HA_ROUTE = '/outra', T.goToHARoute(), true)")
        self.assertEqual(self.js("T.S.ui.maisTela"), "invest", "outro caminho não muda nada")
        # Os avisos do GerencIA no Agora do CronologIA abrem o Início ou os Benefícios
        self.js("(T.HA_ROUTE = '/beneficios', T.goToHARoute(), true)")
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.maisTela]"), ["mais", "beneficios"])
        self.js("(T.HA_ROUTE = '/agora', T.goToHARoute(), true)")
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.maisTela]"), ["inicio", ""])

    def test_cada_caminho_do_painel_fecha_a_janela_e_abre_a_sua_tela(self):
        """O caminho que chega pelo painel (o toque num aviso, a aba nova da barra lateral) fecha a janela aberta e abre a
        tela dele; /banco/<id> e /pessoa/<nome> abrem a carteira só com o que é daquele banco ou daquela pessoa."""
        invs = [{"id": "i1", "nome": "CDB Azul", "banco": "b-azul", "tipo": "cdb", "valor": 1000, "data_valor": "2026-11-02",
                 "indexador": "parado", "taxa": 0, "liquidez": "diaria", "titular": "meu"},
                {"id": "i2", "nome": "Poupança do Beto", "banco": "b-verde", "tipo": "poupanca", "valor": 500, "data_valor": "2026-11-02",
                 "indexador": "parado", "taxa": 0, "liquidez": "diaria", "titular": "terceiros", "terceiro": "Beto"}]
        self.open_(base(bancos=BANKS, investimentos=invs), ui={"tab": "inicio"})
        names = lambda: self.texts('#app .invest:not(.invest-ro) .invest-name')  # noqa: E731
        go_to = self.go_path
        # as telas de Mais (sem janela aberta: com ela, veja o teste abaixo)
        self.assertEqual(go_to("/relatorio", dialog=False), ["mais", "relatorio"])
        self.assertEqual(go_to("/relatorio-oportunidades", dialog=False), ["mais", "relatorio"])  # A aba do Relatório
        self.assertEqual(self.js("T.S.ui.relAba"), "ob")
        self.assertEqual(go_to("/relatorio", dialog=False), ["mais", "relatorio"])
        self.assertEqual(self.js("T.S.ui.relAba"), "patrimonio", "o /relatorio abre o de patrimônio")
        self.assertEqual(go_to("/promocoes", dialog=False), ["mais", "beneficios"])
        # as outras, com uma janela aberta
        self.assertEqual(go_to("/caixa"), ["caixa", ""])
        self.assertEqual(go_to("/mais"), ["mais", ""])
        self.assertEqual(go_to("/agora"), ["inicio", ""])
        self.assertEqual(go_to("/investimentos"), ["investimentos", ""])
        self.assertEqual(sorted(names()), ["CDB Azul", "Poupança do Beto"])
        self.assertEqual(go_to("/banco/b-azul"), ["investimentos", ""])
        self.assertEqual(names(), ["CDB Azul"], "só o do Banco Azul")
        self.assertEqual(go_to("/pessoa/Beto"), ["investimentos", ""])
        self.assertEqual(names(), ["Poupança do Beto"], "só o do Beto")
        self.assertEqual(go_to("/buscar"), ["investimentos", ""])
        self.assertEqual(sorted(names()), ["CDB Azul", "Poupança do Beto"], "o Buscar procura em todos")
        # um nome com % que não decodifica fica como veio (nenhum investimento dessa pessoa)
        self.assertEqual(go_to("/pessoa/Ana%"), ["investimentos", ""])
        self.assertEqual(self.js("[T.S.ui.filtro, T.S.ui.pessoa]"), ["terc", "Ana%"])
        self.assertEqual(names(), [])

    def go_path(self, full_path, dialog=True):
        """O caminho chega pelo painel (com uma janela aberta, o Adicionar, se janela); devolve [aba, tela de Mais]."""
        if dialog:
            self.click('#nav [data-a="novo"]')
            self.assertIsNotNone(self.sheet(), full_path)
        self.js("(T.HA_ROUTE = a, T.goToHARoute(), true)", full_path)
        self.wait()
        self.pg.wait_for_timeout(100)  # o Voltar que fecha a janela chega depois
        self.wait()
        self.assertIsNone(self.sheet(), full_path + ": nenhuma janela aberta")
        return self.js("[T.S.ui.tab, T.S.ui.maisTela]")

    def test_caminho_de_uma_tela_de_mais_com_uma_janela_aberta(self):
        """Com uma janela aberta, o caminho de uma tela de Mais fecha a janela e fica na tela; antes, o
        Voltar da janela chegava depois do pushState da tela e o popstate devolvia a pessoa para o Agora."""
        self.open_(base(bancos=BANKS), ui={"tab": "inicio"})
        for full_path, screen in (("/oportunidades", "invest"), ("/beneficios", "beneficios"), ("/relatorio", "relatorio"),
                              ("/relatorio-oportunidades", "relatorio")):
            self.go_to("inicio")
            self.assertEqual(self.go_path(full_path), ["mais", screen], full_path)
            self.pg.wait_for_timeout(300)
            self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.maisTela, history.state && history.state.tela]"), ["mais", screen, screen],
                             full_path + ": a tela continua, com a entrada dela no histórico")
        self.go_back()
        self.assertEqual(self.js("T.S.ui.maisTela"), "", "o Voltar do celular sai da tela de Mais")

    def test_menu_mais_fala_das_oportunidades(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais"})
        self.assertEqual(self.row(".menu-row", "Índices"), "Índices e oportunidades O CDI e a Selic, onde investir e como economizar.")


if __name__ == "__main__":
    unittest.main()


class TestEqualFields1140(OpportunityScreen):
    """O Simular com e o Alvo de cada família com a mesma largura, com ou sem alvo (o X dentro do campo), no celular estreito, no de sempre e no
    computador, sem passar do cartão."""
    def measure(self):
        return self.js("""(() => { const card = document.querySelector('#oportunidades').getBoundingClientRect();
          return [...document.querySelectorAll('#oportunidades .op-yes .prefix, #oportunidades .op-target .prefix')].map(p => {
            const r = p.getBoundingClientRect(), i = p.querySelector('input');
            return [Math.round(r.width), r.left >= card.left - 0.5 && r.right <= card.right + 0.5, i.scrollWidth <= i.clientWidth + 1, Math.round(r.right)]; }); })()""")

    def test_mesma_largura(self):
        for w in (320, 390, 1280):
            self.pg.set_viewport_size({"width": w, "height": 900})
            self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
            for aj in ({}, {"op_cdi": 105.5, "op_pre": 13.25, "op_ipca": 6.88}):
                self.open_invest(**aj)
                m = self.measure()
                self.assertEqual(len(m), 4, "o Simular com e os três alvos")
                self.assertEqual(len({x[0] for x in m}), 1, f"{w}px {aj}: todos do mesmo tamanho ({m})")
                self.assertTrue(all(x[1] for x in m), f"{w}px {aj}: nenhum passa do cartão ({m})")
                self.assertTrue(all(x[2] for x in m), f"{w}px {aj}: o número cabe no campo ({m})")
                self.assertEqual(len({x[3] for x in m}), 1, f"{w}px {aj}: um embaixo do outro, à direita ({m})")
                # O nome junto do campo
                g = self.js("""(() => { const s = document.querySelector('#oportunidades .op-yes'), n = s.querySelector('span').getBoundingClientRect(),
                  p = s.querySelector('.prefix').getBoundingClientRect(), c = document.querySelector('#oportunidades').getBoundingClientRect();
                  return [Math.round(p.left - n.right), Math.round(n.left - c.left), Math.round(n.top + n.height / 2 - (p.top + p.height / 2))]; })()""")
                self.assertTrue(6 <= g[0] <= 14, f"{w}px: o Simular com logo antes do campo ({g})")
                if w > 320:
                    self.assertGreater(g[1], 60, f"{w}px: longe da esquerda do cartão ({g})")
                self.assertLessEqual(abs(g[2]), 1, f"{w}px: na altura do campo ({g})")
