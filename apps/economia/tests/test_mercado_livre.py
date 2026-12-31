"""Previsor de categorias do Mercado Livre: autorização, renovação do acesso, erros, limites, cache e o filtro."""
import time
import unittest

from support import FakeStores, clean, server


class Base(unittest.TestCase):
    def setUp(self):
        self.stores = FakeStores().__enter__()
        self.stores.default_ml_categories()
        self.S, self.folder, self.log = server(self.stores.env())

    def tearDown(self):
        self.stores.__exit__()
        clean(self.folder)

    def configures(self, **more):
        sec = self.S.secret_keys()
        sec["ml"] = dict({"app_id": "123456", "secret": "segredo-ml", "url_retorno": "https://www.google.com"}, **more)
        self.S.write_secrets(sec)

    def connects(self):
        self.configures()
        self.S.ml_connect("https://www.google.com/?code=TG-abc123&state=x")


class Authorization(Base):
    def test_endereco_de_autorizar(self):
        self.configures()
        u = self.S.ml_authorize_url()
        self.assertTrue(u.startswith(self.stores.base + "/ml-auth?"))
        self.assertIn("response_type=code", u)
        self.assertIn("client_id=123456", u)
        self.assertIn("redirect_uri=https%3A%2F%2Fwww.google.com", u)
        self.assertIsNone(self.S.ml_authorize_url({"app_id": "1"}), "sem URL de retorno não dá para autorizar")

    def test_conectar_pelo_endereco_ou_so_pelo_codigo(self):
        S = self.S
        self.configures()
        self.assertFalse(S.is_ml_enabled())
        S.ml_connect("TG-abc123")
        self.assertTrue(S.is_ml_enabled())
        c = S.ml_conf()
        self.assertEqual((c["access_token"], c["refresh_token"]), ("tok-1", "r-1"))
        self.assertGreater(c["expira"], time.time() + 3600)

    def test_codigo_errado_ou_faltando_dados(self):
        S = self.S
        self.configures()
        with self.assertRaises(S.SearchError) as e:
            S.ml_connect("https://www.google.com/?code=TG-errado")
        self.assertIn("Autorize de novo", str(e.exception))
        with self.assertRaises(S.SearchError):
            S.ml_connect("lixo com espaço")
        self.configures(secret="")
        with self.assertRaises(S.SearchError) as e:
            S.ml_connect("TG-abc123")
        self.assertIn("Salve antes", str(e.exception))

    def test_chave_secreta_errada(self):
        S = self.S
        self.configures(secret="outra")
        with self.assertRaises(S.SearchError) as e:
            S.ml_connect("TG-abc123")
        self.assertIn("App ID ou a chave secreta", str(e.exception))


class Renewal(Base):
    def test_renova_quando_vence_e_guarda_o_refresh_novo(self):
        S = self.S
        self.connects()
        sec = S.secret_keys()
        sec["ml"]["expira"] = 0
        S.write_secrets(sec)
        self.assertEqual(S.ml_token(), "tok-2")
        self.assertEqual(S.ml_conf()["refresh_token"], "r-2", "o Mercado Livre troca o refresh_token a cada uso")
        self.assertEqual(S.ml_token(), "tok-2", "ainda válido: não pede outro")
        self.assertEqual(len(self.stores.requests_of("/ml/oauth/token")), 2)

    def test_a_chave_apagada_durante_a_renovacao_nao_volta(self):
        S = self.S
        self.connects()
        sec = S.secret_keys()
        sec["ml"]["expira"] = 0
        S.write_secrets(sec)
        for_real = S.ml_request

        def deleted_meanwhile(*a, **k):
            answer = for_real(*a, **k)
            S.write_secrets({k: v for k, v in S.secret_keys().items() if k != "ml"})
            return answer
        S.ml_request = deleted_meanwhile
        with self.assertRaisesRegex(S.SearchError, "As chaves do Mercado Livre mudaram agora"):
            S.ml_token()
        self.assertNotIn("ml", S.secret_keys(), "quem apagou, apagou: o acesso novo voltava para o arquivo das chaves")

    def test_autorizacao_revogada_apaga_o_acesso(self):
        S = self.S
        self.connects()
        sec = S.secret_keys()
        sec["ml"].update(expira=0, refresh_token="r-revogado")
        S.write_secrets(sec)
        with self.assertRaises(S.SearchError):
            S.ml_token()
        self.assertFalse(S.is_ml_enabled())
        self.assertNotIn("refresh_token", S.ml_conf())
        self.assertEqual(S.ml_conf()["app_id"], "123456", "o App ID continua")


class Forecaster(Base):
    def test_previsao_guardada(self):
        S = self.S
        self.connects()
        p = S.ml_predict("Carne moída bovina")
        self.assertEqual(p, [{"d": "MLB-BEEF", "c": "MLB3", "n": "Carnes Bovinas"}])
        S.ml_predict("CARNE MOÍDA   bovina")
        self.assertEqual(len(self.stores.requests_of("domain_discovery")), 1, "o mesmo nome (normalizado) vem do cache")
        S.write_ml()
        S2, _, _ = server(dict(self.stores.env(), OFERTAS_DATA=self.folder))
        self.assertEqual(S2.ml_predict("Carne moída bovina"), p, "o cache fica em categorias_ml.json")

    def test_sem_conexao_nao_pergunta(self):
        self.assertIsNone(self.S.ml_predict("Leite"))
        self.assertEqual(self.S.check_ml("Leite", ["Leite Tirol"]), [None])

    def test_limite_por_hora(self):
        S = self.S
        self.connects()
        S.ML_PER_HOUR = 2
        self.assertIsNotNone(S.ml_predict("a1"))
        self.assertIsNotNone(S.ml_predict("a2"))
        self.assertIsNone(S.ml_predict("a3"), "passou do limite da hora: fica para depois")

    def test_429_pausa_dez_minutos(self):
        S = self.S
        self.connects()
        self.stores.ml["status_previsor"] = 429
        self.assertEqual(S.check_ml("Carne moída", ["Hambúrguer"]), [None])
        self.assertIn("esperar", S._ml["erro"])
        self.stores.ml["status_previsor"] = 200
        self.assertIsNone(S.ml_predict("outra coisa"), "pausado")
        self.assertGreater(S._ml["pausa"], time.time() + 500)

    def test_the_wait_is_the_one_it_asks_for(self):
        S = self.S
        S._ml["recusas"] = 0
        self.assertEqual([S._wait_after_429({}) for _ in range(8)], [600, 1200, 2400, 4800, 9600, 19200, 21600, 21600], "cada recusa seguida, o dobro, até 6 horas")
        self.assertEqual(S._wait_after_429({"Retry-After": "90"}), 90)
        self.assertEqual(S._wait_after_429({"Retry-After": "999999"}), 21600)
        self.assertEqual([S._wait_text(x) for x in (20, 90, 600, 3600, 21600)], ["1 minuto", "2 minutos", "10 minutos", "1 hora", "6 horas"])
        self.connects()
        self.assertIsNotNone(S.ml_predict("Leite"))
        self.assertEqual(S._ml["recusas"], 0, "respondeu: a conta recomeça")

    def test_testar(self):
        S = self.S
        self.assertFalse(S.testar_ml()["ok"])
        self.configures()
        r = S.testar_ml()
        self.assertFalse(r["ok"])
        self.assertIn("Falta autorizar", r["msg"])
        S.ml_connect("TG-abc123")
        r = S.testar_ml()
        self.assertTrue(r["ok"])
        self.assertIn("carne moída → Carnes Bovinas; hambúrguer → Hambúrgueres", r["msg"])


class Filter(Base):
    def cands(self, *names):
        return [{"nome": n, "ean": ""} for n in names]

    def test_tira_outra_categoria_quando_confirma_uma(self):
        S = self.S
        self.connects()
        c = self.cands("Carne Moída Bovina de Primeira Kg", "Almôndega de Carne Moída 500g", "Produto Desconhecido")
        self.assertEqual([x["nome"] for x in S.filter_ml("Carne moída bovina de primeira", c)],
                         ["Carne Moída Bovina de Primeira Kg", "Produto Desconhecido"], "sem resposta do previsor, fica")
        self.assertTrue(any("outra categoria" in m for m in self.log))

    def test_nao_confirmando_nenhum_nada_sai(self):
        S = self.S
        self.connects()
        c = self.cands("Almôndega de Carne Moída 500g", "Hambúrguer Bovino")
        self.assertEqual(S.filter_ml("Carne moída bovina", c), c)

    def test_codigo_de_barras_conhecido_nunca_sai(self):
        S = self.S
        self.connects()
        S.store_matched("Carne moída bovina", ["7891000100103"])
        c = [{"nome": "Carne Moída Bovina Kg", "ean": ""}, {"nome": "Hambúrguer da casa", "ean": "7891000100103"}]
        self.assertEqual(S.filter_ml("Carne moída bovina", c), c)

    def test_ou_vale_a_categoria_de_qualquer_lado(self):
        S = self.S
        self.connects()
        c = self.cands("Coxinha da Asa Kg", "Hambúrguer Bovino", "Carne Moída Kg")
        self.assertEqual([x["nome"] for x in S.filter_ml("Coxinha da asa ou carne moída", c)], ["Coxinha da Asa Kg", "Carne Moída Kg"])

    def test_desligado_nao_filtra_nem_pergunta(self):
        S = self.S
        c = self.cands("Hambúrguer Bovino")
        self.assertEqual(S.filter_ml("Carne moída", c), c)
        self.assertFalse(self.stores.requests_of("domain_discovery"))

    def test_montar_item_passa_pelo_filtro(self):
        S = self.S
        self.connects()
        ent, _ = S.build_item("Carne moída bovina", {"Loja": [
            {"nome": "Carne Moída Bovina Kg", "preco": 39.9, "tam": (1, "kg"), "link": "a", "ean": ""},
            {"nome": "Almôndega de Carne Moída 1kg", "preco": 25.0, "tam": (1, "kg"), "link": "b", "ean": ""}]})
        self.assertEqual([p["preco"] for p in ent["precos"]], [39.9], "a almôndega mais barata não vira o preço da carne")


if __name__ == "__main__":
    unittest.main()


class Errors(Base):
    """O que o Mercado Livre pode responder de estranho: erro sem JSON, erro com mensagem, acesso sem token, item sem
    categoria conhecida, falha qualquer no meio do filtro e o teste que quebra."""
    PATH = "/ml/sites/MLB/domain_discovery/search"

    def test_erro_com_e_sem_mensagem(self):
        S = self.S
        self.connects()
        self.stores.pages[self.PATH] = (500, "<html>fora do ar</html>", "text/html")
        self.assertEqual(S.testar_ml(), {"ok": False, "msg": "O Mercado Livre não respondeu. Tente de novo."})
        self.stores.pages[self.PATH] = (503, '{"message": "Serviço em manutenção"}', "application/json")
        self.assertEqual(S.testar_ml(), {"ok": False, "msg": "O Mercado Livre não respondeu. Tente de novo."})
        self.assertIn("O Mercado Livre não respondeu. Tente de novo. (erro 503: Serviço em manutenção)", self.log, "1.144.0: o código só no Registro")
        self.assertTrue(S.ml_conf().get("refresh_token"), "um erro do servidor deles não tira a autorização")
        self.stores.pages[self.PATH] = (200, "[]", "application/json")
        self.assertEqual(S.testar_ml(), {"ok": True, "msg": "Conectado. Teste: carne moída → ?; hambúrguer → ?."}, "sem resposta: ?")

    def test_teste_que_quebra(self):
        S = self.S
        self.connects()
        S.ml_token = lambda: (_ for _ in ()).throw(RuntimeError("disco cheio"))
        self.assertEqual(S.testar_ml(), {"ok": False, "msg": "Não consegui testar agora. Tente de novo."})

    def test_acesso_sem_token(self):
        S = self.S
        self.configures()
        for d in (None, [], {"refresh_token": "r"}):
            with self.assertRaisesRegex(S.SearchError, "não devolveu o acesso"):
                S.ml_store_token(d)
        S.ml_store_token({"access_token": "a", "expires_in": 60})
        c = S.secret_keys()["ml"]
        self.assertEqual(c["access_token"], "a")
        self.assertGreater(c["expira"], time.time() + 290, "no mínimo 10 minutos, menos a margem de 5")

    def test_item_sem_categoria_conhecida_nao_filtra(self):
        S = self.S
        self.connects()
        self.assertEqual(S.ml_predict("   "), [], "nome vazio: nada a perguntar")
        self.assertEqual(S.check_ml("Vela aromática", ["Vela Lavanda", "Hambúrguer"]), [None, None], "o item não tem categoria: não dá para saber")
        self.assertEqual(S.check_ml("Carne", []), [])

    def test_falha_qualquer_no_filtro(self):
        S = self.S
        self.connects()
        S.ml_predict = lambda t: (_ for _ in ()).throw(KeyError("d"))
        c = [{"nome": "Hambúrguer"}]
        self.assertEqual(S.filter_ml("Carne moída", c), c)
        self.assertTrue(any("Mercado Livre (categorias): 'd'" in m for m in self.log))

    def test_cache_com_mais_de_8000_fica_com_os_recentes(self):
        S = self.S
        c = S.cache_ml()
        for i in range(8003):
            c[f"k{i}"] = {"p": [], "em": f"2026-01-01T{i:06d}"}
        S._ml["mudou"] = True
        S.write_ml()
        d = S.read_json(S.ML_CATEGORIES)
        self.assertEqual(len(d), 8000)
        self.assertFalse({"k0", "k1", "k2"} & set(d), "os 3 mais antigos saem")
        self.assertFalse(S._ml["mudou"])
