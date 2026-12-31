"""As cores das pessoas e dos pets (people_colors.py, igual nos apps): o `pessoas` do integracao.json da
CronologIA, lido de novo quando o arquivo muda, e a pessoa achada pelo nome (inteiro, sem acento nem maiúsculas; senão, o
primeiro nome quando só uma pessoa o tem). Dados inventados."""
import json
import os
import tempfile
import time
import unittest

from shared import people_colors as P

ITEM_LIST = [{"nome": "Ana Souza", "pet": False, "cor": "rosa"}, {"nome": "Beto", "pet": False, "cor": "azul"},
         {"nome": "Rex", "pet": True, "cor": "ouro"}, {"nome": "Bia Lima", "pet": False, "cor": "verde"},
         {"nome": "Bia Rocha", "pet": False, "cor": "lilas"}]


class Read(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.file = os.path.join(self.folder, "integracao.json")
        P._read_data.update(arq=None, mtime=None, pessoas=[])

    def tearDown(self):
        for n in os.listdir(self.folder):
            os.unlink(os.path.join(self.folder, n))
        os.rmdir(self.folder)

    def writes(self, info):
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump(info, f)
        self.n = getattr(self, "n", 0) + 1  # cada gravação com outra hora: o disco pode guardar a hora em passos
        t = time.time() + self.n * 10
        os.utime(self.file, (t, t))

    def test_sem_arquivo_nada(self):
        self.assertEqual(P.read(self.file), [])
        self.assertEqual(P.read(None), [])

    def test_le_as_pessoas_e_os_pets(self):
        self.writes({"app": "cronologia", "pessoas": ITEM_LIST})
        self.assertEqual(P.read(self.file), ITEM_LIST)

    def test_o_nome_antigo_do_app_tambem_vale(self):
        self.writes({"app": "CronologIA", "pessoas": ITEM_LIST[:1]})
        self.assertEqual(P.read(self.file), ITEM_LIST[:1])

    def test_de_outro_app_ou_sem_o_campo_nada(self):
        for info in ({"app": "resolvia", "pessoas": ITEM_LIST}, {"app": "cronologia"}, {"app": "cronologia", "pessoas": "Ana"}, ["x"], "texto"):
            with self.subTest(info=info):
                P._read_data.update(arq=None, mtime=None, pessoas=[])
                self.writes(info)
                self.assertEqual(P.read(self.file), [])

    def test_arquivo_quebrado_nada(self):
        with open(self.file, "w", encoding="utf-8") as f:
            f.write("{quebrado")
        self.assertEqual(P.read(self.file), [])

    def test_so_entram_os_com_nome_e_cor_da_paleta(self):
        self.writes({"app": "cronologia", "pessoas": [{"nome": "  Ana   Souza ", "cor": "rosa", "pet": "sim"}, {"nome": "", "cor": "azul"},
                                                      {"nome": "Beto", "cor": "#ff0000"}, {"cor": "azul"}, "Carla", {"nome": 3, "cor": "azul"}]})
        self.assertEqual(P.read(self.file), [{"nome": "Ana Souza", "pet": False, "cor": "rosa"}])

    def test_le_de_novo_quando_o_arquivo_muda(self):
        self.writes({"app": "cronologia", "pessoas": ITEM_LIST[:1]})
        self.assertEqual(len(P.read(self.file)), 1)
        self.writes({"app": "cronologia", "pessoas": ITEM_LIST})
        self.assertEqual(len(P.read(self.file)), len(ITEM_LIST))

    def test_a_lista_devolvida_e_uma_copia(self):
        self.writes({"app": "cronologia", "pessoas": ITEM_LIST[:1]})
        P.read(self.file)[0]["cor"] = "verde"
        self.assertEqual(P.read(self.file)[0]["cor"], "rosa")


class ColorOf(unittest.TestCase):
    def test_nome_inteiro_sem_acento_nem_maiusculas(self):
        self.assertEqual(P.color_of("ANA  SOUZA", ITEM_LIST), "rosa")
        self.assertEqual(P.color_of("Âna Souzá", ITEM_LIST), "rosa")

    def test_primeiro_nome_quando_so_um_tem(self):
        self.assertEqual(P.color_of("Ana", ITEM_LIST), "rosa")
        self.assertEqual(P.color_of("Beto Alves", ITEM_LIST), "azul")

    def test_primeiro_nome_de_dois_fica_sem_cor(self):
        self.assertEqual(P.color_of("Bia", ITEM_LIST), "")
        self.assertEqual(P.color_of("Bia Lima", ITEM_LIST), "verde")

    def test_o_pet_tambem(self):
        self.assertEqual(P.color_of("rex", ITEM_LIST), "ouro")

    def test_sem_nome_ou_sem_ninguem_sem_cor(self):
        for n in ("", None, "   ", "Carla"):
            with self.subTest(n=n):
                self.assertEqual(P.color_of(n, ITEM_LIST), "")
        self.assertEqual(P.color_of("Ana", []), "")

    def test_cor_fora_da_paleta_na_lista_nao_vale(self):
        self.assertEqual(P.color_of("Ana", [{"nome": "Ana", "cor": "roxo"}]), "")
        self.assertEqual(P.color_of("Ana Lima", [{"nome": "Ana", "cor": "roxo"}]), "")

    def test_a_pessoa_escrita(self):
        house = [{"id": "person.ana_souza", "nome": "Ana Souza"}, {"id": "person.bia_lima", "nome": "Bia Lima"}, {"id": "person.bia_sol", "nome": "Bia Sol"}]
        found = lambda name: (P.written(name, house) or {}).get("id")  # noqa: E731
        self.assertEqual([found(n) for n in ("ana", "Aná  souza", "BIA SOL", "person.bia_lima")], ["person.ana_souza", "person.ana_souza", "person.bia_sol", "person.bia_lima"])
        self.assertEqual([found(n) for n in ("Ana Lima", "Carla", "", None)], [None] * 4, "outro sobrenome é outra pessoa")
        with self.assertRaisesRegex(ValueError, "Há mais de uma pessoa com o nome Bia: Bia Lima, Bia Sol"):
            found("Bia")
        self.assertEqual(P.written("Bia", [*house, {"id": "person.bia", "nome": "Bia"}])["id"], "person.bia", "o nome inteiro vale antes")

    def test_cores_de_varios_nomes(self):
        self.assertEqual(P.colors_of(["Ana", "Bia", "Rex", "Carla"], ITEM_LIST), {"Ana": "rosa", "Rex": "ouro"})
        self.assertEqual(P.colors_of(None, ITEM_LIST), {})
