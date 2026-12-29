"""Na tela: os Financiamentos em Mais, a ficha com o Antecipar quanto?, o Já antecipei e o Acertar pelo banco; o que falta sai do Patrimônio; e as
contas da tela contra as do financing.py. Valores inventados; o relógio parado em 02/11/2026."""
import os
import sys
import unittest
from datetime import date

from tests.screen_base import BANCOS, Tela, base

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
from services import financing as F  # noqa: E402

FOTOS = os.environ.get("GE_FOTOS", "")
HOJE = date(2026, 11, 2)
CARRO = {"id": "fi-carro", "nome": "Carro", "tipo": "carro", "valor": 48000, "juros": 1.5, "juros_em": "mes", "vezes": 48, "primeira": "2026-01-10", "sac": False, "extras": []}
CASA = {"id": "fi-casa", "nome": "Apartamento da praia", "tipo": "casa", "valor": 240000, "juros": 10.5, "juros_em": "ano", "vezes": 240, "primeira": "2024-03-05", "sac": True, "extras": []}
INV = [{"id": "i-1", "nome": "CDB do Azul", "tipo": "cdb", "banco": "b-azul", "indexador": "cdi_pct", "taxa": 100, "valor": 60000, "liquidez": "diaria", "data_valor": "2026-11-02"}]


class Financiamentos(Tela):
    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        super().tearDown()

    def foto(self, nome):
        if FOTOS:
            self.pg.wait_for_timeout(350)
            self.pg.screenshot(path=f"{FOTOS}/ge-fi-{nome}.png")

    def larguras(self, nome):
        for w in (320, 390, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.pg.wait_for_function("w => document.documentElement.scrollWidth <= w", arg=w)
            self.foto(f"{nome}-{w}")
        self.pg.set_viewport_size({"width": 390, "height": 844})

    def casa(self, *fs, ligado=True, **x):
        self.abrir(base(bancos=BANCOS, financiamentos=[dict(f, extras=list(f["extras"])) for f in fs], ajustes={"financia": ligado}, **x))

    def folha(self):
        return self.folha_texto().replace("\u00a0", " ")

    def esperar_niveis(self, n):
        self.pg.wait_for_function("n => (window.GERENCIA_TESTE.FOLHA ? 1 + window.GERENCIA_TESTE.PILHA.length : 0) === n", arg=n)

    def salvos(self):
        self.esperar()
        return self.js("T.S.d.financiamentos")

    def test_desligado_nao_aparece(self):
        self.casa(CARRO, ligado=False, investimentos=INV)
        self.assertIn("60.000", self.js("document.querySelector('.placar-num').getAttribute('aria-label')"))
        self.assertNotIn("Falta pagar", self.pg.inner_text("#app"))
        self.ir("mais")
        self.assertEqual(self.conta('#app .menu-row[data-v="financia"]'), 0)
        self.ir_mais("config", "opcoes")
        self.clicar('#op-invest .sw[data-k="financia"]')
        self.ir_mais("financia")
        self.assertIn("Carro", self.pg.inner_text("#financiamentos"))

    def test_a_lista_a_ficha_e_o_patrimonio(self):
        self.casa(CARRO, CASA, investimentos=INV)
        falta = F.resumo(F.limpar([CARRO])[0], HOJE)["falta"] + F.resumo(F.limpar([CASA])[0], HOJE)["falta"]
        placar = self.js("document.querySelector('.placar').innerText").upper()
        self.assertIn("FALTA PAGAR", placar)
        self.assertIn(f"{falta:,.0f}".replace(",", "."), placar)
        self.larguras("agora")
        self.ir_mais("financia")
        t = self.pg.inner_text("#financiamentos").replace("\u00a0", " ")
        for x in ("Carro", "Faltam 38 de 48 parcelas", "Apartamento da praia", "Faltam 208 de 240 parcelas"):
            self.assertIn(x, t)
        self.larguras("lista")
        self.clicar('#financiamentos [data-id="fi-carro"]')
        t = self.folha()
        for x in ("Próxima parcela", "R$ 1.410,00", "10 de novembro", "acaba em dezembro de 2029", "Corta 6 parcelas", "Antecipar vale mais.", "em CDB do Azul", "O número oficial é o do banco"):
            self.assertIn(x, t)
        self.larguras("ficha")
        self.clicar('#folhas [data-a="fin-corta"][data-v="valor"]')
        self.assertIn("A parcela cai de R$ 1.410,00 para", self.folha())
        self.clicar('#folhas [data-a="fin-valor"][data-v="quitar"]')
        self.assertIn("Quitar hoje custa R$ 40.", self.folha())
        self.assertEqual(self.conta('#folhas [data-a="fin-corta"]'), 0)
        self.clicar('#folhas [data-a="fin-outro"]')
        self.digitar("#fin-quanto", "250000")
        self.pg.wait_for_function("document.querySelector('#fin-resposta').innerText.includes('economiza')")
        self.foto("outro")

    def test_novo(self):
        self.casa()
        self.ir_mais("financia")
        self.clicar('#financiamentos [data-a="fin-novo"]')
        self.clicar('#folhas [data-a="fin-ok"]')
        t = self.folha()
        for x in ("Diga um nome.", "Diga o valor financiado.", "Diga a taxa, de 0 a 100%.", "De 1 a 600 parcelas.", "Diga quando venceu ou vence a primeira."):
            self.assertIn(x, t)
        self.larguras("novo")
        self.assertIn("SAC", t)
        self.clicar('#folhas [data-a="fin-tipo"][data-v="carro"]')
        self.assertIn("Price", self.folha())
        self.clicar('#folhas [data-a="fin-sac"][data-v="menos"]')
        self.clicar('#folhas [data-a="fin-tipo"][data-v="emprestimo"]')
        self.assertIn("SAC", self.folha(), "o que a pessoa escolheu fica")
        self.clicar('#folhas [data-a="fin-sac"][data-v="iguais"]')
        self.digitar("#fin-nome", "Reforma")
        self.digitar("#fin-valor", "1000000")
        self.digitar("#fin-juros", "2.5x")
        self.assertEqual(self.pg.input_value("#fin-juros"), "2,5")
        self.clicar('#folhas [data-a="fin-juros-em"][data-v="mes"]')
        self.digitar("#fin-vezes", "1a0")
        self.clicar('#folhas [data-a="dc"][data-v="2026-11-03"]')
        self.clicar('#folhas [data-a="fin-ok"]')
        f = self.salvos()[0]
        self.assertEqual({k: f[k] for k in f if k != "id"}, {"nome": "Reforma", "tipo": "emprestimo", "valor": 10000, "juros": 2.5, "juros_em": "mes", "vezes": 10, "primeira": "2026-11-03", "sac": False, "extras": []})
        self.assertIn("Faltam 10 de 10 parcelas", self.folha(), "a ficha abre no lugar")
        self.esperar_niveis(1)

    def test_o_adicionar(self):
        self.casa(CARRO)
        self.ir_mais("financia")
        self.clicar('#nav [data-a="novo"]')
        self.assertIn("Novo financiamento", self.folha())
        self.js("(T.fecharFolha(true), true)")
        self.ir("inicio")
        self.clicar('#nav [data-a="novo"]')
        self.clicar('#folhas [data-a="fin-novo"]')
        self.assertIn("Valor financiado", self.folha())

    def test_editar_e_apagar(self):
        self.casa(CARRO)
        self.ir_mais("financia")
        self.clicar('#financiamentos [data-a="fin"]')
        self.clicar('#folhas [data-a="fin-editar"]')
        self.esperar_niveis(2)
        self.assertEqual([self.pg.input_value(f"#fin-{k}") for k in ("nome", "valor", "juros", "vezes")], ["Carro", "48.000,00", "1,5", "48"])
        self.digitar("#fin-vezes", "60")
        self.clicar('#folhas [data-a="fin-ok"]')
        self.esperar_niveis(1)
        self.assertIn("de 60 parcelas", self.folha())
        self.clicar('#folhas [data-a="fin-apagar"]')
        self.clicar('#folhas [data-a="confirmar"]')
        self.assertEqual(self.salvos(), [])
        self.clicar("#toast button")
        self.assertEqual(len(self.salvos()), 1)

    def test_ja_antecipei(self):
        self.casa(CARRO)
        self.ir_mais("financia")
        self.clicar('#financiamentos [data-a="fin"]')
        self.clicar('#folhas [data-a="fin-antecipei"]')
        self.assertEqual(self.pg.input_value("#fin-pago"), "5.000,00")
        self.digitar("#fin-pago", "9900000")
        self.clicar('#folhas [data-a="fin-extra-ok"]')
        self.assertIn("É mais do que falta: R$ 40.", self.folha())
        self.digitar("#fin-pago", "500000")
        self.larguras("antecipei")
        self.clicar('#folhas [data-a="fin-extra-ok"]')
        self.esperar_niveis(1)
        t = self.folha()
        self.assertIn("Faltam 32 de 42 parcelas", t)
        self.assertIn("Cortou parcelas", t)
        self.larguras("depois")
        self.clicar('#folhas [data-a="fin-extra"]')
        self.clicar('#folhas [data-a="fin-extra-corta"][data-v="valor"]')
        self.clicar('#folhas [data-a="fin-extra-ok"]')
        self.esperar_niveis(1)
        self.assertIn("Faltam 38 de 48 parcelas", self.folha())
        self.assertIn("Baixou a parcela", self.folha())
        self.clicar('#folhas [data-a="fin-extra"]')
        self.clicar('#folhas [data-a="fin-extra-apagar"]')
        self.esperar_niveis(1)
        self.assertEqual(self.salvos()[0]["extras"], [])

    def test_acertar_pelo_banco(self):
        self.casa(CASA)
        self.ir_mais("financia")
        self.clicar('#financiamentos [data-a="fin"]')
        self.clicar('#folhas [data-a="fin-banco"]')
        self.assertEqual(self.pg.input_value("#fin-faltam"), "208")
        self.digitar("#fin-faltam", "0")
        self.clicar('#folhas [data-a="fin-banco-ok"]')
        self.assertIn("Diga quanto falta.", self.folha())
        self.assertIn("De 1 a 600 parcelas.", self.folha())
        self.digitar("#fin-saldo", "21150000")
        self.digitar("#fin-faltam", "207")
        self.larguras("banco")
        self.clicar('#folhas [data-a="fin-banco-ok"]')
        self.esperar_niveis(1)
        t = self.folha()
        for x in ("R$ 211.500,00", "Faltam 207 de", "Acertado pelo banco em 2 de novembro."):
            self.assertIn(x, t)
        self.clicar('#folhas [data-a="fin-banco"]')
        self.clicar('#folhas [data-a="fin-banco-tirar"]')
        self.esperar_niveis(1)
        self.assertNotIn("banco", self.salvos()[0])

    def test_tudo_pago(self):
        self.casa(dict(CARRO, vezes=3))
        self.ir_mais("financia")
        self.assertIn("Tudo pago", self.pg.inner_text("#financiamentos"))
        self.clicar('#financiamentos [data-a="fin"]')
        self.assertIn("Tudo pago", self.folha())
        self.assertEqual(self.conta('#folhas [data-a="fin-antecipei"]'), 0)

    def test_so_o_que_cabe(self):
        """Falta pouco: as escolhas acima do que falta saem."""
        self.casa(dict(CARRO, valor=3000, vezes=12))
        self.ir_mais("financia")
        self.clicar('#financiamentos [data-a="fin"]')
        self.assertEqual(self.conta('#folhas [data-a="fin-valor"]'), 1)
        self.assertIn("Quitar hoje custa", self.folha())

    def test_os_graficos_descontam(self):
        self.casa(CARRO, investimentos=INV)
        self.ir_mais("graficos")
        self.assertIn("menos o que falta dos financiamentos", self.pg.inner_text("#app"))

    def test_apagado_em_outro_aparelho(self):
        self.casa(CARRO)
        self.ir_mais("financia")
        self.clicar('#financiamentos [data-a="fin"]')
        self.js("(T.S.d.financiamentos = [], T.pintarFolha(), true)")
        self.assertIn("foi apagado em outro aparelho", self.folha())

    def test_as_contas_iguais_as_do_servidor(self):
        casos = [CARRO, CASA, dict(CARRO, juros=0), dict(CASA, sac=False, primeira="2025-01-31"), dict(CASA, banco={"valor": 200000, "faltam": 190, "data": "2026-10-20"}),
                 dict(CARRO, extras=[{"id": "a", "data": "2026-03-01", "valor": 4000, "corta": "parcelas"}, {"id": "b", "data": "2026-08-01", "valor": 2500, "corta": "valor"}])]
        ind = {"cdi": 13.65, "selic": 13.75, "ipca": 4.58, "tr": 0.17}
        for ajuste in (INV, []):
            d = base(bancos=BANCOS, investimentos=ajuste, ajustes={"financia": True}, financiamentos=[], indices=ind)
            self.usar(d)
            for f in casos:
                g = F.limpar([f])[0]
                for corta in ("parcelas", "valor"):
                    for v in (1000, 25000, 9e6):
                        tela, aqui = self.js("[T.resumoFin(a.f), T.simularFin(a.f, a.v, a.corta)]", {"f": g, "v": v, "corta": corta}), F.resumo(g, HOJE)
                        for k in ("falta", "faltam", "pagas", "soma", "juros", "fim"):
                            self.assertAlmostEqual(tela[0][k], aqui[k], places=2) if k != "fim" else self.assertEqual(tela[0][k], aqui[k])
                        s = F.simular(d, g, v, corta, HOJE)
                        self.assertEqual([tela[1][k] for k in ("menos", "quita", "melhor")], [s[k] for k in ("menos", "quita", "melhor")], (f, v, corta))
                        for k in ("valor", "economia", "renderia", "de", "para"):
                            self.assertAlmostEqual(tela[1][k], s[k], delta=0.011, msg=(k, f, v, corta))


if __name__ == "__main__":
    unittest.main()
