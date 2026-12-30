"""O contrato «Adicionar pelo CorrerIA», no servidor: o endereço da tela no navegador (o X-Ingress-Path que o ingress manda, guardado em
/data/tela.txt) e o que o + daqui cria (os novos), no correria.json; só o que está ligado e tem de onde vir. A janela de cadastro
(?novo=<tipo>&janela=1) está no tests/test_screen_add_correria.py."""
import json
import os
import unittest
import unittest.mock as mock

from tests import support
from tests.support import S, ask_for

MOVIE = {"tipo": "filme", "nome": "Filme", "ic": "film"}
SERIES_ITEM = {"tipo": "serie", "nome": "Série", "ic": "tv"}
GAME = {"tipo": "jogo", "nome": "Jogo", "ic": "gamepad"}
BOOK = {"tipo": "livro", "nome": "Livro", "ic": "book-open"}


class TestAddCorrerIA(unittest.TestCase):
    def setUp(self):
        support.clear()
        S.SCREEN["v"] = None  # o endereço da tela é da casa de cada teste
        self.addCleanup(S.SCREEN.update, v=None)
        self.base = support.Server.do_upload()
        self.file = os.path.join(S.SHARE_DIR, "correria.json")

    def correria(self):
        with open(self.file, encoding="utf-8") as f:
            return json.load(f)

    def screen(self, full_path, route="/api/rev"):
        return ask_for(self.base, "GET", route, hdr={"X-Ingress-Path": full_path})

    def test_a_tela_pelo_ingress(self):
        ask_for(self.base, "POST", "/api/ajustes", {"correria": True})
        self.assertNotIn("tela", self.correria(), "o app nunca foi aberto: sem a chave")
        for bad in ("/api/hassio_ingress/../../x", "/api/hassio_ingress/curto", "/outro/AbC123_-xyz", ""):
            self.screen(bad)
        self.assertNotIn("tela", self.correria(), "um endereço fora do jeito do ingress não vale")
        self.assertFalse(os.path.exists(S.SCREEN_PATH))
        self.screen("/api/hassio_ingress/AbC123_-xyz/", "/")
        self.assertEqual(self.correria()["tela"], "/api/hassio_ingress/AbC123_-xyz", "sem a barra do fim")
        with open(S.SCREEN_PATH, encoding="utf-8") as f:
            self.assertEqual(f.read(), "/api/hassio_ingress/AbC123_-xyz", "guardado para as reinicializações")
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(oct(os.stat(S.SCREEN_PATH).st_mode & 0o777), "0o600")
        # o mesmo endereço a cada pedido não grava o correria.json de novo
        with mock.patch.object(S, "publish_to_correria") as pub:
            self.screen("/api/hassio_ingress/AbC123_-xyz")
            ask_for(self.base, "POST", "/api/titulo", {"acao": "nada"}, hdr={"X-Ingress-Path": "/api/hassio_ingress/AbC123_-xyz"})
        pub.assert_not_called()
        # o endereço muda (o app instalado de novo): grava de novo
        self.screen("/api/hassio_ingress/OutroToken99")
        self.assertEqual(self.correria()["tela"], "/api/hassio_ingress/OutroToken99")
        # O cabeçalho novo do Home Assistant vale quando o de sempre não vem
        ask_for(self.base, "GET", "/api/rev", hdr={"X-Ingress-Path": "/api/hassio_ingress/OutroToken99", "X-Forwarded-Prefix": "/api/hassio_ingress/DoNavegador1"})
        self.assertEqual(self.correria()["tela"], "/api/hassio_ingress/OutroToken99", "com os dois, o de sempre")
        ask_for(self.base, "GET", "/api/rev", hdr={"X-Forwarded-Prefix": "/api/hassio_ingress/SoONovo12345"})
        self.assertEqual(self.correria()["tela"], "/api/hassio_ingress/SoONovo12345")
        self.screen("/api/hassio_ingress/OutroToken99")
        # o CorrerIA chega pela rede dos apps, não pelo ingress: o pedido dele não muda a tela
        st, _ = ask_for(self.base, "GET", "/api/integracao/ferramentas", hdr={"Authorization": "Bearer " + S.CORRERIA.key(), "X-Ingress-Path": "/api/hassio_ingress/DaRede12345"})
        self.assertEqual(st, 200)
        self.assertEqual(self.correria()["tela"], "/api/hassio_ingress/OutroToken99")
        # depois de reiniciar, vem do /data; um arquivo estragado não vale
        S.SCREEN["v"] = None
        self.assertEqual(S.screen(), "/api/hassio_ingress/OutroToken99")
        with open(S.SCREEN_PATH, "w", encoding="utf-8") as f:
            f.write("javascript:alert(1)")
        S.SCREEN["v"] = None
        self.assertEqual(S.screen(), "")
        ask_for(self.base, "POST", "/api/ajustes", {"correria": False})
        self.assertFalse(os.path.exists(self.file), "desligado, o arquivo sai (com a tela junto)")

    def test_sem_conseguir_guardar_a_tela(self):
        ask_for(self.base, "POST", "/api/ajustes", {"correria": True})
        write = S.safe_files.write

        def without_screen(full_path, *a, **k):
            if full_path == S.SCREEN_PATH:
                raise OSError("disco cheio")
            return write(full_path, *a, **k)
        with mock.patch.object(S.safe_files, "write", side_effect=without_screen), mock.patch.object(S, "log") as log:
            self.screen("/api/hassio_ingress/SemDisco123")
        self.assertTrue(any("Não consegui guardar o endereço da tela:" in c[0] for c in log.call_args_list), log.call_args_list)
        self.assertEqual(self.correria()["tela"], "/api/hassio_ingress/SemDisco123", "o CorrerIA fica sabendo mesmo assim")

    def test_novos_so_o_que_esta_ligado(self):
        ask_for(self.base, "POST", "/api/ajustes", {"correria": True})
        self.assertEqual(self.correria()["novos"], [], "sem a chave do TMDB, sem a conta do IGDB e os livros desligados: nada")
        ask_for(self.base, "POST", "/api/tmdb", {"chave": support.KEY})
        self.assertEqual(self.correria()["novos"], [MOVIE, SERIES_ITEM], "a chave do TMDB traz os filmes e as séries")
        st, _ = ask_for(self.base, "POST", "/api/igdb", {"cliente": support.IGDB_ID, "segredo": support.IGDB_SECRET})
        self.assertEqual(st, 200)
        self.assertEqual(self.correria()["novos"], [MOVIE, SERIES_ITEM, GAME], "na ordem do +")
        ask_for(self.base, "POST", "/api/ajustes", {"tipos": {"livro": True, "filme": False}})
        self.assertEqual(self.correria()["novos"], [SERIES_ITEM, GAME, BOOK], "Opções › O que controlar: o desligado some")
        r = S.use_tool({"nome": "mudar_opcoes", "argumentos": {"series": False}, "cliente": "WhatsApp"})
        self.assertIn("séries desligados", r["texto"])
        self.assertEqual(self.correria()["novos"], [GAME, BOOK], "pela ferramenta também")
        ask_for(self.base, "POST", "/api/igdb", {"cliente": "", "segredo": ""})
        self.assertEqual(self.correria()["novos"], [BOOK], "sem a conta do IGDB, sem os jogos")
        ask_for(self.base, "POST", "/api/ajustes", {"tipos": {"filme": True}})
        ask_for(self.base, "POST", "/api/tmdb", {"chave": ""})
        self.assertEqual(self.correria()["novos"], [BOOK], "sem a chave do TMDB, sem os filmes")
        for n in self.correria()["novos"]:
            self.assertRegex(n["tipo"], r"^[a-z_]{1,20}$")
            self.assertLessEqual(len(n["nome"]), 30)
        ask_for(self.base, "POST", "/api/ajustes", {"correria": False})
        ask_for(self.base, "POST", "/api/tmdb", {"chave": support.KEY})
        self.assertFalse(os.path.exists(self.file), "com o CorrerIA desligado, nada é gravado")


if __name__ == "__main__":
    unittest.main()
