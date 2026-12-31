"""O database.py (igual nos apps em Python, como este teste): a primeira abertura, que passa os arquivos de antes para o banco; o que acontece quando
algo dá errado no meio; o banco que estraga; a volta de uma versão antiga; as visões. Tudo inventado."""
import contextlib
import json
import os
import shutil
import sqlite3
import tempfile
import time
import unittest
import unittest.mock as mock

from shared import database

DOCS = {"dados": {"arquivo": "casa.json", "listas": {"itens": "itens"}, "mapas": {"dias": "dias"}, "principal": True},
        "extra": {"arquivo": "extra.json", "listas": {"linhas": "extra_linhas"}}}
VIEW_MODES = {"v_itens": database.columns("itens", [("id", "id"), ("nome", "$.nome"), ("pronto", "$.pronto")])}
OF_EVERYTHING = {"versao": 3, "rev": 12, "itens": [{"id": "a1", "nome": "Pão de açúcar 🍞", "preco": 12.5, "pronto": True}, {"id": 7, "nome": "número"}, {"nome": "sem id"},
                                            {"id": "a1", "nome": "id repetido"}, "só um texto", None, [], {"id": "", "nome": "id vazio"}, {"id": "#3", "nome": "parece o lugar"}],
           "vazia": [], "dias": {"2026-12-27": {"n": 1}, "2026-01-02": {}, "": 0}, "@itens": "chave com arroba", "ajustes": {"cor": "lilas", "b": None, "a": [1, 2.0, 1e30]},
           "texto\u0000": "a\nb"}


def writes_text(folder, name, d):
    with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
        f.write(d if isinstance(d, str) else json.dumps(d))


class Module(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="banco-")
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        self.lost_items, self.logs = [], []

    def new_item(self, **k):
        return database.Database(self.folder, "casa", k.pop("docs", DOCS), k.pop("visoes", VIEW_MODES), k.pop("versao", "1"), lambda *a: self.logs.append(" ".join(map(str, a))), self.lost_items.append)

    def has(self, name):
        return os.path.exists(os.path.join(self.folder, name))

    def before(self):
        p = os.path.join(self.folder, "antes-do-sqlite")
        return sorted(os.listdir(p)) if os.path.isdir(p) else []

    # o carimbo: o mesmo quer dizer que nada foi gravado
    def test_the_stamp_changes_with_every_write_and_only_then(self):
        db = self.new_item()
        self.assertIsNone(db.stamp(), "uma casa nova ainda não tem arquivo")
        db.write("dados", {"itens": [], "rev": 1})
        seen = [db.stamp()]
        db.read("dados")
        db.check()
        db.daily_backup()
        self.assertEqual(db.stamp(), seen[0], "ler, conferir e copiar não mudam nada")
        same_moment = os.stat(db.file)
        for change in (lambda: db.write("dados", {"itens": [], "rev": 2}), lambda: db.write("extra", {"linhas": []}), lambda: db.delete("extra")):
            change()
            os.utime(db.file, ns=(same_moment.st_atime_ns, same_moment.st_mtime_ns))  # o relógio do disco que não andou entre duas gravações
            self.assertNotIn(db.stamp(), seen)
            seen.append(db.stamp())
        self.new_item().write("dados", {"itens": [{"id": "a"}], "rev": 3})  # outro programa com o mesmo arquivo
        self.assertNotIn(db.stamp(), seen)
        writes_text(self.folder, "casa.db", "isto não é um banco" * 200)
        self.assertNotIn(db.stamp(), seen, "o que estragou também muda")

    def test_the_stamp_before_the_database(self):
        writes_text(self.folder, "casa.json", {"itens": [], "rev": 1})
        db = self.new_item()
        with mock.patch.object(db, "_is_valid", return_value=False):  # não passou para o banco: vale o arquivo de antes
            first = db.stamp()
            self.assertTrue(first[0].endswith("casa.json"))
            db.write("dados", {"itens": [], "rev": 2})
            self.assertNotEqual(db.stamp(), first)

    # a primeira abertura
    def test_passa_tudo_igual_e_guarda_os_de_antes(self):
        writes_text(self.folder, "casa.json", OF_EVERYTHING)
        writes_text(self.folder, "extra.json", {"linhas": [{"x": 1}]})
        with open(os.path.join(self.folder, "casa.json"), "rb") as f:
            original = f.read()
        b = self.new_item()
        self.assertEqual(json.dumps(b.read("dados")), json.dumps(OF_EVERYTHING), "o mesmo objeto, na mesma ordem")
        self.assertEqual(b.read("extra"), {"linhas": [{"x": 1}]})
        self.assertEqual((self.before(), self.has("casa.json"), self.has("casa.db.montando")), (["casa.json", "extra.json"], False, False))
        with open(os.path.join(self.folder, "antes-do-sqlite", "casa.json"), "rb") as f:
            self.assertEqual(f.read(), original)
        self.assertEqual(json.dumps(self.new_item().read("dados")), json.dumps(OF_EVERYTHING), "e ao abrir de novo")
        self.assertEqual(b.failed, "")

    def test_casa_nova(self):
        b = self.new_item()
        self.assertRaises(FileNotFoundError, b.read, "dados")
        self.assertEqual((b.exists("dados"), b.occasion("dados"), b.check(), self.has("casa.db")), (False, 0, "", False), "olhar não cria nada")
        b.write("extra", {"linhas": []})
        self.assertRaises(FileNotFoundError, b.read, "dados")
        self.assertEqual((b.read("extra"), b.exists("extra"), b.occasion("extra")), ({"linhas": []}, True, 1))
        b.delete("extra")
        self.assertFalse(b.exists("extra"))
        if os.name != "nt":
            self.assertEqual(os.stat(b.file).st_mode & 0o777, 0o600)

    def test_nao_passou_fica_nos_arquivos_e_tenta_ao_reiniciar(self):
        for name, error in (("_check_same", database.DatabaseDamaged("diferente")), ("_create", OSError("sem espaço")), ("_replace", OSError("sem espaço"))):
            with self.subTest(name):
                writes_text(self.folder, "casa.json", OF_EVERYTHING)
                b = self.new_item()
                with mock.patch.object(b, name, side_effect=error):
                    self.assertEqual(json.dumps(b.read("dados")), json.dumps(OF_EVERYTHING))
                self.assertEqual((bool(b.failed), self.has("casa.db"), self.has("casa.db.montando"), self.before()), (True, False, False, []))
                b.write("dados", dict(OF_EVERYTHING, rev=13))
                b.write("extra", {"linhas": [1]})
                self.assertEqual((b.read("dados")["rev"], b.read("extra"), b.exists("extra"), self.has("extra.json")), (13, {"linhas": [1]}, True, True), "grava nos arquivos de antes")
                self.assertGreater(b.occasion("dados"), 0)
                self.assertRaisesRegex(ValueError, "primeira gravação", b.download)
                self.assertFalse(b.daily_backup())
                b = self.new_item()  # o app reiniciou
                self.assertEqual((b.read("dados")["rev"], b.read("extra"), b.failed, self.has("casa.db"), len(self.before())), (13, {"linhas": [1]}, "", True, 2))
                shutil.rmtree(self.folder)
                os.makedirs(self.folder)

    def test_o_secundario_estragado_nao_segura_os_outros(self):
        writes_text(self.folder, "casa.json", OF_EVERYTHING)
        writes_text(self.folder, "extra.json", "[1, 2")
        b = self.new_item()
        self.assertEqual(b.read("dados")["rev"], 12)
        self.assertRaises(FileNotFoundError, b.read, "extra")
        self.assertEqual(self.before(), ["casa.json", "extra.json"], "fica guardado como está")

    def test_o_principal_estragado_espera_o_app_voltar_a_uma_versao(self):
        for bad in ("{cortad", "[1]", ""):
            writes_text(self.folder, "casa.json", bad)
            b = self.new_item()
            self.assertRaises(ValueError, b.read, "dados")
            self.assertEqual((self.has("casa.db"), b.full_path(), b.exists("dados")), (False, os.path.join(self.folder, "casa.json"), True))
            b.write("dados", {"rev": 1, "itens": []})  # a versão boa que o app achou
            self.assertEqual((b.read("dados"), self.has("casa.db"), b.failed), ({"rev": 1, "itens": []}, True, ""))
            os.remove(b.file)

    def test_o_cartao_que_nao_leu_nao_muda_nada(self):
        writes_text(self.folder, "casa.json", OF_EVERYTHING)
        b = self.new_item()
        with mock.patch.object(b, "_read_old", side_effect=OSError("cartão")):
            self.assertRaises(OSError, b.read, "dados")
        self.assertEqual((self.has("casa.db"), self.has("casa.json"), b.failed), (False, True, ""))
        self.assertEqual(b.read("dados")["rev"], 12)

    def test_faltou_luz_entre_o_banco_e_os_arquivos(self):
        writes_text(self.folder, "casa.json", OF_EVERYTHING)
        b = self.new_item()
        with mock.patch.object(b, "_store_old", side_effect=OSError("luz")):
            b.read("dados")
        self.assertTrue(self.has("casa.db") and self.has("casa.json"))
        b.write("dados", dict(OF_EVERYTHING, rev=20))
        b = self.new_item()
        self.assertEqual((b.read("dados")["rev"], self.before(), self.lost_items), (20, ["casa.json"], []), "o mesmo arquivo: só sai dali")

    def test_voltou_de_uma_versao_antiga(self):
        self.new_item().write("dados", dict(OF_EVERYTHING, rev=20))
        # a casa vazia de quem voltou sem importar não toma o lugar da cheia
        writes_text(self.folder, "casa.json", {"rev": 2, "itens": []})
        os.utime(os.path.join(self.folder, "casa.json"), (time.time() + 60,) * 2)
        self.assertEqual(self.new_item().read("dados")["rev"], 20)
        self.assertEqual((json.loads(self.lost_items[-1])["rev"], self.before()), (2, ["casa.json"]))
        # usada de verdade depois: vale a mais nova, e a do banco vai para as Versões anteriores
        writes_text(self.folder, "casa.json", dict(OF_EVERYTHING, rev=5))
        writes_text(self.folder, "extra.json", {"linhas": [5]})
        os.utime(os.path.join(self.folder, "casa.json"), (time.time() + 60,) * 2)
        b = self.new_item()
        self.assertEqual((b.read("dados")["rev"], b.read("extra"), json.loads(self.lost_items[-1])["rev"], len(self.before())), (5, {"linhas": [5]}, 20, 4))
        # mais velha que o banco: vale o banco
        writes_text(self.folder, "casa.json", dict(OF_EVERYTHING, rev=99))
        os.utime(os.path.join(self.folder, "casa.json"), (time.time() - 9999,) * 2)
        self.assertEqual((self.new_item().read("dados")["rev"], json.loads(self.lost_items[-1])["rev"]), (5, 99))
        # estragada: fica guardada, e o banco segue
        writes_text(self.folder, "casa.json", "{")
        self.assertEqual(self.new_item().read("dados")["rev"], 5)
        self.assertFalse(self.has("casa.json"))

    def test_um_documento_a_mais_numa_versao_nova(self):
        so = {"dados": DOCS["dados"]}
        self.new_item(docs=so).write("dados", OF_EVERYTHING)
        writes_text(self.folder, "extra.json", {"linhas": [{"id": 1}]})
        self.assertEqual(self.new_item(docs=so).read("dados")["rev"], 12)
        self.assertTrue(self.has("extra.json"), "de outro, ninguém mexe")
        b = self.new_item(versao="2")
        self.assertEqual((b.read("extra"), self.before()), ({"linhas": [{"id": 1}]}, ["extra.json"]))

    # gravar
    def test_a_versao_antiga_que_vale_guarda_tudo_o_que_sai(self):
        """O banco inteiro de antes fica em antes-do-sqlite: as opções que saem também, não só a lista. E os documentos entram juntos."""
        b = self.new_item()
        b.write("dados", {"itens": [{"id": "a"}]})
        b.write("extra", {"linhas": [{"x": "só no banco"}]})
        writes_text(self.folder, "casa.json", {"itens": [{"id": "a"}, {"id": "b"}]})
        writes_text(self.folder, "extra.json", {"linhas": [{"x": "da antiga"}]})
        os.utime(os.path.join(self.folder, "casa.json"), (time.time() + 60,) * 2)
        b = self.new_item()
        with mock.patch.object(b, "_replace", side_effect=OSError("disco cheio")):
            self.assertEqual((b.read("dados"), b.read("extra")), ({"itens": [{"id": "a"}]}, {"linhas": [{"x": "só no banco"}]}), "nada pela metade")
        self.assertEqual(self.lost_items, [])
        self.assertEqual((b.read("extra"), len(b.read("dados")["itens"])), ({"linhas": [{"x": "da antiga"}]}, 2))
        kept = next(n for n in self.before() if n.endswith(".db"))
        with contextlib.closing(sqlite3.connect(os.path.join(self.folder, "antes-do-sqlite", kept))) as c:
            self.assertIn("só no banco", c.execute("SELECT dados FROM extra_linhas").fetchone()[0])
        self.assertFalse(self.has("casa.db.montando"))

    def test_uma_lista_grande_sem_a_pasta_temporaria(self):
        """Pôr em ordem uma lista de mais de uns 2 MB pedia um arquivo na pasta temporária, que o AppArmor do app não deixa usar."""
        b = self.new_item()
        d = {"itens": [{"id": f"i{n}", "texto": "x" * 1000} for n in range(4000)]}
        b.write("dados", d)
        without = os.path.join(self.folder, "nao-existe")
        with mock.patch.dict(os.environ, {"TMP": without, "TEMP": without, "SQLITE_TMPDIR": without, "TMPDIR": without}):
            self.assertEqual(b.read("dados"), d)
        with b._open() as c:
            self.assertEqual(c.execute("PRAGMA temp_store").fetchone()[0], 2)

    def test_o_banco_que_sumiu_nao_e_uma_casa_nova(self):
        b = self.new_item()
        b.write("dados", {"itens": [{"id": "a"}]})
        self.assertTrue(b.daily_backup())
        os.remove(b.file)
        b = self.new_item()
        self.assertEqual((b.read("dados"), self.has("casa.db")), ({"itens": [{"id": "a"}]}, True))
        self.assertIn("a cópia do dia entrou no lugar", self.logs[-1])

    def test_a_copia_do_dia_com_a_data_no_futuro_nao_impede_a_de_hoje(self):
        b = self.new_item()
        b.write("dados", {"rev": 1})
        self.assertEqual((b.daily_backup(), b.daily_backup()), (True, False), "a de hoje já está feita")
        for days in (-2, 400):  # o relógio estava adiantado e foi acertado
            at = time.time() + days * 86400
            os.utime(b.backup, (at, at))
            self.assertTrue(b.daily_backup(), days)

    def test_o_diario_do_que_saiu_nao_mexe_no_que_entra(self):
        b = self.new_item()
        b.write("dados", {"itens": [{"id": "a"}]})
        writes_text(self.folder, "casa.db-journal", "sobra")
        b._copy(os.path.join(self.folder, "outro.db"))
        writes_text(self.folder, "casa.db-journal", "sobra")
        b._replace(os.path.join(self.folder, "outro.db"), b.file)
        self.assertEqual((self.has("casa.db-journal"), b.read("dados")), (False, {"itens": [{"id": "a"}]}))

    def test_sem_espaco_para_as_visoes_ainda_le(self):
        self.new_item().write("dados", {"itens": [{"id": "a"}]})
        b = self.new_item(versao="2")
        with mock.patch.object(b, "_drawing", side_effect=OSError("disco cheio")):
            self.assertEqual(b.read("dados"), {"itens": [{"id": "a"}]})
        self.assertFalse(b._looked_once, "tenta de novo na próxima")
        self.assertEqual((b.read("dados"), b._looked_once), ({"itens": [{"id": "a"}]}, True))

    def test_ocupado_nao_e_estragado(self):
        """O conferir de um banco que não deu para olhar agora: OSError, e ninguém o troca por outro."""
        b = self.new_item()
        b.write("dados", {"itens": [{"id": "a"}]})
        b.daily_backup()
        with contextlib.closing(sqlite3.connect(b.file, isolation_level=None)) as c, mock.patch.object(database.sqlite3, "connect", lambda *a, _c=sqlite3.connect, **k: _c(*a, **{**k, "timeout": 0})):
            c.execute("BEGIN EXCLUSIVE")
            self.assertRaises(OSError, b.check)
            self.assertRaises(OSError, b.restock, "dados", {"itens": []})
            c.execute("ROLLBACK")
        self.assertEqual((b.check(), b.read("dados")), ("", {"itens": [{"id": "a"}]}))

    def test_a_ordem_da_volta(self):
        """Do mais novo para o mais velho, com a cópia do dia no lugar dela; a que ficou de fora de uma versão antiga, por último."""
        b = self.new_item()
        versions = [("2026-12-27T10:00:00-03:00", "nova", False), ("2026-12-27T12:00:00", "de fora", True), ("2026-12-25T10:00:00", "velha", False)]
        self.assertEqual([v for _, v in b.return_order(versions)], ["nova", "velha", "de fora"], "sem cópia do dia")
        b.write("dados", {"itens": [{"id": "a"}]})
        b.daily_backup()
        os.utime(b.backup, (time.mktime((2026, 12, 26, 9, 0, 0, 0, 0, -1)),) * 2)
        self.assertEqual(b.return_order(versions), [("2026-12-27T10:00:00-03:00", "nova"), ("2026-12-26T09:00:00", None), ("2026-12-25T10:00:00", "velha"), ("2026-12-27T12:00:00", "de fora")])
        self.assertEqual(b.from_backup("dados"), {"itens": [{"id": "a"}]})
        self.assertRaises(FileNotFoundError, b.from_backup, "extra")

    def test_meio_emoji(self):
        """O texto cortado no meio de um emoji: num arquivo de antes, passa e volta igual; gravar um novo dá erro, e nada muda."""
        bad = dict(OF_EVERYTHING, itens=[{"id": "a1", "nome": "Sofá \ud83d"}])
        writes_text(self.folder, "casa.json", bad)
        b = self.new_item()
        self.assertEqual((b.read("dados"), json.loads(b.text("dados").encode("utf-8"))), (bad, bad))
        b.write("dados", OF_EVERYTHING)
        for writes in (b.write, b.restock):
            with self.assertRaises(UnicodeEncodeError):
                writes("dados", bad)
        self.assertEqual(b.read("dados"), OF_EVERYTHING)

    def test_so_mexe_no_que_mudou(self):
        b, d = self.new_item(), {"rev": 1, "itens": [{"id": f"i{n}", "nome": f"Item {n}"} for n in range(300)], "dias": {"a": 1}}
        b.write("dados", d)
        self.assertEqual(b.write("dados", d), 0)
        d["itens"][9]["nome"] = "Outro"
        self.assertEqual(b.write("dados", d), 1)
        d["rev"] = 2
        del d["itens"][298]
        self.assertEqual(b.write("dados", d), 3, "o rev, a linha que saiu e o lugar da última")
        d["itens"].append(d["itens"].pop(0))
        d["dias"]["b"] = 2
        b.write("dados", d)
        self.assertEqual(b.read("dados"), d)
        other = self.new_item()  # sem as marcas na memória: relê do banco
        self.assertEqual((other.write("dados", d), b.write("dados", d)), (0, 0), "e o primeiro vê que o outro gravou")
        d["itens"] = {"virou": "mapa"}
        b.write("dados", d)
        self.assertEqual(b.read("dados"), d, "o tipo que não é o esperado vai para a tabela geral")

    def test_deu_erro_no_meio_nada_muda(self):
        b = self.new_item()
        b.write("dados", OF_EVERYTHING)
        real, times = database._text, []

        def failure(v):
            times.append(1)
            if len(times) > 5:
                raise OSError("cheio")
            return real(v)
        with mock.patch.object(database, "_text", failure), self.assertRaises(OSError):
            b.write("dados", {"itens": [{"id": n} for n in range(9)]})
        with mock.patch.object(b, "_check_same", side_effect=database.DatabaseDamaged("x")), self.assertRaises(ValueError), b._open() as c:
            b._by(c, "dados", {"rev": 0}, checks=True)
        self.assertEqual(json.dumps(b.read("dados")), json.dumps(OF_EVERYTHING))

    def test_o_erro_do_disco_e_o_do_conteudo(self):
        b = self.new_item()
        b.write("dados", OF_EVERYTHING)
        for error, kind in ((sqlite3.OperationalError("database or disk is full"), OSError), (sqlite3.OperationalError("no such table: docs"), ValueError),
                           (sqlite3.DatabaseError("database disk image is malformed"), ValueError)):
            with self.assertRaises(kind), b._open():
                raise error
        with b._open() as c:
            c.execute("INSERT INTO geral VALUES ('dados', '@outra', 99, '{}')")
        self.assertRaisesRegex(ValueError, "não conhece", b.read, "dados")
        with b._open() as c:
            c.execute("UPDATE meta SET valor = '2' WHERE chave = 'formato'")
        self.assertRaisesRegex(ValueError, "formato", self.new_item().read, "dados")

    def test_o_arquivo_que_some_na_hora_de_abrir_nao_vira_um_vazio(self):
        b = self.new_item()
        b.write("dados", OF_EVERYTHING)
        os.remove(b.file)
        with mock.patch.object(database.os.path, "exists", return_value=True):
            self.assertRaises(OSError, b.read, "dados")
        self.assertFalse(self.has("casa.db"))

    def test_uma_pasta_com_acento_espaco_e_sinais(self):
        self.folder = os.path.join(self.folder, "Pão & café #1 100%")
        self.new_item().write("dados", OF_EVERYTHING)
        self.assertEqual((self.new_item().read("dados")["rev"], os.listdir(self.folder)), (12, ["casa.db"]))

    def test_nomes_que_nao_servem(self):
        for docs, overviews in (({"d": {"arquivo": "a", "listas": {"x": "meta"}, "principal": True}}, {}), ({"d": {"arquivo": "a", "listas": {"x": "t", "y": "t"}, "principal": True}}, {}),
                             (DOCS, {"itens": "SELECT 1"})):
            self.assertRaises(ValueError, self.new_item, docs=docs, visoes=overviews)

    # estragou
    def test_repor_so_refaz_o_que_esta_ruim(self):
        b = self.new_item()
        b.restock("dados", OF_EVERYTHING)
        b.daily_backup()
        b.write("extra", {"linhas": ["de hoje"]})
        b.restock("dados", dict(OF_EVERYTHING, rev=50))
        self.assertEqual((b.read("dados")["rev"], b.read("extra")), (50, {"linhas": ["de hoje"]}), "o banco bom não volta à cópia do dia")
        with mock.patch.object(b, "read", side_effect=OSError("cartão")), self.assertRaises(OSError):
            b.restock("dados", OF_EVERYTHING)
        b.delete("dados")
        b.restock("dados", dict(OF_EVERYTHING, rev=51))
        self.assertEqual((b.read("dados")["rev"], b.exists("extra")), (51, True))
        with open(b.file, "wb") as f:
            f.write(b"lixo" * 500)
        b.restock("dados", dict(OF_EVERYTHING, rev=60))
        self.assertEqual((b.read("dados")["rev"], b.exists("extra")), (60, False))

    def spoil_one(self, b, table):
        """Um pedaço do banco com defeito: a tabela perde uma coluna, e o resto continua abrindo."""
        with contextlib.closing(sqlite3.connect(b.file)) as c, c:
            c.execute(f"ALTER TABLE {table} RENAME COLUMN dados TO outra")

    def test_repor_leva_os_outros_que_ainda_abrem(self):
        b = self.new_item()
        b.write("dados", OF_EVERYTHING)
        b.write("extra", {"linhas": [{"x": 1}]})
        self.spoil_one(b, "itens")
        b.restock("dados", dict(OF_EVERYTHING, rev=70))
        self.assertEqual((b.read("dados")["rev"], b.read("extra"), b.check()), (70, {"linhas": [{"x": 1}]}, ""))
        b.daily_backup()
        b.write("extra", {"linhas": [{"x": 2}]})
        self.spoil_one(b, "extra_linhas")
        b.restock("dados", dict(OF_EVERYTHING, rev=71))
        self.assertEqual(b.read("dados")["rev"], 71, "o documento de agora abre: o banco não é refeito por causa do outro")
        with mock.patch.object(b, "check", side_effect=lambda file=None, real=b.check: real(file) if file else "estragado"):
            b.restock("dados", dict(OF_EVERYTHING, rev=72))
        self.assertEqual((b.read("dados")["rev"], b.read("extra")), (72, {"linhas": [{"x": 1}]}), "o que não abre fica como na cópia do dia")

    def test_repor_sem_espaco_deixa_o_ruim_no_lugar(self):
        b = self.new_item()
        writes_text(self.folder, "casa.db", "o cartão com defeito")
        with mock.patch.object(b, "_by", side_effect=OSError("disk is full")), self.assertRaises(OSError):
            b.restock("dados", OF_EVERYTHING)
        with open(b.file, encoding="utf-8") as f:
            self.assertEqual(f.read(), "o cartão com defeito", "reiniciar não pode abrir uma casa nova")
        b.restock("dados", OF_EVERYTHING)
        self.assertEqual(self.new_item().read("dados")["rev"], 12)

    def test_a_copia_do_dia_e_o_refazer(self):
        b = self.new_item()
        self.assertFalse(b.daily_backup(), "sem banco, nada")
        b.write("dados", OF_EVERYTHING)
        self.assertEqual((b.daily_backup(), b.daily_backup(), b.check(b.backup)), (True, False, ""))
        b.write("extra", {"linhas": [1]})
        with open(b.file, "wb") as f:
            f.write(b"lixo" * 500)
        self.assertRaises(ValueError, b.read, "dados")
        self.assertTrue(b.check())
        self.assertFalse(b.daily_backup(hour_list=0), "a cópia boa não é trocada por uma ruim")
        self.assertTrue(b.redo())
        self.assertEqual(b.read("dados")["rev"], 12)
        self.assertFalse(b.exists("extra"), "o que veio depois da cópia não está nela")
        with open(b.backup, "wb") as f:
            f.write(b"lixo" * 500)
        self.assertEqual((b.good_backup(), b.redo(), b.exists("dados"), b.check()), ("", "", False, ""), "sem cópia boa, um banco vazio")
        for empty in (b"", b"[1, 2]"):
            with open(b.file, "wb") as f:
                f.write(empty)
            self.assertRaises(ValueError, b.read, "dados")

    def test_as_visoes(self):
        b = self.new_item()
        b.write("dados", OF_EVERYTHING)
        with b._open() as c:
            self.assertEqual(c.execute("SELECT nome, pronto FROM v_itens LIMIT 1").fetchone(), ("Pão de açúcar 🍞", 1))
        b = self.new_item(visoes={"v_nomes": "SELECT id FROM itens"})
        b.read("dados")
        with b._open() as c:
            self.assertEqual([v for (v,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'view'")], ["v_nomes"], "a definição nova troca as visões")
