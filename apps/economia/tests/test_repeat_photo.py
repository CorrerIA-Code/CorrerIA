"""A foto do consumível do InventarIA na linha da Reposição. O InventarIA de mentira (o do test_restocking) diz `foto: true` e dá a miniatura (bytes
inventados que começam como um JPEG); o EconomIA guarda em /data/fotos-rep por um dia e manda pela rota dele. Nomes inventados."""
import json
import os
import time

from test_api_routes import RouteList
from test_restocking import InventariaFalso

JPG = b"\xff\xd8\xff\xe0" + b"miniatura inventada " * 20


class RestockPhoto(RouteList):
    def setUp(self):
        super().setUp()
        self.inv = InventariaFalso()
        self.inv.photos = {"c1": JPG}
        folder = os.path.join(self.S.SHARE_HOME, "inventario")
        os.makedirs(folder, exist_ok=True)
        self.integration = os.path.join(folder, "integracao.json")
        with open(self.integration, "w", encoding="utf-8") as f:
            json.dump({"url": "http://127.0.0.1:9", "ip_url": self.inv.url, "chave": self.inv.key}, f)
        self.config(repor={"inventario": True})

    def tearDown(self):
        self.inv.closes()
        super().tearDown()

    def requested_photos(self):
        return [p for p in self.inv.requests if p[0].endswith("/foto")]

    def ages(self, file, hour_list=25):
        os.utime(file, (time.time() - hour_list * 3600,) * 2)

    def test_o_foto_da_lista(self):
        self.inv.response = (200, {"versao": "1.179.2", "ligado": True, "consumiveis": [
            {"id": "c1", "nome": "Sabão Coral", "categoria": "Limpeza", "foto": True},
            {"id": "c2", "nome": "Ração Rex", "categoria": "", "foto": False},
            {"id": "c/3", "nome": "Café Sol 500 g", "categoria": "", "foto": True},
            {"id": "c4", "nome": "Pilhas AA", "foto": "sim"}]})
        self.assertEqual(self.S.restock_sources()["inventario"]["itens"], [
            {"nome": "Sabão Coral", "detalhe": "Limpeza", "foto": "c1", "id": "c1"}, {"nome": "Ração Rex", "detalhe": "", "id": "c2"},
            {"nome": "Café Sol 500 g", "detalhe": ""}, {"nome": "Pilhas AA", "detalhe": "", "id": "c4"}],
            "o id de lá na foto, só com foto: true e um id limpo; 1.134.0: o id limpo também sozinho, para abrir a ficha")

    def test_a_miniatura_guardada_por_um_dia(self):
        S = self.S
        self.assertEqual(S.foto_inventaria("c1"), JPG)
        file = os.path.join(self.folder, "fotos-rep", "c1.jpg")
        self.assertTrue(os.path.isfile(file))
        self.assertEqual(self.requested_photos(), [("/api/integracao/consumiveis/c1/foto", "Bearer chave-inv", "EconomIA")], "pelo endereço que responde, com a chave")
        self.assertEqual(S.foto_inventaria("c1"), JPG)
        self.assertEqual(len(self.requested_photos()), 1, "guardada: não pede de novo")
        # velha: pede de novo; com o InventarIA sem responder, a velha
        self.ages(file)
        self.inv.photos = {"c1": JPG + b"nova"}
        self.assertEqual(S.foto_inventaria("c1"), JPG + b"nova")
        self.ages(file)
        self.inv.photo_response = (500, {"error": "Não consegui fazer isso. Tente de novo."})
        self.assertEqual(S.foto_inventaria("c1"), JPG + b"nova", "sem resposta, a guardada")
        # o que não é JPEG ou é grande demais não fica
        for bad in (b"<html>nada</html>", b"\xff\xd8" + b"0" * S.RESTOCK_PHOTO_MAX):
            self.inv.photo_response = (200, bad)
            self.assertIsNone(S.foto_inventaria("c2"))
            self.assertFalse(os.path.exists(os.path.join(self.folder, "fotos-rep", "c2.jpg")))
        # a foto saiu no InventarIA (404): a guardada sai
        self.inv.photo_response, self.inv.photos = None, {}
        self.ages(file)
        self.assertIsNone(S.foto_inventaria("c1"))
        self.assertFalse(os.path.exists(file))
        # um id torto nem pergunta
        n = len(self.requested_photos())
        for crooked in ("", None, "../c1", "c 1", "x" * 65):
            self.assertIsNone(S.foto_inventaria(crooked), crooked)
        self.assertEqual(len(self.requested_photos()), n)

    def test_as_velhas_de_quem_saiu_e_sem_o_inventaria(self):
        S = self.S
        os.makedirs(os.path.join(self.folder, "fotos-rep"))
        stale, new_one = (os.path.join(self.folder, "fotos-rep", n) for n in ("c9.jpg", "c8.jpg"))
        for file in (stale, new_one):
            with open(file, "wb") as f:
                f.write(JPG)
        self.ages(stale, 31 * 24)
        self.assertEqual(S.foto_inventaria("c1"), JPG)
        self.assertEqual((os.path.exists(stale), os.path.exists(new_one)), (False, True), "um mês sem ser pedida: sai")
        # sem o InventarIA na casa (ou sem a chave): nada
        os.remove(self.integration)
        self.assertIsNone(S.foto_inventaria("c2"))

    def test_a_rota_da_pagina(self):
        st, d = self.asks("GET", "/api/reposicao/foto?id=c1")
        self.assertEqual((st, self.hdr["Content-Type"], d), (200, "image/jpeg", JPG))
        self.assertIn("max-age=3600", self.hdr["Cache-Control"])
        self.assertEqual(self.asks("GET", "/api/reposicao/foto?id=c2"), (404, {"erro": "Sem foto."}))
        self.assertEqual(self.asks("GET", "/api/reposicao/foto")[0], 404)
        self.config(repor={"inventario": False})
        self.assertEqual(self.asks("GET", "/api/reposicao/foto?id=c1")[0], 404, "a chave desligada: nada (nem a guardada)")
