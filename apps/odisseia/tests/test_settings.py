"""O que está desligado em Opções › O que controlar e no Guardar o que foi concluído some também das ferramentas do CorrerIA (e da Conversa), não
pede nada ao TMDB, ao IGDB ou à Open Library, tira os sensores dele do Home Assistant e vai no recursos do correria.json; a chave do CorrerIA é
«Usar com o CorrerIA»."""
import io
import json
import os
import unittest
from pathlib import Path
import unittest.mock as mock

from tests import support
from tests.support import S, ask_for


class TestConfigs(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()
        S.store_key(support.KEY)
        S.store_igdb(support.IGDB_ID, support.IGDB_SECRET)
        self.addCleanup(S._sensors.update, sig=None, em=0.0, tirados=set())

    def kinds(self, **t):
        st, _ = ask_for(self.base, "POST", "/api/ajustes", {"tipos": t})
        self.assertEqual(st, 200)

    def names(self):
        st, r = ask_for(self.base, "GET", "/api/integracao/ferramentas", hdr={"Authorization": "Bearer " + S.CORRERIA.key()})
        self.assertEqual(st, 401, "o CorrerIA desligado")
        ask_for(self.base, "POST", "/api/ajustes", {"correria": True})
        st, r = ask_for(self.base, "GET", "/api/integracao/ferramentas", hdr={"Authorization": "Bearer " + S.CORRERIA.key()})
        self.assertEqual(st, 200)
        ask_for(self.base, "POST", "/api/ajustes", {"correria": False})
        return {f["nome"]: f for f in r["ferramentas"]}

    def test_the_phone_shortcut_path(self):
        """O caminho do Atalho no celular: o do app no Home Assistant; fora dele, nenhum."""
        for host, path in (("a1b2c3d4-odisseia", "/app/a1b2c3d4_odisseia"), ("local-odisseia", "/app/local_odisseia"), ("meu-pc", None)):
            with self.subTest(host=host), mock.patch.dict(os.environ, {"ODISSEIA_HOST": host}):
                self.assertEqual(ask_for(self.base, "GET", "/api/estado")[1]["atalho"], path)

    def test_0_61_a_ordem_dos_cartoes_dos_graficos(self):
        """A ordem e os escondidos dos Gráficos, para a casa toda."""
        st, r = ask_for(self.base, "GET", "/api/estado")
        self.assertEqual((r["ajustes"]["graficos_ordem"], r["ajustes"]["graficos_ocultos"]), ([], []), "de início, a ordem de sempre")
        st, r = ask_for(self.base, "POST", "/api/ajustes", {"graficos_ordem": ["quem_filme", "resumo", "fila"], "graficos_ocultos": ["idade"]})
        self.assertEqual((st, r["ajustes"]["graficos_ordem"], r["ajustes"]["graficos_ocultos"]), (200, ["quem_filme", "resumo", "fila"], ["idade"]))
        for bad in ("resumo", ["fila", "fila"], ["Fila"], ["a-b"], [""], [1], ["x"] * 61):
            with self.subTest(ruim=str(bad)[:30]):
                st, r = ask_for(self.base, "POST", "/api/ajustes", {"graficos_ordem": bad})
                self.assertEqual(st, 400, r)
        self.assertEqual(S.read()["ajustes"]["graficos_ordem"], ["quem_filme", "resumo", "fila"], "o que não vale não muda nada")
        # o arquivo mexido à mão: só os que valem, sem repetir
        self.assertEqual(S.R.card_list(["fila", "fila", "Fila", 3, "quem_serie"]), ["fila", "quem_serie"])
        self.assertEqual(S.R.card_list(None), [])
        ask_for(self.base, "POST", "/api/ajustes", {"graficos_ordem": []})
        self.assertEqual(S.read()["ajustes"]["graficos_ordem"], [], "Voltar à ordem de sempre")
        # A do Relatório (e do PDF), com as listas do Mostrar itens; uma não mexe na outra
        st, r = ask_for(self.base, "POST", "/api/ajustes", {"relatorio_ordem": ["itens_filme", "resumo"], "relatorio_ocultos": ["quem_jogo"]})
        self.assertEqual((st, r["ajustes"]["relatorio_ordem"], r["ajustes"]["relatorio_ocultos"], r["ajustes"]["graficos_ordem"]), (200, ["itens_filme", "resumo"], ["quem_jogo"], []))
        self.assertEqual(ask_for(self.base, "POST", "/api/ajustes", {"relatorio_ocultos": ["quem jogo"]})[0], 400)

    def test_a_lista_segue_o_que_esta_ligado(self):
        every_one = [f["nome"] for f in S.tool_list.item_list()]
        fs = self.names()  # de início: filmes, séries e jogos; os livros desligados
        self.assertEqual([n for n in every_one if n not in fs], ["lendo", "buscar_livro", "novidades", "biblioteca", "precos", "continuacoes"],
                         "as Novidades dos jogos, as lojas e os preços começam desligados")
        self.assertEqual(fs["buscar"]["entrada"]["properties"]["tipo"]["enum"], ["filme", "serie", "jogo"])
        self.assertEqual(fs["buscar"]["entrada"]["properties"]["situacao"]["enum"], ["quero", "visto"])
        self.kinds(livro=True, serie=False)
        fs = self.names()
        self.assertEqual([n for n in every_one if n not in fs], ["proximo_episodio", "novidades", "biblioteca", "precos", "continuacoes"])
        self.assertEqual(fs["adicionar"]["entrada"]["properties"]["tipo"]["enum"], ["filme", "jogo", "livro"])
        self.kinds(filme=False, jogo=False)
        fs = self.names()
        self.assertEqual([n for n in every_one if n not in fs], ["lista_pronta", "adicionar_colecao", "proximo_episodio", "novidades", "biblioteca", "precos", "continuacoes"])
        self.assertEqual(fs["categoria"]["entrada"]["properties"]["tipo"]["enum"], ["livro"])
        # sem guardar o que foi concluído, o buscar não filtra por visto
        ask_for(self.base, "POST", "/api/ajustes", {"historico": False})
        fs = self.names()  # Sem a situacao (só sobraria o quero)
        self.assertEqual([n for n, f in fs.items() if "situacao" in f["entrada"]["properties"]], [])
        # a Conversa daqui também
        with mock.patch.object(S.IA, "Agent") as ag:
            S.agent("person.ana")
        self.assertNotIn("lista_pronta", [f["nome"] for f in ag.call_args[0][0]])
        # a recusa na hora: nada vai lá fora
        before = len(support.TMDB.requests)
        with self.assertRaises(S.tool_list.ToolError) as e:
            S.use_tool({"nome": "lista_pronta", "argumentos": {"lista": "em_alta"}, "cliente": "WhatsApp"})
        self.assertIn("filmes ou séries ou jogos estão desligados", str(e.exception))
        self.kinds(livro=False, serie=True)
        with self.assertRaises(S.tool_list.ToolError) as e:
            S.use_tool({"nome": "buscar_livro", "argumentos": {"nome": "Rio"}, "cliente": "WhatsApp"})
        self.assertIn("livros estão desligados", str(e.exception))
        self.assertEqual(S.use_in_conversation("buscar_livro", {"nome": "Rio"}, "person.ana")[1], True)
        self.assertEqual(len(support.TMDB.requests), before)

    def test_um_tipo_desligado_nao_atualiza(self):
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"}, "")
        S.add({"tipo": "serie", "tmdb": 202, "situacao": "quero"}, "")
        S.add({"tipo": "filme", "tmdb": 103, "situacao": "visto"}, "")
        d = S.read()
        for t in d["titulos"]:
            t["tmdb_em"] = "2000-01-01T00:00:00"
        S.save_titles(d)
        ids = {t["tmdb"]: t["id"] for t in d["titulos"]}
        self.kinds(serie=False)
        with mock.patch.object(S, "refresh_titles") as a, mock.patch.object(S.time, "sleep"):
            S.one_lap()
        self.assertEqual(sorted(c[0][0] for c in a.call_args_list), sorted([ids[101], ids[103]]), "a série desligada, não")
        ask_for(self.base, "POST", "/api/ajustes", {"historico": False})
        with mock.patch.object(S, "refresh_titles") as a, mock.patch.object(S.time, "sleep"):
            S.one_lap()
        self.assertEqual([c[0][0] for c in a.call_args_list], [ids[101]], "sem guardar, o concluído (escondido) também não")

    def test_os_sensores_do_que_esta_desligado_saem(self):
        d = S.read()
        self.assertEqual(S.outside_sensors(d), [S.SENSOR_PROMOTION], "0.63.0: o da promoção, sem o Menor preço")
        d["ajustes"]["tipos"].update(serie=False, jogo=False)
        d["ajustes"]["historico"] = False
        self.assertEqual(S.outside_sensors(d), ["sensor.odisseia_em_andamento", "sensor.odisseia_proximo_episodio",
                                              "sensor.odisseia_proximo_jogo", S.SENSOR_COMPLETED, S.SENSOR_PROMOTION])
        self.assertEqual(list(S.sensor_states(d)), ["sensor.odisseia_quero_ver", S.SENSOR_OUT_TODAY], "0.85.0: o que sai hoje conta os filmes também")
        # publicado: o que acabou de desligar sai do Home Assistant uma vez; o que voltou, volta
        d = S.read()
        d["ajustes"]["sensores"] = True
        S.save_titles(d)
        posted, deleted = [], []
        urlopen = lambda req, timeout=0: deleted.append((req.get_method(), req.full_url.rsplit("/", 1)[-1])) or io.BytesIO(b"")  # noqa: E731
        with mock.patch.object(S, "TOKEN", "x"), mock.patch.object(S, "ha_post", lambda p, c, timeout=0: posted.append(p)), \
                mock.patch.object(S.urllib.request, "urlopen", urlopen):
            S._sensors.update(sig=None, tirados=set())
            self.assertEqual(S.publish_app_sensors(), 6)
            self.assertEqual(deleted, [("DELETE", S.SENSOR_PROMOTION)], "o que já estava desligado ao começar sai, uma vez")
            del deleted[:]
            # (o Thread trocado é o do módulo threading inteiro: a mudança direto, sem o servidor HTTP no meio)
            with mock.patch.object(S.threading, "Thread", lambda target, **k: mock.Mock(start=lambda: target(**k.get("kwargs", {})))):
                S.change_settings({"tipos": {"jogo": False}})
            self.assertEqual(deleted, [("DELETE", "sensor.odisseia_proximo_jogo")])
            self.assertNotIn("/states/sensor.odisseia_proximo_jogo", posted[6:])
            self.assertEqual(S.publish_app_sensors(force=True), 5)
            self.assertEqual(len(deleted), 1, "uma vez")
            with mock.patch.object(S.threading, "Thread", lambda target, **k: mock.Mock(start=lambda: target(**k.get("kwargs", {})))):
                S.change_settings({"historico": False})
                S.change_settings({"tipos": {"jogo": True}})
            self.assertEqual(deleted[1:], [("DELETE", S.SENSOR_COMPLETED)])
            self.assertIn("/states/sensor.odisseia_proximo_jogo", posted[-5:])

    def test_o_recursos_no_correria_json(self):
        file = os.path.join(S.SHARE_DIR, "correria.json")
        read = lambda: json.loads(Path(file).read_text(encoding="utf-8"))["recursos"]  # noqa: E731
        ask_for(self.base, "POST", "/api/ajustes", {"correria": True})
        self.assertEqual(read(), {"filmes": True, "series": True, "jogos": True, "livros": False, "historico": True, "ia": True, "novidades": False,
                                 "biblioteca": False, "precos": False})
        self.kinds(livro=True, filme=False)
        ask_for(self.base, "POST", "/api/ajustes", {"historico": False})
        ask_for(self.base, "POST", "/api/ajustes", {"ia": False})
        self.assertEqual(read(), {"filmes": False, "series": True, "jogos": True, "livros": True, "historico": False, "ia": False, "novidades": False,
                                 "biblioteca": False, "precos": False})
        with mock.patch.object(S, "free_refresh"):  # ligar o Grátis na Epic olha na hora
            ask_for(self.base, "POST", "/api/ajustes", {"loja_steam": True, "gratis": True})  # A Biblioteca e os Preços dos jogos
        self.assertEqual((read()["biblioteca"], read()["precos"]), (True, True))

    def test_a_chave_do_correria(self):
        js = support.fonte_da_tela()
        self.assertIn("Usar com o CorrerIA</b>", js)
        self.assertIn('aria-label="Usar com o CorrerIA"', js)
        self.assertNotIn("Usar pelo CorrerIA", js)


if __name__ == "__main__":
    unittest.main()
