"""A lista no dia a dia: a capa que some e a que volta, o lixo de um dia, a busca com um tipo desligado, a conta do IGDB pela metade, o episódio desfeito e a cópia que vai embora e
volta. O servidor é o de verdade, sem nenhum pedido para fora; títulos e pessoas inventados; o agora é 24/11/2026."""
import io
import json
import os
import time
import unittest
import zipfile
from unittest import mock

from tests import support
from tests.support import S
from ai import ai_odisseia as IA
from data import backup, progress, store
from services import covers, news, options, search, title_rules as R, titles, watched

ONE, TWO = "t00000001", "t00000002"
JPG, PNG = support.COVERS["/viagem.jpg"], b"\x89PNG\r\n\x1a\n" + b"0" * 40


def title(i, kind, name, **x):
    return dict({"id": f"t{i:08x}", "tipo": kind, "nome": name, "situacao": "quero", "criado": support.TODAY, "atualizado": support.TODAY}, **x)


class Base(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)
        os.makedirs(titles.settings.COVERS, exist_ok=True)
        for name in os.listdir(titles.settings.COVERS):
            if name.startswith("t"):
                os.remove(covers.cover_path(name))

    def house(self, *ts, **settings):
        d = R.clear_data({"titulos": list(ts), "ajustes": dict({"tipos": {"livro": True}, "quem": True}, **settings)})
        store.save_titles(d)
        return store.read()

    def cover(self, name, datum=JPG):
        with open(covers.cover_path(name), "wb") as f:
            f.write(datum)
        return covers.cover_path(name)


class Covers(Base):
    def test_quando_a_capa_e_baixada_de_novo(self):
        file, other = ONE + ".jpg", "/outra.jpg"
        for had, stored, now, times in ((True, file, "/a.jpg", 0), (True, file, other, 1), (False, file, "/a.jpg", 1), (True, "", "/a.jpg", 1), (True, file, "", 0)):
            with self.subTest(had=had, stored=stored, now=now):
                self.house(title(1, "filme", "Rio Lua", tmdb=7, capa=stored, capa_tmdb="/a.jpg"))
                path = self.cover(file)
                if not had:
                    os.remove(path)
                titles.COVER_TRIED[ONE] = 2
                with mock.patch.object(search, "source_details", lambda *a, now=now: {"nome": "Rio Lua", "capa": now}), mock.patch.object(covers, "download_cover", return_value=JPG) as download:
                    t = titles.refresh_titles(ONE)
                self.assertEqual((download.call_count, t["capa"]), (times, file))
                if times:
                    self.assertNotIn(ONE, titles.COVER_TRIED, "deu certo: as tentativas de antes não contam")

    def test_a_capa_de_dois_titulos_fica_quando_um_sai(self):
        a, b = title(1, "filme", "Um", capa=ONE + ".jpg"), title(2, "filme", "Dois", capa=ONE + ".jpg")
        path = self.cover(ONE + ".jpg")
        titles.covers_to_trash([a], {"titulos": [b]})
        self.assertTrue(os.path.exists(path))
        titles.covers_to_trash([b], {"titulos": []})
        self.assertFalse(os.path.exists(path))

    def test_o_lixo_das_capas_fica_um_dia(self):
        self.house(title(1, "filme", "Um"), title(2, "filme", "Dois"))
        os.makedirs(titles._garbage(), exist_ok=True)
        for name, hours in (("t000000aa.jpg", 1), ("t000000bb.jpg", 49)):
            path = os.path.join(titles._garbage(), name)
            with open(path, "wb") as f:
                f.write(JPG)
            os.utime(path, (time.time() - hours * 3600,) * 2)
        titles.delete_many({"ids": [ONE]})
        self.assertEqual(sorted(n for n in os.listdir(titles._garbage()) if n in ("t000000aa.jpg", "t000000bb.jpg")), ["t000000aa.jpg"], "a de uma hora ainda volta no Desfazer")

    def test_so_um_nome_de_capa_e_apagado(self):
        path = os.path.join(titles.settings.DATA_DIR, "importante.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write("{}")
        for name in ("../importante.json", "", None):
            covers.delete_cover(name)
        self.assertTrue(os.path.exists(path))

    def test_de_quanto_em_quanto_tempo_o_laco_anda(self):
        self.house(title(1, "filme", "Rio Lua", tmdb=7, capa=ONE + ".jpg"))

        class End(Exception):
            pass

        def pause():
            with mock.patch.object(titles.time, "sleep"), mock.patch.object(titles, "one_lap"), mock.patch.object(titles, "wait", side_effect=End) as wait, self.assertRaises(End):
                titles.loop()
            return wait.call_args[0][0]
        titles.COVERS_NOW["ate"] = 0.0
        self.assertEqual(pause(), 1800, "de meia em meia hora")
        titles.fetch_covers()
        self.assertEqual(pause(), 60, "depois de restaurar, com capa faltando, de minuto em minuto")
        self.cover(ONE + ".jpg")
        self.assertEqual(pause(), 1800)
        titles.COVERS_NOW["ate"] = 0.0

    def test_as_capas_so_do_que_entrou(self):
        self.house(title(1, "filme", "Um", tmdb=1, capa=ONE + ".jpg", capa_tmdb="/um.jpg"), title(2, "filme", "Dois", tmdb=2, capa=TWO + ".jpg", capa_tmdb="/dois.jpg"), title(3, "jogo", "Três", igdb=3, capa="t00000003.jpg"))
        self.cover(TWO + ".jpg")
        with mock.patch.object(covers, "download_cover", return_value=JPG) as download:
            watched.bring_covers([ONE, TWO])
        self.assertEqual([c[0] for c in download.call_args_list], [("filme", "/um.jpg")])


class Imported(Base):
    def test_o_erro_que_ninguem_espera_vai_ao_registro(self):
        for error, said, logged in ((TypeError("torto"), "Não consegui guardar. Tente de novo.", 1), (ValueError("Nada para importar."), "Nada para importar.", 0)):
            p = mock.Mock(before="pronto", written=0, prepare=mock.Mock(side_effect=error))
            with mock.patch.object(watched.settings, "log") as log:
                watched.write_search(p, [({}, {})])
            self.assertEqual((p.error, p.state, log.call_count), (said, "pronto", logged))


class Written(Base):
    def test_o_escrito_a_mao_e_de_quem_escreve(self):
        self.house()
        self.assertEqual(titles.write_out({"tipo": "filme", "nome": "Um"}, "person.ana")["titulo"]["quem"], ["person.ana"])
        self.assertEqual(titles.write_out({"tipo": "filme", "nome": "Dois"}, "")["titulo"]["quem"], [], "quem não está na casa")
        self.house(quem=False)
        self.assertEqual(titles.write_out({"tipo": "filme", "nome": "Um"}, "person.ana")["titulo"]["quem"], [], "com o Marcar quem vê desligado, de ninguém")


class Searched(Base):
    def test_so_os_tipos_ligados(self):
        rows = [{"tipo": k} for k in ("filme", "serie", "jogo", "livro", "colecao", "colecao_jogos")]
        for on, left in ((("filme",), ["filme", "colecao"]), (("serie",), ["serie"]), (("jogo",), ["jogo", "colecao_jogos"]), (("livro", "serie"), ["serie", "livro"])):
            self.house(tipos={k: k in on for k in R.KINDS})
            self.assertEqual([r["tipo"] for r in search.enabled_only(rows)], left)
            self.assertEqual(search.search_type(""), on[0] if len(on) == 1 else "", on)

    def test_com_os_livros_ligados_o_filme_tambem_e_procurado(self):
        self.house()
        with mock.patch.object(search, "sources", lambda kind, books=True: (True, True, True)), mock.patch.object(search, "do_merge", side_effect=lambda calls: ([], False, [c[0] for c in calls])):
            self.assertEqual([len(search.search_screen(q, "")["falhas"]) for q in ("Farol", "9786500000016")], [3, 1], "só o número do código de barras é de livro")

    def test_a_ultima_pagina_das_colecoes(self):
        with mock.patch.object(search.catalogs, "igdb_did", lambda *a: ([{"colecao": {"id": 1, "nome": "Saga"}}], True)):
            self.assertEqual([search.list_game_collections(p)[1] for p in (1, 4, 5)], [True, True, False])

    def test_o_que_sai_hoje_ja_saiu(self):
        self.house()
        col = {"nome": "Saga", "itens": [{"tmdb": n, "data": day} for n, day in ((1, "2026-11-24"), (2, "2026-11-25"), (3, ""))]}
        with mock.patch.object(search, "collection_of", lambda *a: json.loads(json.dumps(col))), mock.patch.object(search, "details", lambda kind, n: {"tipo": "filme", "tmdb": n, "nome": f"Parte {n}"}):
            self.assertEqual([i["saiu"] for i in search.collection(9)["itens"]], [True, False, False])
            r = search.add_collection({"colecao": 9, "situacao": "visto"})
        self.assertEqual((r["novos"], r["fora"], [t["nome"] for t in store.read()["titulos"]]), (1, 2, ["Parte 1"]), "só o que já dá para ter visto")


class Options(Base):
    def test_a_conta_do_igdb_pela_metade(self):
        S.store_igdb(support.IGDB_ID, support.IGDB_SECRET)
        with mock.patch.object(options.G, "IGDB", side_effect=AssertionError("foi à Twitch")):
            for cid, secret in ((support.IGDB_ID, ""), ("", support.IGDB_SECRET), (support.IGDB_ID, "curto!"), ("curto!", support.IGDB_SECRET)):
                self.assertRaisesRegex(ValueError, "Copie o Client ID e o Client Secret", options.save_igdb, {"cliente": cid, "segredo": secret})
        self.assertEqual(S.igdb_account(), (support.IGDB_ID, support.IGDB_SECRET), "a de antes fica")

    def test_ligar_os_jogos_gratis_ja_olha(self):
        for body, times in (({"free_games": True}, 1), ({"free_stores": ["steam"]}, 1), ({"free_games": False}, 0)):
            with mock.patch.object(options.free_games, "refresh") as look, mock.patch.object(options.threading, "Thread", lambda target, daemon=True, **k: mock.Mock(start=target)):
                options.change_settings(body)
            self.assertEqual(look.call_count, times, body)

    def test_a_ordem_que_nao_e_uma_lista(self):
        for v in (5, "fila", None, [1]):
            self.assertRaisesRegex(ValueError, "Essa ordem dos cartões não vale", options.change_settings, {"graficos_ordem": v})


class Walked(Base):
    """O que andou em cada dia."""

    def day(self, **kinds):
        store.DATABASE.write("andamento", {"versao": 1, "dias": {"2026-11-24": kinds}})

    def test_desfazer_tira_so_o_que_foi_desfeito(self):
        series = lambda ep: title(1, "serie", "Rio Lua", temporadas=[{"n": 1, "episodios": 9}], temp=1, ep=ep, quem=[])  # noqa: E731
        for had, left in ((3, 2), (2, 1), (1, None)):
            self.day(ep={ONE: had, TWO: 5})
            progress.progress_undo(series(4), series(5))
            self.assertEqual(progress.progress_read()["dias"]["2026-11-24"]["ep"], {TWO: 5, **({ONE: left} if left else {})})

    def test_a_importacao_soma_e_o_desfazer_tira(self):
        self.day(ep={ONE: 1})
        progress.progress_add({"2026-11-24": {ONE: 3, TWO: 2}}, 1)
        self.assertEqual(progress.progress_read()["dias"]["2026-11-24"]["ep"], {ONE: 4, TWO: 2})
        progress.progress_add({"2026-11-24": {ONE: 3, TWO: 2}}, -1)
        self.assertEqual(progress.progress_read()["dias"]["2026-11-24"]["ep"], {ONE: 1})

    def test_a_copia_que_nao_diz_ate_quando(self):
        days = {"2026-10-01": {"ep": {ONE: 2}}, "2026-10-05": {"ep": {ONE: 1}}}
        for more, until in (({}, "2026-10-05"), ({"ate": "sem dia"}, "2026-10-05"), ({"ate": 7}, "2026-10-05"), ({"ate": "2026-10-03"}, "2026-10-03")):
            copy = progress.progress_of_copy(dict(more, dias=days))
            self.assertEqual((copy["ate"], sorted(copy["dias"])), (until, [d for d in days if d <= until]))


class Kept(Base):
    def test_exportar_sem_a_capa_na_pasta(self):
        self.house(title(1, "filme", "Um", capa=ONE + ".jpg"), title(2, "filme", "Dois", capa=TWO + ".jpg"), title(3, "filme", "Três"))
        self.cover(TWO + ".jpg")
        with zipfile.ZipFile(io.BytesIO(backup.build_zip())) as z:
            self.assertEqual([n for n in z.namelist() if n.startswith("capas")], [f"capas/{TWO}.jpg"])

    def test_restaurar_so_um_da_lista(self):
        for origin, name in (("backup", "../dados.json"), ("versao", "../../dados.json"), ("outra", "odisseia-20261124.zip"), ("outra", "odisseia-20261124-101010-antes.json")):
            self.assertRaisesRegex(ValueError, "Escolha um backup ou uma versão da lista", backup.restore, origin, name)
        for origin, name in (("backup", "odisseia-20261124.zip"), ("versao", "odisseia-20261124-101010-antes.json")):
            self.assertRaisesRegex(ValueError, "não existe mais", backup.restore, origin, name)

    def test_abrir_o_banco_bom_nao_refaz_nada(self):
        self.house(title(1, "filme", "Um"))
        for bad, times in (("", 0), ("um índice", 1)):
            with mock.patch.object(store.DATABASE, "check", lambda bad=bad: bad), mock.patch.object(store.DATABASE, "restock") as again, mock.patch.object(store, "_store_bad", return_value=True) as copy:
                store.open_database()
            self.assertEqual((again.call_count, copy.call_count), (times, times), bad)


class News(Base):
    def setUp(self):
        super().setUp()
        self.house(title(1, "jogo", "Torre", igdb=1), title(2, "jogo", "Ilha", igdb=2), novidades=True, nov_aviso=True, nov_para=["person.ana"])

    def test_sem_a_ia_as_outras_esperam(self):
        off, other = IA.AiError("A IA está desligada"), IA.AiError("torta")
        off.status = 409
        for error, times in ((off, 1), (other, 2)):
            with mock.patch.object(news, "news_fetch", side_effect=error) as fetch:
                news.news_check(all_items=True)
            self.assertEqual(fetch.call_count, times)

    def test_o_aviso_so_do_que_apareceu_agora(self):
        old, new = {"titulo": "Velha", "nova": True, "desde": "2026-11-01T10:00:00", "tipo": "outro"}, {"titulo": "De agora", "nova": True, "desde": support.TODAY, "tipo": "outro"}
        read = {"titulo": "Lida", "desde": support.TODAY, "tipo": "outro"}
        with mock.patch.object(news, "news_fetch", side_effect=[{"at": support.TODAY, "novidades": [old, new, read]}, {"at": support.TODAY, "novidades": [old]}]), mock.patch.object(news, "news_notify") as notify:
            news.news_check(auto=True, all_items=True)
        self.assertEqual([(name, [n["titulo"] for n in found]) for name, found in notify.call_args[0][0]], [("Torre", ["De agora"])])


if __name__ == "__main__":
    unittest.main()
