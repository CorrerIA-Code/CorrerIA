"""O que vai sair dos streamings da casa, pelo Movie of the Night. O serviço é de mentira (as respostas têm a forma da documentação dele) e a casa é
inventada (Ana e Beto)."""
import json
import os
import threading
import time
import unittest
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import unittest.mock as mock
from urllib.parse import parse_qs, urlparse

from tests import support
from tests.support import S, pedir

from services import leaving_soon as SD  # noqa: E402

ANA, BETO = "person.ana", "person.beto"
CHAVE = "chave-inventada-0001"


def seg(dia, hora=12):
    return int(datetime.fromisoformat(f"{dia}T{hora:02d}:00:00").timestamp())


def muda(show, servico, dia=None, **mais):
    return dict({"changeType": "expiring", "itemType": "show", "showId": str(show), "showType": "movie", "service": {"id": servico, "name": servico},
                 "streamingOptionType": "subscription", "link": "https://exemplo.test/x"}, **({"timestamp": seg(dia)} if dia else {}), **mais)


class Falso:
    """O Movie of the Night de mentira: as páginas em ordem, com o cursor."""

    def __init__(self):
        self.paginas, self.codigo, self.pedidos, self.corpo = [], 200, [], None
        dono = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
                dono.pedidos.append(dict(q, rota=urlparse(self.path).path, chave=self.headers.get("X-API-Key")))
                i = int(q.get("cursor") or 0)
                mudas, shows = dono.paginas[i] if i < len(dono.paginas) else ([], {})
                mais = i + 1 < len(dono.paginas)
                x = dict({"changes": mudas, "shows": shows, "hasMore": mais}, **({"nextCursor": str(i + 1)} if mais else {}))
                b = dono.corpo if dono.corpo is not None else json.dumps(x if dono.codigo == 200 else {"message": "erro"}).encode()
                self.send_response(dono.codigo)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def fim(self):
        self.srv.shutdown()
        self.srv.server_close()


def tit(i, tipo, nome, tmdb, onde=(), **k):
    return dict({"id": f"t0000{'a' if tipo == 'serie' else 'f'}{i:03d}", "tipo": tipo, "tmdb": tmdb, "nome": nome, "situacao": "quero", "quem": [], "criado": "2026-11-01T10:00:00",
                 "atualizado": "2026-11-01T10:00:00", "onde": {"assinatura": list(onde), "gratis": [], "alugar": [], "comprar": []}}, **k)


class Base(unittest.TestCase):
    def setUp(self):
        support.limpar()
        support.fixar_hoje(self)  # 2026-11-24, 10:00
        self.api = Falso()
        self.addCleanup(self.api.fim)
        for alvo in (mock.patch.object(S, "MOTN_API", self.api.url),):
            alvo.start()
            self.addCleanup(alvo.stop)
        for arq in (S.SAIDAS_ARQ, S.SEGREDOS_ARQ):
            if os.path.exists(arq):
                os.remove(arq)
        self.avisos = []
        pessoas = [{"id": ANA, "nome": "Ana", "celulares": ["notify.mobile_app_ana"]}, {"id": BETO, "nome": "Beto", "celulares": ["notify.mobile_app_beto"]}]
        for nome, f in (("pessoas", lambda: pessoas), ("enviar", lambda cels, texto, tag, caminho, canal: self.avisos.append((cels, texto, tag, canal)) or len(cels))):
            p = mock.patch.object(S.AVISOS, nome, f)
            p.start()
            self.addCleanup(p.stop)

    def casa(self, *titulos, chave=True, **ajustes):
        d = S.ler()
        d["titulos"] = list(titulos)
        d["ajustes"].update(dict({"servicos": {"Netflix": True, "HBO Max": True}, "quem": True}, **ajustes))
        with S.TRAVA:
            S.salvar_titulos(S.R.limpar_dados(d))
        if chave:
            S.safe_files.gravar(S.SEGREDOS_ARQ, json.dumps({"movie_of_the_night": CHAVE}), 0o600)

    def le(self):
        return S.saidas_da_lista(S.ler())


class OServico(Base):
    def test_o_que_sai_em_varias_paginas(self):
        self.api.paginas = [([muda(1, "netflix", "2026-11-29"), muda(2, "hbo", "2026-12-01")], {"1": {"tmdbId": "movie/101"}, "2": {"tmdbId": "tv/202"}}),
                            ([muda(1, "hbo", "2026-12-10"), muda(3, "netflix", "2026-12-02")], {"1": {"tmdbId": "movie/101"}, "3": {"tmdbId": "movie/103"}})]
        x = SD.Saidas(CHAVE, self.api.url).do_brasil(["Netflix", "HBO Max", "Globo Inventada"])
        self.assertEqual(x, {"filme:101": {"Netflix": "2026-11-29", "HBO Max": "2026-12-10"}, "serie:202": {"HBO Max": "2026-12-01"}, "filme:103": {"Netflix": "2026-12-02"}})
        p = self.api.pedidos
        self.assertEqual([(y["rota"], y["country"], y["change_type"], y["item_type"], y["catalogs"], y.get("cursor"), y["chave"]) for y in p],
                         [("/changes", "br", "expiring", "show", "netflix.subscription,hbo.subscription", None, CHAVE), ("/changes", "br", "expiring", "show", "netflix.subscription,hbo.subscription", "1", CHAVE)])

    def test_o_que_nao_serve_fica_de_fora(self):
        self.api.paginas = [([muda(1, "netflix"), muda(2, "outro", "2026-11-29"), muda(3, "netflix", "2026-11-29"), muda(4, "netflix", "2026-11-29"), "x", muda(5, "netflix", timestamp="depois"),
                              dict(muda(1, "netflix", "2026-11-29"), service=None)], {"1": {"tmdbId": "movie/1"}, "2": {"tmdbId": "movie/2"}, "3": {"tmdbId": "pessoa/3"}, "4": "x", "5": {"tmdbId": "movie/5"}})]
        self.assertEqual(SD.Saidas(CHAVE, self.api.url).do_brasil(["Netflix"]), {})
        self.assertEqual(SD.Saidas(CHAVE, self.api.url).do_brasil(["Univer Vídeo"]), {}, "sem nenhum que ele conhece")
        self.assertEqual(len(self.api.pedidos), 1, "e sem perguntar nada")

    def test_no_maximo_25_paginas(self):
        self.api.paginas = [([], {})] * 40
        SD.Saidas(CHAVE, self.api.url).do_brasil(["Netflix"])
        self.assertEqual(len(self.api.pedidos), 25)

    def test_os_erros_em_frases(self):
        for codigo, trecho in ((401, "não aceitou a chave"), (403, "não aceitou a chave"), (429, "do mês acabaram"), (500, "um erro (500)")):
            self.api.codigo = codigo
            with self.assertRaisesRegex(SD.ErroSaidas, trecho.replace("(", r"\(").replace(")", r"\)")):
                SD.Saidas(CHAVE, self.api.url).testar()
        self.api.codigo = 200
        for corpo, trecho in ((b"<html>", "não respondeu"), (b"[]", "não entendeu"), (b'{"changes": 1}', "não entendeu")):
            self.api.corpo = corpo
            with self.assertRaisesRegex(SD.ErroSaidas, trecho):
                SD.Saidas(CHAVE, self.api.url).testar()
        with self.assertRaisesRegex(SD.ErroSaidas, "não respondeu"):
            SD.Saidas(CHAVE, "http://127.0.0.1:9").testar()

    def test_o_arquivo_estragado_nao_derruba(self):
        self.assertEqual(SD.limpar(None)["itens"], {})
        m = SD.limpar({"itens": {"filme:1": {"Netflix": "2026-12-01", "Outro": "2026-12-01", "HBO Max": "2026-02-31"}, "filme:2": 3}, "avisado": "ontem", "casa": ["Netflix", 3], "erro": "x" * 999})
        self.assertEqual((m["itens"], m["avisado"], m["casa"], len(m["erro"])), ({"filme:1": {"Netflix": "2026-12-01"}}, "", ["Netflix"], 200))
        with open(S.SAIDAS_ARQ, "w", encoding="utf-8") as f:
            f.write("{")
        self.assertEqual(S.saidas_ler(), SD.limpar({}))


class NaLista(Base):
    def dados(self, **itens):
        S._gravar_json(S.SAIDAS_ARQ, {"em": "2026-11-24T09:00:00", "tentativa": "2026-11-24T09:00:00", "casa": ["Netflix", "HBO Max"], "itens": {k.replace("_", ":"): v for k, v in itens.items()}})

    def test_so_quando_sai_de_todos_os_da_casa(self):
        self.casa(tit(1, "filme", "Rio Lua", 101, ["Netflix"]), tit(2, "filme", "Vale Cinza", 103, ["Netflix", "HBO Max"]), tit(3, "filme", "Torre", 105, ["Netflix", "HBO Max"]),
                  tit(4, "filme", "Já visto", 106, ["Netflix"], situacao="visto"), tit(5, "filme", "Já saiu", 107, ["Netflix"]), tit(1, "serie", "Mar Alto", 101, ["Netflix"]))
        n = {"Netflix": "2026-11-29"}
        self.dados(filme_101=n, filme_103=n, filme_105=dict(n, **{"HBO Max": "2026-12-05"}), filme_106=n, filme_107={"Netflix": "2026-11-23"})
        self.assertEqual(self.le(), {"t0000f001": {"dia": "2026-11-29", "onde": "Netflix"}, "t0000f003": {"dia": "2026-12-05", "onde": "HBO Max"}},
                         "no HBO Max o Vale Cinza fica; a Torre sai dos dois, e vale o último dia; a série com o mesmo número é outra coisa")
        self.assertEqual(S.estado()["saem"], self.le())
        d = S.ler()
        d["ajustes"]["servicos"] = {"HBO Max": True}
        with S.TRAVA:
            S.salvar_titulos(d)
        self.assertEqual(self.le(), {"t0000f003": {"dia": "2026-12-05", "onde": "HBO Max"}}, "a casa não assina mais a Netflix")

    def test_sem_a_chave_nada(self):
        self.casa(tit(1, "filme", "Rio Lua", 101, ["Netflix"]), chave=False)
        self.dados(filme_101={"Netflix": "2026-11-29"})
        self.assertEqual((self.le(), S.estado_saidas()), ({}, {"chave": False, "fim": "", "erro": "", "lida": False}))
        self.assertEqual(S.saidas_volta(), 0)
        self.assertFalse(S.saidas_atualizar())

    def test_as_ferramentas(self):
        self.casa(tit(1, "filme", "Rio Lua", 101, ["Netflix"]), tit(2, "filme", "Antes de Tudo", 103, ["Netflix"]), tit(3, "filme", "Longe", 104, ["Netflix"]))
        self.dados(filme_101={"Netflix": "2026-11-29"}, filme_104={"Netflix": "2026-12-20"})
        d = S.ler()
        d["ajustes"]["correria"] = True
        with S.TRAVA:
            S.salvar_titulos(d)
        usa = lambda nome, **a: S.usar_ferramenta({"nome": nome, "argumentos": a})["texto"]  # noqa: E731
        self.assertIn("Netflix: sai em 5 dias (29/11/2026).", usa("ver", titulo="Rio Lua"))
        self.assertNotIn("sai em", usa("ver", titulo="Antes de Tudo"))
        linhas = usa("sugerir").split("\n")
        self.assertIn("Rio Lua", linhas[1], "o que sai nesta semana vem antes")
        self.assertIn("Netflix: sai em 5 dias (29/11/2026)", linhas[1])
        self.assertNotIn("20/12/2026", "\n".join(linhas))
        self.assertIn("Netflix: sai em 5 dias (29/11/2026)", usa("agora"))
        self.assertNotIn("Longe", usa("agora"))
        self.assertIn("avisar_antes_de_sair", usa("opcoes"))
        usa("mudar_opcoes", avisar_antes_de_sair=True)
        self.assertTrue(S.ler()["ajustes"]["ser_saida"])

    def test_as_frases(self):
        f = lambda dia: SD.frase({"dia": dia, "onde": "MUBI"}, "2026-11-24")  # noqa: E731
        self.assertEqual([f("2026-11-24"), f("2026-11-25"), f("2026-12-01")], ["MUBI: sai hoje", "MUBI: sai amanhã", "MUBI: sai em 7 dias (01/12/2026)"])
        t = SD.texto([(f"Filme {i}", {"dia": "2026-11-29", "onde": "Netflix"}) for i in range(9)])
        self.assertEqual((t["title"], t["message"].split("\n")[0], t["message"].split("\n")[-1]), ("⏳ Sai do streaming esta semana: 9 títulos", "Filme 0: Netflix, 29/11", "e mais 3"))


class AVolta(Base):
    def pagina(self, dia="2026-11-29"):
        self.api.paginas = [([muda(1, "netflix", dia)], {"1": {"tmdbId": "movie/101"}})]

    def test_de_2_em_2_dias_e_quando_a_casa_marca_outro(self):
        self.casa(tit(1, "filme", "Rio Lua", 101, ["Netflix"]))
        self.pagina()
        rev, t0 = S.ler()["rev"], datetime(2026, 11, 24, 10, 0)
        S.saidas_volta(t0)
        self.assertEqual((len(self.api.pedidos), list(self.le())), (1, ["t0000f001"]))
        self.assertGreater(S.ler()["rev"], rev, "as telas abertas ficam sabendo")
        rev = S.ler()["rev"]
        S.saidas_volta(t0 + timedelta(days=1))
        self.assertEqual(len(self.api.pedidos), 1)
        S.saidas_volta(t0 + timedelta(days=2))
        self.assertEqual((len(self.api.pedidos), S.ler()["rev"]), (2, rev), "nada mudou: nem uma gravação")
        d = S.ler()
        d["ajustes"]["servicos"]["MUBI"] = True
        with S.TRAVA:
            S.salvar_titulos(d)
        S.saidas_volta(t0 + timedelta(minutes=10))
        self.assertEqual(len(self.api.pedidos), 2, "marcou agora: espera meia hora")
        S.saidas_volta(t0 + timedelta(minutes=30))
        self.assertEqual(self.api.pedidos[-1]["catalogs"], "netflix.subscription,hbo.subscription,mubi.subscription")

    def test_sem_resposta_vale_a_de_antes(self):
        self.casa(tit(1, "filme", "Rio Lua", 101, ["Netflix"]))
        self.pagina()
        S.saidas_atualizar()
        self.api.codigo = 429
        self.assertTrue(S.saidas_atualizar(), "o erro aparece na tela")
        self.assertEqual((list(self.le()), "do mês acabaram" in S.estado_saidas()["erro"]), (["t0000f001"], True))
        n = len(self.api.pedidos)
        S.saidas_volta(datetime(2026, 11, 24, 15, 0))
        self.assertEqual(len(self.api.pedidos), n)

    def test_sem_streaming_marcado_nao_pergunta(self):
        self.casa(tit(1, "filme", "Rio Lua", 101, ["Netflix"]), servicos={})
        self.assertEqual((S.saidas_volta(), S.saidas_atualizar(), self.api.pedidos), (0, False, []))

    def test_o_aviso_da_semana(self):
        self.casa(tit(1, "filme", "Rio Lua", 101, ["Netflix"], quem=[ANA]), tit(2, "filme", "Vale", 103, ["Netflix"]), ser_saida=True, ser_para=[ANA, BETO])
        self.api.paginas = [([muda(1, "netflix", "2026-11-29"), muda(2, "netflix", "2026-11-30")], {"1": {"tmdbId": "movie/101"}, "2": {"tmdbId": "movie/103"}})]
        self.assertEqual(S.saidas_volta(datetime(2026, 11, 24, 9, 50)), 0, "antes do Horário")
        self.assertEqual(S.saidas_volta(datetime(2026, 11, 24, 10, 5)), 2)
        self.assertEqual([(c, t["title"], t["message"], tag, canal) for c, t, tag, canal in self.avisos],
                         [(["notify.mobile_app_ana"], "⏳ Sai do streaming esta semana: 2 títulos", "Rio Lua: Netflix, 29/11\nVale: Netflix, 30/11", "odisseia-saidas", "Streamings da casa"),
                          (["notify.mobile_app_beto"], "⏳ Sai do streaming esta semana", "Vale: Netflix, 30/11", "odisseia-saidas", "Streamings da casa")])
        self.assertEqual(S.saidas_volta(datetime(2026, 11, 25, 10, 5)), 0, "um por semana")
        for a in ({"ser_saida": False}, {"ser_para": []}):
            S._gravar_json(S.SAIDAS_ARQ, dict(S.saidas_ler(), avisado=""))
            d = S.ler()
            d["ajustes"].update(dict({"ser_saida": True, "ser_para": [ANA]}, **a))
            self.assertEqual(S.saidas_avisar(d, datetime(2026, 11, 24, 10, 5)), 0)

    def test_nada_nesta_semana_ou_sem_as_pessoas(self):
        self.casa(tit(1, "filme", "Rio Lua", 101, ["Netflix"]), ser_saida=True, ser_para=[ANA])
        self.pagina("2026-12-20")
        self.assertEqual(S.saidas_volta(datetime(2026, 11, 24, 10, 5)), 0)
        self.pagina("2026-11-25")
        S.saidas_atualizar()

        def cai():
            raise ValueError("sem o Home Assistant")
        with mock.patch.object(S.AVISOS, "pessoas", cai):
            self.assertEqual(S.saidas_avisar(S.ler(), datetime(2026, 11, 24, 10, 5)), 0)
        self.assertEqual(S.saidas_ler()["avisado"], "", "tenta de novo depois")


class AChave(Base):
    def setUp(self):
        super().setUp()
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def test_salvar_testa_e_ja_le(self):
        self.casa(tit(1, "filme", "Rio Lua", 101, ["Netflix"]), chave=False)
        self.api.paginas = [([muda(1, "netflix", "2026-11-29")], {"1": {"tmdbId": "movie/101"}})]
        x = S.salvar_saidas({"chave": f"  {CHAVE} "})
        for _ in range(100):  # a primeira leitura vai numa linha à parte
            if S.saidas_ler()["em"]:
                break
            time.sleep(0.05)
        self.assertEqual((x["chave"], x["fim"], list(self.le()), S.estado_saidas()["lida"]), (True, "••••0001", ["t0000f001"], True))
        self.assertNotIn(CHAVE, json.dumps(S.estado(), ensure_ascii=False), "a tela só vê o fim")
        self.assertEqual(S.salvar_saidas({"chave": ""}), {"chave": False, "fim": "", "erro": "", "lida": False})
        self.assertEqual((self.le(), S.saidas_ler()["itens"]), ({}, {}))

    def test_a_chave_errada_nao_entra(self):
        self.casa(chave=False)
        st, r = pedir(self.base, "POST", "/api/saidas", {"chave": "curta"})[:2]
        self.assertEqual((st, "não parece" in r["erro"]), (400, True))
        self.api.codigo = 401
        st, r = pedir(self.base, "POST", "/api/saidas", {"chave": CHAVE})[:2]
        self.assertGreaterEqual(st, 400)
        self.assertIn("não aceitou a chave", r["erro"])
        self.assertFalse(S.estado_saidas()["chave"])


if __name__ == "__main__":
    unittest.main()
