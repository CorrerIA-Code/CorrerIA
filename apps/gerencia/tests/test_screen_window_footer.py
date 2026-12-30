"""Os botões de baixo das janelas presos no fim delas, com o fundo da janela, a 18 px do último campo e com a linha em cima só enquanto há mais para
baixo.

O tests/window_footer.py, igual nos 8 apps, abre cada janela em 390, 320 e 1280 px. Aqui o pé não rola com o resto (é irmão do que rola): a rolagem, a linha, a
tela baixa e o aviso com a janela aberta se medem nos testes daqui.

Dados inventados (Ana, Beto, Maria Aparecida, Banco Azul...); 02/11/2026."""
import os
import re
import subprocess
import sys
import tempfile
import unittest

from tests.base import ROOT, screen_source
from tests.window_footer import Foot
from tests.screen_base import _OPEN, BANKS, Screen, base, sync_playwright

CDB = {"id": "i-cdb", "nome": "CDB Azul", "banco": "b-azul", "tipo": "cdb", "valor": 10000, "data_valor": "2026-10-01", "indexador": "cdi_pct", "taxa": 110,
       "liquidez": "vencimento", "vencimento": "2028-05-10", "titular": "meu", "terceiro": "", "obs": "", "fotos": []}
SMALL_BOX = dict(CDB, id="i-cx", nome="Caixinha", banco="b-verde", liquidez="diaria", vencimento=None)
FROM_MARIA = dict(CDB, id="i-maria", nome="Poupança", tipo="poupanca", indexador="poupanca", titular="terceiros", terceiro="Maria Aparecida")


def entry(i, **more):
    return {"id": i, "tipo": "despesa", "descricao": "Padaria", "valor": 45.5, "categoria": "c-mercado", "conta": "k-verde", "cartao": False,
            "data": "2026-11-05", "pago": False, "obs": "", **more}


HOME = base(
    bancos=BANKS, investimentos=[CDB, SMALL_BOX, FROM_MARIA],
    ajustes={"corrigir": True, "hora_on": True, "hora_fixo": "r-sal", "hora_valor": 50, "hora_mes": 160},
    lancamentos=[entry("l-1"), entry("l-2", tipo="receita", descricao="Freela", categoria="c-outros-receb", valor=900), entry("l-3", descricao="Livro", pago=True, data="2026-11-01"),
                 entry("l-ap", descricao="Aporte", aporte=True, categoria="c-investimentos", valor=800),
                 entry("l-jan", descricao="Jantar", pago=True, data="2026-11-01", valor=120, racha={"com": "Beto", "quanto": "metade"})],
    recorrencias=[{"id": "r-sal", "tipo": "receita", "descricao": "Salário", "valor": 8000, "dia": 5, "inicio": "2026-01", "categoria": "c-salario"},
                  {"id": "r-net", "tipo": "despesa", "descricao": "Internet", "valor": 119.9, "dia": 10, "inicio": "2026-01", "categoria": "c-contas", "conta": "k-verde"},
                  {"id": "r-sol", "tipo": "despesa", "descricao": "Plano Sol", "valor": 40, "dia": 8, "inicio": "2026-01", "categoria": "c-assinaturas", "conta": "k-ana", "cartao": True}],
    beneficios=[{"id": "bn-vip", "nome": "Sala VIP", "origem": "conta:k-ana", "tipo": "quantidade", "total": 4, "renova": "ano", "desde": "2026-01-01", "usos": []},
                {"id": "bn-mil", "nome": "", "origem": "conta:k-ana", "tipo": "milhas", "programa": "Milhas Sol", "saldo": 12000, "data_saldo": "2026-10-01", "usos": [], "regras": []}],
    metas=[{"id": "mt-1", "tipo": "investido", "origem": "conta:k-ana", "valor": 50000, "ganha": "Sala VIP"}],
    horas=[{"id": "h-1", "data": "2026-10-19", "horas": 8, "obs": ""}, {"id": "h-2", "data": "2026-11-01", "horas": 6, "obs": ""}],
    cofrinhos=[{"id": "cf-1", "nome": "Davi", "mov": [{"id": "m-1", "valor": 20, "nome": "Mesada", "data": "2026-11-01"}], "quer": {"nome": "Patins", "valor": 180}}])
ASSETS = {"ok": True, "hoje": 12000, "registrado": 15000, "perde_ano": 1700, "n": 4, "versao": "1.17.0",
        "categorias": [{"id": "moveis", "nome": "Móveis", "taxa": 10, "hoje": 12000, "registrado": 15000, "n": 4}], "comodos": [{"id": "sala", "nome": "Sala", "hoje": 12000, "n": 4}]}

_WAS_READ = "{ tipo: 'despesa', descricao: 'Mercado Sol', valor: 90, data: '2026-11-01', categoria: 'c-mercado', conta: 'k-ana', cartao: true, noCartao: true, marcado: true }"
_INV = "{ nome: 'CDB Lua', banco: 'Banco Lua', tipo: 'cdb', valor: 2000, data_valor: '2026-11-01', indexador: 'cdi_pct', taxa: 100, liquidez: 'diaria', vencimento: '', marcado: true }"
_EMAIL = "T.S.emails = { itens: [{ id: 'e-1', de: 'Nuvem Sol', endereco: 'conta@nuvemsol.com', assunto: 'Sua fatura', data: '2026-11-01', recebido_em: '2026-11-01', arquivo: 'f.pdf', estado: 'lido' }], regras: [] }"
_UNREAD = ("T.S.d.ajustes.compras = true, T.S.emails = { itens: [], compras: { celulares: [], aprendidos: [], nao_entendidos: ['a1', 'a2', 'a3', 'a4'].map((id, k) => ({ id, banco: 'Banco Lua', pessoa: 'Maria Aparecida', "
           "quando: `2026-11-0${k < 2 ? 2 : 1}T09:2${k}:00`, loja: '', valor: 1032.4, total: 1032.4, vezes: 0, cartao: true, texto: 'Cartão usado · Passou R$ 1.032,40 no cartão final ••••: PADARIA LUME' })) } }")
_HINT = ("T.S.dicas = { assinaturas: [], dicas: [{ id: 'd-sol', nome: 'Plano Sol', valor: 40, preco_anual: 390, anual: 390, moeda: 'BRL', fonte: 'https://nuvemsol.com', dominio: 'nuvemsol.com', "
         "dia: 8, origem: 'fixo', cartao: true }] }")
_BEN = "{ on: true, nome: 'Seguro viagem', tipo: 'vantagem', obs: '' }, { on: true, nome: 'Transfer', tipo: 'quantidade', total: 2, renova: 'ano' }"
# as janelas com botões embaixo: o nome dela no teste e como se abre (T, as funções do app)
_FIN = ("(T.S.d.ajustes.financia = true, T.S.d.financiamentos = [{ id: 'fi-1', nome: 'Carro', tipo: 'carro', valor: 48000, juros: 1.5, juros_em: 'mes', vezes: 48, primeira: '2025-11-10', sac: false, "
        "extras: [{ id: 'fx-1', data: '2026-10-20', valor: 2000, corta: 'parcelas' }] }], ")
# soma à casa, sem tirar os lançamentos que as outras janelas abrem
_REFUND = ("(T.S.d = Object.assign({}, T.S.d, { ajustes: Object.assign({}, T.S.d.ajustes, { reembolsos: true }), lancamentos: [...T.S.d.lancamentos.filter(l => l.id !== 'l-rb'), "
          "{ id: 'l-rb', tipo: 'despesa', descricao: 'Consulta', valor: 400, categoria: 'c-saude', conta: '', cartao: false, data: '2026-10-20', pago: true, obs: '', reembolso: { a: 'plano' } }] }), ")
DIALOGS = [
    ("Horizonte da projeção", "T.openHorizon()"),
    ("Alterar 2 lançamentos", "(T.S.lsel = new Set(['l-1', 'l-3']), T.lselEdit())"),
    ("Período do fluxo", "T.openPeriod()"),
    ("Ordem dos cartões do Agora", "T.openChartOrder('agora')"),
    ("Ordem dos cartões dos Gráficos", "T.goTo('mais', null, 'graficos'), T.openChartOrder('graficos')"),
    ("Escolher", "T.choose({ titulo: 'Apagar fixo', texto: 'A Internet sai de quais meses?', opcoes: [{ rotulo: 'Só novembro' }, { rotulo: 'Novembro e os próximos', pri: true }, { rotulo: 'Todos', perigo: true }] })"),
    ("Confirmar", "T.confirm({ titulo: 'Apagar a Padaria?', texto: 'Ela sai do Caixa.', botao: 'Apagar', perigo: true })"),
    ("Lançar horas", "T.openHours()"),
    ("Editar horas", "T.openHours('h-2')"),
    ("Horas de novembro", "T.openViewHours()"),
    ("Dias sem horas", "T.openSheet(T.buildDaysWithoutHours)"),
    ("Nova despesa", "T.openEntry(null, { tipo: 'despesa' })"),
    ("Novo recebimento", "T.openEntry(null, { tipo: 'receita' })"),
    ("Novo aporte", "T.newContribution()"),
    ("Despesa", "T.openEntry('l-1')"),
    ("Despesa fixa do mês", "T.openEntry('v:r-net:2026-11')"),
    ("Contas atrasadas", "T.openLate()"),
    ("Confirmar pagamento", "T.openPay('l-1')"),
    ("Confirmar aporte", "T.openPay('l-ap')"),
    ("Pagar fatura", "T.payStatement('k-ana|2026-12-12')"),
    ("Ajustar saldo", "T.openSetting()"),
    ("Nova categoria", "T.openCategory('', 'despesa')"),
    ("Editar categoria", "T.openCategory('c-mercado')"),
    ("Falar", "(T.AIS = { dica: 'caixa', etapa: 'voz', rec: 'off', texto: '', itens: [], invs: [], erro: '' }, T.openSheet(T.buildAI))"),
    ("Ler com IA", "T.openIA('caixa')"),
    ("Escolher fotos ou PDF", "(T.openIA('caixa'), T.AIS.so = 'arquivo', T.renderSheet())"),
    ("Colar mensagem", "T.openIA('caixa', 'texto')"),
    ("Trazer o extrato", "T.openBankStatement()"),
    ("Conferir o extrato", f"(T.openBankStatement(), Object.assign(T.AIS, {{ etapa: 'revisao', conta: 'k-verde', itens: [{{ ...{_WAS_READ}, cartao: false, noCartao: false }}] }}), T.renderSheet())"),
    ("Atualizar investimentos", "T.openIA('invest', '', { saldos: true })"),
    ("Conferir o que a IA leu", f"(T.openIA('caixa'), Object.assign(T.AIS, {{ etapa: 'revisao', conta: 'k-ana', cartao: true, itens: [{_WAS_READ}, {{ ...{_WAS_READ}, descricao: 'Farmácia Lua' }}], invs: [{_INV}] }}), T.renderSheet())"),
    ("Revisar investimento novo", f"(T.openIA('invest'), Object.assign(T.AIS, {{ etapa: 'revisao', invs: [{_INV}] }}), T.reviseInvestItem(0))"),
    ("Plano Sol no plano anual", f"({_HINT}, T.openYearlyTip('d-sol'))"),
    ("Avisos do banco", f"({_UNREAD}, T.openBankNotices())"),
    ("E-mails deste remetente", f"({_EMAIL}, T.openSender('e-1'))"),
    ("Nova senha", "T.openNewPassword()"),
    ("Novo banco", "T.openBank()"),
    ("Editar banco", "T.openBank('b-azul')"),
    ("Nova oportunidade", "T.openGoal()"),
    ("Editar oportunidade", "T.openGoal('mt-1')"),
    ("Novo benefício", "T.openBenefit()"),
    ("Editar benefício", "T.openBenefit('bn-vip')"),
    ("Editar milhas", "T.openBenefit('bn-mil')"),
    ("Benefícios da conta", "T.openViewBenefits('conta:k-ana')"),
    ("Resgatar milhas", "T.useBenefit('bn-mil')"),
    ("Ler benefícios com IA", "T.openReadBenefits('conta:k-ana')"),
    ("Benefícios encontrados", f"(T.openReadBenefits('conta:k-ana'), Object.assign(T.BLER, {{ etapa: 'revisao', itens: [{_BEN}] }}), T.renderSheet())"),
    ("Novo investimento", "T.openInvestment()"),
    ("Editar investimento", "T.openInvestment('i-cdb')"),
    ("Aplicar", "T.openInvest('i-cx')"),
    ("Transferir", "T.openTransfer('i-cx')"),
    ("CDI", "T.openIndex('cdi')"),
    ("Bens da casa", "T.openSheet(T.buildAssets)"),
    ("Cobrar pelo Pix", "T.openPix(T.adjustments()[0].k)"),
    ("Teste grátis", "(T.S.d.recorrencias.push({ id: 'r-gratis', tipo: 'despesa', descricao: 'Lume Vídeo', valor: 30, dia: 5, inicio: '2026-11', gratis: { link: 'https://lume.exemplo' } }), "
                     "T.openFreebie('r-gratis'))"),
    ("Cofrinho", "T.openSafe('cf-1')"),
    ("Pôr dinheiro no cofrinho", "(T.openSafe('cf-1'), T.openSafeMove(1))"),
    ("Mudar o que entrou no cofrinho", "(T.openSafe('cf-1'), T.openSafeMove(1, 'm-1'))"),
    ("O que quer comprar", "(T.openSafe('cf-1'), T.openWantSafe())"),
    ("Novo financiamento", "(T.S.d.ajustes.financia = true, T.openFinForm())"),
    ("Financiamento", _FIN + "T.openFin('fi-1'))"),
    ("Já pedi", _REFUND + "T.openAsked('l-rb'))"),
    ("O dinheiro caiu", _REFUND + "T.openDropped('l-rb'))"),
    ("Editar financiamento", _FIN + "T.openFinForm('fi-1'))"),
    ("Já antecipei", _FIN + "T.openFin('fi-1'), T.openFinExtra())"),
    ("Mudar o que antecipei", _FIN + "T.openFin('fi-1'), T.openFinExtra('fx-1'))"),
    ("Acertar pelo banco", _FIN + "T.openFin('fi-1'), T.openFinBank())"),
]
# as que não têm botões embaixo (uma lista para tocar) e as que abrem uma das de cima
NO_FOOT = {"openMonthCat", "openAssetChoice", "openNewChoice", "openEmailMenu", "openRecurringIA", "openWasThere", "openBackups", "openVersions", "viewPhoto",
          "openYearAccounts", "openReserve", "openCashPrice"}
OTHER_ONES = {"editChatAction", "confirmChatAction", "openChat"}  # a Conversa tem o campo dela embaixo (test_a_conversa_como_era)
SHEET = "#sheets > .page-sheet"


def opens(js):
    return f"() => {{ const T = window.GERENCIA_TESTE; T.closeSheet(true); T.S.lsel = null; {js}; }}"


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestAllDialogs(unittest.TestCase):
    def test_o_pe_de_cada_janela(self):
        """A régua da família (o tests/window_footer.py), na prévia num arquivo só, com as funções do app à mão."""
        def home(pg):
            pg.clock.set_fixed_time("2026-11-02T10:00:00-03:00")
            pg.evaluate("window.__UI0 = JSON.stringify(window.GERENCIA_TESTE.S.ui)")
            pg.evaluate(_OPEN, {"d": HOME, "ui": {}, "bens": ASSETS, "promos": None})

        with tempfile.TemporaryDirectory() as folder:
            preview_data = os.path.join(folder, "previa.html")
            subprocess.run([sys.executable, os.path.join(ROOT, "tools", "build_preview.py"), preview_data], check=True, capture_output=True)
            with open(preview_data, encoding="utf-8") as f:
                html = f.read()
            self.assertIn("window.GERENCIA_DEMO = true;", html)
            with open(preview_data, "w", encoding="utf-8") as f:
                f.write(html.replace("window.GERENCIA_DEMO = true;", "window.GERENCIA_DEMO = true; window.GERENCIA_TESTE = true;", 1))
            foot = Foot("file:///" + preview_data.replace("\\", "/").lstrip("/"), [(name, opens(js)) for name, js in DIALOGS], dialog=SHEET, foot=".dialog-footer", is_ready="#app .card",
                    before=home, waits=90, context={"reduced_motion": "reduce"})
            errors = foot.measure()
        self.assertEqual(errors, [])
        self.assertEqual(len(foot.seen_items), 3 * len(DIALOGS))

    def test_nenhuma_janela_fora_da_lista(self):
        """Uma janela nova do app entra na lista daqui: toda função que abre uma está em JANELAS ou não tem botões embaixo."""
        rows = screen_source().splitlines()
        name, opening = "", set()
        for row in rows:
            m = re.match(r"(?:async )?function (\w+)", row)
            name = m.group(1) if m else name
            if "openSheet(" in row and name != "openSheet":
                m = re.search(r"case '[\w-]+': openSheet\((\w+)\)", row)
                opening.add(m.group(1) if m else name)
        self.assertGreater(len(opening), 30)
        from_here = " ".join(js for _, js in DIALOGS)
        self.assertEqual(sorted(n for n in opening if not re.search(rf"\b{n}\b", from_here) and n not in NO_FOOT | OTHER_ONES), [])


# do fim do conteúdo (o último filho à vista) ao primeiro botão, e a linha em cima dos botões, no começo e no fim da rolagem
_MEASURE_JS = """async () => {
  const quadro = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  const f = [...document.querySelectorAll('#sheets > .page-sheet')].pop(), c = f && f.querySelector('.dialog-body'), p = f && f.querySelector('.dialog-footer');
  if (!p) return null;
  // a cor da linha: "rgba(0, 0, 0, 0)" ou, no meio da animação, "oklab(0 0 0 / 0)", quando ela não aparece
  const linha = async y => { c.scrollTop = y; await quadro(); await quadro(); return !/[,/] 0\\)$/.test(getComputedStyle(p).borderTopColor); };
  const alto = c.scrollHeight - c.clientHeight, cima = await linha(0), baixo = await linha(alto);
  const fim = Math.max(...[...c.children].filter(e => e.getClientRects().length && e.getBoundingClientRect().height).map(e => e.getBoundingClientRect().bottom));
  const b = Math.min(...[...p.querySelectorAll('.btn')].filter(e => e.getClientRects().length).map(e => e.getBoundingClientRect().top));
  return { alto, cima, baixo, vao: Math.round(b - fim), pe: Math.round(innerHeight - p.getBoundingClientRect().bottom), fundo: getComputedStyle(p).backgroundColor === getComputedStyle(f).backgroundColor };
}"""


class _Dialogs(Screen):
    def dialog(self, js):
        self.js(f"(T.closeSheet(true), T.S.lsel = null, {js}, true)")
        self.pg.wait_for_function("() => { const f = document.querySelector('#sheets > .page-sheet.on'); return !!f && getComputedStyle(f).transform === 'none'; }")

    def measure(self):
        return self.pg.evaluate(_MEASURE_JS)


class TestUpfront(_Dialogs):
    def test_a_18_do_ultimo_campo_e_a_linha_so_com_mais_para_baixo(self):
        self.open_(HOME, assets=ASSETS)
        they_scroll = 0
        for w, h in ((390, 844), (320, 568), (1280, 720)):
            self.pg.set_viewport_size({"width": w, "height": h})
            for name, js in DIALOGS:
                with self.subTest(name, largura=w):
                    self.dialog(js)
                    m = self.measure()
                    self.assertAlmostEqual(m["vao"], 18, delta=1, msg=str(m))
                    self.assertTrue(m["fundo"], m)
                    self.assertEqual((m["cima"], m["baixo"]), (m["alto"] > 1, False), m)  # a linha só com mais para baixo (1 px é o arredondamento)
                    they_scroll += m["alto"] > 1
        self.assertGreater(they_scroll, 30, "janelas compridas entre as medidas")
        self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT})

    def test_a_conversa_como_era(self):
        self.open_(HOME)
        self.js("(T.openChat(), true)")
        self.pg.wait_for_selector("#sheets .page-sheet.on .ch-footer")
        self.assertTrue(self.js("!/[,/] 0\\)$/.test(getComputedStyle(document.querySelector('#sheets .dialog-footer')).borderTopColor)"), "o campo de escrever com a linha dele")

    def test_a_tela_baixa_rola_inteira(self):
        """O celular deitado ou o teclado aberto: a janela rola inteira, com o título no alto e os botões no fim."""
        self.open_(HOME)
        self.pg.set_viewport_size({"width": 740, "height": 360})
        try:
            self.dialog("T.openEntry(null, { tipo: 'despesa' })")
            m = self.js("""(() => { const f = document.querySelector('#sheets > .page-sheet'), p = f.querySelector('.dialog-footer'), c = f.querySelector('.dialog-header');
              const antes = p.getBoundingClientRect().top; f.scrollTop = 99999;
              const b = p.querySelector('.btn.pri').getBoundingClientRect(), t = c.getBoundingClientRect();
              return { fora: antes > innerHeight, botao: b.top > 0 && b.bottom <= innerHeight, titulo: Math.round(t.top - f.getBoundingClientRect().top), rola: T.scrollSheet(f) === f }; })()""")
            self.assertEqual(m, {"fora": True, "botao": True, "titulo": 0, "rola": True})
            # a janela que se desenha de novo (o toque numa escolha) continua onde estava
            self.js("(T.renderSheet(), true)")
            self.assertGreater(self.js("document.querySelector('#sheets > .page-sheet').scrollTop"), 200)
            self.assertEqual(self.js("(T.closeSheet(true), T.openChat(), getComputedStyle(document.querySelector('#sheets > .page-sheet')).overflowY)"), "visible", "a Conversa, não: a dela é a lista das mensagens")
        finally:
            self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT})
        self.js("(T.closeSheet(true), true)")
        self.dialog("T.openEntry(null, { tipo: 'despesa' })")
        self.assertTrue(self.js("T.scrollSheet(document.querySelector('#sheets > .page-sheet')) === document.querySelector('#sheets .dialog-body')"))

    NOTICE = """(() => { const t = document.getElementById('toast').getBoundingClientRect(), bs = [...document.querySelectorAll('#sheets .dialog-footer .btn')].map(b => b.getBoundingClientRect());
      return { alto: t.top < innerHeight / 2, cobre: bs.some(b => t.bottom > b.top && t.top < b.bottom && t.right > b.left && t.left < b.right) }; })()"""

    def test_o_aviso_nunca_cobre_os_botoes(self):
        self.open_(HOME)
        try:
            for w, h, top_edge in ((390, 844, True), (320, 568, True), (1000, 700, False), (1280, 720, False), (1920, 1080, False)):
                self.pg.set_viewport_size({"width": w, "height": h})
                for js in ("T.openEntry(null, { tipo: 'despesa' })", "T.openNewPassword()"):
                    self.dialog(js)
                    for action in ("", ", { rotulo: 'Desfazer', fazer: () => {} }"):
                        with self.subTest(largura=w, js=js, acao=bool(action)):
                            self.js(f"(T.toast('Lançamento salvo'{action}), true)")
                            self.pg.wait_for_timeout(260)
                            self.assertEqual(self.js(self.NOTICE), {"alto": top_edge, "cobre": False})
                self.js("(T.closeSheet(true), T.toast('Lançamento salvo'), true)")
                self.pg.wait_for_function("() => !document.querySelector('#sheets > .page-sheet')")
                self.assertFalse(self.js("document.getElementById('toast').getBoundingClientRect().top < innerHeight / 2"), "sem janela, embaixo como sempre")
        finally:
            self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT})


if __name__ == "__main__":
    unittest.main()
