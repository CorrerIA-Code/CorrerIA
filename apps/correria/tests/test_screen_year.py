"""Na tela: O ano da casa, aberto pelo Mais. A resposta do servidor é de mentira (nomes e valores inventados); CORRERIA_PRINTS=<pasta> guarda as
fotos."""
import json
import unittest
from urllib.parse import parse_qs, urlparse

from tests.test_screen_read_only_connections import Tela166
from tests.test_screen_last_backup import TELAS, CasaEmDia

APPS = [{"app": "resolvia", "nome": "ResolvIA", "assunto": "tarefas", "ferramentas": True, "anexos": []}]


def cartao(app, nome, n, unidade, **k):
    return {"app": app, "nome": nome, "n": n, "unidade": unidade, "meses": [0] * 12, "pessoas": [], "mais": [], "dinheiro": [], "desde": "2026-01-01", **k}


def resposta(ano, reais):
    if ano < 2026:
        return {"ano": ano, "antes": False, "vazios": ["MemorIA"], "faltam": [],
                "apps": [cartao("odisseia", "OdisseIA", 12, "títulos vistos", desde="2025-04-02", meses=[0, 0, 0, 3, 4, 5, 0, 0, 0, 0, 0, 0])]}
    return {"ano": ano, "antes": True, "vazios": ["MemorIA"], "faltam": ["Atualize o InventarIA para ver o ano dele.", "O EconomIA não respondeu agora."], "apps": [
        cartao("resolvia", "ResolvIA", 312, "tarefas feitas", meses=[20, 18, 25, 30, 22, 28, 41, 26, 24, 27, 26, 25], campeao=["julho", 41],
               pessoas=[["Ana", 148], ["Beto", 120], ["Maria Aparecida", 44]], mais=["A lista que mais andou foi Casa, com 90 tarefas."]),
        cartao("odisseia", "OdisseIA", 41, "títulos vistos", meses=[2, 3, 1, 4, 2, 5, 9, 3, 2, 4, 3, 3], campeao=["julho", 9], mais=["28 filmes, 9 séries e 4 livros."]),
        cartao("gerencia", "GerencIA", 1240, "lançamentos", meses=[0, 0, 100, 120, 110, 130, 140, 125, 120, 135, 130, 130], campeao=["julho", 140], desde="2026-03-10",
               mais=["A maior parte dos gastos foi Mercado."], dinheiro=["Entraram R$ 84.200 e saíram R$ 71.350."] if reais else []),
        cartao("correria", "CorrerIA", 1, "ronda feita", meses=[0] * 11 + [1], desde="2026-12-20")]}


class Ano(Tela166):
    foto, cabe = CasaEmDia.foto, CasaEmDia.cabe

    def nova(self, larg, alt, tema, erro=False):
        self.pedidos, self.erro = [], erro

        def ano(rota):
            q = {k: v[0] for k, v in parse_qs(urlparse(rota.request.url).query).items()}
            self.pedidos.append((int(q["ano"]), q["dinheiro"]))
            if self.erro:
                return rota.fulfill(status=502, content_type="application/json", body=json.dumps({"erro": "Os módulos não responderam. Tente de novo."}))
            return rota.fulfill(content_type="application/json", body=json.dumps(resposta(int(q["ano"]), q["dinheiro"] == "1")))

        def antes(pg):
            pg.clock.set_fixed_time("2026-12-26T20:00:00-03:00")
            self.trocar("**/api/estado", lambda e: e.update(apps=APPS))
            pg.route("**/api/ano?*", ano)
        self.abrir(largura=larg, altura=alt, antes=antes)
        self.pg.emulate_media(color_scheme=tema)
        self.pg.evaluate("document.querySelector('[data-a=\"mais\"], [data-a=\"lado-ir\"][data-v=\"mais\"]').click()")
        self.pg.click('.mais-menu [data-a="tela-ano"]')

    def linhas(self, app):
        return self.pg.locator(f'.ano-c[data-app="{app}"] .ano-l li').all_inner_texts()

    def test_a_tela(self):
        for larg, alt, tema in TELAS:
            with self.subTest(largura=larg):
                self.nova(larg, alt, tema)
                self.pg.wait_for_selector(".ano-c")
                self.assertEqual(self.pg.locator(".cab-tela h1").inner_text().strip(), "O ano da casa")
                self.assertEqual(self.pedidos, [(2026, "0")], "de início, sem os valores")
                self.assertEqual(self.pg.locator(".ano-n").all_inner_texts(), ["312 tarefas feitas", "41 títulos vistos", "1.240 lançamentos", "1 ronda feita"])
                self.assertEqual(self.linhas("resolvia"), ["O mês campeão foi julho, com 41.", "A lista que mais andou foi Casa, com 90 tarefas.", "Ana 148 · Beto 120 · Maria Aparecida 44"])
                self.assertEqual(self.linhas("gerencia")[-1], "Contado desde 10/03/2026.")
                self.assertEqual(self.pg.locator('.ano-c[data-app="correria"] .ano-m').count(), 0, "um mês só não vira gráfico")
                self.assertEqual(self.pg.locator("#ano-falta .lead").all_inner_texts(),
                                 ["Nada registrado em 2026: MemorIA.", "Atualize o InventarIA para ver o ano dele.", "O EconomIA não respondeu agora."])
                self.cabe()
                self.foto(f"179-ano-{larg}")
                if larg == 390:
                    self.pg.screenshot(path=self.inteira(f"179-ano-{larg}-inteira"), full_page=True) if self.inteira("") else None
                if larg < 1000:  # no celular, os Filtros começam fechados
                    self.assertEqual(self.pg.locator(".agrupar-val").inner_text(), "· 2026")
                    self.pg.click("#rel-filtros")
                self.pg.click('[data-a="ano-reais"]')
                self.pg.wait_for_function("() => document.querySelector('.ano-c[data-app=\"gerencia\"]').innerText.includes('84.200')")
                self.assertEqual(self.pedidos[-1], (2026, "1"))
                self.cabe()
                self.foto(f"179-ano-reais-{larg}")
                self.assertIn("dinheiro=1", self.pg.get_attribute(".rel-tools > a.btn", "href"))
                self.pg.click('#ano-quais [data-v="2025"]')
                self.pg.wait_for_function("() => document.querySelectorAll('.ano-c').length === 1")
                self.assertEqual(self.pg.locator("#ano-quais .chip").all_inner_texts(), ["2026", "2025"])
                self.assertEqual(self.pg.locator(".rel-meta").inner_text(), "2025")
                self.pg.click('[data-a="ano-reais"]')
                self.cabe()

    def inteira(self, nome):
        import os
        p = os.environ.get("CORRERIA_PRINTS")
        return os.path.join(p, nome + ".png") if p else ""

    def test_sem_resposta(self):
        self.nova(390, 844, "dark", erro=True)
        self.pg.wait_for_selector('[data-a="de-novo"][data-v="ano"]')
        self.assertIn("Os módulos não responderam.", self.pg.locator("#app").inner_text())
        self.erro = False
        self.pg.click('[data-a="de-novo"][data-v="ano"]')
        self.pg.wait_for_selector(".ano-c")


for _n in [n for n in dir(Tela166) if n.startswith("test_")]:  # só o preparo dela; os testes rodam lá
    setattr(Ano, _n, None)
del Tela166

if __name__ == "__main__":
    unittest.main()
