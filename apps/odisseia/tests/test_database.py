"""Os dados no SQLite (database.py). A primeira abertura, que passa os arquivos de antes para o banco; o que acontece quando algo dá errado no meio; o
banco que estraga; a volta de uma versão antiga; as visões e o Baixar banco de dados. Tudo inventado."""
import json
import os
import shutil
import time
import unittest
import unittest.mock as mock

from tests import support
from tests.support import S, ask_for
from shared import database

def writes_text(folder, name, d):
    with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
        f.write(d if isinstance(d, str) else json.dumps(d))


class NoApp(unittest.TestCase):
    def setUp(self):
        support.clear()
        S.forget_return()
        self.base = support.Server.do_upload()

    def old_home(self, **extra):
        """O /data de uma casa da 0.104.0."""
        shutil.rmtree(S.DATA_DIR, ignore_errors=True)
        os.makedirs(S.DATA_DIR)
        S.DATABASE.forget()
        title_list = [{"id": "t0000a001", "tipo": "serie", "nome": "Casa no Morro", "situacao": "quero", "temp": 1, "ep": 3, "quem": ["person.ana"], "categoria": "c0000aa"},
                   {"id": "t0000f001", "tipo": "filme", "nome": "A Grande Viagem", "situacao": "visto", "visto_em": "2026-12-20"}]
        for name, d in {"odisseia.json": {"versao": 1, "rev": 41, "titulos": title_list, "categorias": {"serie": [{"id": "c0000aa", "nome": "Domingo", "cor": "azul"}]}, "ajustes": {"quem": True}},
                        "andamento.json": {"versao": 1, "dias": {"2026-12-20": {"ep": {"t0000a001": 2}, "pg": {}}}},
                        "conversa.json": {"mensagens": [{"papel": "eu", "texto": "Oi"}], "pendente": None},
                        "biblioteca.json": {"lojas": {"steam": {"jogos": [{"id": "1", "nome": "Torre", "min": 90, "ult": "2026-12-01"}]}}},
                        "uso_ia.json": {"dias": {"2026-12-20": {"chamadas": 3, "tokens": 1200, "custo_usd": 0.02}}, "ultimas": [{"tipo": "conversa"}]},
                        "segredos.json": {"tmdb": support.KEY}, **extra}.items():
            writes_text(S.DATA_DIR, name, d)

    def test_a_primeira_abertura_da_casa(self):
        self.old_home()
        S.open_database()
        e = ask_for(self.base, "GET", "/api/estado")[1]
        self.assertEqual(([t["nome"] for t in e["titulos"]], e["rev"], e["sem_banco"], e["voltou"]), (["Casa no Morro", "A Grande Viagem"], 41, False, ""))
        self.assertEqual((S.progress_read()["dias"]["2026-12-20"]["ep"], S.read_conversation()["mensagens"][0]["texto"], S.library_read()["lojas"]["steam"]["jogos"][0]["nome"], S.USAGE.read()["dias"]["2026-12-20"]["tokens"]),
                         ({"t0000a001": 2}, "Oi", "Torre", 1200))
        self.assertEqual(sorted(os.listdir(os.path.join(S.DATA_DIR, "antes-do-sqlite"))), ["andamento.json", "biblioteca.json", "conversa.json", "odisseia.json", "uso_ia.json"])
        self.assertTrue(os.path.exists(S.SECRETS_PATH), "as chaves ficam onde estavam")
        # as visões, com o que está nos dados
        with S.DATABASE._open() as c:
            self.assertEqual(c.execute("SELECT nome, tipo, situacao, temporada, episodio, categoria, concluido_em FROM v_titulos").fetchall(),
                             [("Casa no Morro", "serie", "quero", 1, 3, "Domingo", None), ("A Grande Viagem", "filme", "visto", None, None, None, "2026-12-20")])
            self.assertEqual(c.execute("SELECT * FROM v_andamento").fetchall(), [("2026-12-20", "episodios", "t0000a001", "Casa no Morro", 2)])
            self.assertEqual(c.execute("SELECT * FROM v_biblioteca").fetchall(), [("steam", "Torre", 90, "2026-12-01")])
            self.assertEqual(c.execute("SELECT dia, pedidos, tokens, custo_dolar FROM v_uso_ia").fetchall(), [("2026-12-20", 3, 1200, 0.02)])
            self.assertEqual(c.execute("SELECT nome, tipo FROM v_categorias").fetchall(), [("Domingo", "serie")])

    def test_nao_passou_a_tela_avisa(self):
        self.old_home()
        with mock.patch.object(S.DATABASE, "_check_same", side_effect=database.DatabaseDamaged("diferente")):
            S.open_database()
        e = ask_for(self.base, "GET", "/api/estado")[1]
        self.assertEqual((e["sem_banco"], len(e["titulos"])), (True, 2))
        self.assertEqual(ask_for(self.base, "POST", "/api/ajustes", {"quem": False})[0], 200, "grava como antes")
        self.assertEqual(ask_for(self.base, "GET", "/api/dados/exportar")[0], 200)
        with open(os.path.join(S.DATA_DIR, "odisseia.json"), encoding="utf-8") as f:
            self.assertFalse(json.load(f)["ajustes"]["quem"])

    def test_o_arquivo_de_antes_estragado_volta_e_passa(self):
        self.old_home()
        os.makedirs(S.VERSIONS)
        shutil.copy(os.path.join(S.DATA_DIR, "odisseia.json"), os.path.join(S.VERSIONS, "odisseia-20261226-101112-automatica.json"))
        writes_text(S.DATA_DIR, "odisseia.json", '{"titulos": [{"id"')
        S.open_database()
        self.assertEqual((len(S.read()["titulos"]), S.went_back_to(), S.read_conversation()["mensagens"][0]["texto"]), (2, "2026-12-26T10:11:12", "Oi"))
        self.assertTrue(os.path.exists(S.DATABASE.file))

    def test_o_banco_estraga_e_so_ha_a_copia_do_dia(self):
        self.old_home()
        S.open_database()
        self.assertTrue(S.DATABASE.daily_backup())
        shutil.rmtree(S.VERSIONS, ignore_errors=True)
        with open(S.DATABASE.file, "r+b") as f:
            f.write(b"\0" * 4096)
        self.assertEqual((len(S.read()["titulos"]), bool(S.went_back_to()), S.read_conversation()["mensagens"][0]["texto"]), (2, True, "Oi"))
        self.assertTrue([n for n in os.listdir(S.DATA_DIR) if n.startswith("odisseia.db.ruim-")])

    def test_ao_ligar_um_pedaco_estragado_e_refeito_com_a_lista(self):
        self.old_home()
        S.open_database()
        S.DATABASE.daily_backup()
        times = iter(["página 9 com defeito"])
        real = S.DATABASE.check
        with mock.patch.object(S.DATABASE, "check", side_effect=lambda file=None: next(times, None) or real(file)):
            S.open_database()
        self.assertEqual((len(S.read()["titulos"]), S.went_back_to(), S.read_conversation()["mensagens"][0]["texto"]), (2, "", "Oi"))

    def test_quem_usou_uma_versao_antiga_ve_a_outra_nas_versoes(self):
        self.old_home()
        S.open_database()
        blank = S.R.clear_data({})
        writes_text(S.DATA_DIR, "odisseia.json", blank)
        after = time.time() + 60  # mais nova que o banco, e só com as categorias que já vêm prontas
        os.utime(os.path.join(S.DATA_DIR, "odisseia.json"), (after, after))
        self.assertGreaterEqual(S.DATABASE._how_many(blank) * 2, S.DATABASE._how_many(S.read()))
        S.DATABASE.forget()  # o app reiniciou
        S.open_database()
        self.assertEqual(len(S.read()["titulos"]), 2)
        self.assertEqual([v["motivo"] for v in S.versions()], ["de quando o OdisseIA estava numa versão antiga"])

    def test_baixar_o_banco(self):
        self.old_home()
        S.open_database()
        st, datum = ask_for(self.base, "GET", "/api/dados/banco")
        self.assertEqual((st, datum[:15]), (200, b"SQLite format 3"))
        self.assertNotIn(support.KEY.encode(), datum, "nenhuma chave vai junto")
        self.assertFalse([n for n in os.listdir(S.DATA_DIR) if "baixar" in n or n.endswith(".tmp")])
        with mock.patch.object(S.admin_only, "manages", return_value=False):
            self.assertEqual(ask_for(self.base, "GET", "/api/dados/banco"), (403, {"erro": "Só quem administra baixa o banco de dados."}))
        with open(S.DATABASE.file, "wb") as f:
            f.write(b"lixo")
        shutil.rmtree(S.VERSIONS, ignore_errors=True)
        self.assertEqual(ask_for(self.base, "GET", "/api/dados/banco"), (400, {"erro": S.DID_NOT_OPEN}))


if __name__ == "__main__":
    unittest.main()
