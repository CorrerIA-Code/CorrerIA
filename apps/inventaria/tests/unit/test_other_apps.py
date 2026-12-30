"""Ligação com os outros apps da família (ResolvIA e GerencIA): chave, arquivo em share/inventario e autorização."""
import json
import os
import stat
import unittest

from _boot import UnitBase, server as S


class Asks:
    def __init__(self):
        self.data = None

    def send_json(self, data, code=200):
        self.data = data


class Parts(UnitBase):
    """A casa grande vai inteira para os outros apps, em partes: a resposta diz o total, e o ?de= traz o resto."""

    def ask(self, route, src=None):
        h = Asks()
        route(h, {} if src is None else {"de": [str(src)]})
        return h.data

    def test_cinco_mil_itens(self):
        room = next(r for r in self.store.data["rooms"] if not r.get("kind"))
        self.store.data["items"] = [{"id": f"i{k}", "name": f"Livro {k}", "room": room["id"], "value": 10} for k in range(5000)]
        first = self.ask(S.r_integration_items)
        self.assertEqual((len(first["itens"]), first["total"]), (2000, 5000), "o app de antes recebe o que recebia")
        rest = [x["id"] for src in (2000, 4000) for x in self.ask(S.r_integration_items, src)["itens"]]
        self.assertEqual(sorted([x["id"] for x in first["itens"]] + rest), sorted(f"i{k}" for k in range(5000)))
        self.assertEqual((self.ask(S.r_integration_items, 5000)["itens"], len(self.ask(S.r_integration_items, "x")["itens"])), ([], 2000))

    def test_mil_e_duzentos_consumiveis(self):
        self.store.settings.update(consumiveis=True)
        room = self.store.create_room({"kind": "consumiveis"})
        self.store.data["items"] = [{"id": f"c{k}", "name": f"Produto {k:04d}", "room": room["id"], "gosto": {"v": "amei"}} for k in range(1200)]
        first = self.ask(S.r_integration_consumables)
        self.assertEqual((len(first["consumiveis"]), first["total"], len(first["gostos"])), (500, 1200, 1200))
        self.assertEqual(self.ask(S.r_integration_consumables, 1000)["consumiveis"][-1]["nome"], "Produto 1199")


class Connection(UnitBase):
    def test_chave_criada_uma_vez_e_guardada(self):
        c = S.Connection()
        k = c.key()
        self.assertGreaterEqual(len(k), 32)
        self.assertEqual(c.key(), k)
        self.assertEqual(S.Connection().key(), k, "outra instância (o app reiniciado) lê a mesma chave")
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(stat.S_IMODE(os.stat(c.key_file).st_mode), 0o600)

    def test_chave_curta_e_trocada(self):
        with open(os.path.join(S.DATA_DIR, "integracao.key"), "w") as f:
            f.write("curta")
        self.assertGreaterEqual(len(S.Connection().key()), 32)

    def test_arquivo_para_os_outros_apps(self):
        c = S.Connection()
        c.publish()
        with open(c.share_file, encoding="utf-8") as f:
            info = json.load(f)
        self.assertEqual((info["app"], info["nome"], info["versao"], info["chave"]), ("inventario", "InventarIA", S.VERSION, c.key()))
        self.assertEqual(list(info)[:2], ["app", "nome"], "o começo igual ao dos outros apps da família")
        self.assertRegex(info["gravado_em"], r"[+-]\d\d:\d\d$", "a hora com o fuso")
        self.assertTrue(info["url"].startswith("http://") and info["url"].endswith(f":{S.PORT}"))
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(stat.S_IMODE(os.stat(c.share_file).st_mode), 0o600, "só o dono lê a chave")
        self.assertFalse(os.path.exists(c.share_file + ".tmp"))

    def test_endereco_configurado(self):
        os.environ["INV_URL_INTERNA"] = "http://inventaria.local:8099/"
        try:
            self.assertEqual(S.Connection().own_address(), ("http://inventaria.local:8099", None))
        finally:
            del os.environ["INV_URL_INTERNA"]

    def test_autorizacao(self):
        c = S.Connection()
        k = c.key()
        self.assertTrue(c.authorized({"Authorization": f"Bearer {k}", "X-App": "ResolvIA"}))
        self.assertEqual(c.last["app"], "ResolvIA")
        for bad in ({}, {"Authorization": k}, {"Authorization": "Bearer errada"}, {"Authorization": f"Basic {k}"}, {"Authorization": f"Bearer {k}x"}):
            with self.subTest(ruim=bad):
                self.assertFalse(c.authorized(bad))

    def test_sem_pasta_share_nao_quebra(self):
        c = S.Connection()
        c.share_file = os.path.join(__file__, "integracao.json")  # embaixo de um arquivo: nenhum sistema cria
        c.publish()


if __name__ == "__main__":
    unittest.main()
