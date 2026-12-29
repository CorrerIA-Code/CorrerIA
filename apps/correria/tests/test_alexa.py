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

AGORA = datetime.datetime(2026, 12, 28, 10, 0).timestamp()  # uma segunda-feira, 10:00
FIM = "https://www.amazon.com/ap/maplanding?openid.mode=id_res&openid.oa2.authorization_code=SEGREDO-codigo&openid.ns=x"
MP3 = "https://casa.exemplo.com/som/a1b2.mp3"
SALA, COZINHA, QUARTO, TODAS = "SERIE-SALA", "SERIE-COZINHA", "SERIE-QUARTO", "SERIE-GRUPO"


def caixa(serie, nome, familia="ECHO", online=True, modelo="MODELO1", **mais):
    return {"serialNumber": serie, "accountName": nome, "deviceFamily": familia, "deviceType": modelo, "online": online,
            "capabilities": ["AUDIO_PLAYER", "MICROPHONE"], **mais}


class Amazon:
    """A Amazon de mentira. pedidos: [(método, endereço, cabeçalhos, corpo)]; forca: {pedaço do endereço: [respostas no lugar da certa]}."""

    def __init__(self):
        self.pedidos, self.forca, self.n, self.cookie_n, self.trava = [], {}, 0, 0, threading.Lock()
        self.site, self.csrf, self.revogada, self.desafio, self.validos, self.cookies = "amazon.com.br", "SEGREDO-csrf", False, "", set(), set()
        self.caixas = [caixa(SALA, "Alexa da Sala", modelo="MODELO2"), caixa(COZINHA, "Alexa da Cozinha", "KNIGHT"),
                       caixa(QUARTO, "Alexa do Quarto", online=False), caixa(TODAS, "Casa toda", "WHA", clusterMembers=[SALA, COZINHA, "SUMIDA"]),
                       caixa("CELULAR", "Celular da Ana", "VOX", modelo="A2TF17PFR55MTB"), {**caixa("LUZ", "Lâmpada", "OUTRA"), "capabilities": []}, None]
        self.listas = {"L/1": [{"itemId": "i 1", "itemName": "Leite", "itemStatus": "ACTIVE", "version": 3}],
                       "L2": [{"itemId": f"t{n}", "itemName": f"Tarefa {n}", "itemStatus": "COMPLETE" if n == 1 else "ACTIVE", "version": n} for n in range(1, 4)]}
        self.avisos = []

    # ---------- as respostas
    def __call__(self, req, maximo):
        cab, url = {k.lower(): v for k, v in req.header_items()}, req.full_url
        corpo = req.data.decode() if req.data else None
        with self.trava:
            self.pedidos.append((req.get_method(), url, cab, corpo))
            for pedaco, fila in self.forca.items():
                if pedaco in url and fila:
                    r = fila.pop(0)
                    if isinstance(r, Exception):
                        raise r
                    if r is not None:
                        return r if len(r) == 3 else (r[0], [], r[1])
            st, extra, dados = self.responder(req.get_method(), urllib.parse.urlsplit(url), cab, corpo)
        return st, extra, dados if isinstance(dados, bytes) else json.dumps(dados).encode()

    def novo_acesso(self):
        self.n += 1
        self.validos.add(f"SEGREDO-acesso{self.n}")
        return f"SEGREDO-acesso{self.n}"

    def novos_cookies(self, dominio):
        self.cookie_n += 1
        valor = f"SEGREDO-cookie{self.cookie_n}"
        self.cookies.add(valor)
        return [{"Name": "session-token", "Value": f'"{valor}"', "Path": "/"}, {"Name": "mau", "Value": "a\r\nb"}]

    def responder(self, metodo, u, cab, corpo):
        if u.netloc == "api.amazon.com":
            return self.da_conta(u.path, cab, corpo)
        if u.path == "/api/welcome":
            return 200, [], {"alexaHostName": f"alexa.{self.site}"}
        if u.path == "/v1/alerts/alarms":
            return (200, [], {}) if cab.get("authorization") in self.validos else (401, [], {})
        if not any(f"session-token={c}" in cab.get("cookie", "") for c in self.cookies):
            return 302, [("Location", "https://www.amazon.com/ap/signin?x=SEGREDO")], b""
        if u.netloc == f"www.{self.site}":
            return self.das_listas(metodo, u, corpo) if cab.get("x-amz-access-token") in self.validos else (401, [], {})
        csrf = [("Set-Cookie", "outro=1"), ("set-cookie", f'csrf="{self.csrf}"; Path=/')] if u.path == "/spa/index.html" else []
        if metodo != "GET" and (cab.get("csrf") != self.csrf or f"csrf={self.csrf}" not in cab["cookie"]):
            return 403, [], b""
        if u.path == "/api/behaviors/preview":
            return 200, [], b""
        if u.path.startswith("/api/notifications/"):
            self.avisos = [a for a in self.avisos if a and a["id"] != urllib.parse.unquote(u.path.rsplit("/", 1)[1])]
            return 200, [], {"Message": None}
        return {"/api/users/me": (200, [], {"id": "CLIENTE1", "fullName": "Ana Inventada"}),
                "/api/devices-v2/device": (200, [], {"devices": self.caixas}),
                "/api/endpoints": (200, [], {"alexaApiUrl": "https://na-api-alexa.amazon.com"}),
                "/api/notifications": (200, [], {"notifications": self.avisos}),
                "/spa/index.html": (200, csrf, b"<html>"), "/api/language": (404, [], b"")}[u.path]

    def da_conta(self, caminho, cab, corpo):
        if caminho == "/auth/register":
            d = json.loads(corpo)["auth_data"]
            confere = A._b64(hashlib.sha256(d["code_verifier"].encode()).digest())
            if d["authorization_code"] != "SEGREDO-codigo" or confere != self.desafio:
                return 400, [], {"response": {"error": {"code": "InvalidValue", "message": "SEGREDO-codigo"}}}
            return 200, [], {"response": {"success": {
                "tokens": {"bearer": {"access_token": self.novo_acesso(), "refresh_token": "SEGREDO-refresh", "expires_in": "3600"},
                           "mac_dms": {"device_private_key": "SEGREDO-chave", "adp_token": "SEGREDO-adp"},
                           "website_cookies": self.novos_cookies(".amazon.com")},
                "extensions": {"customer_info": {"given_name": "Ana", "home_region": "NA"}}}}}
        if caminho == "/auth/deregister":
            return (200 if cab["authorization"].removeprefix("Bearer ") in self.validos else 401), [], {}
        d = dict(urllib.parse.parse_qsl(corpo))
        if self.revogada or d["source_token"] != "SEGREDO-refresh":
            return 400, [], {"error": "invalid_token", "error_description": "SEGREDO-refresh"}
        if d["requested_token_type"] == "access_token":
            return 200, [], {"access_token": self.novo_acesso(), "expires_in": 3600}
        dominio = d["domain"].removeprefix("www")
        return 200, [], {"response": {"tokens": {"cookies": {dominio: self.novos_cookies(dominio)}}}}

    def das_listas(self, metodo, u, corpo):
        partes = [urllib.parse.unquote(p) for p in u.path.removeprefix("/alexashoppinglists/api/v2/lists").strip("/").split("/")]
        d, q = json.loads(corpo) if corpo else {}, dict(urllib.parse.parse_qsl(u.query))
        if partes == ["fetch"]:
            return 200, [], {"listInfoList": [{"listId": "L/1", "listType": "SHOP", "aggregatedAttributes": {"totalActiveItemsCount": "1"}},
                                              {"listId": "L2", "listType": "TODO", "listName": "Afazeres"}, {"listId": "L3", "listType": "CUSTOM", "listName": "Churrasco"},
                                              {"listId": "L4", "listType": "CUSTOM", "listStatus": "ARCHIVED"}, {"sem": "id"}]}
        itens = self.listas.get(partes[0])
        if itens is None:
            return 404, [], {}
        if partes[1:] == ["items", "fetch"]:
            de = int(d.get("nextToken") or 0)
            return 200, [], {"itemInfoList": itens[de:de + 2], **({"nextToken": str(de + 2)} if de + 2 < len(itens) else {})}
        if partes[1:] == ["items"]:
            novo = {"itemId": f"n{len(itens)}", "itemName": d["items"][0]["itemName"], "itemStatus": "ACTIVE", "version": 1}
            itens.append(novo)
            return 200, [], {"itemInfoList": [novo]}
        item = next((i for i in itens if i["itemId"] == partes[2]), None)
        if not item or q["version"] != str(item["version"]):
            return (409 if item else 404), [], {}
        if metodo == "DELETE":
            itens.remove(item)
            return 200, [], b""
        for m in d["itemAttributesToUpdate"]:
            item[m["type"]] = m["value"]
        item["version"] += 1
        return 200, [], {"itemInfoList": [item]}

    # ---------- o que foi pedido
    def de(self, pedaco, metodo=None):
        return [p for p in self.pedidos if pedaco in p[1] and metodo in (None, p[0])]


class Base(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.pasta, ignore_errors=True)
        self.arq, self.hora, self.linhas, self.amazon = os.path.join(self.pasta, "alexa.json"), [AGORA], [], Amazon()
        self.a = self.nova()

    def nova(self):
        return A.Alexa(self.arq, lambda *x: self.linhas.append(" ".join(map(str, x))), self.amazon, lambda: self.hora[0])

    def abrir_entrada(self, pais="br"):
        url = self.a.endereco_de_entrada(pais)
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        self.amazon.desafio = q["openid.oa2.code_challenge"]
        return url, q

    def entrar(self):
        self.abrir_entrada()
        e = self.a.entrar(FIM)
        self.amazon.pedidos.clear()
        return e

    def erro(self, texto, f, *a, classe=A.ErroAlexa):
        with self.assertRaises(A.ErroAlexa) as c:
            f(*a)
        self.assertEqual(str(c.exception), texto)
        self.assertIs(type(c.exception), classe)
        self.assertIsNone(c.exception.__cause__)
        return c.exception

    def guardado(self):
        with open(self.arq, encoding="utf-8") as f:
            return json.load(f)

    def falado(self):
        d = json.loads(self.amazon.de("/api/behaviors/preview")[-1][3])
        self.assertEqual((d["behaviorId"], d["status"]), ("PREVIEW", "ENABLED"))
        return json.loads(d["sequenceJson"])["startNode"]["nodesToExecute"]


class Entrada(Base):
    def test_endereco(self):
        url, q = self.abrir_entrada()
        self.assertTrue(url.startswith("https://www.amazon.com/ap/signin?"))
        self.assertEqual((q["openid.return_to"], q["language"], q["openid.oa2.code_challenge_method"], q["openid.oa2.response_type"]),
                         ("https://www.amazon.com/ap/maplanding", "pt_BR", "S256", "code"))
        self.assertTrue(bytes.fromhex(q["openid.oa2.client_id"].removeprefix("device:")).decode().endswith("#A2IVLV5VM2W81"))
        self.assertNotIn(self.guardado()["pedido"]["verificador"], url)
        self.assertEqual(self.a.endereco_de_entrada("br"), url)          # tocar de novo não estraga a página já aberta
        self.assertNotEqual(self.a.endereco_de_entrada("us"), url)
        self.assertEqual(self.amazon.pedidos, [])
        self.assertTrue(self.a.estado()["entrando"])
        self.erro(A.PAIS_TXT, self.a.endereco_de_entrada, "xx")

    def test_the_versions_of_the_table(self):
        new = {**tables.amazon(), "aparelho": "A1EXEMPLO1234", "versao": "9.8.7.0", "ios": "30.1", "mapa": "8.0.0", "chrome": "170.0.0.0"}
        with mock.patch.object(tables, "amazon", lambda: new):
            _, q = self.abrir_entrada()
            self.a.entrar(FIM)
            self.assertTrue(bytes.fromhex(q["openid.oa2.client_id"].removeprefix("device:")).decode().endswith("#A1EXEMPLO1234"))
            self.assertIn("Chrome/170.0.0.0 ", self.a._cabecalhos("site", "www.amazon.com.br")["User-Agent"])
        sent = json.loads(self.amazon.de("/auth/register")[0][3])["registration_data"]
        self.assertEqual((sent["app_version"], sent["device_type"], sent["os_version"]), ("9.8.7.0", "A1EXEMPLO1234", "30.1"))

    def test_entrar(self):
        self.assertEqual(self.a.estado(), {"ligada": False, "conta": "", "pais": "", "site": "", "entrando": False, "erro": ""})
        self.abrir_entrada()
        e = self.nova_depois_de_reiniciar().entrar("  " + FIM[:60] + "\n" + FIM[60:] + " ")  # quebrado em linhas
        self.assertEqual(e, {"ligada": True, "conta": "Ana", "pais": "br", "site": "amazon.com.br", "entrando": False, "erro": ""})
        d = json.loads(self.amazon.de("/auth/register")[0][3])
        self.assertEqual((d["registration_data"]["device_type"], d["auth_data"]["client_domain"]), ("A2IVLV5VM2W81", "DeviceLegacy"))
        self.assertNotIn("password", json.dumps(self.amazon.pedidos).lower())
        g = self.guardado()
        self.assertEqual((g["refresh"], g["cliente"], "pedido" in g), ("SEGREDO-refresh", "CLIENTE1", False))
        self.assertNotIn("SEGREDO-chave", json.dumps(g))                 # o que o app não usa não é guardado
        self.assertNotIn("SEGREDO-adp", json.dumps(g))
        self.assertEqual(os.listdir(self.pasta), ["alexa.json"])         # sem temporário esquecido
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(os.stat(self.arq).st_mode), 0o600)

    def nova_depois_de_reiniciar(self):
        self.a = self.nova()
        return self.a

    def test_endereco_colado_errado(self):
        self.abrir_entrada()
        for ruim in ("", None, "oi", "https://www.amazon.com/ap/signin?x=1", FIM.replace("https", "http"), FIM.replace("www.amazon.com", "www.amazon.com.mau.com"),
                     FIM.replace("www.amazon.com", "mau.com"), "https://www.amazon.com/ap/maplanding?openid.mode=cancel", "https://[x/ap/maplanding"):
            self.erro(A.COLE, self.a.entrar, ruim)
        self.assertEqual(self.amazon.pedidos, [])

    def test_sem_pedido_e_vencido(self):
        self.erro(A.EXPIROU, self.a.entrar, FIM)
        self.abrir_entrada()
        self.hora[0] += A.PEDIDO_VALE + 1
        self.erro(A.EXPIROU, self.a.entrar, FIM)
        self.assertFalse(self.a.estado()["entrando"])

    def test_amazon_recusa_o_codigo(self):
        self.abrir_entrada()
        self.amazon.desafio = "outro"
        self.erro(A.NAO_ENTROU, self.a.entrar, FIM)
        self.assertEqual((self.a.estado()["ligada"], self.a.estado()["erro"]), (False, A.NAO_ENTROU))
        self.erro(A.EXPIROU, self.a.entrar, FIM)                         # o código vale uma vez: recomeça

    def test_amazon_fora_na_entrada_nao_perde_o_pedido(self):
        self.abrir_entrada()
        self.amazon.forca["/auth/register"] = [urllib.error.URLError("SEGREDO"), (503, b"")]
        self.erro(A.SEM_RESPOSTA, self.a.entrar, FIM)
        self.erro(A.SEM_RESPOSTA, self.a.entrar, FIM)
        self.assertTrue(self.a.entrar(FIM)["ligada"])

    def test_resposta_diferente_na_entrada(self):
        self.abrir_entrada()
        self.amazon.forca["/auth/register"] = [(200, b'{"response": {"success": {"tokens": []}}}')]
        self.erro(A.NAO_ENTENDI, self.a.entrar, FIM)
        self.assertFalse(self.a.estado()["ligada"])

    def test_o_que_falta_da_conta_vem_no_primeiro_uso(self):
        self.abrir_entrada()
        self.amazon.forca["/api/users/me"] = [(500, b"")]
        e = self.a.entrar(FIM)
        self.assertEqual((e["ligada"], e["erro"]), (True, A.SEM_RESPOSTA))
        self.a.falar("oi", [SALA])
        self.assertEqual((self.guardado()["cliente"], self.a.estado()["erro"]), ("CLIENTE1", ""))

    def test_reentrar_guarda_o_mesmo_aparelho(self):
        self.entrar()
        serie = self.guardado()["serie"]
        self.assertEqual(self.a.estado()["ligada"], True)
        self.abrir_entrada()
        self.assertTrue(self.a.estado()["ligada"])                       # começar de novo não derruba a de antes
        self.a.entrar(FIM)
        self.assertEqual(self.guardado()["serie"], serie)

    def test_sair(self):
        self.entrar()
        self.assertEqual(self.a.sair(), {"na_amazon": True})
        self.assertNotIn("all", self.amazon.de("/auth/deregister")[0][3])  # só este aparelho, nunca todos
        self.assertFalse(os.path.exists(self.arq))
        self.assertFalse(self.a.estado()["ligada"])
        self.erro(A.DESLIGADA, self.a.listas, classe=A.PrecisaEntrar)
        self.assertEqual(self.a.sair(), {"na_amazon": False})

    def test_sair_sem_internet_apaga_mesmo_assim(self):
        self.entrar()
        self.amazon.forca["/auth/deregister"] = [OSError()]
        self.assertEqual(self.a.sair(), {"na_amazon": False})
        self.assertFalse(os.path.exists(self.arq))

    def test_arquivo_estragado(self):
        for ruim in ("{", "[]", '{"refresh": "x"}'):
            with open(self.arq, "w", encoding="utf-8") as f:
                f.write(ruim)
            self.assertFalse(self.nova().estado()["ligada"])

    def test_sem_disco(self):
        self.abrir_entrada()
        with mock.patch.object(A.os, "replace", side_effect=OSError(28, "cheio")):
            self.erro(A.NAO_GUARDOU, self.a.entrar, FIM)
        self.assertEqual([x for x in os.listdir(self.pasta) if x.endswith(".tmp")], [])


class Codigos(Base):
    def test_acesso_vencido_renova_antes(self):
        self.entrar()
        self.hora[0] += 3590
        self.a.listas()
        self.a.listas()
        self.assertEqual(len(self.amazon.de("/auth/token")), 1)
        self.assertEqual(self.amazon.de("lists/fetch")[0][2]["x-amz-access-token"], "SEGREDO-acesso2")
        self.assertEqual(self.guardado()["acesso"], "SEGREDO-acesso2")

    def test_401_renova_e_tenta_uma_vez(self):
        self.entrar()
        self.amazon.validos.clear()
        self.assertEqual(len(self.a.listas()), 3)
        self.assertEqual(len(self.amazon.de("lists/fetch")), 2)
        self.amazon.pedidos.clear()
        self.amazon.forca["lists/fetch"] = [(401, b""), (401, b""), (401, b"")]
        self.erro(A.RECUSOU, self.a.listas)
        self.assertEqual(len(self.amazon.de("lists/fetch")), 2)          # uma vez só
        self.assertEqual(len(self.amazon.de("/auth/token")), 2)          # o acesso e os cookies, sem renovar de novo no fim
        self.assertTrue(self.a.estado()["ligada"])

    def test_cookies_que_cairam(self):
        """Sem a entrada o site responde com um redirecionamento para a página de entrar: o pedido não vai atrás dele."""
        self.entrar()
        self.amazon.cookies.clear()
        self.assertEqual(len(self.a.aparelhos()), 4)
        self.assertEqual(self.amazon.de("/ap/signin"), [])
        self.assertNotIn("mau", self.guardado()["cookies"][".amazon.com.br"])  # um valor que quebraria o cabeçalho fica fora

    def test_csrf_trocado(self):
        self.entrar()
        self.a.falar("oi", [SALA])
        self.amazon.csrf = "SEGREDO-csrf2"
        self.a.falar("oi", [SALA])
        self.assertEqual([p[2]["csrf"] for p in self.amazon.de("/preview")], ["SEGREDO-csrf", "SEGREDO-csrf", "SEGREDO-csrf2"])

    def test_cookies_velhos(self):
        self.entrar()
        self.hora[0] += A.COOKIES_VALEM + 1
        self.amazon.forca["/auth/token"] = [(503, b"")] * 2
        self.amazon.forca["/exchangetoken"] = [(503, b"")]
        self.assertEqual(len(self.a.aparelhos()), 4)                     # a renovação falhou, os de antes ainda servem
        self.amazon.pedidos.clear()
        self.a.aparelhos()
        self.assertEqual(len(self.amazon.pedidos), 1)                    # e não insiste a cada pedido
        self.hora[0] += 3601
        self.a.aparelhos()
        self.assertEqual(len(self.amazon.de("/auth/token")), 1)

    def test_segunda_rota_dos_cookies(self):
        self.entrar()
        self.amazon.cookies.clear()
        self.amazon.forca["/auth/token"] = [(400, b"nao")]
        bom = {"response": {"tokens": {"cookies": {".amazon.com.br": self.amazon.novos_cookies("")}}}}
        self.amazon.forca["/exchangetoken"] = [(200, json.dumps(bom).encode())]
        self.assertEqual(len(self.a.aparelhos()), 4)
        self.assertEqual(self.amazon.de("/exchangetoken")[0][1], "https://www.amazon.com.br/ap/exchangetoken/cookies")

    def test_duas_juntas_renovam_uma_vez(self):
        self.entrar()
        self.amazon.validos.clear()
        portao, saidas = threading.Barrier(2, timeout=5), []
        de_verdade = self.amazon.__call__

        def junto(req, maximo):
            r = de_verdade(req, maximo)
            if r[0] == 401:
                portao.wait()                                            # as duas recebem o 401 antes de qualquer uma renovar
            return r
        self.a.abrir = junto
        fios = [threading.Thread(target=lambda: saidas.append(len(self.a.listas()))) for _ in range(2)]
        [f.start() for f in fios]
        [f.join(10) for f in fios]
        self.assertEqual(saidas, [3, 3])
        self.assertEqual(len([p for p in self.amazon.de("/auth/token") if "access_token" in p[3]]), 1)

    def test_entrada_encerrada(self):
        self.entrar()
        self.amazon.revogada = True
        self.amazon.validos.clear()
        self.erro(A.ENTRAR_DE_NOVO, self.a.listas, classe=A.PrecisaEntrar)
        e = self.nova().estado()                                         # continua assim depois de reiniciar
        self.assertEqual((e["ligada"], e["conta"], e["erro"]), (False, "Ana", A.ENTRAR_DE_NOVO))
        self.amazon.pedidos.clear()
        self.erro(A.ENTRAR_DE_NOVO, self.a.falar, "oi", classe=A.PrecisaEntrar)
        self.assertEqual(self.amazon.pedidos, [])
        self.amazon.revogada = False
        self.assertTrue(self.entrar()["ligada"])

    def test_entrada_encerrada_vista_pelos_cookies(self):
        self.entrar()
        self.amazon.revogada = True
        self.amazon.cookies.clear()
        self.amazon.forca["/exchangetoken"] = [(400, b"{}")]
        self.erro(A.ENTRAR_DE_NOVO, self.a.aparelhos, classe=A.PrecisaEntrar)

    def test_falha_passageira_nao_encerra(self):
        self.entrar()
        self.hora[0] += 3601
        for r in ((500, b""), (400, b'{"error": "outra"}'), (429, b""), OSError("SEGREDO")):
            self.amazon.forca["/auth/token"] = [r]
            self.erro(A.SEM_RESPOSTA, self.a.listas)
            self.assertTrue(self.a.estado()["ligada"])

    def test_respostas_ruins(self):
        self.entrar()
        chamadas = ((self.a.aparelhos, "/api/devices-v2"), (self.a.listas, "lists/fetch"), (self.a.avisos, "/api/notifications"),
                    (lambda: self.a.itens("L2"), "items/fetch"))
        for f, onde in chamadas:
            for r, texto in (((200, b"<html>"), A.NAO_ENTENDI), ((200, b'{"devices": 1, "listInfoList": {}, "notifications": null, "itemInfoList": 5}'), A.NAO_ENTENDI),
                             ((200, b"[]"), A.NAO_ENTENDI), ((500, b""), A.SEM_RESPOSTA), ((429, b""), A.MUITOS), ((400, b"ThrottlingException"), A.MUITOS),
                             ((418, b""), A.NAO_FEZ), (TimeoutError("SEGREDO"), A.SEM_RESPOSTA)):
                self.amazon.forca = {onde: [r]}
                self.erro(texto, f)
                self.assertEqual(self.a.estado()["erro"], texto)
        self.amazon.forca = {}
        self.a.listas()
        self.assertEqual(self.a.estado()["erro"], "")

    def test_so_a_amazon_recebe_os_codigos(self):
        self.entrar()
        for url in ("https://mau.com/x", "http://www.amazon.com/x", "https://amazon.com.mau.com/", "https://mauamazon.com/"):
            self.erro(A.NAO_ENTENDI, self.a._mandar, "GET", url, None, {})
        self.assertEqual(self.amazon.pedidos, [])
        self.amazon.forca["/api/endpoints"] = [(200, b'{"alexaApiUrl": "https://mau.com"}')]
        self.a.criar_alarme(SALA, "2026-12-29T07:00")
        self.assertTrue(self.amazon.de("/v1/alerts/alarms")[0][1].startswith("https://na-api-alexa.amazon.com/"))

    def test_nenhum_codigo_vaza(self):
        """Nem no registro, nem nos erros, nem no estado, nem no que volta para a tela, com tudo dando certo e com tudo dando errado."""
        visto = []

        def tenta(f, *a):
            try:
                visto.append(repr(f(*a)))
            except A.ErroAlexa as e:
                visto.append(repr(e) + repr(e.args) + repr(e.__cause__))
            visto.append(repr(self.a.estado()))
        self.amazon.avisos = [{"id": "T1", "type": "Timer", "status": "ON", "triggerTime": (AGORA + 60) * 1000}]
        tudo = ((self.a.aparelhos,), (self.a.falar, "oi"), (self.a.anunciar, "oi"), (self.a.tocar, MP3), (self.a.listas,), (self.a.itens, "compras"),
                (self.a.por, "compras", "Pão"), (self.a.marcar, "compras", "i 1"), (self.a.renomear, "compras", "i 1", "Leite em pó"), (self.a.avisos,),
                (self.a.criar_alarme, SALA, "2026-12-29T07:00"), (self.a.apagar_aviso, "T1"), (self.a.apagar, "compras", "i 1"))
        self.abrir_entrada()
        self.amazon.forca["/auth/register"] = [(400, b'{"response": {"error": {"message": "SEGREDO-codigo"}}}')]
        tenta(self.a.entrar, FIM)
        self.abrir_entrada()
        tenta(self.a.entrar, FIM)
        for f in tudo:
            tenta(*f)
        for ruim in (OSError("SEGREDO-refresh"), ValueError("Invalid header value b'SEGREDO-acesso'"), (401, b"SEGREDO"), (302, [("Location", "/?SEGREDO")], b""),
                     (500, b"SEGREDO"), (200, b"SEGREDO")):
            self.a.abrir = lambda req, maximo, r=ruim: (_ for _ in ()).throw(r) if isinstance(r, Exception) else r if len(r) == 3 else (r[0], [], r[1])
            for f in tudo:
                tenta(*f)
        self.a.abrir = self.amazon
        self.amazon.revogada = True
        self.hora[0] += A.COOKIES_VALEM * 2
        tenta(self.a.listas)
        tenta(self.a.sair)
        self.assertGreater(len(self.linhas), 20)
        self.assertNotIn("SEGREDO", "\n".join(visto + self.linhas))
        self.assertNotIn("CLIENTE1", "\n".join(visto + self.linhas))


class Falar(Base):
    def setUp(self):
        super().setUp()
        self.entrar()

    def test_aparelhos(self):
        self.assertEqual([(c["id"], c["nome"], c["tipo"], c["online"], c["grupos"], c["membros"]) for c in self.a.aparelhos()], [
            (COZINHA, "Alexa da Cozinha", "tela", True, [TODAS], []), (SALA, "Alexa da Sala", "caixa", True, [TODAS], []),
            (QUARTO, "Alexa do Quarto", "caixa", False, [], []), (TODAS, "Casa toda", "grupo", True, [], [SALA, COZINHA])])

    def test_falar_numa(self):
        self.assertEqual(self.a.falar("Jantar & sobremesa <já>", SALA), {"para": [SALA], "fora": []})
        no, = self.falado()
        c = no["operationPayload"]
        self.assertEqual((no["type"], c["textToSpeak"], c["locale"], c["customerId"], c["deviceSerialNumber"], c["deviceType"], c["skillId"]),
                         ("Alexa.Speak", "Jantar e sobremesa já", "pt-BR", "CLIENTE1", SALA, "MODELO2", "amzn1.ask.1p.saysomething"))
        self.assertEqual(self.amazon.de("/preview")[0][1], "https://alexa.amazon.com.br/api/behaviors/preview")

    def test_em_todas_e_no_grupo(self):
        self.assertEqual(self.a.falar("oi"), {"para": [SALA, COZINHA], "fora": [QUARTO]})
        no, = self.falado()
        self.assertTrue(no["@type"].endswith("ParallelNode"))
        self.assertEqual([n["operationPayload"]["deviceSerialNumber"] for n in no["nodesToExecute"]], [SALA, COZINHA])
        self.assertEqual(self.a.falar("oi", [TODAS, SALA])["para"], [SALA, COZINHA])  # o grupo vira as caixas, sem repetir
        self.assertEqual(len(self.amazon.de("/api/devices-v2")), 1)      # falas seguidas não leem os aparelhos de novo

    def test_texto_comprido(self):
        frase = "Uma frase inventada para a Ana ouvir na sala. "
        self.a.falar(frase * 12, [SALA])
        textos = [n["operationPayload"]["textToSpeak"] for n in self.falado()]
        self.assertGreater(len(textos), 1)
        self.assertTrue(all(len(t) <= A.MAX_NO and t.endswith(".") for t in textos))
        self.assertEqual(" ".join(textos), (frase * 12).strip())
        self.assertEqual("".join(A._partes("x" * 600)), "x" * 600)
        for texto, erro in (("", A.SEM_TEXTO), (" <> ", A.SEM_TEXTO), ("x" * 1501, A.FALA_LONGA)):
            self.erro(erro, self.a.falar, texto)
            self.erro(erro, self.a.anunciar, texto)

    def test_quem_nao_pode_ouvir(self):
        self.erro("«Alexa do Quarto» está sem internet. Confira a tomada e o Wi-Fi.", self.a.falar, "oi", [QUARTO])
        self.erro(A.SUMIU, self.a.falar, "oi", ["OUTRA"])
        self.erro(A.ESCOLHA, self.a.falar, "oi", [])
        self.amazon.caixas[0]["online"] = self.amazon.caixas[1]["online"] = False
        self.hora[0] += 61
        self.erro(A.NENHUMA, self.a.falar, "oi")
        self.assertEqual(self.amazon.de("/preview"), [])
        self.amazon.caixas[2]["online"] = True                           # voltou: não espera a lista vencer
        self.hora[0] += 5
        self.assertEqual(self.a.falar("oi", [QUARTO])["para"], [QUARTO])

    def test_anunciar(self):
        self.assertEqual(self.a.anunciar("O almoço está pronto")["para"], [SALA, COZINHA])
        no, = self.falado()
        c = no["operationPayload"]
        self.assertEqual((no["type"], c["expireAfter"], c["skillId"]), ("AlexaAnnouncement", "PT5S", "amzn1.ask.1p.routines.messaging"))
        self.assertEqual(c["content"][0], {"locale": "pt-BR", "display": {"title": "CorrerIA", "body": "O almoço está pronto"},
                                           "speak": {"type": "text", "value": "O almoço está pronto"}})
        self.assertEqual(c["target"]["devices"], [{"deviceSerialNumber": SALA, "deviceTypeId": "MODELO2"}, {"deviceSerialNumber": COZINHA, "deviceTypeId": "MODELO1"}])

    def test_tocar(self):
        self.assertEqual(self.a.tocar(MP3 + "?a=1&b='2", [SALA])["para"], [SALA])
        no, = self.falado()
        self.assertEqual((no["type"], no["operationPayload"]["textToSpeak"]),
                         ("Alexa.Speak", f"<audio src='{MP3}?a=1&amp;b=&#x27;2' />"))
        self.assertNotIn("casa.exemplo", "\n".join(self.linhas))
        self.erro(A.AUDIO_LONGO, self.a.tocar, MP3 + "x" * 250)

    def test_tocar_so_da_internet(self):
        for ruim in ("", None, "http://casa.exemplo.com/a.mp3", "https://192.168.0.10/a.mp3", "https://127.0.0.1/a.mp3", "https://localhost/a.mp3",
                     "https://homeassistant.local:8123/a.mp3", "https://servidor/a.mp3", "https://ana:x@" + "exemplo.com/a.mp3", "https://[::1]/a.mp3",
                     "https://casa.exemplo.com/a b.mp3", "file:///a.mp3", "https://[x", "https://casa.exemplo.com:porta/a.mp3"):
            self.erro(A.AUDIO_FORA, self.a.tocar, ruim)
        self.assertEqual(self.amazon.pedidos, [])


class Listas(Base):
    def setUp(self):
        super().setUp()
        self.entrar()

    def test_listas(self):
        self.assertEqual(self.a.listas(), [
            {"id": "L/1", "nome": "Lista de compras", "tipo": "compras", "abertos": 1}, {"id": "L2", "nome": "Afazeres", "tipo": "tarefas", "abertos": None},
            {"id": "L3", "nome": "Churrasco", "tipo": "outra", "abertos": None}])
        _, url, cab, _ = self.amazon.de("lists/fetch")[0]
        self.assertEqual(url, "https://www.amazon.com.br/alexashoppinglists/api/v2/lists/fetch")
        self.assertEqual(json.loads(cab["x-amzn-as-metadata"])["localeInfo"], {"marketplaceId": "BR", "localeId": "pt_BR", "marketplaceObfuscatedId": "A2Q3Y263D00KWC"})
        self.assertIn("session-token=", cab["cookie"])

    def test_itens_em_paginas(self):
        self.assertEqual([(i["id"], i["feito"]) for i in self.a.itens("tarefas")], [("t1", True), ("t2", False), ("t3", False)])
        self.assertEqual(self.a.itens("L/1"), [{"id": "i 1", "texto": "Leite", "feito": False, "versao": 3}])
        self.assertIn("/lists/L%2F1/items/fetch", self.amazon.pedidos[-1][1])
        self.amazon.forca["items/fetch"] = [(200, b'{"itemInfoList": [], "nextToken": "a"}')] * 2
        self.assertEqual(self.a.itens("L2"), [])                         # o mesmo código de página duas vezes não vira volta sem fim
        self.erro(A.SEM_LISTA, self.a.itens, "SUMIU")
        self.erro(A.SEM_LISTA, self.a.itens, "")

    def test_por(self):
        self.assertEqual(self.a.por("compras", "  Pão \n de  forma "), {"id": "n1", "texto": "Pão de forma", "feito": False, "versao": 1})
        self.assertEqual(self.amazon.listas["L/1"][-1]["itemName"], "Pão de forma")
        self.erro(A.ITEM_VAZIO, self.a.por, "compras", " ")
        self.erro(A.ITEM_LONGO, self.a.por, "compras", "x" * 257)
        self.amazon.forca["/items"] = [(200, b"{}"), (200, b'{"failures": [{"itemName": "Sal"}]}')]
        self.assertIsNone(self.a.por("compras", "Sal"))
        self.erro(A.NAO_FEZ, self.a.por, "compras", "Sal")

    def test_marcar_renomear_apagar(self):
        self.a.marcar("compras", "i 1")
        self.assertEqual((self.amazon.listas["L/1"][0]["itemStatus"], self.amazon.pedidos[-1][1][-21:]), ("COMPLETE", "items/i%201?version=3"))
        self.a.marcar("compras", "i 1", False)                           # a versão mudou: é lida de novo
        self.a.renomear("compras", "i 1", "Leite integral")
        self.assertEqual(self.a.itens("compras"), [{"id": "i 1", "texto": "Leite integral", "feito": False, "versao": 6}])
        self.a.apagar("compras", "i 1")
        self.assertEqual(self.a.itens("compras"), [])
        for f, a in ((self.a.marcar, ()), (self.a.renomear, ("x",)), (self.a.apagar, ())):
            self.erro(A.SEM_ITEM, f, "compras", "i 1", *a)

    def test_mudou_ao_mesmo_tempo(self):
        self.amazon.forca["?version="] = [(409, b""), (404, b"")]
        self.erro(A.MUDOU, self.a.marcar, "compras", "i 1")
        self.erro(A.SEM_ITEM, self.a.apagar, "compras", "i 1")


class Avisos(Base):
    def setUp(self):
        super().setUp()
        self.entrar()
        ms = AGORA * 1000
        self.amazon.avisos = [
            {"id": "A1", "type": "Alarm", "status": "ON", "deviceSerialNumber": SALA, "alarmLabel": None, "recurringPattern": "XXXX-WD", "originalDate": "2026-12-01", "originalTime": "07:00:00.000"},
            {"id": "A2", "type": "MusicAlarm", "status": "OFF", "deviceSerialNumber": SALA, "originalDate": "2026-12-27", "originalTime": "08:30:00.000"},
            {"id": "R1", "type": "Reminder", "status": "ON", "deviceSerialNumber": COZINHA, "reminderLabel": "Remédio do Beto", "alarmTime": ms + 7200000},
            {"id": "T1", "type": "Timer", "status": "ON", "deviceSerialNumber": COZINHA, "timerLabel": "Bolo", "triggerTime": ms + 600500},
            {"id": "T2", "type": "Timer", "status": "PAUSED", "deviceSerialNumber": COZINHA, "triggerTime": 0, "remainingTime": 90000},
            {"id": "X", "type": "Outro"}, None]

    def test_avisos(self):
        v = {a["id"]: a for a in self.a.avisos()}
        self.assertEqual(list(v), ["T1", "R1", "A1", "A2", "T2"])
        self.assertEqual(v["A1"], {"id": "A1", "tipo": "alarme", "nome": "", "aparelho": SALA, "quando": "2026-12-29T07:00:00", "hora": "07:00",
                                   "repete": [0, 1, 2, 3, 4], "ligado": True, "restam": None})
        self.assertEqual((v["A2"]["ligado"], v["A2"]["quando"], v["A2"]["hora"], v["A2"]["repete"]), (False, None, "08:30", []))
        self.assertEqual((v["R1"]["tipo"], v["R1"]["nome"], v["R1"]["quando"]), ("lembrete", "Remédio do Beto", "2026-12-28T12:00:00"))
        self.assertEqual((v["T1"]["tipo"], v["T1"]["quando"], v["T2"]["restam"], v["T2"]["quando"]), ("timer", "2026-12-28T10:10:00", 90, None))
        self.assertIn("Mozilla/5.0", self.amazon.de("/api/notifications")[0][2]["user-agent"])  # com o do aplicativo ela pede para esperar

    def test_repeticoes(self):
        for n, dias in (({}, []), ({"recurringPattern": "P1D"}, list(range(7))), ({"recurringPattern": "XXXX-WE"}, [5, 6]), ({"recurringPattern": "XXXX-WXX-7"}, [6]),
                        ({"rRuleData": {"recurrenceRules": ["FREQ=WEEKLY;BYDAY=FR,MO;"]}}, [0, 4]), ({"rRuleData": {"byWeekDays": ["TU"]}}, [1]),
                        ({"rRuleData": {"recurrenceRules": ["FREQ=DAILY;BYHOUR=6"]}}, list(range(7))), ({"rRuleData": {"recurrenceRules": ["FREQ=MONTHLY"]}}, None),
                        ({"recurringPattern": "NOVO"}, None), ({"rRuleData": None, "recurringPattern": None}, [])):
            self.assertEqual(A._dias(n), dias, n)
        self.amazon.avisos = [{"id": "E", "type": "Alarm", "originalTime": "torto", "originalDate": 5}, {"id": "F", "type": "Reminder", "alarmTime": "x", "status": "ON"}]
        self.assertEqual([(a["quando"], a["hora"]) for a in self.a.avisos()], [(None, None)] * 2)

    def test_criar_alarme(self):
        self.a.criar_alarme(SALA, "2026-12-28T18:30")
        self.a.criar_alarme(SALA, datetime.datetime(2026, 12, 28, 7, 0), range(7))      # hoje já passou: começa amanhã
        self.a.criar_alarme(SALA, "2026-12-28T07:00", [0, 2])
        metodo, url, cab, _ = self.amazon.de("/v1/alerts/alarms")[0]
        self.assertEqual((metodo, url), ("POST", "https://na-api-alexa.amazon.com/v1/alerts/alarms"))
        self.assertNotIn("cookie", cab)
        d = [json.loads(p[3]) for p in self.amazon.de("/v1/alerts/alarms")]
        self.assertEqual(d[0], {"trigger": {"scheduledTime": "2026-12-28T18:30:00"}, "extensions": [], "endpointId": f"{SALA}@MODELO2"})
        self.assertEqual(d[1]["trigger"], {"scheduledTime": "2026-12-29T07:00:00", "recurrence": {"freq": "DAILY", "interval": 1}})
        self.assertEqual(d[2]["trigger"], {"scheduledTime": "2026-12-30T07:00:00", "recurrence": {"freq": "WEEKLY", "byDay": ["MO", "WE"], "interval": 1}})
        self.assertEqual(len(self.amazon.de("/api/endpoints")), 1)
        self.erro(A.JA_PASSOU, self.a.criar_alarme, SALA, "2026-12-28T09:00")
        self.erro(A.SO_UMA, self.a.criar_alarme, TODAS, "2026-12-29T09:00")
        self.erro(A.SUMIU, self.a.criar_alarme, "OUTRA", "2026-12-29T09:00")
        for ruim in (("amanhã",), (None,), ("2026-12-29T09:00", [7]), ("2026-12-29T09:00", "x")):
            self.erro(A.HORA_RUIM, self.a.criar_alarme, SALA, *ruim)

    def test_apagar_aviso(self):
        self.a.apagar_aviso("T1")
        metodo, url, _, corpo = self.amazon.pedidos[-1]
        self.assertEqual((metodo, url, json.loads(corpo)["timerLabel"]), ("DELETE", "https://alexa.amazon.com.br/api/notifications/T1", "Bolo"))
        self.assertNotIn("T1", [a["id"] for a in self.a.avisos()])
        self.erro(A.SEM_AVISO, self.a.apagar_aviso, "T1")


class Rede(unittest.TestCase):
    """O _abrir de verdade, num servidor deste computador."""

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
            st, cab, corpo = A._abrir(urllib.request.Request(base + "/vai"), 100)
            self.assertEqual((st, corpo), (302, b"/vai"))                # não vai atrás do redirecionamento
            self.assertEqual([v for k, v in cab if k.lower() == "set-cookie"], ["a=1", "csrf=2"])
            self.assertEqual(A._abrir(urllib.request.Request(base + "/nao"), 2)[::2], (401, b"/na"))
        finally:
            s.shutdown()
            s.server_close()
        with self.assertRaises(A.ErroAlexa) as c:
            A._abrir(urllib.request.Request(base), 100)
        self.assertEqual(str(c.exception), A.SEM_RESPOSTA)


if __name__ == "__main__":
    unittest.main()
