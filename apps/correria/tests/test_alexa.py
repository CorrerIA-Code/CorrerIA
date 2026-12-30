"""A Alexa (alexa.py) com uma Amazon de mentira: a conta, as caixas, as listas e os códigos são inventados e nada sai do computador.
Todo código de mentira tem a palavra SEGREDO, para achar um vazamento."""
import datetime
import hashlib
import http.server
import json
import os
import shutil
import stat
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
import unittest.mock as mock

from data import tables
from integrations import alexa as A

NOW = datetime.datetime(2026, 12, 28, 10, 0).timestamp()  # uma segunda-feira, 10:00
END = "https://www.amazon.com/ap/maplanding?openid.mode=id_res&openid.oa2.authorization_code=SEGREDO-codigo&openid.ns=x"
MP3 = "https://casa.exemplo.com/som/a1b2.mp3"
LIVING_ROOM, KITCHEN, BEDROOM, EVERY = "SERIE-SALA", "SERIE-COZINHA", "SERIE-QUARTO", "SERIE-GRUPO"


def box(series, name, family="ECHO", online=True, model="MODELO1", **more):
    return {"serialNumber": series, "accountName": name, "deviceFamily": family, "deviceType": model, "online": online,
            "capabilities": ["AUDIO_PLAYER", "MICROPHONE"], **more}


class Amazon:
    """A Amazon de mentira. pedidos: [(método, endereço, cabeçalhos, corpo)]; forca: {pedaço do endereço: [respostas no lugar da certa]}."""

    def __init__(self):
        self.requests, self.force, self.n, self.cookie_n, self.lock = [], {}, 0, 0, threading.Lock()
        self.site, self.csrf, self.revoked, self.challenge, self.valid_items, self.cookies = "amazon.com.br", "SEGREDO-csrf", False, "", set(), set()
        self.speakers = [box(LIVING_ROOM, "Alexa da Sala", model="MODELO2"), box(KITCHEN, "Alexa da Cozinha", "KNIGHT"),
                       box(BEDROOM, "Alexa do Quarto", online=False), box(EVERY, "Casa toda", "WHA", clusterMembers=[LIVING_ROOM, KITCHEN, "SUMIDA"]),
                       box("CELULAR", "Celular da Ana", "VOX", model="A2TF17PFR55MTB"), {**box("LUZ", "Lâmpada", "OUTRA"), "capabilities": []}, None]
        self.all_lists = {"L/1": [{"itemId": "i 1", "itemName": "Leite", "itemStatus": "ACTIVE", "version": 3}],
                       "L2": [{"itemId": f"t{n}", "itemName": f"Tarefa {n}", "itemStatus": "COMPLETE" if n == 1 else "ACTIVE", "version": n} for n in range(1, 4)]}
        self.notices = []

    # ---------- as respostas
    def __call__(self, req, maximum):
        hdr, url = {k.lower(): v for k, v in req.header_items()}, req.full_url
        body = req.data.decode() if req.data else None
        with self.lock:
            self.requests.append((req.get_method(), url, hdr, body))
            for chunk, queue in self.force.items():
                if chunk in url and queue:
                    r = queue.pop(0)
                    if isinstance(r, Exception):
                        raise r
                    if r is not None:
                        return r if len(r) == 3 else (r[0], [], r[1])
            st, extra, data = self.answer(req.get_method(), urllib.parse.urlsplit(url), hdr, body)
        return st, extra, data if isinstance(data, bytes) else json.dumps(data).encode()

    def new_access(self):
        self.n += 1
        self.valid_items.add(f"SEGREDO-acesso{self.n}")
        return f"SEGREDO-acesso{self.n}"

    def new_cookies(self, domain):
        self.cookie_n += 1
        value = f"SEGREDO-cookie{self.cookie_n}"
        self.cookies.add(value)
        return [{"Name": "session-token", "Value": f'"{value}"', "Path": "/"}, {"Name": "mau", "Value": "a\r\nb"}]

    def answer(self, method, u, hdr, body):
        if u.netloc == "api.amazon.com":
            return self.of_account(u.path, hdr, body)
        if u.path == "/api/welcome":
            return 200, [], {"alexaHostName": f"alexa.{self.site}"}
        if u.path == "/v1/alerts/alarms":
            return (200, [], {}) if hdr.get("authorization") in self.valid_items else (401, [], {})
        if not any(f"session-token={c}" in hdr.get("cookie", "") for c in self.cookies):
            return 302, [("Location", "https://www.amazon.com/ap/signin?x=SEGREDO")], b""
        if u.netloc == f"www.{self.site}":
            return self.of_lists(method, u, body) if hdr.get("x-amz-access-token") in self.valid_items else (401, [], {})
        csrf = [("Set-Cookie", "outro=1"), ("set-cookie", f'csrf="{self.csrf}"; Path=/')] if u.path == "/spa/index.html" else []
        if method != "GET" and (hdr.get("csrf") != self.csrf or f"csrf={self.csrf}" not in hdr["cookie"]):
            return 403, [], b""
        if u.path == "/api/behaviors/preview":
            return 200, [], b""
        if u.path.startswith("/api/notifications/"):
            self.notices = [a for a in self.notices if a and a["id"] != urllib.parse.unquote(u.path.rsplit("/", 1)[1])]
            return 200, [], {"Message": None}
        return {"/api/users/me": (200, [], {"id": "CLIENTE1", "fullName": "Ana Inventada"}),
                "/api/devices-v2/device": (200, [], {"devices": self.speakers}),
                "/api/endpoints": (200, [], {"alexaApiUrl": "https://na-api-alexa.amazon.com"}),
                "/api/notifications": (200, [], {"notifications": self.notices}),
                "/spa/index.html": (200, csrf, b"<html>"), "/api/language": (404, [], b"")}[u.path]

    def of_account(self, full_path, hdr, body):
        if full_path == "/auth/register":
            d = json.loads(body)["auth_data"]
            checks = A._b64(hashlib.sha256(d["code_verifier"].encode()).digest())
            if d["authorization_code"] != "SEGREDO-codigo" or checks != self.challenge:
                return 400, [], {"response": {"error": {"code": "InvalidValue", "message": "SEGREDO-codigo"}}}
            return 200, [], {"response": {"success": {
                "tokens": {"bearer": {"access_token": self.new_access(), "refresh_token": "SEGREDO-refresh", "expires_in": "3600"},
                           "mac_dms": {"device_private_key": "SEGREDO-chave", "adp_token": "SEGREDO-adp"},
                           "website_cookies": self.new_cookies(".amazon.com")},
                "extensions": {"customer_info": {"given_name": "Ana", "home_region": "NA"}}}}}
        if full_path == "/auth/deregister":
            return (200 if hdr["authorization"].removeprefix("Bearer ") in self.valid_items else 401), [], {}
        d = dict(urllib.parse.parse_qsl(body))
        if self.revoked or d["source_token"] != "SEGREDO-refresh":
            return 400, [], {"error": "invalid_token", "error_description": "SEGREDO-refresh"}
        if d["requested_token_type"] == "access_token":
            return 200, [], {"access_token": self.new_access(), "expires_in": 3600}
        domain = d["domain"].removeprefix("www")
        return 200, [], {"response": {"tokens": {"cookies": {domain: self.new_cookies(domain)}}}}

    def of_lists(self, method, u, body):
        parts = [urllib.parse.unquote(p) for p in u.path.removeprefix("/alexashoppinglists/api/v2/lists").strip("/").split("/")]
        d, q = json.loads(body) if body else {}, dict(urllib.parse.parse_qsl(u.query))
        if parts == ["fetch"]:
            return 200, [], {"listInfoList": [{"listId": "L/1", "listType": "SHOP", "aggregatedAttributes": {"totalActiveItemsCount": "1"}},
                                              {"listId": "L2", "listType": "TODO", "listName": "Afazeres"}, {"listId": "L3", "listType": "CUSTOM", "listName": "Churrasco"},
                                              {"listId": "L4", "listType": "CUSTOM", "listStatus": "ARCHIVED"}, {"sem": "id"}]}
        items = self.all_lists.get(parts[0])
        if items is None:
            return 404, [], {}
        if parts[1:] == ["items", "fetch"]:
            src = int(d.get("nextToken") or 0)
            return 200, [], {"itemInfoList": items[src:src + 2], **({"nextToken": str(src + 2)} if src + 2 < len(items) else {})}
        if parts[1:] == ["items"]:
            new_item = {"itemId": f"n{len(items)}", "itemName": d["items"][0]["itemName"], "itemStatus": "ACTIVE", "version": 1}
            items.append(new_item)
            return 200, [], {"itemInfoList": [new_item]}
        item = next((i for i in items if i["itemId"] == parts[2]), None)
        if not item or q["version"] != str(item["version"]):
            return (409 if item else 404), [], {}
        if method == "DELETE":
            items.remove(item)
            return 200, [], b""
        for m in d["itemAttributesToUpdate"]:
            item[m["type"]] = m["value"]
        item["version"] += 1
        return 200, [], {"itemInfoList": [item]}

    # ---------- o que foi pedido
    def src(self, chunk, method=None):
        return [p for p in self.requests if chunk in p[1] and method in (None, p[0])]


class Base(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        self.file, self.time, self.rows, self.amazon = os.path.join(self.folder, "alexa.json"), [NOW], [], Amazon()
        self.a = self.new_one()

    def new_one(self):
        return A.Alexa(self.file, lambda *x: self.rows.append(" ".join(map(str, x))), self.amazon, lambda: self.time[0])

    def open_input(self, country="br"):
        url = self.a.inbound_address(country)
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        self.amazon.challenge = q["openid.oa2.code_challenge"]
        return url, q

    def enter(self):
        self.open_input()
        e = self.a.enter(END)
        self.amazon.requests.clear()
        return e

    def error(self, text, f, *a, class_name=A.AlexaError):
        with self.assertRaises(A.AlexaError) as c:
            f(*a)
        self.assertEqual(str(c.exception), text)
        self.assertIs(type(c.exception), class_name)
        self.assertIsNone(c.exception.__cause__)
        return c.exception

    def kept(self):
        with open(self.file, encoding="utf-8") as f:
            return json.load(f)

    def voiced(self):
        d = json.loads(self.amazon.src("/api/behaviors/preview")[-1][3])
        self.assertEqual((d["behaviorId"], d["status"]), ("PREVIEW", "ENABLED"))
        return json.loads(d["sequenceJson"])["startNode"]["nodesToExecute"]


class Input(Base):
    def test_endereco(self):
        url, q = self.open_input()
        self.assertTrue(url.startswith("https://www.amazon.com/ap/signin?"))
        self.assertEqual((q["openid.return_to"], q["language"], q["openid.oa2.code_challenge_method"], q["openid.oa2.response_type"]),
                         ("https://www.amazon.com/ap/maplanding", "pt_BR", "S256", "code"))
        self.assertTrue(bytes.fromhex(q["openid.oa2.client_id"].removeprefix("device:")).decode().endswith("#A2IVLV5VM2W81"))
        self.assertNotIn(self.kept()["pedido"]["verificador"], url)
        self.assertEqual(self.a.inbound_address("br"), url)          # tocar de novo não estraga a página já aberta
        self.assertNotEqual(self.a.inbound_address("us"), url)
        self.assertEqual(self.amazon.requests, [])
        self.assertTrue(self.a.state()["entrando"])
        self.error(A.COUNTRY_TXT, self.a.inbound_address, "xx")

    def test_the_versions_of_the_table(self):
        new = {**tables.amazon(), "aparelho": "A1EXEMPLO1234", "versao": "9.8.7.0", "ios": "30.1", "mapa": "8.0.0", "chrome": "170.0.0.0"}
        with mock.patch.object(tables, "amazon", lambda: new):
            _, q = self.open_input()
            self.a.enter(END)
            self.assertTrue(bytes.fromhex(q["openid.oa2.client_id"].removeprefix("device:")).decode().endswith("#A1EXEMPLO1234"))
            self.assertIn("Chrome/170.0.0.0 ", self.a._headers("site", "www.amazon.com.br")["User-Agent"])
        sent = json.loads(self.amazon.src("/auth/register")[0][3])["registration_data"]
        self.assertEqual((sent["app_version"], sent["device_type"], sent["os_version"]), ("9.8.7.0", "A1EXEMPLO1234", "30.1"))

    def test_entrar(self):
        self.assertEqual(self.a.state(), {"ligada": False, "conta": "", "pais": "", "site": "", "entrando": False, "erro": ""})
        self.open_input()
        e = self.new_after_restart().enter("  " + END[:60] + "\n" + END[60:] + " ")  # quebrado em linhas
        self.assertEqual(e, {"ligada": True, "conta": "Ana", "pais": "br", "site": "amazon.com.br", "entrando": False, "erro": ""})
        d = json.loads(self.amazon.src("/auth/register")[0][3])
        self.assertEqual((d["registration_data"]["device_type"], d["auth_data"]["client_domain"]), ("A2IVLV5VM2W81", "DeviceLegacy"))
        self.assertNotIn("password", json.dumps(self.amazon.requests).lower())
        g = self.kept()
        self.assertEqual((g["refresh"], g["cliente"], "pedido" in g), ("SEGREDO-refresh", "CLIENTE1", False))
        self.assertNotIn("SEGREDO-chave", json.dumps(g))                 # o que o app não usa não é guardado
        self.assertNotIn("SEGREDO-adp", json.dumps(g))
        self.assertEqual(os.listdir(self.folder), ["alexa.json"])         # sem temporário esquecido
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(os.stat(self.file).st_mode), 0o600)

    def new_after_restart(self):
        self.a = self.new_one()
        return self.a

    def test_endereco_colado_errado(self):
        self.open_input()
        for bad in ("", None, "oi", "https://www.amazon.com/ap/signin?x=1", END.replace("https", "http"), END.replace("www.amazon.com", "www.amazon.com.mau.com"),
                     END.replace("www.amazon.com", "mau.com"), "https://www.amazon.com/ap/maplanding?openid.mode=cancel", "https://[x/ap/maplanding"):
            self.error(A.PASTE_IT, self.a.enter, bad)
        self.assertEqual(self.amazon.requests, [])

    def test_sem_pedido_e_vencido(self):
        self.error(A.EXPIRED, self.a.enter, END)
        self.open_input()
        self.time[0] += A.REQUEST_VALID + 1
        self.error(A.EXPIRED, self.a.enter, END)
        self.assertFalse(self.a.state()["entrando"])

    def test_amazon_recusa_o_codigo(self):
        self.open_input()
        self.amazon.challenge = "outro"
        self.error(A.DID_NOT_ENTER, self.a.enter, END)
        self.assertEqual((self.a.state()["ligada"], self.a.state()["erro"]), (False, A.DID_NOT_ENTER))
        self.error(A.EXPIRED, self.a.enter, END)                         # o código vale uma vez: recomeça

    def test_amazon_fora_na_entrada_nao_perde_o_pedido(self):
        self.open_input()
        self.amazon.force["/auth/register"] = [urllib.error.URLError("SECRET"), (503, b"")]
        self.error(A.NO_ANSWER, self.a.enter, END)
        self.error(A.NO_ANSWER, self.a.enter, END)
        self.assertTrue(self.a.enter(END)["ligada"])

    def test_resposta_diferente_na_entrada(self):
        self.open_input()
        self.amazon.force["/auth/register"] = [(200, b'{"response": {"success": {"tokens": []}}}')]
        self.error(A.NOT_UNDERSTOOD, self.a.enter, END)
        self.assertFalse(self.a.state()["ligada"])

    def test_o_que_falta_da_conta_vem_no_primeiro_uso(self):
        self.open_input()
        self.amazon.force["/api/users/me"] = [(500, b"")]
        e = self.a.enter(END)
        self.assertEqual((e["ligada"], e["erro"]), (True, A.NO_ANSWER))
        self.a.speak("oi", [LIVING_ROOM])
        self.assertEqual((self.kept()["cliente"], self.a.state()["erro"]), ("CLIENTE1", ""))

    def test_reentrar_guarda_o_mesmo_aparelho(self):
        self.enter()
        series = self.kept()["serie"]
        self.assertEqual(self.a.state()["ligada"], True)
        self.open_input()
        self.assertTrue(self.a.state()["ligada"])                       # começar de novo não derruba a de antes
        self.a.enter(END)
        self.assertEqual(self.kept()["serie"], series)

    def test_sair(self):
        self.enter()
        self.assertEqual(self.a.leave(), {"na_amazon": True})
        self.assertNotIn("all", self.amazon.src("/auth/deregister")[0][3])  # só este aparelho, nunca todos
        self.assertFalse(os.path.exists(self.file))
        self.assertFalse(self.a.state()["ligada"])
        self.error(A.DISABLED_ONE, self.a.all_lists, class_name=A.NeedsSignIn)
        self.assertEqual(self.a.leave(), {"na_amazon": False})

    def test_sair_sem_internet_apaga_mesmo_assim(self):
        self.enter()
        self.amazon.force["/auth/deregister"] = [OSError()]
        self.assertEqual(self.a.leave(), {"na_amazon": False})
        self.assertFalse(os.path.exists(self.file))

    def test_arquivo_estragado(self):
        for bad in ("{", "[]", '{"refresh": "x"}'):
            with open(self.file, "w", encoding="utf-8") as f:
                f.write(bad)
            self.assertFalse(self.new_one().state()["ligada"])

    def test_sem_disco(self):
        self.open_input()
        with mock.patch.object(A.os, "replace", side_effect=OSError(28, "cheio")):
            self.error(A.DID_NOT_STORE, self.a.enter, END)
        self.assertEqual([x for x in os.listdir(self.folder) if x.endswith(".tmp")], [])


class Codes(Base):
    def test_acesso_vencido_renova_antes(self):
        self.enter()
        self.time[0] += 3590
        self.a.all_lists()
        self.a.all_lists()
        self.assertEqual(len(self.amazon.src("/auth/token")), 1)
        self.assertEqual(self.amazon.src("lists/fetch")[0][2]["x-amz-access-token"], "SEGREDO-acesso2")
        self.assertEqual(self.kept()["acesso"], "SEGREDO-acesso2")

    def test_401_renova_e_tenta_uma_vez(self):
        self.enter()
        self.amazon.valid_items.clear()
        self.assertEqual(len(self.a.all_lists()), 3)
        self.assertEqual(len(self.amazon.src("lists/fetch")), 2)
        self.amazon.requests.clear()
        self.amazon.force["lists/fetch"] = [(401, b""), (401, b""), (401, b"")]
        self.error(A.REFUSED, self.a.all_lists)
        self.assertEqual(len(self.amazon.src("lists/fetch")), 2)          # uma vez só
        self.assertEqual(len(self.amazon.src("/auth/token")), 2)          # o acesso e os cookies, sem renovar de novo no fim
        self.assertTrue(self.a.state()["ligada"])

    def test_cookies_que_cairam(self):
        """Sem a entrada o site responde com um redirecionamento para a página de entrar: o pedido não vai atrás dele."""
        self.enter()
        self.amazon.cookies.clear()
        self.assertEqual(len(self.a.devices()), 4)
        self.assertEqual(self.amazon.src("/ap/signin"), [])
        self.assertNotIn("mau", self.kept()["cookies"][".amazon.com.br"])  # um valor que quebraria o cabeçalho fica fora

    def test_csrf_trocado(self):
        self.enter()
        self.a.speak("oi", [LIVING_ROOM])
        self.amazon.csrf = "SEGREDO-csrf2"
        self.a.speak("oi", [LIVING_ROOM])
        self.assertEqual([p[2]["csrf"] for p in self.amazon.src("/preview")], ["SEGREDO-csrf", "SEGREDO-csrf", "SEGREDO-csrf2"])

    def test_cookies_velhos(self):
        self.enter()
        self.time[0] += A.COOKIES_VALID + 1
        self.amazon.force["/auth/token"] = [(503, b"")] * 2
        self.amazon.force["/exchangetoken"] = [(503, b"")]
        self.assertEqual(len(self.a.devices()), 4)                     # a renovação falhou, os de antes ainda servem
        self.amazon.requests.clear()
        self.a.devices()
        self.assertEqual(len(self.amazon.requests), 1)                    # e não insiste a cada pedido
        self.time[0] += 3601
        self.a.devices()
        self.assertEqual(len(self.amazon.src("/auth/token")), 1)

    def test_segunda_rota_dos_cookies(self):
        self.enter()
        self.amazon.cookies.clear()
        self.amazon.force["/auth/token"] = [(400, b"nao")]
        bom = {"response": {"tokens": {"cookies": {".amazon.com.br": self.amazon.new_cookies("")}}}}
        self.amazon.force["/exchangetoken"] = [(200, json.dumps(bom).encode())]
        self.assertEqual(len(self.a.devices()), 4)
        self.assertEqual(self.amazon.src("/exchangetoken")[0][1], "https://www.amazon.com.br/ap/exchangetoken/cookies")

    def test_duas_juntas_renovam_uma_vez(self):
        self.enter()
        self.amazon.valid_items.clear()
        gate, exits = threading.Barrier(2, timeout=5), []
        for_real = self.amazon.__call__

        def together(req, maximum):
            r = for_real(req, maximum)
            if r[0] == 401:
                gate.wait()                                            # as duas recebem o 401 antes de qualquer uma renovar
            return r
        self.a.open_ = together
        threads = [threading.Thread(target=lambda: exits.append(len(self.a.all_lists()))) for _ in range(2)]
        [f.start() for f in threads]
        [f.join(10) for f in threads]
        self.assertEqual(exits, [3, 3])
        self.assertEqual(len([p for p in self.amazon.src("/auth/token") if "access_token" in p[3]]), 1)

    def test_entrada_encerrada(self):
        self.enter()
        self.amazon.revoked = True
        self.amazon.valid_items.clear()
        self.error(A.ENTER_AGAIN, self.a.all_lists, class_name=A.NeedsSignIn)
        e = self.new_one().state()                                         # continua assim depois de reiniciar
        self.assertEqual((e["ligada"], e["conta"], e["erro"]), (False, "Ana", A.ENTER_AGAIN))
        self.amazon.requests.clear()
        self.error(A.ENTER_AGAIN, self.a.speak, "oi", class_name=A.NeedsSignIn)
        self.assertEqual(self.amazon.requests, [])
        self.amazon.revoked = False
        self.assertTrue(self.enter()["ligada"])

    def test_entrada_encerrada_vista_pelos_cookies(self):
        self.enter()
        self.amazon.revoked = True
        self.amazon.cookies.clear()
        self.amazon.force["/exchangetoken"] = [(400, b"{}")]
        self.error(A.ENTER_AGAIN, self.a.devices, class_name=A.NeedsSignIn)

    def test_falha_passageira_nao_encerra(self):
        self.enter()
        self.time[0] += 3601
        for r in ((500, b""), (400, b'{"error": "outra"}'), (429, b""), OSError("SECRET")):
            self.amazon.force["/auth/token"] = [r]
            self.error(A.NO_ANSWER, self.a.all_lists)
            self.assertTrue(self.a.state()["ligada"])

    def test_respostas_ruins(self):
        self.enter()
        calls = ((self.a.devices, "/api/devices-v2"), (self.a.all_lists, "lists/fetch"), (self.a.notices, "/api/notifications"),
                    (lambda: self.a.items("L2"), "items/fetch"))
        for f, where in calls:
            for r, text in (((200, b"<html>"), A.NOT_UNDERSTOOD), ((200, b'{"devices": 1, "listInfoList": {}, "notifications": null, "itemInfoList": 5}'), A.NOT_UNDERSTOOD),
                             ((200, b"[]"), A.NOT_UNDERSTOOD), ((500, b""), A.NO_ANSWER), ((429, b""), A.MANY), ((400, b"ThrottlingException"), A.MANY),
                             ((418, b""), A.DID_NOT_DO), (TimeoutError("SECRET"), A.NO_ANSWER)):
                self.amazon.force = {where: [r]}
                self.error(text, f)
                self.assertEqual(self.a.state()["erro"], text)
        self.amazon.force = {}
        self.a.all_lists()
        self.assertEqual(self.a.state()["erro"], "")

    def test_so_a_amazon_recebe_os_codigos(self):
        self.enter()
        for url in ("https://mau.com/x", "http://www.amazon.com/x", "https://amazon.com.mau.com/", "https://mauamazon.com/"):
            self.error(A.NOT_UNDERSTOOD, self.a._do_send, "GET", url, None, {})
        self.assertEqual(self.amazon.requests, [])
        self.amazon.force["/api/endpoints"] = [(200, b'{"alexaApiUrl": "https://mau.com"}')]
        self.a.create_alarm(LIVING_ROOM, "2026-12-29T07:00")
        self.assertTrue(self.amazon.src("/v1/alerts/alarms")[0][1].startswith("https://na-api-alexa.amazon.com/"))

    def test_nenhum_codigo_vaza(self):
        """Nem no registro, nem nos erros, nem no estado, nem no que volta para a tela, com tudo dando certo e com tudo dando errado."""
        seen = []

        def tries_to(f, *a):
            try:
                seen.append(repr(f(*a)))
            except A.AlexaError as e:
                seen.append(repr(e) + repr(e.args) + repr(e.__cause__))
            seen.append(repr(self.a.state()))
        self.amazon.notices = [{"id": "T1", "type": "Timer", "status": "ON", "triggerTime": (NOW + 60) * 1000}]
        everything = ((self.a.devices,), (self.a.speak, "oi"), (self.a.announce, "oi"), (self.a.play, MP3), (self.a.all_lists,), (self.a.items, "compras"),
                (self.a.by, "purchases", "Pão"), (self.a.mark, "purchases", "i 1"), (self.a.rename, "purchases", "i 1", "Leite em pó"), (self.a.notices,),
                (self.a.create_alarm, LIVING_ROOM, "2026-12-29T07:00"), (self.a.delete_notice, "T1"), (self.a.delete, "purchases", "i 1"))
        self.open_input()
        self.amazon.force["/auth/register"] = [(400, b'{"response": {"error": {"message": "SEGREDO-codigo"}}}')]
        tries_to(self.a.enter, END)
        self.open_input()
        tries_to(self.a.enter, END)
        for f in everything:
            tries_to(*f)
        for bad in (OSError("SEGREDO-refresh"), ValueError("Invalid header value b'SEGREDO-acesso'"), (401, b"SEGREDO"), (302, [("Location", "/?SEGREDO")], b""),
                     (500, b"SEGREDO"), (200, b"SEGREDO")):
            self.a.open_ = lambda req, maximum, r=bad: (_ for _ in ()).throw(r) if isinstance(r, Exception) else r if len(r) == 3 else (r[0], [], r[1])
            for f in everything:
                tries_to(*f)
        self.a.open_ = self.amazon
        self.amazon.revoked = True
        self.time[0] += A.COOKIES_VALID * 2
        tries_to(self.a.all_lists)
        tries_to(self.a.leave)
        self.assertGreater(len(self.rows), 20)
        self.assertNotIn("SECRET", "\n".join(seen + self.rows))
        self.assertNotIn("CLIENTE1", "\n".join(seen + self.rows))


class Speak(Base):
    def setUp(self):
        super().setUp()
        self.enter()

    def test_aparelhos(self):
        self.assertEqual([(c["id"], c["nome"], c["tipo"], c["online"], c["grupos"], c["membros"]) for c in self.a.devices()], [
            (KITCHEN, "Alexa da Cozinha", "tela", True, [EVERY], []), (LIVING_ROOM, "Alexa da Sala", "caixa", True, [EVERY], []),
            (BEDROOM, "Alexa do Quarto", "caixa", False, [], []), (EVERY, "Casa toda", "grupo", True, [], [LIVING_ROOM, KITCHEN])])

    def test_falar_numa(self):
        self.assertEqual(self.a.speak("Jantar & sobremesa <já>", LIVING_ROOM), {"para": [LIVING_ROOM], "fora": []})
        no, = self.voiced()
        c = no["operationPayload"]
        self.assertEqual((no["type"], c["textToSpeak"], c["locale"], c["customerId"], c["deviceSerialNumber"], c["deviceType"], c["skillId"]),
                         ("Alexa.Speak", "Jantar e sobremesa já", "pt-BR", "CLIENTE1", LIVING_ROOM, "MODELO2", "amzn1.ask.1p.saysomething"))
        self.assertEqual(self.amazon.src("/preview")[0][1], "https://alexa.amazon.com.br/api/behaviors/preview")

    def test_em_todas_e_no_grupo(self):
        self.assertEqual(self.a.speak("oi"), {"para": [LIVING_ROOM, KITCHEN], "fora": [BEDROOM]})
        no, = self.voiced()
        self.assertTrue(no["@type"].endswith("ParallelNode"))
        self.assertEqual([n["operationPayload"]["deviceSerialNumber"] for n in no["nodesToExecute"]], [LIVING_ROOM, KITCHEN])
        self.assertEqual(self.a.speak("oi", [EVERY, LIVING_ROOM])["para"], [LIVING_ROOM, KITCHEN])  # o grupo vira as caixas, sem repetir
        self.assertEqual(len(self.amazon.src("/api/devices-v2")), 1)      # falas seguidas não leem os aparelhos de novo

    def test_texto_comprido(self):
        sentence = "Uma frase inventada para a Ana ouvir na sala. "
        self.a.speak(sentence * 12, [LIVING_ROOM])
        texts = [n["operationPayload"]["textToSpeak"] for n in self.voiced()]
        self.assertGreater(len(texts), 1)
        self.assertTrue(all(len(t) <= 250 and t.endswith(".") for t in texts))
        self.assertEqual(" ".join(texts), (sentence * 12).strip())
        self.assertEqual("".join(A._parts("x" * 600)), "x" * 600)
        for text, error in (("", A.NO_TEXT), (" <> ", A.NO_TEXT), ("x" * 1501, A.LONG_SPEECH)):
            self.error(error, self.a.speak, text)
            self.error(error, self.a.announce, text)

    def test_quem_nao_pode_ouvir(self):
        self.error("«Alexa do Quarto» está sem internet. Confira a tomada e o Wi-Fi.", self.a.speak, "oi", [BEDROOM])
        self.error(A.GONE, self.a.speak, "oi", ["OUTRA"])
        self.error(A.CHOICE, self.a.speak, "oi", [])
        self.amazon.speakers[0]["online"] = self.amazon.speakers[1]["online"] = False
        self.time[0] += 61
        self.error(A.NONE_OF_THEM, self.a.speak, "oi")
        self.assertEqual(self.amazon.src("/preview"), [])
        self.amazon.speakers[2]["online"] = True                           # voltou: não espera a lista vencer
        self.time[0] += 5
        self.assertEqual(self.a.speak("oi", [BEDROOM])["para"], [BEDROOM])

    def test_anunciar(self):
        self.assertEqual(self.a.announce("O almoço está pronto")["para"], [LIVING_ROOM, KITCHEN])
        no, = self.voiced()
        c = no["operationPayload"]
        self.assertEqual((no["type"], c["expireAfter"], c["skillId"]), ("AlexaAnnouncement", "PT5S", "amzn1.ask.1p.routines.messaging"))
        self.assertEqual(c["content"][0], {"locale": "pt-BR", "display": {"title": "CorrerIA", "body": "O almoço está pronto"},
                                           "speak": {"type": "text", "value": "O almoço está pronto"}})
        self.assertEqual(c["target"]["devices"], [{"deviceSerialNumber": LIVING_ROOM, "deviceTypeId": "MODELO2"}, {"deviceSerialNumber": KITCHEN, "deviceTypeId": "MODELO1"}])

    def test_tocar(self):
        self.assertEqual(self.a.play(MP3 + "?a=1&b='2", [LIVING_ROOM])["para"], [LIVING_ROOM])
        no, = self.voiced()
        self.assertEqual((no["type"], no["operationPayload"]["textToSpeak"]),
                         ("Alexa.Speak", f"<audio src='{MP3}?a=1&amp;b=&#x27;2' />"))
        self.assertNotIn("casa.exemplo", "\n".join(self.rows))
        self.error(A.LONG_AUDIO, self.a.play, MP3 + "x" * 250)

    def test_tocar_so_da_internet(self):
        for bad in ("", None, "http://casa.exemplo.com/a.mp3", "https://192.168.0.10/a.mp3", "https://127.0.0.1/a.mp3", "https://localhost/a.mp3",
                     "https://homeassistant.local:8123/a.mp3", "https://servidor/a.mp3", "https://ana:x@" + "exemplo.com/a.mp3", "https://[::1]/a.mp3",
                     "https://casa.exemplo.com/a b.mp3", "file:///a.mp3", "https://[x", "https://casa.exemplo.com:porta/a.mp3"):
            self.error(A.AUDIO_EXCLUDED, self.a.play, bad)
        self.assertEqual(self.amazon.requests, [])


class Lists(Base):
    def setUp(self):
        super().setUp()
        self.enter()

    def test_listas(self):
        self.assertEqual(self.a.all_lists(), [
            {"id": "L/1", "nome": "Lista de compras", "tipo": "compras", "abertos": 1}, {"id": "L2", "nome": "Afazeres", "tipo": "tarefas", "abertos": None},
            {"id": "L3", "nome": "Churrasco", "tipo": "outra", "abertos": None}])
        _, url, hdr, _ = self.amazon.src("lists/fetch")[0]
        self.assertEqual(url, "https://www.amazon.com.br/alexashoppinglists/api/v2/lists/fetch")
        self.assertEqual(json.loads(hdr["x-amzn-as-metadata"])["localeInfo"], {"marketplaceId": "BR", "localeId": "pt_BR", "marketplaceObfuscatedId": "A2Q3Y263D00KWC"})
        self.assertIn("session-token=", hdr["cookie"])

    def test_itens_em_paginas(self):
        self.assertEqual([(i["id"], i["feito"]) for i in self.a.items("tarefas")], [("t1", True), ("t2", False), ("t3", False)])
        self.assertEqual(self.a.items("L/1"), [{"id": "i 1", "texto": "Leite", "feito": False, "versao": 3}])
        self.assertIn("/lists/L%2F1/items/fetch", self.amazon.requests[-1][1])
        self.amazon.force["items/fetch"] = [(200, b'{"itemInfoList": [], "nextToken": "a"}')] * 2
        self.assertEqual(self.a.items("L2"), [])                         # o mesmo código de página duas vezes não vira volta sem fim
        self.error(A.NO_LIST, self.a.items, "GONE")
        self.error(A.NO_LIST, self.a.items, "")

    def test_por(self):
        self.assertEqual(self.a.by("compras", "  Pão \n de  forma "), {"id": "n1", "texto": "Pão de forma", "feito": False, "versao": 1})
        self.assertEqual(self.amazon.all_lists["L/1"][-1]["itemName"], "Pão de forma")
        self.error(A.EMPTY_ITEM, self.a.by, "compras", " ")
        self.error(A.LONG_ITEM, self.a.by, "compras", "x" * 257)
        self.amazon.force["/items"] = [(200, b"{}"), (200, b'{"failures": [{"itemName": "Sal"}]}')]
        self.assertIsNone(self.a.by("compras", "Sal"))
        self.error(A.DID_NOT_DO, self.a.by, "compras", "Sal")

    def test_marcar_renomear_apagar(self):
        self.a.mark("compras", "i 1")
        self.assertEqual((self.amazon.all_lists["L/1"][0]["itemStatus"], self.amazon.requests[-1][1][-21:]), ("COMPLETE", "items/i%201?version=3"))
        self.a.mark("compras", "i 1", False)                           # a versão mudou: é lida de novo
        self.a.rename("compras", "i 1", "Leite integral")
        self.assertEqual(self.a.items("compras"), [{"id": "i 1", "texto": "Leite integral", "feito": False, "versao": 6}])
        self.a.delete("compras", "i 1")
        self.assertEqual(self.a.items("compras"), [])
        for f, a in ((self.a.mark, ()), (self.a.rename, ("x",)), (self.a.delete, ())):
            self.error(A.NO_ITEM, f, "compras", "i 1", *a)

    def test_mudou_ao_mesmo_tempo(self):
        self.amazon.force["?version="] = [(409, b""), (404, b"")]
        self.error(A.CHANGED, self.a.mark, "compras", "i 1")
        self.error(A.NO_ITEM, self.a.delete, "compras", "i 1")


class Notices(Base):
    def setUp(self):
        super().setUp()
        self.enter()
        ms = NOW * 1000
        self.amazon.notices = [
            {"id": "A1", "type": "Alarm", "status": "ON", "deviceSerialNumber": LIVING_ROOM, "alarmLabel": None, "recurringPattern": "XXXX-WD", "originalDate": "2026-12-01", "originalTime": "07:00:00.000"},
            {"id": "A2", "type": "MusicAlarm", "status": "OFF", "deviceSerialNumber": LIVING_ROOM, "originalDate": "2026-12-27", "originalTime": "08:30:00.000"},
            {"id": "R1", "type": "Reminder", "status": "ON", "deviceSerialNumber": KITCHEN, "reminderLabel": "Remédio do Beto", "alarmTime": ms + 7200000},
            {"id": "T1", "type": "Timer", "status": "ON", "deviceSerialNumber": KITCHEN, "timerLabel": "Bolo", "triggerTime": ms + 600500},
            {"id": "T2", "type": "Timer", "status": "PAUSED", "deviceSerialNumber": KITCHEN, "triggerTime": 0, "remainingTime": 90000},
            {"id": "X", "type": "Outro"}, None]

    def test_avisos(self):
        v = {a["id"]: a for a in self.a.notices()}
        self.assertEqual(list(v), ["T1", "R1", "A1", "A2", "T2"])
        self.assertEqual(v["A1"], {"id": "A1", "tipo": "alarme", "nome": "", "aparelho": LIVING_ROOM, "quando": "2026-12-29T07:00:00", "hora": "07:00",
                                   "repete": [0, 1, 2, 3, 4], "ligado": True, "restam": None})
        self.assertEqual((v["A2"]["ligado"], v["A2"]["quando"], v["A2"]["hora"], v["A2"]["repete"]), (False, None, "08:30", []))
        self.assertEqual((v["R1"]["tipo"], v["R1"]["nome"], v["R1"]["quando"]), ("lembrete", "Remédio do Beto", "2026-12-28T12:00:00"))
        self.assertEqual((v["T1"]["tipo"], v["T1"]["quando"], v["T2"]["restam"], v["T2"]["quando"]), ("timer", "2026-12-28T10:10:00", 90, None))
        self.assertIn("Mozilla/5.0", self.amazon.src("/api/notifications")[0][2]["user-agent"])  # com o do aplicativo ela pede para esperar

    def test_repeticoes(self):
        for n, days in (({}, []), ({"recurringPattern": "P1D"}, list(range(7))), ({"recurringPattern": "XXXX-WE"}, [5, 6]), ({"recurringPattern": "XXXX-WXX-7"}, [6]),
                        ({"rRuleData": {"recurrenceRules": ["FREQ=WEEKLY;BYDAY=FR,MO;"]}}, [0, 4]), ({"rRuleData": {"byWeekDays": ["TU"]}}, [1]),
                        ({"rRuleData": {"recurrenceRules": ["FREQ=DAILY;BYHOUR=6"]}}, list(range(7))), ({"rRuleData": {"recurrenceRules": ["FREQ=MONTHLY"]}}, None),
                        ({"recurringPattern": "NOVO"}, None), ({"rRuleData": None, "recurringPattern": None}, [])):
            self.assertEqual(A._days(n), days, n)
        self.amazon.notices = [{"id": "E", "type": "Alarm", "originalTime": "torto", "originalDate": 5}, {"id": "F", "type": "Reminder", "alarmTime": "x", "status": "ON"}]
        self.assertEqual([(a["quando"], a["hora"]) for a in self.a.notices()], [(None, None)] * 2)

    def test_criar_alarme(self):
        self.a.create_alarm(LIVING_ROOM, "2026-12-28T18:30")
        self.a.create_alarm(LIVING_ROOM, datetime.datetime(2026, 12, 28, 7, 0), range(7))      # hoje já passou: começa amanhã
        self.a.create_alarm(LIVING_ROOM, "2026-12-28T07:00", [0, 2])
        method, url, hdr, _ = self.amazon.src("/v1/alerts/alarms")[0]
        self.assertEqual((method, url), ("POST", "https://na-api-alexa.amazon.com/v1/alerts/alarms"))
        self.assertNotIn("cookie", hdr)
        d = [json.loads(p[3]) for p in self.amazon.src("/v1/alerts/alarms")]
        self.assertEqual(d[0], {"trigger": {"scheduledTime": "2026-12-28T18:30:00"}, "extensions": [], "endpointId": f"{LIVING_ROOM}@MODELO2"})
        self.assertEqual(d[1]["trigger"], {"scheduledTime": "2026-12-29T07:00:00", "recurrence": {"freq": "DAILY", "interval": 1}})
        self.assertEqual(d[2]["trigger"], {"scheduledTime": "2026-12-30T07:00:00", "recurrence": {"freq": "WEEKLY", "byDay": ["MO", "WE"], "interval": 1}})
        self.assertEqual(len(self.amazon.src("/api/endpoints")), 1)
        self.error(A.ALREADY_PASSED, self.a.create_alarm, LIVING_ROOM, "2026-12-28T09:00")
        self.error(A.ONE_ONLY, self.a.create_alarm, EVERY, "2026-12-29T09:00")
        self.error(A.GONE, self.a.create_alarm, "OUTRA", "2026-12-29T09:00")
        for bad in (("amanhã",), (None,), ("2026-12-29T09:00", [7]), ("2026-12-29T09:00", "x")):
            self.error(A.BAD_HOUR, self.a.create_alarm, LIVING_ROOM, *bad)

    def test_apagar_aviso(self):
        self.a.delete_notice("T1")
        method, url, _, body = self.amazon.requests[-1]
        self.assertEqual((method, url, json.loads(body)["timerLabel"]), ("DELETE", "https://alexa.amazon.com.br/api/notifications/T1", "Bolo"))
        self.assertNotIn("T1", [a["id"] for a in self.a.notices()])
        self.error(A.NO_NOTICE, self.a.delete_notice, "T1")


class Network(unittest.TestCase):
    """O _open de verdade, num servidor deste computador."""

    def test_abrir(self):
        class S(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(302 if self.path == "/vai" else 401)
                self.send_header("Location", "/outra")
                self.send_header("Set-Cookie", "a=1")
                self.send_header("Set-Cookie", "csrf=2")
                self.end_headers()
                self.wfile.write(self.path.encode())

            def log_message(self, *a):
                pass
        s = http.server.HTTPServer(("127.0.0.1", 0), S)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{s.server_port}"
        try:
            st, hdr, body = A._open(urllib.request.Request(base + "/vai"), 100)
            self.assertEqual((st, body), (302, b"/vai"))                # não vai atrás do redirecionamento
            self.assertEqual([v for k, v in hdr if k.lower() == "set-cookie"], ["a=1", "csrf=2"])
            self.assertEqual(A._open(urllib.request.Request(base + "/nao"), 2)[::2], (401, b"/na"))
        finally:
            s.shutdown()
            s.server_close()
        with self.assertRaises(A.AlexaError) as c:
            A._open(urllib.request.Request(base), 100)
        self.assertEqual(str(c.exception), A.NO_ANSWER)


if __name__ == "__main__":
    unittest.main()
