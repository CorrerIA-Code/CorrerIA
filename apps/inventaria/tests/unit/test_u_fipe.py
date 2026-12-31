"""O fipe.py (o código, o ano, a resposta da BrasilAPI), o código e o ano guardados num veículo (só num bem do tipo Veículos), o valor do mês
guardado por uma semana, a rota da ficha e as ferramentas do CorrerIA. A BrasilAPI é de mentira; o carro e os valores, inventados. Nada muda o
valor de um bem sem a pessoa pedir."""
import json
import threading
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

from _boot import UnitBase, server as S

from ai import tools_inventaria as F
from integrations import fipe as P, vehicle_prices
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

ANA = {"id": "person.ana", "nome": "Ana"}
TABLE = [{"valor": "R$ 60.000,00", "marca": "Marca Exemplo", "modelo": "Carro Exemplo 1.0", "anoModelo": 2020, "combustivel": "Gasolina", "codigoFipe": "001234-5", "mesReferencia": "novembro de 2026 "},
          {"valor": "R$ 55.000,00", "marca": "Marca Exemplo", "modelo": "Carro Exemplo 1.0", "anoModelo": 2020, "combustivel": "Álcool", "codigoFipe": "001234-5", "mesReferencia": "novembro de 2026 "},
          {"valor": "R$ 120.500,50", "marca": "Marca Exemplo", "modelo": "Carro Exemplo 1.0", "anoModelo": 32000, "combustivel": "Gasolina", "codigoFipe": "001234-5", "mesReferencia": "novembro de 2026 "},
          {"valor": 70000, "marca": "Marca Exemplo", "modelo": "Carro Exemplo 1.0", "anoModelo": 2018, "combustivel": "Gasolina", "mesReferencia": "novembro de 2026"},
          {"valor": "x", "anoModelo": 2011}, "ruim"]

VEHICLE = {"valor": "R$ 60.000,00", "marca": "Marca Exemplo", "modelo": "Carro Exemplo 1.0", "anoModelo": 2020, "combustivel": "Flex", "codigoFipe": "001234-5", "mesReferencia": "novembro de 2026"}
LISTS = {"/marcas/carros": [{"nome": "Marca Exemplo", "valor": "7"}, {"nome": "Outra Marca", "valor": "8"}, "ruim", {"nome": "Sem número"}],
         "/marcas/motos": [{"nome": "Marca de Motos", "valor": "90"}], "/marcas/caminhoes": [{"nome": "Marca Exemplo", "valor": "3"}],
         "/veiculos/carros/7": [{"modelo": "Carro Exemplo 1.0", "valor": "70"}, {"modelo": "Carro Exemplo  2.0 Turbo", "valor": "71"}], "/veiculos/carros/8": [{"modelo": "Outro", "valor": "80"}],
         "/veiculos/motos/90": [{"modelo": "Moto 150", "valor": "91"}], "/veiculos/caminhoes/3": [{"modelo": "Caminhão 6x4", "valor": "30"}],
         "/anos/carros/7/70": [{"nome": "32000 Flex", "valor": "32000-5"}, {"nome": "2020 Flex", "valor": "2020-5"}, {"nome": "2018 Gasolina", "valor": "2018-1"}],
         "/anos/motos/90/91": [{"nome": "2019 Gasolina", "valor": "2019-1"}], "/detalhes/carros/7/70/2020-5": VEHICLE,
         "/detalhes/motos/90/91/2019-1": {**VEHICLE, "codigoFipe": "765432-1", "modelo": "Moto 150", "anoModelo": 2019}}


class Api(BaseHTTPRequestHandler):
    requests, status, spare, asked, lists = [], {}, {}, [], {}

    def log_message(self, *a):
        pass

    def do_GET(self):
        code_id = self.path.rsplit("/", 1)[-1]
        if self.path.split("/")[1] in P.STEPS:
            type(self).asked.append(self.path)
            st = type(self).status.get("listas") or 200
            body = type(self).lists.get(self.path, {"message": "x"})
        elif self.path.startswith("/spare/"):
            found = type(self).spare.get(self.path.removeprefix("/spare/"))
            st, body = found if isinstance(found, tuple) else (200, found) if found else (404, {"error": "x"})
        else:
            type(self).requests.append(code_id)
            st = type(self).status.get(code_id) or (200 if code_id == "001234-5" else 404)
            body = TABLE if st == 200 else {"message": "x"}
        datum = json.dumps(body).encode()
        self.send_response(st)
        self.send_header("Content-Length", str(len(datum)))
        self.end_headers()
        self.wfile.write(datum)


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        Api.requests, Api.status, Api.asked, Api.lists = [], {}, [], dict(LISTS)
        vehicle_prices._lists.clear()
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), Api)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (self.srv.shutdown(), self.srv.server_close()))
        base = f"http://127.0.0.1:{self.srv.server_address[1]}"
        Api.spare = {}
        for name, value in (("BASE", base), ("SPARE", base + "/spare")):
            p = mock.patch.object(P, name, value)
            p.start()
            self.addCleanup(p.stop)
        S.write_json_atomic(S.FIPE_FILE, {})

    def call_fn(self, name, args=None):
        return F.call_fn(name, args or {}, ANA, "Claude")

    def json(self, name, args=None):
        return json.loads(self.call_fn(name, args))

    def error(self, name, args, part):
        with self.assertRaises(values.ToolError) as cm:
            self.call_fn(name, args)
        self.assertIn(part, str(cm.exception))

    def car(self, **more):
        assets = self.store.create_room({"kind": "bens"}) if not any(r.get("kind") == "bens" for r in self.store.data["rooms"]) else None
        assets = assets or next(r for r in self.store.data["rooms"] if r.get("kind") == "bens")
        return self.store.create_items([{"room": assets["id"], "name": "Carro Exemplo", "cat": "veiculos", "value": 50000, **more}], "Ana")[0]


class Module(Base):
    def test_codigo_ano_e_o_que_a_pessoa_escreve(self):
        self.assertEqual([P.code(x) for x in ("001234-5", "0012345", " 001.234-5 ", "12345", "", None)], ["001234-5", "001234-5", "001234-5", "", "", ""])
        self.assertEqual([P.year(x) for x in (2020, "2020", 32000, 1900, "x", None)], [2020, 2020, 32000, 0, 0, 0])
        self.assertEqual([P.separate(x) for x in ("001234-5 2020", "0012345/2020", "001234-5", "2020", "ano 1999 cod 001004-9", "")],
                         [("001234-5", 2020), ("001234-5", 2020), ("001234-5", 0), ("", 2020), ("001004-9", 0), ("", 0)])
        self.assertEqual([P._value(x) for x in ("R$ 60.000,00", 70000, True, "x", -1, None)], [60000.0, 70000.0, 0.0, 0.0, 0.0, 0.0])

    def test_consultar_e_os_erros(self):
        ls = P.query("0012345")
        self.assertEqual([(x["ano"], x["combustivel"], x["valor"]) for x in ls], [(32000, "Gasolina", 120500.5), (2020, "Gasolina", 60000.0), (2020, "Álcool", 55000.0), (2018, "Gasolina", 70000.0)])
        self.assertEqual(ls[1]["mes"], "novembro de 2026")
        self.assertEqual(P.of_year(ls, 2020)["valor"], 60000.0, "com dois combustíveis, o de maior valor")
        self.assertIsNone(P.of_year(ls, 1999))
        self.assertEqual(Api.requests, ["001234-5"])
        for code_id, st, sentence in (("123", None, "7 números"), ("001004-9", None, "não está na Tabela FIPE"), ("001234-5", 500, "não respondeu. Tente de novo")):
            Api.status = {code_id: st} if st else {}
            with self.assertRaises(P.Err) as cm:
                P.query(code_id)
            self.assertIn(sentence, str(cm.exception))
        with self.assertRaises(P.Err):
            P.query("001234-5", base="http://127.0.0.1:9/x", timeout=2)
        self.assertEqual(P.from_answer({"erro": 1}), [])
        with mock.patch.object(P, "from_answer", return_value=[]), self.assertRaises(P.Err):
            P.query("001234-5")


def spare_price(year, price="R$ 61.000,00", model="Carro Exemplo 1.0", code="001234-5"):
    return {"vehicleType": 2, "price": price, "brand": "Marca Exemplo", "model": model, "modelYear": year, "fuel": "Gasolina", "codeFipe": code, "referenceMonth": "dezembro de 2026"}


class Reserve(Base):
    """A segunda fonte: entra quando a BrasilAPI não responde ou muda de forma, e só com o mesmo veículo e o mesmo ano."""

    def setUp(self):
        super().setUp()
        Api.status = {"001234-5": 500}
        Api.spare = {"motorcycles/001234-5/years": [{"code": "2020-1", "name": "2020 Gasolina"}, {"code": "2018-1", "name": "2018 Gasolina"}, {"code": "ruim"}], "motorcycles/001234-5/years/2020-1": spare_price(2020), "motorcycles/001234-5/years/2018-1": spare_price(2018, "R$ 50.000,00")}

    def test_the_value_of_the_year(self):
        r = S.fipe_of("001234-5", 2020)
        self.assertEqual((r["valor"], r["mes"], r["anos"], r["modelo"]), (61000.0, "dezembro de 2026", [2018, 2020], "Carro Exemplo 1.0"))
        self.assertNotIn("lido", r)
        Api.spare = {}
        self.assertEqual(S.fipe_of("001234-5", 2020)["valor"], 61000.0, "guardado por uma semana")
        with self.assertRaises(S.ApiError):
            S.fipe_of("001004-9", 2020)

    def test_the_first_source_that_changed_shape(self):
        Api.status = {}
        with mock.patch.object(P, "from_answer", side_effect=[[], P.from_answer([{"anoModelo": 2020, "valor": 61000, "modelo": "Carro Exemplo 1.0"}])]):
            self.assertEqual(S.fipe_of("001234-5", 2020)["valor"], 61000.0)

    def test_another_vehicle_does_not_count(self):
        for wrong in (spare_price(2019), spare_price(2020, code="009999-9"), spare_price(2020, "x"), [], {"price": "R$ 1,00"}):
            S.write_json_atomic(S.FIPE_FILE, {})
            Api.spare["motorcycles/001234-5/years/2020-1"] = wrong
            with self.subTest(wrong=str(wrong)[:60]), self.assertRaises(S.ApiError) as cm:
                S.fipe_of("001234-5", 2020)
            self.assertEqual(cm.exception.status, 502)

    def test_with_a_saved_value(self):
        Api.status = {}
        self.assertEqual(S.fipe_of("001234-5", 2020)["valor"], 60000.0)
        old = (datetime.now() - timedelta(days=S.FIPE_DAYS + 3)).isoformat(timespec="seconds")
        d = S.read_json(S.FIPE_FILE)
        d["001234-5"] = {"em": old, "linhas": d["001234-5"]["linhas"]}  # como as versões de antes guardavam
        S.write_json_atomic(S.FIPE_FILE, d)
        Api.status = {"001234-5": 500}
        Api.spare["motorcycles/001234-5/years/2020-1"] = spare_price(2020, model="Outro Carro 2.0")
        r = S.fipe_of("001234-5", 2020)
        self.assertEqual((r["valor"], r["lido"]), (60000.0, old[:10]), "outro modelo não vale: fica o último valor, com o dia dele")
        Api.spare["motorcycles/001234-5/years/2020-1"] = spare_price(2020)
        self.assertEqual(S.fipe_of("001234-5", 2020)["valor"], 61000.0)
        Api.spare = {}
        r = S.fipe_of("001234-5", 2018)
        self.assertEqual((r["valor"], r["lido"]), (70000.0, old[:10]), "o ano que a reserva não leu continua com o dia de antes")

    def test_a_year_the_code_does_not_have(self):
        r = S.fipe_of("001234-5", 1999)
        self.assertEqual((r["valor"], r["anos"], r["modelo"]), (0, [2018, 2020], "Carro Exemplo 1.0"))



class Choose(Base):
    """Escolher marca e modelo: quem não tem o código chega nele, pela BrasilAPI ou, com ela fora do ar, pela segunda fonte."""

    def test_from_the_make_to_the_code(self):
        self.assertEqual(vehicle_prices.choose("carros"), [{"id": "7", "nome": "Marca Exemplo"}, {"id": "8", "nome": "Outra Marca"}], "o que não tem nome e número fica de fora")
        self.assertEqual([x["nome"] for x in vehicle_prices.choose("carros", "7")], ["Carro Exemplo 1.0", "Carro Exemplo 2.0 Turbo"])
        self.assertEqual(vehicle_prices.choose("carros", "7", "70"), [{"id": "2020-5", "nome": "2020 Flex"}, {"id": "2018-1", "nome": "2018 Gasolina"}], "sem o zero quilômetro")
        found = vehicle_prices.choose("carros", "7", "70", "2020-5")
        self.assertEqual((found["codigo"], found["ano"], found["valor"], found["mes"]), ("001234-5", 2020, 60000.0, "novembro de 2026"))

    def test_the_list_is_kept_and_the_old_one_serves_when_nobody_answers(self):
        vehicle_prices.choose("carros")
        vehicle_prices.choose("carros")
        self.assertEqual(Api.asked, ["/marcas/carros"], "guardada: um pedido só")
        when, kept = vehicle_prices._lists[("carros",)]
        vehicle_prices._lists[("carros",)] = (when - timedelta(days=S.FIPE_DAYS + 1), kept)
        Api.status["listas"] = 500
        self.assertEqual(vehicle_prices.choose("carros"), kept)
        with self.assertRaises(S.ApiError) as e:
            vehicle_prices.choose("motos")
        self.assertEqual((e.exception.status, str(e.exception)), (502, "A Tabela FIPE não respondeu. Tente de novo daqui a pouco."))

    def test_the_second_source(self):
        """Os mesmos números de marca e de modelo, com outros nomes nos campos."""
        Api.status["listas"] = 500
        Api.spare = {"cars/brands": [{"code": "7", "name": "Marca Exemplo"}], "cars/brands/7/models": [{"code": "70", "name": "Carro Exemplo 1.0"}],
                     "cars/brands/7/models/70/years": [{"code": "2020-5", "name": "2020 Flex"}],
                     "cars/brands/7/models/70/years/2020-5": {"price": "R$ 61.000,00", "brand": "Marca Exemplo", "model": "Carro Exemplo 1.0", "modelYear": 2020, "fuel": "Flex", "codeFipe": "001234-5",
                                                              "referenceMonth": "novembro de 2026"}}
        self.assertEqual([vehicle_prices.choose("carros", *x)[0]["id"] for x in ((), ("7",), ("7", "70"))], ["7", "70", "2020-5"])
        self.assertEqual(vehicle_prices.choose("carros", "7", "70", "2020-5")["valor"], 61000.0)

    def test_another_shape_and_a_wrong_request(self):
        Api.lists["/marcas/carros"] = {"itens": []}
        with self.assertRaises(P.NoResponse):
            P.choose("carros")
        for wrong in (("barcos",), ("carros", "../x"), ("carros", "7", "70", "2020-5", "1"), ("carros", "7", "")):
            with self.subTest(pedido=wrong), self.assertRaisesRegex(P.Err, "a partir da marca"):
                P.choose(*wrong)
        self.assertEqual(Api.asked, ["/marcas/carros"], "o pedido errado não sai de casa")

    def test_the_route(self):
        sent = []
        h = mock.Mock(send_json=lambda o, st=200: sent.append(o))
        vehicle_prices.r_choose(h, {"tipo": ["carros"], "marca": ["7"], "modelo": [""]})
        self.assertEqual([x["id"] for x in sent[0]["itens"]], ["70", "71"])
        vehicle_prices.r_choose(h, {"tipo": ["carros"], "marca": ["7"], "modelo": ["70"], "ano": ["2020-5"]})
        self.assertEqual(sent[1]["codigo"], "001234-5")
        with mock.patch.object(vehicle_prices.enabled, "assets_enabled", lambda: False), self.assertRaisesRegex(S.ApiError, "Os bens estão desligados"):
            vehicle_prices.r_choose(h, {"tipo": ["carros"]})

    def test_the_ai_finds_it_by_the_name(self):
        r = self.json("fipe", {"marca": "marca exemplo", "modelo": "exemplo 1.0", "ano": 2020})
        self.assertEqual((r["codigo"], r["valor_fipe"], r["veiculo"]), ("001234-5", 60000.0, "Marca Exemplo Carro Exemplo 1.0"))
        self.assertEqual(self.json("fipe", {"marca": "Marca Exemplo", "modelo": "carro"})["modelos"], ["Carro Exemplo 1.0", "Carro Exemplo 2.0 Turbo"])
        self.assertEqual(self.json("fipe", {"marca": "Marca Exemplo", "modelo": "Carro Exemplo 1.0"})["anos"], [2020, 2018])
        self.assertIn("não tem o ano 1999", self.json("fipe", {"marca": "Marca Exemplo", "modelo": "Carro Exemplo 1.0", "ano": 1999})["aviso"])
        self.assertEqual(self.json("fipe", {"marca": "Marca de Motos", "modelo": "150", "ano": 2019})["codigo"], "765432-1", "sem o tipo, procura nos três")
        self.error("fipe", {"marca": "Marca Exemplo", "modelo": "Barco"}, "não tem Barco da Marca Exemplo")
        self.error("fipe", {"marca": "Nenhuma", "modelo": "x"}, "não tem a marca Nenhuma")
        self.error("fipe", {"marca": "Marca Exemplo"}, "Mande a marca e o modelo")


class Stored(Base):
    def test_so_num_veiculo_e_o_que_vale(self):
        c = self.car(fipe="0012345 2020")
        self.assertEqual((c["fipe"], c["fipeYear"], c["value"]), ("001234-5", 2020, 50000.0))
        c = self.store.update_item(c["id"], {"fipe": "001004-9", "fipeYear": "2020"}, "Ana")
        self.assertEqual((c["fipe"], c["fipeYear"]), ("001004-9", 2020))
        for bad in ("001234-5", "2020", "abc", "001234-5 32000"):
            with self.assertRaises(S.ApiError) as cm:
                self.store.update_item(c["id"], {"fipe": bad}, "Ana")
            self.assertIn("o código e o ano do veículo", cm.exception.msg)
        c = self.store.update_item(c["id"], {"name": "Carro Novo"}, "Ana")
        self.assertEqual(c["fipe"], "001004-9", "mudar outra coisa não tira")
        c = self.store.update_item(c["id"], {"cat": "imoveis"}, "Ana")
        self.assertNotIn("fipe", c, "deixou de ser veículo: sai")
        self.assertNotIn("fipeYear", c)
        c = self.store.update_item(c["id"], {"cat": "veiculos", "fipe": "001234-5 2020"}, "Ana")
        c = self.store.update_item(c["id"], {"fipe": ""}, "Ana")
        self.assertNotIn("fipe", c, "vazio tira")
        home = next(r for r in self.store.data["rooms"] if not r.get("kind"))
        it = self.store.create_items([{"room": home["id"], "name": "Sofá", "fipe": "001234-5 2020"}], "Ana")[0]
        self.assertNotIn("fipe", it, "num item da casa, não guarda")
        self.assertEqual(S.clean_fipe(""), ("", 0))

    def test_valor_do_mes_guardado_por_uma_semana(self):
        c = self.car(fipe="001234-5 2020")
        r = S.fipe_item(c["id"])
        self.assertEqual(r, {"codigo": "001234-5", "ano": 2020, "valor": 60000.0, "marca": "Marca Exemplo", "modelo": "Carro Exemplo 1.0", "combustivel": "Gasolina",
                             "mes": "novembro de 2026", "anos": [2018, 2020]})
        S.fipe_item(c["id"])
        self.assertEqual(len(Api.requests), 1, "dentro da semana, não consulta de novo")
        self.assertEqual(self.store.item(c["id"])["value"], 50000.0, "consultar não muda o valor do bem")
        d = S.read_json(S.FIPE_FILE)
        d["001234-5"]["em"] = old = (datetime.now() - timedelta(days=S.FIPE_DAYS + 1)).isoformat(timespec="seconds")
        d["001234-5"]["dias"] = dict.fromkeys(d["001234-5"]["dias"], old)  # cada ano guarda o dia dele
        S.write_json_atomic(S.FIPE_FILE, d)
        Api.status = {"001234-5": 500}
        r = S.fipe_item(c["id"])
        self.assertEqual((r["valor"], r["lido"]), (60000.0, d["001234-5"]["em"][:10]), "sem resposta, vale o guardado, com o dia dele")
        self.assertEqual(len(Api.requests), 2)
        self.assertEqual(S.fipe_of("001234-5", 1999)["valor"], 0, "o código não tem esse ano")
        S.write_json_atomic(S.FIPE_FILE, {"001234-5": {"em": "ruim", "linhas": []}})
        Api.spare = {f"{kind}/001234-5/years": (500, {}) for kind in P.KINDS}  # a segunda fonte também fora do ar
        with self.assertRaises(S.ApiError) as cm:
            S.fipe_item(c["id"])
        self.assertEqual(cm.exception.status, 502)
        with self.assertRaises(S.ApiError) as cm:
            S.fipe_of("001004-9", 2020)
        self.assertEqual(cm.exception.status, 404)
        for iid, st in (("nao-existe", 404), (self.car()["id"], 400)):
            with self.assertRaises(S.ApiError) as cm:
                S.fipe_item(iid)
            self.assertEqual(cm.exception.status, st)

        class H:
            def send_json(self, o, st=200):
                self.o = o
        h = H()
        Api.status = {}
        S.r_fipe(h, {"item": [c["id"]]})
        self.assertEqual(h.o["valor"], 60000.0)


class Tools(Base):
    def test_fipe_pelo_bem_e_pelo_codigo(self):
        c = self.car(fipe="001234-5 2020")
        r = self.json("fipe", {"id": c["id"]})
        self.assertEqual((r["valor_fipe"], r["valor_gravado"], r["diferenca"], r["veiculo"], r["tabela_de"], r["combustivel"]),
                         (60000.0, 50000.0, 10000.0, "Marca Exemplo Carro Exemplo 1.0", "novembro de 2026", "Gasolina"))
        self.assertEqual(self.store.item(c["id"])["value"], 50000.0, "só lê")
        r = self.json("fipe", {"codigo": "0012345", "ano": 2018})
        self.assertEqual((r["valor_fipe"], "item" in r), (70000.0, False))
        r = self.json("fipe", {"codigo": "001234-5", "ano": 1999})
        self.assertEqual((r["aviso"], r["anos_do_codigo"], "valor_fipe" in r), ("O código não tem o ano 1999 na tabela.", [2018, 2020], False))
        self.error("fipe", {}, "Mande o id de um bem com o código FIPE")
        self.error("fipe", {"codigo": "001004-9", "ano": 2020}, "não está na Tabela FIPE")
        self.error("fipe", {"id": self.car()["id"]}, "não tem o código da Tabela FIPE")
        self.assertFalse(definitions.BY_NAME_MAP["fipe"]["grava"])
        self.assertEqual(self.json("ver_item", {"id": c["id"]})["fipe"], "001234-5 2020")

    def test_guardar_o_codigo_pelas_ferramentas(self):
        c = self.car()
        self.call_fn("editar_item", {"id": c["id"], "fipe": "001234-5 2020"})
        self.assertEqual((self.store.item(c["id"])["fipe"], self.store.item(c["id"])["fipeYear"]), ("001234-5", 2020))
        self.error("editar_item", {"id": c["id"], "fipe": "abc"}, "o código e o ano do veículo")
        self.call_fn("editar_item", {"id": c["id"], "fipe": ""})
        self.assertNotIn("fipe", self.store.item(c["id"]))
        home = next(i for i in self.store.data["items"] if not (self.store.room(i["room"]) or {}).get("kind"))
        self.error("editar_item", {"id": home["id"], "fipe": "001234-5 2020"}, "fipe só vale num veículo")
        self.call_fn("cadastrar_itens", {"comodo": "Bens", "itens": [{"nome": "Moto Exemplo", "valor": 9000, "categoria": "Veículos", "fipe": "001234-5 2018"}]})
        motorcycle = next(i for i in self.store.data["items"] if i["name"] == "Moto Exemplo")
        self.assertEqual((motorcycle["fipe"], motorcycle["fipeYear"]), ("001234-5", 2018))
