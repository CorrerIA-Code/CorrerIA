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
VISOES = {"v_itens": database.colunas("itens", [("id", "id"), ("nome", "$.nome"), ("pronto", "$.pronto")])}
DE_TUDO = {"versao": 3, "rev": 12, "itens": [{"id": "a1", "nome": "Pão de açúcar 🍞", "preco": 12.5, "pronto": True}, {"id": 7, "nome": "número"}, {"nome": "sem id"},
                                            {"id": "a1", "nome": "id repetido"}, "só um texto", None, [], {"id": "", "nome": "id vazio"}, {"id": "#3", "nome": "parece o lugar"}],
           "vazia": [], "dias": {"2026-12-27": {"n": 1}, "2026-01-02": {}, "": 0}, "@itens": "chave com arroba", "ajustes": {"cor": "lilas", "b": None, "a": [1, 2.0, 1e30]},
           "texto\u0000": "a\nb"}


def escreve(pasta, nome, d):
    with open(os.path.join(pasta, nome), "w", encoding="utf-8") as f:
        f.write(d if isinstance(d, str) else json.dumps(d))


class Modulo(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp(prefix="banco-")
        self.addCleanup(shutil.rmtree, self.pasta, ignore_errors=True)
        self.perdidos, self.logs = [], []

    def novo(self, **k):
        return database.Banco(self.pasta, "casa", k.pop("docs", DOCS), k.pop("visoes", VISOES), k.pop("versao", "1"), lambda *a: self.logs.append(" ".join(map(str, a))), self.perdidos.append)

    def tem(self, nome):
        return os.path.exists(os.path.join(self.pasta, nome))

    def antes(self):
        p = os.path.join(self.pasta, "antes-do-sqlite")
        return sorted(os.listdir(p)) if os.path.isdir(p) else []

    # a primeira abertura
    def test_passa_tudo_igual_e_guarda_os_de_antes(self):
        escreve(self.pasta, "casa.json", DE_TUDO)
        escreve(self.pasta, "extra.json", {"linhas": [{"x": 1}]})
        with open(os.path.join(self.pasta, "casa.json"), "rb") as f:
            original = f.read()
        b = self.novo()
        self.assertEqual(json.dumps(b.ler("dados")), json.dumps(DE_TUDO), "o mesmo objeto, na mesma ordem")
        self.assertEqual(b.ler("extra"), {"linhas": [{"x": 1}]})
        self.assertEqual((self.antes(), self.tem("casa.json"), self.tem("casa.db.montando")), (["casa.json", "extra.json"], False, False))
        with open(os.path.join(self.pasta, "antes-do-sqlite", "casa.json"), "rb") as f:
            self.assertEqual(f.read(), original)
        self.assertEqual(json.dumps(self.novo().ler("dados")), json.dumps(DE_TUDO), "e ao abrir de novo")
        self.assertEqual(b.falhou, "")

    def test_casa_nova(self):
        b = self.novo()
        self.assertRaises(FileNotFoundError, b.ler, "dados")
        self.assertEqual((b.existe("dados"), b.vez("dados"), b.conferir(), self.tem("casa.db")), (False, 0, "", False), "olhar não cria nada")
        b.gravar("extra", {"linhas": []})
        self.assertRaises(FileNotFoundError, b.ler, "dados")
        self.assertEqual((b.ler("extra"), b.existe("extra"), b.vez("extra")), ({"linhas": []}, True, 1))
        b.apagar("extra")
        self.assertFalse(b.existe("extra"))
        if os.name != "nt":
            self.assertEqual(os.stat(b.arquivo).st_mode & 0o777, 0o600)

    def test_nao_passou_fica_nos_arquivos_e_tenta_ao_reiniciar(self):
        for nome, erro in (("_conferir_igual", database.Estragou("diferente")), ("_criar", OSError("sem espaço")), ("_trocar", OSError("sem espaço"))):
            with self.subTest(nome):
                escreve(self.pasta, "casa.json", DE_TUDO)
                b = self.novo()
                with mock.patch.object(b, nome, side_effect=erro):
                    self.assertEqual(json.dumps(b.ler("dados")), json.dumps(DE_TUDO))
                self.assertEqual((bool(b.falhou), self.tem("casa.db"), self.tem("casa.db.montando"), self.antes()), (True, False, False, []))
                b.gravar("dados", dict(DE_TUDO, rev=13))
                b.gravar("extra", {"linhas": [1]})
                self.assertEqual((b.ler("dados")["rev"], b.ler("extra"), b.existe("extra"), self.tem("extra.json")), (13, {"linhas": [1]}, True, True), "grava nos arquivos de antes")
                self.assertGreater(b.vez("dados"), 0)
                self.assertRaisesRegex(ValueError, "primeira gravação", b.baixar)
                self.assertFalse(b.copia_do_dia())
                b = self.novo()  # o app reiniciou
                self.assertEqual((b.ler("dados")["rev"], b.ler("extra"), b.falhou, self.tem("casa.db"), len(self.antes())), (13, {"linhas": [1]}, "", True, 2))
                shutil.rmtree(self.pasta)
                os.makedirs(self.pasta)

    def test_o_secundario_estragado_nao_segura_os_outros(self):
        escreve(self.pasta, "casa.json", DE_TUDO)
        escreve(self.pasta, "extra.json", "[1, 2")
        b = self.novo()
        self.assertEqual(b.ler("dados")["rev"], 12)
        self.assertRaises(FileNotFoundError, b.ler, "extra")
        self.assertEqual(self.antes(), ["casa.json", "extra.json"], "fica guardado como está")

    def test_o_principal_estragado_espera_o_app_voltar_a_uma_versao(self):
        for ruim in ("{cortad", "[1]", ""):
            escreve(self.pasta, "casa.json", ruim)
            b = self.novo()
            self.assertRaises(ValueError, b.ler, "dados")
            self.assertEqual((self.tem("casa.db"), b.caminho(), b.existe("dados")), (False, os.path.join(self.pasta, "casa.json"), True))
            b.gravar("dados", {"rev": 1, "itens": []})  # a versão boa que o app achou
            self.assertEqual((b.ler("dados"), self.tem("casa.db"), b.falhou), ({"rev": 1, "itens": []}, True, ""))
            os.remove(b.arquivo)

    def test_o_cartao_que_nao_leu_nao_muda_nada(self):
        escreve(self.pasta, "casa.json", DE_TUDO)
        b = self.novo()
        with mock.patch.object(b, "_ler_antigo", side_effect=OSError("cartão")):
            self.assertRaises(OSError, b.ler, "dados")
        self.assertEqual((self.tem("casa.db"), self.tem("casa.json"), b.falhou), (False, True, ""))
        self.assertEqual(b.ler("dados")["rev"], 12)

    def test_faltou_luz_entre_o_banco_e_os_arquivos(self):
        escreve(self.pasta, "casa.json", DE_TUDO)
        b = self.novo()
        with mock.patch.object(b, "_guardar_antigo", side_effect=OSError("luz")):
            b.ler("dados")
        self.assertTrue(self.tem("casa.db") and self.tem("casa.json"))
        b.gravar("dados", dict(DE_TUDO, rev=20))
        b = self.novo()
        self.assertEqual((b.ler("dados")["rev"], self.antes(), self.perdidos), (20, ["casa.json"], []), "o mesmo arquivo: só sai dali")

    def test_voltou_de_uma_versao_antiga(self):
        self.novo().gravar("dados", dict(DE_TUDO, rev=20))
        # a casa vazia de quem voltou sem importar não toma o lugar da cheia
        escreve(self.pasta, "casa.json", {"rev": 2, "itens": []})
        os.utime(os.path.join(self.pasta, "casa.json"), (time.time() + 60,) * 2)
        self.assertEqual(self.novo().ler("dados")["rev"], 20)
        self.assertEqual((json.loads(self.perdidos[-1])["rev"], self.antes()), (2, ["casa.json"]))
        # usada de verdade depois: vale a mais nova, e a do banco vai para as Versões anteriores
        escreve(self.pasta, "casa.json", dict(DE_TUDO, rev=5))
        escreve(self.pasta, "extra.json", {"linhas": [5]})
        os.utime(os.path.join(self.pasta, "casa.json"), (time.time() + 60,) * 2)
        b = self.novo()
        self.assertEqual((b.ler("dados")["rev"], b.ler("extra"), json.loads(self.perdidos[-1])["rev"], len(self.antes())), (5, {"linhas": [5]}, 20, 4))
        # mais velha que o banco: vale o banco
        escreve(self.pasta, "casa.json", dict(DE_TUDO, rev=99))
        os.utime(os.path.join(self.pasta, "casa.json"), (time.time() - 9999,) * 2)
        self.assertEqual((self.novo().ler("dados")["rev"], json.loads(self.perdidos[-1])["rev"]), (5, 99))
        # estragada: fica guardada, e o banco segue
        escreve(self.pasta, "casa.json", "{")
        self.assertEqual(self.novo().ler("dados")["rev"], 5)
        self.assertFalse(self.tem("casa.json"))

    def test_um_documento_a_mais_numa_versao_nova(self):
        so = {"dados": DOCS["dados"]}
        self.novo(docs=so).gravar("dados", DE_TUDO)
        escreve(self.pasta, "extra.json", {"linhas": [{"id": 1}]})
        self.assertEqual(self.novo(docs=so).ler("dados")["rev"], 12)
        self.assertTrue(self.tem("extra.json"), "de outro, ninguém mexe")
        b = self.novo(versao="2")
        self.assertEqual((b.ler("extra"), self.antes()), ({"linhas": [{"id": 1}]}, ["extra.json"]))

    # gravar
    def test_a_versao_antiga_que_vale_guarda_tudo_o_que_sai(self):
        """O banco inteiro de antes fica em antes-do-sqlite: as opções que saem também, não só a lista. E os documentos entram juntos."""
        b = self.novo()
        b.gravar("dados", {"itens": [{"id": "a"}]})
        b.gravar("extra", {"linhas": [{"x": "só no banco"}]})
        escreve(self.pasta, "casa.json", {"itens": [{"id": "a"}, {"id": "b"}]})
        escreve(self.pasta, "extra.json", {"linhas": [{"x": "da antiga"}]})
        os.utime(os.path.join(self.pasta, "casa.json"), (time.time() + 60,) * 2)
        b = self.novo()
        with mock.patch.object(b, "_trocar", side_effect=OSError("disco cheio")):
            self.assertEqual((b.ler("dados"), b.ler("extra")), ({"itens": [{"id": "a"}]}, {"linhas": [{"x": "só no banco"}]}), "nada pela metade")
        self.assertEqual(self.perdidos, [])
        self.assertEqual((b.ler("extra"), len(b.ler("dados")["itens"])), ({"linhas": [{"x": "da antiga"}]}, 2))
        guardado = next(n for n in self.antes() if n.endswith(".db"))
        with contextlib.closing(sqlite3.connect(os.path.join(self.pasta, "antes-do-sqlite", guardado))) as c:
            self.assertIn("só no banco", c.execute("SELECT dados FROM extra_linhas").fetchone()[0])
        self.assertFalse(self.tem("casa.db.montando"))

    def test_uma_lista_grande_sem_a_pasta_temporaria(self):
        """Pôr em ordem uma lista de mais de uns 2 MB pedia um arquivo na pasta temporária, que o AppArmor do app não deixa usar."""
        b = self.novo()
        d = {"itens": [{"id": f"i{n}", "texto": "x" * 1000} for n in range(4000)]}
        b.gravar("dados", d)
        sem = os.path.join(self.pasta, "nao-existe")
        with mock.patch.dict(os.environ, {"TMP": sem, "TEMP": sem, "SQLITE_TMPDIR": sem, "TMPDIR": sem}):
            self.assertEqual(b.ler("dados"), d)
        with b._abrir() as c:
            self.assertEqual(c.execute("PRAGMA temp_store").fetchone()[0], 2)

    def test_o_banco_que_sumiu_nao_e_uma_casa_nova(self):
        b = self.novo()
        b.gravar("dados", {"itens": [{"id": "a"}]})
        self.assertTrue(b.copia_do_dia())
        os.remove(b.arquivo)
        b = self.novo()
        self.assertEqual((b.ler("dados"), self.tem("casa.db")), ({"itens": [{"id": "a"}]}, True))
        self.assertIn("a cópia do dia entrou no lugar", self.logs[-1])

    def test_o_diario_do_que_saiu_nao_mexe_no_que_entra(self):
        b = self.novo()
        b.gravar("dados", {"itens": [{"id": "a"}]})
        escreve(self.pasta, "casa.db-journal", "sobra")
        b._copiar(os.path.join(self.pasta, "outro.db"))
        escreve(self.pasta, "casa.db-journal", "sobra")
        b._trocar(os.path.join(self.pasta, "outro.db"), b.arquivo)
        self.assertEqual((self.tem("casa.db-journal"), b.ler("dados")), (False, {"itens": [{"id": "a"}]}))

    def test_sem_espaco_para_as_visoes_ainda_le(self):
        self.novo().gravar("dados", {"itens": [{"id": "a"}]})
        b = self.novo(versao="2")
        with mock.patch.object(b, "_desenho", side_effect=OSError("disco cheio")):
            self.assertEqual(b.ler("dados"), {"itens": [{"id": "a"}]})
        self.assertFalse(b._olhou, "tenta de novo na próxima")
        self.assertEqual((b.ler("dados"), b._olhou), ({"itens": [{"id": "a"}]}, True))

    def test_ocupado_nao_e_estragado(self):
        """O conferir de um banco que não deu para olhar agora: OSError, e ninguém o troca por outro."""
        b = self.novo()
        b.gravar("dados", {"itens": [{"id": "a"}]})
        b.copia_do_dia()
        with contextlib.closing(sqlite3.connect(b.arquivo, isolation_level=None)) as c, mock.patch.object(database.sqlite3, "connect", lambda *a, _c=sqlite3.connect, **k: _c(*a, **{**k, "timeout": 0})):
            c.execute("BEGIN EXCLUSIVE")
            self.assertRaises(OSError, b.conferir)
            self.assertRaises(OSError, b.repor, "dados", {"itens": []})
            c.execute("ROLLBACK")
        self.assertEqual((b.conferir(), b.ler("dados")), ("", {"itens": [{"id": "a"}]}))

    def test_a_ordem_da_volta(self):
        """Do mais novo para o mais velho, com a cópia do dia no lugar dela; a que ficou de fora de uma versão antiga, por último."""
        b = self.novo()
        versoes = [("2026-12-27T10:00:00-03:00", "nova", False), ("2026-12-27T12:00:00", "de fora", True), ("2026-12-25T10:00:00", "velha", False)]
        self.assertEqual([v for _, v in b.ordem_da_volta(versoes)], ["nova", "velha", "de fora"], "sem cópia do dia")
        b.gravar("dados", {"itens": [{"id": "a"}]})
        b.copia_do_dia()
        os.utime(b.copia, (time.mktime((2026, 12, 26, 9, 0, 0, 0, 0, -1)),) * 2)
        self.assertEqual(b.ordem_da_volta(versoes), [("2026-12-27T10:00:00-03:00", "nova"), ("2026-12-26T09:00:00", None), ("2026-12-25T10:00:00", "velha"), ("2026-12-27T12:00:00", "de fora")])
        self.assertEqual(b.da_copia("dados"), {"itens": [{"id": "a"}]})
        self.assertRaises(FileNotFoundError, b.da_copia, "extra")

    def test_meio_emoji(self):
        """O texto cortado no meio de um emoji: num arquivo de antes, passa e volta igual; gravar um novo dá erro, e nada muda."""
        ruim = dict(DE_TUDO, itens=[{"id": "a1", "nome": "Sofá \ud83d"}])
        escreve(self.pasta, "casa.json", ruim)
        b = self.novo()
        self.assertEqual((b.ler("dados"), json.loads(b.texto("dados").encode("utf-8"))), (ruim, ruim))
        b.gravar("dados", DE_TUDO)
        for grava in (b.gravar, b.repor):
            with self.assertRaises(UnicodeEncodeError):
                grava("dados", ruim)
        self.assertEqual(b.ler("dados"), DE_TUDO)

    def test_so_mexe_no_que_mudou(self):
        b, d = self.novo(), {"rev": 1, "itens": [{"id": f"i{n}", "nome": f"Item {n}"} for n in range(300)], "dias": {"a": 1}}
        b.gravar("dados", d)
        self.assertEqual(b.gravar("dados", d), 0)
        d["itens"][9]["nome"] = "Outro"
        self.assertEqual(b.gravar("dados", d), 1)
        d["rev"] = 2
        del d["itens"][298]
        self.assertEqual(b.gravar("dados", d), 3, "o rev, a linha que saiu e o lugar da última")
        d["itens"].append(d["itens"].pop(0))
        d["dias"]["b"] = 2
        b.gravar("dados", d)
        self.assertEqual(b.ler("dados"), d)
        outro = self.novo()  # sem as marcas na memória: relê do banco
        self.assertEqual((outro.gravar("dados", d), b.gravar("dados", d)), (0, 0), "e o primeiro vê que o outro gravou")
        d["itens"] = {"virou": "mapa"}
        b.gravar("dados", d)
        self.assertEqual(b.ler("dados"), d, "o tipo que não é o esperado vai para a tabela geral")

    def test_deu_erro_no_meio_nada_muda(self):
        b = self.novo()
        b.gravar("dados", DE_TUDO)
        real, vezes = database._texto, []

        def falha(v):
            vezes.append(1)
            if len(vezes) > 5:
                raise OSError("cheio")
            return real(v)
        with mock.patch.object(database, "_texto", falha), self.assertRaises(OSError):
            b.gravar("dados", {"itens": [{"id": n} for n in range(9)]})
        with mock.patch.object(b, "_conferir_igual", side_effect=database.Estragou("x")), self.assertRaises(ValueError), b._abrir() as c:
            b._por(c, "dados", {"rev": 0}, confere=True)
        self.assertEqual(json.dumps(b.ler("dados")), json.dumps(DE_TUDO))

    def test_o_erro_do_disco_e_o_do_conteudo(self):
        b = self.novo()
        b.gravar("dados", DE_TUDO)
        for erro, tipo in ((sqlite3.OperationalError("database or disk is full"), OSError), (sqlite3.OperationalError("no such table: docs"), ValueError),
                           (sqlite3.DatabaseError("database disk image is malformed"), ValueError)):
            with self.assertRaises(tipo), b._abrir():
                raise erro
        with b._abrir() as c:
            c.execute("INSERT INTO geral VALUES ('dados', '@outra', 99, '{}')")
        self.assertRaisesRegex(ValueError, "não conhece", b.ler, "dados")
        with b._abrir() as c:
            c.execute("UPDATE meta SET valor = '2' WHERE chave = 'formato'")
        self.assertRaisesRegex(ValueError, "formato", self.novo().ler, "dados")

    def test_o_arquivo_que_some_na_hora_de_abrir_nao_vira_um_vazio(self):
        b = self.novo()
        b.gravar("dados", DE_TUDO)
        os.remove(b.arquivo)
        with mock.patch.object(database.os.path, "exists", return_value=True):
            self.assertRaises(OSError, b.ler, "dados")
        self.assertFalse(self.tem("casa.db"))

    def test_uma_pasta_com_acento_espaco_e_sinais(self):
        self.pasta = os.path.join(self.pasta, "Pão & café #1 100%")
        self.novo().gravar("dados", DE_TUDO)
        self.assertEqual((self.novo().ler("dados")["rev"], os.listdir(self.pasta)), (12, ["casa.db"]))

    def test_nomes_que_nao_servem(self):
        for docs, visoes in (({"d": {"arquivo": "a", "listas": {"x": "meta"}, "principal": True}}, {}), ({"d": {"arquivo": "a", "listas": {"x": "t", "y": "t"}, "principal": True}}, {}),
                             (DOCS, {"itens": "SELECT 1"})):
            self.assertRaises(ValueError, self.novo, docs=docs, visoes=visoes)

    # estragou
    def test_repor_so_refaz_o_que_esta_ruim(self):
        b = self.novo()
        b.repor("dados", DE_TUDO)
        b.copia_do_dia()
        b.gravar("extra", {"linhas": ["de hoje"]})
        b.repor("dados", dict(DE_TUDO, rev=50))
        self.assertEqual((b.ler("dados")["rev"], b.ler("extra")), (50, {"linhas": ["de hoje"]}), "o banco bom não volta à cópia do dia")
        with mock.patch.object(b, "ler", side_effect=OSError("cartão")), self.assertRaises(OSError):
            b.repor("dados", DE_TUDO)
        b.apagar("dados")
        b.repor("dados", dict(DE_TUDO, rev=51))
        self.assertEqual((b.ler("dados")["rev"], b.existe("extra")), (51, True))
        with open(b.arquivo, "wb") as f:
            f.write(b"lixo" * 500)
        b.repor("dados", dict(DE_TUDO, rev=60))
        self.assertEqual((b.ler("dados")["rev"], b.existe("extra")), (60, False))

    def estraga_um(self, b, tabela):
        """Um pedaço do banco com defeito: a tabela perde uma coluna, e o resto continua abrindo."""
        with contextlib.closing(sqlite3.connect(b.arquivo)) as c, c:
            c.execute(f"ALTER TABLE {tabela} RENAME COLUMN dados TO outra")

    def test_repor_leva_os_outros_que_ainda_abrem(self):
        b = self.novo()
        b.gravar("dados", DE_TUDO)
        b.gravar("extra", {"linhas": [{"x": 1}]})
        self.estraga_um(b, "itens")
        b.repor("dados", dict(DE_TUDO, rev=70))
        self.assertEqual((b.ler("dados")["rev"], b.ler("extra"), b.conferir()), (70, {"linhas": [{"x": 1}]}, ""))
        b.copia_do_dia()
        b.gravar("extra", {"linhas": [{"x": 2}]})
        self.estraga_um(b, "extra_linhas")
        b.repor("dados", dict(DE_TUDO, rev=71))
        self.assertEqual(b.ler("dados")["rev"], 71, "o documento de agora abre: o banco não é refeito por causa do outro")
        with mock.patch.object(b, "conferir", side_effect=lambda arq=None, real=b.conferir: real(arq) if arq else "estragado"):
            b.repor("dados", dict(DE_TUDO, rev=72))
        self.assertEqual((b.ler("dados")["rev"], b.ler("extra")), (72, {"linhas": [{"x": 1}]}), "o que não abre fica como na cópia do dia")

    def test_repor_sem_espaco_deixa_o_ruim_no_lugar(self):
        b = self.novo()
        escreve(self.pasta, "casa.db", "o cartão com defeito")
        with mock.patch.object(b, "_por", side_effect=OSError("disk is full")), self.assertRaises(OSError):
            b.repor("dados", DE_TUDO)
        with open(b.arquivo, encoding="utf-8") as f:
            self.assertEqual(f.read(), "o cartão com defeito", "reiniciar não pode abrir uma casa nova")
        b.repor("dados", DE_TUDO)
        self.assertEqual(self.novo().ler("dados")["rev"], 12)

    def test_a_copia_do_dia_e_o_refazer(self):
        b = self.novo()
        self.assertFalse(b.copia_do_dia(), "sem banco, nada")
        b.gravar("dados", DE_TUDO)
        self.assertEqual((b.copia_do_dia(), b.copia_do_dia(), b.conferir(b.copia)), (True, False, ""))
        b.gravar("extra", {"linhas": [1]})
        with open(b.arquivo, "wb") as f:
            f.write(b"lixo" * 500)
        self.assertRaises(ValueError, b.ler, "dados")
        self.assertTrue(b.conferir())
        self.assertFalse(b.copia_do_dia(horas=0), "a cópia boa não é trocada por uma ruim")
        self.assertTrue(b.refazer())
        self.assertEqual(b.ler("dados")["rev"], 12)
        self.assertFalse(b.existe("extra"), "o que veio depois da cópia não está nela")
        with open(b.copia, "wb") as f:
            f.write(b"lixo" * 500)
        self.assertEqual((b.copia_boa(), b.refazer(), b.existe("dados"), b.conferir()), ("", "", False, ""), "sem cópia boa, um banco vazio")
        for vazio in (b"", b"[1, 2]"):
            with open(b.arquivo, "wb") as f:
                f.write(vazio)
            self.assertRaises(ValueError, b.ler, "dados")

    def test_as_visoes(self):
        b = self.novo()
        b.gravar("dados", DE_TUDO)
        with b._abrir() as c:
            self.assertEqual(c.execute("SELECT nome, pronto FROM v_itens LIMIT 1").fetchone(), ("Pão de açúcar 🍞", 1))
        b = self.novo(visoes={"v_nomes": "SELECT id FROM itens"})
        b.ler("dados")
        with b._abrir() as c:
            self.assertEqual([v for (v,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'view'")], ["v_nomes"], "a definição nova troca as visões")
