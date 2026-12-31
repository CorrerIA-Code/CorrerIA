"""O servidor: as bibliotecas das lojas, o menor preço e o Grátis na Epic. Tudo pelas lojas de mentira (tests/fake_stores.py): jogos, pessoas e
chaves inventados; nada sai daqui."""
import base64
import hashlib
import json
import os
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
import unittest.mock as mock
from urllib.parse import parse_qs, urlparse

from tests import support, fake_stores as F
from tests.support import S

LJ, PR, LIBRARY, R = S.LJ, S.PR, S.LIBRARY, S.R
TODAY = datetime(2026, 11, 24, 10, 0)


class Base(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()
        S.store_igdb(support.IGDB_ID, support.IGDB_SECRET)
        S.STORES_JOB.clear()
        S.PRICES_JOB["ativo"] = False
        S.NOTICES.sent.clear()
        self.f = F.Fake().enable(self)
        self.addCleanup(self.no_threads, threading.active_count())  # antes de desligar as lojas de mentira
        self.logs = []
        p = mock.patch.object(S, "log", side_effect=lambda *a: self.logs.append(" ".join(map(str, a))))
        p.start()
        self.addCleanup(p.stop)

    def ask_for(self, method, route, body=None, hdr=None):
        return support.ask_for(self.base, method, route, body, hdr)

    def loop(self):
        """Uma volta do laço, com as lojas e o Kindle parados: só os avisos."""
        class End(Exception):
            pass
        with mock.patch.object(S, "stores_round"), mock.patch.object(S, "kindle_round"), mock.patch("time.sleep", side_effect=[None, End]), self.assertRaises(End):
            S.stores_loop()

    def adjust(self, **a):
        st, r = self.ask_for("POST", "/api/ajustes", a)
        self.assertEqual(st, 200, r)
        return r["ajustes"]

    def no_threads(self, before):
        """Nenhuma thread das lojas passa para o próximo teste (lá, sem as lojas de mentira, ela sairia para a internet)."""
        for _ in range(500):
            if threading.active_count() <= before and not S.STORES_JOB and not S.PRICES_JOB["ativo"]:
                return
            time.sleep(0.01)

    def wait(self):
        for _ in range(400):
            if not S.STORES_JOB and not S.PRICES_JOB["ativo"]:
                return
            time.sleep(0.01)
        self.fail("a thread das lojas não terminou")

    def connect(self, profile=F.VANITY, key=F.STEAM_KEY):
        self.adjust(loja_steam=True)
        st, r = self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": "steam", "campos": {"chave": key, "perfil": profile}})
        self.wait()
        return st, r

    def tool(self, name, args=None):
        self.adjust(correria=True)
        hdr = {"Authorization": "Bearer " + S.CORRERIA.key()}
        st, r = self.ask_for("POST", "/api/integracao/ferramentas", {"nome": name, "argumentos": args or {}}, hdr=hdr)
        self.assertEqual(st, 200, r)
        return r["texto"]

    def tool_names(self):
        self.adjust(correria=True)
        return [f["nome"] for f in self.ask_for("GET", "/api/integracao/ferramentas", hdr={"Authorization": "Bearer " + S.CORRERIA.key()})[1]["ferramentas"]]

    def steam(self):
        return next(x for x in self.ask_for("GET", "/api/lojas")[1]["lojas"] if x["id"] == "steam")

    def connect_store(self, store, code="", **other_items):
        """Liga e conecta uma loja com o que a pessoa colou (o código, o endereço do fim ou, na Ubisoft, o e-mail)."""
        self.adjust(**{"loja_" + store: True})
        st, r = self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": store, "campos": dict(other_items, codigo=code)})
        self.wait()
        return st, r

    def store(self, k):
        return next(x for x in self.ask_for("GET", "/api/lojas")[1]["lojas"] if x["id"] == k)

    @staticmethod
    def file(p):
        with open(p, encoding="utf-8") as f:
            return f.read()


class TestDisabled(Base):
    def test_de_inicio_tudo_desligado_e_nada_chama_as_lojas(self):
        aj = self.ask_for("GET", "/api/estado")[1]["ajustes"]
        self.assertEqual((aj["loja_steam"], aj["precos"], aj["gratis"], aj["pre_cada"], aj["pre_hora"], aj["pre_aviso"], aj["gra_aviso"]),
                         (False, False, False, 1, "10:00", False, False))
        self.assertEqual(self.steam()["ligada"], False)
        S.stores_round(TODAY + timedelta(days=3))
        self.assertEqual((S.prices_check(), S.free_refresh()), ([], []))
        S.store_sync("steam")
        st, r = self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": "steam", "campos": {"chave": F.STEAM_KEY, "perfil": F.VANITY}})
        self.assertEqual(st, 400)
        self.assertIn("ligue em Configurações", r["erro"])
        self.assertEqual(self.ask_for("POST", "/api/precos", {"acao": "conferir"})[0], 400)
        self.assertEqual(self.f.calls, [], "desligado não chama nada de fora")
        self.assertEqual({"biblioteca", "precos"} & set(self.tool_names()), set(), "sem as ferramentas")
        b = self.ask_for("GET", "/api/biblioteca")[1]
        self.assertEqual((b["jogos"], b["desejos"]), ([], []))

    def test_desligar_os_jogos_desliga_as_lojas(self):
        self.connect()
        self.adjust(precos=True, gratis=True)
        self.assertTrue(R.enabled_stores(S.read()))
        self.adjust(tipos={"filme": True, "serie": True, "jogo": False, "livro": True})
        d = S.read()
        self.assertEqual((R.enabled_stores(d), R.prices_enabled(d), R.free_enabled(d)), ([], False, False))
        n = len(self.f.calls)
        S.stores_round(TODAY + timedelta(days=3))
        self.assertEqual(len(self.f.calls), n)

    def test_loja_desconhecida_e_acao_errada(self):
        for body in ({"acao": "conectar", "loja": "outra"}, {"acao": "nada"}, {"acao": "desconectar", "loja": "outra"}):
            self.assertEqual(self.ask_for("POST", "/api/lojas", body)[0], 400, body)
        self.assertEqual(self.ask_for("POST", "/api/biblioteca", {"acao": "nada"})[0], 400)
        self.assertEqual(self.ask_for("POST", "/api/precos", {"acao": "nada"})[0], 400)
        self.adjust(loja_steam=True)
        st, r = self.ask_for("POST", "/api/lojas", {"acao": "entrar", "loja": "steam"})
        self.assertEqual(st, 400)
        self.assertIn("não tem página", r["erro"])


class TestSteam(Base):
    def test_conectar_pelo_apelido_traz_a_biblioteca(self):
        st, r = self.connect(profile=f"https://steamcommunity.com/id/{F.VANITY}/")
        self.assertEqual(st, 200, r)
        s = self.steam()
        self.assertEqual((s["conectada"], s["conta"], s["fim"], s["jogos"], s["desejos"], s["erro"]), (True, "Ana", "••••0F0F", 4, 2, ""))
        b = self.ask_for("GET", "/api/biblioteca")[1]
        by = {j["nome"]: j for j in b["jogos"]}
        self.assertEqual(sorted(by), ["Coral Runner", "Rio de Pedra", "Torre do Relógio", "Ventos de Sal"], "sem o ™")
        river = by["Rio de Pedra"]
        self.assertEqual((river["lojas"], river["min"], river["ult"], river["conq"], river["appid"]), (["steam"], 754, "2026-11-20", [10, 40], 900001))
        self.assertEqual((by["Ventos de Sal"]["min"], by["Ventos de Sal"]["ult"]), (0, ""))
        self.assertEqual([j["nome"] for j in b["jogos"]][:2], ["Torre do Relógio", "Rio de Pedra"], "o jogado por último primeiro")
        des = {w["nome"]: w for w in b["desejos"]}
        self.assertEqual(des["Ilha dos Ventos"]["preco"], {"valor": 19.99, "moeda": "BRL", "corte": 75})
        self.assertEqual(des["Farol Distante"]["k"], "d:farol distante")

    def test_conectar_pelo_numero_e_pelo_endereco_do_perfil(self):
        for profile in (F.STEAMID, f"https://steamcommunity.com/profiles/{F.STEAMID}"):
            self.assertEqual(self.connect(profile=profile)[0], 200, profile)
        self.assertEqual(self.steam()["conta"], "Ana")

    def test_o_que_foi_colado_errado(self):
        cases = [({"chave": "curta", "perfil": F.VANITY}, "32 letras"), ({"chave": F.STEAM_KEY, "perfil": ""}, "Cole o endereço"),
                 ({"chave": F.STEAM_KEY, "perfil": "https://steamcommunity.com/profiles/123"}, "não é de um perfil"),
                 ({"chave": F.STEAM_KEY, "perfil": "outro_nome"}, "Não achei"), ({"chave": "1A" * 16, "perfil": F.VANITY}, "não vale mais")]
        self.adjust(loja_steam=True)
        for fields, msg in cases:
            st, r = self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": "steam", "campos": fields})
            self.assertEqual(st, 400, fields)
            self.assertIn(msg, r["erro"])
        self.assertFalse(self.steam()["conectada"])

    def test_a_chave_nunca_volta_nem_vai_para_o_registro(self):
        self.connect()
        everything = json.dumps([self.ask_for("GET", r)[1] for r in ("/api/estado", "/api/lojas", "/api/biblioteca", "/api/precos")], ensure_ascii=False)
        self.assertNotIn(F.STEAM_KEY, everything)
        self.assertNotIn(F.STEAM_KEY, "\n".join(self.logs))
        self.assertIn("Steam: conectada.", self.logs)
        with open(S.STORES_FILE, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["steam"]["chave"], F.STEAM_KEY, "só no /data")
        self.assertEqual(LJ.end(""), "")
        self.assertEqual(LJ.end("abcdefgh1234"), "••••1234")

    @unittest.skipIf(os.name == "nt", "no Windows o arquivo não tem o modo 600")
    def test_os_arquivos_das_lojas_so_o_app_le(self):
        self.connect()
        self.adjust(precos=True)
        S.prices_check()
        for file in (S.STORES_FILE, S.DATABASE.file, S.PRICES_FILE):
            self.assertEqual(os.stat(file).st_mode & 0o777, 0o600, file)

    def test_a_sessao_que_acabou_pede_para_entrar_de_novo(self):
        self.connect()
        self.f.failure["steam"] = 403
        S.store_sync("steam")
        s = self.steam()
        self.assertEqual((s["conectada"], s["conta"], s["tipo"]), (False, "Ana", "sessao"))
        self.assertEqual(s["erro"], "A chave da Steam não vale mais. Ponha de novo.")
        with open(S.STORES_FILE, encoding="utf-8") as f:
            self.assertNotIn("chave", json.load(f)["steam"], "a chave que não vale é esquecida")
        self.assertEqual(len(self.ask_for("GET", "/api/biblioteca")[1]["jogos"]), 4, "os jogos lidos continuam")
        n = len(self.f.calls)
        S.stores_round(TODAY + timedelta(days=3))
        self.assertEqual(len(self.f.calls), n, "sem sessão, o laço não chama")

    def test_a_loja_que_mudou_o_acesso_nao_derruba_o_resto(self):
        self.connect()
        self.adjust(precos=True, gratis=True)
        self.f.changed.add("steam")
        S.store_sync("steam")
        s = self.steam()
        self.assertEqual((s["conectada"], s["tipo"], s["erro"]), (True, "mudou", "A Steam mudou o acesso. O resto continua funcionando."))
        S.prices_check()
        S.free_refresh()
        p = self.ask_for("GET", "/api/precos")[1]
        self.assertEqual((p["erro"], len(p["gratis"]["itens"])), ("", 2))
        self.assertTrue(p["jogos"])

    def test_perfil_fechado_e_loja_fora_do_ar(self):
        self.adjust(loja_steam=True)
        self.f.private_item = True
        st, r = self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": "steam", "campos": {"chave": F.STEAM_KEY, "perfil": F.VANITY}})
        self.assertEqual(st, 400)
        self.assertIn("Detalhes do jogo", r["erro"])
        self.f.private_item = False
        self.connect()
        for status, msg in ((500, "não respondeu"), (429, "esperar")):
            self.f.failure["steam"] = status
            S.store_sync("steam")
            self.assertIn(msg, self.steam()["erro"])
            self.assertTrue(self.steam()["conectada"])

    def test_conquistas_so_dos_que_mudaram(self):
        self.connect()
        conq = [u for _, u in self.f.calls if "GetPlayerAchievements" in u]
        self.assertEqual(len(conq), 3, "os jogados (o que nunca foi jogado fica de fora)")
        S.store_sync("steam")
        self.assertEqual(len([u for _, u in self.f.calls if "GetPlayerAchievements" in u]), 3, "nada mudou: nada de novo")
        self.assertEqual(self.ask_for("GET", "/api/biblioteca")[1]["jogos"][1]["conq"], [10, 40], "do cache")

    def test_desconectar_e_ler_de_novo(self):
        self.connect()
        st, r = self.ask_for("POST", "/api/lojas", {"acao": "atualizar", "loja": "steam"})
        self.wait()
        self.assertEqual(st, 200)
        S.STORES_JOB["steam"] = True
        self.assertFalse(S.store_refresh("steam"), "já está lendo")
        S.STORES_JOB.clear()
        st, r = self.ask_for("POST", "/api/lojas", {"acao": "desconectar", "loja": "steam"})
        self.assertEqual((st, r["lojas"][0]["conectada"], r["lojas"][0]["jogos"]), (200, False, 0))
        S.store_sync("steam")
        self.assertEqual(self.steam()["jogos"], 0)

    def test_o_laco_le_uma_vez_por_dia(self):
        self.connect()
        n = len(self.f.calls)
        S.stores_round(TODAY + timedelta(hours=2))
        self.wait()
        self.assertEqual(len(self.f.calls), n)
        S.stores_round(TODAY + timedelta(hours=21))
        self.wait()
        self.assertGreater(len(self.f.calls), n)

    def test_a_thread_que_cai_diz_no_registro(self):
        self.connect()
        with mock.patch.dict(LJ.STORES["steam"], {"sinc": mock.Mock(side_effect=RuntimeError("quebrou"))}):
            S.STORES_JOB["steam"] = True
            S.store_sync_safe("steam")
        self.assertIn("Steam: quebrou", self.logs)
        self.assertNotIn("steam", S.STORES_JOB)


class TestLibrary(Base):
    def test_juntar_as_lojas_tira_os_repetidos(self):
        by = {"steam": [LJ.game(1, "Rio de Pedra™", 60, "2026-11-01", None, 900001), LJ.game(2, "Coral Runner", 10, "", None, 900002)],
               "epic": [LJ.game("e1", "Rio de Pedra — Edição Definitiva", 30, "2026-11-10"), LJ.game("e2", "Coral Runner Deluxe Edition", None)],
               "gog": [LJ.game("g1", "Outro Nome", 5, "", None, 900002)]}
        js = LIBRARY.do_merge(by, [{"id": "t1", "tipo": "jogo", "nome": "Coral Runner", "situacao": "quero", "jogando": True}], ["steam", "epic", "gog"])
        self.assertEqual(len(js), 2)
        river, coral = js
        self.assertEqual((river["nome"], river["lojas"], river["min"], river["ult"]), ("Rio de Pedra", ["steam", "epic"], 90, "2026-11-10"))
        self.assertEqual((coral["lojas"], coral["tid"], coral["sit"]), (["steam", "epic", "gog"], "t1", "jogando"), "pelo número da Steam também")
        self.assertEqual(LIBRARY.hours_txt(None), "")
        text = LIBRARY.text(js, [], "coral", "")
        self.assertIn("Coral Runner", text)
        self.assertNotIn("Rio de Pedra", text)

    def test_o_que_ja_esta_na_lista_aparece_assim(self):
        tower = S.add({"tipo": "jogo", "igdb": 701, "situacao": "visto"}, "person.ana")["titulo"]
        self.connect()
        b = self.ask_for("GET", "/api/biblioteca")[1]
        t = next(j for j in b["jogos"] if j["nome"] == "Torre do Relógio")
        self.assertEqual((t["tid"], t["sit"]), (tower["id"], "visto"))
        self.assertEqual([j["sit"] for j in b["jogos"] if j["nome"] != "Torre do Relógio"], ["", "", ""], "nada entra sozinho")
        self.assertEqual(len(S.read()["titulos"]), 1)

    def test_por_na_lista_jogando_quero_e_jogado(self):
        self.connect()
        st, r = self.ask_for("POST", "/api/biblioteca", {"acao": "mover", "k": "rio de pedra", "para": "jogando"}, {"X-Remote-User-Id": "u-ana"})
        self.assertEqual(st, 200, r)
        t = next(t for t in S.read()["titulos"] if t["nome"] == "Rio de Pedra")
        self.assertEqual((t["situacao"], t["jogando"], t["igdb"], t["quem"]), ("quero", True, 709, ["person.ana"]))
        self.ask_for("POST", "/api/biblioteca", {"acao": "mover", "k": "rio de pedra", "para": "visto"})
        t = next(t for t in S.read()["titulos"] if t["nome"] == "Rio de Pedra")
        self.assertEqual((t["situacao"], t["jogando"]), ("visto", False))
        self.assertEqual(len(S.read()["titulos"]), 1, "o mesmo, não um novo")
        st, r = self.ask_for("POST", "/api/biblioteca", {"acao": "mover", "k": "d:farol distante", "para": "quero"})
        self.assertEqual(st, 200, r)
        t = next(t for t in S.read()["titulos"] if t["nome"] == "Farol Distante")
        self.assertEqual((t["situacao"], t["jogando"]), ("quero", False))

    def test_por_na_lista_quando_nao_da(self):
        self.connect()
        cases = [({"k": "rio de pedra", "para": "lixo"}, "quero, jogando"), ({"k": "sumiu", "para": "quero"}, "não está mais"),
                 ({"k": "ventos de sal", "para": "quero"}, "Não achei «Ventos de Sal»")]
        for body, msg in cases:
            st, r = self.ask_for("POST", "/api/biblioteca", dict(body, acao="mover"))
            self.assertEqual(st, 400, body)
            self.assertIn(msg, r["erro"])
        self.adjust(historico=False)
        st, r = self.ask_for("POST", "/api/biblioteca", {"acao": "mover", "k": "rio de pedra", "para": "visto"})
        self.assertEqual(st, 400)
        S.store_igdb("", "")
        st, r = self.ask_for("POST", "/api/biblioteca", {"acao": "mover", "k": "rio de pedra", "para": "quero"})
        self.assertEqual(st, 400)
        self.assertIn("conta do IGDB", r["erro"])

    def test_a_ferramenta_biblioteca(self):
        self.connect()
        self.assertIn("biblioteca", self.tool_names())
        txt = self.tool("biblioteca", {"busca": "rio"})
        self.assertIn("Rio de Pedra", txt)
        self.assertNotIn("Coral Runner", txt)
        self.assertIn("Coral Runner", self.tool("biblioteca", {"loja": "steam"}))


class TestPlaying(Base):
    def test_jogando_so_no_jogo_em_quero(self):
        t = S.add({"tipo": "jogo", "igdb": 701, "situacao": "quero"}, "person.ana")["titulo"]
        self.assertFalse(t["jogando"])
        S.change_title({"acao": "mudar", "id": t["id"], "campos": {"jogando": True}})
        self.assertTrue(R.playing(next(x for x in S.read()["titulos"] if x["id"] == t["id"])))
        S.change_title({"acao": "mudar", "id": t["id"], "campos": {"situacao": "visto"}})
        x = next(x for x in S.read()["titulos"] if x["id"] == t["id"])
        self.assertEqual((x["situacao"], x["jogando"]), ("visto", False))
        S.change_title({"acao": "mudar", "id": t["id"], "campos": {"jogando": True}})
        x = next(x for x in S.read()["titulos"] if x["id"] == t["id"])
        self.assertEqual((x["situacao"], x["jogando"]), ("quero", True), "Jogando num Jogado volta para a lista")
        S.store_key(support.KEY)
        f = S.add({"tipo": "filme", "tmdb": 101}, "person.ana")["titulo"]
        with self.assertRaises(ValueError):
            S.change_title({"acao": "mudar", "id": f["id"], "campos": {"jogando": True}})
        with self.assertRaises(ValueError):
            S.change_title({"acao": "mudar", "id": t["id"], "campos": {"jogando": "sim"}})

    def test_a_ferramenta_marcar_jogando(self):
        t = S.add({"tipo": "jogo", "igdb": 701, "situacao": "quero"}, "person.ana")["titulo"]
        self.assertIn("jogando", self.tool("marcar", {"titulo": "Torre do Relógio", "jogando": True}))
        x = next(x for x in S.read()["titulos"] if x["id"] == t["id"])
        self.assertTrue(x["jogando"])
        self.assertIn("jogando", self.tool("buscar", {"texto": "Torre"}))


class TestPrices(Base):
    def setUp(self):
        super().setUp()
        S.add({"tipo": "jogo", "igdb": 703, "situacao": "quero"}, "person.ana")  # Torre do Relógio 3
        self.connect()
        self.adjust(precos=True)

    def test_sem_chave_a_cheapshark_em_dolar(self):
        self.assertEqual(S.prices_check(), [("Ilha dos Ventos", mock.ANY)], "a conferência da pessoa também diz")
        p = self.ask_for("GET", "/api/precos")[1]
        self.assertEqual((p["fonte"], p["ultima"]["jogos"], p["ultima"]["promo"]), ("cheapshark", 3, 1))
        island = p["jogos"]["d:ilha dos ventos"]
        self.assertEqual((island["atual"]["valor"], island["atual"]["moeda"], island["atual"]["loja"], island["atual"]["corte"], island["promo"]), (3.99, "USD", "GOG", 80, True))
        self.assertIn("cheapshark.com/redirect?dealID=ilha7", island["atual"]["link"])
        self.assertEqual(p["jogos"]["d:farol distante"]["promo"], False)
        tower = next(k for k, v in p["jogos"].items() if v["nome"] == "Torre do Relógio 3")
        self.assertEqual((p["jogos"][tower]["atual"], p["jogos"][tower]["menor"]["valor"]), (None, 29.99))
        self.assertEqual(S.NOTICES.sent, [], "a conferência da pessoa não avisa")
        self.assertEqual(self.f.called_stores(), {"steam", "cheapshark"}, "sem a chave, nada no IsThereAnyDeal")

    def test_com_a_chave_o_isthereanydeal_em_reais(self):
        st, r = self.ask_for("POST", "/api/lojas", {"acao": "itad", "chave": "curta!"})
        self.assertEqual(st, 400)
        st, r = self.ask_for("POST", "/api/lojas", {"acao": "itad", "chave": F.ITAD_KEY})
        self.assertEqual(r["itad"], {"chave": True, "fim": "••••0000"})
        self.assertNotIn(F.ITAD_KEY, json.dumps(self.ask_for("GET", "/api/estado")[1]))
        S.prices_check()
        p = self.ask_for("GET", "/api/precos")[1]
        self.assertEqual(p["fonte"], "itad")
        island = p["jogos"]["d:ilha dos ventos"]
        self.assertEqual((island["atual"]["valor"], island["atual"]["moeda"], island["atual"]["loja"], island["menor"]["valor"], island["promo"]), (18.0, "BRL", "Loja Sol", 17.0, True))
        self.assertNotIn("cheapshark", {self.f.store(u) for _, u in self.f.calls[-6:]})
        self.f.failure["itad"] = 403
        S.prices_check()
        p = self.ask_for("GET", "/api/precos")[1]
        self.assertEqual(p["erro"], "A chave do IsThereAnyDeal não vale mais. Ponha de novo.")
        self.assertTrue(p["jogos"], "os preços de antes ficam")
        self.ask_for("POST", "/api/lojas", {"acao": "itad", "chave": ""})
        self.assertEqual(self.ask_for("GET", "/api/precos")[1]["erro"], "", "apagar a chave limpa o erro")

    def test_o_aviso_de_promocao_uma_vez_por_queda(self):
        self.adjust(pre_aviso=True, pre_para=["person.ana", "person.beto"])
        S.prices_check(auto=True)
        self.assertEqual(len(S.NOTICES.sent), 1, ("só a Ana tem celular", self.logs, S.prices_read()))
        target, title, msg, _data = S.NOTICES.sent[0]
        self.assertEqual(target, "mobile_app_celular_da_ana")
        self.assertIn("Jogo em promoção", title)
        self.assertIn("Ilha dos Ventos: US$ 3,99 na GOG (−80%)", msg)
        S.prices_check(auto=True)
        self.assertEqual(len(S.NOTICES.sent), 1, "o mesmo preço: sem aviso de novo")
        F.CS_PRICES["5002"]["deals"][0]["price"] = "2.99"
        self.addCleanup(F.CS_PRICES["5002"]["deals"][0].__setitem__, "price", "3.99")
        S.prices_check(auto=True)
        self.assertEqual(len(S.NOTICES.sent), 2, "caiu mais: avisa")
        self.adjust(pre_aviso=False)
        F.CS_PRICES["5002"]["deals"][0]["price"] = "1.99"
        S.prices_check(auto=True)
        self.assertEqual(len(S.NOTICES.sent), 2, "Avisar desligado")

    def test_a_promocao_que_a_pessoa_achou_vai_no_aviso_da_proxima_sozinha(self):
        self.adjust(pre_aviso=True, pre_para=["person.ana"])
        S.prices_check()
        self.assertEqual(S.NOTICES.sent, [], "quem conferiu está vendo")
        S.prices_check(auto=True)
        self.assertEqual([msg for _, _, msg, _ in S.NOTICES.sent], ["• Ilha dos Ventos: US$ 3,99 na GOG (−80%); o menor de todos"])
        S.prices_check()
        S.prices_check(auto=True)
        self.assertEqual(len(S.NOTICES.sent), 1, "um aviso por queda")
        # uma volta que começou na versão de antes, que guardava o nome e o preço
        S._write_json(S.PRICES_FILE, dict(S.prices_read(), entraram=[["Ilha dos Ventos", {"atual": None}], ["Jogo que saiu da lista", {}]]))
        S.prices_check(auto=True)
        self.assertEqual(S.NOTICES.sent[1:], S.NOTICES.sent[:1])

    def test_o_aviso_de_promocao_que_nenhum_celular_recebeu_sai_de_novo(self):
        self.adjust(pre_aviso=True, pre_para=["person.ana"])
        with mock.patch.object(S.NOTICES, "submit", return_value=0):  # o Home Assistant reiniciando
            S.prices_check(auto=True)
            self.loop()
        self.loop()
        self.assertEqual([(target, msg) for target, _t, msg, _d in S.NOTICES.sent], [("mobile_app_celular_da_ana", "• Ilha dos Ventos: US$ 3,99 na GOG (−80%); o menor de todos")])
        self.loop()
        self.assertEqual(len(S.NOTICES.sent), 1, "uma vez só")

    def test_a_promocao_que_acabou_e_o_aviso_velho_nao_saem(self):
        self.adjust(pre_aviso=True, pre_para=["person.ana"])
        deal = F.CS_PRICES["5002"]["deals"][0]
        self.addCleanup(deal.update, dict(deal))
        with mock.patch.object(S.NOTICES, "submit", return_value=0):
            S.prices_check(auto=True)
        deal.update(price="19.99", savings="0")
        S.prices_check()
        self.loop()
        self.assertEqual(S.NOTICES.sent, [], "a promoção acabou enquanto o aviso esperava")
        deal.update(price="2.99", savings="85")
        with mock.patch.object(S.NOTICES, "submit", return_value=0):
            S.prices_check(auto=True)
        with mock.patch.object(S, "now_iso", lambda: "2026-11-28T10:00:00"):
            self.loop()
        self.assertEqual(S.NOTICES.sent, [], "depois de 3 dias, já não é novidade")

    def test_conferir_a_cada_e_horario(self):
        self.assertEqual(self.ask_for("POST", "/api/ajustes", {"pre_cada": 366})[0], 400)
        self.adjust(pre_cada=5)  # Qualquer número de dias, de 1 a 365
        self.assertEqual(S.read()["ajustes"]["pre_cada"], 5)
        self.assertEqual(self.ask_for("POST", "/api/ajustes", {"pre_hora": "25:00"})[0], 400)
        self.assertEqual(self.ask_for("POST", "/api/ajustes", {"pre_para": "person.ana"})[0], 400)
        self.adjust(pre_cada=1, pre_hora="09:00")
        n = len(self.f.calls)
        S.stores_round(datetime(2026, 11, 24, 8, 0))
        self.assertEqual(len(self.f.calls), n, "antes do horário")
        S.stores_round(datetime(2026, 11, 24, 9, 30))
        self.assertGreater(len(self.f.calls), n)
        self.assertTrue(self.ask_for("GET", "/api/precos")[1]["ultima"]["at"])
        self.adjust(pre_cada=0)
        n = len(self.f.calls)
        S.stores_round(datetime(2026, 11, 24, 12, 30))
        self.assertEqual(len(self.f.calls), n, "Só quando eu pedir")

    def test_conferir_agora_pela_tela(self):
        st, _r = self.ask_for("POST", "/api/precos", {"acao": "conferir"})
        self.assertEqual(st, 200)
        self.wait()
        self.assertEqual(self.ask_for("GET", "/api/precos")[1]["ultima"]["promo"], 1)
        S.PRICES_JOB["ativo"] = True
        self.assertTrue(self.ask_for("POST", "/api/precos", {"acao": "conferir"})[1]["ativo"])
        S.PRICES_JOB["ativo"] = False
        with mock.patch.object(S, "prices_check", side_effect=RuntimeError("quebrou")):
            S.PRICES_JOB["ativo"] = True
            S.safe_prices()
        self.assertFalse(S.PRICES_JOB["ativo"])
        self.assertIn("Preços: quebrou", self.logs)

    def test_a_conferencia_que_acaba_enquanto_a_tela_le(self):
        """A tela pergunta de novo enquanto há conferência: com os preços de antes e «parada», o resultado não aparecia até abrir a tela outra vez."""
        def ends(read, over):
            def new_one(*a):
                out = read(*a)
                over()  # acabou logo depois desta leitura
                return out
            return new_one
        for read, job, flag, ask in (("prices_read", S.PRICES_JOB, {"ativo": True}, lambda: self.ask_for("GET", "/api/precos")[1]["ativo"]),
                                     ("library_read", S.STORES_JOB, {"steam": True}, lambda: any(x["atualizando"] for x in self.ask_for("GET", "/api/lojas")[1]["lojas"])),
                                     ("news_read_state", S.NEWS_JOB, {"ativo": True}, lambda: S.news_state()["job"]["ativo"])):
            with self.subTest(read), mock.patch.dict(job, flag), mock.patch.object(S, read, ends(getattr(S, read), lambda job=job, flag=flag: job.update(dict.fromkeys(flag, False)))):
                self.assertTrue(ask(), "a tela ainda não viu o que esta conferência trouxe")
                self.assertFalse(ask())

    def test_os_que_a_casa_tem_ou_joga_ficam_de_fora(self):
        S.add({"tipo": "jogo", "igdb": 709, "situacao": "quero"}, "person.ana")  # Rio de Pedra: já tem na Steam
        targets = [a["nome"] for a in S.target_prices(S.read())]
        self.assertEqual(targets, ["Torre do Relógio 3", "Farol Distante", "Ilha dos Ventos"])
        t = next(t for t in S.read()["titulos"] if t["nome"] == "Torre do Relógio 3")
        S.change_title({"acao": "mudar", "id": t["id"], "campos": {"jogando": True}})
        self.assertEqual([a["nome"] for a in S.target_prices(S.read())], ["Farol Distante", "Ilha dos Ventos"])

    def test_a_ferramenta_precos(self):
        S.prices_check()
        self.assertIn("precos", self.tool_names())
        txt = self.tool("precos")
        self.assertIn("Menor preço (CheapShark, em dólar; conferido em 2026-11-24)", txt)
        self.assertLess(txt.index("Ilha dos Ventos"), txt.index("Farol Distante"), "em promoção primeiro")
        self.assertIn("EM PROMOÇÃO", txt)
        self.assertIn("nenhum jogo com «Coral»", self.tool("precos", {"jogo": "Coral"}))
        self.adjust(precos=False)
        self.assertEqual(S.prices_text({}), "")

    def test_a_cheapshark_que_mudou(self):
        self.f.changed.add("cheapshark")
        S.prices_check()
        self.assertEqual(self.ask_for("GET", "/api/precos")[1]["erro"], "A CheapShark mudou o acesso. O resto continua funcionando.")


class TestFree(Base):
    def setUp(self):
        super().setUp()
        self.adjust(gratis=True, gra_aviso=True, gra_para=["person.ana"])

    def wait_free(self):
        for _ in range(400):  # ligar o Grátis na Epic já olha, numa thread
            if S.prices_read()["gratis"].get("em"):
                return
            time.sleep(0.01)
        self.fail("o Grátis na Epic não olhou")

    def test_ligar_ja_olha_os_gratis_de_agora_com_a_data(self):
        self.wait_free()
        g = self.ask_for("GET", "/api/precos")[1]["gratis"]
        color = g["itens"][0]
        self.assertEqual((color["ate"], color["link"]), ("2026-11-28T16:00", "https://store.epicgames.com/pt-BR/p/coral-runner"))
        self.assertEqual(g["itens"][1]["link"], "https://store.epicgames.com/pt-BR/free-games", "o misterioso abre a página dos grátis")
        self.assertEqual(S.NOTICES.sent, [], "a primeira olhada não avisa")
        self.assertIn("Coral Runner (até 28/11)", S.prices_text({}))

    def test_o_novo_gratis_avisa(self):
        self.wait_free()
        today = self.f.today
        ini, end = (today - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z"), (today + timedelta(days=7)).strftime("%Y-%m-%dT16:00:00.000Z")
        self.f.free_of_charge = [{"id": "e-farol", "title": "Farol Distante", "productSlug": "farol-distante",
                          "promotions": {"promotionalOffers": [{"promotionalOffers": [{"startDate": ini, "endDate": end, "discountSetting": {"discountPercentage": 0}}]}]}}]
        self.assertEqual([x["nome"] for x in S.free_refresh()], ["Farol Distante"])
        self.assertEqual(len(S.NOTICES.sent), 1)
        self.assertIn("Grátis na Epic", S.NOTICES.sent[0][1])
        self.assertIn("Farol Distante", S.NOTICES.sent[0][2])
        self.assertEqual(S.free_refresh(), [], "o mesmo: sem aviso")

    def test_o_novo_gratis_que_nenhum_celular_recebeu_sai_de_novo(self):
        self.wait_free()
        today = self.f.today
        ini, end = (today - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z"), (today + timedelta(days=1)).strftime("%Y-%m-%dT16:00:00.000Z")
        self.f.free_of_charge = [{"id": "e-farol", "title": "Farol Distante", "productSlug": "farol-distante",
                          "promotions": {"promotionalOffers": [{"promotionalOffers": [{"startDate": ini, "endDate": end, "discountSetting": {"discountPercentage": 0}}]}]}}]
        with mock.patch.object(S.NOTICES, "submit", return_value=0):
            S.free_refresh()
        with mock.patch.object(S, "now_iso", lambda: (today + timedelta(days=2)).isoformat(timespec="seconds")):
            self.loop()
        self.assertEqual(S.NOTICES.sent, [], "o grátis que já acabou não sai")
        self.loop()
        self.assertEqual([msg for _, _, msg, _ in S.NOTICES.sent], ["• Farol Distante, até 25/11"])
        self.loop()
        self.assertEqual(len(S.NOTICES.sent), 1, "uma vez só")

    def test_a_epic_que_mudou_e_o_laco(self):
        self.wait_free()
        self.f.changed.add("epic_gratis")
        self.assertEqual(S.free_refresh(), [])
        self.assertIn("mudou o acesso", self.ask_for("GET", "/api/precos")[1]["gratis"]["erro"])
        self.f.changed.clear()
        n = len(self.f.calls)
        S.stores_round(TODAY + timedelta(hours=1))
        self.assertEqual(len(self.f.calls), n, "tentou há pouco")
        S.stores_round(TODAY + timedelta(hours=7))
        self.assertEqual(len(self.f.calls), n + 1)

    def test_testar_os_avisos(self):
        st, r = self.ask_for("POST", "/api/precos", {"acao": "testar", "qual": "gra"}, {"X-Remote-User-Id": "u-ana"})
        self.assertEqual((st, r), (200, {"celulares": 1}))
        st, r = self.ask_for("POST", "/api/precos", {"acao": "testar", "qual": "pre"}, {"X-Remote-User-Id": "u-ana"})
        self.assertEqual(st, 400, "o Menor preço desligado")
        self.adjust(precos=True)
        self.assertEqual(self.ask_for("POST", "/api/precos", {"acao": "testar"}, {"X-Remote-User-Id": "u-ana"})[0], 200)
        self.assertIn("celular", self.ask_for("POST", "/api/precos", {"acao": "testar"}, {"X-Remote-User-Id": "u-beto"})[1]["erro"])
        self.assertIn("não está ligada a uma pessoa", self.ask_for("POST", "/api/precos", {"acao": "testar"}, {"X-Remote-User-Id": "u-zzz"})[1]["erro"])
        self.assertEqual(self.ask_for("GET", "/api/novidades/pessoas", hdr={"X-Remote-User-Id": "u-ana"})[0], 200)

    def test_o_correria_ve_e_muda_as_opcoes(self):
        self.assertIn("precos", self.tool_names())
        self.assertIn("gratis_na_epic", self.tool("opcoes"))
        self.tool("mudar_opcoes", {"gratis_na_epic": False, "menor_preco": True})
        aj = S.read()["ajustes"]
        self.assertEqual((aj["gratis"], aj["precos"]), (False, True))


class TestTexts(unittest.TestCase):
    def test_os_nomes_e_os_precos(self):
        self.assertEqual(PR.norm("Ventos de Sal™: Edição Definitiva"), "ventos de sal")
        self.assertEqual(PR.norm("Coral® Runner GOTY Edition"), "coral runner")
        self.assertEqual(PR.money(1234.5, "BRL"), "R$ 1.234,50")
        self.assertEqual(PR.money(3.99, "USD"), "US$ 3,99")
        self.assertTrue(PR.on_promotion({"atual": {"valor": 10.5, "corte": 50}, "menor": {"valor": 10.0}}))
        self.assertFalse(PR.on_promotion({"atual": {"valor": 12, "corte": 50}, "menor": {"valor": 10.0}}))
        self.assertFalse(PR.on_promotion({"atual": {"valor": 10, "corte": 0}, "menor": {"valor": 10.0}}))
        self.assertFalse(PR.on_promotion({"atual": None, "menor": None}))
        self.assertEqual(LJ.url_code("https://exemplo.com/volta?code=abc123&x=1"), "abc123")
        self.assertEqual(LJ.url_code("  abc123 "), "abc123")


class TestModules(unittest.TestCase):
    """As bordas do game_stores.py e do game_prices.py, sem o servidor."""

    def test_o_pedir(self):
        import io
        import urllib.error
        resp = mock.MagicMock()
        resp.__enter__.return_value = mock.Mock(status=200, read=lambda: b'{"a": 1}')
        with mock.patch.object(LJ.urllib.request, "urlopen", return_value=resp) as u:  # sem dono: a loja que não pede chave
            self.assertEqual(LJ._urllib(None, "GET", "https://exemplo.com/x", {}, None, 5), (200, b'{"a": 1}'))
        self.assertEqual(u.call_args[1]["timeout"], 5)
        error = urllib.error.HTTPError("https://exemplo.com/x", 404, "nada", {}, io.BytesIO(b"sem"))
        with mock.patch.object(LJ.urllib.request, "urlopen", side_effect=error):
            self.assertEqual(LJ._urllib(None, "GET", "https://exemplo.com/x", {}, None, 5), (404, b"sem"))
        with mock.patch.object(LJ.urllib.request, "urlopen") as u, self.assertRaises(LJ.StoreError) as e:  # a chave da Steam não vai a outro endereço
            LJ.ask_for("steam", "GET", "https://exemplo.com/?key=segredo")
        self.assertEqual((e.exception.kind, str(e.exception)), ("rede", "A Steam não respondeu. Tente mais tarde."))
        u.assert_not_called()
        seen_items = []

        def fake(method, url, hdr, body, duration):
            seen_items.append(body)
            return 200, b"texto"
        with mock.patch.object(LJ, "ASK_FOR", fake):
            self.assertEqual(LJ.ask_for("steam", "POST", "https://api.steampowered.com", body="a=1", raw=True), b"texto")
            self.assertEqual(seen_items, [b"a=1"])
            with self.assertRaises(LJ.StoreError) as e:
                LJ.ask_for("steam", "GET", "https://api.steampowered.com")
            self.assertEqual(e.exception.kind, "mudou")
        with mock.patch.object(LJ, "ASK_FOR", side_effect=urllib.error.URLError("fora")):
            with self.assertRaises(LJ.StoreError) as e:
                LJ.ask_for("itad", "GET", "https://api.isthereanydeal.com")
            self.assertEqual((e.exception.kind, str(e.exception)), ("rede", "O IsThereAnyDeal não respondeu. Tente mais tarde."))
        self.assertEqual(str(LJ.session("itad")), "A sessão do IsThereAnyDeal acabou. Entre de novo.")
        self.assertIsNone(LJ._int("x"))

    def test_a_steam_nas_bordas(self):
        responses = {}

        def fake(method, url, hdr, body, duration):
            for k, v in responses.items():
                if k in url:
                    return v
            return 404, b""
        with mock.patch.object(LJ, "ASK_FOR", fake):
            responses["GetOwnedGames"] = (200, b'{"response": {"game_count": 0}}')
            self.assertEqual(LJ.steam_games(F.STEAM_KEY, F.STEAMID), [], "a biblioteca vazia")
            responses["GetOwnedGames"] = (200, b'{"response": {"games": "x"}}')
            with self.assertRaises(LJ.StoreError):
                LJ.steam_games(F.STEAM_KEY, F.STEAMID)
            responses["GetPlayerAchievements"] = (500, b"")
            with self.assertRaises(LJ.StoreError):
                LJ.steam_achievements(F.STEAM_KEY, F.STEAMID, 1)
            responses["GetPlayerAchievements"] = (200, b'{"playerstats": {"achievements": []}}')
            self.assertIsNone(LJ.steam_achievements(F.STEAM_KEY, F.STEAMID, 1))
            responses["GetItems"] = (200, b'{"response": {"store_items": [1, {"appid": 0}, {"appid": 5, "name": "Ventos de Sal"}]}}')
            self.assertEqual(list(LJ.steam_items([5, 6])), [5])
        with mock.patch.dict(LJ.STORES, {"teste": {"entrar": lambda: ("https://exemplo.com/entrar", {"v": 1})}}):
            self.assertEqual(LJ.login_url("teste"), ("https://exemplo.com/entrar", {"v": 1}))

    def test_os_precos_nas_bordas(self):
        self.assertEqual((PR.money(None, "BRL"), PR.money(5, "EUR")), ("", "EUR 5,00"))
        self.assertIsNone(PR._itad_price({"price": {"amount": "x"}}))
        self.assertIsNone(PR.moment_or_none("ontem"))
        self.assertEqual(PR.until_txt("ontem"), "")
        self.assertIsNone(PR.promotion_notice([]))
        self.assertIsNone(PR.free_notice([]))
        p = {"atual": {"valor": 9.9, "moeda": "BRL", "loja": "Loja Sol", "corte": 50}, "menor": {"valor": 5.0, "moeda": "BRL"}}
        a = PR.promotion_notice([(f"Jogo {i}", p) for i in range(7)])
        self.assertEqual(a["title"], "7 jogos em promoção")
        self.assertTrue(a["message"].endswith("• e mais 2"))
        free = PR.free_notice([{"nome": f"Jogo {i}", "ate": "2026-12-20T16:00"} for i in range(7)])["message"].split("\n")
        self.assertEqual((len(free), free[-1]), (6, "• e mais 2"), "os grátis que não couberam também são contados")
        self.assertIn("o menor de todos: R$ 5,00", a["message"])
        self.assertEqual(PR.price_txt({"atual": None}), "sem oferta agora")
        self.assertEqual(PR._slug({"catalogNs": {"mappings": [{"pageType": "productHome", "pageSlug": "rio-de-pedra"}]}}), "rio-de-pedra")

        def fake(method, url, hdr, body, duration):
            if "stores" in url or "title=" in url:
                return 200, b'"outra coisa"'
            return 200, json.dumps({"5001": "x", "5002": F.CS_PRICES["5002"]}).encode()
        with mock.patch.object(LJ, "ASK_FOR", fake):
            with self.assertRaises(LJ.StoreError):
                PR.cs_ids([{"k": "a", "nome": "Coral Runner", "appid": None}], {})
            self.assertEqual(list(PR.cs_prices({"a": "5001", "b": "5002"}, {}, "2026-11-24T10:00:00")), ["b"])
        epic = {"data": {"Catalog": {"searchStore": {"elements": [1, {"title": ""}, {"title": "Coral Runner", "promotions": {"promotionalOffers": [
            {"promotionalOffers": [{"startDate": "2026-11-20T00:00:00.000Z", "endDate": "2026-11-30T00:00:00.000Z", "discountSetting": {"discountPercentage": 0}}]}]}}]}}}}
        with mock.patch.object(LJ, "ASK_FOR", lambda *a: (200, json.dumps(epic).encode())):
            g = PR.epic_free(datetime(2026, 11, 24, tzinfo=timezone.utc))
        self.assertEqual([x["nome"] for x in g], ["Coral Runner"])
        with mock.patch.object(LJ, "ASK_FOR", lambda *a: (200, b'{"data": {}}')):
            with self.assertRaises(LJ.StoreError):
                PR.epic_free()

    def test_a_biblioteca_sem_jogo_invalido(self):
        js = LIBRARY.do_merge({"steam": [{"id": "x", "nome": "", "min": None, "ult": "", "conq": None, "appid": None}, LJ.game(1, "Rio de Pedra")]}, [], ["steam"])
        self.assertEqual([j["nome"] for j in js], ["Rio de Pedra"])


class TestEpicGog(Base):
    """A Epic e a GOG, pelo código colado (a pessoa entra no site da loja; a senha nunca passa por aqui)."""

    def test_entrar_abre_a_pagina_da_loja(self):
        self.adjust(loja_epic=True, loja_gog=True)
        u = self.ask_for("POST", "/api/lojas", {"acao": "entrar", "loja": "epic"})[1]["url"]
        self.assertTrue(u.startswith("https://www.epicgames.com/id/login?redirectUrl="))
        self.assertIn("responseType%3Dcode", u)
        u = self.ask_for("POST", "/api/lojas", {"acao": "entrar", "loja": "gog"})[1]["url"]
        self.assertTrue(u.startswith("https://auth.gog.com/auth?client_id="))
        self.assertIn("on_login_success", u)
        self.assertEqual(self.f.calls, [], "entrar só monta o endereço")

    def test_a_epic(self):
        st, r = self.connect_store("epic", '{"redirectUrl":"https://localhost/","authorizationCode":"%s","sid":null}' % F.EPIC_CODE)
        self.assertEqual(st, 200, r)
        e = self.store("epic")
        self.assertEqual((e["conectada"], e["conta"], e["jogos"], e["erro"]), (True, "AnaJoga", 2, ""))
        by = {j["nome"]: j for j in self.ask_for("GET", "/api/biblioteca")[1]["jogos"]}
        self.assertEqual(sorted(by), ["Coral Runner", "Farol Distante"], "sem o pacote da Unreal nem o DLC")
        self.assertEqual((by["Coral Runner"]["lojas"], by["Coral Runner"]["min"]), (["epic"], 180))
        with open(S.STORES_FILE, encoding="utf-8") as f:
            s = json.load(f)["epic"]
        self.assertEqual(s["renovar"], "epic-renovar-3", "a sessão renovada na primeira leitura")
        self.assertNotIn("epic-renovar", json.dumps(self.ask_for("GET", "/api/estado")[1]))
        self.assertNotIn(F.EPIC_CODE, "\n".join(self.logs))
        n = len([u for _, u in self.f.calls if "/bulk/items" in u])
        S.store_sync("epic")
        self.assertEqual(len([u for _, u in self.f.calls if "/bulk/items" in u]), n, "os nomes do cache")
        self.assertEqual(self.store("epic")["jogos"], 2)

    def test_a_epic_com_o_codigo_errado_ou_velho(self):
        self.adjust(loja_epic=True)
        for code, msg in (("nada", "Cole o texto inteiro que a página da Epic mostrou."), ("0" * 32, "não vale mais")):
            st, r = self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": "epic", "campos": {"codigo": code}})
            self.assertEqual(st, 400)
            self.assertIn(msg, r["erro"])

    def test_a_sessao_da_epic_que_acabou(self):
        self.connect_store("epic", F.EPIC_CODE)
        self.f.epic_return = 99  # o refresh guardado não vale mais
        S.store_sync("epic")
        e = self.store("epic")
        self.assertEqual((e["conectada"], e["conta"], e["erro"]), (False, "AnaJoga", "A sessão da Epic acabou. Entre de novo."))

    def test_a_gog(self):
        st, r = self.connect_store("gog", f"https://embed.gog.com/on_login_success?origin=client&code={F.GOG_CODE}")
        self.assertEqual(st, 200, r)
        g = self.store("gog")
        self.assertEqual((g["conectada"], g["conta"], g["jogos"]), (True, "ana_gog", 2))
        by = {j["nome"]: j for j in self.ask_for("GET", "/api/biblioteca")[1]["jogos"]}
        self.assertEqual(sorted(by), ["Ilha dos Ventos", "Ventos de Sal"], "sem o DLC e sem o que saiu do catálogo")
        self.assertEqual((by["Ventos de Sal"]["min"], by["Ventos de Sal"]["ult"]), (125, "2026-11-02"))
        self.assertEqual(by["Ilha dos Ventos"]["min"], None, "sem as sessões do Galaxy")
        S.store_sync("gog")
        with open(S.STORES_FILE, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["gog"]["renovar"], "gog-renovar-4", "a GOG dá um refresh novo a cada volta")

    def test_a_gog_com_o_endereco_errado(self):
        self.adjust(loja_gog=True)
        cases = (("https://exemplo.com/x", "on_login_success"), ("https://embed.gog.com/on_login_success?origin=client", "não tem o código"),
                 ("https://embed.gog.com/on_login_success?origin=client&code=velho", "não vale mais"))
        for code, msg in cases:
            st, r = self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": "gog", "campos": {"codigo": code}})
            self.assertEqual(st, 400, code)
            self.assertIn(msg, r["erro"])

    def test_tres_lojas_um_jogo_so(self):
        self.connect()
        self.connect_store("epic", F.EPIC_CODE)
        self.connect_store("gog", F.GOG_CODE)
        b = self.ask_for("GET", "/api/biblioteca")[1]
        by = {j["nome"]: j for j in b["jogos"]}
        self.assertEqual(by["Coral Runner"]["lojas"], ["steam", "epic"])
        self.assertEqual(by["Coral Runner"]["min"], 95 + 180, "as horas somadas")
        self.assertEqual(by["Ventos de Sal"]["lojas"], ["steam", "gog"])
        self.adjust(precos=True)
        self.assertNotIn("Ilha dos Ventos", [a["nome"] for a in S.target_prices(S.read())], "já tem na GOG: sem preço")
        txt = self.tool("biblioteca", {"loja": "gog"})
        self.assertIn("Ventos de Sal", txt)
        self.assertNotIn("Coral Runner", txt)
        self.adjust(loja_epic=False)
        by = {j["nome"]: j for j in self.ask_for("GET", "/api/biblioteca")[1]["jogos"]}
        self.assertEqual(by["Coral Runner"]["lojas"], ["steam"], "a Epic desligada sai da Biblioteca")

    def test_a_epic_e_a_gog_que_nao_respondem_ou_mudaram(self):
        self.adjust(loja_epic=True, loja_gog=True)
        for store, how, msg in (("epic", 503, "A Epic não respondeu"), ("epic", "mudou", "A Epic mudou o acesso"),
                                ("gog", 503, "A GOG não respondeu"), ("gog", "mudou", "A GOG mudou o acesso")):
            self.f.failure.clear()
            self.f.changed.clear()
            if how == "mudou":
                self.f.changed.add(store)
            else:
                self.f.failure[store] = how
            code = F.EPIC_CODE if store == "epic" else F.GOG_CODE
            st, r = self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": store, "campos": {"codigo": code}})
            self.assertEqual(st, 400, (store, how))
            self.assertIn(msg, r["erro"])

    def test_um_pedaco_da_loja_que_falha(self):
        """A biblioteca da Epic que mudou, os nomes e as horas da GOG que não respondem: o aviso só naquela loja."""
        self.connect_store("epic", F.EPIC_CODE)
        self.connect_store("gog", F.GOG_CODE)
        self.f.changed_host.add("library-service.live.use1a.on.epicgames.com")
        S.store_sync("epic")
        self.assertEqual(self.store("epic")["erro"], "A Epic mudou o acesso. O resto continua funcionando.")
        self.f.host_failure["gameplay.gog.com"] = 503
        S.store_sync("gog")
        self.assertEqual(self.store("gog")["erro"], "A GOG não respondeu. Tente mais tarde.")
        self.assertTrue(self.store("gog")["conectada"], "o refresh novo ficou guardado mesmo com o erro")
        S.DATABASE.write("biblioteca", dict(S.library_read(), lojas={}))  # sem os nomes guardados
        self.f.host_failure = {"api.gog.com": 503}
        S.store_sync("gog")
        self.assertEqual(self.store("gog")["erro"], "A GOG não respondeu. Tente mais tarde.")
        self.f.host_failure = {}
        self.f.changed_host.add("embed.gog.com")
        S.store_sync("gog")
        self.assertEqual(self.store("gog")["erro"], "A GOG mudou o acesso. O resto continua funcionando.")
        self.assertEqual(self.store("steam")["erro"], "")

    def test_a_loja_que_mudou_so_nela(self):
        self.connect()
        self.connect_store("gog", F.GOG_CODE)
        self.f.changed.add("gog")
        S.store_sync("gog")
        S.store_sync("steam")
        self.assertEqual(self.store("gog")["erro"], "A GOG mudou o acesso. O resto continua funcionando.")
        self.assertEqual(self.store("steam")["erro"], "")


class TestXboxAmazon(Base):
    """O Xbox e a Amazon Games, pelo endereço do fim (a pessoa entra no site da loja; a senha nunca passa por aqui)."""

    def saved_session(self, store):
        with open(S.STORES_FILE, encoding="utf-8") as f:
            return json.load(f).get(store) or {}

    def test_o_xbox(self):
        self.adjust(loja_xbox=True)
        u = self.ask_for("POST", "/api/lojas", {"acao": "entrar", "loja": "xbox"})[1]["url"]
        self.assertTrue(u.startswith("https://login.live.com/oauth20_authorize.srf?client_id="))
        self.assertIn("oauth20_desktop.srf", u)
        st, r = self.connect_store("xbox", f"https://login.live.com/oauth20_desktop.srf?code={F.XBOX_CODE}&lc=1046")
        self.assertEqual(st, 200, r)
        x = self.store("xbox")
        self.assertEqual((x["conectada"], x["conta"], x["jogos"], x["erro"]), (True, "AnaJogaXbox", 2, ""))
        by = {j["nome"]: j for j in self.ask_for("GET", "/api/biblioteca")[1]["jogos"]}
        self.assertEqual(sorted(by), ["Coral Runner", "Lago Sereno"], "sem os apps")
        c = by["Coral Runner"]
        self.assertEqual((c["lojas"], c["min"], c["ult"], c["conq"]), (["xbox"], 300, "2026-11-10", [12, 40]))
        self.assertEqual((by["Lago Sereno"]["min"], by["Lago Sereno"]["conq"]), (None, None))
        s = self.saved_session("xbox")
        self.assertEqual(s["renovar"], "xbox-renovar-3", "a sessão renovada na primeira leitura")
        self.assertNotIn("acesso", s, "o token curto não fica guardado")
        self.assertNotIn(F.XBOX_CODE, json.dumps(self.saved_session("xbox")) + "\n".join(self.logs))
        self.f.changed.add("xbox")
        S.store_sync("xbox")
        self.assertEqual(self.store("xbox")["erro"], "O Xbox mudou o acesso. O resto continua funcionando.")
        self.assertEqual(self.store("xbox")["jogos"], 2, "os jogos lidos ficam")

    def test_o_xbox_com_o_endereco_errado_ou_sem_perfil(self):
        self.adjust(loja_xbox=True)
        cases = (("https://exemplo.invalid/x", "oauth20_desktop"), ("https://login.live.com/oauth20_desktop.srf?lc=1046", "não tem o código"),
                 ("https://login.live.com/oauth20_desktop.srf?code=M.velho0000000000", "não vale mais"))
        for code, msg in cases:
            st, r = self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": "xbox", "campos": {"codigo": code}})
            self.assertEqual(st, 400, code)
            self.assertIn(msg, r["erro"])
        self.f.xbox_without_profile = True
        st, r = self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": "xbox", "campos": {"codigo": F.XBOX_CODE}})
        self.assertEqual((st, r["erro"]), (400, "Essa conta da Microsoft não tem um perfil do Xbox que dê para ler."))

    def test_a_sessao_do_xbox_que_acabou(self):
        self.connect_store("xbox", F.XBOX_CODE)
        self.f.xbox_return = 99
        S.store_sync("xbox")
        x = self.store("xbox")
        self.assertEqual((x["conectada"], x["conta"], x["erro"]), (False, "AnaJogaXbox", "A sessão do Xbox acabou. Entre de novo."))

    def test_os_minutos_que_o_xbox_nao_deu(self):
        self.f.host_failure = {"userstats.xboxlive.com": 403}
        self.connect_store("xbox", F.XBOX_CODE)
        x = self.store("xbox")
        self.assertEqual((x["conectada"], x["jogos"], x["erro"]), (True, 2, ""))
        by = {j["nome"]: j for j in self.ask_for("GET", "/api/biblioteca")[1]["jogos"]}
        self.assertIsNone(by["Coral Runner"]["min"])
        self.f.host_failure = {}
        S.store_sync("xbox")
        by = {j["nome"]: j for j in self.ask_for("GET", "/api/biblioteca")[1]["jogos"]}
        self.assertEqual(by["Coral Runner"]["min"], 300, "quando o Xbox volta a dar, os minutos entram")

    def test_cada_pedaco_do_xbox_e_da_amazon_que_falha(self):
        """Cada pedido do Xbox e da Amazon que não responde ou mudou: o aviso certo, só naquela loja."""
        self.adjust(loja_xbox=True, loja_amazon=True)
        connect = lambda store, code: self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": store, "campos": {"codigo": code}})  # noqa: E731
        cases = (("falha", "login.live.com", 503, "O Xbox não respondeu"), ("mudou", "login.live.com", 0, "O Xbox mudou o acesso"),
                 ("mudou", "user.auth.xboxlive.com", 0, "O Xbox mudou o acesso"), ("falha", "xsts.auth.xboxlive.com", 503, "O Xbox não respondeu"),
                 ("mudou", "xsts.auth.xboxlive.com", 0, "O Xbox mudou o acesso"))
        for kind, host, st, msg in cases:
            self.f.host_failure, self.f.changed_host = ({host: st}, set()) if kind == "falha" else ({}, {host})
            st, r = connect("xbox", F.XBOX_CODE)
            self.assertEqual(st, 400, host)
            self.assertIn(msg, r["erro"], host)
        self.f.host_failure, self.f.changed_host = {}, set()
        self.connect_store("xbox", F.XBOX_CODE)
        for kind, host, msg in (("mudou", "titlehub.xboxlive.com", "O Xbox mudou o acesso"), ("falha", "userstats.xboxlive.com", "O Xbox não respondeu")):
            self.f.host_failure, self.f.changed_host = ({host: 503}, set()) if kind == "falha" else ({}, {host})
            if host.startswith("userstats"):  # os minutos só são pedidos de quem jogou depois da última leitura
                F.XBOX_TITLES[0]["titleHistory"]["lastTimePlayed"] = "2026-11-20T21:00:00.000Z"
                self.addCleanup(F.XBOX_TITLES[0]["titleHistory"].update, lastTimePlayed="2026-11-10T21:00:00.000Z")
            S.store_sync("xbox")
            self.assertIn(msg, self.store("xbox")["erro"], host)
            self.assertTrue(self.store("xbox")["conectada"], "a sessão renovada fica")
        self.f.host_failure, self.f.changed_host = {}, set()
        self.ask_for("POST", "/api/lojas", {"acao": "entrar", "loja": "amazon"})
        end = f"https://www.amazon.com/?openid.oa2.authorization_code={F.AMAZON_CODE}"
        for kind, msg in (("falha", "A Amazon não respondeu"), ("mudou", "A Amazon mudou o acesso")):
            self.f.host_failure, self.f.changed_host = ({"api.amazon.com": 503}, set()) if kind == "falha" else ({}, {"api.amazon.com"})
            st, r = connect("amazon", end)
            self.assertEqual(st, 400)
            self.assertIn(msg, r["erro"])
        self.f.host_failure, self.f.changed_host = {}, set()
        self.connect_store("amazon", end)
        for host in ("api.amazon.com", "gaming.amazon.com"):
            self.f.changed_host = {host}
            S.store_sync("amazon")
            self.assertEqual(self.store("amazon")["erro"], "A Amazon mudou o acesso. O resto continua funcionando.", host)
        self.assertEqual(self.store("xbox")["jogos"], 2, "o Xbox não mudou")

    def test_a_amazon(self):
        self.adjust(loja_amazon=True)
        u = self.ask_for("POST", "/api/lojas", {"acao": "entrar", "loja": "amazon"})[1]["url"]
        self.assertTrue(u.startswith("https://www.amazon.com/ap/signin?"))
        q = parse_qs(urlparse(u).query)
        pend = self.saved_session("amazon")["pendente"]
        self.assertRegex(pend["serial"], r"^[0-9A-F]{32}$", "um aparelho ao acaso deste app")
        self.assertEqual(q["openid.oa2.client_id"], ["device:" + (pend["serial"] + "#A2UMVHOX7UP4V7").encode().hex()])
        challenge = base64.urlsafe_b64encode(hashlib.sha256(pend["verificador"].encode()).digest()).decode().rstrip("=")
        self.assertEqual(q["openid.oa2.code_challenge"], [challenge], "o PKCE")
        self.assertNotIn("amazon", [x["id"] for x in self.ask_for("GET", "/api/lojas")[1]["lojas"] if x["conectada"]])
        st, r = self.connect_store("amazon", f"https://www.amazon.com/?openid.assoc_handle=amzn_sonic_games_launcher&openid.oa2.authorization_code={F.AMAZON_CODE}")
        self.assertEqual(st, 200, r)
        reg = self.f.amazon_registration
        self.assertEqual((reg["registration_data"]["device_serial"], reg["auth_data"]["code_verifier"]), (pend["serial"], pend["verificador"]))
        a = self.store("amazon")
        self.assertEqual((a["conectada"], a["conta"], a["jogos"]), (True, "Ana", 2))
        by = {j["nome"]: j for j in self.ask_for("GET", "/api/biblioteca")[1]["jogos"]}
        self.assertEqual(sorted(by), ["Torre do Relógio 3", "Ventos de Sal"], "sem o que não tem nome, um de cada")
        self.assertIsNone(by["Ventos de Sal"]["min"], "a Amazon não dá as horas")
        s = self.saved_session("amazon")
        self.assertNotIn("pendente", s)
        self.assertEqual(s["serial"], pend["serial"])
        u2 = self.ask_for("POST", "/api/lojas", {"acao": "entrar", "loja": "amazon"})[1]["url"]
        self.assertNotEqual(parse_qs(urlparse(u2).query)["openid.oa2.client_id"], q["openid.oa2.client_id"])

    def test_a_amazon_sem_entrar_e_o_codigo_velho(self):
        self.adjust(loja_amazon=True)
        end = f"https://www.amazon.com/?openid.oa2.authorization_code={F.AMAZON_CODE}"
        st, r = self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": "amazon", "campos": {"codigo": end}})
        self.assertEqual(st, 400)
        self.assertIn("Toque em Entrar na Amazon", r["erro"])
        self.ask_for("POST", "/api/lojas", {"acao": "entrar", "loja": "amazon"})
        for code, msg in (("https://www.amazon.com/", "openid.oa2.authorization_code"),
                            ("https://www.amazon.com/?openid.oa2.authorization_code=velho", "não vale mais")):
            st, r = self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": "amazon", "campos": {"codigo": code}})
            self.assertEqual(st, 400, code)
            self.assertIn(msg, r["erro"])

    def test_a_sessao_da_amazon_que_acabou(self):
        self.adjust(loja_amazon=True)
        self.ask_for("POST", "/api/lojas", {"acao": "entrar", "loja": "amazon"})
        self.connect_store("amazon", f"https://www.amazon.com/?openid.oa2.authorization_code={F.AMAZON_CODE}")
        with open(S.STORES_FILE, encoding="utf-8") as f:
            ss = json.load(f)
        ss["amazon"]["renovar"] = "outro"
        S._write_json(S.STORES_FILE, ss)
        S.store_sync("amazon")
        a = self.store("amazon")
        self.assertEqual((a["conectada"], a["erro"]), (False, "A sessão da Amazon Games acabou. Entre de novo."))


class TestBattleNet(Base):
    """A lista copiada da conta; daqui não sai pedido nenhum."""
    ITEM_LIST = json.dumps({"gameAccounts": [
        {"titleId": 101, "localizedGameName": "Reino de Vidro\u00ae", "gameAccountName": "ANA#0001", "gameAccountUniqueId": {"gameAccountId": 987654}},
        {"titleId": 101, "localizedGameName": "Reino de Vidro\u00ae", "gameAccountName": "ANA#0002"},
        {"titleId": 102, "localizedGameName": "Coral Runner"}, {"titleId": 103}, "outra coisa"]})

    def test_a_lista_colada(self):
        self.adjust(loja_battlenet=True)
        self.assertEqual(self.ask_for("POST", "/api/lojas", {"acao": "entrar", "loja": "battlenet"})[1]["url"], "https://account.battle.net/api/games-and-subs")
        st, r = self.connect_store("battlenet", self.ITEM_LIST)
        self.assertEqual(st, 200, r)
        b = self.store("battlenet")
        self.assertEqual((b["nome"], b["conectada"], b["jogos"], b["erro"]), ("Battle.net", True, 2, ""), "duas contas do mesmo jogo são um só")
        by = {j["nome"]: j for j in self.ask_for("GET", "/api/biblioteca")[1]["jogos"]}
        self.assertEqual((sorted(by), by["Reino de Vidro"]["min"]), (["Coral Runner", "Reino de Vidro"], None), "sem o ®; a Battle.net não mostra as horas")
        self.assertEqual(self.f.calls, [], "nenhum pedido sai daqui")
        for rest in ("ANA#", "987654"):
            self.assertNotIn(rest, self.file(S.STORES_FILE) + S.DATABASE.text("biblioteca"), "só o número e o nome dos jogos ficam")
        self.assertIn("Reino de Vidro", self.tool("biblioteca", {"loja": "battlenet"}))

    def test_so_muda_quando_a_pessoa_cola_de_novo(self):
        self.connect_store("battlenet", self.ITEM_LIST)
        b = S.library_read()
        when = b["lojas"]["battlenet"]["em"]
        with mock.patch.object(S, "store_refresh") as read_again:
            S.stores_round(TODAY + timedelta(days=400))
        self.assertNotIn(mock.call("battlenet"), read_again.call_args_list, "o laço de todo dia não relê a lista")
        with mock.patch.object(S, "now_iso", return_value="2030-01-01T10:00:00"):
            S.store_sync("battlenet")
            self.assertEqual(self.store("battlenet")["em"], when, "o dia continua o de quando a pessoa colou")
            self.connect_store("battlenet", '{"gameAccounts": [{"titleId": 102, "localizedGameName": "Coral Runner"}]}')
        self.assertEqual((self.store("battlenet")["jogos"], self.store("battlenet")["em"]), (1, "2030-01-01T10:00:00"))

    def test_colar_de_novo_enquanto_le(self):
        """A leitura com a lista de antes não passa por cima da que a pessoa acabou de colar."""
        new_one = '{"gameAccounts": [{"titleId": 102, "localizedGameName": "Coral Runner"}]}'
        real, times = S.LJ.STORES["battlenet"]["sinc"], []
        for end in (None, S.LJ.StoreError("A loja não respondeu.")):
            with self.subTest(fim=end):
                times.clear()
                self.connect_store("battlenet", self.ITEM_LIST)

                def sync(s, cache):
                    times.append(1)
                    if len(times) == 1:  # a primeira leitura demora, e nesse meio tempo a pessoa cola outra
                        S.store_connect({"loja": "battlenet", "campos": {"codigo": new_one}})
                        if end:
                            raise end
                    return real(s, cache)
                with mock.patch.dict(S.LJ.STORES["battlenet"], {"sinc": sync}):
                    S.store_refresh("battlenet")
                    self.wait()
                b = self.store("battlenet")
                self.assertEqual((len(times), b["jogos"], b["erro"]), (2, 1, ""))

    def test_o_texto_enfeitado_pelo_navegador(self):
        for text in ('gameAccounts\n0\ntitleId\t101\nlocalizedGameName\t"Reino de Vidro\\u00ae"\n1\nlocalizedGameName\t"Coral \\"Runner\\""\n',
                      '{"gameAccounts":[{"localizedGameName":"Reino de Vidro","titleId":1},{"localizedGameName":"Coral \\"Runner\\"","tit'):
            self.assertEqual([n for _, n in S.LJ.battlenet_list(text)], ["Reino de Vidro", 'Coral "Runner"'], text)
        self.assertEqual(S.LJ.battlenet_list('localizedGameName "ruim\\q"'), [])

    def test_o_texto_errado(self):
        self.adjust(loja_battlenet=True)
        for text in ("", "Entrar na Battle.net", '{"authenticated": false}', '{"gameAccounts": "x"}', '{"gameAccounts": []}', "[1]"):
            st, r = self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": "battlenet", "campos": {"codigo": text}})
            self.assertEqual(st, 400, text)
            self.assertIn("Não achei nenhum jogo nesse texto", r["erro"])
        self.assertFalse(self.store("battlenet")["conectada"])


class TestPlayStation(Base):
    """Pelo texto do acesso, que não fica guardado."""

    def test_a_playstation(self):
        self.adjust(loja_psn=True)
        self.assertEqual(self.ask_for("POST", "/api/lojas", {"acao": "entrar", "loja": "psn"})[1]["url"], "https://ca.account.sony.com/api/v1/ssocookie")
        self.assertEqual(self.f.calls, [], "entrar só abre a página")
        st, r = self.connect_store("psn", F.PSN_TEXT)
        self.assertEqual(st, 200, r)
        x = self.store("psn")
        self.assertEqual((x["nome"], x["conectada"], x["conta"], x["jogos"], x["erro"]), ("PlayStation", True, "AnaJogaPSN", 26, ""))
        by = {j["nome"]: j for j in self.ask_for("GET", "/api/biblioteca")[1]["jogos"]}
        c = by["Coral Runner"]
        self.assertEqual((c["lojas"], c["min"], c["ult"], c["conq"]), (["psn"], 630 + 1560, "2026-11-20", [16, 32]), "o de PS4 e o de PS5 são um só; os troféus, os do conjunto mais adiantado")
        self.assertEqual((by["Farol Distante"]["min"], by["Farol Distante"]["ult"], by["Farol Distante"]["conq"]), (None, "2026-10-01", None))
        self.assertEqual((by["Lago Sereno"]["min"], by["Lago Sereno"]["ult"]), (None, ""), "comprado e nunca jogado")
        self.assertEqual((by["Rio de Pedra"]["conq"], by["Rio de Pedra"]["ult"]), ([5, 10], "2015-03-02"), "o de PS3 vem pelos troféus")
        self.assertIn("Trilha 21", by, "a segunda página dos comprados")
        self.assertNotIn("Ventos de Sal 2", by, "a pré-venda não é um jogo da conta")
        self.assertEqual(json.loads(self.file(S.STORES_FILE))["psn"]["renovar"], "psn-renovar-3", "a sessão renovada na primeira leitura")
        for where in (self.file(S.STORES_FILE), S.DATABASE.text("biblioteca"), "\n".join(self.logs)):
            for secret in (F.PSN_NPSSO, "psncodigo", "psn-acesso"):
                self.assertNotIn(secret, where, "o texto colado e o acesso não ficam em lugar nenhum")
        self.assertIn("Coral Runner", self.tool("biblioteca", {"loja": "psn"}))

    def test_os_trofeus_so_dos_jogos_novos(self):
        self.connect_store("psn", F.PSN_NPSSO)
        of_title = lambda: [u for _, u in self.f.calls if "npTitleIds" in u]  # noqa: E731
        self.assertEqual(len(of_title()), 1)
        S.store_sync("psn")
        self.assertEqual(len(of_title()), 1, "o conjunto de cada jogo já é sabido")
        self.assertEqual(self.store("psn")["jogos"], 26)
        new_item = [dict(x, lastPlayedDateTime="2026-11-23T10:00:00Z") if isinstance(x, dict) and x.get("titleId") == "PPSA00002_00" else x for x in F.PSN_PLAYED]
        with mock.patch.object(F, "PSN_PLAYED", new_item):
            S.store_sync("psn")
        self.assertIn("npTitleIds=PPSA00002_00", of_title()[-1], "o que não tinha troféu é perguntado quando foi jogado de novo")
        with mock.patch.object(LJ, "_psn_pages", side_effect=[[{"titleId": "CUSA9", "name": "Torre Alta", "lastPlayedDateTime": "2026-11-23"}], []]):
            self.f.changed_host = {"web.np.playstation.com"}
            with mock.patch.object(LJ, "_psn_request", side_effect=[LJ.changed("psn"), LJ.changed("psn")]):
                games, _, _, cache = LJ._psn_read({}, {}, "x")
        self.assertEqual(([j["nome"] for j in games], cache["trofeus"]), (["Torre Alta"], {}), "o título que a PlayStation não conhece fica sem os troféus")

    def test_sem_a_pagina_dos_comprados_ficam_os_de_antes(self):
        self.f.psn_without_purchases = True
        self.connect_store("psn", F.PSN_TEXT)
        self.assertEqual((self.store("psn")["jogos"], self.store("psn")["erro"]), (3, ""), "só os jogados e o de PS3")
        self.f.psn_without_purchases = False
        S.store_sync("psn")
        self.assertEqual(self.store("psn")["jogos"], 26)
        self.f.psn_without_purchases = True
        S.store_sync("psn")
        self.assertEqual(self.store("psn")["jogos"], 26, "os comprados da última vez ficam")

    def test_o_texto_errado_e_o_velho(self):
        self.adjust(loja_psn=True)
        for text, msg in (("", "Não achei o acesso nesse texto"), ('{"error":"invalid_grant","error_description":"Invalid login"}', "Entre na sua conta em playstation.com"),
                           ('{"npsso":"curto"}', "Não achei o acesso"), ('{"npsso":"%s"}' % ("v" * 64), "não vale mais")):
            st, r = self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": "psn", "campos": {"codigo": text}})
            self.assertEqual(st, 400, text)
            self.assertIn(msg, r["erro"])
        self.assertFalse(self.store("psn")["conectada"])

    def test_a_sessao_que_acabou(self):
        self.connect_store("psn", F.PSN_TEXT)
        self.f.psn_return = 99
        S.store_sync("psn")
        x = self.store("psn")
        self.assertEqual((x["conectada"], x["erro"], x["jogos"]), (False, "A sessão da PlayStation acabou. Entre de novo.", 26), "os jogos lidos ficam")

    def test_cada_pedaco_que_falha(self):
        connect = lambda: self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": "psn", "campos": {"codigo": F.PSN_TEXT}})  # noqa: E731
        self.adjust(loja_psn=True)
        self.f.host_failure = {"ca.account.sony.com": 503}
        self.assertIn("A PlayStation não respondeu", connect()[1]["erro"])
        self.f.host_failure, self.f.changed_host = {}, {"ca.account.sony.com"}
        self.assertIn("A PlayStation mudou o acesso", connect()[1]["erro"])
        self.f.changed_host = set()
        with mock.patch.object(LJ, "REDIRECT", side_effect=OSError("fora")):
            self.assertIn("A PlayStation não respondeu", connect()[1]["erro"])
        with mock.patch.object(LJ, "psn_token", side_effect=LJ.session("psn")):
            self.assertIn("não vale mais", connect()[1]["erro"])
        self.f.host_failure = {"m.np.playstation.com": 503}
        self.assertEqual(self.connect_store("psn", F.PSN_TEXT)[0], 200, "sem o nome da conta, conecta igual")
        x = self.store("psn")
        self.assertEqual((x["conta"], x["conectada"], x["erro"]), ("PlayStation", True, "A PlayStation não respondeu. Tente mais tarde."))
        self.f.host_failure, self.f.changed_host = {}, {"m.np.playstation.com"}
        S.store_sync("psn")
        self.assertEqual(self.store("psn")["erro"], "A PlayStation mudou o acesso. O resto continua funcionando.")
        with mock.patch.object(LJ, "_psn_request", side_effect=LJ.StoreError("fora")), self.assertRaises(LJ.StoreError):
            LJ._psn_trophies("x", {"1": {"titulos": ["CUSA1"], "ult": ""}}, {})

    def test_o_tempo_e_o_nome(self):
        self.assertEqual([LJ._psn_minutes(v) for v in ("PT228H56M33S", "PT45S", "P2DT1M", "PT1H0M12.5S", "", None, "muito")], [13736, 0, 2881, 60, None, None, None])
        for name, cleaned in (("Coral Runner PS4 & PS5", "Coral Runner"), ("Coral Runner (PS5\u2122)", "Coral Runner"), ("Rio de Pedra Trophy Set", "Rio de Pedra"),
                            ("Trophies", "Trophies"), ("Farol – PS4", "Farol"), ("PS5", "PS5")):
            self.assertEqual(LJ._psn_name(name), cleaned)
        self.assertIsNone(LJ._psn_conq({"definedTrophies": None}))

    def test_o_desvio(self):
        import io
        import urllib.error
        error = urllib.error.HTTPError("https://exemplo.com/x", 302, "vai", {"Location": "app://volta?code=1"}, io.BytesIO(b""))
        opens = mock.Mock()
        with mock.patch.object(LJ.urllib.request, "build_opener", return_value=opens):
            opens.open.side_effect = error
            self.assertEqual(LJ._urllib_detour("https://exemplo.com/x", {}, 5), (302, "app://volta?code=1"))
            opens.open.side_effect, opens.open.return_value = None, mock.MagicMock()
            opens.open.return_value.__enter__.return_value = mock.Mock(status=200)
            self.assertEqual(LJ._urllib_detour("https://exemplo.com/x", {}, 5), (200, ""))
        self.assertIsNone(LJ.internet.NoRedirect().redirect_request(None, None, 302, "", {}, "app://volta"))


class TestEaUbisoft(Base):
    """A EA (o texto do acesso, que vale poucas horas) e a Ubisoft (o e-mail e a senha só neste pedido; fica só o «lembrar de mim»)."""

    def saved_session(self, store):
        with open(S.STORES_FILE, encoding="utf-8") as f:
            return json.load(f).get(store) or {}

    def test_a_ea(self):
        self.adjust(loja_ea=True)
        u = self.ask_for("POST", "/api/lojas", {"acao": "entrar", "loja": "ea"})[1]["url"]
        self.assertTrue(u.startswith("https://accounts.ea.com/connect/auth?client_id=ORIGIN_JS_SDK&response_type=token"))
        st, r = self.connect_store("ea", '{"access_token":"%s","token_type":"Bearer","expires_in":"14399"}' % F.EA_TOKEN)
        self.assertEqual(st, 200, r)
        e = self.store("ea")
        self.assertEqual((e["conectada"], e["conta"], e["jogos"], e["fim"]), (True, "AnaEA", 2, "••••" + F.EA_TOKEN[-4:]))
        by = {j["nome"]: j for j in self.ask_for("GET", "/api/biblioteca")[1]["jogos"]}
        self.assertEqual(sorted(by), ["Farol Distante", "Rio de Pedra"], "pelo nome do jogo base; sem o que não tem número")
        self.assertEqual((by["Rio de Pedra"]["min"], by["Rio de Pedra"]["ult"], by["Farol Distante"]["min"]), (120, "2026-10-05", None))
        self.assertNotIn(F.EA_TOKEN, json.dumps(self.ask_for("GET", "/api/lojas")[1]) + "\n".join(self.logs))

    def test_o_acesso_da_ea_que_passou_nao_chama_a_ea(self):
        self.connect_store("ea", F.EA_TOKEN)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.assertGreater(self.saved_session("ea")["vale_ate"], now, "vale umas horas")
        with open(S.STORES_FILE, encoding="utf-8") as f:
            every_one = json.load(f)
        every_one["ea"]["vale_ate"] = "2000-01-01T00:00:00Z"
        S._write_json(S.STORES_FILE, every_one)
        n = len(self.f.calls)
        S.store_sync("ea")
        self.assertEqual(len(self.f.calls), n, "passou o prazo: nem chama")
        e = self.store("ea")
        self.assertEqual((e["conectada"], e["jogos"]), (False, 2), "os jogos lidos ficam")
        self.assertIn("vale poucas horas", e["erro"])
        self.assertNotIn("acesso", self.saved_session("ea"), "o acesso vencido é esquecido")

    def test_a_ea_com_o_texto_errado_ou_sem_entrar(self):
        self.adjust(loja_ea=True)
        cases = (('{"error":"login_required"}', "Entre primeiro no site da EA"), ("nada", "Cole o texto inteiro que a página da EA mostrou."),
                 ('{"access_token":"%s"}' % ("x" * 30), "não vale mais"))
        for code, msg in cases:
            st, r = self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": "ea", "campos": {"codigo": code}})
            self.assertEqual(st, 400, code)
            self.assertIn(msg, r["erro"])

    def test_a_ea_que_mudou(self):
        self.connect_store("ea", F.EA_TOKEN)
        self.f.changed.add("ea")
        S.store_sync("ea")
        self.assertEqual(self.store("ea")["erro"], "A EA mudou o acesso. O resto continua funcionando.")

    def test_a_ubisoft_sem_2_etapas(self):
        st, r = self.connect_store("ubisoft", "", email=F.UBI_EMAIL, senha=F.UBI_PASSWORD)
        self.assertEqual(st, 200, r)
        u = self.store("ubisoft")
        self.assertEqual((u["conectada"], u["conta"], u["jogos"]), (True, "AnaUbi", 2))
        kept = self.file(S.STORES_FILE) + S.DATABASE.text("biblioteca")
        for secret in (F.UBI_PASSWORD, F.UBI_EMAIL, "ubi-ticket"):
            self.assertNotIn(secret, kept + "\n".join(self.logs) + json.dumps(self.ask_for("GET", "/api/lojas")[1]))
        self.assertEqual(self.saved_session("ubisoft")["renovar"], "ubi-lembrar-1", "só o lembrar de mim")
        self.assertFalse(any("ubi_2fa" in x or "Basic" in x for x in self.logs))

    def test_a_ubisoft_com_2_etapas(self):
        self.f.ubi_2fa = True
        self.adjust(loja_ubisoft=True)
        st, r = self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": "ubisoft", "campos": {"email": F.UBI_EMAIL, "senha": F.UBI_PASSWORD}})
        self.assertEqual(st, 400)
        self.assertIn("código de 2 etapas", r["erro"])
        self.assertEqual(self.saved_session("ubisoft")["pendente"], {"t2fa": "t2fa-1"})
        self.assertNotIn(F.UBI_PASSWORD, self.file(S.STORES_FILE))
        st, r = self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": "ubisoft", "campos": {"codigo2": "654321"}})
        self.assertEqual(st, 400)
        self.assertIn("O código não confere", r["erro"])
        st, r = self.connect_store("ubisoft", "", codigo2="123 456")
        self.assertEqual(st, 200, r)
        self.assertEqual(self.store("ubisoft")["conectada"], True)
        self.assertNotIn("pendente", self.saved_session("ubisoft"))

    def test_a_ubisoft_com_a_senha_errada_e_o_lembrar_que_acabou(self):
        self.adjust(loja_ubisoft=True)
        for fields, msg in (({"email": "nao-e-email", "senha": "x"}, "Ponha o e-mail e a senha"),
                            ({"email": F.UBI_EMAIL, "senha": "errada"}, "não aceitou o e-mail e a senha")):
            st, r = self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": "ubisoft", "campos": fields})
            self.assertEqual(st, 400)
            self.assertIn(msg, r["erro"])
        self.connect_store("ubisoft", "", email=F.UBI_EMAIL, senha=F.UBI_PASSWORD)
        with open(S.STORES_FILE, encoding="utf-8") as f:
            every_one = json.load(f)
        every_one["ubisoft"]["renovar"] = "outro"
        S._write_json(S.STORES_FILE, every_one)
        S.store_sync("ubisoft")
        u = self.store("ubisoft")
        self.assertEqual((u["conectada"], u["erro"]), (False, "A sessão da Ubisoft acabou. Entre de novo."))

    def test_quatro_lojas_um_jogo_so(self):
        """O mesmo jogo em várias lojas vira um, com as lojas na ordem da tela."""
        self.connect()
        self.connect_store("epic", F.EPIC_CODE)
        self.connect_store("xbox", F.XBOX_CODE)
        self.connect_store("ubisoft", "", email=F.UBI_EMAIL, senha=F.UBI_PASSWORD)
        by = {j["nome"]: j for j in self.ask_for("GET", "/api/biblioteca")[1]["jogos"]}
        self.assertEqual(by["Coral Runner"]["lojas"], ["steam", "epic", "xbox", "ubisoft"])
        txt = self.tool("biblioteca", {"loja": "ubisoft"})
        self.assertIn("Cidade de Vidro", txt)

    def test_cada_pedaco_da_ea_e_da_ubisoft_que_falha(self):
        self.adjust(loja_ea=True, loja_ubisoft=True)
        connect = lambda store, **c: self.ask_for("POST", "/api/lojas", {"acao": "conectar", "loja": store, "campos": c})  # noqa: E731
        self.f.failure["ea"] = 503
        self.assertIn("A EA não respondeu", connect("ea", codigo=F.EA_TOKEN)[1]["erro"])
        self.f.failure = {"ubisoft": 503}
        self.assertIn("A Ubisoft não respondeu", connect("ubisoft", email=F.UBI_EMAIL, senha=F.UBI_PASSWORD)[1]["erro"])
        self.f.failure = {}
        self.f.changed.add("ubisoft")
        self.assertIn("A Ubisoft mudou o acesso", connect("ubisoft", email=F.UBI_EMAIL, senha=F.UBI_PASSWORD)[1]["erro"])
        self.f.changed.clear()
        self.f.ubi_2fa = True
        connect("ubisoft", email=F.UBI_EMAIL, senha=F.UBI_PASSWORD)
        self.f.failure = {"ubisoft": 503}
        self.assertIn("A Ubisoft não respondeu", connect("ubisoft", codigo2=F.UBI_CODE)[1]["erro"])
        self.f.failure = {}
        self.assertEqual(connect("ubisoft", codigo2=F.UBI_CODE)[0], 200, "o bilhete das 2 etapas ficou para tentar de novo")
        self.wait()
        self.f.ubi_games_changed = True
        S.store_sync("ubisoft")
        u = self.store("ubisoft")
        self.assertEqual((u["erro"], u["conectada"]), ("A Ubisoft mudou o acesso. O resto continua funcionando.", True))
        # a EA: as horas que mudaram ficam sem (os jogos valem); sem resposta, a volta falha; a lista em outro formato
        self.f.ea_hours = "mudou"
        self.connect_store("ea", F.EA_TOKEN)
        self.assertEqual((self.store("ea")["jogos"], self.store("ea")["erro"]), (2, ""))
        self.f.ea_hours = 503
        S.store_sync("ea")
        self.assertIn("A EA não respondeu", self.store("ea")["erro"])
        self.f.ea_hours = None
        with mock.patch.dict(F.EA_PAGES, {None: "outra coisa"}):
            S.store_sync("ea")
        self.assertEqual(self.store("ea")["erro"], "A EA mudou o acesso. O resto continua funcionando.")


if __name__ == "__main__":
    unittest.main()
