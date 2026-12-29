"""O Kindle de cada pessoa (kindle.py), com a Amazon de mentira: entrar com o endereço colado, os cookies trocados pelo código do aparelho, os livros
recentes, a posição (nos dois formatos de livro), os erros, e o livro do Kindle casado com o título da casa."""
import json
import os
import sys
import unittest
import unittest.mock as mock
import urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))
from data import tables  # noqa: E402
from integrations import kindle as K  # noqa: E402

FIM = "https://www.amazon.com/ap/maplanding?openid.mode=id_res&openid.oa2.authorization_code=ANcodigoinventado"
CASA = "https://ler.amazon.com.br"


class Amazon:
    """A Amazon de mentira: guarda os pedidos e responde pela primeira regra que casa com o endereço."""

    def __init__(self):
        self.pedidos, self.muda = [], {}
        self.ult = {"B0INVENTA1": (500, 1766800000000), "B0INVENTA2": (90, 1766700000000)}

    def __call__(self, metodo, url, cab, corpo):
        self.pedidos.append((metodo, url, cab, (corpo or b"").decode()))
        for trecho, r in self.muda.items():
            if trecho in url:
                r = r.pop(0) if isinstance(r, list) and r else r
                if isinstance(r, Exception):
                    raise r
                if r:
                    return r
        return self.normal(url, corpo)

    def normal(self, url, corpo):
        j = lambda v, st=200: (st, "", json.dumps(v).encode())
        if url.endswith("/auth/register"):
            return j({"response": {"success": {"tokens": {"bearer": {"refresh_token": "Atnr|renova-inventado", "access_token": "Atna|x"},
                                                          "mac_dms": {"device_private_key": "NAO-GUARDAR"}}, "extensions": {"customer_info": {"given_name": "Ana"}}}}})
        if url.endswith("/ap/exchangetoken/cookies"):
            return j({"response": {"tokens": {"cookies": {".amazon.com.br": [{"Name": "session-id", "Value": "135-1"}, {"Name": "at-acbbr", "Value": '"Atza|abc"'},
                                                                             {"Name": "ruim", "Value": "a;b"}], ".amazon.com": [{"Name": "outro", "Value": "1"}]}}}})
        if url.endswith("/auth/token"):
            return j({"access_token": "Atna|novo"})
        if url.endswith("/auth/deregister"):
            return j({})
        if "/kindle-library/search" in url:
            return j({"itemsList": [
                {"asin": "B0INVENTA1", "title": "O farol inventado (Trilogia do Mar Livro 1)", "authors": ["Souza, Clara:Lima, Davi"], "percentageRead": 0},
                {"asin": "B0INVENTA2", "title": "Receitas de mentira: 100 pratos", "authors": ["Prado, Rui"], "percentageRead": 12},
                {"asin": "../ruim", "title": "não vale"}]})
        if "/service/mobile/reader/startReading" in url:
            asin = url.split("asin=")[1][:10]
            pos, em = self.ult[asin]
            return j({"lastPageReadData": {"position": pos, "syncTime": em, "deviceName": "Kindle da Ana"}, "metadataUrl": f"https://k4wyjmetadata.s3.amazonaws.com/{asin}.jsonp"})
        if "amazonaws.com" in url:
            return 200, "", b'loadMetadata({"startPosition": 0, "endPosition": 1000});'
        if "/?asin=" in url:
            return 200, "", b'<html><script>var deviceToken = {"deviceName":"x","deviceSessionToken":"token-do-leitor"};</script></html>'
        raise AssertionError(url)


class Kindle(unittest.TestCase):
    def setUp(self):
        self.a, self.antes = Amazon(), K.ABRIR
        K.ABRIR = self.a
        self.addCleanup(setattr, K, "ABRIR", self.antes)

    def sessao(self):
        return K.conectar(K.entrar("br", agora=1000)[1], FIM, agora=1100)

    def erro(self, tipo, faz):
        with self.assertRaises(K.ErroKindle) as e:
            faz()
        self.assertEqual(e.exception.tipo, tipo, str(e.exception))
        return str(e.exception)

    def test_entrar(self):
        url, p = K.entrar("br", agora=1000)
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        self.assertTrue(url.startswith("https://www.amazon.com/ap/signin?"))
        self.assertEqual(q["openid.oa2.code_challenge_method"], ["S256"])
        self.assertNotIn(p["verificador"], url)
        self.assertNotEqual(K.entrar("br")[1]["serie"], p["serie"])
        self.erro("dados", lambda: K.entrar("xx"))
        s = K.conectar(p, FIM, agora=1100)
        self.assertEqual((s["conta"], s["renovar"], s["pais"]), ("Ana", "Atnr|renova-inventado", "br"))
        self.assertNotIn("NAO-GUARDAR", json.dumps(s))
        self.assertIn('"authorization_code": "ANcodigoinventado"', self.a.pedidos[0][3])

    def test_the_versions_of_the_table(self):
        new = {**tables.amazon(), "aparelho": "A1EXEMPLO1234", "versao": "9.8.7.0", "ios": "30.1", "kindle": "30000100"}
        with mock.patch.object(tables, "amazon", lambda: new):
            K.ler(self.sessao(), lambda x: x["asin"] == "B0INVENTA1", agora=2000)
        sent = json.loads(self.a.pedidos[0][3])["registration_data"]
        self.assertEqual((sent["app_version"], sent["device_type"], sent["os_version"]), ("9.8.7.0", "A1EXEMPLO1234", "30.1"))
        self.assertEqual(self.a.pedidos[0][2]["User-Agent"], "AmazonWebView/Amazon Alexa/9.8.7.0/iOS/30.1/iPhone")
        self.assertIn("clientVersion=30000100", next(u for _, u, _, _ in self.a.pedidos if "startReading" in u))

    def test_o_que_foi_colado_nao_vale(self):
        p = K.entrar("br", agora=1000)[1]
        for t in ("", "oi", "https://www.amazon.com/ap/maplanding", "https://x/?openid.oa2.authorization_code=a%0Ab"):
            self.assertIn("Cole o endereço", self.erro("dados", lambda t=t: K.conectar(p, t, agora=1100)))
        self.assertIn("Toque em Entrar", self.erro("dados", lambda: K.conectar(p, FIM, agora=9000)))
        self.assertIn("Toque em Entrar", self.erro("dados", lambda: K.conectar(None, FIM)))
        self.assertEqual(self.a.pedidos, [])
        self.a.muda = {"/auth/register": (400, "", b'{"response": {"error": {"code": "InvalidValue"}}}')}
        self.assertIn("não vale mais", self.erro("dados", lambda: K.conectar(p, FIM, agora=1100)))
        self.a.muda = {"/auth/register": (200, "", b'{"response": {"success": {"tokens": {}}}}')}
        self.erro("mudou", lambda: K.conectar(p, FIM, agora=1100))

    def test_ler_a_posicao(self):
        livros, s = K.ler(self.sessao(), lambda x: x["asin"] == "B0INVENTA1", agora=2000)
        self.assertEqual([(x["asin"], x["pct"]) for x in livros], [("B0INVENTA1", 50.0), ("B0INVENTA2", 12.0)])
        self.assertEqual(livros[0]["autores"], ["Clara Souza", "Davi Lima"])
        self.assertTrue(livros[0]["em"].startswith("2025-12-27T"))
        self.assertEqual(s["cookies"], {"session-id": "135-1", "at-acbbr": "Atza|abc"})
        self.assertEqual(s["tamanhos"], {"B0INVENTA1": [0, 1000]})
        lidos = [u for _, u, _, _ in self.a.pedidos if "startReading" in u]
        self.assertEqual(len(lidos), 1, "só pede a posição do que está na casa")
        for _, u, cab, _ in self.a.pedidos:
            if "amazonaws" in u:
                self.assertNotIn("Cookie", cab, "o arquivo do tamanho não recebe a conta")
            if "startReading" in u:
                self.assertEqual(cab["x-adp-session-token"], "token-do-leitor")
        # de novo: os cookies e o tamanho já guardados servem
        n = len(self.a.pedidos)
        K.ler(s, lambda x: x["asin"] == "B0INVENTA1", agora=2100)
        self.assertEqual([u.split("?")[0] for _, u, _, _ in self.a.pedidos[n:]], [CASA + "/kindle-library/search", CASA + "/", CASA + "/service/mobile/reader/startReading"])
        # quatro dias depois, cookies novos
        n = len(self.a.pedidos)
        K.ler(s, lambda _: False, agora=2000 + 5 * 86400)
        self.assertIn("exchangetoken", self.a.pedidos[n][1])

    def test_livro_de_formato_novo(self):
        self.a.muda = {"startReading": (200, "", b'{"metadataUrl": "https://malvado.example/x"}'),
                       "/?asin=": (200, "", b'var deviceToken = {"deviceSessionToken":"t1"}; x="{\\x22mostRecentPositionRead\\x22:300,\\x22endReadingPosition\\x22:{\\x22position\\x22:1200}}"')}
        livros, _ = K.ler(self.sessao(), lambda x: x["asin"] == "B0INVENTA1", agora=2000)
        self.assertEqual(livros[0]["pct"], 25.0)
        self.assertFalse([u for _, u, _, _ in self.a.pedidos if "malvado" in u], "só busca o tamanho nos endereços da Amazon")

    def test_cookies_recusados_antes_da_hora(self):
        s = {**self.sessao(), "cookies": {"session-id": "velho"}, "cookies_em": 1900}
        entrar = (302, "https://www.amazon.com.br/ap/signin?x", b"")
        self.a.muda = {"/kindle-library/search": [entrar, None]}
        livros, s2 = K.ler(s, lambda _: False, agora=2000)
        self.assertEqual((len(livros), s2["cookies"]["session-id"], s2["cookies_em"]), (2, "135-1", 2000))
        self.a.muda = {"/kindle-library/search": entrar}
        self.assertEqual(self.erro("sessao", lambda: K.ler(s, agora=2000)), K.DE_NOVO)

    def test_erros(self):
        s = self.sessao()
        self.a.muda = {"exchangetoken": (400, "", b"{}"), "/auth/token": (400, "", b'{"error": "invalid_grant"}')}
        self.erro("sessao", lambda: K.ler(s, agora=2000))
        self.a.muda = {"exchangetoken": (400, "", b"{}")}
        self.erro("rede", lambda: K.ler(s, agora=2000))
        for r, tipo in (((503, "", b""), "rede"), ((429, "", b""), "rede"), (TimeoutError(), "rede"), ((200, "", b"<html>robot</html>"), "mudou"), ((403, "", b""), "sessao")):
            self.a.muda = {"/kindle-library/search": r}
            self.erro(tipo, lambda: K.ler(s, agora=2000))
        self.a.muda = {"/?asin=": (200, "", b"<html></html>")}
        self.erro("mudou", lambda: K.ler(s, agora=2000))
        self.a.muda = {"startReading": (404, "", b"")}
        self.erro("mudou", lambda: K.ler(s, agora=2000))

    def test_sair(self):
        s = self.sessao()
        self.assertTrue(K.sair(s))
        self.assertEqual(self.a.pedidos[-1][2]["Authorization"], "Bearer Atna|novo")
        self.a.muda = {"/auth/token": (400, "", b'{"error": "invalid_grant"}')}
        self.assertFalse(K.sair(s))

    def test_mesmo_livro(self):
        t = {"nome": "O farol inventado", "autores": ["Clara Souza"]}
        k = {"nome": "O Farol Inventado (Trilogia do Mar Livro 1)", "autores": ["Clara Souza", "Davi Lima"]}
        self.assertTrue(K.mesmo(k, t))
        self.assertTrue(K.mesmo({**k, "autores": []}, t))
        self.assertFalse(K.mesmo({**k, "autores": ["Rui Prado"]}, t), "o mesmo nome de outro autor")
        self.assertFalse(K.mesmo({"nome": "Farol: o começo", "autores": []}, {"nome": "Farol", "autores": []}), "uma palavra só, sem autor, não basta")
        self.assertFalse(K.mesmo({"nome": "", "autores": []}, t))
        self.assertEqual([K.pagina(50.0, 321), K.pagina(100, 321), K.pagina(50, None), K.pagina(None, 321)], [160, 321, None, None])


if __name__ == "__main__":
    unittest.main()
