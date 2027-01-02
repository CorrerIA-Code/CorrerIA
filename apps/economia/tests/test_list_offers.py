"""O cartão Ofertas: as ordens do Ordenar por e o Só o que está na lista. Quais ofertas são um item da lista quem diz é o servidor (offers_on_list,
a regra do Buscar item, a mesma do sensor e do economia_promocoes), na rota /api/ofertas/da-lista; o economia_ofertas do CorrerIA tem as mesmas
ordens e o mesmo filtro. Dados inventados."""
import json
import threading
import unittest
import unittest.mock
import urllib.error
import urllib.request

from support import Scenario, category


def offer(oid, product, price, normal=None, network="merc-solaris", **more):
    return dict({"id": oid, "rede": network, "produto": product, "preco_oferta": price, "preco_normal": normal, "tipo": "promo", "tags": []}, **more)


OFFERS = [offer("cafe", "Café Serra Azul Torrado e Moído 500 g", 15.0, 20.0),
           offer("leite", "Leite UHT Integral Vale Verde 1 L", 4.5, 5.0),
           offer("arroz1", "Arroz Branco Doce Lar 1 kg", 6.0, 12.0),
           offer("arroz5", "Arroz Branco Doce Lar 5 kg", 24.0, 30.0),
           offer("vinho", "Vinho Tinto Serra Alta 750 ml", 30.0, 60.0, tags=["bebidas"]),
           offer("clube", "Azeite Doce Lar 500 ml", 20.0, 50.0, tipo="clube"),
           offer("sem", "Detergente Lume Neutro 500 ml", 2.0)]


class OfList(Scenario):
    def setUp(self):
        super().setUp()
        self.config(lista=[{"produto": "Café"}, {"produto": "Leite integral"}, {"produto": "Arroz 5 kg"}, {"produto": "Pasta de polir"}])
        self.offers({"gerado_em": "2026-12-25T08:00:00", "categorias": [category("mercados", [("merc-solaris", "Mercado Solaris", 0.5)], OFFERS)]})

    def in_list(self, names):
        return self.S.offers_on_list(self.S.load_config(), self.S.read_json(self.S.OFFERS), names)

    def test_a_regra_e_a_do_sensor(self):
        S = self.S
        names = S.list_names(S.load_config())
        r = self.in_list(names)
        self.assertEqual(r, {"cafe": ["Café"], "leite": ["Leite integral"], "arroz5": ["Arroz 5 kg"]}, "o arroz de 1 kg é outro tamanho")
        found, _ = S.list_offers(S.load_config(), S.read_json(S.OFFERS))
        self.assertEqual({a["produto"] for a in found}, {o["produto"] for o in OFFERS if o["id"] in r})
        self.assertEqual(self.in_list(["Café", "Café  ", "", "Café Serra Azul"]), {"cafe": ["Café", "Café Serra Azul"]}, "dois itens numa oferta; o repetido conta uma vez")
        self.assertEqual(self.in_list([]), {})
        long = "Café Serra Azul torrado e moído " * 5
        self.assertEqual(self.in_list([long.strip()]), {"cafe": [long.strip()]}, "o nome inteiro: cortado com 120 letras, a página não o achava")
        # sem o id, a loja e o produto, como na página
        self.assertEqual(S.offer_id({"rede": "merc-solaris", "produto": "Café"}), "merc-solaris|Café")

    def test_a_mesma_lista_nao_conta_de_novo(self):
        S = self.S
        with unittest.mock.patch.object(S, "offers_for_item", wraps=S.offers_for_item) as account:
            self.in_list(["Café", "Leite integral"])
            n = account.call_count
            self.assertEqual(n, 2)
            self.in_list(["Café", "Leite integral"])
            self.assertEqual(account.call_count, n, "nada mudou")
            self.assertEqual(self.in_list(["Café"]), {"cafe": ["Café"]})
            self.assertEqual(self.in_list(["Vinho tinto", "Café"]), {"vinho": ["Vinho tinto"], "cafe": ["Café"]})
            self.assertEqual(account.call_count, n + 1, "só o item novo")
            self.config(ocultas=["cafe"], lista=[{"produto": "Café"}])
            self.assertEqual(self.in_list(["Café"]), {}, "a escondida sai")

    def test_o_sensor_e_a_ferramenta_usam_a_conta_da_tela(self):
        S = self.S
        from integrations import sensors
        cfg, of = S.load_config(), S.read_json(S.OFFERS)
        with unittest.mock.patch.object(S, "offers_for_item", wraps=S.offers_for_item) as account:
            self.in_list(S.list_names(cfg))
            n = account.call_count
            before = S.list_offers(cfg, of)
            for _ in range(3):
                sensors.list_states(cfg, of)
            self.assertEqual(account.call_count, n, "o relógio passa a cada minuto, e nada mudou")
            self.assertEqual(S.list_offers(cfg, of), before)
            with unittest.mock.patch.object(S.dates, "today_br", return_value="2999-01-01"):
                S.list_offers(cfg, of)
            self.assertEqual(account.call_count, n, "nenhuma oferta venceu na virada do dia")
            of["categorias"][0]["ofertas"][0]["produto"] = "Chá Serra Azul 20 sachês"
            self.assertEqual({a["item"] for a in S.list_offers(cfg, of)[0]}, {"Leite integral", "Arroz 5 kg"}, "as ofertas mudaram")
            self.assertGreater(account.call_count, n)

    def test_a_rota(self):
        S = self.S
        srv = S.ThreadingHTTPServer(("127.0.0.1", 0), S.Panel)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

        def asks(body):
            req = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}/api/ofertas/da-lista", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=20) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read())
        self.assertEqual(asks({"itens": ["Vinho tinto", 3, None]}), (200, {"da_lista": {"vinho": ["Vinho tinto"]}, "da_casa": {}}), "os itens da página, também o que não foi salvo")
        self.assertEqual(asks({"itens": "x"}), (200, {"da_lista": {}, "da_casa": {}}))
        self.assertEqual(asks({}), (200, {"da_lista": {}, "da_casa": {}}))
        self.assertEqual(asks([1])[0], 400)

    def test_o_correria_ordena_e_filtra_como_a_tela(self):
        S = self.S
        uses = lambda **a: S.use_tool("ofertas", a, "CorrerIA")  # noqa: E731
        names = lambda t: [next(o["id"] for o in OFFERS if o["produto"] in li) for li in t.split("\n")[1:]]  # noqa: E731
        t = uses()
        self.assertIn("as de maior desconto primeiro", t)
        self.assertEqual(names(t), ["clube", "arroz1", "vinho", "cafe", "arroz5", "leite", "sem"])
        t = uses(ordem="preco")
        self.assertIn("as de menor preço primeiro", t)
        self.assertEqual(names(t), ["sem", "leite", "arroz1", "cafe", "clube", "arroz5", "vinho"])
        self.config(lista=S.load_config()["lista"], historico=[{"produto": "Vinho Tinto Serra Alta", "compras": ["2026-10-01"]}])
        self.assertEqual(names(uses(ordem="para_voce")), ["cafe", "arroz5", "leite", "vinho", "arroz1", "sem", "clube"],
                         "as da lista, a do que a casa costuma levar, o desconto; a do clube de que a casa não é, no fim")
        self.config(lista=S.load_config()["lista"], clubes=["merc-solaris"])
        self.assertEqual(names(uses(ordem="para_voce"))[3], "clube", "da casa, o clube vale o desconto dele")
        t = uses(so_da_lista=True)
        self.assertTrue(t.startswith("Ofertas da lista (3 de 3, as de maior desconto primeiro"), t)
        self.assertEqual(names(t), ["cafe", "arroz5", "leite"])
        self.assertEqual(names(uses(so_da_lista=True, ordem="preco")), ["leite", "cafe", "arroz5"])
        self.assertEqual(uses(so_da_lista=True, categoria="farmacias"), "Nenhuma oferta de um item da lista com esse filtro nas lojas acompanhadas.")
        self.config(lista=[{"produto": "Pasta de polir"}])
        self.assertEqual(uses(so_da_lista=True), "Nenhuma oferta de um item da lista nas lojas acompanhadas.")
        with self.assertRaisesRegex(S.ToolError, "ordem vale: desconto, preco, para_voce"):
            uses(ordem="nome")
        with self.assertRaisesRegex(S.ToolError, "so_da_lista"):
            uses(so_da_lista="talvez")


if __name__ == "__main__":
    unittest.main()
