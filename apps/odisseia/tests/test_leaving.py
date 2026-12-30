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
from tests.support import S, ask_for

from services import leaving_soon as SD  # noqa: E402

ANA, BETO = "person.ana", "person.beto"
KEY = "chave-inventada-0001"


def sec(day, hour=12):
    return int(datetime.fromisoformat(f"{day}T{hour:02d}:00:00").timestamp())


def change(show, service, day=None, **more):
    return dict({"changeType": "expiring", "itemType": "show", "showId": str(show), "showType": "movie", "service": {"id": service, "name": service},
                 "streamingOptionType": "subscription", "link": "https://exemplo.test/x"}, **({"timestamp": sec(day)} if day else {}), **more)


class Fake:
    """O Movie of the Night de mentira: as páginas em ordem, com o cursor."""

    def __init__(self):
        self.pages, self.code, self.requests, self.body = [], 200, [], None
        owner = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
                owner.requests.append(dict(q, rota=urlparse(self.path).path, chave=self.headers.get("X-API-Key")))
                i = int(q.get("cursor") or 0)
                silent_list, shows = owner.pages[i] if i < len(owner.pages) else ([], {})
                more = i + 1 < len(owner.pages)
                x = dict({"changes": silent_list, "shows": shows, "hasMore": more}, **({"nextCursor": str(i + 1)} if more else {}))
                b = owner.body if owner.body is not None else json.dumps(x if owner.code == 200 else {"message": "erro"}).encode()
                self.send_response(owner.code)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def end(self):
        self.srv.shutdown()
        self.srv.server_close()


def tit(i, kind, name, tmdb, where=(), **k):
    return dict({"id": f"t0000{'a' if kind == 'serie' else 'f'}{i:03d}", "tipo": kind, "tmdb": tmdb, "nome": name, "situacao": "quero", "quem": [], "criado": "2026-11-01T10:00:00",
                 "atualizado": "2026-11-01T10:00:00", "onde": {"assinatura": list(where), "gratis": [], "alugar": [], "comprar": []}}, **k)


class Base(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)  # 2026-11-24, 10:00
        self.api = Fake()
        self.addCleanup(self.api.end)
        for target in (mock.patch.object(S, "MOTN_API", self.api.url),):
            target.start()
            self.addCleanup(target.stop)
        for file in (S.RELEASES_DATES_FILE, S.SECRETS_PATH):
            if os.path.exists(file):
                os.remove(file)
        self.notices = []
        people_list = [{"id": ANA, "nome": "Ana", "celulares": ["notify.mobile_app_ana"]}, {"id": BETO, "nome": "Beto", "celulares": ["notify.mobile_app_beto"]}]
        for name, f in (("people_list", lambda: people_list), ("submit", lambda cels, text, tag, full_path, channel: self.notices.append((cels, text, tag, channel)) or len(cels))):
            p = mock.patch.object(S.NOTICES, name, f)
            p.start()
            self.addCleanup(p.stop)

    def home(self, *title_list, key=True, **settings):
        d = S.read()
        d["titulos"] = list(title_list)
        d["ajustes"].update(dict({"servicos": {"Netflix": True, "HBO Max": True}, "quem": True}, **settings))
        with S.LOCK:
            S.save_titles(S.R.clear_data(d))
        if key:
            S.safe_files.write(S.SECRETS_PATH, json.dumps({"movie_of_the_night": KEY}), 0o600)

    def le(self):
        return S.list_exits(S.read())


class TheService(Base):
    def test_o_que_sai_em_varias_paginas(self):
        self.api.pages = [([change(1, "netflix", "2026-11-29"), change(2, "hbo", "2026-12-01")], {"1": {"tmdbId": "movie/101"}, "2": {"tmdbId": "tv/202"}}),
                            ([change(1, "hbo", "2026-12-10"), change(3, "netflix", "2026-12-02")], {"1": {"tmdbId": "movie/101"}, "3": {"tmdbId": "movie/103"}})]
        x = SD.LeavingTitles(KEY, self.api.url).from_brazil(["Netflix", "HBO Max", "Globo Inventada"])
        self.assertEqual(x, {"filme:101": {"Netflix": "2026-11-29", "HBO Max": "2026-12-10"}, "serie:202": {"HBO Max": "2026-12-01"}, "filme:103": {"Netflix": "2026-12-02"}})
        p = self.api.requests
        self.assertEqual([(y["rota"], y["country"], y["change_type"], y["item_type"], y["catalogs"], y.get("cursor"), y["chave"]) for y in p],
                         [("/changes", "br", "expiring", "show", "netflix.subscription,hbo.subscription", None, KEY), ("/changes", "br", "expiring", "show", "netflix.subscription,hbo.subscription", "1", KEY)])

    def test_o_que_nao_serve_fica_de_fora(self):
        self.api.pages = [([change(1, "netflix"), change(2, "outro", "2026-11-29"), change(3, "netflix", "2026-11-29"), change(4, "netflix", "2026-11-29"), "x", change(5, "netflix", timestamp="depois"),
                              dict(change(1, "netflix", "2026-11-29"), service=None)], {"1": {"tmdbId": "movie/1"}, "2": {"tmdbId": "movie/2"}, "3": {"tmdbId": "pessoa/3"}, "4": "x", "5": {"tmdbId": "movie/5"}})]
        self.assertEqual(SD.LeavingTitles(KEY, self.api.url).from_brazil(["Netflix"]), {})
        self.assertEqual(SD.LeavingTitles(KEY, self.api.url).from_brazil(["Univer Vídeo"]), {}, "sem nenhum que ele conhece")
        self.assertEqual(len(self.api.requests), 1, "e sem perguntar nada")

    def test_no_maximo_25_paginas(self):
        self.api.pages = [([], {})] * 40
        SD.LeavingTitles(KEY, self.api.url).from_brazil(["Netflix"])
        self.assertEqual(len(self.api.requests), 25)

    def test_os_erros_em_frases(self):
        for code, excerpt in ((401, "não aceitou a chave"), (403, "não aceitou a chave"), (429, "do mês acabaram"), (500, "um erro (500)")):
            self.api.code = code
            with self.assertRaisesRegex(SD.LeavingError, excerpt.replace("(", r"\(").replace(")", r"\)")):
                SD.LeavingTitles(KEY, self.api.url).testar()
        self.api.code = 200
        for body, excerpt in ((b"<html>", "não respondeu"), (b"[]", "não entendeu"), (b'{"changes": 1}', "não entendeu")):
            self.api.body = body
            with self.assertRaisesRegex(SD.LeavingError, excerpt):
                SD.LeavingTitles(KEY, self.api.url).testar()
        with self.assertRaisesRegex(SD.LeavingError, "não respondeu"):
            SD.LeavingTitles(KEY, "http://127.0.0.1:9").testar()

    def test_o_arquivo_estragado_nao_derruba(self):
        self.assertEqual(SD.clear(None)["itens"], {})
        m = SD.clear({"itens": {"filme:1": {"Netflix": "2026-12-01", "Outro": "2026-12-01", "HBO Max": "2026-02-31"}, "filme:2": 3}, "avisado": "ontem", "casa": ["Netflix", 3], "erro": "x" * 999})
        self.assertEqual((m["itens"], m["avisado"], m["casa"], len(m["erro"])), ({"filme:1": {"Netflix": "2026-12-01"}}, "", ["Netflix"], 200))
        with open(S.RELEASES_DATES_FILE, "w", encoding="utf-8") as f:
            f.write("{")
        self.assertEqual(S.exits_read(), SD.clear({}))


class InList(Base):
    def data(self, **items):
        S._write_json(S.RELEASES_DATES_FILE, {"em": "2026-11-24T09:00:00", "tentativa": "2026-11-24T09:00:00", "casa": ["Netflix", "HBO Max"], "itens": {k.replace("_", ":"): v for k, v in items.items()}})

    def test_so_quando_sai_de_todos_os_da_casa(self):
        self.home(tit(1, "filme", "Rio Lua", 101, ["Netflix"]), tit(2, "filme", "Vale Cinza", 103, ["Netflix", "HBO Max"]), tit(3, "filme", "Torre", 105, ["Netflix", "HBO Max"]),
                  tit(4, "filme", "Já visto", 106, ["Netflix"], situacao="visto"), tit(5, "filme", "Já saiu", 107, ["Netflix"]), tit(1, "serie", "Mar Alto", 101, ["Netflix"]))
        n = {"Netflix": "2026-11-29"}
        self.data(filme_101=n, filme_103=n, filme_105=dict(n, **{"HBO Max": "2026-12-05"}), filme_106=n, filme_107={"Netflix": "2026-11-23"})
        self.assertEqual(self.le(), {"t0000f001": {"dia": "2026-11-29", "onde": "Netflix"}, "t0000f003": {"dia": "2026-12-05", "onde": "HBO Max"}},
                         "no HBO Max o Vale Cinza fica; a Torre sai dos dois, e vale o último dia; a série com o mesmo número é outra coisa")
        self.assertEqual(S.options_state()["saem"], self.le())
        d = S.read()
        d["ajustes"]["servicos"] = {"HBO Max": True}
        with S.LOCK:
            S.save_titles(d)
        self.assertEqual(self.le(), {"t0000f003": {"dia": "2026-12-05", "onde": "HBO Max"}}, "a casa não assina mais a Netflix")

    def test_sem_a_chave_nada(self):
        self.home(tit(1, "filme", "Rio Lua", 101, ["Netflix"]), key=False)
        self.data(filme_101={"Netflix": "2026-11-29"})
        self.assertEqual((self.le(), S.outputs_state()), ({}, {"chave": False, "fim": "", "erro": "", "lida": False}))
        self.assertEqual(S.exits_return(), 0)
        self.assertFalse(S.exits_refresh())

    def test_as_ferramentas(self):
        self.home(tit(1, "filme", "Rio Lua", 101, ["Netflix"]), tit(2, "filme", "Antes de Tudo", 103, ["Netflix"]), tit(3, "filme", "Longe", 104, ["Netflix"]))
        self.data(filme_101={"Netflix": "2026-11-29"}, filme_104={"Netflix": "2026-12-20"})
        d = S.read()
        d["ajustes"]["correria"] = True
        with S.LOCK:
            S.save_titles(d)
        uses = lambda name, **a: S.use_tool({"nome": name, "argumentos": a})["texto"]  # noqa: E731
        self.assertIn("Netflix: sai em 5 dias (29/11/2026).", uses("ver", titulo="Rio Lua"))
        self.assertNotIn("sai em", uses("ver", titulo="Antes de Tudo"))
        rows = uses("sugerir").split("\n")
        self.assertIn("Rio Lua", rows[1], "o que sai nesta semana vem antes")
        self.assertIn("Netflix: sai em 5 dias (29/11/2026)", rows[1])
        self.assertNotIn("20/12/2026", "\n".join(rows))
        self.assertIn("Netflix: sai em 5 dias (29/11/2026)", uses("agora"))
        self.assertNotIn("Longe", uses("agora"))
        self.assertIn("avisar_antes_de_sair", uses("opcoes"))
        uses("mudar_opcoes", avisar_antes_de_sair=True)
        self.assertTrue(S.read()["ajustes"]["ser_saida"])

    def test_as_frases(self):
        f = lambda day: SD.sentence({"dia": day, "onde": "MUBI"}, "2026-11-24")  # noqa: E731
        self.assertEqual([f("2026-11-24"), f("2026-11-25"), f("2026-12-01")], ["MUBI: sai hoje", "MUBI: sai amanhã", "MUBI: sai em 7 dias (01/12/2026)"])
        t = SD.text([(f"Filme {i}", {"dia": "2026-11-29", "onde": "Netflix"}) for i in range(9)])
        self.assertEqual((t["title"], t["message"].split("\n")[0], t["message"].split("\n")[-1]), ("⏳ Sai do streaming esta semana: 9 títulos", "Filme 0: Netflix, 29/11", "e mais 3"))


class TheReturn(Base):
    def page(self, day="2026-11-29"):
        self.api.pages = [([change(1, "netflix", day)], {"1": {"tmdbId": "movie/101"}})]

    def test_de_2_em_2_dias_e_quando_a_casa_marca_outro(self):
        self.home(tit(1, "filme", "Rio Lua", 101, ["Netflix"]))
        self.page()
        rev, t0 = S.read()["rev"], datetime(2026, 11, 24, 10, 0)
        S.exits_return(t0)
        self.assertEqual((len(self.api.requests), list(self.le())), (1, ["t0000f001"]))
        self.assertGreater(S.read()["rev"], rev, "as telas abertas ficam sabendo")
        rev = S.read()["rev"]
        S.exits_return(t0 + timedelta(days=1))
        self.assertEqual(len(self.api.requests), 1)
        S.exits_return(t0 + timedelta(days=2))
        self.assertEqual((len(self.api.requests), S.read()["rev"]), (2, rev), "nada mudou: nem uma gravação")
        d = S.read()
        d["ajustes"]["servicos"]["MUBI"] = True
        with S.LOCK:
            S.save_titles(d)
        S.exits_return(t0 + timedelta(minutes=10))
        self.assertEqual(len(self.api.requests), 2, "marcou agora: espera meia hora")
        S.exits_return(t0 + timedelta(minutes=30))
        self.assertEqual(self.api.requests[-1]["catalogs"], "netflix.subscription,hbo.subscription,mubi.subscription")

    def test_sem_resposta_vale_a_de_antes(self):
        self.home(tit(1, "filme", "Rio Lua", 101, ["Netflix"]))
        self.page()
        S.exits_refresh()
        self.api.code = 429
        self.assertTrue(S.exits_refresh(), "o erro aparece na tela")
        self.assertEqual((list(self.le()), "do mês acabaram" in S.outputs_state()["erro"]), (["t0000f001"], True))
        n = len(self.api.requests)
        S.exits_return(datetime(2026, 11, 24, 15, 0))
        self.assertEqual(len(self.api.requests), n)

    def test_sem_streaming_marcado_nao_pergunta(self):
        self.home(tit(1, "filme", "Rio Lua", 101, ["Netflix"]), servicos={})
        self.assertEqual((S.exits_return(), S.exits_refresh(), self.api.requests), (0, False, []))

    def test_o_aviso_da_semana(self):
        self.home(tit(1, "filme", "Rio Lua", 101, ["Netflix"], quem=[ANA]), tit(2, "filme", "Vale", 103, ["Netflix"]), ser_saida=True, ser_para=[ANA, BETO])
        self.api.pages = [([change(1, "netflix", "2026-11-29"), change(2, "netflix", "2026-11-30")], {"1": {"tmdbId": "movie/101"}, "2": {"tmdbId": "movie/103"}})]
        self.assertEqual(S.exits_return(datetime(2026, 11, 24, 9, 50)), 0, "antes do Horário")
        self.assertEqual(S.exits_return(datetime(2026, 11, 24, 10, 5)), 2)
        self.assertEqual([(c, t["title"], t["message"], tag, channel) for c, t, tag, channel in self.notices],
                         [(["notify.mobile_app_ana"], "⏳ Sai do streaming esta semana: 2 títulos", "Rio Lua: Netflix, 29/11\nVale: Netflix, 30/11", "odisseia-saidas", "Streamings da casa"),
                          (["notify.mobile_app_beto"], "⏳ Sai do streaming esta semana", "Vale: Netflix, 30/11", "odisseia-saidas", "Streamings da casa")])
        self.assertEqual(S.exits_return(datetime(2026, 11, 25, 10, 5)), 0, "um por semana")
        for a in ({"ser_saida": False}, {"ser_para": []}):
            S._write_json(S.RELEASES_DATES_FILE, dict(S.exits_read(), avisado=""))
            d = S.read()
            d["ajustes"].update(dict({"ser_saida": True, "ser_para": [ANA]}, **a))
            self.assertEqual(S.exits_notify(d, datetime(2026, 11, 24, 10, 5)), 0)

    def test_nada_nesta_semana_ou_sem_as_pessoas(self):
        self.home(tit(1, "filme", "Rio Lua", 101, ["Netflix"]), ser_saida=True, ser_para=[ANA])
        self.page("2026-12-20")
        self.assertEqual(S.exits_return(datetime(2026, 11, 24, 10, 5)), 0)
        self.page("2026-11-25")
        S.exits_refresh()

        def falls():
            raise ValueError("sem o Home Assistant")
        with mock.patch.object(S.NOTICES, "people_list", falls):
            self.assertEqual(S.exits_notify(S.read(), datetime(2026, 11, 24, 10, 5)), 0)
        self.assertEqual(S.exits_read()["avisado"], "", "tenta de novo depois")


class TheKey(Base):
    def setUp(self):
        super().setUp()
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def test_salvar_testa_e_ja_le(self):
        self.home(tit(1, "filme", "Rio Lua", 101, ["Netflix"]), key=False)
        self.api.pages = [([change(1, "netflix", "2026-11-29")], {"1": {"tmdbId": "movie/101"}})]
        x = S.save_outputs({"chave": f"  {KEY} "})
        for _ in range(100):  # a primeira leitura vai numa linha à parte
            if S.exits_read()["em"]:
                break
            time.sleep(0.05)
        self.assertEqual((x["chave"], x["fim"], list(self.le()), S.outputs_state()["lida"]), (True, "••••0001", ["t0000f001"], True))
        self.assertNotIn(KEY, json.dumps(S.options_state(), ensure_ascii=False), "a tela só vê o fim")
        self.assertEqual(S.save_outputs({"chave": ""}), {"chave": False, "fim": "", "erro": "", "lida": False})
        self.assertEqual((self.le(), S.exits_read()["itens"]), ({}, {}))

    def test_a_chave_errada_nao_entra(self):
        self.home(key=False)
        st, r = ask_for(self.base, "POST", "/api/saidas", {"chave": "curta"})[:2]
        self.assertEqual((st, "não parece" in r["erro"]), (400, True))
        self.api.code = 401
        st, r = ask_for(self.base, "POST", "/api/saidas", {"chave": KEY})[:2]
        self.assertGreaterEqual(st, 400)
        self.assertIn("não aceitou a chave", r["erro"])
        self.assertFalse(S.outputs_state()["chave"])


if __name__ == "__main__":
    unittest.main()
