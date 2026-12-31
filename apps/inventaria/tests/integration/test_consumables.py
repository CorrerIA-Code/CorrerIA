"""Pelo HTTP: Usar consumíveis e Usar itens da casa (Mais › Configurações › Opções). A área Consumíveis, um consumível nela, a leitura por IA
(simulada), o que os outros apps leem (nunca os consumíveis; sem os itens da casa, só os bens), o relatório em PDF e a regra de pelo menos um tipo
ligado."""
import json
import os
import unittest

from _boot import ServerCase, b64, helpers


class Consumables(ServerCase):
    server_kw = {"mock_ai": True}  # a IA simulada do app (a mesma da prévia)

    def key(self):
        return {"Authorization": f"Bearer {self.app.connection()['chave']}"}

    def tearDown(self):
        self.app.ok("PUT", "api/settings", {"itens": True, "bens": True})
        self.app.ok("PUT", "api/settings", {"consumiveis": False})

    def test_vem_desligado_e_a_tela_recebe_as_tres_chaves(self):
        s = self.app.data()["settings"]
        self.assertEqual((s["itens"], s["bens"], s["consumiveis"]), (True, True, False))
        self.assertEqual(self.app.post("api/rooms", {"kind": "consumiveis"})[0], 409)
        self.assertEqual(self.app.request("PUT", "api/settings", {"consumiveis": "sim"})[0], 400)

    def test_area_item_ia_e_fora_dos_outros_apps(self):
        self.app.ok("PUT", "api/settings", {"consumiveis": True})
        st, _, out = self.app.post("api/rooms", {"kind": "consumiveis"})
        self.assertEqual(st, 201)
        con = out["room"]
        self.assertEqual((con["id"], con["code"], con["kind"]), ("consumiveis", "CON", "consumiveis"))
        self.assertEqual(out["rooms"][-1]["id"], "consumiveis", "no fim, depois dos cômodos")
        self.assertEqual(self.app.ok("POST", "api/rooms", {"kind": "consumiveis"})["room"]["id"], "consumiveis", "de novo: a mesma área")

        photo = next(i["photos"][0] for i in self.app.data()["items"] if i.get("photos"))
        read_data = self.app.ok("POST", "api/ai/identify", {"file": photo, "mode": "single", "room": "consumiveis", "consumivel": True})["items"][0]
        self.assertEqual((read_data["name"], read_data["zone"], read_data["room"]), ("Pasta de polir", "", ""))
        self.assertIn("polir metais e panelas", read_data["details"], "o que é e para que serve")
        self.assertEqual((read_data["cat"], read_data["dur"], read_data["value"], read_data["qty"]), ("c-manutencao", 365, 0, "1"), "1.82.0: a categoria dos consumíveis e quanto dura")
        common = self.app.ok("POST", "api/ai/identify", {"file": photo, "mode": "single", "room": "sala"})["items"][0]
        self.assertNotEqual(common["name"], "Pasta de polir", "sem o aviso, a leitura de um item comum")

        it = self.app.ok("POST", "api/items", {"room": "consumiveis", "name": read_data["name"], "details": read_data["details"], "qty": "2", "value": 45,
                                                  "cat": read_data["cat"], "dur": read_data["dur"]})["item"]
        self.assertEqual((it["room"], it["qty"], it["value"], it["cat"], it["dur"]), ("consumiveis", "1", 0, "c-manutencao", 365), "1.82.0: sem quantidade e sem valor")
        # As categorias dos consumíveis, à parte: criar, e os dados da tela
        st, _, out = self.app.post("api/cats", {"name": "Piscina", "kind": "consumiveis"})
        self.assertEqual((st, out["cat"]), (201, {"id": "c-piscina", "name": "Piscina", "cor": "rosa"}))
        self.assertEqual(out["consCats"], self.app.data()["consCats"])
        self.assertNotIn("c-piscina", [c["id"] for c in self.app.data()["cats"]])
        self.assertEqual(self.app.ok("DELETE", "api/cats/c-piscina")["moved"], 0)

        with_ = self.app.get("api/integracao/comodos", headers=self.key())[2]["comodos"]
        self.assertNotIn("consumiveis", [c["id"] for c in with_], "o ResolvIA e a CronologIA não veem a área")
        its = self.app.get("api/integracao/itens", headers=self.key())[2]["itens"]
        self.assertNotIn(it["id"], [i["id"] for i in its], "o GerencIA não soma os consumíveis no patrimônio")
        self.assertEqual(len(its), len(self.app.data()["items"]) - 1, "todos os outros")

        # Os consumíveis à parte, para o EconomIA (a Reposição): o nome, a categoria, a quantidade e para que serve; sem valor
        st, _, out = self.app.get("api/integracao/consumiveis", headers=self.key())
        self.assertEqual((st, out["ligado"], [c["id"] for c in out["consumiveis"]]), (200, True, [it["id"]]))
        c = out["consumiveis"][0]
        self.assertEqual((c["nome"], c["categoria"], c["duracao_dias"], c["duracao"], c["para_que_serve"] != "", sorted(c)),
                         ("Pasta de polir", "Manutenção e reparos", 365, "1 ano", True, ["categoria", "dura_ate", "duracao", "duracao_dias", "id", "nome", "para_que_serve"]))
        self.assertRegex(c["dura_ate"], r"^\d{4}-\d{2}-\d{2}$", "1.83.0: até quando dura")
        self.assertEqual(self.app.get("api/integracao/consumiveis")[0], 401, "só com a chave")
        # O Comprei hoje do EconomIA: o Dura até volta a contar de hoje e a duração dita lá vale aqui
        self.assertEqual(self.app.post("api/integracao/consumiveis/comprado", {"nome": "Pasta de polir"})[0], 401, "só com a chave")
        self.app.ok("PUT", f"api/items/{it['id']}", {"dur": 365})
        st, _, r = self.app.post("api/integracao/consumiveis/comprado", {"nome": "  pasta  DE PÓLIR ", "dias": 90}, headers=self.key())
        self.assertEqual((st, r["id"], r["duracao_dias"], r["duracao"]), (200, it["id"], 90, "3 meses"))
        self.assertRegex(r["dura_ate"], r"^\d{4}-\d{2}-\d{2}$")
        written = next(i for i in self.app.data()["items"] if i["id"] == it["id"])
        self.assertEqual((written["dur"], written["updatedBy"]), (90, "EconomIA"))
        before = written["durAt"]
        import time
        time.sleep(1.1)
        st, _, r = self.app.post("api/integracao/consumiveis/comprado", {"nome": "Pasta de polir"}, headers=self.key())
        after = next(i for i in self.app.data()["items"] if i["id"] == it["id"])
        self.assertEqual((st, after["dur"]), (200, 90), "sem os dias, a mesma duração")
        self.assertNotEqual(after["durAt"], before, "comprado de novo: conta de hoje")
        self.assertEqual(self.app.post("api/integracao/consumiveis/comprado", {"nome": "Não existe"}, headers=self.key())[0], 404)
        self.assertEqual(self.app.post("api/integracao/consumiveis/comprado", {"nome": "Pasta de polir", "dias": 99999}, headers=self.key())[0], 400)
        self.assertEqual(self.app.post("api/integracao/consumiveis/comprado", {}, headers=self.key())[0], 404)
        self.assertEqual(self.app.post("api/integracao/consumiveis", {}, headers=self.key())[0], 404, "só leitura")

        st, _hd, pdf = self.app.request("GET", "api/relatorio.pdf")
        self.assertEqual((st, pdf[:5]), (200, b"%PDF-"))
        self.assertNotIn("Pasta de p".encode("latin-1"), pdf, "o relatório é do patrimônio: sem os consumíveis")
        self.assertIn("Pasta de polir", self.app.request("GET", "api/export.csv")[2].decode("utf-8-sig"), "a planilha tem tudo")

        self.app.ok("PUT", "api/settings", {"consumiveis": False})
        self.assertIn(it["id"], [i["id"] for i in self.app.data()["items"]], "desligado: continua guardado")
        self.assertEqual(self.app.get("api/integracao/consumiveis", headers=self.key())[2], {"versao": self.app.get("api/health")[2]["version"], "ligado": False, "consumiveis": [], "total": 0}, "desligado: nenhum para os outros apps")
        self.assertEqual(self.app.post("api/rooms", {"kind": "consumiveis"})[0], 409)

    def test_a_compra_desfeita_no_economia(self):
        """O EconomIA 1.153.0 desfaz a compra de hoje (o item reaberto na lista do Home Assistant): o Dura até volta."""
        self.app.ok("PUT", "api/settings", {"consumiveis": True})
        self.app.ok("POST", "api/rooms", {"kind": "consumiveis"})
        new_item = lambda **k: self.app.ok("POST", "api/items", {"room": "consumiveis", "dur": 30, "_restore": True, **k})["item"]["id"]  # noqa: E731
        it = lambda iid: next(i for i in self.app.data()["items"] if i["id"] == iid)  # noqa: E731
        asks = lambda action, body, **k: self.app.post(f"api/integracao/consumiveis/{action}", body, **k)  # noqa: E731
        a, b = new_item(name="Sabonete de lavanda", durAt="2026-01-10"), new_item(name="Sabonete liq 250ml", durAt="2026-01-10")
        self.addCleanup(lambda: [self.app.request("DELETE", f"api/items/{i}") for i in (a, b)])  # o servidor é da classe
        before = it(a)
        self.assertEqual(asks("desfazer", {"nome": "Sabonete de lavanda", "dura_ate": "2026-02-09"})[0], 401, "só com a chave")
        # conta de outro dia: nada muda
        st, _, r = asks("desfazer", {"nome": "Sabonete de lavanda", "dura_ate": "2026-02-01"}, headers=self.key())
        self.assertEqual((st, r["ok"], r["aviso"], it(a)), (200, False, "A duração não conta de hoje: ficou como estava.", before))
        # comprado hoje e desfeito: como antes, também com outra duração dita na compra (a de antes volta junto)
        for days in (None, 90):
            with self.subTest(dias=days):
                asks("comprado", {"nome": "Sabonete de lavanda", **({"dias": days} if days else {})}, headers=self.key())
                self.assertNotEqual(it(a)["durAt"], "2026-01-10")
                st, _, r = asks("desfazer", {"nome": " sabonete de LAVANDA ", "dura_ate": "2026-02-09"}, headers=self.key())
                self.assertEqual((st, r["ok"], r["dura_ate"], r["versao"]), (200, True, "2026-02-09", self.app.get("api/health")[2]["version"]))
                self.assertEqual((it(a)["durAt"], it(a)["dur"], it(a)["updatedBy"]), ("2026-01-10", 30, "EconomIA"))
        # pelo nome de quem foi juntado com ele
        self.app.ok("POST", "api/items/juntar", {"fica": a, "ids": [a, b]})
        asks("comprado", {"nome": "Sabonete LIQ 250ml"}, headers=self.key())
        self.assertEqual(asks("desfazer", {"nome": "Sabonete LIQ 250ml", "dura_ate": "2026-03-01"}, headers=self.key())[2]["dura_ate"], "2026-02-09",
                         "1.226.1: o que havia aqui, e não a data que o EconomIA leu antes")
        # A validade e o lote da embalagem antiga saem na compra e voltam no desfazer; os da nova, já lidos, ficam
        emb = lambda: tuple(it(a).get(k) for k in ("validade", "lote"))  # noqa: E731
        self.app.ok("PUT", f"api/items/{a}", {"validade": "2026-03-20", "lote": "L20"})
        self.app.ok("POST", "api/items/bulk", {"items": [{"id": a, "validade": "2026-03-20", "lote": "L20", "valAt": "2026-01-10T10:00:00"}]})
        for new_one in (None, "2028-01-31"):
            with self.subTest(nova=new_one):
                asks("comprado", {"nome": "Sabonete de lavanda"}, headers=self.key())
                self.assertEqual(emb(), (None, None))
                if new_one:
                    self.app.ok("PUT", f"api/items/{a}", {"validade": new_one})
                self.assertTrue(asks("desfazer", {"nome": "Sabonete de lavanda", "dura_ate": "2026-03-01"}, headers=self.key())[2]["ok"])
                self.assertEqual(emb(), (new_one, None) if new_one else ("2026-03-20", "L20"))
        # o que não dá
        for body, status, msg in (({"nome": "Sabonete de lavanda", "dura_ate": "01/03/2026"}, 400, "dura_ate é uma data, como 2026-12-25."), ({"nome": "Sabonete de lavanda"}, 400, "dura_ate é uma data, como 2026-12-25."),
                                   ({"nome": "Sabonete de lavanda", "dura_ate": "2026-02-30"}, 400, "dura_ate é uma data, como 2026-12-25."), ({"nome": "Não existe", "dura_ate": "2026-03-01"}, 404, "Consumível não encontrado.")):
            with self.subTest(corpo=body):
                st, _, r = asks("desfazer", body, headers=self.key())
                self.assertEqual((st, r["error"]), (status, msg))
        # sem a duração não há o que contar
        self.app.ok("PUT", f"api/items/{a}", {"dur": 0})
        self.assertFalse(asks("desfazer", {"nome": "Sabonete de lavanda", "dura_ate": "2026-03-01"}, headers=self.key())[2]["ok"])
        self.app.ok("PUT", "api/settings", {"consumiveis": False})
        self.assertEqual(asks("desfazer", {"nome": "Sabonete de lavanda", "dura_ate": "2026-03-01"}, headers=self.key())[0], 404, "desligado")

    def test_a_foto_do_consumivel_para_o_economia(self):
        """A lista diz `foto: true` e a rota dá a miniatura da capa, com a chave, só dos consumíveis. Fotos da casa de teste (ilustradas); nomes
        inventados."""
        self.app.ok("PUT", "api/settings", {"consumiveis": True})
        self.app.ok("POST", "api/rooms", {"kind": "consumiveis"})
        mini, full_screen = helpers.jpeg(), helpers.fixture_photo("sala-1.jpg")
        self.assertNotEqual(mini, full_screen)
        photo = self.app.ok("POST", "api/photos", {"full": b64(full_screen), "thumb": b64(mini)})["file"]
        with_ = self.app.ok("POST", "api/items", {"room": "consumiveis", "name": "Sabão Coral", "photos": [photo]})["item"]
        without = self.app.ok("POST", "api/items", {"room": "consumiveis", "name": "Ração Rex"})["item"]
        self.addCleanup(lambda: [self.app.ok("DELETE", f"api/items/{i['id']}") for i in (with_, without)])  # o servidor é da classe
        item_list = {c["nome"]: c for c in self.app.get("api/integracao/consumiveis", headers=self.key())[2]["consumiveis"]}
        self.assertEqual((item_list["Sabão Coral"].get("foto"), "foto" in item_list["Ração Rex"]), (True, False), "o foto: true só com foto")
        url = lambda it: f"api/integracao/consumiveis/{it['id']}/foto"
        st, hd, body = self.app.get(url(with_), headers=self.key())
        self.assertEqual((st, hd["Content-Type"], body), (200, "image/jpeg", mini), "a miniatura, não a foto cheia")
        self.assertEqual(self.app.get(url(with_))[0], 401, "só com a chave")
        self.assertEqual(self.app.post(url(with_), {}, headers=self.key())[0], 404, "só leitura")
        self.assertEqual(self.app.get(url(without), headers=self.key())[0], 404, "sem foto")
        common = next(i for i in self.app.data()["items"] if i.get("photos") and i.get("room") != "consumiveis")
        self.assertEqual(self.app.get(url(common), headers=self.key())[0], 404, "um item da casa não sai por aqui")
        # sem a miniatura no disco, a foto; uma foto que não é JPEG não vai
        os.remove(self.app.path("data", "thumbs", photo))
        self.assertEqual(self.app.get(url(with_), headers=self.key())[2], full_screen)
        helpers.write_file(self.app.path("data", "photos", "imagem.png"), b"\x89PNG" + b"0" * 200)
        self.app.ok("PUT", f"api/items/{with_['id']}", {"photos": ["imagem.png"]})
        self.assertEqual(self.app.get(url(with_), headers=self.key())[0], 404)
        self.app.ok("PUT", f"api/items/{with_['id']}", {"photos": [photo]})
        self.app.ok("PUT", "api/settings", {"consumiveis": False})
        self.assertEqual(self.app.get(url(with_), headers=self.key())[0], 404, "desligado: nada para os outros apps")

    def test_o_amar_e_o_odiar_do_escolher_a_marca_do_economia(self):
        """POST /api/integracao/gostos, com a chave. Marcas inventadas."""
        self.app.ok("PUT", "api/settings", {"consumiveis": True})
        self.app.ok("POST", "api/rooms", {"kind": "consumiveis"})
        url, milk = "api/integracao/gostos", "Leite Integral Vaca Feliz 1 L"
        self.assertEqual(self.app.post(url, {"nome": milk, "gosto": "amei"})[0], 401, "só com a chave")
        st, _, out = self.app.post(url, {"nome": milk, "gosto": "amei"}, headers=self.key())
        self.assertEqual((st, out["gosto"], out["antes"], out["mudou"]), (200, "amei", {"gosto": ""}, True))
        self.addCleanup(lambda: self.app.post(url, {"nome": milk, "gosto": ""}, headers=self.key()))  # o servidor é da classe
        self.assertFalse(self.app.post(url, {"nome": milk, "gosto": "amei"}, headers=self.key())[2]["mudou"], "de novo: nada muda")
        self.assertEqual([(a["nome"], a["by"]) for a in self.app.data()["amados"]], [(milk, "EconomIA")], "a tela vê, pelo EconomIA")
        read_data = self.app.get("api/integracao/consumiveis", headers=self.key())[2]
        self.assertEqual(read_data["amados"], [{"tipo": "produto", "nome": milk}])
        st, _, out = self.app.post(url, {"nome": milk, "gosto": "odiei"}, headers=self.key())
        self.assertEqual((st, out["antes"]["gosto"]), (200, "amei"))
        read_data = self.app.get("api/integracao/consumiveis", headers=self.key())[2]
        self.assertEqual((read_data["amados"], read_data["odiados"][-1]), ([], {"tipo": "produto", "nome": milk}))
        # o nome vai inteiro: o consumível de nome comprido ia cortado com 120 letras, e a compra anotada no EconomIA não o achava aqui
        long = "Ração seca Bom Bicho para gatos adultos castrados sabor salmão com arroz integral, vegetais selecionados e fibras, pacote econômico de 10,1 kg"
        it = self.app.ok("POST", "api/items", {"room": "consumiveis", "name": long, "gosto": {"v": "amei"}, "dur": 30})["item"]
        self.addCleanup(lambda: self.app.request("DELETE", f"api/items/{it['id']}"))
        read_data = self.app.get("api/integracao/consumiveis", headers=self.key())[2]
        self.assertIn(long, [c["nome"] for c in read_data["consumiveis"]])
        st, _, out = self.app.post(url, {"nome": milk, "gosto": "talvez"}, headers=self.key())
        self.assertEqual(st, 400)
        self.assertIn("gosto vale", out["error"])
        self.app.ok("PUT", "api/settings", {"consumiveis": False})
        self.assertEqual(self.app.post(url, {"nome": milk, "gosto": ""}, headers=self.key())[0], 409, "desligado: nada muda")
        self.app.ok("PUT", "api/settings", {"consumiveis": True})

    def test_o_lapis_dos_gostos(self):
        """PUT /api/amados/<id> e /api/odiados/<id>: o mesmo registro, com o nome certo no arquivo da integração. Marcas inventadas."""
        self.app.ok("PUT", "api/settings", {"consumiveis": True})
        self.app.post("api/rooms", {"kind": "consumiveis"})
        a = self.app.ok("POST", "api/amados", {"tipo": "produto", "nome": "Leite Vaca Feliz", "by": "EconomIA"})["amado"]
        self.addCleanup(lambda: self.app.delete(f"api/odiados/{a['id']}"))  # o servidor é da classe
        out = self.app.ok("PUT", f"api/amados/{a['id']}", {"nome": "Leite Vaca Feliz 1 L", "porque": "cremoso"})
        self.assertEqual(out["amado"], {**a, "nome": "Leite Vaca Feliz 1 L", "por": "cremoso"})
        self.assertEqual(self.app.data()["amados"], [out["amado"]], "nada duplica")
        read_data = self.app.get("api/integracao/consumiveis", headers=self.key())[2]
        self.assertEqual(read_data["amados"], [{"tipo": "produto", "nome": "Leite Vaca Feliz 1 L", "porque": "cremoso"}])
        was_done = self.app.ok("PUT", f"api/amados/{a['id']}", {"lista": "odiados"})["odiado"]
        self.assertEqual(was_done, out["amado"], "o id, o quando e o quem não mudam")
        read_data = self.app.get("api/integracao/consumiveis", headers=self.key())[2]
        self.assertEqual((read_data["amados"], read_data["odiados"][-1]["nome"]), ([], "Leite Vaca Feliz 1 L"))
        st, _, error = self.app.put(f"api/amados/{a['id']}", {"nome": "X"})
        self.assertEqual((st, error["error"]), (404, "Esta marca ou produto não está mais nos amados."))
        other = self.app.ok("POST", "api/odiados", {"tipo": "produto", "nome": "Areia Mimi"})["odiado"]
        self.addCleanup(lambda: self.app.delete(f"api/odiados/{other['id']}"))
        st, _, error = self.app.put(f"api/odiados/{other['id']}", {"nome": "leite vaca feliz 1 l"})
        self.assertEqual((st, error["error"]), (409, "Leite Vaca Feliz 1 L já está nos odiados."), "com o nome do que já está lá")
        self.assertEqual(self.app.put(f"api/odiados/{other['id']}", {"nome": ""})[0], 400)

    def test_substituir_pela_mensagem_ou_pela_foto(self):
        """O Substituir lê o produto novo (a IA simulada), sem gravar nada, e o Substituir leva o que ela leu."""
        self.app.ok("PUT", "api/settings", {"consumiveis": True})
        self.app.post("api/rooms", {"kind": "consumiveis"})
        stale = self.app.ok("POST", "api/items", {"room": "consumiveis", "name": "Pasta de polir comum", "dur": 180})["item"]
        read_data = self.app.ok("POST", "api/ai/consumivel", {"texto": "Comprei a pasta prateada de 4 g", "antigo": stale["id"]})["item"]
        self.assertEqual((read_data["name"], read_data["cat"], read_data["dur"]), ("Pasta de polir metais 100 g", "c-manutencao", 365))
        self.assertEqual(self.app.post("api/ai/consumivel", {})[0], 400)
        out = self.app.ok("POST", f"api/items/{stale['id']}/substitute", {"name": read_data["name"], "details": read_data["details"], "cat": read_data["cat"],
                                                                         "dur": read_data["dur"], "source": "ia"})
        self.assertEqual((out["novo"]["name"], out["novo"]["source"], out["novo"]["dur"]), ("Pasta de polir metais 100 g", "ia", 365))
        self.assertTrue(out["antigo"]["archived"])
        self.app.ok("PUT", "api/settings", {"consumiveis": False})
        self.assertEqual(self.app.post("api/ai/consumivel", {"texto": "x"})[0], 409, "desligados")

    def test_sem_os_itens_da_casa(self):
        self.app.ok("POST", "api/rooms", {"kind": "bens"})
        well = self.app.ok("POST", "api/items", {"room": "bens", "name": "Moto 150", "cat": "veiculos", "value": "9.000"})["item"]
        n0, outside0 = len(self.app.data()["items"]), len(self.app.get("api/integracao/itens", headers=self.key())[2]["itens"])
        self.assertIs(self.app.ok("PUT", "api/settings", {"itens": False})["itens"], False)
        with_ = self.app.get("api/integracao/comodos", headers=self.key())[2]["comodos"]
        self.assertEqual([c["id"] for c in with_], ["bens"], "os outros apps ficam só com os Bens")
        its = self.app.get("api/integracao/itens", headers=self.key())[2]["itens"]
        self.assertEqual([i["id"] for i in its], [well["id"]])
        self.assertEqual(len(self.app.data()["items"]), n0, "os itens da casa continuam guardados")
        st, _, _out = self.app.post("api/rooms", {"name": "Garagem"})
        self.assertEqual(st, 409)
        st, _, pdf = self.app.request("GET", "api/relatorio.pdf")
        self.assertEqual((st, pdf[:5]), (200, b"%PDF-"), "o relatório sai só com os bens")
        self.app.ok("PUT", "api/settings", {"itens": True})
        self.assertEqual(len(self.app.get("api/integracao/itens", headers=self.key())[2]["itens"]), outside0, "ligado de novo: volta")

    def test_pelo_menos_um_fica_ligado(self):
        self.app.ok("PUT", "api/settings", {"itens": False})
        st, _, out = self.app.request("PUT", "api/settings", {"bens": False})
        self.assertEqual(st, 409)
        self.assertIn("Pelo menos um fica ligado", json.dumps(out, ensure_ascii=False))
        self.assertIs(self.app.data()["settings"]["bens"], True, "nada mudou")
        self.assertEqual(self.app.request("PUT", "api/settings", {"itens": False, "bens": False, "consumiveis": False})[0], 409)
        self.app.ok("PUT", "api/settings", {"bens": False, "consumiveis": True})  # trocar um pelo outro vale
        s = self.app.data()["settings"]
        self.assertEqual((s["itens"], s["bens"], s["consumiveis"]), (False, False, True))


if __name__ == "__main__":
    unittest.main()
