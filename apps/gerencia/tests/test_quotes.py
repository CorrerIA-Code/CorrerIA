"""Cotações da B3 pela brapi: o stock_quotes.py e as partes do server.py (a chave em /data/brapi.json, o estado para a tela, atualizar agora e sozinho) e
as ferramentas do CorrerIA. A brapi é de mentira; papéis, preços e a chave inventados."""
import json
import os
import stat
import unittest
from datetime import date, datetime
import unittest.mock as mock

from tests.base import ServidorFalso, importar_servidor
S = importar_servidor()
from tests.test_integration import dados as dados_base  # noqa: E402
from integrations import stock_quotes as C  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

CHAVE = "chave-de-teste-abcd"


def papel(iid, ticker, qtd, valor=0):
    return {"id": iid, "nome": ticker, "banco": "", "tipo": "acoes", "valor": valor, "data_valor": "2026-01-01", "indexador": "estimado", "taxa": 10,
            "liquidez": "diaria", "titular": "meu", "ticker": ticker, "qtd": qtd}


class Base(unittest.TestCase):
    def setUp(self):
        self.precos = {"BOLA3": 10.5, "CASA11": 100}
        self.status, self.used = {}, 0

        def rota(t):
            def f(h, corpo):
                if h.headers.get("Authorization") != f"Bearer {CHAVE}":
                    return 401, {"error": True}
                if t in self.status:
                    return self.status[t], {"error": True}
                self.used += 1
                end, quota = h.end_headers, {"RateLimit-Limit": "1000", "RateLimit-Remaining": str(1000 - self.used), "RateLimit-Reset": str(20 * 86400)}
                h.end_headers = lambda: ([h.send_header(k, v) for k, v in quota.items()], end())
                return 200, {"results": [{"symbol": t, "longName": f"Empresa {t}", "regularMarketPrice": self.precos[t], "regularMarketTime": "2026-11-13T20:07:00.000Z"}]}
            return f
        self.brapi = ServidorFalso({f"/quote/{t}": rota(t) for t in ("BOLA3", "CASA11", "BBAS3", "RUIM3")})
        self.addCleanup(self.brapi.fechar)
        self.precos.update(BBAS3=20, RUIM3="x")
        p = mock.patch.object(C, "BASE", self.brapi.url)
        p.start()
        self.addCleanup(p.stop)
        if os.path.exists(S.BRAPI_ARQ):
            os.remove(S.BRAPI_ARQ)
        self.addCleanup(lambda: os.path.exists(S.BRAPI_ARQ) and os.remove(S.BRAPI_ARQ))
        antes = S.ler()  # o servidor é um só para todos os testes: no fim, os dados voltam a ser os de antes
        self.addCleanup(lambda: S.salvar(antes, versao=False))
        d = dados_base()
        d["investimentos"] = [papel("i1", "BOLA3", 100), papel("i2", "casa11", "2,5", 7), papel("i3", "BOLA3", 1),
                              {"id": "i4", "nome": "CDB", "tipo": "cdb", "valor": 500, "data_valor": "2026-01-01", "indexador": "cdi_pct", "taxa": 100}]
        S.salvar(d, versao=False)


class TestModulo(Base):
    def test_codigo_e_quantidade(self):
        self.assertEqual([C.limpar_ticker(x) for x in (" petr4 ", "MXRF11", "PETR4F", "bova-11", "AAPL34", "oi", "1234", "", None, "TOOLONGXX1")],
                         ["PETR4", "MXRF11", "PETR4", "BOVA11", "AAPL34", "", "", "", "", ""])
        self.assertEqual([C.quantidade(x) for x in (10, "2,5", "3.25", 0, -1, "x", None, True, 1e12)], [10.0, 2.5, 3.25, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])

    def test_cotacao_e_os_erros(self):
        self.assertEqual(C.cotacao("bola3", CHAVE), {"preco": 10.5, "em": "2026-11-13T20:07:00", "nome": "Empresa BOLA3"})
        self.assertEqual(self.brapi.pedidos[-1][1], "/quote/BOLA3", "a chave não vai no endereço")
        for t, tok, status, frase, fatal in (("BOLA3", "errada", None, "recusou a chave", True), ("BOLA3", CHAVE, 429, "limite de consultas", True),
                                             ("BOLA3", CHAVE, 404, "não foi encontrado", False), ("BOLA3", CHAVE, 500, "erro (500)", False),
                                             ("RUIM3", CHAVE, None, "não trouxe o preço", False), ("??", CHAVE, None, "não parece um código", False)):
            self.status = {t: status} if status else {}
            with self.assertRaises(C.Erro) as cm:
                C.cotacao(t, tok)
            self.assertIn(frase, str(cm.exception))
            self.assertEqual(cm.exception.fatal, fatal, frase)
        with self.assertRaises(C.Erro) as cm:
            C.cotacao("BOLA3", CHAVE, base="http://127.0.0.1:9/brapi", timeout=2)
        self.assertEqual((str(cm.exception), cm.exception.fatal), ("Sem resposta da brapi.", True))

    def test_papeis_e_aplicar(self):
        d = S.ler()
        self.assertEqual([(i["id"], t, q) for i, t, q in C.papeis(d)], [("i1", "BOLA3", 100.0), ("i2", "CASA11", 2.5), ("i3", "BOLA3", 1.0)])
        with mock.patch.object(C, "MAX_PAPEIS", 1):
            self.assertEqual([i["id"] for i, _, _ in C.papeis(d)], ["i1", "i3"], "passou do limite de códigos: o mesmo código ainda entra")
        self.assertEqual(C.aplicar(d, {"BOLA3": {"preco": 10.5, "em": "x"}}, "2026-11-15"), 2)
        i1, i2 = d["investimentos"][0], d["investimentos"][1]
        self.assertEqual((i1["valor"], i1["data_valor"], i1["cotacao"]), (1050.0, "2026-11-15", {"preco": 10.5, "em": "x"}))
        self.assertEqual((i2["valor"], i2["data_valor"]), (7, "2026-01-01"), "sem o preço dele, fica como estava")
        self.assertEqual(C.aplicar(d, {"BOLA3": {"preco": 10.5, "em": "x"}}, "2026-11-15"), 0, "nada mudou: nada a gravar")


class TestServidor(Base):
    def test_sem_chave(self):
        self.assertEqual(S.cotacoes_estado(), {"tem": False, "fim": "", "atualizado_em": "", "erro": "", "papeis": 3})
        self.assertFalse(S.cotacoes_na_hora())
        with self.assertRaisesRegex(ValueError, "Ponha a chave"):
            S.atualizar_cotacoes()
        for tok in ("", "curta", "com espaço no meio", "x" * 201):
            with self.assertRaisesRegex(ValueError, "Cole a chave"):
                S.cotacoes_mudar({"token": tok})
        with self.assertRaisesRegex(ValueError, "recusou a chave. A chave não foi guardada"):
            S.cotacoes_mudar({"token": "chave-errada-1234"})
        self.assertFalse(os.path.exists(S.BRAPI_ARQ))

    def test_guardar_a_chave_atualiza_os_papeis(self):
        rev = S.ler()["rev"]
        e = S.cotacoes_mudar({"token": f" {CHAVE} "})
        self.assertEqual((e["tem"], e["fim"], e["erro"], e["papeis"]), (True, "••••abcd", "", 3))
        self.assertTrue(e["atualizado_em"])
        self.assertNotIn(CHAVE, json.dumps(e), "a chave não volta para a tela")
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(stat.S_IMODE(os.stat(S.BRAPI_ARQ).st_mode), 0o600)
        d = S.ler()
        hoje = date.today().isoformat()
        self.assertEqual([(i["valor"], i["data_valor"]) for i in d["investimentos"]], [(1050.0, hoje), (250.0, hoje), (10.5, hoje), (500, "2026-01-01")])
        self.assertGreater(d["rev"], rev, "a tela vê a mudança pelo /api/rev")
        self.assertNotIn(CHAVE, json.dumps(d), "a chave fica fora dos dados (e das exportações)")
        self.assertEqual(len([p for p in self.brapi.pedidos if p[1] == "/quote/BOLA3"]), 2, "um pedido por código (a conferência e a atualização)")
        # um papel que a bolsa não conhece não para os outros; a chave recusada ou o limite, sim
        self.status = {"BOLA3": 404}
        self.precos["CASA11"] = 110
        e = S.cotacoes_mudar({"atualizar": True})
        self.assertEqual(e["erro"], "BOLA3 não foi encontrado na B3.")
        self.assertEqual(S.ler()["investimentos"][1]["valor"], 275.0)
        self.status = {"BOLA3": 429}
        self.precos["CASA11"] = 120
        self.assertIn("limite de consultas", S.atualizar_cotacoes()["erro"])
        self.assertEqual(S.ler()["investimentos"][1]["valor"], 275.0, "parou no limite: o resto fica para a próxima")
        self.assertEqual(S.cotacoes_mudar({"apagar": True})["tem"], False)

    def test_na_hora_de_6_em_6_horas_nos_dias_de_semana(self):
        S._brapi_gravar({"token": CHAVE})
        sexta, sabado = datetime(2026, 11, 13, 12, 0), datetime(2026, 11, 14, 12, 0)
        self.assertTrue(S.cotacoes_na_hora(sabado), "nunca atualizou: atualiza, mesmo no sábado")
        S._brapi_gravar({"token": CHAVE, "em": "2026-11-13T07:00:00"})
        self.assertFalse(S.cotacoes_na_hora(sexta), "há 5 horas")
        self.assertTrue(S.cotacoes_na_hora(datetime(2026, 11, 13, 13, 1)))
        self.assertFalse(S.cotacoes_na_hora(sabado), "fim de semana: a bolsa está fechada")
        d = S.ler()
        d["investimentos"] = d["investimentos"][3:]
        S.salvar(d, versao=False)
        self.assertFalse(S.cotacoes_na_hora(datetime(2026, 11, 13, 13, 1)), "sem papel com código, nada a buscar")
        S.cotacoes_mudar({"token": CHAVE})
        self.assertEqual([p[1] for p in self.brapi.pedidos], ["/quote/BBAS3"], "sem papel da casa, a conferência usa um qualquer; nada a atualizar")
        with open(S.BRAPI_ARQ, "w", encoding="utf-8") as f:
            f.write("[1]")
        self.assertEqual(S._brapi_ler(), {})
        with mock.patch.object(S, "atualizar_cotacoes", side_effect=RuntimeError("x")):
            S.cotacoes_sem_erro()

    def test_rotas(self):
        from tests.base import Servidor
        s = Servidor(env={"GERENCIA_BRAPI": self.brapi.url})
        self.addCleanup(s.parar)
        self.assertEqual(s.get("/api/cotacoes")[2]["tem"], False)
        st, _, r = s.post("/api/cotacoes", {"token": "x"})
        self.assertEqual((st, r), (400, {"erro": "Cole a chave da brapi (o token do painel dela)."}))
        st, _, r = s.post("/api/cotacoes", {"token": CHAVE})
        self.assertEqual((st, r["fim"]), (200, "••••abcd"))


class TestFerramentas(Base):
    def test_cadastrar_e_mudar_a_quantidade(self):
        d = S.ler()
        hoje = date(2026, 11, 15)
        t, mudou = F.chamar("novo_investimento", {"nome": "Bola", "tipo": "acoes", "codigo": "bola3", "quantidade": 50}, d, hoje)
        self.assertTrue(mudou)
        self.assertIn("50 de BOLA3 (o valor acompanha a cotação", t)
        novo = d["investimentos"][-1]
        self.assertEqual((novo["ticker"], novo["qtd"], novo["valor"]), ("BOLA3", 50.0, 0))
        for args, erro in (({"nome": "x", "tipo": "acoes", "codigo": "??", "quantidade": 1}, "codigo:"), ({"nome": "x", "tipo": "acoes", "codigo": "BOLA3"}, "juntos"),
                           ({"nome": "x", "tipo": "acoes", "quantidade": 3}, "juntos"), ({"nome": "x", "tipo": "cdb"}, "Falta o valor")):
            with self.assertRaisesRegex(definitions.ErroFerramenta, erro):
                F.chamar("novo_investimento", args, d, hoje)
        self.assertIn("O valor entra na próxima atualização", F.chamar("atualizar_investimento", {"id": novo["id"], "quantidade": 60}, d, hoje)[0])
        C.aplicar(d, {"BOLA3": {"preco": 10.5, "em": "x"}}, hoje.isoformat())
        t = F.chamar("atualizar_investimento", {"id": novo["id"], "quantidade": 80}, d, hoje)[0]
        self.assertEqual(t, "Atualizado: Bola: 80 de BOLA3 a R$ 10,50 = R$ 840,00 (antes R$ 630,00).")
        self.assertEqual((novo["qtd"], novo["valor"]), (80.0, 840.0))
        for args, erro in (({"id": "i4", "quantidade": 2}, "não tem código"), ({"id": novo["id"], "quantidade": 0}, "maior que zero"),
                           ({"id": novo["id"], "quantidade": 2, "saldo": 1}, "Mande um só")):
            with self.assertRaisesRegex(definitions.ErroFerramenta, erro):
                F.chamar("atualizar_investimento", args, d, hoje)
        lista = json.loads(F.chamar("investimentos", {}, d, hoje)[0])["investimentos"]
        it = next(x for x in lista if x["id"] == novo["id"])
        self.assertEqual((it["codigo"], it["quantidade"], it["cotacao"]), ("BOLA3", 80.0, 10.5))
        self.assertNotIn("codigo", next(x for x in lista if x["id"] == "i4"))

    def test_pelo_correria_o_papel_novo_ja_busca_a_cotacao(self):
        S._brapi_gravar({"token": CHAVE})
        idos = []
        with mock.patch.object(S.threading, "Thread", lambda *a, **k: mock.Mock(start=lambda: k.get("target") is S.cotacoes_sem_erro and idos.append(k["target"]))):
            S.usar_ferramenta({"nome": "novo_investimento", "argumentos": {"nome": "Casa", "tipo": "acoes", "codigo": "CASA11", "quantidade": 3}, "cliente": "Claude"})
            S.usar_ferramenta({"nome": "investimentos", "argumentos": {}, "cliente": "Claude"})
        self.assertEqual(idos, [S.cotacoes_sem_erro])

    def test_ferramenta_cotas_expoe_b3_para_correria(self):
        sem = json.loads(S.usar_ferramenta({"nome": "cotas", "argumentos": {}, "cliente": "CorrerIA"})["texto"])
        self.assertEqual(sem, {"app": "GerencIA", "apis": []})
        S.cotacoes_mudar({"token": CHAVE})
        com = json.loads(S.usar_ferramenta({"nome": "cotas", "argumentos": {}, "cliente": "CorrerIA"})["texto"])
        self.assertEqual(com["app"], "GerencIA")
        self.assertEqual(len(com["apis"]), 1)
        api_b3 = com["apis"][0]
        self.assertIn("B3", api_b3["nome"])
        self.assertEqual(api_b3["periodo"], "mes")
        self.assertGreaterEqual(api_b3["usadas"], 1)
        self.assertEqual((api_b3["limite"], api_b3["restam"], api_b3["real"]), (1000, 1000 - api_b3["usadas"], True))
        with mock.patch.object(C, "read_quota", lambda headers, now=None: {}):
            S.cotacoes_mudar({"token": CHAVE})
        self.assertEqual(json.loads(S.usar_ferramenta({"nome": "cotas", "argumentos": {}, "cliente": "CorrerIA"})["texto"])["apis"], [], "sem o limite dito pela brapi, nenhum número inventado")


class TestQuota(unittest.TestCase):
    """A cota do plano, pelo cabeçalho de cada resposta."""
    NOW = datetime(2027, 1, 5, 10)

    def read(self, limit, left, reset=None):
        return C.read_quota({k: v for k, v in (("RateLimit-Limit", limit), ("RateLimit-Remaining", left), ("RateLimit-Reset", reset)) if v is not None}, self.NOW)

    def test_what_the_header_says(self):
        self.assertEqual(self.read("1000", "940", str(10 * 86400)), {"limite": 1000, "restam": 940, "renova": "2027-01-15T10:00:00"})
        self.assertEqual(self.read("1000;w=2592000", " 0 ", str(int(datetime(2027, 1, 20).timestamp()))), {"limite": 1000, "restam": 0, "renova": "2027-01-20T00:00:00"}, "o próprio dia, em vez dos segundos")
        self.assertEqual(self.read("1000", "3", "60")["restam"], 3, "a cota que volta em um minuto ainda é a do plano")
        self.assertEqual(self.read("1000", "3"), {"limite": 1000, "restam": 3, "renova": ""})
        self.assertEqual(self.read("1000", "3", "99999999999999"), {"limite": 1000, "restam": 3, "renova": ""})
        for limit, left, reset in (("20", "19", "60"), (None, None, None), ("0", "0", None), ("x", "1", None), ("1000", None, None), ("10", "11", None), ("1" * 13, "1", None)):
            self.assertEqual(self.read(limit, left, reset), {}, f"{limit} {left} {reset}: a trava por minuto, ou nada que valha")

    def test_when_it_ends(self):
        self.assertEqual(C._over({"limite": 1000, "restam": 0, "renova": "2027-01-21T10:00:00"}), "O limite de consultas da brapi acabou. Volta em 21/01.")
        self.assertEqual(C._over({}), "O limite de consultas da brapi acabou.")
        self.assertIn("pediu um tempo", C._over({"limite": 1000, "restam": 500, "renova": ""}))

    def quota(self, **plan):
        return S._brapi_cota({"plano": {"limite": 1000, "restam": 400, "renova": "2027-01-15T10:00:00", **plan}, "cota": {"mes": S.agora_iso()[:7], "usadas": 9}}, self.NOW)

    def test_the_quota_on_the_screen(self):
        self.assertEqual(self.quota(), {"usadas": 600, "limite": 1000, "restam": 400, "renova": "2027-01-15T10:00:00", "real": True})
        self.assertEqual(self.quota(renova="2027-01-05T09:00:00"), {"usadas": 0, "limite": 1000, "restam": 1000, "renova": "", "real": True}, "já voltou")
        for bad in ({"limite": None}, {"limite": 0, "restam": 0}, {"restam": 1001}, {"restam": True}, {"limite": "1000"}):
            self.assertEqual(self.quota(**bad), {"usadas": 9, "limite": None, "restam": None, "renova": "", "real": False}, bad)

    def test_a_short_quota_slows_down(self):
        pause = lambda codes, **plan: S._pause({"plano": {"limite": 1000, "restam": 1000, "renova": "2027-02-04T10:00:00", **plan}}, codes, self.NOW).total_seconds() / 3600  # noqa: E731
        self.assertEqual((pause(5), pause(0)), (6, 6))
        self.assertEqual(pause(20), 15, "30 dias para 49 voltas")
        self.assertEqual(pause(20, restam=30), 720, "não dá nem uma volta: espera a cota")
        self.assertEqual((pause(20, renova=""), S._pause({}, 40, self.NOW).total_seconds() / 3600), (6, 6))


if __name__ == "__main__":
    unittest.main()
