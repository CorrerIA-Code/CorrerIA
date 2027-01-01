"""Tela: Benefícios (Mais › Benefícios), num Chromium de verdade, sem servidor (a prévia). Confere o cadastro (nome, de
onde vem, quantidade, saldo ou vantagem, renova, desde e vale até), o Usei (a quantidade desconta 1; o saldo pergunta
quanto), o período que renova, os usos do período, a origem que acabou (fixo ou conta), os avisos do Início, o menu e a
contagem nos fixos e nos bancos. O relógio fica em 02/11/2026. Dados inventados (Ana, Banco Azul, Plano Sol)."""
import unittest

from tests.screen_base import base, BANKS
from tests.test_screen_more import MoreScreen

RECURRING = {"id": "r-sol", "tipo": "despesa", "descricao": "Plano Sol", "valor": 110, "dia": 5, "freq": "mensal", "inicio": "2026-01", "categoria": "c-assinaturas"}
VIP = {"id": "bn-vip", "nome": "Sala VIP", "origem": "conta:k-ana", "tipo": "contagem", "total": 6, "renova": "ano", "desde": "2026-03-15",
       "usos": [{"id": "u1", "data": "2026-04-10", "qtd": 1}, {"id": "u0", "data": "2026-01-10", "qtd": 1}]}
CREDIT = {"id": "bn-cred", "nome": "Créditos de uso", "origem": "fixo:r-sol", "tipo": "saldo", "total": 100, "moeda": "USD", "renova": "mes", "desde": "2026-01-20",
           "usos": [{"id": "u2", "data": "2026-10-25", "qtd": 30}]}
INSURANCE = {"id": "bn-seg", "nome": "Seguro viagem", "origem": "conta:k-ana", "tipo": "vantagem", "renova": "nunca", "desde": "2026-01-01"}
ASSETS = {"tab": "mais", "maisTela": "beneficios"}


class BenScreen(MoreScreen):
    def open_asset(self, benefits=(), **more):
        d = base(bancos=BANKS, recorrencias=[RECURRING], beneficios=list(benefits))
        d.update(more)
        self.open_(d, ui=ASSETS)

    def origin(self, which, v):
        """De onde vem: primeiro Nenhum, Conta ou Fixo; a conta em botões, o fixo numa caixa de seleção."""
        self.click(f'.page-sheet [data-a="origem-modo"][data-f="{which}"][data-v="{v.split(":")[0] if v else ""}"]')
        if v.startswith("conta:"):
            self.click(f'.page-sheet [data-a="{which}-origem"][data-v="{v}"]')
        elif v:
            self.pg.select_option(f"#{which}-origem", v)

    def new_item(self, which="ben-novo"):
        """O Adicionar do alto abre a escolha; ben-novo é o Benefício, meta-nova a Oportunidade."""
        self.click('[data-a="novo"]:visible')
        self.assertEqual(self.sheet(), "Adicionar")
        self.click(f'#sheets [data-a="{which}"]')

    def read_from_new(self, origin="", tile="texto", meta=False):
        """A leitura com IA pelos quadrinhos do alto do Novo benefício (ou da Nova oportunidade), com a origem escolhida na janela."""
        BenScreen.new_item(self, "meta-nova" if meta else "ben-novo")
        if origin and meta:
            self.click(f'.page-sheet [data-a="fmeta-origem"][data-v="{origin}"]')
        elif origin:
            self.origin("fben", origin)
        self.click(f'#sheets .imp-tile[data-ini="{tile}"]')

    def rows(self):
        return self.js("""[...document.querySelectorAll('#beneficios .benefit-row, #ben-cartoes .benefit-row:not(.finding-row)')].map(r => [r.querySelector('.benefit-t b').textContent, r.querySelector('.benefit-t > span').textContent,
            (r.querySelector('.benefit-v b') || {}).textContent || '', (r.querySelector('.benefit-v small') || {}).textContent || ''])""")


class TestList(BenScreen):
    def test_menu_e_lista_agrupada_pela_origem(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais"})
        self.assertEqual(self.row(".menu-row", "Benefícios"), "Benefícios Salas VIP, créditos e vantagens dos seus planos e cartões.")
        self.open_asset([VIP, CREDIT, INSURANCE])
        self.assertEqual(self.text("#app .header h1"), "Benefícios")
        self.assertEqual(self.text("#beneficios .more-head h2"), "Benefícios Gerais", "1.70.0: o cartão com o cabeçalho, como Oportunidades")
        self.assertGreater(self.js("document.querySelector('#beneficios .more-head .more-ic svg').childElementCount"), 0, "com o ícone")
        # Os de uma conta com cartão de crédito ficam no Benefícios de Cartões, um grupo por cartão
        self.assertEqual(self.texts("#beneficios .benefit-group-header b"), ["Plano Sol"])
        self.assertEqual(self.texts("#ben-cartoes .benefit-group-header b"), ["Banco Azul · Ana"], "1.174.0: o do Beto, sem benefício, não aparece")
        self.assertEqual(self.rows(), [
            ["Créditos de uso", "US$ 100 por mês · renova em 20/11/2026", "restam US$ 70", "de US$ 100"],
            ["Sala VIP", "6 por ano · renova em 15/03/2027", "restam 5", "de 6"],  # o uso de janeiro foi no período anterior
            ["Seguro viagem", "Vantagem", "", ""]])

    def test_1_74_cada_grupo_fecha(self):
        """Cada grupo (a conta, o fixo) fecha num toque no cabeçalho; fechado, quantos ao lado; o aparelho lembra."""
        self.addCleanup(lambda: self.js("(localStorage.removeItem('gerencia.campos'), T.FIELDS_F = null, true)"))
        self.open_asset([VIP, CREDIT, INSURANCE])
        g = '#ben-cartoes .benefit-group.fold-c[data-fold="ben-g:conta:k-ana"]'
        self.assertEqual(self.account(g + ' > .benefit-group-header[role="button"]'), 1)
        self.click(g + ' > .benefit-group-header')
        self.assertEqual(self.account(g + ' .benefit-row:visible'), 0, "as linhas somem")
        self.assertEqual(self.text(g + ' .fl-val'), "2", "quantos ao lado")
        self.assertEqual(self.account('#beneficios .benefit-group[data-fold="ben-g:fixo:r-sol"] .benefit-row:visible'), 1, "os outros grupos ficam")
        self.open_asset([VIP, CREDIT, INSURANCE])
        self.assertEqual(self.account(g + '.shut'), 1, "o aparelho lembra")
        self.click(g + ' > .benefit-group-header')
        self.assertEqual(self.account(g + ' .benefit-row:visible'), 2)

    def test_1_143_1_abrir_e_fechar_tudo(self):
        """No cartão Benefícios, o Fechar tudo dos grupos (já com um); sem nenhum benefício, não aparece. E o texto de cima na largura do cartão."""
        self.addCleanup(lambda: self.js("(localStorage.removeItem('gerencia.campos'), T.FIELDS_F = null, true)"))
        self.open_asset([VIP, CREDIT, INSURANCE])
        # No título do cartão, à direita (numa tela estreita, só o ícone: o nome no aria-label)
        b = "#beneficios > .more-head > .fold-all-button.dt-rot"
        self.pg.wait_for_selector(b + ":not([hidden])")
        # O nome vem logo depois de o botão aparecer; A espera já confere, sem ler de novo (a tela pode desenhar outra vez no meio, e o botão novo
        # passa um instante sem o nome)
        self.pg.wait_for_function("(document.querySelector('#beneficios .dt-rot') || {}).ariaLabel === 'Fechar tudo'", timeout=5000)
        self.assertEqual(self.js("getComputedStyle(document.querySelector('#beneficios .panel-intro')).maxWidth"), "none")
        self.click(b)
        self.assertEqual(self.account("#beneficios > .benefit-group.shut"), 1)
        self.assertEqual(self.account("#beneficios .benefit-row:visible"), 0)
        self.pg.wait_for_function("document.querySelector('#beneficios .dt-rot').getAttribute('aria-label') === 'Abrir tudo'")
        self.assertEqual(self.account("#ben-cartoes .benefit-row:visible"), 2, "o Fechar tudo de um cartão não fecha o outro")
        self.click(b)
        self.assertEqual(self.account("#beneficios > .benefit-group.shut"), 0)
        self.assertEqual(self.account("#beneficios .benefit-row:visible"), 1)
        self.pg.wait_for_selector("#ben-cartoes > .more-head > .fold-all-button.dt-rot:not([hidden])")
        self.open_asset([CREDIT])
        self.pg.wait_for_selector(b + ":not([hidden])")
        self.open_asset([])
        self.assertEqual(self.account(b), 0)

    def test_usei_desconta_um(self):
        self.open_asset([VIP])
        self.click('[data-a="ben-usar"]')
        self.wait()
        self.assertEqual(self.wait_for_notice("Sala VIP"), "Sala VIP: restam 4")
        self.assertEqual(self.rows()[0][2], "restam 4")
        self.assertEqual(self.data()["beneficios"][0]["usos"][-1]["data"], "2026-11-02")

    def test_dois_toques_seguidos_descontam_uma_vez(self):
        """Dois toques no ✓ (ou no Descontar, com a janela ainda saindo da tela) usavam duas vezes."""
        twice = "((b) => (b.click(), b.click(), true))(document.querySelector(a))"
        self.open_asset([VIP, CREDIT])
        self.js(twice, '[data-a="ben-usar"][data-id="bn-vip"]')
        self.wait()
        self.assertEqual(self.wait_for_notice("Sala VIP"), "Sala VIP: restam 4")
        self.click('[data-a="ben-usar"][data-id="bn-vip"]')
        self.click('[data-a="ben-usar"][data-id="bn-cred"]')
        self.fill_in("#fben-used", "12,50")
        self.js(twice, '#sheets [data-a="fben-usou"]')
        self.wait()
        usages = {b["id"]: [u["qtd"] for u in b["usos"]] for b in self.data()["beneficios"]}
        self.assertEqual((usages["bn-vip"], usages["bn-cred"]), ([1, 1, 1, 1], [30, 12.5]), "e um toque depois do outro vale os dois")

    def test_mais_de_200_usos_contam_todos(self):
        """No que não renova, o corte nos 200 últimos fazia o que restava subir de novo."""
        self.open_asset([dict(CREDIT, total=1000, renova="nunca", desde="2026-01-01", usos=[{"id": f"u{i}", "data": "2026-02-01", "qtd": 1} for i in range(250)])])
        self.click('[data-a="ben-usar"]')
        self.fill_in("#fben-used", "10")
        self.click('#sheets [data-a="fben-usou"]')
        self.wait()
        b = self.data()["beneficios"][0]
        self.assertEqual((len(b["usos"]), self.js("T.benefitCycle(T.S.d.beneficios[0]).restante")), (251, 740))

    def test_saldo_pergunta_quanto(self):
        self.open_asset([CREDIT])
        self.click('[data-a="ben-usar"]')
        self.assertEqual(self.sheet(), "Quanto usou de Créditos de uso?")
        self.click('#sheets [data-a="fben-usou"]')
        self.assertEqual(self.wait_for_notice("Diga"), "Diga quanto usou.")
        self.fill_in("#fben-used", "12,50")
        self.click('#sheets [data-a="fben-usou"]')
        self.wait()
        self.assertIsNone(self.sheet())
        self.assertEqual(self.rows()[0][2], "restam US$ 57,50")

    def test_acabou_nao_deixa_usar(self):
        self.open_asset([dict(VIP, total=1)])
        self.assertEqual(self.rows()[0][2], "acabou")
        self.assertTrue(self.pg.is_disabled('[data-a="ben-usar"]'))

    def test_origem_que_acabou(self):
        recurring_end = dict(RECURRING, fim="2026-10")
        self.open_asset([CREDIT, dict(VIP, origem="conta:k-sumiu")], recorrencias=[recurring_end])
        self.assertEqual(self.text("#beneficios .empty-text"), "Nenhum benefício valendo. Toque em Adicionar.")
        self.assertEqual(self.text('#beneficios [data-a="recolher"]'), "Encerrados (2)")
        self.assertEqual(self.account("#beneficios .benefit-row"), 0, "fechado por padrão")
        self.click('#beneficios [data-a="recolher"]')
        self.assertEqual(self.texts("#beneficios .benefit-ended"), ["o fixo acabou", "a conta saiu"])


class TestSignup(BenScreen):
    def test_cadastrar_quantidade_ligada_ao_cartao(self):
        self.open_asset()
        self.assertEqual(self.text("#beneficios .empty-text"), "Nenhum benefício. Toque em Adicionar.")
        self.new_item()
        self.assertEqual(self.sheet(), "Novo benefício")
        self.click('#sheets [data-a="fben-salvar"]:not([data-mais])')
        self.assertEqual(self.wait_for_notice("Dê"), "Dê um nome ao benefício.")
        self.fill_in("#fben-nome", "Sala VIP")
        self.click('#sheets [data-a="fben-salvar"]:not([data-mais])')
        self.assertEqual(self.wait_for_notice("Diga"), "Diga quantos.")
        self.origin("fben", "conta:k-ana")
        self.fill_in("#fben-total", "6")
        self.fill_in("#fben-desde", "2026-03-15")
        self.click('#sheets [data-a="fben-salvar"]:not([data-mais])')
        self.wait()
        b = self.data()["beneficios"][0]
        self.assertEqual({k: b[k] for k in ("nome", "origem", "tipo", "total", "renova", "desde")},
                         {"nome": "Sala VIP", "origem": "conta:k-ana", "tipo": "contagem", "total": 6, "renova": "ano", "desde": "2026-03-15"})
        self.assertEqual(self.rows(), [["Sala VIP", "6 por ano · renova em 15/03/2027", "restam 6", "de 6"]])

    def test_1_218_garantia_do_cartao(self):
        """Num benefício «Garantia estendida» de um cartão, a janela pergunta até quanto tempo ele soma à do fabricante."""
        field = '#sheets [data-a="fben-seg"][data-k="gar"]'
        self.open_asset()
        self.new_item()
        self.click('#sheets [data-a="fben-seg"][data-k="tipo"][data-v="vantagem"]')
        self.origin("fben", "conta:k-ana")
        self.assertEqual(self.account(field), 0, "sem o nome de garantia, nada")
        self.fill_in("#fben-nome", "Garantia estendida")
        self.pg.wait_for_selector(field)
        self.assertEqual(self.js(f"[...document.querySelectorAll('{field}')].map(b => b.textContent + (b.classList.contains('on') ? '*' : ''))"), ["6 meses", "1 ano*", "2 anos", "Outro"])
        self.click(field + '[data-v="outro"]')
        self.fill_in("#fben-garn", "0")
        self.click('#sheets [data-a="fben-salvar"]:not([data-mais])')
        self.assertIn("De 1 a 600 meses.", self.text("#sheets"))
        self.fill_in("#fben-garn", "18")
        self.click('#sheets [data-a="fben-salvar"]:not([data-mais])')
        self.wait()
        self.assertEqual(self.data()["beneficios"][0]["garantia_meses"], 18)
        self.assertIn("até 18 meses a mais", self.text("#ben-cartoes"))
        self.click('[data-a="ben-editar"]')
        self.assertEqual(self.js("document.querySelector('#fben-garn').value"), "18", "o Outro abre marcado, com o número")
        self.click(field + '[data-v="24"]')
        self.click('#sheets [data-a="fben-salvar"]')
        self.wait()
        self.assertEqual(self.data()["beneficios"][0]["garantia_meses"], 24)
        self.assertIn("até 2 anos a mais", self.text("#ben-cartoes"))
        # sem o cartão, ou com outro nome, o tempo não fica
        self.click('[data-a="ben-editar"]')
        self.origin("fben", "")
        self.assertEqual(self.account(field), 0)
        self.click('#sheets [data-a="fben-salvar"]')
        self.wait()
        self.assertNotIn("garantia_meses", self.data()["beneficios"][0])

    def test_saldo_em_dolar_do_fixo_e_vantagem(self):
        self.open_asset()
        self.new_item()
        self.fill_in("#fben-nome", "Créditos de uso")
        self.origin("fben", "fixo:r-sol")
        self.click('#sheets [data-a="fben-seg"][data-k="tipo"][data-v="saldo"]')
        self.click('#sheets [data-a="fben-seg"][data-k="moeda"][data-v="USD"]')
        self.click('#sheets [data-a="fben-seg"][data-k="renova"][data-v="mes"]')
        self.fill_in("#fben-total", "100")
        self.click('#sheets [data-a="fben-salvar"]:not([data-mais])')
        self.wait()
        b = self.data()["beneficios"][0]
        self.assertEqual((b["tipo"], b["moeda"], b["total"], b["renova"]), ("saldo", "USD", 100, "mes"))
        self.new_item()  # Com benefícios também (pelo Adicionar)
        self.fill_in("#fben-nome", "Seguro viagem")
        self.click('#sheets [data-a="fben-seg"][data-k="tipo"][data-v="vantagem"]')
        self.assertEqual(self.account("#fben-total"), 0, "vantagem não tem quantidade")
        self.click('#sheets [data-a="fben-salvar"]:not([data-mais])')
        self.wait()
        self.assertEqual([(x["nome"], x["tipo"], x.get("total")) for x in self.data()["beneficios"]], [("Créditos de uso", "saldo", 100), ("Seguro viagem", "vantagem", None)])

    def test_editar_tira_um_uso_e_excluir(self):
        self.open_asset([VIP])
        self.click('[data-a="ben-editar"]')
        self.assertEqual(self.sheet(), "Editar benefício")
        # O resumo fora do nome do campo, à vista aberto e fechado
        self.assertEqual(self.text("#sheets .benefit-usages > .lbl > .fl-val"), "· 1 de 6")
        self.assertEqual(self.account("#sheets .benefit-usages.fold-c .fl-auto"), 0, "sem o «· Nenhum» do campo vazio")
        self.click('#sheets [data-a="fben-uso-rm"][data-v="u1"]')
        self.click('#sheets [data-a="fben-salvar"]:not([data-mais])')
        self.wait()
        self.assertEqual(self.rows()[0][2], "restam 6")
        self.assertEqual([u["id"] for u in self.data()["beneficios"][0]["usos"]], ["u0"], "o uso do período anterior fica")
        self.click('[data-a="ben-editar"]')
        # Sem usos no período, só o título com o «· 0 de 6»
        self.assertNotIn("Nenhum uso ainda", self.text("#sheets"))
        self.assertEqual(self.text("#sheets .benefit-usages > .lbl"), "Usos deste período· 0 de 6")
        self.assertTrue(self.js("getComputedStyle(document.querySelector('#sheets .benefit-usages > .lbl > .fl-val')).display === 'inline'"), "o «· 0 de 6» à vista")
        self.assertEqual(self.account("#sheets .benefit-usages.fold-c"), 0, "sem nada para abrir, não fecha")
        self.click('#sheets [data-a="fben-excluir"]')
        self.click('#sheets [data-a="confirmar"]')
        self.wait()
        self.assertEqual(self.data()["beneficios"], [])


    def test_de_onde_vem_nenhum_conta_ou_fixo(self):
        """Primeiro Nenhum, Conta ou Fixo; as contas em botões (Banco · Pessoa, com a cor do banco), os fixos numa caixa de seleção."""
        self.open_asset()
        self.new_item()
        modes_list = lambda: self.texts('.page-sheet [data-a="origem-modo"]')  # noqa: E731
        self.assertEqual(modes_list(), ["Nenhum", "Conta", "Fixo"])
        self.assertEqual(self.texts('.page-sheet [data-a="origem-modo"][aria-checked="true"]'), ["Nenhum"], "começa em Nenhum")
        self.assertEqual(self.account('.page-sheet [data-a="fben-origem"], .page-sheet select#fben-origem'), 0, "com Nenhum, nada embaixo")
        self.click('.page-sheet [data-a="origem-modo"][data-v="conta"]')
        self.assertEqual(self.texts('.page-sheet [data-a="fben-origem"]'), ["Banco Azul · Ana", "Banco Azul · Beto", "Banco Verde · Ana"], "conta é conta, sem o cartão")
        self.assertEqual(self.account('.page-sheet [data-a="fben-origem"][data-v="conta:k-ana"] .boleto'), 1, "a conta com a cor do banco")
        self.click('.page-sheet [data-a="fben-origem"][data-v="conta:k-ana"]')
        self.assertEqual(self.js("T.FBEN.origem"), "conta:k-ana")
        self.assertEqual(self.js("document.querySelector('.page-sheet [data-a=\"fben-origem\"][data-v=\"conta:k-ana\"]').getAttribute('aria-checked')"), "true")
        self.click('.page-sheet #fben-origem-l')
        self.assertEqual(self.text('.page-sheet #fben-origem-l .fl-val'), "· Banco Azul · Ana", "fechado, a conta ao lado do título")
        self.click('.page-sheet #fben-origem-l')
        self.click('.page-sheet [data-a="origem-modo"][data-v="fixo"]')
        self.assertEqual(self.js("T.FBEN.origem"), "", "trocar o modo tira a conta")
        self.assertEqual(self.texts('.page-sheet select#fben-origem option'), ["Escolha", "Plano Sol"])
        self.assertEqual(self.pg.get_attribute('.page-sheet select#fben-origem', 'aria-label'), "De onde vem")
        self.pg.select_option("#fben-origem", "fixo:r-sol")
        self.assertEqual(self.js("T.FBEN.origem"), "fixo:r-sol")
        self.assertEqual(self.texts('.page-sheet [data-a="origem-modo"][aria-checked="true"]'), ["Fixo"])
        self.pg.select_option("#fben-origem", "")
        self.assertEqual(self.texts('.page-sheet [data-a="origem-modo"][aria-checked="true"]'), ["Fixo"], "sem escolher, o Fixo fica")
        self.click('.page-sheet [data-a="origem-modo"][data-v=""]')
        self.assertEqual(self.account('.page-sheet select#fben-origem'), 0)

    def test_os_fixos_com_o_procurar(self):
        """Com 8 fixos ou mais, a caixa de seleção tem o Procurar (o select-sheet.js)."""
        recurrings = [dict(RECURRING, id=f"r-{n}", descricao=n) for n in ("Água", "Academia", "Cinema", "Escola", "Gás", "Internet", "Luz", "Música", "Nuvem")]
        self.open_(base(bancos=BANKS, recorrencias=recurrings), ui=ASSETS)
        self.new_item()
        self.click('.page-sheet [data-a="origem-modo"][data-v="fixo"]')
        loc = self.pg.locator(".page-sheet select#fben-origem")
        loc.scroll_into_view_if_needed()
        bx = loc.bounding_box()
        self.pg.mouse.click(bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] / 2)  # o select-sheet.js abre no toque
        self.pg.wait_for_selector(".ss-wrap.in .ss-search input")
        self.pg.wait_for_timeout(300)
        self.pg.fill(".ss-wrap.in .ss-search input", "musica")
        self.assertEqual(self.pg.eval_on_selector_all(".ss-opt:not([hidden])", "l => l.map(b => b.textContent.trim())"), ["Música"])
        self.pg.keyboard.press("Enter")
        self.wait()
        self.assertEqual(self.js("T.FBEN.origem"), "fixo:r-Música")

class TestReadWithAI(BenScreen):
    """Ler com IA: a IA simulada da prévia (a mesma regra do servidor) lê o texto, a página ou a imagem; a pessoa confere
    (o que já está cadastrado vem desmarcado) e cadastra os escolhidos."""
    TEXT = "6 acessos à sala VIP por ano\nUS$ 100 em créditos de uso por mês\nFrete grátis\nAnuidade de R$ 1.200,00"

    def read(self):
        self.click('#sheets [data-a="bler-ler"]')
        self.pg.wait_for_function("() => { const s = window.GERENCIA_TESTE.BLER; return !s || s.etapa !== 'lendo'; }")  # milhas: a folha fecha
        self.wait()

    def items(self):
        return self.js("""[...document.querySelectorAll('#sheets .bler-it')].map(b => [b.getAttribute('aria-checked') === 'true',
            b.querySelector('.bler-t b').textContent, b.querySelector('.bler-t > span').textContent, (b.querySelector('em') || {}).textContent || ''])""")

    def test_texto_conferir_e_cadastrar(self):
        self.open_asset([VIP])
        # A leitura com IA nos quadrinhos do Novo benefício (depois do Nome) (o Explicar com IA, embaixo); sem o Novo benefício no fim da lista, ele
        # vem do Adicionar
        self.assertEqual(self.texts('#beneficios > .btn'), [])
        self.assertEqual(self.account('[data-a="ben-ler"]'), 0)
        self.new_item()
        self.assertTrue(self.js("document.querySelector('#sheets .dialog-body .form-field + .form-field').matches('.imp-field')"), "a leitura logo depois do Nome")
        self.assertEqual(self.texts('#sheets .imp-tile'), ["Colar mensagem", "Escolher fotos ou PDF", "Digitalizar com\xa0IA"])
        self.assertTrue(self.js("""(() => { const c = [...document.querySelectorAll('#sheets .dialog-body > *')]; return c.indexOf(document.querySelector('#sheets .benefit-explain')) === c.length - 1; })()"""), "o Explicar no fim")
        self.origin("fben", "conta:k-ana")
        self.click('#sheets .imp-tile[data-ini="texto"]')
        self.assertEqual(self.sheet(), "Colar mensagem")
        self.assertTrue(self.js("document.querySelector('[data-a=\"bler-ler\"]').disabled"))
        self.assertEqual(self.account('#sheets [data-a="bler-origem"]'), 0, "a origem vem do Novo benefício")
        self.fill_in("#bler-txt", self.TEXT)
        self.assertFalse(self.js("document.querySelector('[data-a=\"bler-ler\"]').disabled"))
        self.read()
        self.assertEqual(self.sheet(), "Benefícios encontrados")
        self.assertIn("De Banco Azul · Ana.", self.text("#sheets .da-intro"))
        self.assertEqual(self.items(), [[False, "Sala VIP", "6 por ano", "já cadastrado"], [True, "Créditos de uso", "US$ 100 por mês", ""],
                                        [True, "Frete grátis", "Vantagem", ""]], "a anuidade é preço, não benefício")
        self.assertEqual(self.text('#sheets [data-a="bler-salvar"]'), "Adicionar 2")
        self.click('#sheets [data-a="bler-marca"][data-v="2"]')
        self.assertEqual(self.text('#sheets [data-a="bler-salvar"]'), "Adicionar 1")
        self.click('#sheets [data-a="bler-salvar"]')
        self.assertEqual(self.wait_for_notice("cadastrado"), "Benefício cadastrado")
        self.assertIsNone(self.sheet())
        b = self.data()["beneficios"][1]
        self.assertEqual({k: v for k, v in b.items() if k != "id"},
                         {"nome": "Créditos de uso", "origem": "conta:k-ana", "tipo": "saldo", "total": 100, "moeda": "USD", "renova": "mes", "desde": "2026-11-02", "usos": []})
        self.assertEqual(self.rows()[1], ["Créditos de uso", "US$ 100 por mês · renova em 02/12/2026", "restam US$ 100", "de US$ 100"])

    def test_adicionar_e_abrir_outro_no_que_a_ia_leu(self):
        """Em Benefícios encontrados, o Adicionar e abrir outro grava e volta para a leitura, limpa, com o mesmo De onde vêm; o Voltar fica só com a
        seta. Aberto pelo Novo benefício (que fecha os dois), não aparece."""
        self.open_asset([VIP])
        self.js("(T.openReadBenefits('conta:k-ana'), true)")
        self.wait()
        self.fill_in("#bler-txt", self.TEXT)
        self.read()
        self.assertEqual(self.sheet(), "Benefícios encontrados")
        foot = self.js("""[...document.querySelectorAll('#sheets .dialog-footer .btn')].map(b => [b.dataset.a, b.textContent.trim(), !!b.querySelector('svg'),
            Math.round(b.getBoundingClientRect().width)])""")
        self.assertEqual([p[:3] for p in foot], [["bler-voltar", "", True], ["bler-outro", "Adicionar e abrir outro", True], ["bler-salvar", "Adicionar 2", True]])
        self.assertLessEqual(abs(foot[1][3] - foot[2][3]), 1, f"o outro e o Adicionar do mesmo tamanho ({foot})")
        self.click('#sheets [data-a="bler-outro"]')
        self.assertEqual(self.wait_for_notice("Adicionado"), "Adicionado. Pode adicionar o próximo.")
        self.assertEqual(self.sheet(), "Ler benefícios com IA")
        self.assertEqual(self.pg.input_value("#bler-txt"), "")
        self.assertEqual(self.js("T.BLER.origem"), "conta:k-ana", "o mesmo De onde vêm")
        self.assertEqual(sorted(b["nome"] for b in self.data()["beneficios"]), ["Créditos de uso", "Frete grátis", "Sala VIP"])
        self.pg.keyboard.press("Escape")
        self.wait()
        self.assertIsNone(self.sheet())
        # pelo Novo benefício, o Adicionar fecha os dois: sem o outro
        self.new_item()
        self.click('#sheets .imp-tile[data-ini="texto"]')
        self.fill_in("#bler-txt", "Seguro viagem")
        self.read()
        self.assertEqual(self.account('#sheets .btn.other'), 0)
        self.assertEqual(self.text('#sheets .dialog-footer [data-a="bler-voltar"]'), "Voltar")

    def test_identificar_beneficios_na_conta_do_banco(self):
        """Em Editar banco, cada conta já salva tem Identificar benefícios: a leitura por IA abre por cima, já com a conta em De onde vêm; cadastrar
        volta para o banco, que mostra quantos a conta tem. Sem a IA, não aparece."""
        self.open_(base(bancos=BANKS, recorrencias=[RECURRING], beneficios=[VIP]), ui={"tab": "mais", "maisTela": "bancos"})
        self.js("(T.openBank('b-azul'), true)")
        self.wait()
        self.assertEqual(self.texts('.page-sheet [data-a="ben-identificar"]'), ["Identificar benefícios", "Identificar benefícios"], "uma para cada pessoa")
        self.assertEqual(self.texts('.page-sheet .bank-account-ben-n'), ["Ver o benefício"], "a Ana já tem a Sala VIP")
        self.click('.page-sheet [data-a="bc-add"]')
        self.assertEqual(self.account('.page-sheet [data-a="ben-identificar"]'), 2, "a conta nova (ainda não salva) não tem o botão")
        self.click('.page-sheet [data-a="ben-identificar"][data-v="conta:k-beto"]')
        self.assertEqual(self.sheet(), "Ler benefícios com IA")
        self.assertEqual(self.text('.page-sheet [data-a="bler-origem"].on'), "Banco Azul · Beto", "já com a conta do Beto")
        self.fill_in("#bler-txt", self.TEXT)
        self.read()
        self.click('#sheets [data-a="bler-salvar"]')
        self.assertEqual(self.wait_for_notice("cadastrados"), "3 benefícios cadastrados")
        self.assertEqual(self.sheet(), "Editar banco", "volta para o banco")
        self.assertEqual(self.texts('.page-sheet .bank-account-ben-n'), ["Ver o benefício", "Ver os 3 benefícios"])
        self.assertEqual(self.account('.page-sheet .account-ed'), 3, "a pessoa acrescentada continua lá")
        self.open_(base(bancos=BANKS, ajustes={"ia": False}), ui={"tab": "mais", "maisTela": "bancos"})
        self.js("(T.openBank('b-azul'), true)")
        self.wait()
        self.assertEqual(self.account('.page-sheet [data-a="ben-identificar"]'), 0, "sem a IA, não aparece")

    def test_1_161_beneficios_de_cartoes(self):
        """Um grupo por cartão de crédito (a conta sem cartão fica nos Gerais), com os benefícios dele e o Identificar (a leitura do Editar banco); o
        Novo benefício já com Conta. Sem a IA, sem o Identificar; sem cartão, sem o cartão."""
        self.open_asset([VIP], bancos=[BANKS[1], BANKS[0]])
        self.assertEqual(self.js("[...document.querySelectorAll('#app .more-panel > section.card')].map(s => s.id)"), ["beneficios", "ben-cartoes", "metas"])
        self.assertEqual(self.text("#ben-cartoes h2"), "Benefícios de Cartões")
        # Só o cartão da Ana, que tem a Sala VIP; o do Beto, sem nenhum, não aparece
        self.assertEqual(self.texts("#ben-cartoes .benefit-group-header b"), ["Banco Azul · Ana"], "só os cartões com benefício")
        self.assertEqual(self.account("#ben-cartoes .benefit-nothing"), 0)
        self.assertEqual(self.account("#beneficios .benefit-row"), 0, "a Sala VIP do cartão saiu dos Gerais")
        self.click('#ben-cartoes .benefit-id[data-v="conta:k-ana"]')
        self.assertEqual(self.sheet(), "Ler benefícios com IA")
        self.assertEqual(self.text('.page-sheet [data-a="bler-origem"].on'), "Banco Azul · Ana", "já com a conta da Ana")
        self.js("(T.closeSheet(true), true)")
        # Sem o Novo benefício no cartão
        self.assertEqual(self.account('#ben-cartoes [data-a="ben-novo-cartao"], #ben-cartoes .btn.new-button'), 0)
        # sem benefício de cartão: a frase, sem o Abrir tudo
        self.open_asset([], bancos=[BANKS[1], BANKS[0]])
        self.assertEqual((self.account("#ben-cartoes .benefit-group"), self.text("#ben-cartoes > .empty-text")), (0, "Nenhum benefício. Toque em Adicionar."))
        self.assertEqual(self.account("#ben-cartoes .dt-rot"), 0, "sem grupo, sem o Abrir tudo")
        self.open_asset([VIP], ajustes={"ia": False})
        self.assertEqual(self.texts("#ben-cartoes .benefit-group-header b"), ["Banco Azul · Ana"], "sem a IA, a lista fica")
        self.assertEqual(self.account("#ben-cartoes .benefit-id, .benefit-batch"), 0, "sem o Identificar e o Procurar de todos")
        self.open_asset([VIP], bancos=[BANKS[1]])
        self.assertEqual(self.account("#ben-cartoes"), 0, "sem cartão, sem o cartão")
        self.assertEqual(self.text('#beneficios [data-a="recolher"]'), "Encerrados (1)", "o de uma conta que saiu fica nos Gerais, nos encerrados")

    def test_1_161_procurar_de_todos(self):
        """Os que faltam (só os sem benefício), o andamento, o que achou para conferir (a conferência do Identificar; cadastrado, sai da lista), o
        Descartar; O Todos no lugar do Escolher quais."""
        self.open_asset([VIP])
        # O nome e os dois botões das Pesquisas da IA do InventarIA, o Todos e o Os que faltam, nos dois cartões; os dois com o contorno
        self.assertEqual(self.text("#ben-cartoes .benefit-batch > .lbl"), "Vários de uma vez")
        self.assertEqual(self.text("#beneficios .benefit-batch > .lbl"), "Vários de uma vez", "nos Gerais também")
        for c in ("#ben-cartoes", "#beneficios"):
            self.assertEqual(self.texts(f"{c} .benefit-batch > .btns-2 .btn"), ["Todos", "Os que faltam"], c)
            # 8 px entre o nome e os botões
            gap = self.js(f"(() => {{ const l = document.querySelector('{c} .benefit-batch > .lbl'), b = document.querySelector('{c} .benefit-batch > .btns-2'); return Math.round(b.getBoundingClientRect().top - l.getBoundingClientRect().bottom); }})()")
            self.assertEqual(gap, 8, c)
            self.assertEqual(self.js(f"[...document.querySelectorAll('{c} .benefit-batch > .btns-2 .btn')].map(b => b.className)"), ["btn out", "btn out"], c)
        self.assertEqual(self.account('[data-a="lote-escolher"]'), 0, "sem o Escolher quais")
        self.click('#ben-cartoes [data-a="lote-faltam"]')
        self.pg.wait_for_selector("#ben-cartoes .benefit-batch-job", timeout=5000)
        self.assertTrue(self.pg.is_disabled('#beneficios [data-a="lote-faltam"]'), "um lote por vez")
        self.pg.wait_for_selector("#ben-cartoes .finding-row", timeout=10000)
        self.assertEqual(self.texts("#ben-cartoes .finding-row .benefit-t b"), ["Banco Azul · Beto"], "só o Beto faltava")
        # A faixa retrátil, com a contagem
        self.assertEqual((self.text("#ben-cartoes .benefit-findings .notice-t"), self.text("#ben-cartoes .benefit-findings .notice-n")), ("Para conferir", "1"))
        self.assertTrue(self.js("document.querySelector('#ben-cartoes details.benefit-findings').open"), "aberta de início")
        self.assertEqual(self.account("#beneficios .finding-row"), 0, "o achado do cartão fica no cartão dele")
        self.click('#ben-cartoes .finding-row [data-a="achado-ver"]')
        self.assertEqual(self.sheet(), "Benefícios encontrados")
        self.click('#sheets [data-a="bler-salvar"]')
        self.wait()
        self.pg.wait_for_function("!document.querySelector('#ben-cartoes .finding-row')", timeout=5000)
        self.assertTrue(any(b["origem"] == "conta:k-beto" for b in self.data()["beneficios"]), "cadastrado no Beto")
        # o Todos: os cartões todos, também os que já têm benefício; o Para conferir fica em cima do Vários de uma vez
        self.click('#ben-cartoes [data-a="lote-todos"]')
        self.pg.wait_for_selector('#ben-cartoes .finding-row [data-v="conta:k-ana"]', timeout=10000)
        self.pg.wait_for_selector('#ben-cartoes .finding-row [data-v="conta:k-beto"]', timeout=10000)
        self.assertEqual(self.text("#ben-cartoes .benefit-findings .notice-n"), "2")
        self.assertTrue(self.js("""(() => { const a = document.querySelector('#ben-cartoes .benefit-findings'), l = document.querySelector('#ben-cartoes .benefit-batch');
            return !!(a.compareDocumentPosition(l) & Node.DOCUMENT_POSITION_FOLLOWING); })()"""), "o Para conferir acima do Vários de uma vez")
        # fechada, o aparelho lembra
        self.click("#ben-cartoes .benefit-findings > summary")
        self.pg.wait_for_function("!document.querySelector('#ben-cartoes details.benefit-findings').open")
        self.assertFalse(self.js("JSON.parse(localStorage.getItem('gerencia.achados-aberto'))"))
        self.click("#ben-cartoes .benefit-findings > summary")
        self.pg.wait_for_function("document.querySelector('#ben-cartoes details.benefit-findings').open")
        for _ in range(2):
            self.click('#ben-cartoes .finding-row [data-a="achado-tirar"]')
            self.assertEqual(self.wait_for_notice("Descartado"), "Descartado")
        self.pg.wait_for_function("!document.querySelector('#ben-cartoes .finding-row')", timeout=5000)
        self.click('#ben-cartoes [data-a="lote-faltam"]')
        self.assertEqual(self.wait_for_notice("Todos"), "Todos os cartões já têm benefícios.")

    def test_uma_pergunta_que_se_perde_nao_deixa_procurando_para_sempre(self):
        """Uma falha no meio da procura parava de perguntar: «Procurando…», com os botões desligados, até recarregar o app."""
        self.addCleanup(lambda: self.js("(T.api.benefitsBatch = window.__lote0, T.S.loteBen = null, true)"))
        self.js("""(window.__lote0 = T.api.benefitsBatch, window.__voltas = 0, T.api.benefitsBatch = async () => {
            window.__voltas++;
            if (window.__voltas === 2) throw new Error('O servidor respondeu 502.');
            return { lote: { grupo: 'todos', andando: window.__voltas < 3, feitos: 1, total: 2, achou: 0 }, achados: {} }; }, true)""")
        self.js("(T.S.loteBen = null, true)")
        self.open_asset([VIP])
        self.pg.wait_for_selector("#ben-cartoes .benefit-batch-job")
        self.pg.wait_for_function("!document.querySelector('#ben-cartoes .benefit-batch-job')", timeout=12000)
        self.assertFalse(self.pg.is_disabled('#ben-cartoes [data-a="lote-faltam"]'))

    def test_1_176_varios_no_para_ganhar_mais(self):
        """O Vários de uma vez no fim do Para ganhar mais, com o Todos e o Os que faltam (os sem oportunidade), e o Para conferir do que a IA achou."""
        beto = {"id": "mt-beto", "tipo": "investido", "origem": "conta:k-beto", "valor": 1000, "periodo": "mes", "ganha": "Sala VIP"}
        # o que a IA simulada achou fica na página: no fim, sai, para não aparecer nos outros testes
        self.addCleanup(lambda: self.js("(T.api._lb = null, T.S.loteBen = null, true)"))
        self.open_asset([VIP], metas=[beto])
        self.assertEqual(self.text("#metas .benefit-batch > .lbl"), "Vários de uma vez")
        self.assertEqual(self.texts("#metas .benefit-batch > .btns-2 .btn"), ["Todos", "Os que faltam"])
        self.assertEqual(self.js("[...document.querySelectorAll('#metas .benefit-batch > .btns-2 .btn')].map(b => b.className)"), ["btn out", "btn out"])
        self.assertEqual(self.js("document.querySelector('#metas').lastElementChild.className"), "benefit-batch", "no fim do cartão")
        # Sem a ajuda do «A IA procura… um por um»
        self.assertEqual(self.account(".benefit-batch .help-text"), 0)
        self.click('#metas [data-a="lote-faltam"]')
        self.pg.wait_for_selector("#metas .benefit-batch-job", timeout=5000)
        self.pg.wait_for_function("!document.querySelector('#metas .benefit-batch-job')", timeout=15000)
        names = self.texts("#metas .finding-row .benefit-t b")
        self.assertIn("Banco Azul · Ana", names, "a Ana tem benefício, mas não tem oportunidade")
        self.assertNotIn("Banco Azul · Beto", names, "o Beto já tem oportunidade")
        self.assertEqual(self.text("#metas .benefit-findings .notice-n"), str(len(names)))
        self.click('#metas [data-a="lote-faltam"]')
        self.assertEqual(self.wait_for_notice("Todos"), "Todos já têm oportunidades.")
        self.click('#metas [data-a="lote-todos"]')
        self.pg.wait_for_selector('#metas .finding-row [data-v="conta:k-beto"]', timeout=15000)

    def test_so_o_banco_e_o_nivel(self):
        """A conta já diz o banco e o nível: o Ler com IA vale sem print, texto nem página (a IA usa o que sabe deles, e a tela pede para conferir);
        com Nenhum em De onde vêm, não."""
        from services import benefit_reading as B
        self.open_asset()
        self.assertEqual(self.js("T.BEN_MEMORY"), B.SAMPLE_MEMORY, "o mesmo exemplo inventado do servidor")
        self.open_(base(bancos=BANKS, recorrencias=[RECURRING]), ui={"tab": "mais", "maisTela": "bancos"})
        self.js("(T.openBank('b-azul'), true)")
        self.wait()
        self.click('.page-sheet [data-a="ben-identificar"][data-v="conta:k-ana"]')
        self.assertEqual(self.sheet(), "Ler benefícios com IA")
        self.assertFalse(self.js("document.querySelector('[data-a=\"bler-ler\"]').disabled"), "só a conta já basta")
        self.read()
        self.assertEqual(self.sheet(), "Benefícios encontrados")
        stale_list = self.js("T.S.d.beneficios.filter(b => b.origem === 'conta:k-ana' && b.tipo !== 'milhas').length + T.S.d.metas.filter(m => m.origem === 'conta:k-ana').length")
        intro = "Do que a IA achou na internet sobre Banco Azul · Ana: confira no app ou no site antes de cadastrar. Desmarque o que não quiser."
        self.assertEqual(self.text("#sheets .da-intro"), intro + (f" Ficam no lugar dos {stale_list} de agora." if stale_list > 1 else " Ficam no lugar do de agora." if stale_list else ""),
                         "1.77.0: o Identificar benefícios troca os de antes pelos de agora")
        self.assertEqual([x[:3] for x in self.items()], [[True, "Nível Ouro", "Pede R$ 250 mil investidos"], [True, "Cashback", "Vantagem"],
                                                         [True, "Sala VIP", "2 por ano"], [True, "Seguro viagem", "Vantagem"]],
                         "1.74.2: o próximo nível da conta primeiro")
        self.assertEqual(self.texts("#sheets .bler-sec"), ["Próximo nível da conta", "Benefícios"])
        self.click('#sheets [data-a="bler-salvar"]')
        self.assertEqual(self.wait_for_notice("cadastrados"), "3 benefícios cadastrados" + (f", no lugar dos {stale_list} de antes" if stale_list > 1 else ", no lugar do de antes" if stale_list else "") + "; próximo nível: Ouro")
        self.assertEqual(sorted(b["nome"] for b in self.data()["beneficios"] if b["origem"] == "conta:k-ana"), ["Cashback", "Sala VIP", "Seguro viagem"], "só os de agora")
        self.assertEqual(self.sheet(), "Editar banco")
        self.assertEqual(self.text('.page-sheet [data-a="bc-nivel"][data-k="meta_nivel"][data-i="0"].on'), "Ouro", "Próximo nível já em Editar banco")
        self.assertEqual(self.pg.input_value('.page-sheet [data-fbc="meta_valor"][data-i="0"]'), "250.000")
        ana = next(c for c in self.data()["bancos"][0]["contas"] if c["id"] == "k-ana")
        self.assertEqual((ana["meta_nivel"], ana["meta_valor"]), ("Ouro", 250000), "e salvo")
        self.click('.page-sheet [data-a="ben-identificar"][data-v="conta:k-ana"]')
        self.read()
        self.assertEqual(self.items()[0][:2], [False, "Nível Ouro"], "já igual: desmarcado")
        self.click('#sheets [data-a="bler-voltar"]')
        self.origin("bler", "")
        self.assertTrue(self.js("document.querySelector('[data-a=\"bler-ler\"]').disabled"), "com Nenhum, precisa de algo para ler")

    def test_ver_os_beneficios_da_conta(self):
        """Em Editar banco, Ver os N benefícios abre a lista da conta por cima: o Usei vale ali, tocar abre para editar e volta para a lista; o
        Voltar volta para o banco."""
        self.open_(base(bancos=BANKS, recorrencias=[RECURRING], beneficios=[VIP, INSURANCE, CREDIT]), ui={"tab": "mais", "maisTela": "bancos"})
        self.js("(T.openBank('b-azul'), true)")
        self.wait()
        self.assertEqual(self.texts('.page-sheet [data-a="ben-ver"]'), ["Ver os 2 benefícios"], "só a Ana tem")
        self.click('.page-sheet [data-a="ben-ver"]')
        self.assertEqual(self.sheet(), "Benefícios de Banco Azul · Ana")
        self.assertEqual(self.texts('#sheets .benefit-row .benefit-t b'), ["Sala VIP", "Seguro viagem"])
        self.click('#sheets [data-a="ben-usar"]')
        self.assertEqual(self.wait_for_notice("Sala VIP"), "Sala VIP: restam 4")
        self.assertEqual(self.text('#sheets .benefit-row .benefit-v b'), "restam 4", "a lista se refaz")
        self.click('#sheets [data-a="ben-editar"]')
        self.assertEqual(self.sheet(), "Editar benefício")
        self.click('#sheets .dialog-header [data-a="fechar"]')  # O X (o pé não tem o Cancelar)
        self.assertEqual(self.sheet(), "Benefícios de Banco Azul · Ana", "volta para a lista")
        self.click('#sheets .dialog-header [data-a="fechar"]')
        self.assertEqual(self.sheet(), "Editar banco", "e o Voltar, para o banco")

    def test_o_que_e_cada_um(self):
        """A leitura diz o que é cada benefício e o site; vai para o cadastro, aparece na lista (embaixo do nome) e no formulário, com Abrir o site;
        Explicar com IA preenche um já cadastrado."""
        self.open_asset()
        self.js("""(window.__benLer = T.api.benefitsRead, T.api.benefitsRead = async () => ({ beneficios: [{ nome: 'Clube Sabor', tipo: 'vantagem', renova: 'nunca',
            descricao: 'Clube de restaurantes: dois pratos pelo preço de um', url: 'https://clube.exemplo.com' }], oportunidades: [] }), true)""")
        self.addCleanup(lambda: self.js("(T.api.benefitsRead = window.__benLer, true)"))
        self.read_from_new()
        self.fill_in("#bler-txt", "Clube Sabor")
        self.read()
        self.assertEqual(self.text('#sheets .bler-it .benefit-desc'), "Clube de restaurantes: dois pratos pelo preço de um")
        self.click('#sheets [data-a="bler-salvar"]')
        b = self.data()["beneficios"][0]
        self.assertEqual((b["descricao"], b["url"]), ("Clube de restaurantes: dois pratos pelo preço de um", "https://clube.exemplo.com"))
        self.assertEqual(self.text('#beneficios .benefit-row .benefit-desc'), "Clube de restaurantes: dois pratos pelo preço de um", "na lista, embaixo")
        self.click('#app [data-a="ben-editar"]')
        self.assertEqual(self.pg.input_value('#fben-desc'), "Clube de restaurantes: dois pratos pelo preço de um")
        self.assertEqual(self.pg.get_attribute('.page-sheet a.benefit-site', "href"), "https://clube.exemplo.com")
        self.assertEqual(self.text('.page-sheet a.benefit-site'), "Abrir clube.exemplo.com")
        self.fill_in('#fben-site', "clube.exemplo.com")
        self.click('[data-a="fben-salvar"]:not([data-mais])')
        self.assertEqual(self.wait_for_notice("https"), "Use o endereço do site, começando com https://")
        self.fill_in('#fben-site', "")
        self.fill_in('#fben-desc', "")
        self.click('[data-a="fben-explicar"]')
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.FBEN.explicando")
        self.wait()
        self.assertEqual(self.pg.input_value('#fben-desc'), "Clube Sabor: benefício de exemplo, explicado pela IA simulada.")
        self.click('[data-a="fben-salvar"]:not([data-mais])')
        b = self.data()["beneficios"][0]
        self.assertEqual((b["descricao"], "url" in b), ("Clube Sabor: benefício de exemplo, explicado pela IA simulada.", False))

    def test_explicar_com_ia_aberto_e_o_erro_escrito(self):
        """Com o O que é fechado, o que a IA escreveu abre o campo; o que deu errado fica escrito embaixo do botão, e some ao tentar de novo."""
        gp = {"id": "bn-gp", "nome": "Saldo Loja de Apps", "origem": "", "tipo": "saldo", "total": 50, "moeda": "BRL", "renova": "nunca", "desde": "2026-10-01"}
        self.open_asset([gp])
        self.click('#app [data-a="ben-editar"]')
        self.click('.page-sheet .fold-c:has(#fben-desc) > .lbl')
        self.assertTrue(self.js("!!document.querySelector('.page-sheet .fold-c.shut #fben-desc')"), "fechado")
        self.js("(window.__explicar = window.GERENCIA_TESTE.api.benefitsExplain, true)")
        self.addCleanup(lambda: self.js("(window.GERENCIA_TESTE.api.benefitsExplain = window.__explicar, true)"))
        self.js("(window.GERENCIA_TESTE.api.benefitsExplain = () => Promise.reject(new Error('A IA não sabe o que é Saldo Loja de Apps.')), true)")
        self.click('[data-a="fben-explicar"]')
        self.pg.wait_for_selector('#sheets .msg-ai')
        self.assertEqual(self.text('#sheets .msg-ai'), "A IA não sabe o que é Saldo Loja de Apps.")
        self.js("(window.GERENCIA_TESTE.api.benefitsExplain = c => Promise.resolve({ descricao: 'Saldo para comprar apps e jogos na loja.' }), true)")
        self.click('[data-a="fben-explicar"]')
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.FBEN.explicando")
        self.wait()
        self.assertEqual(self.js("document.querySelectorAll('#sheets .msg-ai').length"), 0, "o erro sai")
        self.assertFalse(self.js("!!document.querySelector('.page-sheet .fold-c.shut #fben-desc')"), "o campo abre com o que a IA escreveu")
        self.assertEqual(self.pg.input_value('#fben-desc'), "Saldo para comprar apps e jogos na loja.")

    def test_identificar_beneficios_de_uma_assinatura(self):
        """Um gasto fixo, como uma assinatura, também dá benefícios: no fixo, Identificar benefícios abre a leitura por IA já com ele em De onde vêm
        (a assinatura com o nome dela); cadastrar volta para o fixo."""
        self.open_(base(bancos=BANKS, recorrencias=[RECURRING], beneficios=[CREDIT]), ui={"tab": "mais", "maisTela": "caixa"})
        self.click('#app [data-a="fixo"][data-id="r-sol"]')
        self.assertEqual(self.text('.page-sheet [data-a="ben-identificar"]'), "Identificar benefícios")
        self.assertEqual(self.text('.page-sheet .bank-account-ben-n'), "Ver o benefício", "os Créditos de uso do Plano Sol")
        self.click('.page-sheet [data-a="ben-identificar"]')
        self.assertEqual(self.sheet(), "Ler benefícios com IA")
        self.assertEqual(self.pg.input_value('.page-sheet select#bler-origem'), "fixo:r-sol", "já com a assinatura")
        self.fill_in("#bler-txt", self.TEXT)
        self.read()
        # O Identificar benefícios troca os de antes pelos de agora: vem tudo marcado, e o de mesmo nome continua com os usos de antes
        self.assertEqual(self.items()[1][:2], [True, "Créditos de uso"], "o já cadastrado também vem marcado (fica no lugar do de antes)")
        self.assertIn("Ficam no lugar do de agora.", self.text("#sheets .da-intro"))
        self.click('#sheets [data-a="bler-salvar"]')
        self.assertEqual(self.wait_for_notice("cadastrados"), "3 benefícios cadastrados, no lugar do de antes")
        self.assertEqual(self.sheet(), "Despesa", "volta para o fixo")
        self.assertEqual(self.text('.page-sheet .bank-account-ben-n'), "Ver os 3 benefícios", "os de agora, sem repetir")
        cred = [b for b in self.data()["beneficios"] if b["nome"] == "Créditos de uso"]
        self.assertEqual((len(cred), cred[0]["id"], cred[0]["usos"]), (1, CREDIT["id"], CREDIT.get("usos", [])), "um só, com o id e os usos de antes")
        self.assertEqual({b["origem"] for b in self.data()["beneficios"]}, {"fixo:r-sol"})

    def test_1_141_de_onde_vem_cada_um(self):
        """Sem De onde vêm, cada um vem com a origem que o texto diz (na conferência, «· de …») e é cadastrado com ela; o que não diz fica sem."""
        self.open_asset([])
        self.read_from_new()
        self.fill_in("#bler-txt", "6 acessos à sala VIP por ano no cartão do Banco Azul da Beto\nUS$ 100 em créditos de uso por mês no Plano Sol\nFrete grátis")
        self.read()
        self.assertEqual([i[:3] for i in self.items()], [[True, "Sala VIP", "6 por ano · de Banco Azul · Beto"],
                                                         [True, "Créditos de uso", "US$ 100 por mês · de Plano Sol"], [True, "Frete grátis", "Vantagem"]])
        self.click('#sheets [data-a="bler-salvar"]')
        self.assertEqual(self.wait_for_notice("cadastrados"), "3 benefícios cadastrados")
        self.assertEqual([(b["nome"], b["origem"]) for b in self.data()["beneficios"]],
                         [("Sala VIP", "conta:k-beto"), ("Créditos de uso", "fixo:r-sol"), ("Frete grátis", "")])

    def test_1_141_identificar_so_numa_assinatura(self):
        """O Identificar benefícios só num fixo da categoria Assinaturas; num outro fixo, só o Ver, quando já tem benefícios."""
        light_power = {"id": "r-luz", "tipo": "despesa", "descricao": "Conta de luz", "valor": 200, "dia": 10, "freq": "mensal", "inicio": "2026-01", "categoria": "c-casa"}
        new_one = {"id": "c-minhas", "nome": "Assinaturas", "cor": "#2f6fd6"}
        month = {"id": "r-mes", "tipo": "despesa", "descricao": "Clube Lua", "valor": 30, "dia": 3, "freq": "mensal", "inicio": "2026-01", "categoria": "c-minhas"}
        d = base(bancos=BANKS, recorrencias=[RECURRING, light_power, month], beneficios=[CREDIT, dict(INSURANCE, id="bn-luz", origem="fixo:r-luz")])
        d["categorias"] = [c for c in d.get("categorias", []) if c.get("id") != "c-assinaturas"] + [new_one]
        self.open_(d, ui={"tab": "mais", "maisTela": "caixa"})
        self.click('#app [data-a="fixo"][data-id="r-luz"]')
        self.assertEqual(self.account('.page-sheet [data-a="ben-identificar"]'), 0, "a conta de luz não é assinatura")
        self.assertEqual(self.text('.page-sheet .bank-account-ben-n'), "Ver o benefício", "o que já tem continua à vista")
        self.assertFalse(self.js("parseFloat(getComputedStyle(document.querySelector('.page-sheet .bank-account-ben-n')).marginTop) > 0"), "sem o vão de cima")
        self.click('#sheets .dialog-header [data-a="fechar"]')
        self.click('#app [data-a="fixo"][data-id="r-mes"]')
        self.assertEqual(self.text('.page-sheet [data-a="ben-identificar"]'), "Identificar benefícios", "uma categoria chamada Assinaturas")
        self.assertEqual(self.account('.page-sheet .bank-account-ben-n'), 0)

    def test_sem_identificar_num_recebimento_nem_num_lancamento_avulso(self):
        salt = {"id": "r-sal", "tipo": "receita", "descricao": "Salário", "valor": 5000, "dia": 5, "freq": "mensal", "inicio": "2026-01", "categoria": "c-salario"}
        self.open_(base(bancos=BANKS, recorrencias=[RECURRING, salt]), ui={"tab": "mais", "maisTela": "caixa"})
        self.click('#app [data-a="fixo"][data-id="r-sal"]')
        self.assertEqual(self.account('.page-sheet [data-a="ben-identificar"]'), 0, "recebimento não dá benefício")
        self.js("(T.closeSheet(true), T.openEntry(null, { tipo: 'despesa' }), true)")
        self.wait()
        self.assertEqual(self.account('.page-sheet [data-a="ben-identificar"]'), 0, "um gasto avulso também não")

    def test_imagem_voltar_e_nada_achado(self):
        from tests.test_screen_ia import _DROP
        self.open_asset()
        self.read_from_new()
        self.fill_in("#bler-txt", "Nada que sirva")
        self.read()
        self.assertEqual((self.sheet(), self.text("#sheets .msg-error")), ("Colar mensagem", "A IA não achou benefícios nem oportunidades aqui."))
        self.fill_in("#bler-txt", "")
        self.assertEqual(self.account("#sheets .msg-error"), 0, "digitando, o aviso sai")
        self.pg.evaluate(_DROP, {"como": "colar", "tipo": "png", "nome": "beneficios.png"})
        self.pg.wait_for_selector("#sheets .ai-prev")
        self.assertEqual(self.text("#sheets .ai-prev b"), "beneficios.png")
        self.read()
        self.assertEqual([x[1] for x in self.items()], ["Sala VIP", "Créditos de uso", "Seguro viagem", "Sem anuidade"], "e embaixo a oportunidade")
        self.assertEqual(self.items()[0][2], "6 por ano · com 1 acompanhante")
        self.click('#sheets [data-a="bler-voltar"]')
        self.assertEqual(self.sheet(), "Colar mensagem")
        self.assertEqual(self.text("#sheets .ai-prev b"), "beneficios.png", "a imagem continua")
        self.click('#sheets [data-a="bler-arq-rm"]')
        self.assertEqual(self.account("#sheets .ai-prev"), 0)
        self.go_back()
        self.assertEqual(self.sheet(), "Novo benefício", "o Voltar do celular volta para o Novo benefício")
        self.go_back()
        self.assertIsNone(self.sheet())
        self.assertEqual(self.data()["beneficios"], [])

    def test_ia_simulada_igual_a_do_servidor(self):
        from services import benefit_reading as B  # o screen_base põe app no caminho
        text = (self.TEXT + "\nSala VIP liberada\n2 visitas ao lounge ao ano, com 2 acompanhantes\nR$ 50 de bônus\nSeguro celular; Cashback de 1%"
                 "\nAnuidade grátis com R$ 50 mil investidos\nSala VIP gastando R$ 3.000 por mês\nPlano Família por R$ 34,99 por mês\nPlano Anual por R$ 300 por ano")
        self.open_asset()
        js = self.js("T.simulateBenefits(" + __import__("json").dumps(text) + ")")
        self.assertEqual(js, B.clear(B.mocked(text), text)[0])
        self.assertEqual(self.js("T.simulateGoals(" + __import__("json").dumps(text) + ")"), B.clear_goals(B.mocked(text), text)[0])
        t2 = text + "\nPróximo nível: Black, a partir de R$ 100 mil investidos"
        self.assertEqual(self.js("T.simulateBenefits(" + __import__("json").dumps(t2) + ")"), B.clear(B.mocked(t2), t2)[0])
        self.assertEqual(self.js("T.simulateNext(" + __import__("json").dumps(t2) + ")"), B.clear_next(B.mocked(t2), t2), "1.74.2: o próximo nível")

    def test_oportunidades_na_mesma_leitura(self):
        """A leitura também acha o que a pessoa ganha a mais cumprindo uma condição; elas vêm embaixo, em Oportunidades, marcadas (a mesma condição
        já cadastrada vem desmarcada), e vão para Mais › Benefícios › Oportunidades."""
        already = {"id": "mt-ja", "tipo": "gasto", "origem": "conta:k-ana", "valor": 3000, "periodo": "mes", "ganha": "Sala VIP"}
        self.open_asset(metas=[already])
        self.read_from_new("conta:k-ana")
        self.fill_in("#bler-txt", "Frete grátis\nAnuidade grátis com R$ 50 mil investidos\nSala VIP gastando R$ 3.000 por mês")
        self.read()
        self.assertEqual(self.sheet(), "Benefícios encontrados")
        self.assertEqual(self.text("#sheets .bler-sec"), "Oportunidades")
        self.assertEqual(self.items(), [[True, "Frete grátis", "Vantagem", ""], [True, "Sem anuidade", "Investindo R$ 50 mil", ""],
                                        [False, "Sala VIP", "Gastando R$ 3.000 por mês no crédito", "já cadastrado"]])
        self.assertEqual(self.text('#sheets [data-a="bler-salvar"]'), "Adicionar 2")
        self.click('#sheets [data-a="bler-salvar"]')
        self.assertEqual(self.wait_for_notice("cadastrad"), "1 benefício e 1 oportunidade cadastrados")
        m = self.data()["metas"][1]
        self.assertEqual({k: v for k, v in m.items() if k != "id"},
                         {"tipo": "investido", "origem": "conta:k-ana", "valor": 50000, "ganha": "Sem anuidade", "trecho": "Anuidade grátis com R$ 50 mil investidos"})
        # só oportunidades
        self.assertIsNone(self.sheet(), "cadastrou: fecha também o Novo benefício")
        self.read_from_new()
        self.fill_in("#bler-txt", "Plano Família por R$ 34,99 por mês")
        TestReadWithAI.read(self)
        self.assertEqual(self.sheet(), "Oportunidades encontradas")
        self.assertEqual(self.account("#sheets .bler-sec"), 0, "sem benefícios, sem o título")
        self.assertEqual(self.items(), [[True, "Plano Família", "Plano Plano Família por R$ 34,99 por mês", ""]])
        self.click('#sheets [data-a="bler-meta"][data-v="0"]')
        self.assertTrue(self.js("document.querySelector('[data-a=\"bler-salvar\"]').disabled"), "nada marcado")
        self.click('#sheets [data-a="bler-meta"][data-v="0"]')
        self.click('#sheets [data-a="bler-salvar"]')
        self.assertEqual(self.wait_for_notice("cadastrada"), "Oportunidade cadastrada")
        # de uma assinatura: um plano que não custa mais que o de agora (R$ 110) não é oportunidade
        self.read_from_new("fixo:r-sol")
        self.fill_in("#bler-txt", "Plano Básico por R$ 50 por mês\nPlano Família por R$ 150 por mês")
        self.read()
        self.assertEqual([x[1] for x in self.items()], ["Plano Família"])

    def test_1_108_o_mais_do_meio_cria_um_beneficio(self):
        """PADROES.md: o Adicionar do meio sabe onde está: em Mais › Benefícios, um benefício novo."""
        self.open_asset(ajustes={"corrigir": True, "ia": False})
        # A escolha, com o Benefício e a Oportunidade
        self.assertEqual((self.pg.get_attribute("#nav .add", "aria-label"), self.pg.get_attribute("#nav .add", "title")), ("Adicionar", "Adicionar"))
        self.click("#nav .add")
        self.assertEqual(self.sheet(), "Adicionar")
        self.assertEqual(self.texts("#sheets .op-t b"), ["Benefício", "Oportunidade"])
        self.click('#sheets [data-a="ben-novo"]')
        self.assertEqual(self.sheet(), "Novo benefício")
        self.js("(T.closeSheet(true), true)")
        self.click("#nav .add")
        self.click('#sheets [data-a="meta-nova"]')
        self.assertEqual(self.sheet(), "Nova oportunidade")

    def test_sem_ia_so_cadastrar(self):
        self.open_asset(ajustes={"corrigir": True, "ia": False})
        self.assertEqual(self.texts("#beneficios > .btn"), [], "1.174.0: sem o Novo benefício na tela (o Adicionar do alto)")
        self.open_asset([VIP], ajustes={"corrigir": True, "ia": False})
        self.assertEqual(self.texts("#beneficios > .btn, #ben-cartoes > .btn"), [], "1.174.0: também com benefícios")
        self.assertEqual(self.account('[data-a="ben-ler"]'), 0)
        self.new_item()
        self.assertEqual(self.account('#sheets .imp-field'), 0, "sem a IA, sem os quadrinhos")


class TestOpportunities(BenScreen):
    """Mais › Benefícios › Oportunidades: o que falta para ganhar mais, investindo (a anuidade grátis com R$ 50 mil investidos; o próximo nível da
    conta), gastando no cartão (a sala VIP gastando R$ 3 mil por mês) ou mudando de plano (o de 2 TB por R$ 130 em vez de R$ 110). Da mais perto
    para a mais longe; as que já dão no fim."""
    CDB = {"id": "i-cdb", "nome": "CDB", "banco": "b-azul", "conta": "k-ana", "titular": "meu", "valor": 45000, "data_valor": "2026-11-02", "indexador": "pre", "taxa": 10}
    ANNUAL_FEE = {"id": "mt-anu", "tipo": "investido", "origem": "conta:k-ana", "valor": 50000, "ganha": "Sem anuidade"}
    VIP = {"id": "mt-vip", "tipo": "gasto", "origem": "conta:k-ana", "valor": 3000, "periodo": "mes", "ganha": "Sala VIP"}
    SPACE = {"id": "mt-2tb", "tipo": "plano", "origem": "fixo:r-sol", "valor": 130, "periodo": "mes", "ganha": "Mais espaço", "plano": "2 TB"}
    CASHBACK = {"id": "mt-cb", "tipo": "gasto", "origem": "conta:k-ana", "valor": 2000, "periodo": "mes", "ganha": "Cashback"}

    def open_goals(self, goals=(), **more):
        import copy
        banks = copy.deepcopy(BANKS)
        banks[0]["contas"][1].update(meta_nivel="Black", meta_valor=100000)  # o próximo nível do Beto, em Editar banco
        purchase = lambda day, v: {"id": "l-" + day, "tipo": "despesa", "descricao": "Compra", "valor": v, "data": day, "cartao": True, "conta": "k-ana",  # noqa: E731
                                 "categoria": "c-mercado", "pago": True}
        d = base(bancos=banks, recorrencias=[RECURRING], investimentos=[self.CDB], metas=list(goals),
                 lancamentos=[purchase("2026-07-10", 2400), purchase("2026-08-10", 2500), purchase("2026-09-10", 2600)])  # as faturas de ago, set e out
        d.update(more)
        self.open_(d, ui=ASSETS)

    def goals(self):
        return self.js("""[...document.querySelectorAll('#metas .benefit-row')].map(r => [r.querySelector('.benefit-t b').textContent, r.querySelector('.benefit-t > span').textContent,
            (r.querySelector('.benefit-v b') || {}).textContent || '', (r.querySelector('.benefit-v small') || {}).textContent || ''])""")

    def test_lista_da_mais_perto_para_a_mais_longe(self):
        self.open_goals([self.CASHBACK, self.SPACE, self.VIP, self.ANNUAL_FEE])
        self.assertEqual(self.text("#metas .more-head h2"), "Para ganhar mais", "1.127.0: o cartão com o nome do que tem")
        self.assertEqual(self.goals(), [
            ["Sem anuidade", "Banco Azul · Ana · com R$ 50 mil investidos", "faltam R$ 5.000", "tem R$ 45 mil"],
            ["Sala VIP", "Banco Azul · Ana · gastando R$ 3.000 por mês no crédito", "faltam R$ 500", "média R$ 2.500"],
            ["Mais espaço", "Plano Sol · 2 TB por R$ 130,00 por mês", "+R$ 20,00", "por mês"],
            ["Nível Black", "Banco Azul · Beto · com R$ 100 mil investidos", "faltam R$ 100 mil", "tem R$ 0"],
            ["Cashback", "Banco Azul · Ana · gastando R$ 2.000 por mês no crédito", "Já dá", "média R$ 2.500"]])
        self.assertEqual(self.js("[...document.querySelectorAll('#metas .benefit-bar i')].map(i => i.style.width)"), ["90%", "83.3%", "0%", "100%"])
        # o nível abre o banco (é de lá, em Editar banco); as outras, o formulário
        self.click('#metas [data-a="banco"]')
        self.assertEqual(self.sheet(), "Editar banco")
        self.js("(T.closeSheet(true), true)")
        self.click('#metas [data-a="meta-editar"][data-id="mt-vip"]')
        self.assertEqual(self.sheet(), "Editar oportunidade")
        self.assertEqual(self.text("#fmeta-st"), "Sua média no crédito: R$ 2.500 por mês. Faltam R$ 500.")

    def test_1_137_investindo_com_os_cartoes(self):
        """O Quais cartões também no Investindo, com o Nenhum de início; a conta sem cartão nenhum não tem o campo."""
        self.open_goals(bancos=BANKS)
        BenScreen.new_item(self, "meta-nova")
        self.fill_in("#fmeta-gain", "Cartão Black")
        self.fill_in("#fmeta-value", "50.000")
        self.assertEqual(self.account('.page-sheet [data-a="fmeta-cartao"]'), 0, "os cartões vêm depois da conta")
        self.click('.page-sheet [data-a="fmeta-origem"][data-v="conta:k-ana"]')
        self.assertEqual(self.texts('.page-sheet [data-a="fmeta-cartao"]'), ["Nenhum", "Débito", "Crédito"])
        self.assertEqual(self.texts('.page-sheet [data-a="fmeta-cartao"][aria-checked="true"]'), ["Nenhum"])
        self.click('.page-sheet [data-a="fmeta-cartao"][data-v="credito"]')
        self.click('.page-sheet [data-a="fmeta-salvar"]:not([data-mais])')
        self.wait_for_notice("cadastrada")
        m = self.data()["metas"][0]
        self.assertEqual([m["tipo"], m["cartoes"]], ["investido", ["credito"]])
        self.assertEqual(self.goals()[-1][1], "Banco Azul · Ana · com R$ 50 mil investidos · cartão de crédito")
        # o Nenhum não guarda a lista
        self.click('#metas [data-a="meta-editar"]')
        self.assertEqual(self.texts('.page-sheet [data-a="fmeta-cartao"][aria-checked="true"]'), ["Crédito"])
        self.click('.page-sheet [data-a="fmeta-cartao"][data-v="nenhum"]')
        self.click('.page-sheet [data-a="fmeta-salvar"]:not([data-mais])')
        self.wait_for_notice("salva")
        self.assertNotIn("cartoes", self.data()["metas"][0])
        self.assertEqual(self.goals()[-1][1], "Banco Azul · Ana · com R$ 50 mil investidos")
        # uma conta sem débito nem crédito: sem o campo
        without = [dict(BANKS[0]), {"id": "b-roxo", "nome": "Banco Roxo", "contas": [{"id": "k-roxo", "pessoa": "Beto", "cartao": False, "debito": False}]}]
        self.open_goals(bancos=without)
        BenScreen.new_item(self, "meta-nova")
        self.click('.page-sheet [data-a="fmeta-origem"][data-v="conta:k-roxo"]')
        self.assertEqual(self.account('.page-sheet #fmeta-cards-l'), 0)

    def test_sem_como_saber(self):
        no_card = dict(self.VIP, id="mt-x", origem="conta:k-verde")
        no_statement = dict(self.VIP, id="mt-y", origem="conta:k-beto")
        self.open_goals([no_card, no_statement, dict(self.ANNUAL_FEE, origem="conta:sumiu")], bancos=BANKS)
        self.assertEqual([m[3] for m in self.goals()], ["A conta não tem esse cartão", "Sem gastos nos últimos 3 meses", "Diga de onde vem"])
        self.assertEqual(self.goals()[2][1], "Conta apagada · com R$ 50 mil investidos")

    def test_vazio(self):
        self.open_goals(bancos=BANKS)
        self.assertEqual(self.text("#metas .empty-text"), "Nenhuma oportunidade. Toque em Adicionar.")
        # A leitura com IA nos quadrinhos do alto da Nova oportunidade, como no Novo benefício; sem o Nova oportunidade no cartão, ela vem do
        # Adicionar
        self.assertEqual(self.texts("#metas > .btn"), [])
        self.assertEqual(self.account('[data-a="meta-ler"]'), 0)
        BenScreen.read_from_new(self, meta=True)
        self.assertEqual(self.sheet(), "Colar mensagem")
        self.fill_in("#bler-txt", "Plano Básico por R$ 50 por mês\nPlano Família por R$ 150 por mês")
        TestReadWithAI.read(self)
        self.assertEqual(self.sheet(), "Oportunidades encontradas")
        self.click('#sheets [data-a="bler-salvar"]')
        self.assertEqual(self.wait_for_notice("cadastradas"), "2 oportunidades cadastradas")
        self.assertIsNone(self.sheet(), "fecha também a Nova oportunidade")
        self.open_goals(bancos=BANKS, ajustes={"corrigir": True, "ia": False})
        self.assertEqual(self.text("#metas .empty-text"), "Nenhuma oportunidade. Toque em Adicionar.")
        self.assertEqual(self.texts("#metas > .btn"), [])

    def test_1_127_1_os_campos_de_texto_fecham(self):
        """Todo campo com título fecha, também os de texto, com o escrito ao lado; o O que ganha (o nome do que se cria) não fecha."""
        self.open_goals(bancos=BANKS)
        BenScreen.new_item(self, "meta-nova")
        self.assertEqual(self.account('.page-sheet .form-field:has(#fmeta-gain).fold-c'), 0, "o nome não fecha")
        self.fill_in("#fmeta-value", "50.000")
        self.click('.page-sheet .form-field:has(#fmeta-value) > label')
        self.assertEqual(self.account('.page-sheet .form-field:has(#fmeta-value).fold-c.shut'), 1, "o Investimento pedido fecha")
        self.assertEqual(self.text('.page-sheet .form-field:has(#fmeta-value) > label .fl-val'), "· R$ 50.000")
        self.assertNotEqual(self.js("document.activeElement && document.activeElement.id"), "fmeta-value", "o toque no título não põe o foco no campo")
        self.click('.page-sheet .form-field:has(#fmeta-value) > label')
        self.assertEqual(self.account('.page-sheet .form-field:has(#fmeta-value).shut'), 0)
        self.click('.page-sheet [data-a="fmeta-seg"][data-k="tipo"][data-v="plano"]')
        self.assertEqual(self.account('.page-sheet .form-field:has(#fmeta-plan).fold-c'), 1, "o Plano fecha")
        self.assertEqual(self.account('.page-sheet .form-field:has(#fmeta-value).fold-c'), 1, "o Preço do plano fecha")
        self.assertEqual(self.text('.page-sheet .form-field:has(#fmeta-plan) > label .fl-val'), "· Nenhum", "sem nada escrito; sem o (opcional)")
        # com o erro, o campo fica aberto
        self.fill_in("#fmeta-value", "")
        self.fill_in("#fmeta-gain", "Sala VIP")
        self.click('.page-sheet .form-field:has(#fmeta-value) > label')
        self.assertEqual(self.account('.page-sheet .form-field:has(#fmeta-value).shut'), 1)
        self.click('.page-sheet [data-a="fmeta-salvar"]:not([data-mais])')
        self.wait_for_notice("Diga o valor")
        self.assertEqual(self.account('.page-sheet .form-field:has(#fmeta-value).shut'), 0, "com o erro, aberto")
        self.assertEqual(self.js("JSON.parse(localStorage.getItem('gerencia.campos') || '[]').filter(k => /Preço|Pede/.test(k))"), ["c:Preço do plano"], "o aparelho lembra; aberto só pelo erro")
        self.click('.page-sheet .form-field:has(#fmeta-value) > label')  # o toque tira do que o aparelho lembra (os outros testes escrevem nele)
        self.assertEqual(self.js("JSON.parse(localStorage.getItem('gerencia.campos') || '[]').filter(k => /Preço|Pede/.test(k))"), [])

    def test_cadastrar_editar_e_apagar(self):
        self.open_goals(bancos=BANKS)
        BenScreen.new_item(self, "meta-nova")
        self.assertEqual(self.sheet(), "Nova oportunidade")
        origins = lambda: self.texts('.page-sheet [data-a="fmeta-origem"]')  # noqa: E731
        # As contas, só Banco · Pessoa
        self.assertEqual(origins(), ["Banco Azul · Ana", "Banco Azul · Beto", "Banco Verde · Ana"], "investindo: todas as contas")
        self.assertEqual(self.text(".page-sheet #fmeta-origin-l"), "Qual conta")
        self.assertEqual(self.account('.page-sheet #fmeta-gain[data-sug], .page-sheet #dl-meta'), 0, "o O que ganha sem sugestões")
        self.click('.page-sheet [data-a="fmeta-salvar"]:not([data-mais])')
        self.assertEqual(self.wait_for_notice("Diga"), "Diga o que ganha.")
        self.fill_in("#fmeta-gain", "Sala VIP")
        self.click('.page-sheet [data-a="fmeta-seg"][data-k="tipo"][data-v="gasto"]')
        self.assertEqual(origins(), ["Banco Azul · Ana", "Banco Azul · Beto", "Banco Verde · Ana"], "gastando: a conta primeiro (também a sem cartão de crédito)")
        self.assertEqual(self.text(".page-sheet #fmeta-origin-l"), "Qual conta")
        self.assertEqual(self.account('.page-sheet [data-a="fmeta-cartao"]'), 0, "os cartões vêm depois da conta")
        self.click('.page-sheet [data-a="fmeta-salvar"]:not([data-mais])')
        self.assertEqual(self.wait_for_notice("Diga o valor"), "Diga o valor.")
        self.fill_in("#fmeta-value", "36.000")
        self.click('.page-sheet [data-a="fmeta-seg"][data-k="periodo"][data-v="ano"]')
        self.click('.page-sheet [data-a="fmeta-salvar"]:not([data-mais])')
        self.assertEqual(self.wait_for_notice("Escolha"), "Escolha a conta.")
        self.click('.page-sheet [data-a="fmeta-origem"][data-v="conta:k-ana"]')
        # Os cartões da conta, o débito e o crédito;
        cart = lambda: self.texts('.page-sheet [data-a="fmeta-cartao"][aria-checked="true"]')  # noqa: E731
        self.assertEqual(self.text(".page-sheet #fmeta-cards-l"), "Quais cartões")
        self.assertEqual(self.texts('.page-sheet [data-a="fmeta-cartao"]'), ["Nenhum", "Débito", "Crédito"])
        self.assertEqual(cart(), ["Nenhum"], "de início, o Nenhum")
        self.assertEqual(self.text("#fmeta-st"), "Sua média na conta: R$ 2.500 por mês. Faltam R$ 500.", "R$ 36 mil por ano são R$ 3 mil por mês")
        self.click('.page-sheet [data-a="fmeta-cartao"][data-v="credito"]')
        self.assertEqual(cart(), ["Crédito"], "um cartão tira o Nenhum")
        self.assertEqual(self.text("#fmeta-st"), "Sua média no crédito: R$ 2.500 por mês. Faltam R$ 500.")
        self.fill_in("#fmeta-value", "24.000")
        self.assertEqual(self.text("#fmeta-st"), "Sua média no crédito: R$ 2.500 por mês. Já dá.", "muda enquanto digita")
        self.click('.page-sheet [data-a="fmeta-cartao"][data-v="debito"]')
        self.assertEqual(self.text("#fmeta-st"), "Sua média no débito e no crédito: R$ 2.500 por mês. Já dá.")
        self.click('.page-sheet [data-a="fmeta-cartao"][data-v="credito"]')
        self.assertEqual(self.text("#fmeta-st"), "Sem gastos nos últimos 3 meses.", "só o débito: nada no débito")
        self.click('.page-sheet [data-a="fmeta-cartao"][data-v="debito"]')
        self.assertEqual(cart(), ["Nenhum"], "sem nenhum cartão, volta o Nenhum")
        self.click('.page-sheet [data-a="fmeta-cartao"][data-v="debito"]')
        self.click('.page-sheet [data-a="fmeta-cartao"][data-v="credito"]')
        self.click('.page-sheet [data-a="fmeta-cartao"][data-v="nenhum"]')
        self.assertEqual(cart(), ["Nenhum"], "o Nenhum tira os cartões")
        self.click('.page-sheet [data-a="fmeta-cartao"][data-v="debito"]')
        self.click('.page-sheet [data-a="fmeta-origem"][data-v="conta:k-verde"]')
        self.assertEqual(self.texts('.page-sheet [data-a="fmeta-cartao"]'), ["Nenhum", "Débito"], "a conta sem cartão de crédito: só o débito")
        self.assertEqual(cart(), ["Débito"])
        self.click('.page-sheet [data-a="fmeta-cartao"][data-v="nenhum"]')
        self.click('.page-sheet [data-a="fmeta-origem"][data-v="conta:k-ana"]')
        self.assertEqual(cart(), ["Nenhum"])
        self.click('.page-sheet [data-a="fmeta-salvar"]:not([data-mais])')
        self.assertEqual(self.wait_for_notice("cadastrada"), "Oportunidade cadastrada")
        m = self.data()["metas"][0]
        self.assertEqual({k: v for k, v in m.items() if k != "id"},
                         {"tipo": "gasto", "origem": "conta:k-ana", "valor": 24000, "ganha": "Sala VIP", "periodo": "ano", "cartoes": []})
        self.assertEqual(self.goals()[-1], ["Sala VIP", "Banco Azul · Ana · gastando R$ 2.000 por mês na conta", "Já dá", "média R$ 2.500"])
        # mudar para outro plano: o fixo numa caixa de seleção
        self.click('#metas [data-a="meta-editar"]')
        self.click('.page-sheet [data-a="fmeta-seg"][data-k="tipo"][data-v="plano"]')
        self.assertEqual(origins(), [], "sem botões")
        self.assertEqual(self.texts('.page-sheet select#fmeta-origem option'), ["Escolha", "Plano Sol"])
        self.assertEqual(self.text(".page-sheet #fmeta-origin-l"), "Qual assinatura")
        self.pg.select_option("#fmeta-origem", "fixo:r-sol")
        self.fill_in("#fmeta-plan", "2 TB")
        self.fill_in("#fmeta-value", "130")
        self.click('.page-sheet [data-a="fmeta-seg"][data-k="periodo"][data-v="mes"]')
        self.assertEqual(self.text("#fmeta-st"), "Você paga R$ 110,00 por mês. São R$ 20,00 a mais.")
        self.click('.page-sheet [data-a="fmeta-salvar"]:not([data-mais])')
        self.assertEqual(self.wait_for_notice("salva"), "Oportunidade salva")
        self.assertEqual([m["tipo"], m["plano"], m["valor"], "cartoes" in m] if (m := self.data()["metas"][0]) else None, ["plano", "2 TB", 130, False])
        # No pé, só a lixeira, antes do Salvar
        self.click('#metas [data-a="meta-editar"]')
        self.assertEqual(self.account('.dialog-header [data-a="fmeta-excluir"]'), 0)
        self.assertEqual(self.pg.eval_on_selector_all('.dialog-footer .btn', 'bs => bs.map(b => [b.dataset.a, b.textContent.trim(), b.getAttribute("aria-label")])'),
                         [["fmeta-excluir", "", "Apagar"], ["fmeta-salvar", "Salvar", None]])
        self.click('.dialog-footer [data-a="fmeta-excluir"]')
        self.assertEqual(self.sheet(), "Apagar oportunidade?")
        self.click('.dialog-footer [data-a="confirmar"]')
        self.assertEqual(self.wait_for_notice("apagada"), "Oportunidade apagada")
        self.assertEqual(self.data()["metas"], [])


class TestNoticesAndCount(BenScreen):
    def test_avisos_do_inicio(self):
        near = dict(VIP, desde="2025-11-20")  # renova em 20/11/2026: o que sobrou vence em 19/11
        recurring_end = dict(RECURRING, fim="2026-10")
        self.open_(base(bancos=BANKS, recorrencias=[recurring_end], beneficios=[near, CREDIT]), ui={"tab": "inicio"})
        screen = " ".join(self.screen().split())
        self.assertIn("Benefício para usar Sala VIP (4) até 19/11", screen, "os dois usos foram neste período")
        self.assertIn("Benefício que vai parar Créditos de uso: o fixo Plano Sol acabou", screen)
        self.click('[data-a="mais-tela"][data-v="beneficios"]')
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.maisTela]"), ["mais", "beneficios"])

    def test_contagem_nos_fixos_e_nos_bancos(self):
        self.open_(base(bancos=BANKS, recorrencias=[RECURRING], beneficios=[VIP, CREDIT, INSURANCE]), ui={"tab": "mais", "maisTela": "caixa"})
        self.assertIn("1 benefício", self.row("#fixos .bank-row", "Plano Sol"))
        self.open_(base(bancos=BANKS, recorrencias=[RECURRING], beneficios=[VIP, CREDIT, INSURANCE]), ui={"tab": "mais", "maisTela": "bancos"})
        self.assertEqual(self.row(".bank-row", "Banco Azul"), "B Banco Azul", "1.141.1: nos Bancos, só o nome")


FLIES = {"id": "bn-voa", "tipo": "milhas", "nome": "Voa Mais", "pessoa": "Ana", "origem": "conta:k-ana", "saldo": 12300, "saldo_em": "2026-10-01",
       "nivel": "Prata", "proximo": {"nivel": "Ouro", "pede": 25000, "tem": 3200, "unidade": "milhas"},
       "vencem": [{"qtd": 2000, "data": "2026-12-31"}], "resgates": [{"nome": "Cidade A – Cidade B", "milhas": 7500}, {"nome": "Cidade A – Cidade C", "milhas": 12500}],
       "usos": [{"id": "u1", "data": "2026-10-20", "qtd": 1000}]}


class TestMiles(BenScreen):
    """O tipo Milhas: o programa de uma pessoa, com o saldo, o nível, o que vence e o próximo nível (nas Oportunidades); Resgatei desconta; Ler com
    IA põe no formulário o que leu do print e da página do programa."""

    def test_lista_oportunidade_e_aviso(self):
        self.open_asset([FLIES, VIP])
        self.assertEqual(self.texts("#beneficios .benefit-group-header b"), ["Milhas"], "as milhas em cima")
        self.assertEqual(self.texts("#ben-cartoes .benefit-group-header b")[0], "Banco Azul · Ana", "1.161.0: a do cartão, no Benefícios de Cartões")
        self.assertEqual(self.rows()[0], ["Voa Mais · Ana", "Prata · vencem 2.000 em 31/12/2026 · dá para 1 troca", "11.300", "milhas"])
        meta = self.js("""(() => { const r = [...document.querySelectorAll('#metas .meta-row')].find(x => /Ouro/.test(x.textContent));
            return [r.querySelector('.benefit-t b').textContent, r.querySelector('.benefit-t > span').textContent, r.querySelector('.benefit-v b').textContent, r.querySelector('.benefit-v small').textContent]; })()""")
        self.assertEqual(meta, ["Nível Ouro", "Voa Mais · Ana · com 25.000 milhas qualificáveis", "faltam 21.800", "milhas · tem 3.200"])
        self.open_(base(bancos=BANKS, recorrencias=[RECURRING], beneficios=[FLIES]), ui={"tab": "inicio"})
        self.assertIn("Milhas que vencem Voa Mais · Ana: 2.000 em 31/12", " ".join(self.screen().split()))
        # com investimentos, o Início também mostra os avisos dos benefícios
        inv = {"id": "i1", "nome": "CDB Azul", "banco": "b-azul", "tipo": "cdb", "indexador": "cdi_pct", "taxa": 100, "valor": 1000, "data_valor": "2026-11-01", "inicio": "2026-01-01"}
        self.open_(base(bancos=BANKS, recorrencias=[RECURRING], beneficios=[FLIES], investimentos=[inv]), ui={"tab": "inicio"})
        self.assertIn("Milhas que vencem Voa Mais · Ana: 2.000 em 31/12", " ".join(self.screen().split()))

    def test_resgatei_desconta(self):
        self.open_asset([FLIES])
        self.assertEqual(self.text("#beneficios .miles-row .benefit-use"), "Resgatei")
        self.click('#beneficios .miles-row [data-a="ben-usar"]')
        self.assertEqual(self.sheet(), "Quantas milhas resgatou de Voa Mais · Ana?")
        self.fill_in("#fben-used", "500")
        self.click('#sheets [data-a="fben-usou"]')
        self.assertEqual(self.wait_for_notice("Voa Mais"), "Voa Mais · Ana: ficam 10.800 milhas")
        self.assertEqual(self.rows()[0][2], "10.800")
        # o saldo que o programa mostra já vem sem o resgate de hoje: ele não desconta de novo
        self.click('#beneficios .miles-row [data-a="ben-editar"]')
        self.fill_in("#fben-balance", "10.700")
        self.click('#sheets [data-a="fben-salvar"]')
        self.assertEqual(self.rows()[0][2], "10.700")
        # a página do programa: sem o https://, ele entra; o que não é um endereço é dito, em vez de sumir
        self.click('#beneficios .miles-row [data-a="ben-editar"]')
        self.fill_in("#fben-url", "não sei")
        self.click('#sheets [data-a="fben-salvar"]')
        self.assertEqual((self.sheet(), self.notice()), ("Editar benefício", "Use o endereço da página, começando com https://"))
        self.fill_in("#fben-url", "voamais.example/ana")
        self.click('#sheets [data-a="fben-salvar"]')
        self.assertEqual(self.data()["beneficios"][0]["url"], "https://voamais.example/ana")

    def test_cadastrar_lendo_o_print_e_a_pagina(self):
        self.open_asset([])
        self.new_item()
        self.click('#sheets [data-a="fben-seg"][data-k="tipo"][data-v="milhas"]')
        # O mesmo título
        self.assertEqual(self.sheet(), "Novo benefício")
        self.assertEqual(self.js("[...document.querySelectorAll('#sheets .dialog-body > .form-field')].slice(0, 3).map(c => c.matches('.imp-field') ? 'ia' : c.querySelector('#fben-nome') ? 'nome' : c.querySelector('[data-k=\"tipo\"]') ? 'tipo' : '?')"),
                         ["nome", "ia", "tipo"], "o Nome em primeiro, a leitura e o Tipo nos mesmos lugares")
        self.fill_in("#fben-nome", "Voa Mais")
        self.fill_in("#fben-person", "Ana")
        # o print da conta (aqui, o texto dele): saldo, nível, qualificáveis e o que vence
        self.click('#sheets .imp-tile[data-ini="texto"]')
        self.assertEqual(self.sheet(), "Colar mensagem")
        self.assertEqual(self.js("document.querySelectorAll('#sheets [data-a=\"bler-origem\"]').length"), 0, "sem De onde vêm")
        self.fill_in("#bler-txt", "Saldo: 12.000 milhas\nNível: Prata\nMilhas qualificáveis: 5.000\n3.000 milhas vencem em 31/01/2027")
        TestReadWithAI.read(self)
        self.assertEqual(self.sheet(), "Novo benefício", "volta ao formulário")
        self.assertEqual(self.wait_for_notice("Lido"), "Lido: saldo, nível, qualificáveis, o que vence. Confira e salve.")
        self.assertEqual([self.js(f"document.getElementById('{i}').value") for i in ("fben-balance", "fben-level", "fben-has", "fben-due", "fben-venc-data")],
                         ["12.000", "Prata", "5.000", "3.000", "2027-01-31"], "1.192.0: com o ponto de milhar")
        # a página do programa: o próximo nível, as vantagens, a tabela de resgate e como trocar
        self.click('#sheets .imp-tile[data-ini="texto"]')
        self.fill_in("#bler-txt", "voamais.exemplo/niveis")
        TestReadWithAI.read(self)
        self.assertEqual(self.wait_for_notice("Lido"), "Lido: próximo nível, 2 vantagens, 3 trocas, como trocar. Confira e salve.")
        self.assertEqual(self.js("document.getElementById('fmil-st').textContent"), "Faltam 20.000 milhas qualificáveis para o Ouro.")
        swaps = self.js("[...document.querySelectorAll('#sheets .miles-list li')].filter(l => l.querySelector('b')).map(l => [...l.children].map(c => c.textContent).join(' '))")
        self.assertEqual(swaps[:3], ["Cidade A – Cidade B 7.500 já dá", "Cidade A – Cidade C 12.500 faltam 500", "Cidade A – Cidade D 30.000 faltam 18.000"])
        self.click('#sheets [data-a="fben-salvar"]:not([data-mais])')
        self.wait()
        b = self.data()["beneficios"][0]
        self.assertEqual({k: b.get(k) for k in ("tipo", "nome", "pessoa", "saldo", "saldo_em", "nivel", "proximo", "vencem", "url")},
                         {"tipo": "milhas", "nome": "Voa Mais", "pessoa": "Ana", "saldo": 12000, "saldo_em": "2026-11-02", "nivel": "Prata",
                          "proximo": {"nivel": "Ouro", "pede": 25000, "tem": 5000, "unidade": "milhas"}, "vencem": [{"qtd": 3000, "data": "2027-01-31"}],
                          "url": "https://voamais.exemplo/niveis"})
        self.assertEqual((len(b["vantagens"]), [r["milhas"] for r in b["resgates"]], b["como"]),
                         (2, [7500, 12500, 30000], ["Resgate no site ou no app, em Usar milhas"]))
        self.assertEqual(self.rows()[0], ["Voa Mais · Ana", "Prata · vencem 3.000 em 31/01/2027 · dá para 1 troca", "12.000", "milhas"])

    def test_editar_e_apagar(self):
        self.open_asset([dict(FLIES, vencem=[{"qtd": 2000, "data": "2026-12-31"}, {"qtd": 700, "data": "2027-03-31"}])])
        self.click('#beneficios .miles-row [data-a="ben-editar"]')
        self.assertEqual(self.sheet(), "Editar benefício")
        self.assertEqual(self.js("document.querySelectorAll('#sheets [data-a=\"fben-seg\"][data-k=\"tipo\"]').length"), 0, "sem trocar o tipo")
        self.assertEqual(self.account('#sheets .imp-field'), 1, "nas milhas, a leitura com IA no alto também ao editar (atualiza o saldo)")
        self.assertEqual(self.js("document.getElementById('fmil-st').textContent"), "Faltam 21.800 milhas qualificáveis para o Ouro.")
        self.assertIn("Hoje: 11.300 milhas, com os resgates.", self.sheet_text())
        self.click('#sheets [data-a="fmil-lote-rm"]')
        self.click('#sheets [data-a="fben-salvar"]:not([data-mais])')
        self.wait()
        b = self.data()["beneficios"][0]
        self.assertEqual((b["vencem"], b["saldo_em"]), ([{"qtd": 2000, "data": "2026-12-31"}], "2026-10-01"), "o saldo não mudou: a data dele fica")
        self.click('#beneficios .miles-row [data-a="ben-editar"]')
        self.click('#sheets [data-a="fben-excluir"]')
        self.assertIn("Voa Mais · Ana sai da lista, com os resgates.", self.sheet_text())

    def test_salvar_nao_corta_o_que_a_ia_leu(self):
        """Só de abrir e salvar, a observação ficava nas 80 primeiras letras, e as trocas nas 15 primeiras."""
        full = dict(FLIES, obs="A senha da central fica com a Ana. " * 8, vantagens=[f"Vantagem {i}" for i in range(20)], como=[f"Passo {i}" for i in range(9)],
                    resgates=[{"nome": f"Cidade A – Cidade {i}", "milhas": 1000 * (i + 1)} for i in range(40)])
        full["obs"] = full["obs"].strip()
        self.open_asset([full])
        self.click('#beneficios .miles-row [data-a="ben-editar"]')
        self.click('#sheets [data-a="fben-salvar"]:not([data-mais])')
        self.wait()
        b = self.data()["beneficios"][0]
        self.assertEqual({k: b[k] for k in ("obs", "vantagens", "como", "resgates")}, {k: full[k] for k in ("obs", "vantagens", "como", "resgates")})


if __name__ == "__main__":
    unittest.main()


# O que /api/promocoes devolve (serviços e preços inventados)
PROMOS = {"ligado": True, "conferindo": False, "atualizado": "2026-11-02T08:01:00-03:00", "inventaria": True, "aparelhos": ["TV LG", "PlayStation", "celular"],
          "promocoes": [{"id": "promo:cine_lua:a", "servico": "cine_lua", "nome": "Cine Lua", "url": "https://example.com/cine-lua", "plano": "Padrão",
                         "preco": 9.9, "meses": 3, "normal": 29.9, "ate": "2026-11-30", "quem": "novos assinantes", "visto": "2026-11-01"},
                        {"id": "promo:nuvem:b", "servico": "nuvem", "nome": "Nuvem Jogos", "url": "https://example.com/nuvem", "plano": "Mensal",
                         "preco": 19.9, "meses": 0, "normal": 39.9, "ate": "", "quem": "", "visto": "2026-10-10", "paga": 39.9}],
          "servicos": [{"id": "cine_lua", "nome": "Cine Lua", "tipo": "video", "url": "https://example.com/cine-lua", "status": "ok", "promocoes": 1},
                       {"id": "nuvem", "nome": "Nuvem Jogos", "tipo": "jogos", "url": "https://example.com/nuvem", "status": "ok", "promocoes": 1},
                       {"id": "tela", "nome": "Tela Azul", "tipo": "video", "url": "https://example.com/tela", "status": "sem_precos", "promocoes": 0},
                       {"id": "som", "nome": "Som Mais", "tipo": "musica", "url": "https://example.com/som", "status": "sem_acesso", "promocoes": 0}],
          "fora": ["Console Online"]}


class TestPromotions(BenScreen):
    """As assinaturas em promoção no alto das Oportunidades (Mais › Benefícios), conferidas na página oficial pelo servidor; a nova entra nos Avisos
    da Agora; somem sem a IA ou sem as Dicas de economia."""

    def open_p(self, promos=PROMOS, ui=ASSETS, **aj):
        d = base(bancos=BANKS, recorrencias=[RECURRING], beneficios=[VIP])
        d["ajustes"].update(aj)
        self.open_(d, ui=ui, promos=promos)

    def test_no_alto_das_oportunidades(self):
        self.open_p()
        # Dois cartões
        self.assertEqual(self.text("#promocoes .more-head h2"), "Assinaturas em promoção")
        self.assertEqual(self.text("#metas .more-head h2"), "Para ganhar mais")
        self.assertEqual(self.js("document.getElementById('promocoes').nextElementSibling.id"), "metas", "a promoção logo antes")
        self.assertEqual(self.account("#metas .benefit-group-header"), 0, "sem os grupos de dentro de antes")
        self.assertEqual(self.text("#metas .panel-intro"), "O que falta para ganhar mais: investindo, gastando ou mudando de plano.")
        rows = self.js("""[...document.querySelectorAll('#promocoes .promo-row')].map(r => [r.querySelector('.benefit-t b').textContent, r.querySelector('.benefit-t > span').textContent,
            r.querySelector('.benefit-v b').textContent, r.querySelector('.benefit-v small').textContent, r.querySelector('a').getAttribute('href'), r.querySelector('a').target])""")
        self.assertEqual([[" ".join(x.split()) for x in l[:4]] + l[4:] for l in rows], [
            ["Cine Luanova", "Padrão · por 3 meses · novos assinantes · até 30/11", "R$ 9,90", "de R$ 29,90", "https://example.com/cine-lua", "_blank"],
            ["Nuvem Jogos", "Mensal · você paga R$ 39,90", "R$ 19,90", "de R$ 39,90", "https://example.com/nuvem", "_blank"]], "o toque abre a página oficial")
        st = " ".join(self.text("#promocoes .promo-st").split())
        self.assertEqual(st, "2 assinaturas conferidas hoje, às 08:01. Nos seus aparelhos: TV LG, PlayStation e celular.")
        # O botão embaixo da linha: a linha, o Sem como conferir e o botão
        self.assertEqual(self.text('#promocoes .promo-st + .collapsed[data-rec="promo-sem"] + .tip-btns > .btn.out[data-a="promo-conferir"]'), "Conferir agora")
        # Sem o Fora dos seus aparelhos
        self.assertEqual(self.texts("#promocoes .collapsed-t"), ["Sem como conferir (2)"], "recolhidos no fim")
        self.click('#promocoes [data-a="recolher"][data-v="promo-sem"]')
        self.assertEqual([" ".join(x.split()) for x in self.texts("#promocoes .promo-no-l")],
                         ["Tela Azul o preço em reais só aparece no navegador", "Som Mais o site não deixa o GerencIA abrir a página"],
                         "1.70.0: o motivo escrito pelo que acontece")
        self.assertEqual(self.text("#metas .empty-text"), "Nenhuma oportunidade. Toque em Adicionar.", "as oportunidades de antes continuam, no cartão delas")
        self.assertEqual(self.js("getComputedStyle(document.querySelector('#promocoes .promo-no-list')).gridTemplateColumns.split(' ').length"), 1,
                         "no celular, uma coluna")

    def test_a_page_that_needs_a_browser(self):
        self.open_p()
        self.assertEqual(self.account("#promocoes .promo-nav"), 0)
        self.open_p(dict(PROMOS, navegador=True))
        self.assertEqual(" ".join(self.text("#promocoes .promo-nav").split()),
                         "Uma página só aparece num navegador. Para ler, ligue o Leitor de página no CorrerIA, em Mais › Configurações › Integrações.")

    def test_1_141_sem_como_conferir_em_duas_colunas(self):
        """A partir de 1000 px, duas colunas com a linha fina em pé entre elas, e o botão logo embaixo."""
        self.pg.set_viewport_size({"width": 1280, "height": 900})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
        three_items = dict(PROMOS, servicos=PROMOS["servicos"] + [{"id": "radio", "nome": "Rádio Lua", "tipo": "musica", "url": "https://example.com/radio",
                                                            "status": "sem_precos", "promocoes": 0}])
        self.open_p(three_items)
        self.click('#promocoes [data-a="recolher"][data-v="promo-sem"]')
        g = self.js("""(() => { const l = [...document.querySelectorAll('#promocoes .promo-no-l')].map(e => e.getBoundingClientRect());
            const st = [...document.querySelectorAll('#promocoes .promo-no-l')].map(e => getComputedStyle(e).boxShadow);
            const b = document.querySelector('#promocoes [data-a="promo-conferir"]').getBoundingClientRect();
            return {cols: getComputedStyle(document.querySelector('#promocoes .promo-no-list')).gridTemplateColumns.split(' ').length,
                    mesmaLinha: Math.abs(l[0].top - l[1].top) < 2, segunda: l[2].left === l[0].left, sombra: st,
                    botaoDepois: b.top >= Math.max(...l.map(r => r.bottom))}; })()""")
        self.assertEqual((g["cols"], g["mesmaLinha"], g["segunda"], g["botaoDepois"]), (2, True, True, True))
        self.assertNotEqual(g["sombra"][0], "none", "a linha em pé na da esquerda")
        self.assertEqual(g["sombra"][1:], ["none", "none"], "a da direita e a última sozinha, sem")
        self.click('#promocoes [data-a="recolher"][data-v="promo-sem"]')

    def test_1_70_achada_pela_busca_da_ia(self):
        """A página não trouxe o preço em reais: a busca da IA achou; a linha diz e o toque abre a página onde ela viu."""
        search = {"id": "promo:tela:c", "servico": "tela", "nome": "Tela Azul", "url": "https://www.example.com/tela/planos", "plano": "Padrão",
                 "preco": 14.9, "meses": 2, "normal": 34.9, "ate": "", "quem": "", "visto": "2026-11-02", "busca": True}
        servs = [dict(x, status="ok", busca=True, promocoes=1) if x["id"] == "tela" else x for x in PROMOS["servicos"]]
        servs.append({"id": "jogo", "nome": "Jogo Mais", "tipo": "jogos", "url": "https://example.com/jogo", "status": "busca_vazia", "promocoes": 0, "busca": True})
        self.open_p(dict(PROMOS, promocoes=[search] + PROMOS["promocoes"], servicos=servs))
        r = self.js("""(() => { const r = document.querySelector('#promocoes .promo-row'); return [r.querySelector('.benefit-t > span').textContent, r.querySelector('a').getAttribute('href')]; })()""")
        self.assertEqual(r, ["Padrão · por 2 meses · pela busca da IA", "https://www.example.com/tela/planos"])
        self.assertIn("3 assinaturas conferidas hoje", " ".join(self.text("#promocoes .promo-st").split()), "a achada pela busca conta como conferida")
        self.click('#promocoes [data-a="recolher"][data-v="promo-sem"]')
        self.assertEqual([" ".join(x.split()) for x in self.texts("#promocoes .promo-no-l")],
                         ["Som Mais o site não deixa o GerencIA abrir a página", "Jogo Mais nem a busca da IA achou o preço por mês"])
        self.click('#promocoes [data-a="recolher"][data-v="promo-sem"]')  # recolhe de novo (fica aberto até sair do app)

    def test_1_136_de_parceiro(self):
        """A linha diz onde e o toque abre a página onde a IA viu; a busca que não deu fica em Sem como conferir."""
        parc = {"id": "promo:som:p:d", "servico": "som", "nome": "Som Mais", "url": "https://loja.exemplo.com/som", "plano": "Individual",
                "preco": 4.9, "meses": 3, "normal": 21.9, "ate": "", "quem": "", "visto": "2026-11-02", "onde": "Loja Exemplo", "parceiro": True}
        self.open_p(dict(PROMOS, promocoes=[parc] + PROMOS["promocoes"], parceiros="sem_busca"))
        r = self.js("""(() => { const r = document.querySelector('#promocoes .promo-row'); return [r.querySelector('.benefit-t > span').textContent, r.querySelector('a').getAttribute('href')]; })()""")
        self.assertEqual(r, ["Individual · por 3 meses · em Loja Exemplo", "https://loja.exemplo.com/som"])
        self.assertEqual(self.texts("#promocoes .collapsed-t"), ["Sem como conferir (3)"])
        self.click('#promocoes [data-a="recolher"][data-v="promo-sem"]')
        self.assertEqual([" ".join(x.split()) for x in self.texts("#promocoes .promo-no-l")][-1], "Promoções de parceiros a IA não busca na web")
        self.assertEqual(self.account("#promocoes .promo-no-l:last-child a"), 0, "sem link")
        self.click('#promocoes [data-a="recolher"][data-v="promo-sem"]')

    def test_nenhuma_e_conferindo(self):
        self.open_p(dict(PROMOS, promocoes=[], fora=[]))
        self.assertEqual(self.text("#promocoes .promo-empty"), "Nenhuma agora.")
        self.assertEqual(self.texts("#promocoes .collapsed-t"), ["Sem como conferir (2)"])
        self.open_p(dict(PROMOS, promocoes=[], conferindo=True, atualizado=None, aparelhos=[]))
        self.assertEqual(self.text("#promocoes .promo-empty"), "Conferindo as páginas oficiais…")
        self.assertEqual(" ".join(self.text("#promocoes .promo-st").split()), "Conferindo as páginas oficiais…")
        self.assertEqual(self.js("""(b => [b.disabled, b.textContent.trim()])(document.querySelector('#promocoes [data-a="promo-conferir"]'))"""), [True, "Conferindo…"], "parado enquanto confere")
        self.open_p(dict(PROMOS, atualizado="2026-10-30T09:00:00-03:00", aparelhos=[]))
        self.assertEqual(" ".join(self.text("#promocoes .promo-st").split()), "2 assinaturas conferidas em 30/10.", "sem o InventarIA, sem os aparelhos")

    def test_1_164_a_da_vez_e_quantas_faltam(self):
        """Enquanto confere, a assinatura da vez, «3 de 8» e a barra do que já foi; os aparelhos ficam embaixo."""
        self.open_p(dict(PROMOS, conferindo=True, progresso={"atual": "Som Mais", "feitos": 2, "total": 8}))
        r = self.js("""(() => { const p = document.querySelector('#promocoes .confirm-progress'), b = p.querySelector('.program');
            return [p.querySelector('p').textContent.replace(/\\s+/g, ' ').trim(), p.querySelector('b').textContent, b.getAttribute('aria-valuenow'), b.querySelector('i').style.width,
                    [...document.querySelectorAll('#promocoes .promo-st')].map((x) => x.textContent.trim())]; })()""")
        self.assertEqual(r[:4], ["Conferindo Som Mais · 3 de 8", "Som Mais", "25", "25%"])
        self.assertEqual(len(r[4]), 1 if PROMOS.get("aparelhos") else 0)
        self.assertEqual(self.js("""(b => [b.disabled, b.textContent.trim()])(document.querySelector('#promocoes [data-a="promo-conferir"]'))"""), [True, "Conferindo…"])

    def test_conferir_agora(self):
        self.open_p()
        self.js("(window.__nConf = 0, T.api.promosCheck = async () => { window.__nConf++; return Object.assign({}, T.S.promos, {conferindo: false, promocoes: []}); }, true)")
        self.click('#promocoes [data-a="promo-conferir"]')
        self.pg.wait_for_function("window.__nConf === 1 && !!document.querySelector('#promocoes .promo-empty')")
        self.assertEqual(self.text("#promocoes .promo-empty"), "Nenhuma agora.")

    def test_some_sem_ia(self):
        self.open_p(ia=False)
        self.assertEqual(self.js("document.querySelectorAll('#app .promo-group').length"), 0)
        self.assertEqual(self.account("#promocoes"), 0)
        self.open_p(dicas=False)
        self.assertEqual(self.js("document.querySelectorAll('#app .promo-group').length"), 1, "1.64.2: não dependem das Dicas de economia")

    def test_desligado_no_servidor(self):
        self.open_p({"ligado": False})
        self.assertEqual(self.js("document.querySelectorAll('#app .promo-group').length"), 0)

    def test_a_nova_vai_para_os_avisos_da_agora(self):
        self.open_p(ui={"tab": "inicio"})
        t = " ".join(self.screen().split())
        self.assertIn("Assinatura em promoção Cine Lua: R$ 9,90 por mês por 3 meses", t, "a dos últimos 7 dias")
        self.assertNotIn("Nuvem Jogos", t, "a de antes não")
        self.open_p(dict(PROMOS, promocoes=[dict(PROMOS["promocoes"][0]), dict(PROMOS["promocoes"][1], visto="2026-11-02")]), ui={"tab": "inicio"})
        self.assertIn("2 assinaturas em promoção", " ".join(self.screen().split()))
        self.click('#app .op[data-v="beneficios"]')
        self.assertEqual(self.js("T.S.ui.maisTela"), "beneficios", "o toque abre os Benefícios")

    def test_o_aviso_do_celular_abre_as_oportunidades(self):
        self.open_p(ui={"tab": "inicio"})
        self.js("(T.HA_ROUTE = '/promocoes', T.goToHARoute(), true)")
        self.wait()
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.maisTela]"), ["mais", "beneficios"])

    def test_na_previa_vem_o_exemplo(self):
        self.open_p(ui=ASSETS)
        self.js("(T.S.promos = undefined, T.render(), true)")
        self.pg.wait_for_function("!!document.querySelector('#promocoes .promo-row')")
        self.assertEqual(self.texts("#promocoes .promo-row .benefit-t b")[1], "Nuvem Jogos", "os serviços inventados da prévia")
        self.js("(T.S.promos = null, true)")


class TestBenefits1138(BenScreen):
    """A janela do benefício não pula ao tocar nas escolhas; o Explicar com IA no fim; os Usos deste período com o resumo fora do nome; as linhas de
    cada grupo no quadro recuado."""

    def boards(self):
        self.js("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")

    def test_a_janela_nao_pula_ao_tocar_nas_escolhas(self):
        self.open_asset([VIP, CREDIT, INSURANCE])
        self.click('[data-a="ben-editar"]')
        place = "[Math.round(document.querySelector('#fben-obs').getBoundingClientRect().top), document.querySelector('#sheets .dialog-body').scrollTop]"
        for target in (150, 400):
            self.js(f"(document.querySelector('#sheets .dialog-body').scrollTop = {target}, true)")
            self.boards()
            before = self.js(place)
            for v in ("mes", "ano", "mes"):
                # o toque pelo próprio botão: o clique do Playwright rola a janela até ele quando ele está na beirada
                self.js(f"""(document.querySelector('#sheets [data-a="fben-seg"][data-k="renova"][data-v="{v}"]').click(), true)""")
                self.boards()
                self.assertEqual(self.js(place), before, f"rolada em {target}, o toque em {v} deixa a janela onde estava")

    def test_explicar_no_fim_e_os_usos(self):
        self.addCleanup(lambda: self.js("(localStorage.removeItem('gerencia.campos'), T.FIELDS_F = null, true)"))
        self.open_asset([VIP])
        self.click('[data-a="ben-editar"]')
        order = self.js("[...document.querySelector('#sheets .dialog-body').children].map(x => x.matches('.benefit-usages') ? 'usos' : x.matches('.benefit-explain') ? 'ia' : '').filter(Boolean)")
        self.assertEqual(order, ["usos", "ia"], "o Explicar com IA depois dos usos, no fim")
        u = '#sheets .benefit-usages.fold-c'
        self.assertEqual(self.text(u + ' > .lbl > .fl-val'), "· 1 de 6")
        self.click(u + ' > .lbl')
        self.assertEqual(self.account(u + '.shut'), 1, "fecha pelo título")
        self.assertEqual(self.account(u + ' .benefit-usage:visible'), 0)
        self.assertEqual(self.text(u + ' > .lbl > .fl-val'), "· 1 de 6", "fechado, o resumo ao lado")
        self.click(u + ' > .lbl')
        self.assertEqual(self.account(u + ' .benefit-usage:visible'), 1)

    def test_os_grupos_no_quadro_recuado(self):
        self.open_asset([VIP, CREDIT, INSURANCE])
        g = '#ben-cartoes .benefit-group[data-fold="ben-g:conta:k-ana"]'
        self.assertEqual(self.account(g + ' > .sub-op > .sub-box > .benefit-row'), 2)
        indent = self.js(f"document.querySelector('{g} .sub-box').getBoundingClientRect().left - document.querySelector('{g} > .benefit-group-header').getBoundingClientRect().left")
        self.assertGreaterEqual(indent, 20, "recuado, como as sub-opções")
        self.assertEqual(self.js(f"[...document.querySelectorAll('{g} .benefit-row')].map(r => getComputedStyle(r).borderBottomWidth)"), ["1px", "0px"], "a linha entre uma e outra, sem a do fim")
        self.assertEqual(self.account('#beneficios .benefit-group > .benefit-row'), 0, "nenhuma linha solta")

    def test_1_142_no_celular_estreito(self):
        """Em 320 px, o nome na linha toda (quebrava letra por letra) e o valor e o Usei embaixo, à direita; em 390 px, tudo numa linha, como antes."""
        for w, line_break in ((320, True), (390, False)):
            self.pg.set_viewport_size({"width": w, "height": 900})
            self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
            self.open_asset([VIP, CREDIT, INSURANCE])
            m = self.js("""[...document.querySelectorAll('.more-panel .benefit-box .benefit-row')].filter(r => r.querySelector('.benefit-use')).map(r => {
              const t = r.querySelector('.benefit-t').getBoundingClientRect(), u = r.querySelector('.benefit-use').getBoundingClientRect(), x = r.getBoundingClientRect();
              return [Math.round(t.width), u.top >= t.bottom - 1, Math.round(x.right - u.right), document.documentElement.scrollWidth <= innerWidth]; })""")
            self.assertEqual(len(m), 2)
            for t_w, underneath, dir_, fits in m:
                self.assertEqual(underneath, line_break, f"{w}px: o Usei {'embaixo' if line_break else 'ao lado'} ({m})")
                self.assertGreaterEqual(t_w, 70 if not line_break else 180, f"{w}px: o nome com lugar ({m})")
                self.assertLessEqual(dir_, 1, f"{w}px: o Usei à direita ({m})")
                self.assertTrue(fits)


class TestBenefits1138Wide(BenScreen):
    WIDTH = 1400

    def test_conferir_agora_a_direita(self):
        d = base(bancos=BANKS, recorrencias=[RECURRING], beneficios=[VIP])
        self.open_(d, ui=ASSETS, promos=PROMOS)
        r = self.js("""(() => { const b = document.querySelector('#promocoes [data-a="promo-conferir"]').getBoundingClientRect(),
            c = document.querySelector('#promocoes').getBoundingClientRect(); return [Math.round(b.width), Math.round(c.right - b.right), Math.round(b.height)]; })()""")
        self.assertEqual(r[0], 280)
        self.assertLess(r[1], 40, "à direita do cartão")
        self.assertEqual(r[2], 50)


class TestBenefits1139(BenScreen):
    """As escolhas em botões do mesmo tamanho; o Tipo volta depois de escolher Milhas num benefício salvo."""

    def test_milhas_e_volta(self):
        self.open_asset([VIP])
        self.click('#app [data-a="ben-editar"]')
        self.click('#sheets [data-a="fben-seg"][data-k="tipo"][data-v="milhas"]')
        self.assertEqual(self.sheet(), "Editar benefício")
        self.assertEqual(self.account('#sheets [data-a="fben-seg"][data-k="tipo"][data-v="contagem"]'), 1, "o Tipo continua")
        self.assertEqual(self.account('#sheets .imp-field'), 1)
        self.click('#sheets [data-a="fben-seg"][data-k="tipo"][data-v="contagem"]')
        self.assertEqual(self.sheet(), "Editar benefício")
        self.assertEqual(self.account("#sheets .imp-field"), 1, "1.143.0: a leitura com IA no alto também ao editar")
        self.assertEqual(self.pg.input_value("#fben-nome"), "Sala VIP")
        self.assertEqual(self.pg.input_value("#fben-total"), "6", "o que estava continua")
        self.click('#sheets [data-a="fben-salvar"]:not([data-mais])')
        self.wait()
        b = self.data()["beneficios"][0]
        self.assertEqual((b["tipo"], b["total"]), ("contagem", 6))
        self.assertEqual(self.errors, [])

    def test_programa_de_milhas_salvo_sem_o_tipo(self):
        thousand = {"id": "bn-mil", "tipo": "milhas", "nome": "Voa Mais", "pessoa": "Ana", "origem": "", "saldo": 1000, "saldo_em": "2026-10-01", "usos": []}
        self.open_asset([thousand])
        self.click('#app [data-a="ben-editar"]')
        self.assertEqual(self.sheet(), "Editar benefício")
        self.assertEqual(self.account('#sheets [data-a="fben-seg"][data-k="tipo"]'), 0, "um programa salvo não troca de tipo")

    def test_escolhas_do_mesmo_tamanho(self):
        self.open_asset([VIP])
        self.click('#app [data-a="ben-editar"]')
        ws = self.js("[...document.querySelectorAll('#sheets .seg:not(.bank-account-tabs)')].map(s => [...s.children].map(b => Math.round(b.getBoundingClientRect().width)))")
        self.assertTrue(ws)
        for w in ws:
            self.assertLessEqual(max(w) - min(w), 1, w)

    def test_cartoes_da_conta(self):
        """os cartões da conta embaixo, como na oportunidade."""
        self.open_asset([VIP])
        self.click('#app [data-a="ben-editar"]')
        self.assertEqual(self.texts('#sheets [data-a="fben-cartao"]'), ["Nenhum", "Débito", "Crédito"])
        self.assertEqual(self.texts('#sheets [data-a="fben-cartao"].on'), ["Nenhum"], "o Nenhum de início")
        self.click('#sheets [data-a="fben-cartao"][data-v="credito"]')
        self.assertEqual(self.texts('#sheets [data-a="fben-cartao"].on'), ["Crédito"])
        self.click('#sheets [data-a="fben-salvar"]:not([data-mais])')
        self.wait()
        self.assertEqual(self.data()["beneficios"][0]["cartoes"], ["credito"])
        self.assertIn("Crédito", self.text('#ben-cartoes .benefit-row .benefit-t span'), "a linha diz o cartão")
        # outra conta: só os cartões dela; sem conta, o campo some
        self.click('#app [data-a="ben-editar"]')
        self.click('#sheets [data-a="fben-origem"][data-v="conta:k-verde"]')
        self.assertEqual(self.texts('#sheets [data-a="fben-cartao"]'), ["Nenhum", "Débito"])
        self.assertEqual(self.texts('#sheets [data-a="fben-cartao"].on'), ["Nenhum"], "o crédito da outra não vale aqui")
        self.click('#sheets [data-a="origem-modo"][data-f="fben"][data-v=""]')
        self.assertEqual(self.account('#sheets [data-a="fben-cartao"]'), 0)
        self.assertEqual(self.errors, [])


class TestEditWithAI1143(BenScreen):
    """No Editar benefício, de todo tipo, os quadrinhos da leitura com IA no alto; o que a IA lê vai para o formulário, para conferir e salvar."""

    def read(self, text):
        self.click('#sheets [data-a="ia-de"][data-ini="texto"]')
        self.assertEqual(self.sheet(), "Colar mensagem")
        self.fill_in("#bler-txt", text)
        self.click('#sheets [data-a="bler-ler"]')
        self.pg.wait_for_function("() => { const s = window.GERENCIA_TESTE.BLER; return !s || s.etapa !== 'lendo'; }")
        self.wait()

    def test_quantos_lidos_no_beneficio_aberto(self):
        self.open_asset([VIP])
        self.click('#app [data-a="ben-editar"]')
        self.assertEqual(self.sheet(), "Editar benefício")
        self.assertTrue(self.js("document.querySelector('#sheets .dialog-body .form-field + .form-field').matches('.imp-field')"), "a leitura logo depois do Nome")
        self.read("10 acessos à sala VIP por ano, com 1 acompanhante")
        self.assertEqual(self.sheet(), "Editar benefício", "volta para o benefício, sem cadastrar outro")
        self.assertEqual(self.wait_for_notice("Lido"), "Lido: quantos, observação. Confira e salve.")
        self.assertEqual(self.pg.input_value("#fben-total"), "10")
        self.assertEqual(self.pg.input_value("#fben-obs"), "com 1 acompanhante")
        self.assertEqual(len(self.data()["beneficios"]), 1, "nada salvo antes do Salvar")
        self.click('#sheets [data-a="fben-salvar"]:not([data-mais])')
        self.wait()
        b = self.data()["beneficios"]
        self.assertEqual(len(b), 1)
        self.assertEqual((b[0]["id"], b[0]["total"], b[0]["desde"], len(b[0]["usos"])), ("bn-vip", 10, "2026-03-15", 2), "os usos e o desde ficam")
        self.assertEqual(self.errors, [])

    def test_saldo_lido_conta_de_hoje(self):
        balance = {"id": "bn-loja", "nome": "Saldo da loja de teste", "origem": "", "tipo": "saldo", "total": 40, "moeda": "BRL", "renova": "nunca",
                 "desde": "2026-05-01", "usos": [{"id": "u9", "data": "2026-06-10", "qtd": 15}]}
        self.open_asset([balance])
        self.click('#app [data-a="ben-editar"]')
        self.read("Saldo de R$ 12,50 para usar")
        self.assertEqual(self.wait_for_notice("Lido"), "Lido de Saldo: valor, desde hoje. Confira e salve.")
        self.assertEqual(self.pg.input_value("#fben-total"), "12,5")
        self.assertEqual(self.pg.input_value("#fben-nome"), "Saldo da loja de teste", "o nome fica")
        self.click('#sheets [data-a="fben-salvar"]:not([data-mais])')
        self.wait()
        b = self.data()["beneficios"][0]
        self.assertEqual((b["total"], b["desde"]), (12.5, "2026-11-02"))
        self.assertEqual(self.js("T.benefitCycle(T.S.d.beneficios[0]).restante"), 12.5, "o que resta é o lido")

    def test_vantagem_lida_nao_apaga_o_total(self):
        self.open_asset([VIP])
        self.click('#app [data-a="ben-editar"]')
        self.read("Acesso à sala VIP")
        self.assertEqual(self.wait_for_notice("Nada"), "Nada novo nessa leitura.")
        self.assertEqual(self.pg.input_value("#fben-total"), "6")
        self.assertEqual(self.sheet(), "Editar benefício")

    def test_nada_lido_fica_na_leitura(self):
        self.open_asset([VIP])
        self.click('#app [data-a="ben-editar"]')
        self.read("Próximo nível: Ouro, a partir de R$ 250 mil investidos")
        self.assertEqual(self.sheet(), "Colar mensagem")
        self.assertIn("A IA não achou um benefício nessa leitura.", self.sheet_text())

    def test_o_novo_benefício_continua_cadastrando(self):
        self.open_asset([VIP])
        self.new_item()
        self.read("2 acessos à sala VIP por ano")
        self.assertEqual(self.sheet(), "Benefícios encontrados", "no Novo benefício, a lista para cadastrar")

    def test_milhas_campos_que_fecham(self):
        thousand = {"id": "bn-mil", "tipo": "milhas", "nome": "Voa Teste", "pessoa": "Ana", "origem": "", "saldo": 12300, "saldo_em": "2026-10-01",
               "nivel": "Prata", "proximo": {"nivel": "Ouro", "pede": 25000, "tem": 3200, "unidade": "milhas"}, "usos": []}
        self.open_asset([thousand])
        self.click('#app [data-a="ben-editar"]')
        for name, val in [("Saldo e nível", "· 12.300 milhas, Prata"), ("Próximo nível", "· Ouro, pede 25.000, tem 3.200")]:
            sel = f'#sheets .fold-c[data-fold="c:{name}"]'
            self.assertEqual(self.account(sel), 1, name)
            self.click(sel + " > .lbl")
            self.assertTrue(self.js(f"document.querySelector('{sel}').classList.contains('shut')"), name)
            self.assertEqual(self.text(sel + " > .lbl > .fl-val"), val)
            self.assertFalse(self.js(f"document.querySelector('{sel} #fben-balance, {sel} #fben-asks')?.offsetParent"), "fechado, os campos somem")
        self.click('#sheets .fold-c[data-fold="c:Saldo e nível"] > .lbl')
        self.fill_in("#fben-balance", "9.000")
        self.click('#sheets .fold-c[data-fold="c:Saldo e nível"] > .lbl')
        self.assertEqual(self.text('#sheets .fold-c[data-fold="c:Saldo e nível"] > .lbl > .fl-val'), "· 9.000 milhas, Prata", "o que foi escrito")
        self.assertEqual(self.errors, [])

    def test_identificar_mostra_e_guarda_validade_cartoes_e_obs(self):
        self.open_asset([])
        cid = self.js("T.S.d.bancos.flatMap(b => b.contas || []).find(c => c.cartao).id")
        self.js(f"""(() => {{
          window.__origBenefitsRead = T.api.benefitsRead;
          T.api.benefitsRead = async () => ({{
            beneficios: [{{ nome: 'Sala VIP', tipo: 'contagem', total: 4, renova: 'ano',
              validade: '2027-06-30', cartoes: ['credito'], obs: 'com 1 acompanhante', trecho: '' }}],
            oportunidades: [], origem: 'conta:{cid}'
          }});
          T.openReadBenefits('conta:{cid}', false, '', true);
        }})()""")
        self.addCleanup(lambda: self.js("(T.api.benefitsRead = window.__origBenefitsRead, true)"))
        self.wait()
        self.click('#sheets [data-a="bler-ler"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.BLER && window.GERENCIA_TESTE.BLER.etapa === 'revisao'")
        self.wait()
        row = self.text("#sheets .bler-it")
        self.assertIn("vale até 30/06/2027", row)
        self.assertIn("Crédito", row)
        self.assertIn("com 1 acompanhante", row)
        self.click('#sheets [data-a="bler-salvar"]')
        self.wait()
        b = self.data()["beneficios"][0]
        self.assertEqual((b.get("validade"), b.get("cartoes"), b.get("obs")), ("2027-06-30", ["credito"], "com 1 acompanhante"))
        self.assertEqual(self.errors, [])
