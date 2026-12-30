"""Só quem administra o Home Assistant importa, restaura e apaga tudo. O servidor confere antes de olhar o que veio; exportar, criar backup, limpar a
lista e gravar continuam para todos. A casa inventada: a Ana administra, o Beto não. A tela está no e2e/ec_who_is_admin.py."""
import base64
import glob
import http.client
import json
import os
from unittest import mock

import test_api_routes as route_list

HOME = [{"id": "u-ana", "is_owner": True, "group_ids": ["system-admin"]}, {"id": "u-beto", "is_owner": False, "group_ids": ["system-users"]}]
SO = "Só quem administra "


class AdminsOnly(route_list.RouteList):
    def setUp(self):
        super().setUp()
        self.ha.users = HOME

    def how(self, who, method, full_path, body=None):
        return self.asks(method, full_path, body, hdr={"X-Remote-User-Id": who})

    def home(self):
        cfg = self.S.load_config()
        return [i["produto"] for i in cfg.get("lista") or []], int(cfg.get("rev") or 0), sorted(glob.glob(os.path.join(self.S.VERSIONS, "*")))

    def test_so_quem_administra_importa_restaura_e_apaga(self):
        S = self.S
        cfg = S.load_config()
        self.assertEqual(self.how("u-beto", "PUT", "/api/config", dict(cfg, lista=cfg["lista"] + [{"produto": "Arroz de Exemplo"}]))[0], 200, "gravar é de todos")
        st, d = self.how("u-beto", "POST", "/api/backup")
        self.assertEqual(st, 200, "criar o backup é de todos")
        backup = d["backups"][0]["nome"]
        st, spreadsheet = self.how("u-beto", "GET", "/api/exportar/lista.xlsx")
        self.assertEqual((st, spreadsheet[:2]), (200, b"PK"), "e exportar também")
        st, d = self.how("u-beto", "POST", "/api/versoes/guardar", {"motivo": "limpar"})
        self.assertEqual(st, 200, "e a cópia de antes de limpar a lista")
        version = d["nome"]
        self.assertEqual([c for c in self.ha.ws_commands if c["type"] == "config/auth/list"], [], "sem perguntar nada ao Home Assistant")
        cfg = S.load_config()
        S.write_config(dict(cfg, lista=[{"produto": "Depois"}], rev=int(cfg.get("rev") or 0) + 1))
        before, xlsx = self.home(), base64.b64encode(spreadsheet).decode()
        requests = (("POST", "/api/importar/planilha", {"xlsx": xlsx}, "importa dados."), ("POST", "/api/importar/planilha", {"xlsx": "isto não é base64!"}, "importa dados."),
                   ("POST", "/api/importar/planilha", {"xlsx": "A" * (5 << 20)}, "importa dados."), ("POST", "/api/versoes/guardar", {"motivo": "importar"}, "importa dados."),
                   ("PUT", "/api/config", dict(S.load_config(), lista=[], importar=True), "importa dados."), ("POST", "/api/versoes/restaurar", {"nome": version}, "restaura uma cópia."),
                   ("POST", "/api/versoes/restaurar", {}, "restaura uma cópia."), ("POST", "/api/backup/restaurar", {"nome": backup}, "restaura uma cópia."),
                   ("POST", "/api/zerar", None, "apaga tudo."), ("POST", "/api/zerar", {}, "apaga tudo."))
        for who in ("u-beto", "u-que-saiu"):
            for method, full_path, body, end in requests:
                with self.subTest(quem=who, caminho=full_path, corpo=str(body)[:40]):
                    self.assertEqual((self.how(who, method, full_path, body), self.home()), ((403, {"erro": SO + end, "codigo": "so_adm"}), before))
        # sem a resposta do Home Assistant, ninguém apaga na dúvida
        dont_know = {"erro": "Não consegui conferir quem administra. Espere um pouco e tente de novo.", "codigo": "so_adm"}
        self.ha.ws_accept = False
        for method, full_path, body, _ in requests:
            self.assertEqual(self.how("u-ana", method, full_path, body), (503, dont_know), full_path)
        self.ha.ws_accept, self.ha.users = True, None  # ele responde que não conhece o pedido
        self.assertEqual(self.how("u-ana", "POST", "/api/zerar"), (503, dont_know))
        self.assertEqual(self.home(), before)
        self.ha.users = HOME
        names = ["Leite integral", "Café Pilão 500 g", "Arroz de Exemplo"]
        self.assertEqual([i["produto"] for i in self.how("u-ana", "POST", "/api/importar/planilha", {"xlsx": xlsx})[1]["lista"]], names)
        self.assertTrue(self.how("u-ana", "POST", "/api/versoes/guardar", {"motivo": "importar"})[1]["nome"])
        self.assertEqual((self.how("u-ana", "POST", "/api/versoes/restaurar", {"nome": version})[0], self.home()[0]), (200, names))
        self.assertEqual((self.how("u-ana", "POST", "/api/zerar")[0], self.home()[0]), (200, []))
        self.assertEqual((self.how("u-ana", "POST", "/api/backup/restaurar", {"nome": backup})[0], self.home()[0]), (200, names))

    def test_so_quem_administra_mexe_nas_chaves(self):
        """Gravar, trocar, apagar e conectar uma chave da casa. Testar a guardada e as opções continuam de todos."""
        S = self.S
        stored_list = {"shopee": {"app_id": "18300000001", "secret": "senha-inventada"}, "aliexpress": {"app_key": "500001", "secret": "segredo-inventado"},
                     "serpapi": {"key": "serp-inventada", "amazon": True, "shopping": True, "ml": True}, "google": {"key": "google-inventada"}, "brave": {"key": "brave-inventada"},
                     "ml": {"app_id": "123456", "secret": "ml-inventada", "url_retorno": "https://www.exemplo.com"}, "instagram": {"token": "insta-inventada"}}
        S.write_secrets(stored_list)
        S.write_json(S.MAP_STORES, {"lojas": ["Mercado de Exemplo"]})
        new_list = {"shopee": {"app_id": "999", "secret": "x"}, "aliexpress": {"app_key": "999", "secret": "x"}, "serpapi": {"key": "x"}, "google": {"key": "x"}, "brave": {"key": "x"},
                 "ml": {"app_id": "999", "secret": "x", "url_retorno": "https://outro.exemplo.com"}, "instagram": {"token": "x"}}
        route, direction = "/api/integracoes", S.load_config().get("sentido")
        requests = [("PUT", route, {s: v}) for s in new_list for v in (new_list[s], None, {})]
        requests += [("PUT", route, {"serpapi": {"key": "x", "amazon": False}}), ("PUT", route, {"serpapi": {"amazon": False}, "brave": None}),
                    ("PUT", route, {"sentido": "desligado", "google": {"key": "x"}}), ("POST", route + "/ml/conectar", {"codigo": "TG-abc123"}), ("POST", route + "/ml/conectar", {})]
        for who in ("u-beto", "u-que-saiu"):
            for method, full_path, body in requests:
                with self.subTest(quem=who, caminho=full_path, corpo=body):
                    self.assertEqual(self.how(who, method, full_path, body), (403, {"erro": SO + "muda as chaves e as contas da casa.", "codigo": "so_adm"}))
                    self.assertEqual(S.secret_keys(), stored_list)
        self.ha.ws_accept = False  # sem a resposta do Home Assistant, ninguém mexe na dúvida
        for method, full_path, body in requests:
            self.assertEqual(self.how("u-ana", method, full_path, body),
                             (503, {"erro": "Não consegui conferir quem administra. Espere um pouco e tente de novo.", "codigo": "so_adm"}), body)
        self.assertEqual((S.secret_keys(), S.load_config().get("sentido"), os.path.exists(S.MAP_STORES)), (stored_list, direction, True), "nada mudou, nem o que veio junto")
        # as opções e o teste da chave guardada, sem perguntar nada ao Home Assistant
        self.assertEqual(self.how("u-beto", "PUT", route, {"serpapi": {"amazon": False, "shopping": True, "ml": False}})[0], 200)
        self.assertEqual(S.secret_keys()["serpapi"], {"key": "serp-inventada", "amazon": False, "shopping": True, "ml": False})
        self.assertEqual((self.how("u-beto", "PUT", route, {"sentido": "desligado"})[0], S.load_config()["sentido"]), (200, "desligado"))
        with mock.patch.object(S, "testar_brave", lambda: {"ok": True, "msg": "A chave funciona."}):
            self.assertEqual(self.how("u-beto", "POST", route + "/testar", {"servico": "brave"}), (200, {"ok": True, "msg": "A chave funciona."}))
        self.ha.ws_accept = True
        self.assertEqual(self.how("u-ana", "PUT", route, {"brave": {"key": "brave-da-ana"}, "google": None})[0], 200)
        self.assertEqual((S.secret_keys()["brave"], "google" in S.secret_keys()), ({"key": "brave-da-ana"}, False))
        with mock.patch.object(S, "ml_connect") as turns_on, mock.patch.object(S, "testar_ml", lambda: {"ok": True, "msg": "Conectado."}):
            self.assertEqual(self.how("u-ana", "POST", route + "/ml/conectar", {"codigo": "TG-abc123"}), (200, {"ok": True, "msg": "Conectado."}))
        turns_on.assert_called_once_with("TG-abc123")

    def test_sem_ninguem_identificado(self):
        """Sem a pessoa no pedido, só no computador de quem programa (o OFERTAS_ALLOW_ALL dos testes)."""
        with mock.patch.object(self.S, "ALLOW_ALL", False):
            self.assertEqual(self.asks("POST", "/api/zerar"), (403, {"erro": SO + "apaga tudo.", "codigo": "so_adm"}))
        self.assertEqual(len(self.home()[0]), 2)
        self.assertEqual((self.asks("POST", "/api/zerar")[0], self.home()[0]), (200, []))

    def test_o_tamanho_do_pedido_que_nao_e_numero(self):
        """A recusa não depende do que veio: com um Content-Length quebrado, a pessoa recebe a mesma frase."""
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(c.close)
        c.putrequest("POST", "/api/importar/planilha")
        c.putheader("Content-Length", "muito")
        c.putheader("X-Remote-User-Id", "u-beto")
        c.endheaders()
        r = c.getresponse()
        self.assertEqual((r.status, json.loads(r.read())["erro"]), (403, SO + "importa dados."))
