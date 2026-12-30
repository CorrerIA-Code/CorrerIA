"""«Adicionar pelo CorrerIA», a tela: o app dentro de um quadro (iframe) da mesma origem, como o CorrerIA abre, com o servidor de verdade (salva de
verdade). Uma página de mentira no mesmo endereço do servidor (o Playwright responde por ela) põe o quadro e guarda os avisos que chegam dele.

- <tela>/?novo=<tipo>&janela=1: só a janela de cadastro daquele tipo, na página toda; os avisos pronto, salvo (com o nome)
  e fechou; o Adicionar e abrir outro (o aviso adicionado de cada um, a janela aberta e o fechou no fim); a ordem
  {novo: 'fechar'} com e sem mudança; as sub-janelas e a caixa de seleção sem entradas no histórico (o
  history.length da página de cima, que um pushState de dentro do quadro também sobe); um tipo que não há.
- /app/<slug>/novo/<tipo> (o painel do Home Assistant passa o caminho por home-assistant/properties): o app de sempre com a
  janela já aberta e a entrada no histórico de sempre.

O correria.json com o tela e os novos: tests/test_new_correria.py. Dados inventados (Ana, Beto)."""
import json
import os
import unittest

from tests.base import Server, start_playwright
from tests.screen_base import sync_playwright

FRAME = """<!doctype html><html><head><meta charset="utf-8"><title>Moldura</title></head><body style="margin:0">
<script>
window.avisos = [];
window.origens = [];  // a origem que o quadro pede em cada aviso (o postMessage desta página, chamado de lá)
const enviar = window.postMessage.bind(window);
window.postMessage = (m, o, ...r) => { origens.push(o); return enviar(m, o, ...r); };
addEventListener('message', e => {
  // pelo postMessage trocado abaixo, o source é esta página (quem chamou a função): basta a origem e o novo
  if (e.origin === location.origin && e.data && e.data.novo) avisos.push(e.data);
});
window.abrir = (q) => {
  const v = document.getElementById('q'); if (v) v.remove();
  avisos.length = 0; origens.length = 0;
  const f = document.createElement('iframe');
  f.id = 'q'; f.name = 'q'; f.src = /^http/.test(q) ? q : '/' + q; f.style.cssText = 'border:0;display:block;width:390px;height:700px';
  document.body.appendChild(f);
};
window.ordem = (m, origem) => document.getElementById('q').contentWindow.postMessage(m, origem || location.origin);
</script></body></html>"""

TITLES = {"despesa": "Nova despesa", "receita": "Novo recebimento", "aporte": "Novo aporte", "investimento": "Novo investimento",
           "fixo": "Nova despesa", "banco": "Novo banco", "beneficio": "Novo benefício", "oportunidade": "Nova oportunidade",
           "categoria": "Nova categoria"}


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestCorreriaDialog(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        cls.s = Server()
        cls.pw = start_playwright()
        cls.b = cls.pw.chromium.launch()
        cls.ctx = cls.b.new_context(timezone_id="America/Sao_Paulo", locale="pt-BR", viewport={"width": 390, "height": 700})
        cls.ctx.set_default_timeout(8000)
        cls.frame = cls.s.url + "/moldura.html"
        cls.ctx.route(cls.frame, lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=FRAME))
        cls.pg = cls.ctx.new_page()
        cls.errors = []
        cls.pg.on("pageerror", lambda e: cls.errors.append(str(e)))
        cls.pg.goto(cls.frame)

    @classmethod
    def tearDownClass(cls):
        cls.b.close()
        cls.pw.stop()
        cls.s.stop()

    def setUp(self):
        self.write(lancamentos=[], recorrencias=[], bancos=[], investimentos=[], beneficios=[], metas=[])

    def tearDown(self):
        errors, self.errors[:] = list(self.errors), []
        self.assertEqual(errors, [], "nenhum erro na página")

    # ---- ajudantes
    def write(self, **fields):
        _, _, d = self.s.get("/api/state")
        d.update(fields)
        self.assertEqual(self.s.put("/api/state", d)[0], 200)

    def data(self):
        return self.s.get("/api/state")[2]

    def open_(self, q, waits="pronto"):
        self.pg.evaluate("q => abrir(q)", q)
        if waits:
            self.wait_for_notice(waits)

    def notices(self):
        return self.pg.evaluate("() => JSON.parse(JSON.stringify(avisos))")

    def wait_for_notice(self, new_item, n=1):
        self.pg.wait_for_function("([novo, n]) => avisos.filter(a => a.novo === novo).length >= n", arg=[new_item, n])

    @property
    def fr(self):
        """O quadro (o app) de agora: cada abrir põe um novo."""
        return self.pg.wait_for_selector("#q", state="attached").content_frame()

    def order(self, m=None):
        self.pg.evaluate("m => ordem(m)", m or {"novo": "fechar"})
        self.pg.wait_for_timeout(80)

    def title(self):
        """O título da janela do quadro, ou None (sem janela)."""
        return self.fr.evaluate("() => { const f = document.querySelector('#sheets .page-sheet.on'); return f ? f.querySelector('.dialog-header h2').innerText.trim() : null; }")

    def history_log(self):
        return self.pg.evaluate("() => history.length")

    def visible(self, sel):
        return self.fr.evaluate("s => { const e = document.querySelector(s); return !!e && getComputedStyle(e).display !== 'none' && e.getClientRects().length > 0; }", sel)

    # ---- a janela só do cadastro
    def test_so_a_janela_na_pagina_toda_e_salva_de_verdade(self):
        h0 = self.history_log()
        self.open_("?novo=despesa&janela=1")
        self.assertEqual(self.notices(), [{"novo": "pronto", "tipo": "despesa"}])
        self.assertEqual(self.title(), "Nova despesa")
        for sel in ("#app", "#nav", "#sheets .veil"):
            self.assertFalse(self.visible(sel), f"{sel}: sem o app atrás, sem a barra de baixo, sem a sombra escura")
        box = self.fr.evaluate("() => { const r = document.querySelector('#sheets .page-sheet').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }")
        self.assertEqual(box, [0, 0, 390, 700], "a página é a janela")
        background = self.fr.evaluate("() => [getComputedStyle(document.body).backgroundColor, getComputedStyle(document.querySelector('#sheets .page-sheet')).backgroundColor, getComputedStyle(document.querySelector('#sheets .page-sheet')).borderRadius]")
        self.assertEqual(background[0], background[1], "o fundo da página é o do cartão")
        self.assertEqual(background[2], "0px")
        self.fr.locator("#lf-value").click()
        self.fr.locator("#lf-value").press_sequentially("3250")
        self.fr.locator("#lf-desc").fill("Feira da Ana")
        self.fr.locator('.dialog-footer .btn.pri[data-a="lf-salvar"]').click()
        self.wait_for_notice("salvo")
        self.assertEqual(self.notices(), [{"novo": "pronto", "tipo": "despesa"}, {"novo": "salvo", "tipo": "despesa", "nome": "Feira da Ana"}])
        l = [x for x in self.data()["lancamentos"] if x["descricao"] == "Feira da Ana"]
        self.assertEqual([(x["tipo"], x["valor"]) for x in l], [("despesa", 32.5)], "gravado no servidor")
        self.assertIsNone(self.title(), "a janela fechou")
        self.assertEqual(self.history_log(), h0, "nenhuma entrada no histórico")

    def test_fechar_sem_mudanca(self):
        self.open_("?novo=receita&janela=1")
        self.assertEqual(self.title(), "Novo recebimento")
        self.order()
        self.wait_for_notice("fechou")
        self.assertEqual(self.notices(), [{"novo": "pronto", "tipo": "receita"}, {"novo": "fechou", "tipo": "receita"}])
        self.assertIsNone(self.title())

    def test_fechar_com_mudanca_pergunta_e_a_segunda_fecha_sem_salvar(self):
        self.open_("?novo=despesa&janela=1")
        self.fr.locator("#lf-desc").fill("Padaria do Beto")
        self.order()
        self.assertTrue(self.visible(".leave-box"), "a pergunta «Salvar as mudanças?»")
        self.assertIn("Salvar as mudanças?", self.fr.locator(".leave-box").inner_text())
        self.assertEqual(self.title(), "Nova despesa", "a janela continua atrás da pergunta")
        self.assertEqual([a["novo"] for a in self.notices()], ["pronto"], "ainda não fechou")
        self.order()
        self.wait_for_notice("fechou")
        self.assertEqual(self.notices()[-1], {"novo": "fechou", "tipo": "despesa"})
        self.assertFalse(any(x["descricao"] == "Padaria do Beto" for x in self.data()["lancamentos"]), "nada salvo")

    def test_1_182_o_voltar_do_alto_volta_ao_adicionar(self):
        """A janela do CorrerIA com o ‹ Voltar antes do título, fora do Tab; sem mudança, avisa fechou (o CorrerIA volta ao menu); com mudança, a
        pergunta antes; a sub-janela não tem o ‹."""
        self.open_("?novo=despesa&janela=1")
        hdr = self.fr.evaluate("""() => [...document.querySelector('#sheets .dialog-header').children].map((e) => e.tagName === 'H2' ? 'h2'
            : (e.getAttribute('aria-label') || e.className))""")
        self.assertEqual(hdr[0], "Voltar", "o ‹ primeiro, antes do título")
        self.assertEqual(hdr[1], "h2")
        self.assertEqual(hdr[-1], "Fechar")
        b = self.fr.locator('.dialog-header [data-a="folha-voltar"]')
        self.assertEqual(b.get_attribute("tabindex"), "-1", "fora do Tab")
        box = self.fr.evaluate("() => { const r = document.querySelector('.dialog-back').getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height), r.left >= 0]; }")
        self.assertEqual(box, [44, 44, True], "44 px, dentro da tela")
        self.fr.locator(".imp-tile").first.click()
        self.assertNotEqual(self.title(), "Nova despesa", "a sub-janela abre por cima")
        self.assertEqual(self.fr.locator('.dialog-header [data-a="folha-voltar"]').count(), 0, "a sub-janela sem o ‹: o X volta para a de baixo")
        self.order()
        self.assertEqual(self.title(), "Nova despesa")
        b.click()
        self.wait_for_notice("fechou")
        self.assertEqual(self.notices(), [{"novo": "pronto", "tipo": "despesa"}, {"novo": "fechou", "tipo": "despesa"}])
        self.assertIsNone(self.title())
        # com mudança: a pergunta «Salvar as mudanças?»; o Descartar fecha sem salvar
        self.open_("?novo=despesa&janela=1")
        self.fr.locator("#lf-desc").fill("Mercado da Ana")
        self.fr.locator('.dialog-header [data-a="folha-voltar"]').click()
        self.assertTrue(self.visible(".leave-box"), "a pergunta antes de voltar")
        self.assertEqual([a["novo"] for a in self.notices()], ["pronto"])
        self.fr.locator('.leave-box [data-a="sair-descartar"]').click()
        self.wait_for_notice("fechou")
        self.assertFalse(any(x["descricao"] == "Mercado da Ana" for x in self.data()["lancamentos"]), "nada salvo")

    def test_o_x_e_o_descartar_avisam_fechou(self):
        self.open_("?novo=banco&janela=1")
        self.fr.locator('.dialog-header [data-a="fechar"]').click()
        self.wait_for_notice("fechou")
        self.assertEqual(self.notices()[-1], {"novo": "fechou", "tipo": "banco"})
        self.open_("?novo=banco&janela=1")
        self.fr.locator("#b-name").fill("Banco Azul")
        self.fr.locator('.dialog-header [data-a="fechar"]').click()
        self.fr.locator('.leave-box [data-a="sair-descartar"]').click()
        self.wait_for_notice("fechou")
        self.assertEqual(self.notices(), [{"novo": "pronto", "tipo": "banco"}, {"novo": "fechou", "tipo": "banco"}])
        self.assertEqual(self.data()["bancos"], [])

    def test_a_pergunta_salvar_avisa_salvo(self):
        self.open_("?novo=banco&janela=1")
        self.fr.locator("#b-name").fill("Banco Verde")
        self.order()
        self.fr.locator('.leave-box [data-a="sair-salvar"]').click()
        self.wait_for_notice("salvo")
        self.assertEqual(self.notices()[-1], {"novo": "salvo", "tipo": "banco", "nome": "Banco Verde"})
        self.assertEqual([b["nome"] for b in self.data()["bancos"]], ["Banco Verde"])

    def test_ordem_so_da_pagina_em_volta_e_da_mesma_origem(self):
        self.open_("?novo=despesa&janela=1")
        self.order({"novo": "abrir"})
        self.order({"tipo": "despesa"})
        self.fr.evaluate("() => window.postMessage({novo: 'fechar'}, location.origin)")  # do próprio quadro, não da página em volta
        # da página em volta, mas dizendo outra origem (como chegaria de outro site)
        self.pg.evaluate("() => document.getElementById('q').contentWindow.dispatchEvent(new MessageEvent('message', {data: {novo: 'fechar'}, origin: 'https://outro.exemplo', source: window}))")
        self.pg.wait_for_timeout(100)
        self.assertEqual(self.title(), "Nova despesa", "só a ordem fechar, só da página em volta e da mesma origem")
        self.assertEqual([a["novo"] for a in self.notices()], ["pronto"])
        self.pg.evaluate("() => document.getElementById('q').contentWindow.dispatchEvent(new MessageEvent('message', {data: {novo: 'fechar'}, origin: location.origin, source: window}))")
        self.wait_for_notice("fechou")
        self.assertEqual(self.pg.evaluate("() => [...new Set(origens)]"), [self.s.url], "os avisos só para a mesma origem")

    def test_sub_janela_e_caixa_de_selecao_sem_historico(self):
        # um recebimento fixo faz aparecer a caixa «Descontado de» na Nova despesa
        self.write(recorrencias=[{"id": "r-sal", "tipo": "receita", "descricao": "Salário da Ana", "valor": 5000, "dia": 5, "inicio": "2026-01", "fim": None}])
        h0 = self.history_log()
        self.open_("?novo=despesa&janela=1")
        self.fr.locator('.imp-tile[data-ini="texto"]').click()
        self.assertEqual(self.title(), "Colar mensagem", "a sub-janela abre por cima")
        self.assertEqual(self.history_log(), h0)
        self.order()
        self.assertEqual(self.title(), "Nova despesa", "o fechar fecha só a de cima, como o X")
        self.assertEqual([a["novo"] for a in self.notices()], ["pronto"])
        # o select-sheet.js deixa a caixa sem pointer-events: o toque cai no que está embaixo, e ele acha a caixa pela posição
        self.fr.locator("#lf-linked").click(force=True)
        self.fr.wait_for_selector(".ss-wrap .ss-opt")
        self.assertEqual(self.history_log(), h0, "a caixa de seleção também sem entrada")
        self.fr.locator(".ss-wrap .ss-opt", has_text="Salário da Ana").click()
        self.fr.wait_for_function("() => document.getElementById('lf-linked') && document.getElementById('lf-linked').value === 'r-sal'")
        self.fr.wait_for_selector(".ss-wrap", state="detached")
        self.assertEqual(self.title(), "Nova despesa", "escolher fecha só a caixa")
        self.fr.locator("#lf-linked").click(force=True)
        self.fr.wait_for_selector(".ss-wrap .ss-opt")
        self.order()
        self.fr.wait_for_selector(".ss-wrap", state="detached")
        self.assertEqual(self.title(), "Nova despesa", "com a caixa aberta, o fechar fecha só a caixa")
        self.assertEqual(self.history_log(), h0)
        self.fr.locator('.dialog-header [data-a="fechar"]').click()
        self.fr.locator('.leave-box [data-a="sair-descartar"]').click()
        self.wait_for_notice("fechou")
        self.assertEqual(self.history_log(), h0, "nenhuma entrada do começo ao fim")

    def test_tipo_que_nao_ha(self):
        self.open_("?novo=nave&janela=1", waits="fechou")
        self.assertEqual(self.notices(), [{"novo": "fechou", "tipo": "nave", "erro": "tipo"}])
        self.assertIsNone(self.title())
        self.open_("?janela=1", waits="fechou")
        self.assertEqual(self.notices(), [{"novo": "fechou", "tipo": "", "erro": "tipo"}])

    def test_cada_novo_do_correria_json_abre_a_sua_janela(self):
        _, _, d = self.s.get("/api/state")
        d["ajustes"]["correria"] = True
        self.assertEqual(self.s.put("/api/state", d)[0], 200)
        with open(os.path.join(self.s.dirs["share"], "correria.json"), encoding="utf-8") as f:
            new_ones = json.load(f)["novos"]
        self.assertEqual([n["tipo"] for n in new_ones], list(TITLES))
        for n in new_ones:
            self.open_(f"?novo={n['tipo']}&janela=1")
            self.assertEqual((n["tipo"], self.title()), (n["tipo"], TITLES[n["tipo"]]))
            self.assertEqual(self.notices(), [{"novo": "pronto", "tipo": n["tipo"]}])
            self.order()
            self.wait_for_notice("fechou")

    def test_salva_o_fixo_e_o_beneficio_com_o_nome(self):
        self.open_("?novo=fixo&janela=1")
        self.assertEqual(self.fr.locator('.page-sheet [data-a="lf-set"][data-k="repete"].on').get_attribute("data-v"), "mensal", "a Nova despesa já em Todo mês")
        self.fr.locator("#lf-value").click()
        self.fr.locator("#lf-value").press_sequentially("9990")
        self.fr.locator("#lf-desc").fill("Internet da casa")
        self.fr.locator('.dialog-footer .btn.pri[data-a="lf-salvar"]').click()
        self.wait_for_notice("salvo")
        self.assertEqual(self.notices()[-1], {"novo": "salvo", "tipo": "fixo", "nome": "Internet da casa"})
        self.assertEqual([(r["descricao"], r["valor"]) for r in self.data()["recorrencias"]], [("Internet da casa", 99.9)])
        self.open_("?novo=beneficio&janela=1")
        self.fr.locator("#fben-nome").fill("Sala VIP da Ana")
        self.fr.locator("#fben-total").fill("4")
        self.fr.locator('.dialog-footer [data-a="fben-salvar"]:not([data-mais])').click()
        self.wait_for_notice("salvo")
        self.assertEqual(self.notices()[-1], {"novo": "salvo", "tipo": "beneficio", "nome": "Sala VIP da Ana"})

    def test_1_163_o_adicionar_e_abrir_outro_avisa_cada_um(self):
        """Também na janela; cada um avisa adicionado (com o nome), a janela fica aberta e limpa, sem entrada no histórico; fechar depois só deles
        avisa fechou (a página em volta já soube de cada um)."""
        h0 = self.history_log()
        self.open_("?novo=despesa&janela=1")
        other = self.fr.locator('.dialog-footer .btn.other[data-a="lf-salvar"]')
        self.assertEqual(other.inner_text().strip(), "Adicionar e abrir outro")
        for value, name in (("3250", "Feira da Ana"), ("1200", "Padaria do Beto")):
            self.fr.locator("#lf-value").click()
            self.fr.locator("#lf-value").press_sequentially(value)
            self.fr.locator("#lf-desc").fill(name)
            other.click()
            self.wait_for_notice("adicionado", 1 if name == "Feira da Ana" else 2)
            self.assertEqual(self.notices()[-1], {"novo": "adicionado", "tipo": "despesa", "nome": name})
            self.assertEqual(self.title(), "Nova despesa", "a janela continua aberta")
            self.assertEqual(self.fr.input_value("#lf-desc"), "", "limpa")
        self.assertEqual(sorted(x["descricao"] for x in self.data()["lancamentos"]), ["Feira da Ana", "Padaria do Beto"], "gravados no servidor")
        self.assertEqual(self.history_log(), h0, "nenhuma entrada no histórico")
        self.order()
        self.wait_for_notice("fechou")
        self.assertEqual([a["novo"] for a in self.notices()], ["pronto", "adicionado", "adicionado", "fechou"], "sem o salvo: já soube de cada um")
        self.assertIsNone(self.title())
        # depois de um outro, o Adicionar verde avisa salvo com o nome do último (não o do primeiro)
        self.open_("?novo=banco&janela=1")
        self.fr.locator("#b-name").fill("Banco Azul")
        self.fr.locator('.dialog-footer .btn.other[data-a="b-salvar"]').click()
        self.wait_for_notice("adicionado")
        self.fr.locator("#b-name").fill("Banco Verde")
        self.fr.locator('.dialog-footer .btn.pri[data-a="b-salvar"]').click()
        self.wait_for_notice("salvo")
        self.assertEqual(self.notices(), [{"novo": "pronto", "tipo": "banco"}, {"novo": "adicionado", "tipo": "banco", "nome": "Banco Azul"},
                                         {"novo": "salvo", "tipo": "banco", "nome": "Banco Verde"}])
        self.assertIsNone(self.title(), "o verde fecha")
        self.assertEqual(sorted(b["nome"] for b in self.data()["bancos"]), ["Banco Azul", "Banco Verde"])

    # ---- /app/<slug>/novo/<tipo>
    def test_caminho_novo_abre_o_app_com_a_janela(self):
        self.open_("", waits=None)
        self.fr.wait_for_selector('#nav [data-a="novo"]')
        h0 = self.history_log()
        self.pg.evaluate("() => ordem({type: 'home-assistant/properties', route: {prefix: '/app/teste', path: '/novo/receita'}}, '*')")
        self.fr.wait_for_function("() => !!document.querySelector('#sheets .page-sheet.on')")
        self.assertEqual(self.title(), "Novo recebimento")
        self.assertTrue(self.visible("#nav"), "o app de sempre, com a barra de baixo")
        self.assertTrue(self.visible("#app"))
        self.assertEqual(self.history_log(), h0 + 1, "a entrada no histórico de sempre")
        self.assertEqual(self.notices(), [], "fora da janela, nenhum aviso para a página em volta")
        self.pg.evaluate("() => history.back()")  # o Voltar (a entrada é do quadro, no histórico da página toda)
        self.fr.wait_for_function("() => !document.querySelector('#sheets .page-sheet.on')")
        self.assertIsNone(self.title(), "o Voltar fecha a janela")
        self.pg.evaluate("() => ordem({type: 'home-assistant/properties', route: {prefix: '/app/teste', path: '/novo/nave'}}, '*')")
        self.pg.wait_for_timeout(150)
        self.assertIsNone(self.title(), "um tipo que não há só abre o app")

    def test_um_lancamento_pelo_caminho(self):
        """O Procurar do CorrerIA abre o lançamento, e um fixo com o mês; o que não há, um aviso."""
        d = self.data()
        d["lancamentos"].append({"id": "l-geladeira", "tipo": "despesa", "descricao": "Geladeira", "valor": 2500, "data": "2026-10-20", "pago": True})
        self.assertEqual(self.s.put("/api/state", d)[0], 200)
        self.open_("", waits=None)
        self.fr.wait_for_selector('#nav [data-a="novo"]')
        goes = lambda p: self.pg.evaluate("p => ordem({type: 'home-assistant/properties', route: {prefix: '/app/teste', path: p}}, '*')", p)  # noqa: E731
        goes("/lancamento/l-geladeira")
        self.fr.wait_for_function("() => !!document.querySelector('#sheets .page-sheet.on')")
        self.assertIn("Geladeira", self.fr.evaluate("() => [...document.querySelectorAll('#sheets input, #sheets textarea')].map(i => i.value)"))
        self.pg.evaluate("() => history.back()")
        self.fr.wait_for_function("() => !document.querySelector('#sheets .page-sheet.on')")
        goes("/lancamento/l-que-saiu")
        self.fr.wait_for_function("() => /não existe mais/.test(document.querySelector('#toast').textContent)")


if __name__ == "__main__":
    unittest.main()
