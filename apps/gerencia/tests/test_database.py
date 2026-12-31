"""Os dados no SQLite. O database.py tem os testes dele (test_database_module.py); aqui, o que é do GerencIA: a primeira abertura de uma casa da 1.227.0,
as visões, os dados que estragam, a volta de uma versão antiga e o Baixar banco de dados. Tudo inventado."""
import json
import os
import shutil
import time
import unittest
import unittest.mock as mock

from tests.base import Server, bank_of, home_already_using, empty_out, import_server

S = import_server()
from shared import safe_files  # noqa: E402
HOME = {
    "schema": 1, "rev": 41, "exemplo": False,
    "bancos": [{"id": "b-azul", "nome": "Banco Azul", "contas": [{"id": "k-ana", "pessoa": "Ana", "cartao": True, "limite": 5000, "fechamento": 3, "vencimento": 10},
                                                                {"id": "k-casa", "cartao": False}]}],
    "categorias": [{"id": "c-mercado", "nome": "Mercado", "tipo": "despesa", "cor": "#62B5FF", "limite": 900}],
    "lancamentos": [{"id": "l1", "tipo": "despesa", "descricao": "Feira de domingo", "valor": 45.9, "data": "2026-12-20", "categoria": "c-mercado", "conta": "k-ana",
                     "cartao": True, "pago": False},
                    {"id": "l2", "tipo": "receita", "descricao": "Salário", "valor": 5000, "data": "2026-12-05", "recorrencia": "r1", "competencia": "2026-12",
                     "conta": "k-casa", "pago": True, "pago_em": "2026-12-05"}],
    "recorrencias": [{"id": "r1", "tipo": "receita", "descricao": "Salário da Ana", "valor": 5000, "dia": 5, "inicio": "2026-01"}],
    "investimentos": [{"id": "i1", "nome": "CDB Azul", "banco": "b-azul", "tipo": "cdb", "indexador": "cdi_pct", "taxa": 100, "valor": 1000, "data_valor": "2026-11-01"}],
    "historico": [{"d": "2026-12-19", "total": 1000, "meu": 1000, "terceiros": 0}, {"d": "2026-12-20", "total": 1001.5, "meu": 1001.5, "terceiros": 0}],
    "horas": [{"id": "h1", "data": "2026-12-18", "horas": 8, "ini": "08:00", "fim": "17:00", "pausa": 60}],
    "beneficios": [{"id": "bn1", "nome": "Sala VIP", "tipo": "contagem", "total": 6, "renova": "ano"}],
    "metas": [], "cofrinhos": [{"id": "cf1", "nome": "Beto", "mov": [{"id": "m1", "data": "2026-12-01", "nome": "Mesada", "valor": 20}]}],
    "financiamentos": [{"id": "f1", "nome": "Carro", "tipo": "carro", "valor": 30000, "juros": 1.2, "juros_em": "mes", "vezes": 36, "primeira": "2026-02-10"}],
    "indices": {"cdi": 12.5}, "ajustes": {"integracao": False},
}
OTHERS = {
    "chat.json": {"mensagens": [{"id": "m1", "papel": "eu", "texto": "Quanto gastei?"}]},
    "emails.json": {"itens": [{"id": "0123456789ab", "estado": "conferir", "de": "banco"}], "vistos": ["a"]},
    "beneficios_achados.json": {"conta:k-ana": {"nome": "Seguro"}},
    "cartoes_uso.json": {"meses": {"2026-12": {"k-ana": {"pct": 1, "pico": 2, "usado": 45.9, "limite": 5000}}}},
    "uso_ia.json": {"days": {"2026-12-20": {"calls": 3, "tokens": 1200, "custo_usd": 0.02}}, "recent": [{"kind": "ler"}]},
    "senhas_pdf.json": {"senhas": [{"senha": "segredo-inventado"}]},
}


def writes_text(folder, name, d):
    with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
        f.write(d if isinstance(d, str) else json.dumps(d))


class Home(unittest.TestCase):
    def setUp(self):
        self.addCleanup(home_already_using, S.DATA_DIR)
        self.addCleanup(S._BAD_FILE.update, erro=None, copia=None, procurado=None)  # o banco estragado daqui não fica para o arquivo de testes seguinte
        self.clear()
        S._BAD_FILE.update(erro=None, copia=None, procurado=None)
        S.forget_return()

    def clear(self):
        empty_out(S.DATA_DIR)
        for name in ("antes-do-sqlite", "versoes"):
            shutil.rmtree(os.path.join(S.DATA_DIR, name), ignore_errors=True)
        for name in os.listdir(S.DATA_DIR):
            if ".ruim-" in name or name in OTHERS:
                os.remove(os.path.join(S.DATA_DIR, name))

    def old(self, **do_change):
        """O /data de uma casa da 1.227.0."""
        writes_text(S.DATA_DIR, "gerencia.json", dict(HOME, **do_change))
        for name, d in OTHERS.items():
            writes_text(S.DATA_DIR, name, d)
        S.open_database()

    def bad(self):
        return [n for n in os.listdir(S.DATA_DIR) if n.startswith("gerencia.db.ruim-")]

    def test_the_revision_reads_the_home_only_when_the_file_changed(self):
        self.old()
        with mock.patch.object(S.house, "normalize", side_effect=S.house.normalize) as reads:
            self.assertEqual([S.revision() for _ in range(3)], [41] * 3)
            self.assertLessEqual(reads.call_count, 1, "o arquivo é o mesmo")
            d = S.load()
            d["rev"] += 1
            S.save(d)
            self.assertEqual(S.revision(), 42, "gravou: lê de novo, também com a mesma data e o mesmo tamanho")
            before = reads.call_count
            self.assertEqual((S.revision(), reads.call_count), (42, before))
            S.DATABASE.write("dados", dict(S.load(), rev=50))
            self.assertEqual(S.revision(), 50, "mudou por fora")

    def test_the_revision_tells_about_the_file_that_did_not_open(self):
        self.old()
        self.assertEqual((S.revision(), S.notice_data()), (41, {}))
        shutil.rmtree(os.path.join(S.DATA_DIR, "versoes"), ignore_errors=True)
        safe_files.delete(S.DATABASE.backup)
        writes_text(S.DATA_DIR, "gerencia.db", "isto não é um banco" * 200)
        for _ in range(2):
            self.assertEqual((S.revision(), S.notice_data()), (0, {"nao_abriu": True}))
        self.assertEqual(len(self.bad()), 1)

    def test_a_primeira_abertura(self):
        self.old()
        d = S.load()
        self.assertEqual((d["rev"], [x["descricao"] for x in d["lancamentos"]], S.notice_data()), (41, ["Feira de domingo", "Salário"], {}))
        for k in S.ALL_LISTS:
            self.assertEqual(S.DATABASE.read("dados")[k], HOME[k], k)
        self.assertEqual((S.CHAT.read()[0]["texto"], S.read_emails()["vistos"], S.read_finds(), S.read_usage()["meses"]["2026-12"]["k-ana"]["usado"]),
                         ("Quanto gastei?", ["a"], {"conta:k-ana": {"nome": "Seguro"}}, 45.9))
        self.assertEqual(sorted(os.listdir(os.path.join(S.DATA_DIR, "antes-do-sqlite"))),
                         ["beneficios_achados.json", "cartoes_uso.json", "chat.json", "emails.json", "gerencia.json", "uso_ia.json"])
        self.assertTrue(os.path.exists(S.PASSWORDS_PATH), "as senhas dos PDFs ficam onde estavam")
        self.assertNotIn(b"segredo-inventado", S.DATABASE.download())

    def test_as_visoes(self):
        self.old()
        with S.DATABASE._open() as c:
            everything = {v: c.execute(f"SELECT * FROM {v}").fetchall() for v in S.VIEW_MODES}
        self.assertEqual(everything["v_lancamentos"], [
            ("l1", "2026-12-20", "despesa", "Feira de domingo", 45.9, "Mercado", "Banco Azul · Ana", 1, 0, None, None, None, None, None, None),
            ("l2", "2026-12-05", "receita", "Salário", 5000, None, "Banco Azul", None, 1, "2026-12-05", "2026-12", "Salário da Ana", None, None, None)])
        self.assertEqual(everything["v_contas"], [("k-ana", "Banco Azul", "Ana", 1, 5000, 3, 10), ("k-casa", "Banco Azul", None, 0, None, None, None)])
        self.assertEqual((everything["v_investimentos"][0][:4], everything["v_patrimonio"][1], everything["v_cofrinhos"], everything["v_uso_ia"][0][:3]),
                         (("i1", "CDB Azul", "cdb", "Banco Azul"), ("2026-12-20", 1001.5, 1001.5, 0), [("Beto", "2026-12-01", "Mesada", 20)], ("2026-12-20", 3, 1200)))
        self.assertEqual({v for v, rows in everything.items() if not rows}, set(), "nenhuma visão vazia")

    def test_gravar_mexe_so_no_que_mudou(self):
        self.old()
        d = S.load()
        S.save(d, version=False)
        d["lancamentos"][0]["valor"] = 50
        with mock.patch.object(S.DATABASE, "_by", side_effect=S.DATABASE._by) as by:
            S.save(d, version=False)
        self.assertEqual(by.call_count, 1)
        self.assertEqual(S.load()["lancamentos"][0]["valor"], 50)

    def test_nao_passou_e_a_tela_avisa(self):
        with mock.patch.object(S.DATABASE, "_check_same", side_effect=ValueError("diferente")):
            self.old()
        self.assertEqual((S.notice_data(), S.load()["rev"]), ({"sem_banco": True}, 41))
        S.save(S.load(), version=False)
        safe_files.write(S.CAME_BACK_PATH, '{"em": "2026-12-20T10:00:00"}')
        self.assertEqual(S.notice_data(), {"sem_banco": True, "voltou": "2026-12-20T10:00:00"})
        self.assertTrue(os.path.exists(os.path.join(S.DATA_DIR, "gerencia.json")))

    def test_o_banco_estraga_e_so_ha_a_copia_do_dia(self):
        self.old()
        S.daily_backup()
        safe_files.write(S.DATABASE.file, "o cartão com defeito")
        d = S.load()
        self.assertEqual((len(d["lancamentos"]), S.CHAT.read()[0]["texto"], len(self.bad())), (2, "Quanto gastei?", 1))
        self.assertGreater(d["rev"], 10 ** 9)
        self.assertTrue(S.notice_data()["voltou"])

    def test_a_copia_do_dia_que_nao_serve(self):
        self.old()
        S.daily_backup()
        safe_files.write(S.DATABASE.file, "o cartão com defeito")
        with mock.patch.object(S.DATABASE, "redo", side_effect=OSError("sem espaço")):
            self.assertEqual((S.load()["lancamentos"], S.notice_data()), ([], {"nao_abriu": True}))
        with mock.patch.object(S.DATABASE, "daily_backup", side_effect=OSError("sem espaço")):
            S.daily_backup()  # só conta no registro

    def test_ao_ligar_um_pedaco_estragado_e_refeito(self):
        self.old()
        real, times = S.DATABASE.check, iter(["página 9 com defeito"])
        with mock.patch.object(S.DATABASE, "check", side_effect=lambda file=None: next(times, None) or real(file)):
            S.open_database()
        self.assertEqual((len(S.load()["lancamentos"]), S.notice_data(), len(self.bad())), (2, {}, 1))

    def test_quem_usou_uma_versao_antiga(self):
        self.old()
        writes_text(S.DATA_DIR, "gerencia.json", S.empty())
        # mais novo que o banco, e com mais categorias prontas do que a casa tem de tudo: ainda é uma casa vazia
        after = time.time() + 60
        os.utime(os.path.join(S.DATA_DIR, "gerencia.json"), (after, after))
        self.assertGreater(S.DATABASE._how_many(S.empty()), S.DATABASE._how_many(HOME))
        S.DATABASE.forget()  # o app reiniciou
        S.open_database()
        self.assertEqual((len(S.load()["lancamentos"]), [v["motivo"] for v in S.list_versions()]), (2, ["ficou-de-fora"]))

    def test_a_casa_mexida_na_versao_antiga_toma_o_lugar(self):
        self.old()
        writes_text(S.DATA_DIR, "gerencia.json", dict(HOME, lancamentos=[*HOME["lancamentos"], dict(HOME["lancamentos"][0], id="novo1", descricao="Feira de sábado")]))
        after = time.time() + 60
        os.utime(os.path.join(S.DATA_DIR, "gerencia.json"), (after, after))
        S.DATABASE.forget()
        S.open_database()
        self.assertEqual((len(S.load()["lancamentos"]), [v["motivo"] for v in S.list_versions()]), (3, ["ficou-de-fora"]))

    def test_sem_nada_gravado_nao_ha_o_que_baixar(self):
        with self.assertRaisesRegex(ValueError, "depois da primeira gravação"):
            S.DATABASE.download()

    def test_a_versao_que_nao_abre_nao_e_guardada(self):
        self.old()
        with mock.patch.object(S.DATABASE, "text", side_effect=ValueError("estragou")):
            self.assertIsNone(S.store_version("teste", force=True))
        self.assertEqual(S.list_versions(), [])


class ViaNetwork(unittest.TestCase):
    def test_baixar_o_banco(self):
        s = Server(env={"CASA_NOVA": "1"})
        self.addCleanup(s.stop)
        d = s.get("/api/state")[2]
        s.put("/api/state", dict(d, lancamentos=HOME["lancamentos"]))
        st, hdr, datum = s.get("/api/export/banco")
        self.assertEqual((st, datum[:15]), (200, b"SQLite format 3"))
        self.assertRegex(hdr["Content-Disposition"], r'gerencia-[\d-]+\.db')
        self.assertEqual(len(bank_of(s.dirs["data"]).read("dados")["lancamentos"]), 2)

    def test_so_quem_administra(self):
        with mock.patch.object(S, "DEV", False):
            self.assertEqual(S.admin_only.refusal(lambda c: [{"id": "u-beto", "group_ids": []}], "u-beto", "banco", False)[1], "Só quem administra baixa o banco de dados.")


if __name__ == "__main__":
    unittest.main()
