"""CorrerIA 1.196.0: o quadro Fotos (photo_album.py). O Google é de mentira: o álbum, os códigos e as fotos são inventados;
CORRERIA_PRINTS=<pasta> guarda as fotos da tela."""
import base64
import json
import os
import shutil
import tempfile
import unittest
import urllib.error
from collections import namedtuple
import unittest.mock as mock

from tests.test_board import Base, Q, S, pedir_url
from tests.test_screen_read_only_connections import Tela166
from tests.test_screen_last_backup import CasaEmDia
from tests.photo_samples import PLACE, jpeg, png
from integrations import photo_album as F
from integrations import photo_folder

LINK, OUTRO = "https://photos.app.goo.gl/AlbumDaAna123", "https://photos.app.goo.gl/AlbumDoBeto45"
JPG = b"\xff\xd8\xff\xe0foto inventada"
PAINEL = """<!doctype html><body style="margin:0"><script>window.__b = [];
addEventListener('message', (e) => { if (e.data && e.data.blocos) __b.push(e.data.blocos); });
parent.postMessage({painel: 'pronto', blocos: 9, placar: false, tem: {}%s}, location.origin);</script></body>"""


def item(chave, em=1, video=False, url=None):
    return [chave, [url or f"https://lh3.googleusercontent.com/pw/{chave}", 4000, 3000], em * 10, "d", 0, em, [], [], 1, {"76647426": [1]} if video else {}]


class Google:
    """O Google Fotos de mentira: {link: [itens]}, 2 itens em cada página; pedidos guarda o que foi pedido."""

    def __init__(self, albuns):
        self.albuns, self.pedidos, self.fora, self.jpg = albuns, [], set(), JPG

    def __call__(self, req, maximo):
        url = req.full_url
        self.pedidos.append(url)
        if url in self.albuns:
            n = list(self.albuns).index(url)
            return f"https://photos.google.com/share/ALBUM{n}?key=CHAVE", f"x snAcKc', ext: 1, request:[\"ALBUM{n}\",null,null,\"CHAVE\"]".encode()
        if "batchexecute" in url:
            pedido = json.loads(json.loads(F.urllib.parse.parse_qs(req.data.decode())["f.req"][0])[0][0][1])
            lista, de = list(self.albuns.values())[int(pedido[0][5:])], int(pedido[1] or 0)
            dados = [None, lista[de:de + 2], str(de + 2) if de + 2 < len(lista) else ""]
            return url, (")]}'\n\n" + json.dumps([["wrb.fr", "snAcKc", json.dumps(dados)], ["di", 1]]) + "\n25\n").encode()
        if any(x in url for x in self.fora):
            raise F.ErroAlbum(F.SEM_RESPOSTA)
        return url, self.jpg

    def baixadas(self):
        return [u for u in self.pedidos if "googleusercontent" in u]


class OLink(unittest.TestCase):
    def test_so_um_album_compartilhado(self):
        longo = "https://photos.google.com/share/AF1QipExemploDeAlbumInventado?key=ChaveInventada01"
        for v, r in ((LINK, LINK), (f"  {LINK}/?utm=x ", LINK), (LINK.replace("https", "http"), LINK), (longo, longo), (longo.replace("/share", "/u/1/share") + "&hl=pt", longo)):
            self.assertEqual(F.limpar_link(v), r)
        for v in ("", None, 7, "album", "https://photos.google.com/album/AF1QipExemploDeAlbumInventado", longo.split("?")[0], "https://photos.app.goo.gl.fora.example/AlbumDaAna123",
                  "https://fora.example/AlbumDaAna123", "file:///etc/passwd", "https://photos.app.goo.gl/a/b", "http://[x"):
            with self.assertRaisesRegex(ValueError, "Cole o link de um álbum"):
                F.limpar_link(v)

    def test_os_itens(self):
        r = json.dumps([["wrb.fr", "snAcKc", json.dumps([None, [item("a"), item("v", video=True), item("x", url="https://fora.example/x"), item("y", url="http://lh3.googleusercontent.com/y"),
                                                                 None, ["só a chave"], [7, ["https://lh3.googleusercontent.com/z"], 1]], None])]])
        fotos, prox = F.itens(")]}'\n\n" + r)
        self.assertEqual(([f["url"][-2:] for f in fotos], prox), (["/a"], ""), "sem os vídeos, o que é de outro endereço e o que não se entende")
        self.assertRegex(fotos[0]["id"], F.ID_RE)
        for ruim in ("", "<html>", ")]}'\n\n[]", ")]}'\n\n[[\"wrb.fr\",\"snAcKc\",null]]"):
            with self.assertRaisesRegex(F.ErroAlbum, "Não consegui ler"):
                F.itens(ruim)

    def test_um_album_maior_que_o_limite(self):
        fotos = [{"id": f"{i:016x}", "url": "u", "em": i} for i in range(50)]
        r = F.escolher(fotos, 20, 5)
        self.assertEqual((len(r), [f["em"] for f in r[:5]]), (20, [49, 48, 47, 46, 45]), "as últimas que entraram vão sempre")
        self.assertEqual(r, F.escolher(fotos[::-1], 20, 5), "o sorteio não muda de um dia para o outro")
        self.assertEqual(F.escolher(fotos), fotos)

    def test_o_que_o_google_responde(self):
        def cai(e):
            return mock.patch.object(F.internet, "abrir", side_effect=e)
        req = F.urllib.request.Request(LINK)
        for e, txt in ((urllib.error.HTTPError(LINK, 404, "x", {}, None), F.NAO_ACHOU), (urllib.error.HTTPError(LINK, 500, "x", {}, None), F.SEM_RESPOSTA),
                       (F.internet.EnderecoBloqueado("casa"), F.SEM_RESPOSTA), (TimeoutError(), F.SEM_RESPOSTA)):
            with cai(e), self.assertRaises(F.ErroAlbum) as cm:
                F._abrir(req, 10)
            self.assertEqual(str(cm.exception), txt)
        r = mock.MagicMock()
        r.__enter__.return_value = mock.Mock(read=lambda n: b"0123456789"[:n], geturl=lambda: LINK)
        with mock.patch.object(F.internet, "abrir", return_value=r):
            self.assertEqual(F._abrir(req, 10), (LINK, b"0123456789"))
            with self.assertRaisesRegex(F.ErroAlbum, "Não consegui ler"):
                F._abrir(req, 9)
        with self.assertRaisesRegex(F.ErroAlbum, "Não consegui ler"):
            F.ler_album(LINK, lambda *a: ("https://accounts.google.com/x", b"entrar"))


class ACopia(unittest.TestCase):
    def setUp(self):
        self.pasta = os.path.join(tempfile.mkdtemp(), "fotos")
        self.addCleanup(shutil.rmtree, os.path.dirname(self.pasta), True)
        self.g = Google({LINK: [item("a", 1), item("b", 2), item("v", 3, video=True), item("c", 4), item("d", 5)], OUTRO: [item("z")]})
        self.link, self.logs = LINK, []
        self.f = self.nova()

    def nova(self):
        return F.Fotos(self.pasta, lambda: self.link, lambda *a: self.logs.append(" ".join(map(str, a))), self.g)

    def test_copia_uma_vez_e_so_volta_ao_google_no_dia_seguinte(self):
        self.assertEqual((self.f.ids(), self.f.ler("0" * 16)), ([], None))
        self.f.rodada(1000)
        r = self.f.ids()
        self.assertEqual((len(r), self.f.ler(r[0])), (4, JPG))
        self.assertTrue(all(u.endswith(F.TAMANHO) for u in self.g.baixadas()))
        self.assertEqual(self.f.estado(), {"n": 4, "total": 4, "copiando": False, "erro": "", "parou": False})
        n = len(self.g.pedidos)
        self.f.rodada(1000 + F.DIA - 1)
        self.assertEqual(len(self.g.pedidos), n, "no mesmo dia, nada é pedido ao Google")
        # reiniciou: as cópias continuam; no dia seguinte, só a nova é baixada, e a que saiu do álbum sai daqui
        self.g.albuns[LINK] = self.g.albuns[LINK][1:] + [item("e", 9)]
        g = self.nova()
        self.assertEqual(g.ids(), r)
        g.rodada(1000 + F.DIA)
        self.assertEqual((len(self.g.baixadas()), len(g.ids()), "/pw/e=" in self.g.baixadas()[-1]), (5, 4, True))
        self.assertNotEqual(g.ids(), r)
        self.assertNotIn("AlbumDaAna", " ".join(self.logs), "o link não vai para o registro")

    def test_o_google_falhou_as_copias_ficam(self):
        self.f.rodada(1000)
        antes = self.f.ids()
        self.g.albuns = {}
        self.f.rodada(1000 + F.DIA)
        self.assertEqual((self.f.ids(), self.f.estado()["erro"], self.f.estado()["parou"]), (antes, F.NAO_LEU, True))
        n = len(self.g.pedidos)
        self.f.rodada(1000 + F.DIA + 600)
        self.assertEqual(len(self.g.pedidos), n, "espera uma hora")
        self.g.albuns = {LINK: []}
        self.f.rodada(1000 + F.DIA + F.HORA)
        self.assertEqual((self.f.ids(), self.f.estado()["erro"]), (antes, F.SEM_FOTOS))

    def test_fotos_que_nao_vieram(self):
        self.g.fora = {"/pw/b="}
        self.f.rodada(1000)
        self.assertEqual((len(self.f.ids()), self.f.estado()["erro"]), (3, ""), "uma que falhou não para as outras")
        self.g.albuns[LINK], self.g.fora = [item(f"n{i}") for i in range(20)], {"/pw/n"}
        self.f.rodada(1000 + F.DIA)
        self.assertEqual((len(self.f.ids()), self.f.estado()["erro"], len(self.g.baixadas())), (3, F.SEM_RESPOSTA, 4 + F.SEGUIDAS), "para e tenta depois, sem perder as de antes")
        self.g.fora, self.g.jpg = set(), b"<html>"
        self.f.rodada(1000 + 2 * F.DIA)
        self.assertEqual((len(self.f.ids()), self.f.estado()["erro"]), (3, F.SEM_RESPOSTA), "só guarda uma imagem de verdade")

    def test_o_espaco(self):
        uso = namedtuple("uso", "free")
        with mock.patch.object(F.shutil, "disk_usage", return_value=uso(10)):
            self.f.rodada(1000)
        self.assertEqual((self.f.ids(), self.f.estado()["erro"]), ([], F.SEM_ESPACO))
        with mock.patch.object(F, "MAX_PASTA", len(JPG)):
            self.f.rodada(1000 + F.DIA)
        self.assertEqual(len(self.f.ids()), 2, "a pasta tem limite")

    def test_troca_de_album_e_o_quadro_que_saiu(self):
        self.f.rodada(1000)
        self.f.conferir(OUTRO)
        n = len(self.g.pedidos)
        self.link = OUTRO
        self.f.rodada(1001)
        self.assertEqual((len(self.f.ids()), len(self.g.pedidos) - n), (1, 1), "o que o Salvar leu serve: só a foto é pedida")
        with self.assertRaisesRegex(F.ErroAlbum, "não tem nenhuma foto"):
            self.g.albuns[LINK] = [item("v", video=True)]
            self.f.conferir(LINK)
        # trocado no meio da cópia: para, e a próxima volta é a do novo
        self.g.albuns[LINK] = [item("a"), item("b")]
        self.link, links = LINK, iter([LINK, LINK, OUTRO, OUTRO])
        self.f.album = lambda: next(links)
        self.f.acorda.clear()
        self.f.rodada(1002)
        self.assertEqual((len(self.g.baixadas()), self.f.acorda.is_set()), (6, True))
        self.f.album = lambda: ""
        self.f.rodada(1003)
        self.assertEqual((self.f.ids(), os.path.isdir(self.pasta)), ([], False), "sem o quadro, as cópias saem")
        self.f.rodada(1004)

    def test_com_a_pasta_da_casa_as_copias_ficam(self):
        self.f.rodada(1000)
        ids, n, folder = self.f.ids(), len(self.g.pedidos), [True]
        self.f = F.Fotos(self.pasta, lambda: self.link, lambda *a: None, self.g, paused=lambda: folder[0])
        self.f.rodada(1000 + 5 * F.DIA)
        self.assertEqual((self.f.ids(), len(self.g.pedidos)), (ids, n), "o Google não é consultado")
        folder[0] = False
        self.f.rodada(1000 + 5 * F.DIA)
        self.assertGreater(len(self.g.pedidos), n, "de volta ao Google Fotos")
        folder[0], self.link = True, ""
        self.f.rodada(1000 + 6 * F.DIA)
        self.assertEqual((self.f.ids(), os.path.isdir(self.pasta)), ([], False), "sem o quadro, as cópias saem")

    def test_o_laco(self):
        self.f.rodada = mock.Mock(side_effect=[OSError("disco"), None])
        self.f.acorda = mock.Mock(wait=mock.Mock(side_effect=[None, SystemExit]))
        with self.assertRaises(SystemExit):
            self.f.laco()
        self.assertEqual((self.f.rodada.call_count, self.logs), (2, ["Fotos: OSError"]))

    def test_a_copia_que_sumiu_do_disco(self):
        self.f.rodada(1000)
        i = self.f.ids()[0]
        os.remove(self.f._arq(i))
        self.assertIsNone(self.f.ler(i))
        self.assertIsNone(self.f.ler("../config"))


class OQuadro(unittest.TestCase):
    def test_o_link_faz_parte_do_quadro(self):
        q = Q.conferir({"listas": [{"pronta": "fotos", "album": LINK + "?x=1", "bloco": "dir_meio"}]})
        l = next(x for x in q["listas"] if x["id"] == "fotos")
        self.assertEqual((l["album"], l["bloco"], l["nome"]), (LINK, "dir_meio", "Fotos"))
        with self.assertRaisesRegex(ValueError, "Cole o link"):
            Q.conferir({"listas": [{"pronta": "fotos"}]})
        self.assertNotIn("fotos", [x["id"] for x in Q.limpar({"listas": [{"pronta": "fotos", "album": "x"}]})["listas"]], "guardado sem um link que vale: não há quadro")
        self.assertEqual([p for p in Q.paginas(q, []) if p["id"] == "fotos"], [], "sem nenhuma cópia, nada na Tela cheia")
        p = next(p for p in Q.paginas(q, [], apps={"correria:fotos": {"n": 3, "v": "abc"}}) if p["id"] == "fotos")
        self.assertEqual(p, {"id": "fotos", "titulo": "Fotos", "bloco": "dir_meio", "fotos": {"n": 3, "v": "abc"}})

    def test_pela_ia(self):
        q = Q.limpar({})
        with self.assertRaisesRegex(ValueError, "Falta o album"):
            Q.mudar(q, {"lista": "Fotos"}, [])
        with self.assertRaisesRegex(ValueError, "Cole o link"):
            Q.mudar(q, {"lista": "Fotos", "album": "x"}, [])
        with self.assertRaisesRegex(ValueError, "só no quadro Fotos"):
            Q.mudar(q, {"lista": "Placar", "album": LINK}, [])
        with self.assertRaisesRegex(ValueError, "Falta a lista"):
            Q.mudar(q, {"album": LINK}, [])
        q, txt = Q.mudar(q, {"lista": "fotos", "album": LINK, "bloco": "dir_baixo"}, [])
        self.assertIn("«Fotos» com o álbum do link", txt)
        for apps, diz in ((None, "nenhuma foto"), ({"correria:fotos": {"n": 3, "v": "a"}}, "3 fotos, uma de cada vez")):
            t = Q.texto(q, [], apps=apps)
            self.assertIn(diz, t)
            self.assertNotIn("goo.gl", t + txt, "o link não vai para a IA")


    def test_a_pasta_da_casa(self):
        q = Q.limpar({"listas": [{"pronta": "fotos", "origem": "pasta"}]})
        l = next(x for x in q["listas"] if x["id"] == "fotos")
        self.assertEqual((l["origem"], "album" in l), ("pasta", False))
        for album, kept in ((LINK, LINK), ("lixo", None)):
            l = next(x for x in Q.limpar({"listas": [{"pronta": "fotos", "origem": "pasta", "album": album}]})["listas"] if x["id"] == "fotos")
            self.assertEqual((l["origem"], l.get("album")), ("pasta", kept), "o link continua guardado, para voltar")
        l = next(x for x in Q.limpar({"listas": [{"pronta": "fotos", "origem": "outra", "album": LINK}]})["listas"] if x["id"] == "fotos")
        self.assertNotIn("origem", l)
        self.assertFalse(any(x["id"] == "fotos" for x in Q.limpar({"listas": [{"pronta": "fotos", "origem": "outra"}]})["listas"]))

    def test_a_pasta_pela_ia(self):
        q, txt = Q.mudar(Q.limpar({}), {"lista": "Fotos", "fotos_de": "pasta"}, {})
        self.assertIn("com as fotos da pasta da casa", txt)
        with self.assertRaisesRegex(ValueError, "Falta o album"):
            Q.mudar(q, {"lista": "Fotos", "fotos_de": "google"}, {})
        q, txt = Q.mudar(q, {"lista": "Fotos", "album": LINK}, {})
        self.assertFalse(any("origem" in l for l in q["listas"]), "o link novo volta ao Google Fotos")
        q = Q.mudar(q, {"lista": "Fotos", "fotos_de": "pasta"}, {})[0]
        q, txt = Q.mudar(q, {"lista": "Fotos", "fotos_de": "google"}, {})
        self.assertEqual((next(l["album"] for l in q["listas"] if l["id"] == "fotos"), "com o álbum do Google Fotos" in txt), (LINK, True))
        for args in ({"lista": "Fotos", "fotos_de": "nuvem"}, {"lista": "Placar", "fotos_de": "pasta"}, {"fotos_de": "pasta"}):
            with self.assertRaises(ValueError):
                Q.mudar(q, args, {})


class NoServidor(Base):
    def setUp(self):
        super().setUp()
        self.g = Google({LINK: [item("a"), item("b"), item("c")]})
        self.pasta = os.path.join(tempfile.mkdtemp(), "fotos")
        self.addCleanup(shutil.rmtree, os.path.dirname(self.pasta), True)
        p = mock.patch.object(S, "ALBUM_FOTOS", F.Fotos(self.pasta, S.album_do_quadro, S.log, self.g))
        p.start()
        self.addCleanup(p.stop)

    def ver(self, caminho):
        st, r = pedir_url(self.url + caminho, cab=self.CAB)
        return st, json.loads(r)

    def salvar(self, link):
        st, r = pedir_url(self.url + "/api/config", "POST", {"quadro_mudar": {"lista": {"id": "fotos", "pronta": "fotos", "album": link, "bloco": "dir_meio"}}}, self.CAB)
        return st, json.loads(r)

    def test_do_link_a_tela_cheia(self):
        st, r = self.salvar("https://photos.app.goo.gl/NaoExiste99")
        self.assertEqual((st, r["erro"], S.album_do_quadro()), (400, F.NAO_LEU, ""), "um álbum que não abre não é salvo")
        st, r = self.salvar(LINK)
        self.assertEqual((st, S.album_do_quadro(), S.ALBUM_FOTOS.acorda.is_set()), (200, LINK, True))
        self.assertEqual(r["quadro"]["fotos"], {"n": 0, "total": 0, "copiando": False, "erro": "", "parou": False})
        n = len(self.g.pedidos)
        self.assertEqual((self.salvar(LINK)[0], len(self.g.pedidos)), (200, n), "o mesmo álbum não é conferido de novo")
        with mock.patch.object(S, "sem_painel_de_fotos", return_value=""):
            self.assertNotIn("fotos", [p["id"] for p in self.ver("/api/quadro")[1]["paginas"]])
            S.ALBUM_FOTOS.rodada()
            r = self.ver("/api/fotos")[1]
            p = next(p for p in self.ver("/api/quadro")[1]["paginas"] if p["id"] == "fotos")
            self.assertEqual(p["fotos"], {"n": 3, "v": r["v"]})
            self.assertNotIn("fotos", [x["id"] for x in self.ver("/api/agora?novo=1")[1]["paginas"]], "só na Tela cheia")
        with S.urllib.request.urlopen(S.urllib.request.Request(self.url + "/api/fotos/" + r["ids"][0], headers=self.CAB), timeout=10) as x:
            self.assertEqual((x.read(), x.headers["Content-Type"], "immutable" in x.headers["Cache-Control"]), (JPG, "image/jpeg", True))
        for ruim in ("0" * 16, "..%2Fconfig.json", ""):
            self.assertEqual(pedir_url(self.url + "/api/fotos/" + ruim, cab=self.CAB)[0], 404, ruim)
        pr = json.loads(pedir_url(self.url + "/api/quadro/previa", "POST", {"lista": {"pronta": "fotos"}}, self.CAB)[1])
        self.assertIn(pr["pagina"]["fotos"]["uma"], r["ids"])
        self.assertNotIn("exemplo", pr)

    def test_da_pasta_da_casa_a_tela_cheia(self):
        folder = photo_folder.PhotoFolder(os.path.dirname(self.pasta), S.log)
        with mock.patch.object(S, "HOUSE_PHOTOS", folder), mock.patch.object(S, "sem_painel_de_fotos", return_value=""):
            self.assertEqual(json.loads(pedir_url(self.url + "/api/fotos/pasta", "POST", {}, self.CAB)[1]), {"n": 0, "fora": {"formato": 0, "tamanho": 0, "estragadas": 0}})
            self.assertTrue(os.path.isdir(folder.root), "a pasta fica pronta para receber as fotos")
            for name, data in (("a.jpg", jpeg(6)), ("b.png", png()), ("c.heic", b"x")):
                with open(os.path.join(folder.root, name), "wb") as f:
                    f.write(data)
            st, r = pedir_url(self.url + "/api/config", "POST", {"quadro_mudar": {"lista": {"id": "fotos", "pronta": "fotos", "origem": "pasta", "bloco": "dir_meio"}}}, self.CAB)
            self.assertEqual((st, json.loads(r)["quadro"]["fotos"]), (200, {"origem": "pasta", "n": 2, "fora": {"formato": 1, "tamanho": 0, "estragadas": 0}, "copiadas": 0}))
            self.assertEqual(self.g.pedidos, [], "nada vai ao Google")
            r = self.ver("/api/fotos")[1]
            page = next(p for p in self.ver("/api/quadro")[1]["paginas"] if p["id"] == "fotos")
            self.assertEqual((page["fotos"], len(r["ids"])), ({"n": 2, "v": r["v"]}, 2))
            kinds = set()
            for code in r["ids"]:
                with S.urllib.request.urlopen(S.urllib.request.Request(self.url + "/api/fotos/" + code, headers=self.CAB), timeout=10) as x:
                    kinds.add(x.headers["Content-Type"])
                    self.assertNotIn(PLACE, x.read(), "o local gravado na foto não sai")
            self.assertEqual(kinds, {"image/jpeg", "image/png"})
            shown = json.loads(pedir_url(self.url + "/api/quadro/previa", "POST", {"lista": {"pronta": "fotos", "origem": "pasta"}}, self.CAB)[1])
            self.assertIn(shown["pagina"]["fotos"]["uma"], r["ids"])

    def test_a_pasta_que_nao_aceita_gravacao(self):
        with mock.patch.object(S, "HOUSE_PHOTOS", photo_folder.PhotoFolder(self.pasta, S.log)), mock.patch.object(photo_folder.os, "makedirs", side_effect=PermissionError):
            st, r = pedir_url(self.url + "/api/fotos/pasta", "POST", {}, self.CAB)
        self.assertEqual((st, "Não consegui criar a pasta das fotos" in json.loads(r)["erro"]), (400, True))

    def test_pela_ia_e_a_cronologia_de_antes(self):
        with self.assertRaisesRegex(ValueError, "Não consegui ler"):
            S.quadro_mudar({"lista": "Fotos", "album": OUTRO})
        self.assertIn("com o álbum do link", S.quadro_mudar({"lista": "Fotos", "album": LINK}))
        self.assertEqual(S.album_do_quadro(), LINK)
        with mock.patch.object(S, "DEV", False):
            for v, porque in (((1, 260, 0), "Precisa do CronologIA 1.261.0 ou mais novo."), ((1, 261, 0), "")):
                with mock.patch.object(S, "versao_painel", return_value=v):
                    m = next(x for x in S.quadro_modelos() if x["tipo"] == "fotos")
                    self.assertEqual((m["porque"], m["disponivel"], S.quadro_desligado("fotos")), (porque, not porque, bool(porque)))


class NaTela(Tela166):
    foto, cabe = CasaEmDia.foto, CasaEmDia.cabe

    def setUp(self):
        super().setUp()
        self.publicar_app()
        os.makedirs(os.path.join(S.SHARE_DIR, "cronologia"), exist_ok=True)
        with open(os.path.join(S.SHARE_DIR, "cronologia", "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"app": "cronologia", "nome": "CronologIA", "versao": "1.261.0", "tela": "/api/hassio_ingress/AbC123_-xyz"}, f)
        self.pasta = os.path.join(tempfile.mkdtemp(), "fotos")
        self.addCleanup(shutil.rmtree, os.path.dirname(self.pasta), True)
        self.g = Google({LINK: [item(c) for c in "abcd"]})
        p = mock.patch.object(S, "ALBUM_FOTOS", F.Fotos(self.pasta, S.album_do_quadro, S.log, self.g))
        p.start()
        self.addCleanup(p.stop)
        S.salvar_config({"cheia": True, "quadros_on": True, "quadro": {"ligado": True, "listas": []}})

    def painel(self, sabe=True):
        self.pg.unroute("**/api/hassio_ingress/**")
        self.pg.route("**/api/hassio_ingress/**", lambda r: r.fulfill(body=PAINEL % (", fotos: true" if sabe else ""), content_type="text/html"))
        self.recarregar()
        self.pg.click('[data-a="cheia"]')
        self.pg.wait_for_function("() => { const p = document.querySelector('#painel'); return p && p.contentWindow.__b && p.contentWindow.__b.length; }")
        return next(f for f in self.pg.frames if "painel=1" in f.url)

    def test_do_link_a_tela_cheia(self):
        self.abrir(largura=1440, altura=900)
        self.pg.add_init_script("Element.prototype.requestFullscreen = function () { return Promise.resolve(); };")
        self.g.jpg = base64.b64decode(self.pg.evaluate("""() => { const c = document.createElement('canvas'); c.width = 320; c.height = 200; const x = c.getContext('2d');
          x.fillStyle = '#4a90c2'; x.fillRect(0, 0, 320, 200); x.fillStyle = '#ffd76a'; x.beginPath(); x.arc(220, 70, 30, 0, 7); x.fill(); return c.toDataURL('image/jpeg').split(',')[1]; }"""))
        self.ir("quadros")
        self.pg.click('[data-aqui="qd-nova"]')
        self.pg.click('#qd-pronto [data-a="qd-modelo"][data-v="fotos"]')
        self.pg.wait_for_selector("#qd-album")
        self.assertEqual(self.pg.locator("#qd-estilo, #qd-nome, #qd-busca").count(), 0, "só o link e o lugar")
        self.pg.click('[data-a="qd-salvar"]')
        self.pg.wait_for_selector('#qd-album[aria-invalid="true"]')
        self.pg.fill("#qd-album", "https://photos.app.goo.gl/NaoExiste99")
        self.pg.click('#qd-onde [data-v="dir_meio"]')
        self.assertEqual(self.pg.input_value("#qd-album"), "https://photos.app.goo.gl/NaoExiste99", "a tela redesenhada guarda o que se escreveu")
        self.pg.click('[data-a="qd-salvar"]')
        self.pg.wait_for_function("() => /Não consegui ler esse álbum/.test(document.querySelector('#toast').textContent)")
        self.pg.fill("#qd-album", LINK)
        self.foto("196-janela-1440")
        self.pg.click('[data-a="qd-salvar"]')
        self.pg.wait_for_selector("#qd-album", state="detached")
        linha = '.qd-lista[data-qd="fotos"]'
        self.assertIn("Copiando as fotos do álbum.", self.pg.inner_text(linha))
        self.assertIn("Trocar a cada", self.pg.inner_text("#qd-dir_meio"), "as fotos trocam mesmo sendo o único quadro do lugar")
        S.ALBUM_FOTOS.rodada()
        self.pg.evaluate("CORRERIA_TESTE.carregar()")
        self.pg.wait_for_function("(s) => document.querySelector(s).innerText.includes('4 fotos do álbum, em ordem aleatória.')", arg=linha)
        self.pg.click(f'{linha} [data-a="qd-editar"]')
        self.assertEqual(self.pg.input_value("#qd-album"), LINK)
        self.pg.click('[data-a="qd-ver"]')
        self.pg.wait_for_function("() => { const i = document.querySelector('#qd-previa-corpo img.qp-foto'); return i && i.naturalWidth === 320; }")
        self.pg.keyboard.press("Escape")
        self.pg.keyboard.press("Escape")
        self.pg.wait_for_selector("#qd-album", state="detached")
        self.pg.click('#lado [data-a="lado-ir"] >> nth=0')
        # a CronologIA de antes não sabe desenhar: o lugar fica sem nada, em vez de um cartão vazio
        fr = self.painel(sabe=False)
        self.pg.wait_for_timeout(600)
        self.assertIsNone(fr.evaluate("__b.at(-1).dir_meio"))
        self.pg.keyboard.press("Escape")
        self.pg.wait_for_selector("body:not(.cheia)")
        S.salvar_config({"quadro_mudar": {"trocas": {"dir_meio": 5}}})
        pedidas = len(self.g.pedidos)
        fr = self.painel()
        fr.wait_for_function("() => __b.at(-1).dir_meio && __b.at(-1).dir_meio.foto")
        p = fr.evaluate("__b.at(-1).dir_meio")
        self.assertRegex(p["foto"], r"^/api/fotos/[0-9a-f]{16}$")
        self.assertEqual({k: v for k, v in p.items() if k != "foto"}, {"titulo": "Fotos", "n": 1, "de": 1})
        # o baralho: as quatro passam antes de alguma voltar (aqui, o tempo passa na mão)
        vistas = [p["foto"]]
        for _ in range(3):
            self.pg.wait_for_timeout(250)
            fr.evaluate("(n) => { window.__n = __b.at(-1).dir_meio.foto; parent.postMessage({painel: 'quadro', bloco: 'dir_meio', passo: 1}, location.origin); }", 0)
            fr.wait_for_function("() => __b.at(-1).dir_meio.foto !== __n")
            vistas.append(fr.evaluate("__b.at(-1).dir_meio.foto"))
        self.assertEqual(len(set(vistas)), 4, vistas)
        fr.evaluate("window.__n = __b.at(-1).dir_meio.foto")
        fr.wait_for_function("() => __b.at(-1).dir_meio.foto !== __n", timeout=9000)  # e sozinha, no tempo do lugar
        self.assertEqual(len(self.g.pedidos), pedidas, "a tela só lê as cópias: nada vai ao Google")

    def test_a_pasta_da_casa_na_janela(self):
        folder = photo_folder.PhotoFolder(os.path.dirname(self.pasta), S.log)
        p = mock.patch.object(S, "HOUSE_PHOTOS", folder)
        p.start()
        self.addCleanup(p.stop)
        self.abrir(largura=390, altura=844)
        self.ir("quadros")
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
        self.pg.wait_for_function("() => document.querySelector('#qd-pasta-tem').textContent.startsWith('2 fotos na pasta. 1 arquivo HEIC')")
        self.foto("pasta-da-casa-390")
        self.assertEqual(self.pg.evaluate("document.documentElement.scrollWidth"), 390)
        self.pg.click('[data-a="qd-salvar"]')
        row = '.qd-lista[data-qd="fotos"]'
        self.pg.wait_for_function("(s) => { const l = document.querySelector(s); return l && l.innerText.includes('2 fotos na pasta.'); }", arg=row)
        self.assertEqual(self.g.pedidos, [])
        self.pg.click(f'{row} [data-a="qd-editar"]')
        self.pg.wait_for_selector("#qd-pasta")
        self.assertEqual(self.pg.get_attribute('#qd-photos-from [data-v="pasta"]', "aria-checked"), "true")

    def test_o_google_parou_e_a_tela_oferece_a_pasta(self):
        S.salvar_config({"quadro_mudar": {"lista": {"id": "fotos", "pronta": "fotos", "album": LINK, "bloco": "dir_meio"}}})
        S.ALBUM_FOTOS.rodada(1000)
        self.g.albuns.clear()
        S.ALBUM_FOTOS.rodada(1000 + F.DIA)
        self.abrir(largura=390, altura=844)
        self.ir("quadros")
        row = '.qd-lista[data-qd="fotos"]'
        for said in ("Não consegui ler esse álbum", "As 4 fotos guardadas continuam na Tela cheia.", "use a Pasta da casa."):
            self.assertIn(said, self.pg.inner_text(row))
        self.pg.click(f'{row} [data-a="qd-editar"]')
        self.assertIn("use a Pasta da casa.", self.pg.inner_text("#qd-photos-problem"))
        self.pg.click('#qd-photos-from [data-v="pasta"]')
        self.pg.wait_for_selector("#qd-pasta")
        self.assertIn("4 fotos copiadas do Google Fotos continuam guardadas", self.pg.inner_text("#qd-pasta"))


if __name__ == "__main__":
    unittest.main()
