"""Reposição: o que os outros apps da casa têm para comprar de novo. Os remédios do CronologIA vêm do share/cronologia/integracao.json; os
consumíveis do InventarIA, da rota dele com a chave do share/inventario/integracao.json. Cada app com a sua chave em Opções (config.repor),
desligada de início: desligada, nada é lido. Casa de teste inventada."""
import http.server
import json
import os
import re
import threading
import urllib.request

from support import Scenario


class InventariaFalso:
    """O InventarIA de mentira: a rota dos consumíveis com a chave; `resposta` troca o que ele devolve."""

    def __init__(self, key="chave-inv"):
        self.key, self.requests, self.response = key, [], None
        self.photos, self.photo_response = {}, None  # A miniatura de cada consumível (bytes inventados)
        owner = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                owner.requests.append((self.path, self.headers.get("Authorization"), self.headers.get("X-App")))
                photo = re.fullmatch(r"/api/integracao/consumiveis/([A-Za-z0-9_-]+)/foto", self.path)
                if photo:
                    st, body = owner.photo_response or ((200, owner.photos[photo.group(1)]) if photo.group(1) in owner.photos else (404, {"error": "Consumível sem foto."}))
                else:
                    st, body = owner.response or (200, {"versao": "1.81.0", "ligado": True, "consumiveis": [
                        {"id": "c1", "nome": "Pasta  de polir", "categoria": "Manutenção", "duracao_dias": 365, "duracao": "1 ano", "para_que_serve": "Processador"},
                        {"id": "c2", "nome": "Pilhas AA", "categoria": "", "duracao_dias": 180, "duracao": "6 meses", "para_que_serve": ""},
                        {"id": "c3", "nome": "  ", "categoria": "x"}, "torto"]})
                if self.headers.get("Authorization") != "Bearer " + owner.key:
                    st, body = 401, {"erro": "chave"}
                d = body if isinstance(body, bytes) else json.dumps(body).encode()
                self.send_response(st)
                self.send_header("Content-Type", "image/jpeg" if isinstance(body, bytes) else "application/json")
                self.send_header("Content-Length", str(len(d)))
                self.end_headers()
                self.wfile.write(d)

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def closes(self):
        self.srv.shutdown()
        self.srv.server_close()


class Restock(Scenario):
    def setUp(self):
        super().setUp()
        self.inv = InventariaFalso()
        self.home = self.S.SHARE_HOME

    def tearDown(self):
        self.inv.closes()
        super().tearDown()

    def writes(self, app, datum):
        os.makedirs(os.path.join(self.home, app), exist_ok=True)
        with open(os.path.join(self.home, app, "integracao.json"), "w", encoding="utf-8") as f:
            f.write(datum if isinstance(datum, str) else json.dumps(datum))

    def test_a_pasta_da_casa_e_a_de_cima_da_do_app(self):
        self.assertEqual(self.home, os.path.dirname(self.S.SHARE))
        self.assertEqual(os.path.basename(self.S.SHARE), "share")

    def test_sem_os_apps_na_casa(self):
        cfg = self.config(repor={"cronologia": True, "inventario": True})
        empty = {"tem": False, "ligado": True, "itens": [], "aviso": ""}
        self.assertEqual(self.S.restock_sources(cfg), {"cronologia": empty, "inventario": empty})
        self.writes("cronologia", "{torto")
        self.writes("inventario", "[1]")
        self.assertEqual(self.S.restock_sources(cfg), {"cronologia": empty, "inventario": empty}, "um arquivo que não dá para ler é como não ter")

    def test_desligado_de_inicio_nada_e_lido(self):
        self.writes("cronologia", {"remedios": [{"nome": "Vitamina D", "dose": "1 cápsula", "vezes": 1}]})
        self.writes("inventario", {"url": self.inv.url, "chave": self.inv.key})
        for restock in (None, {}, "sim", {"cronologia": "sim", "inventario": 1}):
            cfg = self.config(**({"repor": restock} if restock is not None else {}))
            f = self.S.restock_sources(cfg)
            self.assertEqual(f["cronologia"], {"tem": True, "ligado": False, "itens": [], "aviso": ""}, restock)
            self.assertEqual(f["inventario"], {"tem": True, "ligado": False, "itens": [], "aviso": ""}, restock)
        self.assertEqual(self.inv.requests, [], "sem a chave ligada, o InventarIA nem é chamado")

    def test_os_remedios_do_cronologia(self):
        cfg = self.config(repor={"cronologia": True})
        self.writes("cronologia", {"app": "CronologIA", "versao": "1.105.1", "placar": None})
        self.assertEqual(self.S.restock_sources(cfg)["cronologia"],
                         {"tem": True, "ligado": True, "itens": [], "aviso": "Atualize o CronologIA (1.106.0 ou mais novo)."})
        self.writes("cronologia", {"versao": "1.106.0", "remedios": [
            {"nome": "Vitamina  D", "dose": " 1 cápsula ", "vezes": 1}, {"nome": "vitamina d", "dose": "outra"}, {"nome": ""}, "torto",
            {"nome": "Antialérgico", "vezes": 2}]})
        f = self.S.restock_sources(cfg)
        self.assertEqual(f["cronologia"], {"tem": True, "ligado": True, "aviso": "", "itens": [
            {"nome": "Vitamina D", "detalhe": "1 cápsula"}, {"nome": "Antialérgico", "detalhe": ""}]})
        self.assertEqual(f["inventario"]["ligado"], False)

    def test_os_consumiveis_do_inventaria(self):
        cfg = self.config(repor={"inventario": True})
        self.writes("inventario", {"url": "http://127.0.0.1:9", "ip_url": self.inv.url + "/", "chave": self.inv.key})
        f = self.S.restock_sources(cfg)["inventario"]
        self.assertEqual(f, {"tem": True, "ligado": True, "aviso": "", "itens": [
            {"nome": "Pasta de polir", "detalhe": "Manutenção", "dias": 365, "id": "c1"}, {"nome": "Pilhas AA", "detalhe": "", "dias": 180, "id": "c2"}]},
            "1.46.3: com a duração estimada, quando há; 1.134.0: o id, sem o painel fora do Home Assistant")
        self.assertEqual(self.inv.requests, [("/api/integracao/consumiveis", "Bearer chave-inv", "EconomIA")], "o endereço que responde, com a chave")
        # Dura_ate válida vem junto (para o Roteiro › Acabando considerar os que acabaram no InventarIA)
        self.inv.response = (200, {"versao": "1.194.1", "ligado": True, "consumiveis": [
            {"id": "c1", "nome": "Pilhas AA", "categoria": "Casa", "duracao_dias": 180, "dura_ate": "2026-12-01"},
            {"id": "c2", "nome": "Detergente", "categoria": "Limpeza", "dura_ate": "invalida"}]})
        self.assertEqual(self.S.restock_sources(cfg)["inventario"]["itens"], [
            {"nome": "Pilhas AA", "detalhe": "Casa", "dias": 180, "dura_ate": "2026-12-01", "id": "c1"},
            {"nome": "Detergente", "detalhe": "Limpeza", "id": "c2"}])
        self.inv.response = None
        # O painel do InventarIA no Home Assistant, pelo nome do contêiner, para o toque abrir <painel>/i/<id>; o id torto fica de fora
        self.inv.response = (200, {"ligado": True, "consumiveis": [{"id": "c/1", "nome": "Vela"}]})
        self.writes("inventario", {"url": "http://a1b2c3d4-inventario:8099", "ip_url": self.inv.url, "chave": self.inv.key})
        self.assertEqual(self.S.restock_sources(cfg)["inventario"], {"tem": True, "ligado": True, "aviso": "", "itens": [{"nome": "Vela", "detalhe": ""}],
                                                                       "painel": "/app/a1b2c3d4_inventario"})
        self.inv.response = (200, {"ligado": True, "consumiveis": []})
        self.assertNotIn("painel", self.S.restock_sources(cfg)["inventario"], "sem itens, sem o painel")
        self.inv.response = None
        for url, dashboard in (("http://local-inventario:8099/", "/app/local_inventario"), ("http://a1b2-economia:8099", None), ("http://10.0.0.2:8099", None)):
            self.writes("inventario", {"url": url, "chave": "x"})
            self.assertEqual(self.S.painel_inventaria(), dashboard, url)

    def test_o_inventaria_de_antes_desligado_ou_fora(self):
        cfg = self.config(repor={"inventario": True})
        self.writes("inventario", {"url": self.inv.url, "chave": self.inv.key})
        le = lambda: self.S.restock_sources(cfg)["inventario"]
        self.inv.response = (404, {"error": "não encontrado"})
        self.assertEqual(le(), {"tem": True, "ligado": True, "itens": [], "aviso": "Atualize o InventarIA (1.81.0 ou mais novo)."})
        self.inv.response = (200, {"versao": "1.81.0", "ligado": False, "consumiveis": []})
        self.assertEqual(le()["aviso"], "Ligue Usar consumíveis no InventarIA.")
        for response in ((500, {"erro": "x"}), (200, b"<html>"), (200, {"consumiveis": "muitos"}), (200, [1])):
            self.inv.response = response
            self.assertEqual(le(), {"tem": True, "ligado": True, "itens": [], "aviso": "O InventarIA não respondeu."}, response)
        self.inv.response = None
        self.writes("inventario", {"url": self.inv.url, "chave": "outra"})
        self.assertEqual(le()["aviso"], "O InventarIA não respondeu.", "chave errada (401)")
        n = len(self.inv.requests)
        for crooked in ({"url": self.inv.url}, {"chave": "x"}, {"url": "ftp://x", "ip_url": "file:///etc/passwd", "chave": "x"}):
            self.writes("inventario", crooked)
            self.assertEqual(le()["aviso"], "O InventarIA não respondeu.", crooked)
        self.assertEqual(len(self.inv.requests), n, "sem chave ou sem um endereço http, nada é chamado")

    def test_a_rota_e_a_configuracao_guardada(self):
        S = self.S
        srv = S.ThreadingHTTPServer(("127.0.0.1", 0), S.Panel)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        try:
            base = f"http://127.0.0.1:{srv.server_address[1]}"
            self.writes("cronologia", {"remedios": [{"nome": "Vitamina D", "dose": "1 cápsula"}]})
            cfg = self.config(repor={"cronologia": True, "inventario": False},
                              reposicao=[{"id": "ab12cd", "nome": "Vitamina D", "cada": 2, "unidade": "mes", "desde": "2026-11-04", "origem": "cronologia"}])
            with urllib.request.urlopen(base + "/api/reposicao/fontes", timeout=10) as r:
                f = json.loads(r.read())
            self.assertEqual(f["cronologia"]["itens"], [{"nome": "Vitamina D", "detalhe": "1 cápsula"}])
            self.assertEqual(f["inventario"], {"tem": False, "ligado": False, "itens": [], "aviso": ""})
            # a página grava a configuração inteira: a Reposição e as chaves ficam como foram
            req = urllib.request.Request(base + "/api/config", data=json.dumps(cfg).encode(), method="PUT", headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=10) as r:
                new_item = json.loads(r.read())["config"]
            self.assertEqual((new_item["reposicao"], new_item["repor"]), (cfg["reposicao"], cfg["repor"]))
            self.assertEqual(S.load_config()["reposicao"][0]["desde"], "2026-11-04")
        finally:
            srv.shutdown()
            srv.server_close()
