"""O servidor de verdade (app/server.py) num processo, contra lojas falsas: página, estado, config,
integrações (chaves nunca voltam para a página), Mercado Livre, código de barras, correção e acesso."""
import json
import os
import re
import socket
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request

import facade
from support import APP, CEP, HOUSE_STORES, VOCAB_NAMES, FakeStores, ean13, clean, free_port, prod, server


def machine_ip():
    """Um endereço desta máquina que não é o 127.0.0.1 (para testar o acesso de fora do Home Assistant), ou None."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip if not ip.startswith("127.") else None
    except OSError:
        return None


class Server(unittest.TestCase):
    allow_all = True

    @classmethod
    def setUpClass(cls):
        cls.stores = FakeStores().__enter__()
        cls.stores.default_ml_categories()
        cls.stores.catalog["giassi"] = [prod("Coxinha da Asa de Frango Resfriada Kg", 21.90, "Açougue/Aves", "kg", 1, ean13("789000000001"))]
        cls.stores.off["7896004000855"] = {"product_name": "Biscoito Recheado", "brands": "Bauducco", "quantity": "140 g"}
        # vocabulário para a correção: gravado antes de o servidor subir
        S, cls.folder, _ = server()
        S.learn_names(VOCAB_NAMES)
        S.write_vocab()
        S.write_json(S.SITE_STORES, HOUSE_STORES)  # o servidor de verdade lê do banco
        cls.port = free_port()
        env = dict(os.environ, OFERTAS_DATA=cls.folder, OFERTAS_PORT=str(cls.port), OFERTAS_MEDIA=os.path.join(cls.folder, "media"), OFERTAS_SHARE=os.path.join(cls.folder, "share"),
                   OFERTAS_HA_API="http://127.0.0.1:9/api", OFERTAS_HA_WS="ws://127.0.0.1:9/websocket", SUPERVISOR_TOKEN="", **cls.stores.env())
        if cls.allow_all:
            env["OFERTAS_ALLOW_ALL"] = "1"
        else:
            env.pop("OFERTAS_ALLOW_ALL", None)
        cls.log = open(os.path.join(cls.folder, "servidor.log"), "w")
        cls.proc = subprocess.Popen([sys.executable, os.path.join(APP, "server.py")], env=env, stdout=cls.log, stderr=subprocess.STDOUT)
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", cls.port), 0.2).close()
                break
            except OSError:
                time.sleep(0.1)
        else:
            raise RuntimeError("o servidor não subiu")

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(10)
        cls.log.close()
        cls.stores.__exit__()
        clean(cls.folder)

    def asks(self, method, full_path, body=None, host="127.0.0.1", raw=None):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        req = urllib.request.Request(f"http://{host}:{self.port}{full_path}", data=data, method=method,
                                     headers={"Content-Type": "application/json"} if data is not None else {})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                kind, data = r.headers.get("Content-Type", ""), r.read()
                if kind.startswith("application/json"):
                    return r.status, json.loads(data.decode("utf-8"))
                return r.status, data.decode("utf-8") if kind.startswith("text/") else data
        except urllib.error.HTTPError as e:
            txt = e.read().decode("utf-8")
            try:
                return e.code, json.loads(txt)
            except ValueError:
                return e.code, txt


class Page(Server):
    def test_pagina_e_fontes(self):
        st, html = self.asks("GET", "/")
        self.assertEqual(st, 200)
        self.assertIn("<title>EconomIA</title>", html)
        self.assertNotIn("fonts.googleapis", html, "no add-on as fontes vão embutidas")
        st, source = self.asks("GET", "/fonts/barlow-400.woff")
        self.assertEqual(st, 200)
        self.assertEqual(source[:4], b"wOFF")

    def test_mais_e_um_menu(self):
        """Mais é um menu (Casa, Lojas, Reposição, Configurações e Sobre por último); as abas são só as de Configurações, e nenhum
        texto da página ou do servidor manda para o caminho antigo (Mais › Integrações, Mais › Opções)."""
        st, html = self.asks("GET", "/")
        self.assertEqual(st, 200)
        menu = re.search(r'<nav id="more-menu" aria-label="Mais">(.*?)</nav>', html, re.S).group(1)
        self.assertEqual(re.findall(r'data-mais="(\w+)"', menu), ["lojas", "reposicao", "combustivel", "graficos", "relatorio", "config", "sobre"])
        self.assertEqual(re.findall(r'<span class="mb"><b>([^<]+)</b>', menu), ["Lojas", "Reposição", "Combustíveis", "Qual sai mais em conta?", "Gráficos", "Relatório", "Configurações", "Sobre"], "o Qual sai mais em conta? abre uma janela, e não uma tela")
        self.assertEqual(menu.count('class="h-ic"'), 8, "cada linha com o ícone no quadradinho")
        self.assertEqual(menu.count('class="chev"'), 8, "e a seta")
        tabs = re.search(r'<div class="more-tab-row" id="more-tabs" role="tablist" aria-label="Seções de Configurações">(.*?)</div>', html, re.S).group(1)
        # A aba Casa
        self.assertEqual(re.findall(r'data-aba="(\w+)"', tabs), ["integracoes", "casa", "dados", "aparencia", "opcoes"])
        self.assertNotIn('data-mais="casa"', html)
        self.assertNotIn('id="maisFim"', html)
        server_txt = facade.source(APP)
        for stale in ("Mais › Integrações", "Mais › Opções", "Mais → IA do Home Assistant", "Mais → Lojas", "Salve o CEP em Mais antes"):
            self.assertNotIn(stale, html, stale)
            self.assertNotIn(stale, server_txt, stale)

    def test_rota_que_nao_existe(self):
        st, _d = self.asks("GET", "/api/nao-existe")
        self.assertEqual(st, 404)

    def test_estado_inicial(self):
        st, d = self.asks("GET", "/api/estado")
        self.assertEqual(st, 200)
        for k in ("config", "ofertas", "busca", "sync", "uso_ia"):
            self.assertIn(k, d)


class Config(Server):
    def test_grava_e_conta_a_revisao(self):
        st, d = self.asks("PUT", "/api/config", {"rev": 0, "cep": CEP, "lista": [{"produto": "Leite", "compras": []}]})
        self.assertEqual(st, 200)
        rev = d["config"]["rev"]
        st, d = self.asks("PUT", "/api/config", {"rev": rev, "cep": CEP, "lista": [{"produto": "Leite", "similares": True, "ean": "7891000100103"}]})
        self.assertEqual(d["config"]["rev"], rev + 1)
        st, e = self.asks("GET", "/api/estado")
        self.assertEqual(e["config"]["lista"][0], {"produto": "Leite", "similares": True, "ean": "7891000100103"}, "campos novos do item ficam")

    def test_corpo_invalido(self):
        st, d = self.asks("PUT", "/api/config", raw=b"{quebrado")
        self.assertEqual(st, 400)
        st, d = self.asks("PUT", "/api/config", raw=b"[1, 2]")
        self.assertEqual(st, 400)
        st, d = self.asks("PUT", "/api/config", raw=b"")
        self.assertEqual((st, d), (400, {"erro": "O pedido veio vazio."}), "1.94.13: o corpo vazio é 400")


class Integrations(Server):
    def test_chaves_nunca_voltam(self):
        self.asks("PUT", "/api/integracoes", {"shopee": {"app_id": "18300000001", "secret": "senha-shopee-secreta"}})
        self.asks("PUT", "/api/integracoes", {"brave": {"key": "chave-brave-secreta"}})
        self.asks("PUT", "/api/integracoes", {"ml": {"app_id": "123456", "secret": "segredo-ml", "url_retorno": "https://www.google.com"}})
        st, d = self.asks("GET", "/api/integracoes")
        txt = json.dumps(d)
        for secret in ("senha-shopee-secreta", "chave-brave-secreta", "segredo-ml"):
            self.assertNotIn(secret, txt)
        self.assertTrue(d["shopee"]["tem_senha"])
        self.assertTrue(d["brave"]["tem_chave"])
        self.assertTrue(d["ml"]["tem_senha"])
        _st, e = self.asks("GET", "/api/estado")
        self.assertNotIn("senha-shopee-secreta", json.dumps(e))
        mode = os.stat(os.path.join(self.folder, "segredos.json")).st_mode & 0o777
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(mode, 0o600, "segredos.json só para o dono")

    def test_shopee_sem_app_id(self):
        st, _d = self.asks("PUT", "/api/integracoes", {"shopee": {"app_id": "", "secret": "x"}})
        self.assertEqual(st, 400)

    def test_mercado_livre_do_comeco_ao_fim(self):
        st, d = self.asks("PUT", "/api/integracoes", {"ml": {"app_id": "12a3456", "secret": " segredo-ml ", "url_retorno": "http://inseguro"}})
        self.assertEqual(st, 400, "URL de retorno precisa de https")
        st, d = self.asks("PUT", "/api/integracoes", {"ml": {"app_id": "12a3456", "secret": " segredo-ml ", "url_retorno": "https://www.google.com"}})
        self.assertEqual(st, 200)
        self.assertEqual(d["ml"]["app_id"], "123456", "só os dígitos do App ID")
        self.assertFalse(d["ml"]["conectado"])
        self.assertIn("client_id=123456", d["ml"]["autorizar"])
        st, d = self.asks("POST", "/api/integracoes/ml/conectar", {"codigo": "https://www.google.com/?code=TG-errado"})
        self.assertEqual(st, 400)
        self.assertFalse(d["ok"])
        st, d = self.asks("POST", "/api/integracoes/ml/conectar", {"codigo": "https://www.google.com/?code=TG-abc123"})
        self.assertEqual(st, 200)
        self.assertTrue(d["ok"])
        self.assertIn("Carnes Bovinas", d["msg"])
        st, d = self.asks("GET", "/api/integracoes")
        self.assertTrue(d["ml"]["conectado"])
        self.assertNotIn("tok-", json.dumps(d), "o acesso também não volta")
        # salvar de novo sem mudar nada mantém a autorização; trocar a URL pede outra
        st, d = self.asks("PUT", "/api/integracoes", {"ml": {"app_id": "123456", "secret": "", "url_retorno": "https://www.google.com"}})
        self.assertTrue(d["ml"]["conectado"])
        st, d = self.asks("PUT", "/api/integracoes", {"ml": {"app_id": "123456", "secret": "", "url_retorno": "https://outro.exemplo.com"}})
        self.assertFalse(d["ml"]["conectado"])
        st, d = self.asks("POST", "/api/integracoes/testar", {"servico": "ml"})
        self.assertFalse(d["ok"])
        self.asks("PUT", "/api/integracoes", {"ml": None})
        st, d = self.asks("GET", "/api/integracoes")
        self.assertEqual(d["ml"]["app_id"], "")


class CodeAndFix(Server):
    def test_produto_por_codigo(self):
        self.asks("PUT", "/api/config", {"rev": 99, "cep": CEP, "lista": []})
        st, d = self.asks("GET", "/api/produto-por-codigo?ean=" + ean13("789000000001"))
        self.assertEqual((d["ok"], d["fonte"], d["preco"]), (True, "Giassi", 21.9))
        st, d = self.asks("GET", "/api/produto-por-codigo?ean=7896004000855")
        self.assertEqual((d["ok"], d["fonte"]), (True, "Open Food Facts"))
        _st, d = self.asks("GET", "/api/produto-por-codigo?ean=123")
        self.assertFalse(d["ok"])

    def test_corrigir(self):
        st, d = self.asks("GET", "/api/corrigir?texto=" + urllib.parse.quote("Álcool de lompeza"))
        self.assertEqual(d["texto"], "Álcool de limpeza")
        end = " perfumado com fragrância de lavanda" * 4
        self.assertEqual(self.asks("GET", "/api/corrigir?texto=" + urllib.parse.quote("Álcool de lompeza" + end))[1]["texto"], "Álcool de limpeza" + end, "o nome inteiro, também o comprido")
        st, d = self.asks("GET", "/api/corrigir?texto=Leite")
        self.assertIsNone(d["texto"])
        _st, d = self.asks("GET", "/api/corrigir")
        self.assertIsNone(d["texto"])


@unittest.skipUnless(machine_ip(), "esta máquina não tem outro endereço além do 127.0.0.1")
class Access(Server):
    allow_all = False

    def test_so_pelo_home_assistant(self):
        st, d = self.asks("GET", "/api/estado", host=machine_ip())
        self.assertEqual(st, 403)
        self.assertIn("Home Assistant", d["erro"])
        st, d = self.asks("GET", "/api/estado")
        self.assertEqual(st, 200, "o ingress (e o 127.0.0.1) entram")


import urllib.parse  # noqa: E402

if __name__ == "__main__":
    unittest.main()
