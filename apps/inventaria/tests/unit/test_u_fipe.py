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
from integrations import fipe as P
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

ANA = {"id": "person.ana", "nome": "Ana"}
TABELA = [{"valor": "R$ 60.000,00", "marca": "Marca Exemplo", "modelo": "Carro Exemplo 1.0", "anoModelo": 2020, "combustivel": "Gasolina", "codigoFipe": "001234-5", "mesReferencia": "novembro de 2026 "},
          {"valor": "R$ 55.000,00", "marca": "Marca Exemplo", "modelo": "Carro Exemplo 1.0", "anoModelo": 2020, "combustivel": "Álcool", "codigoFipe": "001234-5", "mesReferencia": "novembro de 2026 "},
          {"valor": "R$ 120.500,50", "marca": "Marca Exemplo", "modelo": "Carro Exemplo 1.0", "anoModelo": 32000, "combustivel": "Gasolina", "codigoFipe": "001234-5", "mesReferencia": "novembro de 2026 "},
          {"valor": 70000, "marca": "Marca Exemplo", "modelo": "Carro Exemplo 1.0", "anoModelo": 2018, "combustivel": "Gasolina", "mesReferencia": "novembro de 2026"},
          {"valor": "x", "anoModelo": 2011}, "ruim"]


class Api(BaseHTTPRequestHandler):
    pedidos, status, spare = [], {}, {}

    def log_message(self, *a):
        pass

    def do_GET(self):
        cod = self.path.rsplit("/", 1)[-1]
        if self.path.startswith("/spare/"):
            found = type(self).spare.get(self.path.removeprefix("/spare/"))
            st, body = found if isinstance(found, tuple) else (200, found) if found else (404, {"error": "x"})
        else:
            type(self).pedidos.append(cod)
            st = type(self).status.get(cod) or (200 if cod == "001234-5" else 404)
            body = TABELA if st == 200 else {"message": "x"}
        dado = json.dumps(body).encode()
        self.send_response(st)
        self.send_header("Content-Length", str(len(dado)))
        self.end_headers()
        self.wfile.write(dado)


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        Api.pedidos, Api.status = [], {}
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

    def chamar(self, nome, args=None):
        return F.chamar(nome, args or {}, ANA, "Claude")

    def json(self, nome, args=None):
        return json.loads(self.chamar(nome, args))

    def erro(self, nome, args, parte):
        with self.assertRaises(values.ErroFerramenta) as cm:
            self.chamar(nome, args)
        self.assertIn(parte, str(cm.exception))

    def carro(self, **mais):
        bens = self.store.create_room({"kind": "bens"}) if not any(r.get("kind") == "bens" for r in self.store.data["rooms"]) else None
        bens = bens or next(r for r in self.store.data["rooms"] if r.get("kind") == "bens")
        return self.store.create_items([{"room": bens["id"], "name": "Carro Exemplo", "cat": "veiculos", "value": 50000, **mais}], "Ana")[0]


class Modulo(Base):
    def test_codigo_ano_e_o_que_a_pessoa_escreve(self):
        self.assertEqual([P.codigo(x) for x in ("001234-5", "0012345", " 001.234-5 ", "12345", "", None)], ["001234-5", "001234-5", "001234-5", "", "", ""])
        self.assertEqual([P.ano(x) for x in (2020, "2020", 32000, 1900, "x", None)], [2020, 2020, 32000, 0, 0, 0])
        self.assertEqual([P.separar(x) for x in ("001234-5 2020", "0012345/2020", "001234-5", "2020", "ano 1999 cod 001004-9", "")],
                         [("001234-5", 2020), ("001234-5", 2020), ("001234-5", 0), ("", 2020), ("001004-9", 0), ("", 0)])
        self.assertEqual([P._valor(x) for x in ("R$ 60.000,00", 70000, True, "x", -1, None)], [60000.0, 70000.0, 0.0, 0.0, 0.0, 0.0])

    def test_consultar_e_os_erros(self):
        ls = P.consultar("0012345")
        self.assertEqual([(x["ano"], x["combustivel"], x["valor"]) for x in ls], [(32000, "Gasolina", 120500.5), (2020, "Gasolina", 60000.0), (2020, "Álcool", 55000.0), (2018, "Gasolina", 70000.0)])
        self.assertEqual(ls[1]["mes"], "novembro de 2026")
        self.assertEqual(P.do_ano(ls, 2020)["valor"], 60000.0, "com dois combustíveis, o de maior valor")
        self.assertIsNone(P.do_ano(ls, 1999))
        self.assertEqual(Api.pedidos, ["001234-5"])
        for cod, st, frase in (("123", None, "7 números"), ("001004-9", None, "não está na Tabela FIPE"), ("001234-5", 500, "não respondeu agora")):
            Api.status = {cod: st} if st else {}
            with self.assertRaises(P.Erro) as cm:
                P.consultar(cod)
            self.assertIn(frase, str(cm.exception))
        with self.assertRaises(P.Erro):
            P.consultar("001234-5", base="http://127.0.0.1:9/x", timeout=2)
        self.assertEqual(P.da_resposta({"erro": 1}), [])
        with mock.patch.object(P, "da_resposta", return_value=[]), self.assertRaises(P.Erro):
            P.consultar("001234-5")


def spare_price(year, price="R$ 61.000,00", model="Carro Exemplo 1.0", code="001234-5"):
    return {"vehicleType": 2, "price": price, "brand": "Marca Exemplo", "model": model, "modelYear": year, "fuel": "Gasolina", "codeFipe": code, "referenceMonth": "dezembro de 2026"}


class Reserva(Base):
    """A segunda fonte: entra quando a BrasilAPI não responde ou muda de forma, e só com o mesmo veículo e o mesmo ano."""

    def setUp(self):
        super().setUp()
        Api.status = {"001234-5": 500}
        Api.spare = {"motorcycles/001234-5/years": [{"code": "2020-1", "name": "2020 Gasolina"}, {"code": "2018-1", "name": "2018 Gasolina"}, {"code": "ruim"}], "motorcycles/001234-5/years/2020-1": spare_price(2020), "motorcycles/001234-5/years/2018-1": spare_price(2018, "R$ 50.000,00")}

    def test_the_value_of_the_year(self):
        r = S.fipe_de("001234-5", 2020)
        self.assertEqual((r["valor"], r["mes"], r["anos"], r["modelo"]), (61000.0, "dezembro de 2026", [2018, 2020], "Carro Exemplo 1.0"))
        self.assertNotIn("lido", r)
        Api.spare = {}
        self.assertEqual(S.fipe_de("001234-5", 2020)["valor"], 61000.0, "guardado por uma semana")
        with self.assertRaises(S.ApiError):
            S.fipe_de("001004-9", 2020)

    def test_the_first_source_that_changed_shape(self):
        Api.status = {}
        with mock.patch.object(P, "da_resposta", side_effect=[[], P.da_resposta([{"anoModelo": 2020, "valor": 61000, "modelo": "Carro Exemplo 1.0"}])]):
            self.assertEqual(S.fipe_de("001234-5", 2020)["valor"], 61000.0)

    def test_another_vehicle_does_not_count(self):
        for wrong in (spare_price(2019), spare_price(2020, code="009999-9"), spare_price(2020, "x"), [], {"price": "R$ 1,00"}):
            S.write_json_atomic(S.FIPE_FILE, {})
            Api.spare["motorcycles/001234-5/years/2020-1"] = wrong
            with self.subTest(wrong=str(wrong)[:60]), self.assertRaises(S.ApiError) as cm:
                S.fipe_de("001234-5", 2020)
            self.assertEqual(cm.exception.status, 502)

    def test_with_a_saved_value(self):
        Api.status = {}
        self.assertEqual(S.fipe_de("001234-5", 2020)["valor"], 60000.0)
        old = (datetime.now() - timedelta(days=S.FIPE_DIAS + 3)).isoformat(timespec="seconds")
        d = S.read_json(S.FIPE_FILE)
        d["001234-5"] = {"em": old, "linhas": d["001234-5"]["linhas"]}  # como as versões de antes guardavam
        S.write_json_atomic(S.FIPE_FILE, d)
        Api.status = {"001234-5": 500}
        Api.spare["motorcycles/001234-5/years/2020-1"] = spare_price(2020, model="Outro Carro 2.0")
        r = S.fipe_de("001234-5", 2020)
        self.assertEqual((r["valor"], r["lido"]), (60000.0, old[:10]), "outro modelo não vale: fica o último valor, com o dia dele")
        Api.spare["motorcycles/001234-5/years/2020-1"] = spare_price(2020)
        self.assertEqual(S.fipe_de("001234-5", 2020)["valor"], 61000.0)
        Api.spare = {}
        r = S.fipe_de("001234-5", 2018)
        self.assertEqual((r["valor"], r["lido"]), (70000.0, old[:10]), "o ano que a reserva não leu continua com o dia de antes")

    def test_a_year_the_code_does_not_have(self):
        r = S.fipe_de("001234-5", 1999)
        self.assertEqual((r["valor"], r["anos"], r["modelo"]), (0, [2018, 2020], "Carro Exemplo 1.0"))


class Guardado(Base):
    def test_so_num_veiculo_e_o_que_vale(self):
        c = self.carro(fipe="0012345 2020")
        self.assertEqual((c["fipe"], c["fipeYear"], c["value"]), ("001234-5", 2020, 50000.0))
        c = self.store.update_item(c["id"], {"fipe": "001004-9", "fipeYear": "2020"}, "Ana")
        self.assertEqual((c["fipe"], c["fipeYear"]), ("001004-9", 2020))
        for ruim in ("001234-5", "2020", "abc", "001234-5 32000"):
            with self.assertRaises(S.ApiError) as cm:
                self.store.update_item(c["id"], {"fipe": ruim}, "Ana")
            self.assertIn("o código e o ano do veículo", cm.exception.msg)
        c = self.store.update_item(c["id"], {"name": "Carro Novo"}, "Ana")
        self.assertEqual(c["fipe"], "001004-9", "mudar outra coisa não tira")
        c = self.store.update_item(c["id"], {"cat": "imoveis"}, "Ana")
        self.assertNotIn("fipe", c, "deixou de ser veículo: sai")
        self.assertNotIn("fipeYear", c)
        c = self.store.update_item(c["id"], {"cat": "veiculos", "fipe": "001234-5 2020"}, "Ana")
        c = self.store.update_item(c["id"], {"fipe": ""}, "Ana")
        self.assertNotIn("fipe", c, "vazio tira")
        casa = next(r for r in self.store.data["rooms"] if not r.get("kind"))
        it = self.store.create_items([{"room": casa["id"], "name": "Sofá", "fipe": "001234-5 2020"}], "Ana")[0]
        self.assertNotIn("fipe", it, "num item da casa, não guarda")
        self.assertEqual(S.clean_fipe(""), ("", 0))

    def test_valor_do_mes_guardado_por_uma_semana(self):
        c = self.carro(fipe="001234-5 2020")
        r = S.fipe_item(c["id"])
        self.assertEqual(r, {"codigo": "001234-5", "ano": 2020, "valor": 60000.0, "marca": "Marca Exemplo", "modelo": "Carro Exemplo 1.0", "combustivel": "Gasolina",
                             "mes": "novembro de 2026", "anos": [2018, 2020]})
        S.fipe_item(c["id"])
        self.assertEqual(len(Api.pedidos), 1, "dentro da semana, não consulta de novo")
        self.assertEqual(self.store.item(c["id"])["value"], 50000.0, "consultar não muda o valor do bem")
        d = S.read_json(S.FIPE_FILE)
        d["001234-5"]["em"] = (datetime.now() - timedelta(days=S.FIPE_DIAS + 1)).isoformat(timespec="seconds")
        S.write_json_atomic(S.FIPE_FILE, d)
        Api.status = {"001234-5": 500}
        r = S.fipe_item(c["id"])
        self.assertEqual((r["valor"], r["lido"]), (60000.0, d["001234-5"]["em"][:10]), "sem resposta, vale o guardado, com o dia dele")
        self.assertEqual(len(Api.pedidos), 2)
        self.assertEqual(S.fipe_de("001234-5", 1999)["valor"], 0, "o código não tem esse ano")
        S.write_json_atomic(S.FIPE_FILE, {"001234-5": {"em": "ruim", "linhas": []}})
        with self.assertRaises(S.ApiError) as cm:
            S.fipe_item(c["id"])
        self.assertEqual(cm.exception.status, 502)
        with self.assertRaises(S.ApiError) as cm:
            S.fipe_de("001004-9", 2020)
        self.assertEqual(cm.exception.status, 404)
        for iid, st in (("nao-existe", 404), (self.carro()["id"], 400)):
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


class Ferramentas(Base):
    def test_fipe_pelo_bem_e_pelo_codigo(self):
        c = self.carro(fipe="001234-5 2020")
        r = self.json("fipe", {"id": c["id"]})
        self.assertEqual((r["valor_fipe"], r["valor_gravado"], r["diferenca"], r["veiculo"], r["tabela_de"], r["combustivel"]),
                         (60000.0, 50000.0, 10000.0, "Marca Exemplo Carro Exemplo 1.0", "novembro de 2026", "Gasolina"))
        self.assertEqual(self.store.item(c["id"])["value"], 50000.0, "só lê")
        r = self.json("fipe", {"codigo": "0012345", "ano": 2018})
        self.assertEqual((r["valor_fipe"], "item" in r), (70000.0, False))
        r = self.json("fipe", {"codigo": "001234-5", "ano": 1999})
        self.assertEqual((r["aviso"], r["anos_do_codigo"], "valor_fipe" in r), ("O código não tem o ano 1999 na tabela.", [2018, 2020], False))
        self.erro("fipe", {}, "Mande o id de um bem com o código FIPE")
        self.erro("fipe", {"codigo": "001004-9", "ano": 2020}, "não está na Tabela FIPE")
        self.erro("fipe", {"id": self.carro()["id"]}, "não tem o código da Tabela FIPE")
        self.assertFalse(definitions.POR_NOME["fipe"]["grava"])
        self.assertEqual(self.json("ver_item", {"id": c["id"]})["fipe"], "001234-5 2020")

    def test_guardar_o_codigo_pelas_ferramentas(self):
        c = self.carro()
        self.chamar("editar_item", {"id": c["id"], "fipe": "001234-5 2020"})
        self.assertEqual((self.store.item(c["id"])["fipe"], self.store.item(c["id"])["fipeYear"]), ("001234-5", 2020))
        self.erro("editar_item", {"id": c["id"], "fipe": "abc"}, "o código e o ano do veículo")
        self.chamar("editar_item", {"id": c["id"], "fipe": ""})
        self.assertNotIn("fipe", self.store.item(c["id"]))
        casa = next(i for i in self.store.data["items"] if not (self.store.room(i["room"]) or {}).get("kind"))
        self.erro("editar_item", {"id": casa["id"], "fipe": "001234-5 2020"}, "fipe só vale num veículo")
        self.chamar("cadastrar_itens", {"comodo": "Bens", "itens": [{"nome": "Moto Exemplo", "valor": 9000, "categoria": "Veículos", "fipe": "001234-5 2018"}]})
        moto = next(i for i in self.store.data["items"] if i["name"] == "Moto Exemplo")
        self.assertEqual((moto["fipe"], moto["fipeYear"]), ("001234-5", 2018))
