"""O código do boleto e do Pix: a conta do app.js igual à do payment_code.py, o campo da janela, a câmera, a lista e o Copiar código. Os códigos são
montados no test_payment_code.py; o relógio da página é 02/11/2026. Tudo inventado."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))
from services import payment_code  # noqa: E402
from tests.test_payment_code import from_usage, of_bank, pix  # noqa: E402
from tests.screen_base import BANKS, WIDTH, Screen, base  # noqa: E402

FACTOR = "1626"  # 10/11/2026
COURSE = {"id": "curso", "tipo": "despesa", "descricao": "Curso de violão", "valor": 123.45, "data": "2026-11-10", "categoria": "c-lazer", "conta": "", "pago": False}
RECURRING = {"id": "r-cond", "tipo": "despesa", "descricao": "Condomínio", "valor": 400, "dia": 10, "inicio": "2026-11", "fim": None, "categoria": "c-moradia", "conta": ""}
PHOTOS = os.environ.get("FOTOS")


def row(**k):
    return payment_code.read(of_bank(factor=k.pop("fator", FACTOR), **k))["codigo"]


class BoletoScreen(Screen):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.pg.emulate_media(reduced_motion="reduce")
        cls.pg.context.grant_permissions(["clipboard-read", "clipboard-write"])

    def copied(self):
        return self.pg.evaluate("navigator.clipboard.readText()")

    def photo(self, name):
        if PHOTOS:
            self.pg.wait_for_timeout(300)
            self.pg.screenshot(path=os.path.join(PHOTOS, f"boleto-{name}.png"))

    def fits(self):
        r = self.js(WIDTH)
        self.assertEqual((r["passa"], r["fora"], [x for x in r["cortados"] if x and x != "Fechar tudo"]), (False, [], []))

    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        super().tearDown()

    def entry(self, **which_ones):
        return [x for x in self.data()["lancamentos"] if all(x.get(k) == v for k, v in which_ones.items())]

    def new_one(self):
        self.go_to("caixa")
        self.click('#nav [data-a="novo"]')

    def paste(self, text):
        if not self.account("#lf-codigo"):
            self.click('#sheets [data-a="lf-cod"]')
        self.pg.fill("#lf-codigo", text)
        self.pg.wait_for_timeout(550)
        self.wait()

    def test_a_conta_do_app_js_e_a_do_servidor(self):
        self.open_(base(bancos=BANKS))
        right = row()
        cases = [of_bank(), right, f"{right[:5]}.{right[5:10]} {right[10:]}", of_bank(factor="0000", value=0), from_usage(), pix(), pix(value=""), pix(value="0.00"), pix(name="JOSÉ"),
                 pix()[:-3], pix().replace("230.00", "930.00"), right[:-1], right + "1", "", "pagar a luz", "123", "9" * 800, "https://exemplo.com/" + "9" * 40]
        cases += [payment_code.read(from_usage(kind=t))["codigo"] for t in "6789"] + [from_usage(kind=t) for t in "789"]
        cases += [x[:i] + str((int(x[i]) + 1) % 10) + x[i + 1:] for x in (right, payment_code.read(from_usage())["codigo"], from_usage(), of_bank()) for i in (2, 3, 5, 12, 25, 32, 40)]
        for t in cases:
            try:
                wants = payment_code.read(t)
            except payment_code.WrongCode as e:
                wants = {"erro": str(e)}
            self.assertEqual(self.pg.evaluate("t => window.GERENCIA_TESTE.readCode(t)", t), wants, t[:60])
        for l in ({}, {"valor": 120}, {"data": "2026-11-09"}, {"valor": 1, "data": "2026-12-01"}, {"codigo": pix(value="")}, {"codigo": from_usage(kind="7")}, {"codigo": "123"},
                  {"codigo": row(fator="1630"), "data": "2026-11-16"}, {"codigo": row(fator="1630"), "data": "2026-11-13"}):
            l = {"codigo": right, "valor": 123.45, "data": "2026-11-10", **l}
            self.assertEqual(self.pg.evaluate("l => window.GERENCIA_TESTE.codeNotice(l)", l).replace("\u00a0", " "), payment_code.check(l), l)

    def test_a_despesa_nova_pega_o_valor_e_o_dia_do_codigo(self):
        self.open_(base(bancos=BANKS))
        self.new_one()
        self.assertEqual(self.account("#lf-codigo"), 0)  # de início, fechado
        self.pg.fill("#lf-desc", "Curso de violão")
        right = row()
        self.paste(right[:-2])
        self.assertIn(payment_code.INCOMPLETE, self.sheet_text())
        self.click('#sheets [data-a="lf-salvar"].pri')
        self.assertEqual(self.entry(), [])  # com o código pela metade, não grava
        self.paste(f"{right[:5]}.{right[5:10]} {right[10:]}")
        self.assertEqual(self.pg.input_value("#lf-codigo"), right)
        self.assertEqual(self.pg.input_value("#lf-value"), "123,45")
        self.fits()
        self.photo("nova")
        self.click('#sheets [data-a="lf-salvar"].pri')
        x, = self.entry()
        self.assertEqual((x["valor"], x["data"], x["pago"], x["codigo"]), (123.45, "2026-11-10", False, right))
        self.assertEqual(self.account(".entry-code .msg-error"), 0)
        self.click(".entry-code [data-a=cod-copiar]")
        self.pg.wait_for_function("() => /Código copiado/.test(document.body.innerText)")
        self.assertEqual(self.copied(), right)

    def test_o_que_a_pessoa_ja_escreveu_fica_e_a_lista_avisa(self):
        self.open_(base(bancos=BANKS, lancamentos=[{**COURSE, "valor": 120}]))
        self.go_to("caixa")
        self.click('.entry[data-id="curso"]')
        self.paste(row())
        self.assertEqual(self.pg.input_value("#lf-value"), "120,00")
        self.assertIn("Confira antes de pagar: o código é de R$ 123,45.", self.sheet_text().replace("\u00a0", " "))
        self.photo("confere")
        self.click('#sheets [data-a="lf-salvar"].pri')
        self.assertIn("Confira antes de pagar", self.text(".entry-code"))
        self.photo("lista")
        self.pg.set_viewport_size({"width": 1280, "height": 900})
        self.wait()
        self.fits()
        self.photo("lista-1280")
        self.pg.set_viewport_size({"width": 320, "height": 800})
        self.wait()
        self.fits()
        self.pg.set_viewport_size({"width": 390, "height": 844})
        # pago: some da lista e da janela, e o código fica guardado para o desfazer
        self.click('.entry[data-id="curso"] [data-a="lanc-pagar"]')
        self.wait()
        if self.account('#sheets .btn.pri'):
            self.click('#sheets .btn.pri')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.lancamentos[0].pago")
        self.assertEqual(self.account(".entry-code"), 0)
        self.assertTrue(self.entry()[0]["codigo"])

    def test_no_fixo_so_o_mes_do_codigo_e_apagar_tira(self):
        self.open_(base(bancos=BANKS, recorrencias=[RECURRING]))
        self.go_to("caixa")
        self.click('.entry[data-id^="v:"]')
        self.paste(row(value=40000))
        self.click('#sheets [data-a="lf-salvar"][data-v="todos"]')
        x, = self.entry()
        self.assertEqual((x["recorrencia"], x["competencia"], bool(x["codigo"])), ("r-cond", "2026-11", True))
        self.assertNotIn("codigo", self.data()["recorrencias"][0])
        self.click('.entry[data-id="%s"]' % x["id"])
        self.paste("")
        self.click('#sheets [data-a="lf-salvar"][data-v="este"]')
        self.assertNotIn("codigo", self.entry()[0])

    def test_a_primeira_parcela_e_a_copia_sem_o_codigo(self):
        self.open_(base(bancos=BANKS))
        self.new_one()
        self.pg.fill("#lf-desc", "Geladeira")
        self.paste(row())
        self.click('#sheets [data-k="repete"][data-v="parcelado"]')
        self.pg.fill('[data-lf="vezes"]', "3")
        self.click('#sheets [data-a="lf-salvar"].pri')
        self.assertEqual([bool(x.get("codigo")) for x in self.entry()], [True, False, False])
        self.js("(T.S.d.lancamentos = [Object.assign(%s, {codigo: '%s'})], T.render(), true)" % (__import__("json").dumps(COURSE), row()))
        self.js("(T.openEntry('curso'), true)")
        self.click('#sheets [data-a="lf-duplicar"]')
        self.assertEqual(self.js("T.LF.codigo"), "")

    def test_sem_o_campo_onde_nao_ha_boleto(self):
        self.open_(base(bancos=BANKS))
        self.new_one()
        self.assertEqual(self.account('#sheets [data-a="lf-cod"]'), 1)
        for kind in ("receita", "aporte"):
            self.click(f'#sheets [data-a="lf-tipo"][data-v="{kind}"]')
            self.assertEqual(self.account('#sheets [data-a="lf-cod"]'), 0)

    def test_sem_area_de_transferencia(self):
        self.open_(base(bancos=BANKS, lancamentos=[{**COURSE, "codigo": row()}]))
        self.go_to("caixa")
        self.js("(Object.defineProperty(window, 'isSecureContext', { value: false, configurable: true }), true)")
        self.pg.evaluate("navigator.clipboard.writeText('nada')")
        self.click(".entry-code [data-a=cod-copiar]")
        self.pg.wait_for_function("() => /Código copiado/.test(document.body.innerText)")
        self.assertEqual(self.copied(), row())
        self.js("(document.execCommand = () => false, true)")
        self.click(".entry-code [data-a=cod-copiar]")
        self.pg.wait_for_function("() => /Não consegui copiar/.test(document.body.innerText)")
        self.js("(delete document.execCommand, Object.defineProperty(window, 'isSecureContext', { value: true, configurable: true }), true)")

    def test_a_camera(self):
        self.open_(base(bancos=BANKS))
        self.js("""(window.__lidos = [], window.BarcodeDetector = class { static async getSupportedFormats() { return ['itf', 'qr_code', 'ean_13']; }
            constructor(o) { window.__formatos = o.formats; } async detect() { return window.__lidos; } }, true)""")
        self.js("""(() => { const c = document.createElement('canvas'); c.width = 320; c.height = 240; c.getContext('2d').fillRect(0, 0, 320, 240);
            window.__gum = navigator.mediaDevices && navigator.mediaDevices.getUserMedia;
            if (!navigator.mediaDevices) Object.defineProperty(navigator, 'mediaDevices', { value: {}, configurable: true });
            navigator.mediaDevices.getUserMedia = async () => { setInterval(() => c.getContext('2d').fillRect(0, 0, 9, 9), 50); return c.captureStream(20); }; return true; })()""")
        self.new_one()
        self.click('#sheets [data-a="lf-cod"]')
        self.click('#sheets [data-a="lf-cod-cam"]')
        self.pg.wait_for_selector("#camera .cam-tip >> text=Enquadre o código de barras ou o QR Code")
        self.assertEqual((self.text("#camera .cam-heading"), self.account("#camera .cam-trigger")), ("Ler o código", 0))
        self.assertEqual(self.pg.evaluate("window.__formatos"), ["itf", "qr_code"])
        self.pg.evaluate("window.__lidos = [{ rawValue: '7891234567895' }]")  # o código do produto do lado não serve
        self.pg.wait_for_timeout(500)
        self.assertEqual(self.account("#camera"), 1)
        self.pg.evaluate("c => { window.__lidos = [{ rawValue: c }]; }", of_bank(factor=FACTOR))
        self.pg.wait_for_selector("#camera", state="detached")
        self.wait()
        self.assertEqual((self.pg.input_value("#lf-codigo"), self.pg.input_value("#lf-value")), (row(), "123,45"))
        # a câmera negada diz o que fazer
        self.js("(navigator.mediaDevices.getUserMedia = async () => { throw Object.assign(new Error('x'), { name: 'NotAllowedError' }); }, true)")
        self.click('#sheets [data-a="lf-cod-cam"]')
        self.pg.wait_for_selector("#camera >> text=ou cole o código.")
        self.assertEqual(self.account('#camera [data-a="cam-galeria"]'), 0)
        self.click('#camera [data-a="cam-fechar"]')
        self.js("(window.BarcodeDetector = class { constructor() { throw new Error('sem leitor'); } }, true)")
        self.click('#sheets [data-a="lf-cod-cam"]')
        self.pg.wait_for_function("() => /Este navegador não lê códigos/.test(document.body.innerText)")
        self.js("(delete window.BarcodeDetector, true)")


if __name__ == "__main__":
    unittest.main()
