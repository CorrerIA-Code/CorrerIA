"""O que o servidor recebe e de quem, as pessoas do Home Assistant, os sensores e as buscas de livro: o tamanho de uma foto e de um histórico inteiros, a casa que já leu as pessoas há
pouco, a série sem próximo episódio e a cota que conta um por busca. Nada sai daqui; casa inventada; hoje é 24/11/2026."""
import io
import unittest
import urllib.request
from datetime import date
from unittest import mock

from tests import support
from tests.support import S, ask_for
import settings
from ai import requests_odisseia as requests
from integrations import catalogs, correria_odisseia as correria, home_assistant, sensors
from services import news, title_rules as R, watch_history as AS

TODAY = date(2026, 11, 24)
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 40


def title(i, kind, name, **x):
    return dict({"id": f"t{i:08x}", "tipo": kind, "nome": name, "situacao": "quero", "criado": support.TODAY}, **x)


class Requests(unittest.TestCase):
    """O que cada endereço aceita."""

    def setUp(self):
        support.clear()
        self.base = support.Server.do_upload()

    def test_cabe_uma_foto_e_um_historico_inteiros(self):
        """Em base64, três bytes viram quatro letras."""
        room, sizes = {}, {}
        for route, size in (("/api/conversa", requests.MAX_PHOTO), ("/api/ia/ler", requests.MAX_PHOTO), ("/api/assistidos", AS.MAX_FILE)):
            sizes[route] = size * 4 / 3
            with mock.patch.object(S.Handler, "json_body", lambda handler, most=None, *a, route=route: room.update({route: most}) or {}):
                ask_for(self.base, "POST", route, {})
        for route, size in sizes.items():
            self.assertGreaterEqual(room[route], size + 200, route)
        with mock.patch.object(S.Handler, "body", lambda handler, most=None: room.update(fala=most) or b""), mock.patch.object(requests, "needs_ai"), mock.patch.object(requests.SPEECH, "text", return_value="oi"):
            self.assertEqual(ask_for(self.base, "POST", "/api/fala", b"x")[0], 200)
        self.assertGreaterEqual(room["fala"], S.FALA_M.PCM_MAX)

    def test_um_pedido_comprido_e_o_maior_arquivo_do_importar(self):
        st, r = ask_for(self.base, "POST", "/api/titulo", {"acao": "mudar", "id": "x", "campos": {"notas": "a" * 900_000}})
        self.assertEqual((st, r["erro"]), (400, "Esse título não está mais na lista."), "quase um mega cabe num pedido")
        said = {}
        with mock.patch.object(S.Handler, "json_body", lambda handler, most, phrase: said.update(most=most, phrase=phrase) or {}):
            ask_for(self.base, "POST", "/api/dados/importar", {})
        self.assertIn("passa de 90 MB", said["phrase"])
        self.assertEqual(said["most"], 90 * 1024 * 1024 * 4 // 3, "os 90 MB, em base64")

    def test_a_capa_da_busca_diz_o_que_e(self):
        for datum, kind in ((support.COVERS["/viagem.jpg"], "image/jpeg"), (PNG, "image/png")):
            with mock.patch("services.covers.search_cover", return_value=datum), urllib.request.urlopen(self.base + "/api/img/w342/x.jpg", timeout=20) as r:
                self.assertEqual(r.headers["Content-Type"], kind)

    def test_verificar_de_novo_a_ia(self):
        with mock.patch.object(requests, "ia_info", side_effect=lambda new: {"novo": new}):
            self.assertEqual([ask_for(self.base, "GET", "/api/ia" + q)[1]["novo"] for q in ("", "?novo=1", "?novo=0")], [False, True, False])

    def handler(self, address="127.0.0.1"):
        h = S.Handler.__new__(S.Handler)
        h.client_address, h.headers, h.path = (address, 1), {}, "/"
        h.sent = []
        h.send_error = lambda *a: h.sent.append(a[0])
        h.is_released = lambda: True
        return h

    def test_quem_entra_pelo_painel(self):
        allowed = next(iter(settings.ALLOWED))
        with mock.patch.object(settings, "DEV", False), mock.patch.object(correria, "note_ingress"):
            self.assertTrue(self.handler(allowed).is_allowed())
            self.assertTrue(self.handler("::ffff:" + allowed).is_allowed())
            other = self.handler("203.0.113.9")
            self.assertEqual((other.is_allowed(), other.sent), (False, [403]))

    def test_sem_dizer_quem_e(self):
        for dev, token, who in ((True, "", "u-ana"), (True, "t", ""), (False, "", ""), (False, "t", "")):
            with mock.patch.object(settings, "DEV", dev), mock.patch.object(settings, "TOKEN", token):
                self.assertEqual(self.handler().user_id(), who, (dev, token))

    def test_o_endereco_da_tela_para_o_correria(self):
        where = {"X-Ingress-Path": "/api/hassio_ingress/abc12345", "X-Forwarded-Prefix": "/outro/lugar"}
        with mock.patch.dict(correria.SCREEN, {"v": ""}), mock.patch.object(correria, "publish_to_correria") as publish, mock.patch.object(correria.safe_files, "write") as write:
            for headers in ({}, {"X-Ingress-Path": "nada"}):
                correria.note_ingress(headers)
            self.assertEqual(publish.call_count, 0)
            for headers in (where, where, {"X-Forwarded-Prefix": "/api/hassio_ingress/abc12345/"}):
                correria.note_ingress(headers)
            self.assertEqual((publish.call_count, write.call_count, correria.screen()), (1, 1, "/api/hassio_ingress/abc12345"), "uma vez, e não a cada pedido")


class People(unittest.TestCase):
    """As pessoas e os pedidos ao Home Assistant."""

    def setUp(self):
        for name, value in (("TOKEN", "t"), ("HA_API", "http://127.0.0.1:9/fora")):
            p = mock.patch.object(home_assistant.settings, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.dict(home_assistant._people, {"v": None, "t": 0, "falhou": 0})
        p.start()
        self.addCleanup(p.stop)

    def test_lidas_de_novo_depois_de_um_minuto(self):
        house = [{"entity_id": "person.ana", "attributes": {"friendly_name": "Ana"}}]
        clock = [1_795_500_000.0]
        with mock.patch.object(home_assistant.time, "time", lambda: clock[0]), mock.patch.object(home_assistant, "ha_get", side_effect=lambda *a: list(house)) as asked:
            names = []
            for passed, new in ((0, None), (30, "beto"), (31, None)):
                clock[0] += passed
                if new:
                    house.append({"entity_id": "person." + new, "attributes": {"friendly_name": new.title()}})
                names.append([p["nome"] for p in home_assistant.people_list()])
            self.assertEqual((names, asked.call_count), ([["Ana"], ["Ana"], ["Ana", "Beto"]], 2), "quem entrou na casa aparece em um minuto")

    def test_a_resposta_do_home_assistant(self):
        for body, answer in ((b'{"service_response": {"data": "oi"}}', {"service_response": {"data": "oi"}}), (b"", None)):
            with mock.patch("urllib.request.urlopen", return_value=io.BytesIO(body)):
                self.assertEqual(home_assistant.ha_post("/services/x", {}), answer)


    def test_ler_e_mandar_um_aviso(self):
        with mock.patch.object(home_assistant, "ha_get", return_value="leu") as get, mock.patch.object(home_assistant, "ha_post", return_value="mandou") as post:
            self.assertEqual((news.NOTICES.rest("GET", "/states"), news.NOTICES.rest("POST", "/services/notify/x", {"message": "oi"})), ("leu", "mandou"))
        self.assertEqual((get.call_args[0], post.call_args[0]), (("/states",), ("/services/notify/x", {"message": "oi"})))


class Sensors(unittest.TestCase):
    """O estado de cada sensor."""

    def states(self, *ts):
        return sensors.sensor_states(R.clear_data({"titulos": list(ts)}), TODAY)

    def series(self, i, name, nxt=None, last=None):
        ep = lambda day, n: {"temp": 1, "ep": n, "data": day, "nome": f"Episódio {n}"}  # noqa: E731
        return title(i, "serie", name, proximo=ep(nxt, 6) if nxt else None, ultimo=ep(last, 5) if last else None)

    def test_o_proximo_episodio(self):
        s = self.states(self.series(1, "Sem próximo"), self.series(2, "Semana que vem", "2026-12-01"), self.series(3, "Saiu hoje", "2026-12-01", "2026-11-24"), title(4, "filme", "Filme", data="2026-11-25"))["sensor.odisseia_proximo_episodio"]
        self.assertEqual((s["state"], s["attributes"]["serie"], s["attributes"]["episodio"], s["attributes"]["titulo"]), ("2026-11-24", "Saiu hoje", "T1 E5", "Episódio 5"), "o de hoje ainda é o próximo")
        self.assertEqual([x["serie"] for x in s["attributes"]["proximos"]], ["Saiu hoje", "Semana que vem"])

    def test_o_proximo_jogo(self):
        s = self.states(title(1, "jogo", "Depois", data="2026-12-10"), title(2, "jogo", "Hoje", data="2026-11-24", plataformas=["PC", "Switch"]), title(3, "jogo", "Já saiu", data="2026-11-23"),
                        title(4, "filme", "Filme", data="2026-11-25"), title(5, "jogo", "Jogado", data="2026-11-25", situacao="visto"), title(6, "jogo", "Sem data"))["sensor.odisseia_proximo_jogo"]
        self.assertEqual((s["state"], s["attributes"]["jogo"], s["attributes"]["plataformas"], [x["jogo"] for x in s["attributes"]["proximos"]]), ("2026-11-24", "Hoje", ["PC", "Switch"], ["Hoje", "Depois"]))
        self.assertEqual(self.states(title(1, "jogo", "Hoje", data="2026-11-24"))["sensor.odisseia_proximo_jogo"]["attributes"]["plataformas"], [])

    def test_os_concluidos_do_mes(self):
        seen = lambda i, day: title(i, "filme", f"Filme {i}", situacao="visto", visto_em=day)  # noqa: E731
        s = self.states(seen(1, "2026-11-01"), seen(2, "2026-10-31"), seen(3, "2025-11-10"), seen(4, None), title(5, "filme", "Quero"))["sensor.odisseia_concluidos_no_mes"]
        self.assertEqual((s["state"], s["attributes"]["titulos"]), (1, ["Filme 1"]))

    def test_a_moeda_da_promocao(self):
        games = {str(k): {"nome": f"Jogo {k}", "promo": True, "atual": dict({"valor": 4.99, "corte": k}, **m)} for k, m in ((10, {"moeda": "USD"}), (20, {}))}
        with mock.patch.object(sensors.prices, "prices_state", lambda d: {"jogos": games}):
            self.assertEqual([(x["nome"], x["moeda"]) for x in sensors.promotions({})], [("Jogo 20", "BRL"), ("Jogo 10", "USD")])


class Books(unittest.TestCase):
    """A busca de livro e a cota do Google Books."""

    def setUp(self):
        support.clear()
        support.pin_today(self)

    def test_cada_pedido_conta_um(self):
        for n in (1, 2):
            self.assertEqual(catalogs.gb_did(catalogs.gb_client().details, "gbRioLua01")["nome"], "Rio Lua")
            self.assertEqual(catalogs.gb_quota()["usadas"], n)

    def test_sem_nenhuma_fonte_diz_o_primeiro_erro(self):
        offline, late = catalogs.L.BooksError("Sem resposta do Google Books"), catalogs.L.BooksError("Sem resposta da Open Library")
        for answers, said in (((offline, late), "Sem resposta do Google Books"), (([], late), "Sem resposta da Open Library"), (([], []), "Nenhuma fonte conhece")):
            with mock.patch.object(catalogs.L, "BrasilAPI", lambda *_: mock.Mock(isbn=lambda _: None)), mock.patch.object(catalogs, "gb_did", side_effect=[answers[0]]), \
                    mock.patch.object(catalogs, "books_client", lambda answers=answers: mock.Mock(fetch=mock.Mock(side_effect=[answers[1]]))):
                self.assertRaisesRegex(catalogs.L.BooksError, said, catalogs.book_from_isbn, "9786500000016")

    def test_so_o_limite_do_dia_para_a_busca(self):
        clock = 1_795_500_000.0
        for error, key, stopped in ((catalogs.L.BooksError("sem internet"), "", False), (catalogs.L.BooksLimit("acabou"), "", True), (catalogs.L.BooksLimit("acabou"), "k" * 30, False)):
            catalogs.GB_PAUSE["ate"] = 0.0
            with mock.patch.object(catalogs, "gb_key", lambda key=key: key), mock.patch.object(catalogs, "gb_did", side_effect=error), mock.patch.object(catalogs, "books_client", lambda: mock.Mock(fetch=lambda q: [])), \
                    mock.patch.object(catalogs.time, "time", lambda: clock):
                catalogs.search_books("farol")
            self.assertEqual(catalogs.GB_PAUSE["ate"] > clock, stopped, f"{error} {key}")
        catalogs.GB_PAUSE["ate"] = 0.0


if __name__ == "__main__":
    unittest.main()
