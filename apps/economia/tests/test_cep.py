"""O CEP vira rua, bairro, cidade e UF (a BrasilAPI falsa do support.py, com endereços inventados), guardado em /data/cep.json; o CEP que não existe;
sem internet, o campo fica à mão; a rota /api/cep, a ferramenta economia_cep do CorrerIA, o CEP do economia_mudar_opcoes e o endereço na busca com
IA. E o Roteiro sem o combustível, com o guardado intacto."""
import json
import os
from pathlib import Path

from support import CEP
from test_api_routes import RouteList


class Cep(RouteList):
    def cep_requests(self):
        return [p for p in self.stores.requests if "/brasilapi/" in p[1]]

    def test_o_endereco_pelo_cep_guardado(self):
        S = self.S
        g = S.cep_address("01001-000")
        self.assertEqual(g, {"cep": "01001-000", "rua": "Rua das Flores", "bairro": "Jardim Exemplo", "cidade": "Exemplópolis", "uf": "SP",
                             "lat": -23.5, "lon": -46.65})
        self.assertEqual(S.address_txt(g), "Rua das Flores, Jardim Exemplo, Exemplópolis - SP")
        self.assertTrue(self.cep_requests()[0][2].get("User-Agent", "").startswith("EconomIA/"), "o nome do app, sem dado de ninguém")
        # guardado: a segunda vez não pergunta de novo; sem rede, só o guardado
        self.assertEqual(S.cep_address("01001000"), g)
        self.assertEqual(S.cep_address("01002-000", network=False), None)
        self.assertEqual(len(self.cep_requests()), 1)
        kept = json.loads(Path(os.path.join(self.folder, "cep.json")).read_text(encoding="utf-8"))
        self.assertEqual(list(kept), ["01001000"])
        # sem as coordenadas (vêm vazias): só o endereço
        self.assertEqual(S.cep_address("01002000"), {"cep": "01002-000", "rua": "Avenida dos Ipês", "bairro": "Vila Nova", "cidade": "Exemplópolis", "uf": "SP"})
        # o que não existe: guardado um dia; incompleto: nem pergunta
        self.assertEqual(S.cep_address("09999-000"), {"cep": "09999-000", "nada": True})
        n = len(self.cep_requests())
        self.assertEqual(S.cep_address("09999000"), {"cep": "09999-000", "nada": True})
        self.assertEqual(S.cep_address("123"), None)
        self.assertEqual(len(self.cep_requests()), n)
        # velho: pergunta de novo
        kept = json.loads(Path(os.path.join(self.folder, "cep.json")).read_text(encoding="utf-8"))
        kept["09999000"]["em"] = "2020-01-01T00:00:00+00:00"
        S.write_json(S.CEPS, kept)
        S.cep_address("09999000")
        self.assertEqual(len(self.cep_requests()), n + 1)
        # fora do ar (500) e sem internet: None, nada guardado, o campo fica à mão
        self.assertIsNone(S.cep_address("05999999"))
        self.assertTrue(any("a BrasilAPI respondeu 500" in m for m in self.log))
        S.BRASILAPI = "http://127.0.0.1:9"
        self.assertIsNone(S.cep_address("01003000"))
        self.assertNotIn("05999999", json.loads(Path(os.path.join(self.folder, "cep.json")).read_text(encoding="utf-8")))
        self.assertEqual(S.address_txt({"cidade": "Exemplópolis"}), "Exemplópolis")

    def test_a_rota(self):
        st, d = self.asks("GET", "/api/cep?cep=01001-000")
        self.assertEqual((st, d["ok"], d["endereco"], d["cidade"]), (200, True, "Rua das Flores, Jardim Exemplo, Exemplópolis - SP", "Exemplópolis"))
        self.assertEqual(self.asks("GET", "/api/cep?cep=09999000")[1], {"cep": "09999-000", "nada": True, "ok": False, "endereco": ""})
        self.assertEqual(self.asks("GET", "/api/cep?cep=12")[1], {"ok": False})
        self.assertEqual(self.asks("GET", "/api/cep")[1], {"ok": False})

    def test_o_correria(self):
        S = self.S
        uses = lambda **a: S.use_tool("cep", a, "Claude")  # noqa: E731
        # Sem cep, pede o CEP, nunca o endereço da casa; o da casa mandado não vem marcado como tal
        self.assertRaisesRegex(S.ToolError, r"^Qual CEP\? Mande cep com os 8 números", uses)
        self.assertRaisesRegex(S.ToolError, "Qual CEP", uses, cep="  ")
        self.assertEqual(uses(cep="01001-000"), "CEP 01001-000: Rua das Flores, Jardim Exemplo, Exemplópolis - SP.")
        self.assertEqual(uses(cep="01002000"), "CEP 01002-000: Avenida dos Ipês, Vila Nova, Exemplópolis - SP.")
        self.assertEqual(uses(cep="09999-000"), "O CEP 09999-000 não existe na BrasilAPI. Confira os números.")
        self.assertEqual(uses(cep="05999999"), "A BrasilAPI não respondeu agora (sem internet?). Tente de novo daqui a pouco.")
        self.assertRaisesRegex(S.ToolError, "cep: os 8 números", uses, cep="123")
        self.config(cep="")
        self.assertRaisesRegex(S.ToolError, "Qual CEP", uses)
        self.config()
        f = next(x for x in S.CORRERIA_TOOLS if x["nome"] == "cep")
        self.assertEqual((f["grava"], list(f["entrada"]["properties"]), f["entrada"].get("required")), (False, ["cep"], ["cep"]))
        self.assertNotIn("Sem cep, o da casa", f["descricao"])
        # o CEP novo da casa: a BrasilAPI confere, mas nem o número nem o endereço voltam
        t = S.use_tool("mudar_opcoes", {"cep": "01002000"}, "Claude")
        self.assertIn("Opções mudadas: CEP da casa trocado (a BrasilAPI conhece esse CEP).", t)
        self.assertNotIn("01002", t)
        self.assertNotIn("Ipês", t)
        self.assertIn("CEP da casa trocado (a BrasilAPI não conhece esse CEP: confira os números)", S.use_tool("mudar_opcoes", {"cep": "09999-000"}, "Claude"))
        self.assertIn("Opções mudadas: CEP da casa trocado.", S.use_tool("mudar_opcoes", {"cep": "05999999"}, "Claude"))
        self.assertEqual(S.load_config()["cep"], "05999-999")

    def test_a_busca_com_ia_sabe_o_endereco(self):
        S = self.S
        self.config(lojas={"adicionar": [{"categoria": "mercados", "nome": "Mercado da Ana", "cep": "01002-000",
                                          "endereco": "Avenida dos Ipês, 120, Vila Nova, Exemplópolis - SP"}]})
        p = S.instructions_for("mercados", S.load_config())
        self.assertIn(f"perto do CEP {CEP}, num raio", p, "a busca não espera a BrasilAPI: só o guardado")
        self.assertIn("Mercado da Ana (Avenida dos Ipês, 120, Vila Nova, Exemplópolis - SP)", p)
        S.cep_address(CEP)
        self.assertIn(f"perto do CEP {CEP} (Rua das Flores, Jardim Exemplo, Exemplópolis - SP), num raio", S.instructions_for("mercados", S.load_config()))


class ItineraryWithoutFuel(RouteList):
    def test_o_carro_saiu_e_o_guardado_fica(self):
        S = self.S
        car = {"ligado": True, "km_l": 12, "combustivel": "etanol", "litro": 4.5}
        self.config(roteiro={"carro": dict(car)}, lista=[{"produto": "Café Sol 500 g"}])
        with self.assertRaises(S.ToolError) as e:
            S.use_tool("mudar_opcoes", {"carro": False}, "Claude")
        self.assertRegex(str(e.exception), r"^Argumento desconhecido: carro\. Valem: cep, raio_km, ", "1.144.0: recusado como qualquer campo que não existe")
        for k, v in (("consumo_km_l", 10), ("combustivel", "diesel"), ("preco_litro", 5)):
            self.assertRaises(S.ToolError, S.use_tool, "mudar_opcoes", {k: v}, "Claude")
        self.assertEqual(S.load_config()["roteiro"]["carro"], car, "o guardado fica, para voltar")
        f = next(x for x in S.CORRERIA_TOOLS if x["nome"] == "mudar_opcoes")
        self.assertFalse({"carro", "consumo_km_l", "combustivel", "preco_litro"} & set(f["entrada"]["properties"]))
        self.assertNotRegex(f["descricao"], r"\bcarro\b(?! da casa)", "só no etanol, que compara com o carro da casa")
        self.assertNotIn("carro", json.loads(S.use_tool("opcoes", {}, "Claude")))


class HomeDoesNotLeave(RouteList):
    """O CEP e o endereço da casa nunca saem por uma ferramenta do CorrerIA (WhatsApp, Claude, MCP),
    com ou sem argumentos; a tela do app continua com o endereço (a rota /api/cep, só pelo ingress)."""

    def test_nenhuma_ferramenta_devolve_a_casa(self):
        S = self.S
        S.cep_address(CEP)  # o endereço da casa guardado, como depois da primeira busca
        home = (CEP[:5], "Rua das Flores", "Jardim Exemplo")
        read_items = [f["nome"] for f in S.CORRERIA_TOOLS if not f["grava"] and f["nome"] not in ("combustivel", "avaliar_produto", "carrinho")]
        self.assertIn("cep", read_items)
        for name in read_items:
            for args in ({}, {"cep": ""}, {"produto": "Leite integral"}):
                try:
                    t = S.use_tool(name, dict(args), "Claude")
                except S.ToolError as e:
                    t = str(e)
                for x in home:
                    self.assertNotIn(x, str(t), f"{name} {args}")
        o = json.loads(S.use_tool("opcoes", {}, "Claude"))
        self.assertNotIn("cep", o)
        self.assertIs(o["tem_cep"], True)
        self.config(cep="")
        self.assertIs(json.loads(S.use_tool("opcoes", {}, "Claude"))["tem_cep"], False)
        # a lista das ferramentas (o que o CorrerIA lê) também não leva
        self.assertFalse(any(x in json.dumps(S.CORRERIA_TOOLS, ensure_ascii=False) for x in home))
