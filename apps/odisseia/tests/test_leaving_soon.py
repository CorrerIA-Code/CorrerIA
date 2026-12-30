"""OdisseIA: a estreia dos filmes junto dos episódios e dos jogos (a data do Brasil, o sensor, as ferramentas), o aviso no celular no dia em que sai
algo da lista (um por dia, cada pessoa com o que é dela) e o tempo no sugerir. Tudo inventado (Ana e Beto); o hoje é 24/11/2026."""
import datetime
import json
import os
import unittest
from datetime import datetime as DT
import unittest.mock as mock

from tests import support
from tests.support import S

from integrations import tmdb as TM

R, F = S.R, S.tool_list if hasattr(S, "tool_list") else __import__("ai.tools_odisseia")
TODAY, ANA, BETO = support.TODAY[:10], "person.ana", "person.beto"
HD = datetime.date.fromisoformat(TODAY)


def tit(i, kind, name, **more):
    return dict({"id": f"t0000d{i:03d}", "tipo": kind, "nome": name, "situacao": "quero", "quem": []}, **more)


def series(i, name, next_item=None, last=None, **more):
    e = lambda d, n, m=0: dict({"data": d, "temp": 1, "ep": n, "nome": ""}, **({"min": m} if m else {}))
    return tit(i, "serie", name, temporadas=[{"n": 1, "episodios": 8}], proximo=next_item and e(next_item, 6), ultimo=last and e(last, 5), **more)


class Base(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()
        S.store_key(support.KEY)
        S.NOTICES.sent.clear()
        if os.path.exists(S.EXITS_FILE):
            os.remove(S.EXITS_FILE)

    def home(self, *title_list, **settings):
        d = S.read()
        d["titulos"] = list(title_list)
        d["ajustes"]["tipos"] = {"filme": True, "serie": True, "jogo": True, "livro": True}
        d["ajustes"].update(settings)
        S.save_titles(d)
        return S.read()

    def ask_for(self, method, route, body=None, hdr=None):
        return support.ask_for(self.base, method, route, body, hdr)


class Release(Base):
    def test_a_data_do_brasil(self):
        def x(*countries, main="2026-01-01"):
            return {"release_date": main, "release_dates": {"results": [{"iso_3166_1": p, "release_dates": [{"type": t, "release_date": d + "T00:00:00.000Z"} for t, d in ds]} for p, ds in countries]}}
        us = ("US", [(3, "2026-10-01")])
        self.assertEqual(TM.release(x(us, ("BR", [(4, "2026-12-01"), (3, "2026-11-20"), (2, "2026-11-10"), (1, "2026-09-01")]))), "2026-11-10", "nos cinemas, a primeira; a pré-estreia não conta")
        self.assertEqual(TM.release(x(("BR", [(6, "2027-01-05"), (4, "2026-12-01"), (5, "2026-11-01")]))), "2026-12-01", "sem cinema, no streaming")
        self.assertEqual(TM.release(x(us)), "2026-01-01", "sem o Brasil, a principal")
        for crooked in ({}, {"release_date": None, "release_dates": 7}, {"release_date": "logo", "release_dates": {"results": [None, {"iso_3166_1": "BR", "release_dates": None}]}}):
            self.assertEqual(TM.release(crooked), "")

    def test_o_filme_guarda_a_data_e_ela_acompanha_a_fonte(self):
        t = S.add({"tipo": "filme", "tmdb": 106, "situacao": "quero"}, ANA)["titulo"]
        self.assertEqual((t["data"], t["ano"]), ("2027-06-01", 2027))
        self.assertNotIn("data", {k: v for k, v in R.clean_title(series(1, "Mar Alto")).items() if v})
        R.apply_details(t, {"data": ""}, support.TODAY)
        self.assertEqual(t["data"], "", "adiado, sem data nova: a antiga sai")
        self.assertEqual(R.clean_title(tit(1, "filme", "Rio Lua", data="amanhã"))["data"], "")

    def test_o_laco_olha_todo_dia_o_que_vai_estrear(self):
        now = DT.fromisoformat(TODAY + "T12:00:00")
        t = dict(R.clean_title(tit(1, "filme", "Rio Lua")), tmdb=101, tmdb_em="2026-11-23T10:00:00")
        self.assertTrue(S.needs_refresh(dict(t, data="2027-01-01"), now))
        self.assertTrue(S.needs_refresh(dict(t, data=""), now))
        self.assertFalse(S.needs_refresh(dict(t, data="2020-01-01"), now), "já estreou: de semana em semana")
        self.assertFalse(S.needs_refresh(dict(t, data="2027-01-01", situacao="visto"), now))

    def test_o_que_sai_hoje_no_sensor_e_nas_ferramentas(self):
        d = self.home(series(1, "Mar Alto", last=TODAY, next_item="2026-12-01"), series(2, "Vento Sul", next_item="2026-11-27"), tit(3, "filme", "Rio Lua", data=TODAY),
                      tit(4, "jogo", "Ilha Azul", data=TODAY), tit(5, "filme", "Vale Cinza", data="2026-12-10"), tit(6, "filme", "Velho", data=TODAY, situacao="visto"), tit(7, "filme", "Antigo", data="2001-01-01"))
        self.assertEqual([(x, t["nome"]) for x, t in R.they_leave(d, TODAY, "2026-12-31")], [(TODAY, "Mar Alto"), (TODAY, "Rio Lua"), (TODAY, "Ilha Azul"), ("2026-11-27", "Vento Sul"), ("2026-12-10", "Vale Cinza")])
        s = S.sensor_states(d, HD)[S.SENSOR_OUT_TODAY]
        self.assertEqual(s["state"], 3)
        self.assertEqual(s["attributes"]["itens"], [{"titulo": "Mar Alto", "episodio": "T1 E5", "tipo": "serie"}, {"titulo": "Rio Lua", "episodio": None, "tipo": "filme"}, {"titulo": "Ilha Azul", "episodio": None, "tipo": "jogo"}])
        r = json.loads(F.call_fn("agora", {}, d, [], None, None, TODAY + "T20:00:00")[0])
        self.assertEqual([(x["texto"], x["detalhe"]) for x in r["linhas"][:3]], [("Mar Alto", "sai hoje: T1 E5"), ("Rio Lua", "sai hoje"), ("Ilha Azul", "sai hoje")])
        txt = F.call_fn("resumo", {}, d, [], None, None, TODAY + "T20:00:00")[0]
        self.assertIn("Filmes que estreiam nos próximos 30 dias:\n- 24/11/2026: Rio Lua\n- 10/12/2026: Vale Cinza", txt)
        self.assertIn("- 24/11/2026: Mar Alto T1 E5\n- 27/11/2026: Vento Sul T1 E6", txt)
        self.assertIn("Sai em 10/12/2026.", F.call_fn("ver", {"titulo": "Vale Cinza"}, d, [], None, None, TODAY + "T20:00:00")[0])
        so = self.home(tit(3, "filme", "Rio Lua", data=TODAY), tipos={"filme": True, "serie": False, "jogo": False, "livro": False})
        self.assertNotIn(S.SENSOR_OUT_TODAY, S.outside_sensors(so), "só com os filmes, o sensor continua")
        self.assertEqual(S.sensor_states(so, HD)[S.SENSOR_OUT_TODAY]["state"], 1)

    def test_o_agora_manda_mais_de_oito(self):
        """Eram 8, e um quadro do CorrerIA dizia que não havia nada do que ficou de fora."""
        d = self.home(*[tit(k, "filme", f"Filme {k}", data=TODAY) for k in range(1, 46)])
        r = json.loads(F.call_fn("agora", {}, d, [], None, None, TODAY + "T20:00:00")[0])
        self.assertEqual((len(r["linhas"]), r["total"]), (40, 45))

    def test_sugerir_com_o_tempo(self):
        d = self.home(tit(1, "filme", "Curto", duracao=80), tit(2, "filme", "Comprido", duracao=190), tit(3, "filme", "Sem saber"), tit(4, "filme", "Vai Estrear", duracao=80, data="2026-12-10"),
                      series(5, "Meia Hora", last="2026-11-01"), tit(6, "jogo", "Ilha Azul"))
        S_ = lambda **a: F.call_fn("sugerir", dict({"quantos": 10}, **a), d, [], None, None, TODAY + "T20:00:00")[0]
        names = lambda txt: [x for x in ("Curto", "Comprido", "Sem saber", "Vai Estrear", "Meia Hora", "Ilha Azul") if x in txt]
        self.assertEqual(names(S_()), ["Curto", "Comprido", "Sem saber", "Meia Hora", "Ilha Azul"], "o que não estreou não entra")
        self.assertEqual(names(S_(minutos=90)), ["Curto", "Meia Hora"])
        self.assertEqual(names(S_(minutos=45)), [])
        d["titulos"][4]["ultimo"]["min"] = 45
        self.assertEqual(names(S_(minutos=45)), ["Meia Hora"])

    def test_quanto_dura_o_episodio(self):
        self.assertEqual(TM._ep({"season_number": 1, "episode_number": 2, "air_date": TODAY, "name": "Oi", "runtime": 45})["min"], 45)
        for m in (None, 0, "45", 9999):
            self.assertNotIn("min", TM._ep({"season_number": 1, "episode_number": 2, "air_date": TODAY, "name": "Oi", "runtime": m}))
        self.assertEqual(R._ep({"data": TODAY, "temp": 1, "ep": 2, "min": 45})["min"], 45)


class Notice(Base):
    AS_10 = DT.fromisoformat(TODAY + "T10:00:00")

    def item_list(self, **settings):
        return self.home(series(1, "Torre", next_item=TODAY, quem=[ANA]), tit(2, "filme", "Rio Lua", data=TODAY), tit(3, "jogo", "Ilha Azul", data=TODAY, quem=[BETO]),
                         **dict({"sai_aviso": True, "sai_para": [ANA, BETO], "quem": True}, **settings))

    def test_desligado_de_inicio(self):
        a = self.ask_for("GET", "/api/estado")[1]["ajustes"]
        self.assertEqual((a["sai_aviso"], a["sai_hora"], a["sai_para"]), (False, "10:00", []))
        self.item_list(sai_aviso=False)
        self.assertEqual((S.leave_return(self.AS_10), S.NOTICES.sent), (0, []))

    def test_um_por_dia_com_o_que_e_de_cada_pessoa(self):
        self.item_list()
        self.assertEqual(S.leave_return(DT.fromisoformat(TODAY + "T09:59:00")), 0, "antes do horário")
        with mock.patch.dict(os.environ, {"ODISSEIA_HOST": "a1b2c3d4-odisseia"}):
            self.assertEqual(S.leave_return(self.AS_10), 1)
        target, title, msg, data = S.NOTICES.sent[0]
        self.assertEqual((target, title, msg), ("mobile_app_celular_da_ana", "OdisseIA · 🎬 Saem hoje 2 títulos", "Torre: T1 E6\nRio Lua: estreia do filme"), "o jogo é só do Beto, sem celular")
        self.assertEqual((data["url"], data["tag"]), ("/app/a1b2c3d4_odisseia/", "odisseia-sai"))
        self.assertEqual((S.leave_return(self.AS_10), len(S.NOTICES.sent)), (0, 1), "um por dia")
        self.assertEqual(S.leave_return(self.AS_10 + datetime.timedelta(days=1)), 0, "amanhã não sai nada")

    def test_sem_marcar_quem_ve_todos_recebem_tudo(self):
        self.item_list(quem=False, sai_para=[ANA])
        S.leave_return(self.AS_10)
        self.assertEqual(S.NOTICES.sent[0][2], "Torre: T1 E6\nRio Lua: estreia do filme\nIlha Azul: lançamento do jogo")

    def test_nenhum_celular_recebeu_tenta_de_novo(self):
        self.item_list(sai_para=[BETO])
        self.assertEqual((S.leave_return(self.AS_10), S.leaves_day()), (0, ""))
        self.item_list()
        with mock.patch.object(S.NOTICES, "people_list", side_effect=ValueError("sem o Home Assistant")):
            self.assertEqual((S.leave_return(self.AS_10), S.leaves_day()), (0, ""))
        self.assertEqual((S.leave_return(self.AS_10), S.leaves_day()), (1, TODAY))

    def test_muitos_no_mesmo_dia(self):
        self.home(*[tit(i, "filme", f"Filme {i}", data=TODAY) for i in range(1, 10)], sai_aviso=True, sai_para=[ANA])
        S.leave_return(self.AS_10)
        self.assertEqual(S.NOTICES.sent[0][2].split("\n")[-1], "e mais 3")
        self.assertEqual(S.leaves_text([("Rio Lua", "filme", "")]), {"title": "🎬 Sai hoje", "message": "Rio Lua: estreia do filme"})

    def test_pela_tela_e_pelas_ferramentas(self):
        st, r = self.ask_for("POST", "/api/ajustes", {"sai_aviso": True, "sai_hora": "18:30", "sai_para": [ANA]})
        self.assertEqual((st, r["ajustes"]["sai_hora"], r["ajustes"]["sai_para"]), (200, "18:30", [ANA]))
        self.assertEqual(self.ask_for("POST", "/api/ajustes", {"sai_hora": "18:10"})[0], 400)
        self.assertEqual(len(self.ask_for("GET", "/api/novidades/pessoas")[1]["pessoas"]), 2)
        self.assertEqual(self.ask_for("POST", "/api/avisos", {"acao": "testar"}), (200, {"celulares": 1}))
        self.assertEqual(S.NOTICES.sent[-1][1:3], ("OdisseIA · 🎬 Saem hoje 2 títulos", "Série de exemplo: T1 E2\nFilme de exemplo: estreia do filme"))
        self.assertIn("Nenhum celular", self.ask_for("POST", "/api/avisos", {"acao": "testar"}, hdr={"X-Remote-User-Id": "u-beto"})[1]["erro"])
        self.assertIn("não está ligada a uma pessoa", self.ask_for("POST", "/api/avisos", {"acao": "testar"}, hdr={"X-Remote-User-Id": "u-ninguem"})[1]["erro"])
        self.assertEqual(self.ask_for("POST", "/api/avisos", {"acao": "x"})[0], 400)
        with mock.patch.object(S.NOTICES, "submit", return_value=0):
            self.assertIn("não aceitou", self.ask_for("POST", "/api/avisos", {"acao": "testar"})[1]["erro"])


if __name__ == "__main__":
    unittest.main()
