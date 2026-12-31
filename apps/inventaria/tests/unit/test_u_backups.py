"""Backups na pasta share e versões anteriores.

backups_list (ordem, só .zip do app, tamanho e data), create_backup (nome, conteúdo, share indisponível), share_available, safety_backup (a cópia
antes de importar ou restaurar), restore_backup (nomes ruins, inexistente, backup corrompido) e restaurar uma versão anterior pela função da rota
(r_history_restore). A lista das versões (history_list) e as cópias automáticas estão em test_u_store.py. Ficam os 10 últimos do Criar backup, e o
Criar backup sozinho, um por semana."""
import io
import json
import os
import re
import shutil
import tempfile
import threading
import time
import unittest
import zipfile
from datetime import datetime
import unittest.mock as mock

from _boot import UnitBase, helpers, server as S

ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}")


class Response:
    """Um pedido de mentira para chamar as funções das rotas direto; guarda o que seria enviado ao navegador."""
    submit = S.Handler.submit
    send_bytes = S.Handler.send_bytes
    send_json = S.Handler.send_json

    def __init__(self, body=None, command="POST"):
        self.body, self.command = body or {}, command
        self.status, self.headers, self.wfile = None, {}, io.BytesIO()

    def read_body(self):
        return self.body

    def send_response(self, status):
        self.status = status

    def send_header(self, k, v):
        self.headers[k] = v

    def end_headers(self):
        pass

    def json(self):
        return json.loads(self.wfile.getvalue())


def home_backup(**extra) -> bytes:
    """Um backup como o app faz, da casa de teste (com mais arquivos, se pedir)."""
    files = {"inventario.json": json.dumps(helpers.fixture_data()), "photos/sala-1.jpg": helpers.fixture_photo("sala-1.jpg")}
    files.update(extra)
    return helpers.zip_bytes(files)


def in_share(name, content=b"", when=None) -> str:
    p = helpers.write_file(os.path.join(S.SHARE_DIR, name), content)
    if when is not None:
        os.utime(p, (when, when))
    return p


def zips_in_share():
    return sorted(n for n in os.listdir(S.SHARE_DIR) if n.endswith(".zip"))


def date_of(path) -> str:
    return datetime.fromtimestamp(os.path.getmtime(path)).astimezone().isoformat(timespec="seconds")


class BackupList(UnitBase):
    def test_mais_novo_primeiro(self):
        t = time.time()
        in_share("a.zip", home_backup(), t - 3000)
        in_share("b.zip", home_backup(), t - 1000)
        in_share("c.zip", home_backup(), t - 2000)
        self.assertEqual([b["name"] for b in S.backups_list()], ["b.zip", "c.zip", "a.zip"])

    def test_so_entram_zip_com_nome_aceito(self):
        in_share("inventario-2026-01-02-0304.zip", home_backup())
        for other in ("leia.txt", ".oculto.zip", ".inventario-2026-01-02-0305.zip.tmp", "integracao.json", "parte.zip.part"):
            in_share(other, b"x")
        self.assertEqual([b["name"] for b in S.backups_list()], ["inventario-2026-01-02-0304.zip"],
                         "nem o .tmp de um backup sendo gravado, nem o integracao.json dos outros apps")

    def test_tamanho_e_data_do_arquivo(self):
        p = in_share("x.zip", home_backup(), time.time() - 600)
        b = S.backups_list()[0]
        self.assertEqual(b["size"], os.path.getsize(p))
        self.assertRegex(b["date"], ISO_DATE, "data com o fuso, como 2026-11-02T10:00:00-03:00")
        self.assertEqual(b["date"], date_of(p))

    def test_sem_a_pasta_inventario_a_lista_fica_vazia(self):
        shutil.rmtree(S.SHARE_DIR)
        self.assertTrue(S.share_available(), "a share existe; só falta a pasta do app")
        self.assertEqual(S.backups_list(), [])

    def test_a_pasta_que_nao_abre(self):
        """O Ver backups diz que não leu a pasta, em vez de uma lista vazia; quem só conta (o Criar backup sozinho) segue."""
        with mock.patch.object(S.os, "listdir", side_effect=PermissionError(13, "sem acesso")):
            self.assertEqual(S.backups_list(), [])
            self.assertApiError(500, S.backups_list, True, msg_part="Não consegui ler a pasta dos backups. Tente de novo.")
            self.assertApiError(500, S.r_backups, Response(), {}, msg_part="Tente de novo.")
        for error in (FileNotFoundError(2, "x"), NotADirectoryError(20, "x")):
            with self.subTest(erro=error), mock.patch.object(S.os, "listdir", side_effect=error):
                self.assertEqual(S.backups_list(notifies=True), [], "sem a pasta, sem backups")

    def test_copias_de_seguranca_aparecem_na_lista(self):
        safety = S.safety_backup("antes-de-importar")
        self.assertIn(safety["name"], [b["name"] for b in S.backups_list()], "dá para voltar ao que era antes de importar")

    def test_backup_com_espaco_ou_parenteses_no_nome_aparece_na_lista(self):
        names = ["inventario-2026-11-02-1200 (1).zip", "inventario - Cópia.zip"]
        for n in names:
            in_share(n, home_backup())
        self.assertEqual(sorted(b["name"] for b in S.backups_list()), sorted(names))
        self.assertIsNotNone(S.restore_backup(names[0]))


class CreateBackup(UnitBase):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(S, "stamp", return_value="2026-03-04-0506")
        p.start()
        self.addCleanup(p.stop)

    def test_nome_leva_a_data_e_a_hora(self):
        self.assertEqual(S.create_backup()["name"], "inventario-2026-03-04-0506.zip")

    def test_no_mesmo_minuto_ganha_um_numero(self):
        names = [S.create_backup()["name"] for _ in range(3)]
        self.assertEqual(names, ["inventario-2026-03-04-0506.zip", "inventario-2026-03-04-0506-2.zip", "inventario-2026-03-04-0506-3.zip"])

    def test_prefixo_da_copia_de_seguranca(self):
        self.assertEqual(S.create_backup("antes-de-importar")["name"], "antes-de-importar-2026-03-04-0506.zip")

    def test_conteudo_e_o_inventario_atual(self):
        self.store.create_room({"name": "Garagem"})
        b = S.create_backup()
        with zipfile.ZipFile(os.path.join(S.SHARE_DIR, b["name"])) as z:
            d = json.loads(z.read("inventario.json"))
            names = set(z.namelist())
        self.assertIn("garagem", [r["id"] for r in d["rooms"]])
        self.assertEqual(len(d["items"]), 38)
        self.assertLessEqual({"inventario.csv", "README.txt", "photos/sala-1.jpg", "thumbs/sala-1.jpg"}, names)

    def test_devolve_o_mesmo_que_a_lista_mostra(self):
        b = S.create_backup()
        self.assertEqual(b, next(x for x in S.backups_list() if x["name"] == b["name"]))
        self.assertEqual(b["size"], os.path.getsize(os.path.join(S.SHARE_DIR, b["name"])))

    def test_cria_a_pasta_inventario_se_faltar(self):
        shutil.rmtree(S.SHARE_DIR)
        b = S.create_backup()
        self.assertTrue(os.path.isfile(os.path.join(S.SHARE_DIR, b["name"])))

    def test_backup_que_falha_no_meio_nao_deixa_temporario(self):
        with mock.patch.object(S, "write_zip", side_effect=OSError("disco cheio")), self.assertLogs("inventaria", "WARNING"):
            e = self.assertApiError(500, S.create_backup)  # O texto da família, o detalhe vai para o registro
        self.assertIn("Confira se há espaço livre", e.msg)
        self.assertEqual(os.listdir(S.SHARE_DIR), [])


class ShareFolder(UnitBase):
    def base(self):
        d = tempfile.mkdtemp(prefix="inventaria-share-")
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        return d

    def test_basta_existir_a_pasta_share(self):
        d = self.base()
        os.makedirs(os.path.join(d, "share"))
        with mock.patch.object(S, "SHARE_DIR", os.path.join(d, "share", "inventario")):
            self.assertTrue(S.share_available(), "share/inventario é criada no primeiro backup")
        with mock.patch.object(S, "SHARE_DIR", os.path.join(d, "sem-share", "inventario")):
            self.assertFalse(S.share_available())

    def test_barra_no_fim_do_caminho_nao_atrapalha(self):
        d = self.base()
        os.makedirs(os.path.join(d, "share"))
        with mock.patch.object(S, "SHARE_DIR", os.path.join(d, "share", "inventario") + "/"):
            self.assertTrue(S.share_available())
        with mock.patch.object(S, "SHARE_DIR", os.path.join(d, "sem-share", "inventario") + "/"):
            self.assertFalse(S.share_available())


class SafetyBackup(UnitBase):
    def test_guarda_um_zip_na_share_com_o_prefixo(self):
        safety = S.safety_backup("antes-de-importar")
        self.assertTrue(safety["name"].startswith("antes-de-importar-"))
        with zipfile.ZipFile(os.path.join(S.SHARE_DIR, safety["name"])) as z:
            self.assertEqual(len(json.loads(z.read("inventario.json"))["items"]), 38)

    def test_antes_de_importar_guarda_versao_com_motivo_import(self):
        S.safety_backup("antes-de-importar")
        v = self.store.history_list()[0]
        self.assertEqual((v["reason"], v["items"], v["rooms"]), ("import", 38, 6))

    def test_antes_de_restaurar_guarda_versao_com_motivo_restore(self):
        S.safety_backup("antes-de-restaurar")
        self.assertEqual(self.store.history_list()[0]["reason"], "restore")

    def test_casa_vazia_nao_gera_zip(self):
        self.store.data["rooms"], self.store.data["items"] = [], []
        self.store.save()
        self.assertIsNone(S.safety_backup("antes-de-importar"))
        self.assertEqual(zips_in_share(), [], "não há o que guardar")

    def test_sem_share_nao_da_erro_e_guarda_a_versao(self):
        with mock.patch.object(S, "SHARE_DIR", os.path.join(__file__, "share", "inventario")):
            self.assertIsNone(S.safety_backup("antes-de-importar"))
        self.assertEqual(self.store.history_list()[0]["reason"], "import", "a versão anterior continua garantindo o desfazer")


class RestoreBackup(UnitBase):
    def test_nomes_ocultos_absolutos_ou_compridos_sao_recusados(self):
        for bad in (".oculto.zip", "/tmp/x.zip", "..\\x.zip", "a\\b.zip", "a" * 152 + ".zip", "x.zip\n", "x.zip/"):
            with self.subTest(ruim=bad):
                self.assertApiError(400, S.restore_backup, bad, msg_part="Nome de backup inválido")

    def test_pasta_com_nome_de_zip_nao_e_backup(self):
        os.makedirs(os.path.join(S.SHARE_DIR, "pasta.zip"))
        self.assertApiError(404, S.restore_backup, "pasta.zip", msg_part="share/inventario")

    def test_arquivo_que_nao_e_zip_nao_muda_nada(self):
        in_share("falso.zip", "isto não é um zip")
        rev = self.store.data["rev"]
        self.assertApiError(400, S.restore_backup, "falso.zip", msg_part="incompleto ou não é um backup")
        self.assertEqual(self.store.data["rev"], rev)
        self.assertEqual(zips_in_share(), ["falso.zip"], "nem cópia de segurança")

    def test_zip_cortado_ao_meio_e_recusado(self):
        integer = home_backup()
        in_share("cortado.zip", integer[: len(integer) // 2])
        rev = self.store.data["rev"]
        self.assertApiError(400, S.restore_backup, "cortado.zip")
        self.assertEqual(self.store.data["rev"], rev)

    def test_inventario_corrompido_nao_traz_fotos_nem_faz_copia(self):
        in_share("ruim.zip", helpers.zip_bytes({"inventario.json": '{"rooms": [', "photos/nova.jpg": helpers.jpeg()}))
        self.assertApiError(400, S.restore_backup, "ruim.zip", msg_part="danificado")
        self.assertFalse(S.photo_exists("nova.jpg"))
        self.assertEqual(zips_in_share(), ["ruim.zip"])
        self.assertEqual(self.store.history_list(), [])
        self.assertEqual(len(self.store.data["items"]), 38)

    def test_backup_so_de_fotos_acrescenta_sem_trocar_os_itens(self):
        in_share("parte-2.zip", helpers.zip_bytes({"photos/parte2.jpg": helpers.jpeg(), "thumbs/parte2.jpg": helpers.jpeg()}))
        rev = self.store.data["rev"]
        self.assertIsNone(S.restore_backup("parte-2.zip"), "sem troca, sem cópia de segurança")
        self.assertTrue(S.photo_exists("parte2.jpg"))
        self.assertEqual(self.store.data["rev"], rev)

    def test_categorias_voltam_com_o_backup(self):
        self.store.create_cat({"name": "Ferramentas"})
        b = S.create_backup()
        self.store.delete_cat("ferramentas")
        S.restore_backup(b["name"])
        self.assertIn("Ferramentas", [c["name"] for c in self.store.cats()])

    def test_guarda_a_casa_de_antes_como_versao_restore(self):
        b = S.create_backup()
        self.store.create_room({"name": "Garagem"})
        S.restore_backup(b["name"])
        v = self.store.history_list()[0]
        self.assertEqual((v["reason"], v["rooms"]), ("restore", 7))
        self.assertEqual(len(self.store.data["rooms"]), 6)

    def test_foto_corrompida_no_backup_nao_vira_erro_interno(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
            z.writestr("inventario.json", json.dumps(helpers.fixture_data()))
            z.writestr("photos/estragada.jpg", b"\xff\xd8" + b"A" * 200)
        raw = bytearray(buf.getvalue())
        raw[raw.find(b"A" * 200) + 10] = ord("B")
        in_share("estragado.zip", bytes(raw))
        try:
            S.restore_backup("estragado.zip")
        except S.ApiError as e:
            self.assertEqual(e.status, 400, e.msg)
        self.assertEqual([n for n in os.listdir(S.PHOTOS_DIR) if n.endswith(".tmp")], [])


class Versions(UnitBase):
    def version(self, name, data) -> str:
        p = os.path.join(S.HISTORY_DIR, name)
        if isinstance(data, dict):
            S.write_json_atomic(p, data)
        else:
            helpers.write_file(p, data)
        return p

    def only_two_theaters(self) -> dict:
        d = helpers.fixture_data()
        d["rooms"] = [r for r in d["rooms"] if r["id"] in ("sala", "cozinha")]
        d["items"] = [i for i in d["items"] if i["room"] in ("sala", "cozinha")]
        return d

    def restore(self, name):
        h = Response({"name": name})
        S.r_history_restore(h, query={})
        return h

    def test_restaurar_versao_com_nome_invalido(self):
        for bad in ("../inventario.json", "motivos.json", "", None, "inventario-2026-01-01.json", "inventario-20260101-120000.json/"):
            with self.subTest(ruim=bad):
                self.assertApiError(400, self.restore, bad, msg_part="Versão inválida")

    def test_restaurar_versao_que_nao_existe(self):
        self.assertApiError(404, self.restore, "inventario-20200101-000000.json", msg_part="não encontrada")

    def test_restaurar_versao_volta_o_inventario(self):
        self.version("inventario-20260101-120000.json", self.only_two_theaters())
        rev = self.store.data["rev"]
        h = self.restore("inventario-20260101-120000.json")
        self.assertEqual(h.status, 200)
        self.assertEqual([r["id"] for r in self.store.data["rooms"]], ["sala", "cozinha"])
        self.assertEqual(len(self.store.data["items"]), 19)
        resp = h.json()
        self.assertEqual(resp, {"ok": True, "rev": self.store.data["rev"]})
        self.assertGreater(resp["rev"], rev, "a revisão sobe, e os outros aparelhos recarregam")

    def test_restaurar_versao_guarda_a_atual_antes(self):
        self.version("inventario-20260101-120000.json", self.only_two_theaters())
        self.restore("inventario-20260101-120000.json")
        v = self.store.history_list()[0]
        self.assertEqual((v["reason"], v["rooms"], v["items"]), ("restore", 6, 38), "dá para desfazer a restauração")

    def test_restauracao_fica_gravada_no_disco(self):
        self.version("inventario-20260101-120000.json", self.only_two_theaters())
        self.restore("inventario-20260101-120000.json")
        st = S.Store()
        st.load()
        self.assertEqual([r["id"] for r in st.data["rooms"]], ["sala", "cozinha"], "continua assim depois de reiniciar o app")

    def test_restaurar_versao_que_nao_e_inventario(self):
        self.version("inventario-20260101-120000.json", {"rooms": "nada"})
        self.assertApiError(400, self.restore, "inventario-20260101-120000.json", msg_part="não é um backup do InventarIA")
        self.assertEqual(len(self.store.data["items"]), 38)

    def test_restaurar_versao_corrompida_responde_erro_claro(self):
        self.version("inventario-20260101-120000.json", '{"rooms": [')
        try:
            self.restore("inventario-20260101-120000.json")
        except S.ApiError as e:
            self.assertIn(e.status, (400, 404), e.msg)
        else:
            self.fail("uma versão corrompida não pode ser restaurada")
        self.assertEqual(len(self.store.data["items"]), 38)


class LastTenStay(UnitBase):
    """Só os que o Criar backup fez, contando o novo."""

    def stale_list(self, n, end=None):
        """n backups do app, um por dia, do mais velho ao mais novo (o último em fim)."""
        end = int(time.time()) - 3600 if end is None else end
        out = [f"inventario-2026-01-{k + 1:02d}-0900.zip" for k in range(n)]
        for k, name in enumerate(out):
            in_share(name, b"x", end - 86400 * (n - 1 - k))
        return out

    def test_do_decimo_primeiro_em_diante_sai_o_mais_velho(self):
        stale_list = self.stale_list(9)
        nine = S.create_backup()["name"]
        self.assertEqual(zips_in_share(), sorted(stale_list + [nine]), "com 10, nenhum sai")
        ten = S.create_backup()["name"]
        self.assertEqual(zips_in_share(), sorted(stale_list[1:] + [nine, ten]), "o mais velho sai, e continuam 10")

    def test_o_que_enchia_a_pasta_antes_sai_de_uma_vez(self):
        stale_list = self.stale_list(25)
        new_item = S.create_backup()["name"]
        self.assertEqual(zips_in_share(), sorted(stale_list[-9:] + [new_item]))

    def test_as_copias_de_antes_e_os_que_a_pessoa_pos_ficam(self):
        stale_list, t = self.stale_list(12), time.time() - 900 * 86400
        they_stay = ["antes-de-importar-2025-01-01-0900.zip", "antes-de-restaurar-2025-01-01-0900-2.zip", "minha-casa.zip",
                 "inventario-2025-01-01-0900 (1).zip", "inventario-antigo.zip"]
        for n in they_stay:
            in_share(n, b"x", t)
        new_item = S.create_backup()["name"]
        self.assertEqual(zips_in_share(), sorted(they_stay + stale_list[-9:] + [new_item]))

    def test_a_copia_de_antes_de_importar_nao_apaga_nenhum(self):
        stale_list = self.stale_list(12)
        safety = S.safety_backup("antes-de-importar")["name"]
        self.assertEqual(zips_in_share(), sorted(stale_list + [safety]))

    def test_o_novo_fica_mesmo_com_os_outros_no_futuro(self):
        stale_list = self.stale_list(12, int(time.time()) + 400 * 86400)  # o relógio estava adiantado quando os fez
        new_item = S.create_backup()["name"]
        self.assertEqual(zips_in_share(), sorted(stale_list[-9:] + [new_item]))

    def test_um_velho_que_nao_sai_nao_estraga_o_novo(self):
        stale_list = self.stale_list(10)
        with mock.patch.object(S.os, "unlink", side_effect=PermissionError("em uso")), self.assertLogs("inventaria", "WARNING") as reg:
            new_item = S.create_backup()
        self.assertIn(new_item["name"], zips_in_share())
        self.assertIn(stale_list[0], reg.output[0], "o registro diz qual ficou")
        S.create_backup()
        self.assertNotIn(stale_list[0], zips_in_share(), "sai no próximo")

    def test_um_que_sai_no_meio_da_lista_nao_e_erro(self):
        self.stale_list(2)
        with mock.patch.object(S.os.path, "getsize", side_effect=[FileNotFoundError("saiu"), 1]):
            self.assertEqual(len(S.backups_list()), 1)


class CreateBackupAuto(UnitBase):
    """Criar backup sozinho: ligado de início, um por semana, o mesmo arquivo do Criar backup."""
    T0 = 1_780_000_000  # uma hora qualquer, fixa: os testes não dependem do relógio
    WEEK = 7 * 86400

    def setUp(self):
        super().setUp()
        self.o_disco = mock.patch.object(S, "free_space", return_value=50 * 10**9)  # nem do disco deste computador
        self.free = self.o_disco.start()
        self.addCleanup(self.o_disco.stop)

    def test_ligado_de_inicio_e_so_o_desligado_fica_gravado(self):
        self.assertTrue(S.backup_auto())
        self.assertNotIn("backup_auto", self.store.settings, "uma casa nova não grava nada")
        S.apply_settings({"backup_auto": False})
        st = S.Store()
        st.load()
        self.assertIs(st.settings["backup_auto"], False, "o desligado continua depois de reiniciar o app")
        self.assertFalse(S.backup_auto())
        with mock.patch.object(S, "backup_look"):
            S.apply_settings({"backup_auto": True})
        self.assertNotIn("backup_auto", self.store.settings, "ligado de novo, como uma casa nova")
        self.assertApiError(400, S.apply_settings, {"backup_auto": "sim"})

    def test_ligar_ja_olha_se_falta_o_da_semana(self):
        looked = threading.Event()
        with mock.patch.object(S, "backup_look", side_effect=looked.set):
            S.apply_settings({"backup_auto": False})
            self.assertFalse(looked.is_set(), "desligar não olha")
            S.apply_settings({"backup_auto": True})
            self.assertTrue(looked.wait(10), "sem esperar a próxima hora")

    def test_falta_quando_o_ultimo_tem_sete_dias(self):
        self.assertTrue(S.backup_missing(self.T0), "nenhum backup")
        in_share("inventario-2026-05-28-2026.zip", b"x", self.T0)
        self.assertFalse(S.backup_missing(self.T0 + self.WEEK - 1))
        self.assertTrue(S.backup_missing(self.T0 + self.WEEK))
        self.assertTrue(S.backup_missing(self.T0 - 400 * 86400), "um com a data no futuro (o relógio estava adiantado) não conta")

    def test_a_copia_de_antes_e_o_zip_de_fora_nao_contam_como_o_da_semana(self):
        for n in ("antes-de-importar-2026-05-28-2026.zip", "minha-casa.zip"):
            in_share(n, b"x", self.T0)
        self.assertTrue(S.backup_missing(self.T0 + 60))

    def test_cria_o_da_semana_uma_vez(self):
        new_item = S.auto_backup()
        self.assertRegex(new_item["name"], r"^inventario-\d{4}-\d{2}-\d{2}-\d{4}\.zip$", "o mesmo arquivo do Criar backup")
        self.assertIsNone(S.auto_backup())
        self.assertEqual(zips_in_share(), [new_item["name"]])
        self.assertIsNotNone(S.auto_backup(time.time() + self.WEEK + 60), "na outra semana, mais um")

    def test_o_criado_na_mao_vale_como_o_da_semana(self):
        S.create_backup()
        self.assertIsNone(S.auto_backup())

    def test_desligado_estragado_vazio_ou_sem_a_pasta_nao_cria(self):
        for why, swap in (("desligado", mock.patch.dict(self.store.settings, {"backup_auto": False})),
                              ("os dados não abriram", mock.patch.object(self.store, "bad", True)),
                              ("a casa vazia", mock.patch.object(self.store, "has_data", return_value=False)),
                              ("sem a pasta share", mock.patch.object(S, "SHARE_DIR", os.path.join(S.SHARE_DIR, "nao-existe", "inventario"))),
                              ("a pasta share não deixa gravar", mock.patch.object(S.os, "access", return_value=False))):
            with self.subTest(why), swap:
                self.assertIsNone(S.auto_backup())
        self.assertEqual(zips_in_share(), [])
        shutil.rmtree(S.SHARE_DIR)
        self.assertIsNotNone(S.auto_backup(), "a share/inventario é criada no primeiro")

    def test_com_menos_de_2_gb_livres_espera_e_o_botao_continua(self):
        self.free.return_value = 2 * 10**9 - 1
        self.assertTrue(S.without_space())
        with self.assertLogs("inventaria", "WARNING") as reg:
            self.assertIsNone(S.auto_backup())
        self.assertIn("falta espaço livre", reg.output[0])
        self.assertEqual(zips_in_share(), [])
        done = S.create_backup()
        self.assertEqual(zips_in_share(), [done["name"]], "o Criar backup do botão continua valendo")
        self.free.return_value = 2 * 10**9
        self.assertFalse(S.without_space())
        self.assertIsNotNone(S.auto_backup(time.time() + self.WEEK + 60), "com espaço de novo, cria")

    def test_a_lista_dos_backups_diz_que_falta_espaco(self):
        def item_list():
            h = Response(command="GET")
            S.r_backups(h, {})
            return h.json()
        self.assertNotIn("sem_espaco", item_list())
        self.free.return_value = 2 * 10**9 - 1
        self.assertIs(item_list()["sem_espaco"], True)
        self.assertIs(item_list()["available"], True, "a pasta continua valendo: o Criar backup não desliga")

    def test_sem_falta_o_disco_cheio_nao_enche_o_registro(self):
        self.free.return_value = 0
        S.create_backup()
        with self.assertNoLogs("inventaria", "WARNING"):
            self.assertIsNone(S.auto_backup(), "o da semana já foi criado")

    def test_o_espaco_livre_e_o_da_pasta_share(self):
        self.free.side_effect = OSError("não sei dizer")
        self.assertFalse(S.without_space(), "sem como perguntar, vale como tem espaço")
        self.assertIsNotNone(S.auto_backup())
        self.o_disco.stop()
        with mock.patch.object(S.shutil, "disk_usage", return_value=mock.Mock(free=123)) as disco:
            self.assertEqual(S.free_space(), 123)
            disco.assert_called_once_with(S.SHARE_DIR)
            shutil.rmtree(S.SHARE_DIR)
            S.free_space()
            self.assertEqual(disco.call_args.args, (os.path.dirname(S.SHARE_DIR),), "antes do primeiro backup, a share")

    def test_dois_ao_mesmo_tempo_viram_um(self):
        inside, follows, write_out, done = threading.Event(), threading.Event(), S.write_zip, []

        def slowly(f):
            inside.set()
            follows.wait(10)
            return write_out(f)
        with mock.patch.object(S, "write_zip", side_effect=slowly):
            ts = [threading.Thread(target=lambda: done.append(S.auto_backup())) for _ in range(2)]
            ts[0].start()
            self.assertTrue(inside.wait(10))
            ts[1].start()
            follows.set()
            for t in ts:
                t.join(20)
        self.assertEqual(len([x for x in done if x]), 1)
        self.assertEqual(len(zips_in_share()), 1)

    def test_um_erro_fica_no_registro_e_nao_para_o_laco(self):
        for error, level, says in ((S.ApiError(500, S.NO_SHARE), "WARNING", S.NO_SHARE), (ValueError("ops"), "ERROR", "Backup sozinho")):
            with mock.patch.object(S, "auto_backup", side_effect=error), self.assertLogs("inventaria", level) as reg:
                S.backup_look()
            self.assertIn(says, reg.output[0])

    def test_o_laco_olha_um_minuto_depois_de_abrir_e_de_hora_em_hora(self):
        class End(Exception):
            pass
        sleeps = []

        def snooze(s):
            sleeps.append(s)
            if len(sleeps) == 3:
                raise End
        with mock.patch.object(S.time, "sleep", side_effect=snooze), mock.patch.object(S, "backup_look") as look_at, self.assertRaises(End):
            S.backup_loop()
        self.assertEqual((sleeps, look_at.call_count), ([S.BACKUP_WAIT, 3600, 3600], 2))
        self.assertEqual(S.BACKUP_WAIT, 60)


if __name__ == "__main__":
    unittest.main()
