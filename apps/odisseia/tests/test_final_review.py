"""A revisão final da primeira versão: o servidor. O banco que estraga volta sozinho à última versão boa e a tela diz; o toque duplo no episódio, o
Desfazer, duas pessoas na mesma ficha, o total de páginas da edição da casa, a fonte que não respondeu na busca, a capa que volta com a versão e
as frases do que não respondeu. Só dados inventados."""
import http.client
import io
import json
import os
import shutil
import threading
import time
import unittest
import urllib.error
from datetime import datetime
import unittest.mock as mock

from tests import support, test_server as TS  # o módulo: as classes dele aqui rodariam duas vezes
from tests.support import S

R = S.R


class Base(unittest.TestCase):
    get, post, key, add = TS.TestServer.get, TS.TestServer.post, TS.TestServer.key, TS.TestServer.add
    bad, break_text = TS.TestFullReview.bad, TS.TestFullReview.break_text

    def setUp(self):
        TS.TestServer.setUp(self)
        S.forget_return()
        S.COVER_TRIED.clear()

    def names(self):
        return [t["nome"] for t in self.get("/api/estado")[1]["titulos"]]

    def do_change(self, tid, **fields):
        return self.post("/api/titulo", {"acao": "mudar", "id": tid, "campos": fields})

    def version(self, *title_list):
        """Uma versão anterior com esses títulos, e a lista de agora com eles."""
        for kind, n in title_list:
            self.add(kind, n)
        time.sleep(1.1)  # o nome de uma versão vai até o segundo
        S.store_version("automatica")
        return S.versions()[0]


class DataThatCorrupts(Base):
    def test_volta_a_ultima_versao_boa_e_conta(self):
        self.key()
        v = self.version(("filme", 101))
        self.add("serie", 202)
        self.break_text('{"titulos": [{"id": "t0000000a", "nome": "Corta')
        e = self.get("/api/estado")[1]
        self.assertEqual(([t["nome"] for t in e["titulos"]], e["nao_abriu"], e["voltou"]), (["A Grande Viagem"], False, v["em"]))
        self.assertEqual(len(self.bad()), 1, "a cópia do que estragou fica ao lado")
        self.assertEqual(self.post("/api/ajustes", {"quem": False})[0], 200, "grava como sempre")
        self.assertEqual(self.names(), ["A Grande Viagem"])
        self.assertEqual(self.get("/api/estado")[1]["voltou"], v["em"], "o aviso fica até alguém tocar em Entendi, também depois de reiniciar")
        self.assertEqual(self.post("/api/dados/entendi")[0], 200)
        self.assertEqual(self.get("/api/estado")[1]["voltou"], "")
        self.assertEqual(self.post("/api/dados/entendi")[0], 200, "de novo, nada acontece")

    def test_the_open_screen_learns_it_from_the_revision(self):
        self.key()
        self.version(("filme", 101))
        self.add("serie", 202)
        before = [self.get("/api/rev")[1]["rev"] for _ in range(2)]
        self.break_text("{")
        self.assertNotEqual(self.get("/api/rev")[1]["rev"], before[1], "a tela pede a casa de novo, e o aviso aparece")
        self.assertTrue(self.get("/api/estado")[1]["voltou"])

    def test_pula_a_versao_que_tambem_estragou(self):
        self.key()
        good = self.version(("filme", 101))
        bad = self.version(("serie", 202))
        with open(os.path.join(S.VERSIONS, bad["nome"]), "w", encoding="utf-8") as f:
            f.write("")
        self.break_text("")
        self.assertEqual(self.names(), ["A Grande Viagem"])
        self.assertEqual(S.went_back_to(), good["em"])

    def test_sem_a_copia_nada_muda(self):
        self.key()
        self.version(("filme", 101))
        self.break_text("{")
        with mock.patch.object(S.shutil, "copy2", side_effect=OSError("cheio")):
            e = self.get("/api/estado")[1]
            self.assertEqual((e["titulos"], e["nao_abriu"], e["voltou"]), ([], True, ""))
            st, r = self.post("/api/ajustes", {"quem": False})
            self.assertEqual((st, r["erro"]), (400, S.DID_NOT_OPEN))
        with open(S.DATABASE.file, encoding="utf-8") as f:
            self.assertEqual(f.read(), "{", "o arquivo fica como estava")

    def test_sem_abrir_os_numeros_e_o_correria_dizem_o_porque(self):
        """Nenhuma versão boa: os Gráficos, o PDF e as ferramentas do CorrerIA dizem que os dados não abriram, e não os zeros de uma casa vazia; a
        ligação com o CorrerIA fica como estava, e o backup restaurado volta com ela."""
        self.key()
        self.add("filme", 101)
        self.assertEqual(self.post("/api/ajustes", {"correria": True})[0], 200)
        with open(S.CORRERIA.share_file, "rb") as f:
            connection = f.read()
        hdr = {"Authorization": "Bearer " + json.loads(connection)["chave"]}
        name = self.post("/api/dados/backup")[1]["nome"]
        shutil.rmtree(S.VERSIONS, ignore_errors=True)
        self.break_text("{")
        no = (503, {"erro": S.DID_NOT_OPEN})
        self.assertEqual(self.get("/api/graficos?periodo=ano"), no)
        self.assertEqual(self.get("/api/relatorio.pdf?periodo=ano"), no)
        self.assertTrue(S.correria_is_enabled(), "a chave do CorrerIA continua valendo")
        route = "/api/integracao/ferramentas"
        self.assertEqual(support.ask_for(self.base, "GET", route, hdr=hdr)[:2], no)
        self.assertEqual(support.ask_for(self.base, "POST", route, {"nome": "resumo", "argumentos": {}}, hdr=hdr)[:2], (400, {"erro": S.DID_NOT_OPEN}))
        S.publish_to_correria()  # o app reiniciou: o arquivo da ligação não sai nem muda
        with open(S.CORRERIA.share_file, "rb") as f:
            self.assertEqual(f.read(), connection)
        self.assertEqual(self.post("/api/dados/restaurar", {"origem": "backup", "nome": name})[0], 200)
        self.assertEqual((self.names(), S.read()["ajustes"]["correria"]), (["A Grande Viagem"], True))
        self.assertEqual(self.get("/api/graficos?periodo=ano")[0], 200)
        # o Começar do zero também sai dali com a ligação
        shutil.rmtree(S.VERSIONS, ignore_errors=True)
        self.break_text("{")
        self.assertEqual(self.post("/api/dados/zerar", {"confirmar": True})[0], 200)
        self.assertEqual((self.names(), S.read()["ajustes"]["correria"]), ([], True))

    def test_a_mesma_mudanca_vale_uma_vez_so(self):
        """A resposta se perdeu no caminho e a pessoa tocou de novo, ou duas pessoas tocaram no mesmo botão, cada uma no seu celular: nada entra,
        conta nem sai duas vezes."""
        self.key()
        for _ in range(2):
            self.assertEqual(self.post("/api/titulo", {"acao": "adicionar", "tipo": "filme", "tmdb": 101, "situacao": "quero"})[0], 200)
        self.assertEqual(self.names(), ["A Grande Viagem"])
        d = S.read()
        d["titulos"].append({"id": "t0000e002", "tipo": "serie", "nome": "Casa no Morro", "situacao": "quero", "temp": 1, "ep": 1, "quem": [],
                             "temporadas": [{"n": 1, "episodios": 6}], "ultimo": {"data": "2026-01-02", "temp": 1, "ep": 4, "nome": ""}})
        S.save_titles(d)
        times = [self.post("/api/titulo", {"acao": "proximo", "id": "t0000e002", "ep": [1, 2]})[1]["titulo"] for _ in range(2)]
        self.assertEqual([(t["temp"], t["ep"]) for t in times], [(1, 2)] * 2, "um episódio só")
        self.assertEqual(self.post("/api/categorias", {"acao": "nova", "tipo": "filme", "nome": "Favoritos"})[0], 200)
        self.assertEqual(self.post("/api/categorias", {"acao": "nova", "tipo": "filme", "nome": "favoritos"}), (400, {"erro": "Essa categoria já existe."}))
        self.assertEqual(len(S.read()["categorias"]["filme"]), 1)
        for _ in range(2):
            self.assertEqual(self.post("/api/memoria-ia", {"acao": "nova", "texto": "A Ana gosta de comédia"})[0], 200)
        sentences = [x for x in self.get("/api/memoria-ia")[1]["lista"] if x["texto"] == "A Ana gosta de comédia"]
        self.assertEqual(len(sentences), 1)
        self.post("/api/memoria-ia", {"acao": "apagar", "id": sentences[0]["id"]})
        has_left = self.post("/api/titulo", {"acao": "apagar_varios", "ids": ["t0000e002"]})[1]["apagados"]
        self.assertEqual(self.post("/api/titulo", {"acao": "apagar_varios", "ids": ["t0000e002"]})[1].get("apagados", []), [])
        for _ in range(2):  # o Desfazer
            self.post("/api/titulo", {"acao": "restaurar", "titulos": has_left})
        self.assertEqual(sorted(self.names()), ["A Grande Viagem", "Casa no Morro"])

    def test_o_cartao_que_nao_leu_nao_volta_nada(self):
        self.key()
        self.version(("filme", 101))
        self.add("serie", 202)
        with mock.patch.object(S.DATABASE, "read", side_effect=PermissionError("cartão")):
            self.assertIsInstance(S.read(), S._DidNotOpen)
            self.assertEqual(self.post("/api/dados/backup")[0], 400, "sem os dados, nenhum backup vazio tira um bom")
        self.assertEqual((len(self.names()), S.went_back_to()), (2, ""), "leu de novo: está tudo lá")

    def test_dois_pedidos_ao_mesmo_tempo(self):
        self.key()
        self.version(("filme", 101))
        self.break_text("{")
        has_left = []
        threads = [threading.Thread(target=lambda: has_left.append([t["nome"] for t in S.read()["titulos"]])) for _ in range(6)]
        [f.start() for f in threads]
        [f.join(20) for f in threads]
        self.assertEqual(has_left, [["A Grande Viagem"]] * 6)
        self.assertEqual(len(self.bad()), 1)

    def test_dados_trocados_tiram_o_aviso(self):
        self.key()
        v = self.version(("filme", 101))
        for route, body in (("restaurar", {"origem": "versao", "nome": v["nome"]}), ("zerar", {"confirmar": True})):
            with self.subTest(rota=route):
                self.break_text("{")
                self.assertTrue(self.get("/api/estado")[1]["voltou"])
                self.assertEqual(self.post("/api/dados/" + route, body)[0], 200)
                self.assertEqual(self.get("/api/estado")[1]["voltou"], "")

    def test_a_capa_volta_com_a_versao(self):
        self.key()
        t = self.add("filme", 101)
        file = S.cover_path(t["capa"])
        self.assertTrue(os.path.exists(file))
        v = self.version()
        self.assertEqual(self.post("/api/dados/zerar", {"confirmar": True})[0], 200)
        self.assertFalse(os.path.exists(file))
        self.assertEqual(self.post("/api/dados/restaurar", {"origem": "versao", "nome": v["nome"]})[0], 200)
        self.assertTrue(os.path.exists(file), "a capa guardada por um dia volta junto")
        # sem ela na pasta nem guardada: o laço busca já
        os.remove(file)
        S.COVERS_NOW["ate"] = 0
        S.WAKES.clear()
        self.assertTrue(S.needs_refresh(S.read()["titulos"][0], datetime.now()))
        self.assertEqual(self.post("/api/dados/restaurar", {"origem": "versao", "nome": v["nome"]})[0], 200)
        self.assertTrue(S.WAKES.is_set() and S.COVERS_NOW["ate"] > time.time())
        S.wait(30)  # acordado: não espera os 30 segundos
        self.assertFalse(S.WAKES.is_set())
        S.refresh_titles(t["id"])
        self.assertTrue(os.path.exists(file), "o laço baixou de novo")

    def test_a_capa_que_a_fonte_nao_tem_mais(self):
        self.key()
        t = self.add("filme", 101)
        os.remove(S.cover_path(t["capa"]))
        with mock.patch.object(S, "download_cover", return_value=None):
            for occasion in (1, 2):
                S.refresh_titles(t["id"])
                self.assertTrue(S.read()["titulos"][0]["capa"], f"{occasion} de 3")
            S.refresh_titles(t["id"])
        self.assertEqual(S.read()["titulos"][0]["capa"], "", "três vezes sem conseguir: o ícone do tipo")


class InRecord(Base):
    def test_o_toque_duplo_no_episodio_anda_um_so(self):
        self.key()
        t = self.add("serie", 202)
        one = {"acao": "proximo", "id": t["id"], "ep": [1, 1]}
        st, r = self.post("/api/titulo", one)
        self.assertEqual((st, r["titulo"]["temp"], r["titulo"]["ep"], r["antes"]["ep"]), (200, 1, 1, 0))
        st, r = self.post("/api/titulo", one)
        self.assertEqual((st, r["titulo"]["ep"], r["antes"]), (200, 1, None), "o segundo toque não anda mais um")
        self.assertEqual(self.post("/api/titulo", {"acao": "proximo", "id": t["id"]})[1]["titulo"]["ep"], 2, "sem dizer qual (o CorrerIA), anda")

    def test_desfazer(self):
        self.key()
        t = self.add("serie", 202)
        before = self.post("/api/titulo", {"acao": "proximo", "id": t["id"]})[1]["antes"]
        today = S.now_iso()[:10]
        self.assertEqual(S.progress_read()["dias"][today]["ep"][t["id"]], 1)
        st, r = self.post("/api/titulo", {"acao": "desfazer", "id": t["id"], "antes": before})
        self.assertEqual((st, r["titulo"]["temp"], r["titulo"]["ep"], r["antes"]), (200, 0, 0, None))
        self.assertNotIn(t["id"], (S.progress_read()["dias"].get(today) or {}).get("ep") or {}, "o gráfico dos episódios também volta")
        r = self.do_change(t["id"], situacao="visto")[1]
        self.assertEqual((r["titulo"]["situacao"], r["antes"]["situacao"]), ("visto", "quero"))
        r = self.post("/api/titulo", {"acao": "desfazer", "id": t["id"], "antes": r["antes"]})[1]
        self.assertEqual((r["titulo"]["situacao"], r["titulo"]["visto_em"], r["titulo"]["ep"]), ("quero", None, 0))
        self.assertIsNone(self.do_change(t["id"], quem=[])[1]["antes"], "o que não mexe em onde a casa está não tem o que desfazer")
        for bad in (None, "x"):
            st, r = self.post("/api/titulo", {"acao": "desfazer", "id": t["id"], "antes": bad})
            self.assertEqual((st, r["erro"]), (400, "Mande o que desfazer."))
        with mock.patch.object(S, "progress_read", side_effect=OSError("cartão")):
            S.progress_undo({"id": "t1", "tipo": "serie"}, {"id": "t1", "tipo": "serie", "temp": 1, "ep": 1})  # o log do andamento nunca segura a lista

    def test_duas_pessoas_marcam_quem_ve(self):
        self.key()
        t = self.add("filme", 101)
        self.assertEqual(t["quem"], ["person.ana"])
        self.do_change(t["id"], quem_poe=["person.beto"], quem_tira=[])
        r = self.do_change(t["id"], quem_poe=[], quem_tira=["person.ana"])[1]
        self.assertEqual(r["titulo"]["quem"], ["person.beto"], "cada aparelho manda só o que mudou")
        r = self.do_change(t["id"], quem_poe=["person.beto"], quem_tira="x")[1]
        self.assertEqual(r["titulo"]["quem"], ["person.beto"], "marcado duas vezes, uma só")

    def test_duas_pessoas_na_mesma_nota(self):
        self.key()
        t = self.add("filme", 101)
        self.do_change(t["id"], notas="A Ana gostou.", notas_antes="")
        note = self.do_change(t["id"], notas="O Beto dormiu.", notas_antes="")[1]["titulo"]["notas"]
        self.assertEqual(note, "A Ana gostou.\n\nO Beto dormiu.", "ficam os dois textos")
        self.assertEqual(self.do_change(t["id"], notas="A Ana gostou.", notas_antes="")[1]["titulo"]["notas"], note, "o que já está lá não se repete")
        self.assertEqual(self.do_change(t["id"], notas="", notas_antes="outra")[1]["titulo"]["notas"], note, "apagar o que mudou no meio não apaga o da outra")
        self.assertEqual(self.do_change(t["id"], notas="", notas_antes=note)[1]["titulo"]["notas"], "")
        st, r = self.do_change(t["id"], notas="a" * 4001)
        self.assertEqual((st, r["erro"]), (400, "As notas vão até 4000 letras, e o texto tem 4001. Encurte um pouco."))
        self.assertEqual(S.read()["titulos"][0]["notas"], "", "nada cortado calado")

    def test_o_total_de_paginas_da_casa(self):
        S.change_settings({"tipos": {"livro": True}})
        st, r = self.post("/api/titulo", {"acao": "adicionar", "tipo": "livro", "ol": 901, "situacao": "quero"})
        self.assertEqual(st, 200, r)
        t = r["titulo"]
        st, r = self.do_change(t["id"], paginas=512, pagina=500)
        self.assertEqual((st, r["titulo"]["paginas"], r["titulo"]["pagina"]), (200, 512, 500), "a edição da casa tem mais páginas")
        self.assertTrue(S.refresh_titles(t["id"]))
        self.assertEqual(S.read()["titulos"][0]["paginas"], 512, "o Atualizar não troca pelo da fonte")
        self.assertIn("páginas. Se a sua edição tem mais, mude o total.", self.do_change(t["id"], pagina=900)[1]["erro"])
        self.assertEqual(self.do_change(t["id"], paginas=100)[1]["erro"], "A página marcada é a 500: o total não pode ser menor.")
        for bad in (0, "100", True, 30000):
            self.assertEqual(self.do_change(t["id"], paginas=bad)[1]["erro"], "O total de páginas é um número.")
        self.key()
        self.assertEqual(self.do_change(self.add("filme", 101)["id"], paginas=10)[1]["erro"], "Página só num livro.")


class UnresponsiveSources(Base):
    def test_a_busca_e_as_listas_dizem_o_que_faltou(self):
        self.key()
        S.store_igdb(support.IGDB_ID, support.IGDB_SECRET)
        for route in ("/api/busca?q=torre", "/api/lista?nome=alta", "/api/lista?nome=colecoes"):
            with self.subTest(rota=route):
                S.DETAILS.clear()
                self.assertEqual(self.get(route)[1]["falhas"], [])
                S.DETAILS.clear()
                with mock.patch.object(S, "igdb_client", side_effect=S.G.IgdbError(S.G.PIE)):
                    st, r = self.get(route)
                self.assertEqual(st, 200)
                self.assertEqual(r["falhas"], ["O IGDB não respondeu direito. Tente de novo daqui a pouco. Faltam os jogos."])

    def test_a_resposta_pela_metade(self):
        class HalfHour(io.BytesIO):
            status = 200

            def read(self, *a):
                raise http.client.IncompleteRead(b"{")

        cli = S.T.TMDB(support.KEY)
        # pela metade, uma página no lugar do JSON, uma lista, nada e a de outro título: nenhuma apaga o que o título já tinha
        for response in (HalfHour(), io.BytesIO(b"<html>"), io.BytesIO(b"[1]"), io.BytesIO(b""), io.BytesIO(b'{"id": 7}')):
            with mock.patch.object(S.T.urllib.request, "urlopen", return_value=response):
                with self.assertRaises(S.T.TmdbError) as e:
                    cli.details("filme", 101)
                self.assertEqual(str(e.exception), S.T.PIE)

    def test_o_home_assistant_que_nao_responde(self):
        error = urllib.error.HTTPError("http://x", 500, "x", {}, io.BytesIO(b"Internal server error"))
        with mock.patch.object(S, "TOKEN", "x"):
            for failure, detail in ((error, "respondeu 500: Internal server error"), (OSError("timed out"), "timed out")):
                with mock.patch.object(S.urllib.request, "urlopen", side_effect=failure):
                    with self.assertRaises(S.HAError) as e:
                        S.ha_post("/services/x", {})
                self.assertEqual(str(e.exception), "O Home Assistant não respondeu. Espere um pouco e tente de novo.")
                self.assertIn(detail, e.exception.detail)
            times = []
            with mock.patch.object(S, "ha_get", side_effect=lambda *a: times.append(a) or (_ for _ in ()).throw(OSError("fora"))):
                S._people.update(v=None, t=0, falhou=0)
                self.assertEqual((S.people_list(), S.people_list()), ([], []))
            self.assertEqual(times, [("/states", S.PEOPLE_WAIT)], "acabou de falhar: a tela abre sem esperar de novo")
        S._people.update(v=None, t=0, falhou=0)


class Cards(Base):
    def test_a_ordem_do_agora(self):
        a = self.post("/api/ajustes", {"agora_ordem": ["querover", "vendo"], "agora_ocultos": ["gratis"]})[1]["ajustes"]
        self.assertEqual((a["agora_ordem"], a["agora_ocultos"]), (["querover", "vendo"], ["gratis"]))
        self.assertEqual(self.get("/api/estado")[1]["ajustes"]["agora_ocultos"], ["gratis"])
        self.assertEqual(self.post("/api/ajustes", {"agora_ordem": ["vendo", 3]})[0], 400)

    def test_a_cor_de_cada_pessoa_nos_graficos(self):
        ps = [{"id": "person.ana", "nome": "Ana", "cor": "verde"}, {"id": "person.beto", "nome": "Beto"}, {"id": "person.carla", "nome": "Carla", "cor": "nada"}]
        c = S.report.people_colors(ps)
        self.assertEqual(c["person.ana"], "verde", "a da CronologIA")
        self.assertEqual(len(set(c.values())), 3, "cada um com a sua")


if __name__ == "__main__":
    unittest.main()
