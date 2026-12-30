"""CorrerIA 1.196.0: o quadro Fotos (photo_album.py). O Google é de mentira: o álbum, os códigos e as fotos são inventados;
CORRERIA_PRINTS=<pasta> guarda as fotos da tela."""
import base64
import json
import os
import shutil
import tempfile
import time
import unittest
import urllib.error
from collections import namedtuple
import unittest.mock as mock

from tests.test_board import Base, Q, S, request_url
from tests.test_screen_read_only_connections import Screen166
from tests.test_screen_last_backup import HomeUpToDate
from tests.photo_samples import PLACE, jpeg, png
from integrations import photo_album as F
from integrations import photo_folder

LINK, ANOTHER_ONE = "https://photos.app.goo.gl/AlbumDaAna123", "https://photos.app.goo.gl/AlbumDoBeto45"
JPG = b"\xff\xd8\xff\xe0foto inventada"
PANEL_UI = """<!doctype html><body style="margin:0"><script>window.__b = [];
addEventListener('message', (e) => { if (e.data && e.data.blocos) __b.push(e.data.blocos); });
parent.postMessage({painel: 'pronto', blocos: 9, placar: false, tem: {}%s}, location.origin);</script></body>"""


def item(key, at=1, video=False, url=None):
    return [key, [url or f"https://lh3.googleusercontent.com/pw/{key}", 4000, 3000], at * 10, "d", 0, at, [], [], 1, {"76647426": [1]} if video else {}]


class Google:
    """O Google Fotos de mentira: {link: [itens]}, 2 itens em cada página; pedidos guarda o que foi pedido."""

    def __init__(self, albums):
        self.albums, self.requests, self.outside, self.jpg = albums, [], set(), JPG

    def __call__(self, req, maximum):
        url = req.full_url
        self.requests.append(url)
        if url in self.albums:
            n = list(self.albums).index(url)
            return f"https://photos.google.com/share/ALBUM{n}?key=CHAVE", f"x snAcKc', ext: 1, request:[\"ALBUM{n}\",null,null,\"CHAVE\"]".encode()
        if "batchexecute" in url:
            request = json.loads(json.loads(F.urllib.parse.parse_qs(req.data.decode())["f.req"][0])[0][0][1])
            item_list, src = list(self.albums.values())[int(request[0][5:])], int(request[1] or 0)
            data = [None, item_list[src:src + 2], str(src + 2) if src + 2 < len(item_list) else ""]
            return url, (")]}'\n\n" + json.dumps([["wrb.fr", "snAcKc", json.dumps(data)], ["di", 1]]) + "\n25\n").encode()
        if any(x in url for x in self.outside):
            raise F.AlbumError(F.NO_ANSWER)
        return url, self.jpg

    def downloaded(self):
        return [u for u in self.requests if "googleusercontent" in u]


class OLink(unittest.TestCase):
    def test_so_um_album_compartilhado(self):
        long_text = "https://photos.google.com/share/AF1QipExemploDeAlbumInventado?key=ChaveInventada01"
        for v, r in ((LINK, LINK), (f"  {LINK}/?utm=x ", LINK), (LINK.replace("https", "http"), LINK), (long_text, long_text), (long_text.replace("/share", "/u/1/share") + "&hl=pt", long_text)):
            self.assertEqual(F.clean_link(v), r)
        for v in ("", None, 7, "album", "https://photos.google.com/album/AF1QipExemploDeAlbumInventado", long_text.split("?")[0], "https://photos.app.goo.gl.fora.example/AlbumDaAna123",
                  "https://fora.example/AlbumDaAna123", "file:///etc/passwd", "https://photos.app.goo.gl/a/b", "http://[x"):
            with self.assertRaisesRegex(ValueError, "Cole o link de um álbum"):
                F.clean_link(v)

    def test_the_codes_come_from_the_table(self):
        """Um código novo na tabela vale no pedido seguinte; um que não tem o formato não passa, e fica o de antes."""
        new = {"rota": "xYzAbC1", "video": "76640000", "projeto": "https://github.com/ana/album"}
        F.check_table(new)
        for bad in ({"rota": 'xYz"&rpcids=outro'}, {"rota": "xYz AbC"}, {"rota": ""}, {"rota": None}, {"video": "7664.*"}, {"video": 76647426}, {"video": "٧٦٦٤٧٤"}, {"projeto": "https://exemplo.org/x"}):
            with self.subTest(bad), self.assertRaises(ValueError):
                F.check_table({**new, **bad})
        for bad in (None, [], {}, {"rota": "snAcKc"}):
            with self.subTest(bad), self.assertRaises(ValueError):
                F.check_table(bad)
        asked = []

        def opens(req, _maximum):
            asked.append(req.full_url)
            if "batchexecute" not in req.full_url:
                return "https://photos.google.com/share/A?key=C", b'xYzAbC1", request:["A",null,null,"C"]'
            self.assertIn('[[["xYzAbC1",', F.urllib.parse.parse_qs(req.data.decode())["f.req"][0])
            found = item("a"), item("b") + [{"76640000": [1]}]
            return req.full_url, json.dumps([["wrb.fr", "xYzAbC1", json.dumps([None, found, ""])]]).encode()
        with mock.patch.dict(F._codes):
            F.use_table(new)
            self.assertEqual(len(F.read_album(LINK, opens)), 1, "o vídeo, pela marca nova, fica de fora")
        self.assertIn("rpcids=xYzAbC1&", asked[-1])

    def test_os_itens(self):
        r = json.dumps([["wrb.fr", "snAcKc", json.dumps([None, [item("a"), item("v", video=True), item("x", url="https://fora.example/x"), item("y", url="http://lh3.googleusercontent.com/y"),
                                                                 None, ["só a chave"], [7, ["https://lh3.googleusercontent.com/z"], 1]], None])]])
        photos, nxt = F.items(")]}'\n\n" + r)
        self.assertEqual(([f["url"][-2:] for f in photos], nxt), (["/a"], ""), "sem os vídeos, o que é de outro endereço e o que não se entende")
        self.assertRegex(photos[0]["id"], F.ID_RE)
        for bad in ("", "<html>", ")]}'\n\n[]", ")]}'\n\n[[\"wrb.fr\",\"snAcKc\",null]]"):
            with self.assertRaisesRegex(F.AlbumError, "Não consegui ler"):
                F.items(bad)

    def test_um_album_maior_que_o_limite(self):
        photos = [{"id": f"{i:016x}", "url": "u", "em": i} for i in range(50)]
        r = F.choose(photos, 20, 5)
        self.assertEqual((len(r), [f["em"] for f in r[:5]]), (20, [49, 48, 47, 46, 45]), "as últimas que entraram vão sempre")
        self.assertEqual(r, F.choose(photos[::-1], 20, 5), "o sorteio não muda de um dia para o outro")
        self.assertEqual(F.choose(photos, 0), photos, "Todas")
        self.assertEqual(len(F.choose(photos, 5, 20)), 5, "um número menor que o das mais novas")
        self.assertEqual([F.how_many(v) for v in (None, 0, 3000, 99, "500", True)], [1000, 0, 3000, 1000, 1000, 1000])

    def test_o_que_o_google_responde(self):
        def falls(e):
            return mock.patch.object(F.internet, "open_", side_effect=e)
        req = F.urllib.request.Request(LINK)
        for e, txt in ((urllib.error.HTTPError(LINK, 404, "x", {}, None), F.FOUND_NOTHING), (urllib.error.HTTPError(LINK, 500, "x", {}, None), F.NO_ANSWER),
                       (F.internet.BlockedAddress("casa"), F.NO_ANSWER), (TimeoutError(), F.NO_ANSWER)):
            with falls(e), self.assertRaises(F.AlbumError) as cm:
                F._open(req, 10)
            self.assertEqual(str(cm.exception), txt)
        r = mock.MagicMock()
        r.__enter__.return_value = mock.Mock(read=lambda n: b"0123456789"[:n], geturl=lambda: LINK)
        with mock.patch.object(F.internet, "open_", return_value=r):
            self.assertEqual(F._open(req, 10), (LINK, b"0123456789"))
            with self.assertRaisesRegex(F.AlbumError, "Não consegui ler"):
                F._open(req, 9)
        with self.assertRaisesRegex(F.AlbumError, "Não consegui ler"):
            F.read_album(LINK, lambda *a: ("https://accounts.google.com/x", b"entrar"))


class TheBackup(unittest.TestCase):
    def setUp(self):
        self.folder = os.path.join(tempfile.mkdtemp(), "fotos")
        self.addCleanup(shutil.rmtree, os.path.dirname(self.folder), True)
        self.g = Google({LINK: [item("a", 1), item("b", 2), item("v", 3, video=True), item("c", 4), item("d", 5)], ANOTHER_ONE: [item("z")]})
        self.link, self.logs = LINK, []
        self.f = self.new_one()

    def new_one(self):
        return F.Photos(self.folder, lambda: self.link, lambda *a: self.logs.append(" ".join(map(str, a))), self.g)

    def test_copia_uma_vez_e_so_volta_ao_google_no_dia_seguinte(self):
        self.assertEqual((self.f.ids(), self.f.read("0" * 16)), ([], None))
        self.f.iteration(1000)
        r = self.f.ids()
        self.assertEqual((len(r), self.f.read(r[0])), (4, JPG))
        self.assertTrue(all(u.endswith(F.DIMENSION) for u in self.g.downloaded()))
        self.assertEqual(self.f.state(), {"n": 4, "total": 4, "mb": 0, "copiando": False, "erro": "", "parou": False})
        n = len(self.g.requests)
        self.f.iteration(1000 + F.DAY - 1)
        self.assertEqual(len(self.g.requests), n, "no mesmo dia, nada é pedido ao Google")
        # reiniciou: as cópias continuam; no dia seguinte, só a nova é baixada, e a que saiu do álbum sai daqui
        self.g.albums[LINK] = self.g.albums[LINK][1:] + [item("e", 9)]
        g = self.new_one()
        self.assertEqual(g.ids(), r)
        g.iteration(1000 + F.DAY)
        self.assertEqual((len(self.g.downloaded()), len(g.ids()), "/pw/e=" in self.g.downloaded()[-1]), (5, 4, True))
        self.assertNotEqual(g.ids(), r)
        self.assertNotIn("AlbumDaAna", " ".join(self.logs), "o link não vai para o registro")

    def test_o_google_falhou_as_copias_ficam(self):
        self.f.iteration(1000)
        before = self.f.ids()
        self.g.albums = {}
        self.f.iteration(1000 + F.DAY)
        self.assertEqual((self.f.ids(), self.f.state()["erro"], self.f.state()["parou"]), (before, F.DID_NOT_READ, True))
        n = len(self.g.requests)
        self.f.iteration(1000 + F.DAY + 600)
        self.assertEqual(len(self.g.requests), n, "espera uma hora")
        self.g.albums = {LINK: []}
        self.f.iteration(1000 + F.DAY + F.HOUR)
        self.assertEqual((self.f.ids(), self.f.state()["erro"]), (before, F.NO_PHOTOS))

    def test_fotos_que_nao_vieram(self):
        self.g.outside = {"/pw/b="}
        self.f.iteration(1000)
        self.assertEqual((len(self.f.ids()), self.f.state()["erro"]), (3, ""), "uma que falhou não para as outras")
        self.g.albums[LINK], self.g.outside = [item(f"n{i}") for i in range(20)], {"/pw/n"}
        self.f.iteration(1000 + F.DAY)
        self.assertEqual((len(self.f.ids()), self.f.state()["erro"], len(self.g.downloaded())), (3, F.NO_ANSWER, 4 + F.FOLLOWED), "para e tenta depois, sem perder as de antes")
        self.g.outside, self.g.jpg = set(), b"<html>"
        self.f.iteration(1000 + 2 * F.DAY)
        self.assertEqual((len(self.f.ids()), self.f.state()["erro"]), (3, F.NO_ANSWER), "só guarda uma imagem de verdade")

    def test_o_espaco(self):
        usage = namedtuple("uso", "free")
        with mock.patch.object(F.shutil, "disk_usage", return_value=usage(10)):
            self.f.iteration(1000)
        self.assertEqual((self.f.ids(), self.f.state()["erro"]), ([], F.NO_SPACE))
        self.f.iteration(1000 + F.DAY)
        self.assertEqual((len(self.f.ids()), self.f._size()), (4, 4 * len(JPG)), "com lugar no disco, todas")

    def test_quantas_copiar(self):
        """A casa escolhe quantas; ao mudar, a cópia se acerta na hora, sem esperar o dia seguinte."""
        self.g.albums[LINK], chosen = [item(f"n{i}", i) for i in range(30)], [10]
        self.f.most = lambda: chosen[0]
        self.f.iteration(1000)
        self.assertEqual(len(self.f.ids()), 10)
        chosen[0] = 0
        self.f.iteration(1001)
        self.assertEqual(len(self.f.ids()), 30, "Todas")
        chosen[0] = 5
        self.f.iteration(1002)
        self.assertEqual(len(self.f.ids()), 5, "menos: as que sobram saem")
        n = len(self.g.requests)
        self.f.iteration(1003)
        self.assertEqual(len(self.g.requests), n, "sem mudança, só no dia seguinte")

    def test_troca_de_album_e_o_quadro_que_saiu(self):
        self.f.iteration(1000)
        self.f.check(ANOTHER_ONE)
        n = len(self.g.requests)
        self.link = ANOTHER_ONE
        self.f.iteration(1001)
        self.assertEqual((len(self.f.ids()), len(self.g.requests) - n), (1, 1), "o que o Salvar leu serve: só a foto é pedida")
        with self.assertRaisesRegex(F.AlbumError, "não tem nenhuma foto"):
            self.g.albums[LINK] = [item("v", video=True)]
            self.f.check(LINK)
        # trocado no meio da cópia: para, e a próxima volta é a do novo
        self.g.albums[LINK] = [item("a"), item("b")]
        self.link, links = LINK, iter([LINK, LINK, ANOTHER_ONE, ANOTHER_ONE])
        self.f.album = lambda: next(links)
        self.f.wakes.clear()
        self.f.iteration(1002)
        self.assertEqual((len(self.g.downloaded()), self.f.wakes.is_set()), (6, True))
        self.f.album = lambda: ""
        self.f.iteration(1003)
        self.assertEqual((self.f.ids(), os.path.isdir(self.folder)), ([], False), "sem o quadro, as cópias saem")
        self.f.iteration(1004)

    def test_com_a_pasta_da_casa_as_copias_ficam(self):
        self.f.iteration(1000)
        ids, n, folder = self.f.ids(), len(self.g.requests), [True]
        self.f = F.Photos(self.folder, lambda: self.link, lambda *a: None, self.g, paused=lambda: folder[0])
        self.f.iteration(1000 + 5 * F.DAY)
        self.assertEqual((self.f.ids(), len(self.g.requests)), (ids, n), "o Google não é consultado")
        folder[0] = False
        self.f.iteration(1000 + 5 * F.DAY)
        self.assertGreater(len(self.g.requests), n, "de volta ao Google Fotos")
        folder[0], self.link = True, ""
        self.f.iteration(1000 + 6 * F.DAY)
        self.assertEqual((self.f.ids(), os.path.isdir(self.folder)), ([], False), "sem o quadro, as cópias saem")

    def test_o_quadro_desligado_no_meio_da_copia_continua_de_onde_parou(self):
        self.f = F.Photos(self.folder, lambda: self.link, lambda *a: None, self.g, paused=lambda: bool(self.g.downloaded()) and stopped[0])
        stopped = [True]
        self.f.iteration(1000)
        self.assertEqual(len(self.f.ids()), 1, "parou na primeira")
        stopped[0] = False
        self.f.iteration(1060)
        self.assertEqual(len(self.f.ids()), 4, "religado, o resto vem na hora, sem esperar um dia")

    def test_o_laco(self):
        self.f.iteration = mock.Mock(side_effect=[OSError("disco"), None])
        self.f.wakes = mock.Mock(wait=mock.Mock(side_effect=[None, SystemExit]))
        with self.assertRaises(SystemExit):
            self.f.loop()
        self.assertEqual((self.f.iteration.call_count, self.logs), (2, ["Fotos: OSError"]))

    def test_a_copia_que_sumiu_do_disco(self):
        self.f.iteration(1000)
        i = self.f.ids()[0]
        os.remove(self.f._file(i))
        self.assertIsNone(self.f.read(i))
        self.assertIsNone(self.f.read("../config"))


class TheBoard(unittest.TestCase):
    def test_o_link_faz_parte_do_quadro(self):
        q = Q.check({"listas": [{"pronta": "fotos", "album": LINK + "?x=1", "bloco": "dir_meio"}]})
        l = next(x for x in q["listas"] if x["id"] == "fotos")
        self.assertEqual((l["album"], l["bloco"], l["nome"]), (LINK, "dir_meio", "Fotos"))
        with self.assertRaisesRegex(ValueError, "Cole o link"):
            Q.check({"listas": [{"pronta": "fotos"}]})
        self.assertNotIn("fotos", [x["id"] for x in Q.clear({"listas": [{"pronta": "fotos", "album": "x"}]})["listas"]], "guardado sem um link que vale: não há quadro")
        self.assertEqual([p for p in Q.board_pages(q, []) if p["id"] == "fotos"], [], "sem nenhuma cópia, nada na Tela cheia")
        p = next(p for p in Q.board_pages(q, [], apps={"correria:fotos": {"n": 3, "v": "abc"}}) if p["id"] == "fotos")
        self.assertEqual(p, {"id": "fotos", "titulo": "Fotos", "bloco": "dir_meio", "fotos": {"n": 3, "v": "abc"}})

    def test_pela_ia(self):
        q = Q.clear({})
        with self.assertRaisesRegex(ValueError, "Falta dizer de onde vêm as fotos"):
            Q.do_change(q, {"lista": "Fotos"}, [])
        with self.assertRaisesRegex(ValueError, "Cole o link"):
            Q.do_change(q, {"lista": "Fotos", "album": "x"}, [])
        with self.assertRaisesRegex(ValueError, "só no quadro Fotos"):
            Q.do_change(q, {"lista": "Placar", "album": LINK}, [])
        with self.assertRaisesRegex(ValueError, "Falta a lista"):
            Q.do_change(q, {"album": LINK}, [])
        q, txt = Q.do_change(q, {"lista": "fotos", "album": LINK, "bloco": "dir_baixo"}, [])
        self.assertIn("«Fotos» com o álbum do link", txt)
        for apps, says in ((None, "nenhuma foto"), ({"correria:fotos": {"n": 3, "v": "a"}}, "3 fotos, uma de cada vez")):
            t = Q.text(q, [], apps=apps)
            self.assertIn(says, t)
            self.assertNotIn("goo.gl", t + txt, "o link não vai para a IA")


    def test_quantas_no_quadro_e_pela_ia(self):
        kept = lambda n: next(x for x in Q.clear({"listas": [{"pronta": "fotos", "album": LINK, "quantas": n}]})["listas"] if x["id"] == "fotos").get("quantas")  # noqa: E731
        self.assertEqual([kept(n) for n in (0, 500, 1000, 7, "x")], [0, 500, None, None, None], "só o que não é o de início")
        with self.assertRaisesRegex(ValueError, "Quantas fotos copiar: De 100 a 100000 fotos, ou 0 para «Todas»"):
            Q.check({"listas": [{"pronta": "fotos", "album": LINK, "quantas": 7}]})
        q, txt = Q.do_change(Q.clear({}), {"lista": "Fotos", "album": LINK, "fotos_quantas": 0}, {})
        self.assertIn("Quantas fotos do álbum copiar: Todas", txt)
        self.assertEqual(next(x["quantas"] for x in q["listas"] if x["id"] == "fotos"), 0)
        with self.assertRaisesRegex(ValueError, "só no quadro Fotos"):
            Q.do_change(q, {"lista": "Placar", "fotos_quantas": 0}, {})

    def test_a_pasta_da_casa(self):
        q = Q.clear({"listas": [{"pronta": "fotos", "origem": "pasta"}]})
        l = next(x for x in q["listas"] if x["id"] == "fotos")
        self.assertEqual((l["origem"], "album" in l), ("pasta", False))
        for album, kept in ((LINK, LINK), ("lixo", None)):
            l = next(x for x in Q.clear({"listas": [{"pronta": "fotos", "origem": "pasta", "album": album}]})["listas"] if x["id"] == "fotos")
            self.assertEqual((l["origem"], l.get("album")), ("pasta", kept), "o link continua guardado, para voltar")
        l = next(x for x in Q.clear({"listas": [{"pronta": "fotos", "origem": "outra", "album": LINK}]})["listas"] if x["id"] == "fotos")
        self.assertNotIn("origem", l)
        self.assertFalse(any(x["id"] == "fotos" for x in Q.clear({"listas": [{"pronta": "fotos", "origem": "outra"}]})["listas"]))

    def test_a_pasta_pela_ia(self):
        q, txt = Q.do_change(Q.clear({}), {"lista": "Fotos", "fotos_de": "pasta"}, {})
        self.assertIn("com as fotos da pasta da casa", txt)
        with self.assertRaisesRegex(ValueError, "Falta o album"):
            Q.do_change(q, {"lista": "Fotos", "fotos_de": "google"}, {})
        q, txt = Q.do_change(q, {"lista": "Fotos", "album": LINK}, {})
        self.assertFalse(any("origem" in l for l in q["listas"]), "o link novo volta ao Google Fotos")
        q = Q.do_change(q, {"lista": "Fotos", "fotos_de": "pasta"}, {})[0]
        q, txt = Q.do_change(q, {"lista": "Fotos", "fotos_de": "google"}, {})
        self.assertEqual((next(l["album"] for l in q["listas"] if l["id"] == "fotos"), "com o álbum do Google Fotos" in txt), (LINK, True))
        for args in ({"lista": "Fotos", "fotos_de": "nuvem"}, {"lista": "Placar", "fotos_de": "pasta"}, {"fotos_de": "pasta"}):
            with self.assertRaises(ValueError):
                Q.do_change(q, args, {})


class InServer(Base):
    def setUp(self):
        super().setUp()
        self.g = Google({LINK: [item("a"), item("b"), item("c")]})
        self.folder = os.path.join(tempfile.mkdtemp(), "fotos")
        self.addCleanup(shutil.rmtree, os.path.dirname(self.folder), True)
        p = mock.patch.object(S, "PHOTO_ALBUM", F.Photos(self.folder, S.board_album, S.log, self.g, S.album_waits))
        p.start()
        self.addCleanup(p.stop)
        S.save_config({"cheia": True})  # as fotos só aparecem na Tela cheia
        self.addCleanup(S.save_config, {"cheia": False})

    def view(self, full_path):
        st, r = request_url(self.url + full_path, hdr=self.HDR)
        return st, json.loads(r)

    def save(self, link):
        st, r = request_url(self.url + "/api/config", "POST", {"quadro_mudar": {"lista": {"id": "fotos", "pronta": "fotos", "album": link, "bloco": "dir_meio"}}}, self.HDR)
        return st, json.loads(r)

    def test_do_link_a_tela_cheia(self):
        st, r = self.save("https://photos.app.goo.gl/NaoExiste99")
        self.assertEqual((st, r["erro"], S.board_album()), (400, F.DID_NOT_READ, ""), "um álbum que não abre não é salvo")
        st, r = self.save(LINK)
        self.assertEqual((st, S.board_album(), S.PHOTO_ALBUM.wakes.is_set()), (200, LINK, True))
        self.assertEqual(r["quadro"]["fotos"], {"n": 0, "total": 0, "mb": 0, "copiando": False, "erro": "", "parou": False, "parado": False})
        n = len(self.g.requests)
        self.assertEqual((self.save(LINK)[0], len(self.g.requests)), (200, n), "o mesmo álbum não é conferido de novo")
        with mock.patch.object(S, "without_photo_panel", return_value=""):
            self.assertNotIn("fotos", [p["id"] for p in self.view("/api/quadro")[1]["paginas"]])
            S.PHOTO_ALBUM.iteration()
            r = self.view("/api/fotos")[1]
            p = next(p for p in self.view("/api/quadro")[1]["paginas"] if p["id"] == "fotos")
            self.assertEqual(p["fotos"], {"n": 3, "v": r["v"]})
            self.assertNotIn("fotos", [x["id"] for x in self.view("/api/agora?novo=1")[1]["paginas"]], "só na Tela cheia")
        with S.urllib.request.urlopen(S.urllib.request.Request(self.url + "/api/fotos/" + r["ids"][0], headers=self.HDR), timeout=10) as x:
            self.assertEqual((x.read(), x.headers["Content-Type"], "immutable" in x.headers["Cache-Control"]), (JPG, "image/jpeg", True))
        for bad in ("0" * 16, "..%2Fconfig.json", ""):
            self.assertEqual(request_url(self.url + "/api/fotos/" + bad, hdr=self.HDR)[0], 404, bad)
        pr = json.loads(request_url(self.url + "/api/quadro/previa", "POST", {"lista": {"pronta": "fotos"}}, self.HDR)[1])
        self.assertIn(pr["pagina"]["fotos"]["uma"], r["ids"])
        self.assertNotIn("exemplo", pr)

    def test_sem_a_tela_cheia_o_quadro_sai_do_novo_quadro(self):
        models = lambda: {m["tipo"]: m for m in S.board_models()}  # noqa: E731
        with mock.patch.object(S, "without_photo_panel", return_value=""):
            for off, on in (({"cheia": False}, {"cheia": True}), ({"quadro_mudar": {"ligado": False}}, {"quadro_mudar": {"ligado": True}})):
                S.save_config(off)
                for kind in ("fotos", "nasa"):
                    self.assertEqual((models()[kind]["disponivel"], models()[kind]["porque"], models()[kind].get("fora")), (False, "Só aparece na Tela cheia, com o Quadro no painel ligado.", True), (kind, off))
                S.save_config(on)
                self.assertEqual([(models()[kind]["disponivel"], "fora" in models()[kind]) for kind in ("fotos", "nasa")], [(True, False)] * 2, on)
        with mock.patch.object(S, "without_photo_panel", return_value="Precisa do CronologIA 1.261.0 ou mais novo."):
            self.assertEqual((models()["fotos"]["porque"], "fora" in models()["fotos"]), ("Precisa do CronologIA 1.261.0 ou mais novo.", False), "a versão antiga continua dizendo o que falta")

    def test_sem_os_quadros_o_album_espera_e_as_copias_ficam(self):
        self.save(LINK)
        S.PHOTO_ALBUM.iteration()
        copies, asked = S.PHOTO_ALBUM.ids(), len(self.g.requests)
        self.assertEqual(len(copies), 3)
        tomorrow = time.time() + 2 * 86400
        board = lambda **k: {"quadro_mudar": {"lista": {**S._board(), **k}}}  # noqa: E731
        for off, on in (({"quadros_on": False}, {"quadros_on": True}), ({"cheia": False}, {"cheia": True}), ({"quadro_mudar": {"ligado": False}}, {"quadro_mudar": {"ligado": True}}), (board(ligada=False), board(ligada=True))):
            with self.subTest(off):
                S.save_config(off)
                S.PHOTO_ALBUM.iteration(now=tomorrow)
                self.assertEqual((len(self.g.requests), S.PHOTO_ALBUM.ids(), S.board_album()), (asked, copies, LINK), "nada vai ao Google, e nada se apaga")
                self.assertTrue(self.view("/api/estado")[1]["quadro"]["fotos"]["parado"])
                S.PHOTO_ALBUM.wakes.clear()
                S.save_config(on)
                self.assertTrue(S.PHOTO_ALBUM.wakes.is_set(), "religado, confere na hora")
        S.PHOTO_ALBUM.iteration(now=tomorrow)
        self.assertGreater(len(self.g.requests), asked)

    def test_da_pasta_da_casa_a_tela_cheia(self):
        folder = photo_folder.PhotoFolder(os.path.dirname(self.folder), S.log)
        with mock.patch.object(S, "HOUSE_PHOTOS", folder), mock.patch.object(S, "without_photo_panel", return_value=""):
            self.assertEqual(json.loads(request_url(self.url + "/api/fotos/pasta", "POST", {}, self.HDR)[1]), {"n": 0, "fora": {"formato": 0, "tamanho": 0, "estragadas": 0}})
            self.assertTrue(os.path.isdir(folder.root), "a pasta fica pronta para receber as fotos")
            for name, data in (("a.jpg", jpeg(6)), ("b.png", png()), ("c.heic", b"x")):
                with open(os.path.join(folder.root, name), "wb") as f:
                    f.write(data)
            st, r = request_url(self.url + "/api/config", "POST", {"quadro_mudar": {"lista": {"id": "fotos", "pronta": "fotos", "origem": "pasta", "bloco": "dir_meio"}}}, self.HDR)
            self.assertEqual((st, json.loads(r)["quadro"]["fotos"]), (200, {"origem": "pasta", "n": 2, "fora": {"formato": 1, "tamanho": 0, "estragadas": 0}, "copiadas": 0}))
            self.assertEqual(self.g.requests, [], "nada vai ao Google")
            r = self.view("/api/fotos")[1]
            page = next(p for p in self.view("/api/quadro")[1]["paginas"] if p["id"] == "fotos")
            self.assertEqual((page["fotos"], len(r["ids"])), ({"n": 2, "v": r["v"]}, 2))
            kinds = set()
            for code in r["ids"]:
                with S.urllib.request.urlopen(S.urllib.request.Request(self.url + "/api/fotos/" + code, headers=self.HDR), timeout=10) as x:
                    kinds.add(x.headers["Content-Type"])
                    self.assertNotIn(PLACE, x.read(), "o local gravado na foto não sai")
            self.assertEqual(kinds, {"image/jpeg", "image/png"})
            shown = json.loads(request_url(self.url + "/api/quadro/previa", "POST", {"lista": {"pronta": "fotos", "origem": "pasta"}}, self.HDR)[1])
            self.assertIn(shown["pagina"]["fotos"]["uma"], r["ids"])

    def test_a_pasta_que_nao_aceita_gravacao(self):
        with mock.patch.object(S, "HOUSE_PHOTOS", photo_folder.PhotoFolder(self.folder, S.log)), mock.patch.object(photo_folder.os, "makedirs", side_effect=PermissionError):
            st, r = request_url(self.url + "/api/fotos/pasta", "POST", {}, self.HDR)
        self.assertEqual((st, "Não consegui criar a pasta das fotos" in json.loads(r)["erro"]), (400, True))

    def test_pela_ia_e_a_cronologia_de_antes(self):
        with self.assertRaisesRegex(ValueError, "Não consegui ler"):
            S.board_change({"lista": "Fotos", "album": ANOTHER_ONE})
        self.assertIn("com o álbum do link", S.board_change({"lista": "Fotos", "album": LINK}))
        self.assertEqual(S.board_album(), LINK)
        with mock.patch.object(S, "DEV", False):
            for v, why in (((1, 260, 0), "Precisa do CronologIA 1.261.0 ou mais novo."), ((1, 261, 0), "")):
                with mock.patch.object(S, "panel_version", return_value=v):
                    m = next(x for x in S.board_models() if x["tipo"] == "fotos")
                    self.assertEqual((m["porque"], m["disponivel"], S.board_disabled("fotos")), (why, not why, bool(why)))


class OnScreen(Screen166):
    photo, fits = HomeUpToDate.photo, HomeUpToDate.fits

    def setUp(self):
        super().setUp()
        self.publish_app()
        os.makedirs(os.path.join(S.SHARE_DIR, "cronologia"), exist_ok=True)
        with open(os.path.join(S.SHARE_DIR, "cronologia", "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"app": "cronologia", "nome": "CronologIA", "versao": "1.261.0", "tela": "/api/hassio_ingress/AbC123_-xyz"}, f)
        self.folder = os.path.join(tempfile.mkdtemp(), "fotos")
        self.addCleanup(shutil.rmtree, os.path.dirname(self.folder), True)
        self.g = Google({LINK: [item(c) for c in "abcd"]})
        p = mock.patch.object(S, "PHOTO_ALBUM", F.Photos(self.folder, S.board_album, S.log, self.g, S.album_waits))
        p.start()
        self.addCleanup(p.stop)
        S.save_config({"cheia": True, "quadros_on": True, "quadro": {"ligado": True, "listas": []}})

    def dashboard(self, knows=True):
        self.pg.unroute("**/api/hassio_ingress/**")
        self.pg.route("**/api/hassio_ingress/**", lambda r: r.fulfill(body=PANEL_UI % (", fotos: true" if knows else ""), content_type="text/html"))
        self.reload()
        self.pg.click('[data-a="cheia"]')
        self.pg.wait_for_function("() => { const p = document.querySelector('#wall-panel'); return p && p.contentWindow.__b && p.contentWindow.__b.length; }")
        return next(f for f in self.pg.frames if "painel=1" in f.url)

    def test_do_link_a_tela_cheia(self):
        self.open_(width=1440, height=900)
        self.pg.add_init_script("Element.prototype.requestFullscreen = function () { return Promise.resolve(); };")
        self.g.jpg = base64.b64decode(self.pg.evaluate("""() => { const c = document.createElement('canvas'); c.width = 320; c.height = 200; const x = c.getContext('2d');
          x.fillStyle = '#4a90c2'; x.fillRect(0, 0, 320, 200); x.fillStyle = '#ffd76a'; x.beginPath(); x.arc(220, 70, 30, 0, 7); x.fill(); return c.toDataURL('image/jpeg').split(',')[1]; }"""))
        self.go_to("quadros")
        self.pg.click('[data-aqui="qd-nova"]')
        self.pg.click('#qd-pronto [data-a="qd-modelo"][data-v="fotos"]')
        self.pg.wait_for_selector("#qd-album")
        self.assertEqual(self.pg.locator("#qd-style, #qd-nome, #qd-busca").count(), 0, "só o link e o lugar")
        self.pg.click('[data-a="qd-salvar"]')
        self.pg.wait_for_selector('#qd-album[aria-invalid="true"]')
        self.pg.fill("#qd-album", "https://photos.app.goo.gl/NaoExiste99")
        self.pg.click('#qd-onde [data-v="dir_meio"]')
        self.assertEqual(self.pg.input_value("#qd-album"), "https://photos.app.goo.gl/NaoExiste99", "a tela redesenhada guarda o que se escreveu")
        self.pg.click('[data-a="qd-salvar"]')
        self.pg.wait_for_function("() => /Não consegui ler esse álbum/.test(document.querySelector('#toast').textContent)")
        self.pg.fill("#qd-album", LINK)
        self.photo("196-janela-1440")
        self.pg.click('[data-a="qd-salvar"]')
        self.pg.wait_for_selector("#qd-album", state="detached")
        row = '.board-list[data-qd="fotos"]'
        self.assertIn("Copiando as fotos do álbum.", self.pg.inner_text(row))
        self.assertIn("Trocar a cada", self.pg.inner_text("#qd-dir_meio"), "as fotos trocam mesmo sendo o único quadro do lugar")
        S.PHOTO_ALBUM.iteration()
        self.pg.evaluate("CORRERIA_TESTE.carregar()")
        self.pg.wait_for_function("(s) => document.querySelector(s).innerText.includes('4 fotos do álbum, em ordem aleatória.')", arg=row)
        self.pg.click(f'{row} [data-a="qd-editar"]')
        self.assertEqual(self.pg.input_value("#qd-album"), LINK)
        self.assertIn("4 fotos guardadas ocupam 0 MB.", self.pg.inner_text("#qd-copies-field"))
        self.pg.click('#qd-copies-field [data-v="0"]')
        self.pg.click('#qd-copies-field [data-v="outro"]')
        self.pg.fill("#qd-copies", "5")
        self.pg.click('[data-a="qd-salvar"]')
        self.pg.wait_for_function("() => /De 100 a 100000 fotos/.test(document.querySelector('#toast').textContent)")
        self.pg.fill("#qd-copies", "2500")
        self.pg.click('[data-a="qd-salvar"]')
        self.pg.wait_for_selector("#qd-album", state="detached")
        self.assertEqual(S.load_config()["quadro"]["listas"][[x["id"] for x in S.load_config()["quadro"]["listas"]].index("fotos")]["quantas"], 2500)
        self.pg.click(f'{row} [data-a="qd-editar"]')
        self.assertEqual(self.pg.input_value("#qd-copies"), "2500")
        self.pg.click('[data-a="qd-ver"]')
        self.pg.wait_for_function("() => { const i = document.querySelector('#qd-previa-corpo img.board-preview-photo'); return i && i.naturalWidth === 320; }")
        self.pg.keyboard.press("Escape")
        self.pg.keyboard.press("Escape")
        self.pg.wait_for_selector("#qd-album", state="detached")
        self.pg.click('#sidebar [data-a="lado-ir"] >> nth=0')
        # a CronologIA de antes não sabe desenhar: o lugar fica sem nada, em vez de um cartão vazio
        fr = self.dashboard(knows=False)
        self.pg.wait_for_timeout(600)
        self.assertIsNone(fr.evaluate("__b.at(-1).dir_meio"))
        self.pg.keyboard.press("Escape")
        self.pg.wait_for_selector("body:not(.full-screen)")
        S.save_config({"quadro_mudar": {"trocas": {"dir_meio": 5}}})
        requested = len(self.g.requests)
        fr = self.dashboard()
        fr.wait_for_function("() => __b.at(-1).dir_meio && __b.at(-1).dir_meio.foto")
        p = fr.evaluate("__b.at(-1).dir_meio")
        self.assertRegex(p["foto"], r"^/api/fotos/[0-9a-f]{16}$")
        self.assertEqual({k: v for k, v in p.items() if k != "foto"}, {"titulo": "Fotos", "n": 1, "de": 1})
        # o baralho: as quatro passam antes de alguma voltar (aqui, o tempo passa na mão)
        sights = [p["foto"]]
        for _ in range(3):
            self.pg.wait_for_timeout(250)
            fr.evaluate("(n) => { window.__n = __b.at(-1).dir_meio.foto; parent.postMessage({painel: 'quadro', bloco: 'dir_meio', passo: 1}, location.origin); }", 0)
            fr.wait_for_function("() => __b.at(-1).dir_meio.foto !== __n")
            sights.append(fr.evaluate("__b.at(-1).dir_meio.foto"))
        self.assertEqual(len(set(sights)), 4, sights)
        fr.evaluate("window.__n = __b.at(-1).dir_meio.foto")
        fr.wait_for_function("() => __b.at(-1).dir_meio.foto !== __n", timeout=9000)  # e sozinha, no tempo do lugar
        self.assertEqual(len(self.g.requests), requested, "a tela só lê as cópias: nada vai ao Google")

    def test_a_pasta_da_casa_na_janela(self):
        folder = photo_folder.PhotoFolder(os.path.dirname(self.folder), S.log)
        p = mock.patch.object(S, "HOUSE_PHOTOS", folder)
        p.start()
        self.addCleanup(p.stop)
        self.open_(width=390, height=844)
        self.go_to("quadros")
        self.pg.click('[data-aqui="qd-nova"]')
        self.pg.click('#qd-pronto [data-a="qd-modelo"][data-v="fotos"]')
        self.assertEqual(self.pg.locator('#qd-photos-from [role="radio"]').all_inner_texts(), ["Google Fotos", "Pasta da casa"])
        self.assertEqual(self.pg.get_attribute('#qd-photos-from [data-v=""]', "aria-checked"), "true")
        self.pg.click('#qd-photos-from [data-v="pasta"]')
        self.pg.wait_for_function("() => document.querySelector('#qd-pasta-tem').textContent === 'Nenhuma foto na pasta.'")
        self.assertEqual(self.pg.locator("#qd-album").count(), 0)
        self.assertIn("media/correria/fotos do Home Assistant", self.pg.inner_text("#qd-pasta"))
        for name, data in (("a.jpg", jpeg()), ("b.jpg", jpeg(6)), ("c.heic", b"x")):
            with open(os.path.join(folder.root, name), "wb") as f:
                f.write(data)
        self.pg.click('[data-a="qd-photos-again"]')
        self.pg.wait_for_function("() => document.querySelector('#qd-pasta-tem').textContent.startsWith('2 fotos na pasta. 1 foto em HEIC')")
        self.photo("pasta-da-casa-390")
        self.assertEqual(self.pg.evaluate("document.documentElement.scrollWidth"), 390)
        self.pg.click('[data-a="qd-salvar"]')
        row = '.board-list[data-qd="fotos"]'
        self.pg.wait_for_function("(s) => { const l = document.querySelector(s); return l && l.innerText.includes('2 fotos na pasta.'); }", arg=row)
        self.assertEqual(self.g.requests, [])
        self.pg.click(f'{row} [data-a="qd-editar"]')
        self.pg.wait_for_selector("#qd-pasta")
        self.assertEqual(self.pg.get_attribute('#qd-photos-from [data-v="pasta"]', "aria-checked"), "true")

    def test_o_google_parou_e_a_tela_oferece_a_pasta(self):
        S.save_config({"quadro_mudar": {"lista": {"id": "fotos", "pronta": "fotos", "album": LINK, "bloco": "dir_meio"}}})
        S.PHOTO_ALBUM.iteration(1000)
        self.g.albums.clear()
        S.PHOTO_ALBUM.iteration(1000 + F.DAY)
        self.open_(width=390, height=844)
        self.go_to("quadros")
        row = '.board-list[data-qd="fotos"]'
        for said in ("Não consegui ler esse álbum", "As 4 fotos guardadas continuam na Tela cheia.", "use a Pasta da casa."):
            self.assertIn(said, self.pg.inner_text(row))
        self.pg.click(f'{row} [data-a="qd-editar"]')
        self.assertIn("use a Pasta da casa.", self.pg.inner_text("#qd-photos-problem"))
        self.pg.click('#qd-photos-from [data-v="pasta"]')
        self.pg.wait_for_selector("#qd-pasta")
        self.assertIn("4 fotos copiadas do Google Fotos continuam guardadas", self.pg.inner_text("#qd-pasta"))


if __name__ == "__main__":
    unittest.main()
