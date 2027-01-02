"""Configurações › Dados: o .zip com tudo de /data, o backup na pasta share, importar, as versões anteriores e o Começar do zero."""
import base64
import io
import json
import os
import shutil
import tempfile
import unittest
import zipfile
import unittest.mock as mock

import urllib.request

from tests import base as T
from tests.base import says_who_manages, via_panel, remove
from tests.test_rounds import Base, S
from data import tables

D = S.backups


def write(folder, name, content):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
        json.dump(content, f)


class TestZip(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def test_monta_confere_aplica_e_zera(self):
        write(self.dir, "config.json", {"token": "segredo-inventado", "cor": "azul"})
        write(self.dir, "conversas.json", {"tela": {}})
        write(self.dir, "lembrancas.json", {"lista": [{"id": "a", "texto": "Creme é Higiene"}]})
        write(self.dir, "outro.json", {"x": 1})
        z = D.build_zip(self.dir, "9.9.9", "2026-11-22T10:00:00-03:00")
        names = zipfile.ZipFile(io.BytesIO(z)).namelist()
        self.assertEqual(names, ["config.json", "conversas.json", "lembrancas.json", "correria.json"], "só o que é do app e existe")
        files, man = D.read_zip(z)
        self.assertEqual((man["app"], man["versao"], man["arquivos"]), ("correria", "9.9.9", ["config.json", "conversas.json", "lembrancas.json"]))
        self.assertEqual(json.loads(files["config.json"])["token"], "segredo-inventado", "a cópia inteira leva os segredos")
        # aplicar noutra pasta: grava o que veio e tira o que o backup não tem
        another = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, another, True)
        write(another, "rondas.json", {"historico": [1]})
        written = []
        D.apply(another, files, lambda c, t: (written.append(os.path.basename(c)), S.write_file(c, t)))
        self.assertEqual((written, sorted(os.listdir(another))), (["config.json", "conversas.json", "lembrancas.json"], ["config.json", "conversas.json", "lembrancas.json"]))
        D.reset(another)
        self.assertEqual(sorted(os.listdir(another)), ["config.json", "lembrancas.json"], "o Começar do zero deixa as configurações (e as lembranças de antes, que o servidor leva para a memória de todos)")

    def test_o_backup_feito_com_o_nome_errado_ainda_volta(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            for name, text in (("correria.json", '{"app": "correria"}'), ("config.json", "{}"), ("gov_mailbox.json", '{"on": true}')):
                z.writestr(name, text)
        self.assertEqual(D.read_zip(b.getvalue())[0], {"config.json": "{}", "emails_gov.json": '{"on": true}'})

    def test_o_que_nao_e_um_backup_e_recusado(self):
        def zip_up(**file_list):
            b = io.BytesIO()
            with zipfile.ZipFile(b, "w") as z:
                for n, t in file_list.items():
                    z.writestr(n.replace("_json", ".json"), t)
            return b.getvalue()
        man = json.dumps({"app": "correria"})
        for data, error in ((b"", "Escolha o arquivo do backup."), (b"isto nao e zip", "incompleto ou não é um backup"),
                            (zip_up(config_json="{}"), "não é um backup do CorrerIA"),
                            (zip_up(correria_json=json.dumps({"app": "gerencia"}), config_json="{}"), "não é um backup do CorrerIA"),
                            (zip_up(correria_json="[1]", config_json="{}"), "não é um backup do CorrerIA"),
                            (zip_up(correria_json=man, conversas_json="{}"), "incompleto ou não é um backup"),
                            (zip_up(correria_json=man, config_json="[1, 2]"), "O arquivo está danificado. Exporte de novo e tente outra vez."),
                            (zip_up(correria_json=man, config_json="{estragado"), "incompleto ou não é um backup")):
            with self.assertRaises(D.DataError) as cm:
                D.read_zip(data)
            self.assertIn(error, str(cm.exception))
        with mock.patch.object(D, "MAX_ZIP", 10), self.assertRaisesRegex(D.DataError, "passa de 0 MB, o máximo para importar"):
            D.read_zip(zip_up(correria_json=man, config_json="{}"))
        with mock.patch.object(D, "MAX_OPEN", 1), self.assertRaisesRegex(D.DataError, "passa de 0 MB, o máximo para importar"):
            D.read_zip(zip_up(correria_json=man, config_json="{}"))
        # Um .zip de poucos KB que abre em mais que isso, também no manifesto, é recusado sem abrir
        fat, limit = io.BytesIO(), 25 * 1024 * 1024
        with zipfile.ZipFile(fat, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(D.MANIFESTO, b" " * (limit + 1))
        self.assertLess(len(fat.getvalue()), 100_000)
        with mock.patch.object(D, "MAX_OPEN", limit), mock.patch.object(zipfile.ZipFile, "read", side_effect=AssertionError("abriu")), \
                self.assertRaisesRegex(D.DataError, "passa de 25 MB, o máximo para importar"):
            D.read_zip(fat.getvalue())
        # O backup que o próprio CorrerIA gravou volta de qualquer tamanho: anos de conversas passam do limite do que chega de fora
        with mock.patch.object(D, "MAX_ZIP", 10):
            self.assertEqual(list(D.read_zip(zip_up(correria_json=man, config_json="{}"), ours=True)[0]), ["config.json"])
        file_list, _ = D.read_zip(zip_up(correria_json=man, config_json="{}", intruso_json="{}"))
        self.assertEqual(list(file_list), ["config.json"], "um arquivo que não é do app fica de fora")

    def test_guardar_listar_e_abrir(self):
        folder = os.path.join(self.dir, "b")
        names = [D.stash(folder, b"zip%d" % i, 3, now=1795000000 + i * 60, reason="zero" if i == 4 else "") for i in range(5)]
        item_list = D.list_items(folder)
        self.assertEqual([x["nome"] for x in item_list], names[:0:-1], "ficam os 3 automáticos mais novos e a de antes, o mais novo primeiro")
        self.assertEqual((item_list[0]["motivo"], item_list[1]["motivo"], item_list[0]["tamanho"]), ("antes de começar do zero", "", 4))
        self.assertRegex(item_list[0]["em"], r"^2026-\d\d-\d\dT\d\d:\d\d:\d\d$")
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(oct(os.stat(os.path.join(folder, names[-1])).st_mode & 0o777), "0o600", "só do dono: leva o token e a chave")
        self.assertEqual(D.open_(folder, names[-1]), b"zip4")
        # a revisão: cada um grava no seu .tmp (dois ao mesmo tempo, no mesmo segundo, não se misturam)
        with mock.patch.object(D.os, "replace", wraps=os.replace) as swap:
            D.stash(folder, b"a", 3, now=1795000000 + 4 * 60, reason="zero")
            D.stash(folder, b"b", 3, now=1795000000 + 4 * 60, reason="zero")
        tmps = [c.args[0] for c in swap.call_args_list]
        self.assertNotEqual(tmps[0], tmps[1])
        self.assertTrue(all(t.endswith(".tmp") for t in tmps) and not any(n.endswith(".tmp") for n in os.listdir(folder)))
        self.assertEqual(D.open_(folder, names[-1]), b"b")
        open(os.path.join(folder, "estranho.zip"), "w").close()
        self.assertEqual(len(D.list_items(folder)), 4)
        for bad in ("../config.json", "estranho.zip", names[0], ""):
            with self.assertRaisesRegex(D.DataError, "Não achei esse backup"):
                D.open_(folder, bad)
        self.assertEqual(D.list_items(os.path.join(self.dir, "nao-existe")), [])
        # a revisão completa de 9/12: as automáticas não tiram as de antes, e as de antes ficam nas 3 mais novas delas
        folder = os.path.join(self.dir, "v")
        before = [D.stash(folder, b"x", 3, now=1795000000 + i, reason=m) for i, m in enumerate(("zero", "importar", "restaurar", "zero"))]
        autos = [D.stash(folder, b"x", 3, now=1795000100 + i) for i in range(5)]
        stayed = {x["nome"] for x in D.list_items(folder)}
        self.assertEqual(stayed, set(before[1:]) | set(autos[2:]))
        self.assertRegex(D.name_of_file(), r"^correria-\d{4}-\d\d-\d\d-\d{6}\.zip$")


class TestViaScreen(Base):
    def get_raw(self, full_path):
        with urllib.request.urlopen(urllib.request.Request(self.url + full_path, headers=self.HDR), timeout=10) as r:
            return r.status, dict(r.headers), r.read()

    def setUp(self):
        super().setUp()
        for folder in (S.BACKUPS_DIR, S.VERSIONS_DIR):
            shutil.rmtree(folder, True)
            self.addCleanup(shutil.rmtree, folder, True)
        self.addCleanup(lambda: [remove(a) for a in (S.ROUNDS_FILE, S.MINE_FILE)])
        self.addCleanup(S.build_rounds)
        S.ai_memory._STORED.clear()
        self.addCleanup(S.ai_memory._STORED.clear)
        import time
        S._auto_version["t"] = time.time()  # Nenhuma versão automática no meio do teste (o conjunto todo passa de 10 minutos)
        says_who_manages(self, S)

    def test_exportar_backup_importar_restaurar_e_zerar(self):
        S.save_config({"numero_id": "123456", "token": "token-inventado-1234", "segredo": "chave-inventada-5678"})
        S.remember("Creme é sempre Higiene")   # a Memória da IA é de todos os apps (na pasta share): não entra no arquivo daqui
        round_ = {"nome": "Garagem", "etapas": [{"de": "casa.item_novo"}]}
        S.edit_rounds({"acao": "salvar", "ronda": round_})
        # exportar: o .zip para baixar, com tudo
        st, hdr, body = self.get_raw("/api/dados/exportar")
        self.assertEqual((st, hdr["Content-Type"]), (200, "application/zip"))
        self.assertRegex(hdr["Content-Disposition"], r'^attachment; filename="correria-\d{4}-\d\d-\d\d-\d{6}\.zip"$')
        files, man = D.read_zip(body)
        self.assertEqual((man["versao"], json.loads(files["config.json"])["token"]), (S.VERSION, "token-inventado-1234"))
        self.assertNotIn("lembrancas.json", files)
        self.assertIn("Garagem", files["rondas_minhas.json"])
        # backup na pasta share
        self.assertEqual(self.j("/api/dados")[1], {"backups": [], "versoes": [], "ias_ficam": False, "tables": tables.for_screen()})
        st, r = self.j("/api/dados/backup", {})
        self.assertEqual((st, len(r["backups"]), r["versoes"]), (200, 1, []))
        self.assertTrue(os.path.exists(os.path.join(S.BACKUPS_DIR, r["backups"][0]["nome"])))
        backup = r["backups"][0]["nome"]
        # muda os dados; restaurar volta e guarda uma versão do que havia
        S.edit_rounds({"acao": "salvar", "ronda": {"nome": "Oficina", "etapas": [{"de": "casa.item_novo"}]}})
        S.PHOTOS["tela:x"] = {"em": 0, "anexo": {}}
        my_list = lambda: sorted(r["nome"] for r in S.read_mine()["rondas"].values())
        st, r = self.j("/api/dados/restaurar", {"origem": "backup", "nome": backup})
        self.assertEqual((st, len(r["versoes"]), r["versoes"][0]["motivo"]), (200, 1, "antes de restaurar"))
        self.assertEqual(my_list(), ["Garagem"])
        self.assertEqual(sorted(r["nome"] for r in S.rounds.ROUNDS.values() if r.get("minha")), ["Garagem"], "as rondas valem na hora")
        self.assertEqual(S.PHOTOS, {}, "o que estava na memória não vale mais")
        st, r = self.j("/api/dados/restaurar", {"origem": "versao", "nome": r["versoes"][0]["nome"]})
        self.assertEqual((st, my_list()), (200, ["Garagem", "Oficina"]), "a versão anterior volta ao que havia antes de restaurar")
        self.assertEqual(self.j("/api/dados/restaurar", {"origem": "backup", "nome": "../../config.json"}), (400, {"erro": "Não achei esse backup."}))
        # importar o arquivo exportado
        st, r = self.j("/api/dados/importar", {"zip": "data:application/zip;base64," + base64.b64encode(body).decode()})
        self.assertEqual((st, r["versoes"][0]["motivo"], my_list()), (200, "antes de importar", ["Garagem"]))
        self.assertEqual(S.load_config()["token"], "token-inventado-1234")
        self.assertEqual(self.j("/api/dados/importar", {"zip": "isto não é base64!"})[1]["erro"], "O arquivo está incompleto ou não é um backup. Baixe de novo e tente outra vez.")
        self.assertEqual(self.j("/api/dados/importar", {"zip": base64.b64encode(b"nada").decode()})[0], 400)
        # um backup de antes da 1.31.0 traz as lembranças em /data: ao importar, vão para a memória de todos os apps
        stale = io.BytesIO()
        with zipfile.ZipFile(stale, "w") as z:
            z.writestr("correria.json", json.dumps({"app": "correria", "versao": "1.29.0"}))
            z.writestr("config.json", files["config.json"])
            z.writestr("lembrancas.json", json.dumps({"lista": [{"id": "v", "texto": "O lixo sai na terça"}]}))
        st, r = self.j("/api/dados/importar", {"zip": base64.b64encode(stale.getvalue()).decode()})
        self.assertEqual((st, [x["texto"] for x in S.memories()], os.path.exists(S.MEMORIES_FILE)), (200, ["Creme é sempre Higiene", "O lixo sai na terça"], False))
        # começar do zero: só confirmando; as configurações ficam
        self.assertEqual(self.j("/api/dados/zerar", {}), (400, {"erro": "Confirme para começar do zero."}))
        st, r = self.j("/api/dados/zerar", {"confirmar": True})
        self.assertEqual((st, r["versoes"][0]["motivo"], my_list()), (200, "antes de começar do zero", []))
        self.assertEqual([x["texto"] for x in S.memories()], ["Creme é sempre Higiene", "O lixo sai na terça"], "a Memória da IA é de todos os módulos: fica")
        self.assertEqual((S.load_config()["token"], len(r["versoes"])), ("token-inventado-1234", 3), "ficam as 3 últimas versões")
        self.assertEqual(self.j("/api/dados/outra", {})[0], 404)
        with mock.patch.object(D, "stash", side_effect=OSError(30, "Read-only file system")):
            self.assertEqual(self.j("/api/dados/backup", {}), (400, {"erro": "Não consegui gravar na pasta share (Read-only file system)."}))


    def test_1_167_as_rondas_puladas_vao_e_voltam(self):
        """O ronda_pulos.json no Exportar, no backup e no Restaurar, e fora depois do Começar do zero. Um backup de antes, sem ele,
        continua valendo."""
        self.addCleanup(lambda: S._remove_datum(S.JUMPS_FILE))
        today = S.datetime.now().isoformat(timespec="seconds")
        S.write_file(S.JUMPS_FILE, json.dumps({"casa": {"Sala": today}, "semana": {"": today}}))
        self.assertEqual(S.round_jumps(), {"casa": {"Sala": 0}, "semana": {"": 0}})
        body = self.get_raw("/api/dados/exportar")[2]
        self.assertEqual(json.loads(D.read_zip(body)[0]["ronda_pulos.json"]), {"casa": {"Sala": today}, "semana": {"": today}})
        backup = self.j("/api/dados/backup", {})[1]["backups"][0]["nome"]
        S.write_file(S.JUMPS_FILE, json.dumps({"mes": {"": today}}))
        self.assertEqual(self.j("/api/dados/restaurar", {"origem": "backup", "nome": backup})[0], 200)
        self.assertEqual(S.round_jumps(), {"casa": {"Sala": 0}, "semana": {"": 0}})
        # um backup de antes da 1.167.0: vale, e os pulos de agora saem com o resto dos dados
        stale = io.BytesIO()
        with zipfile.ZipFile(stale, "w") as z:
            z.writestr("correria.json", json.dumps({"app": "correria", "versao": "1.166.0"}))
            z.writestr("config.json", D.read_zip(body)[0]["config.json"])
        self.assertEqual(self.j("/api/dados/importar", {"zip": base64.b64encode(stale.getvalue()).decode()})[0], 200)
        self.assertEqual(S.round_jumps(), {})
        self.assertEqual(self.j("/api/dados/importar", {"zip": base64.b64encode(body).decode()})[0], 200)
        self.assertEqual(S.round_jumps()["semana"], {"": 0}, "o de agora traz de volta")
        self.assertEqual(self.j("/api/dados/zerar", {"confirmar": True})[0], 200)
        self.assertEqual((S.round_jumps(), S.DATABASE.exists("ronda_pulos")), ({}, False))

    def test_1_160_so_quem_administra_importa_restaura_e_apaga(self):
        """O combinado dos 8 apps: o servidor confere antes de olhar o que veio, e nada muda."""
        S.save_config({"cor": "azul"})
        S.edit_rounds({"acao": "salvar", "ronda": {"nome": "Garagem", "etapas": [{"de": "casa.item_novo"}]}})
        st, r = self.j("/api/dados/backup", {})
        backup, zip_ = r["backups"][0]["nome"], base64.b64encode(S.export_zip()).decode()
        self.j("/api/dados/restaurar", {"origem": "backup", "nome": backup})  # a Ana pode, e fica uma versão de antes
        version = S.backups.list_items(S.VERSIONS_DIR)[0]["nome"]
        S.save_config({"cor": "verde"})
        now = lambda: (S.load_config()["cor"], sorted(r["nome"] for r in S.read_mine()["rondas"].values()), [x["nome"] for x in S.backups.list_items(S.VERSIONS_DIR)])  # noqa: E731
        before = now()
        so = "Só quem administra "
        requests = (("importar", {"zip": zip_}, "importa dados."), ("importar", {"zip": "isto não é base64!"}, "importa dados."), ("importar", {"zip": "A" * (5 << 20)}, "importa dados."),
                   ("restaurar", {"origem": "backup", "nome": backup}, "restaura uma cópia."), ("restaurar", {"origem": "versao", "nome": version}, "restaura uma cópia."),
                   ("zerar", {"confirmar": True}, "apaga tudo."), ("zerar", {}, "apaga tudo."))
        self.HDR = {"X-Remote-User-Id": "u-beto", "X-Remote-User-Display-Name": "Beto Exemplo"}
        for route, body, end in requests:
            with self.subTest(rota=route, corpo=str(body)[:40]):
                self.assertEqual((self.j("/api/dados/" + route, body), now()), ((403, {"erro": so + end}), before))
        self.assertEqual(self.j("/api/dados/backup", {})[0], 200, "criar o backup é de todos")
        st, hdr, body = self.get_raw("/api/dados/exportar")
        self.assertEqual((st, hdr["Content-Type"]), (200, "application/zip"), "e exportar também")
        # quem o Home Assistant não conhece, e um pedido sem ninguém (fora do computador de quem programa)
        self.HDR = {"X-Remote-User-Id": "u-que-saiu"}
        self.assertEqual(self.j("/api/dados/zerar", {"confirmar": True})[0], 403)
        self.HDR = {}
        with via_panel(S):
            self.assertEqual(self.j("/api/dados/zerar", {"confirmar": True})[0], 403)
        # sem a resposta do Home Assistant, ninguém apaga na dúvida
        self.HDR = Base.HDR
        says_who_manages(self, S, OSError("caiu"))
        for route, body, _ in requests:
            self.assertEqual(self.j("/api/dados/" + route, body), (503, {"erro": "Não consegui conferir quem administra. Espere um pouco e tente de novo."}))
        self.assertEqual(now(), before)
        says_who_manages(self, S)
        self.assertEqual((self.j("/api/dados/zerar", {"confirmar": True})[0], now()[:2]), (200, ("verde", [])), "a Ana administra")

    def test_1_54_versao_automatica_a_cada_10_minutos_de_uso(self):
        """A cada 10 minutos de uso, antes de gravar, uma cópia do que havia (motivo vazio: «automática»); antes disso, nenhuma."""
        import time
        self.addCleanup(S._auto_version.update, {"t": S._auto_version["t"]})
        S._auto_version["t"] = time.time()
        S.save_config({"apagar_dias": 30})
        self.assertEqual(S.backups.list_items(S.VERSIONS_DIR), [], "antes de 10 minutos, nada")
        S._auto_version["t"] = time.time() - S.VERSION_INTERVAL - 1
        S.save_config({"apagar_dias": 90})
        vs = S.backups.list_items(S.VERSIONS_DIR)
        self.assertEqual([v["motivo"] for v in vs], [""], "uma automática")
        with zipfile.ZipFile(io.BytesIO(S.backups.open_(S.VERSIONS_DIR, vs[0]["nome"]))) as z:
            self.assertEqual(json.loads(z.read("config.json"))["apagar_dias"], 30, "a cópia é do que havia antes da mudança")
        S.save_config({"apagar_dias": 7})
        self.assertEqual(len(S.backups.list_items(S.VERSIONS_DIR)), 1, "a próxima, só 10 minutos depois")
        self.assertIsNone(S.automatic_version(time.time()))
        self.assertEqual(self.j("/api/dados")[1]["versoes"][0]["motivo"], "")
        with mock.patch.object(S.backups, "stash", side_effect=OSError("disco cheio")):
            self.assertIsNone(S.automatic_version(time.time() + 2 * S.VERSION_INTERVAL), "sem conseguir gravar, segue")


class TestCorruptFile(Base):
    """Um arquivo dos dados que existe e não abre (cortado por uma queda de luz, vazio) voltava como vazio, e a gravação seguinte punha o vazio por
    cima: sumiam o WhatsApp, as chaves e as conversas. Agora a cópia dele fica ao lado, a versão anterior mais nova que abre volta e a tela conta;
    sem nenhuma versão boa, nada é gravado por cima."""
    def setUp(self):
        super().setUp()
        self.clear()
        self.addCleanup(self.clear)
        import time
        S._auto_version["t"] = time.time()
        says_who_manages(self, S)

    def clear(self):
        for folder in (S.BACKUPS_DIR, S.VERSIONS_DIR):
            shutil.rmtree(folder, True)
        names = set(D.FILES) | {"voltou.json", "correria.db", "correria-copia.db"}
        S.DATABASE.forget()
        for a in os.listdir(S.DATA_DIR):
            if a in names or ".ruim-" in a:
                os.remove(os.path.join(S.DATA_DIR, a))
        S.DID_NOT_OPEN_LIST.clear()
        S.build_rounds()

    def full_path(self, name):
        return os.path.join(S.DATA_DIR, name)

    def raw(self, name):
        return T.raw(S, name)

    def spoil(self, name, cutoff=0.5):
        return T.spoil(S, name, cutoff)

    def bad(self, name):
        return T.bad(S, name)

    def version(self, when):
        """Uma versão automática com a data de `quando` (AAAA-MM-DD-HHMMSS)."""
        import time
        return D.stash(S.VERSIONS_DIR, S.export_zip(), 3, now=time.mktime(time.strptime(when, "%Y-%m-%d-%H%M%S")))

    def test_volta_a_ultima_versao_boa_e_a_tela_conta(self):
        S.save_config({"numero_id": "123456", "token": "token-inventado-1234", "cor": "verde"})
        S.record("recebida", "Ana", "bom dia")
        self.version("2026-12-21-200000")
        S.save_config({"cor": "azul"})
        self.version("2026-12-22-221000")
        S.save_config({"cor": "rosa"})
        conversations = self.raw("conversas.json")
        bad = self.spoil("config.json")
        c = S.load_config()
        self.assertEqual((c["numero_id"], c["token"], c["cor"]), ("123456", "token-inventado-1234", "azul"), "a versão mais nova que abre")
        self.assertEqual(json.loads(self.raw("config.json"))["cor"], "azul", "e vira os dados de agora")
        self.assertEqual(self.raw("conversas.json"), conversations, "o que abre fica como está")
        self.assertRegex(self.bad("config.json")[0], r"^config\.json\.ruim-\d{8}-\d{6}$")
        self.assertEqual(self.raw(self.bad("config.json")[0]), bad, "o arquivo ruim fica guardado ao lado")
        # a tela conta, também depois de reiniciar, até alguém tocar em Entendi
        self.assertEqual(self.j("/api/estado")[1]["dados"], {"voltou": "2026-12-22T22:10:00", "de": "das configurações"})
        S.save_config({"cor": "ouro"})
        self.assertEqual((S.load_config()["cor"], len(self.bad("config.json"))), ("ouro", 1), "daí em diante, grava de novo")
        st, r = self.j("/api/dados/entendi", {})
        self.assertEqual((st, r["dados"], self.j("/api/estado")[1]["dados"]), (200, {}, {}))

    def test_a_versao_estragada_e_pulada(self):
        S.record("recebida", "Ana", "de anteontem")
        self.version("2026-12-21-200000")
        S.record("recebida", "Ana", "de ontem")
        name = self.version("2026-12-22-221000")
        with open(os.path.join(S.VERSIONS_DIR, name), "r+b") as f:
            f.truncate(60)
        self.spoil("registro.json")
        self.assertEqual([x["texto"] for x in T.whole_log()], ["de anteontem"])
        self.assertEqual(self.j("/api/estado")[1]["dados"], {"voltou": "2026-12-21T20:00:00", "de": "das últimas mensagens"})

    def test_sem_versao_boa_nada_e_gravado_por_cima(self):
        S.save_config({"numero_id": "123456", "token": "token-inventado-1234", "gemini_modelo": S.model_list.default_model("gemini")})
        self.assertEqual(self.j("/api/dados/backup", {})[0], 200)
        backup = S.backups.list_items(S.BACKUPS_DIR)[0]["nome"]
        bad = self.spoil("config.json")
        sentence = {"erro": "Não consegui abrir os dados guardados, e nada foi gravado. Restaure um backup em Mais › Configurações › Dados."}
        self.assertEqual(S.load_config()["numero_id"], "")
        self.assertEqual(self.j("/api/estado")[1]["dados"], {"nao_abriu": True})
        self.assertEqual(self.j("/api/config", {"cor": "azul"}), (400, sentence))
        self.assertEqual(self.j("/api/dados/backup", {}), (400, sentence), "guardaria uma casa vazia")
        self.assertEqual(self.j("/api/dados/exportar"), (400, sentence))
        S.migrate_options()
        S._auto_version["t"] = 0
        S.record("recebida", "Ana", "bom dia")
        self.assertEqual((self.raw("config.json"), len(self.bad("config.json")), S.backups.list_items(S.VERSIONS_DIR)), (bad, 1, []))
        # o app reiniciou: a mesma cópia, sem outra
        S.DID_NOT_OPEN_LIST.clear()
        S._BAD_ONES.clear()
        S.check_data()
        self.assertEqual((S.DID_NOT_OPEN_LIST, len(self.bad("config.json"))), ({"config.json"}, 1))
        # restaurar um backup resolve
        st, r = self.j("/api/dados/restaurar", {"origem": "backup", "nome": backup})
        self.assertEqual((st, r["versoes"]), (200, []), "a versão de antes seria uma casa vazia")
        self.assertEqual((S.load_config()["token"], self.j("/api/estado")[1]["dados"]), ("token-inventado-1234", {}))
        self.assertEqual(self.j("/api/config", {"cor": "azul"})[0], 200)

    def test_1_160_o_relatorio_com_as_rondas_sem_abrir(self):
        """O Relatório e o PDF sairiam de uma casa sem nenhuma ronda feita: dizem que os dados não abriram."""
        S.write_file(S.ROUNDS_FILE, json.dumps({"historico": [{"ronda": "manha", "em": S.now_iso(), "pessoa": "Ana", "onde": "", "perguntas": 1}]}))
        self.assertEqual(self.j("/api/relatorio")[0], 200)
        bad = self.spoil("rondas.json")
        sentence = {"erro": "Não consegui abrir os dados guardados, e nada foi gravado. Restaure um backup em Mais › Configurações › Dados."}
        self.assertEqual(self.j("/api/relatorio"), (400, sentence))
        self.assertEqual(self.j("/api/relatorio.pdf"), (400, sentence))
        self.assertEqual(self.raw("rondas.json"), bad)

    def test_as_conversas_sem_versao_boa(self):
        S.save_config({"cor": "verde"})
        S.store_conversation("5511999990000", "bom dia", "bom dia")
        bad = self.spoil("conversas.json")  # o WhatsApp segue, sem guardar
        self.assertFalse(S.already_seen("wamid.1"))
        S.store_conversation("5511999990000", "oi", "olá")
        with self.assertRaisesRegex(ValueError, "Não consegui abrir os dados guardados"):
            S.talk({"texto": "oi"}, {"id": "", "nome": "Ana"}, "ana")
        self.assertEqual((self.raw("conversas.json"), S.load_config()["cor"]), (bad, "verde"))
        # começar do zero também resolve, e as configurações ficam
        self.assertEqual(self.j("/api/dados/zerar", {"confirmar": True})[0], 200)
        S.record("recebida", "Ana", "de novo")
        self.assertEqual(([x["texto"] for x in T.whole_log()], S.load_config()["cor"], self.j("/api/estado")[1]["dados"]), (["de novo"], "verde", {}))

    def test_a_conversa_da_tela_que_estragou_volta_da_versao(self):
        """Uma linha com defeito: a conversa volta como estava na versão, e o backup nunca sai com o pedaço ruim nem sem as conversas."""
        S._write_screen("ana", [{"papel": "eu", "texto": "a receita da avó"}])
        self.version("2026-12-22-221000")
        S._append_screen("ana", S.opened_conversation("ana"), [{"papel": "eu", "texto": "e o bolo?"}])
        self.spoil("conversas_da_tela.json")
        self.assertEqual([m["texto"] for m in S.conversation_screen("ana")], ["a receita da avó"])
        self.assertEqual(self.j("/api/estado")[1]["dados"], {"voltou": "2026-12-22T22:10:00", "de": "das conversas"})
        T.delete_folder(S.VERSIONS_DIR)
        self.spoil("conversas_da_tela.json")
        self.assertEqual(self.j("/api/dados/backup", {})[0], 400, "sem nenhuma boa, o backup espera")
        with self.assertRaisesRegex(ValueError, "Não consegui abrir os dados guardados"):
            S._write_screen("ana", [{"papel": "eu", "texto": "por cima"}])

    def test_a_copia_automatica_de_uma_casa_com_anos_de_conversa(self):
        """Com o banco grande, a cópia de 10 em 10 minutos sai sem as conversas, e voltar a ela deixa as conversas como estão."""
        S._write_screen("ana", [{"papel": "eu", "texto": "a receita da avó"}])
        S.save_config({"cor": "verde"})
        with mock.patch.object(S, "BIG_DATABASE", 1):
            S._auto_version["t"] = 0
            S.save_config({"cor": "azul"})
        kept = S.backups.list_items(S.VERSIONS_DIR)[0]["nome"]
        self.assertNotIn("conversas_da_tela.json", D.read_zip(S.backups.open_(S.VERSIONS_DIR, kept))[0])
        S._append_screen("ana", S.opened_conversation("ana"), [{"papel": "eu", "texto": "e o bolo?"}])
        S.restore_data("versao", kept)
        self.assertEqual((S.load_config()["cor"], [m["texto"] for m in S.conversation_screen("ana")]), ("verde", ["a receita da avó", "e o bolo?"]))
        self.assertIn("e o bolo?", D.read_zip(S.export_zip())[0]["conversas_da_tela.json"], "o backup leva tudo")

    def test_restaurar_um_backup_inteiro_troca_tambem_as_conversas(self):
        """O que veio depois do backup sai: as conversas da tela, as do WhatsApp e as últimas mensagens voltam ao que eram."""
        S.save_config({"cor": "verde"})
        S._write_screen("ana", [{"papel": "eu", "texto": "a receita da avó"}])
        S.store_conversation("5511999990000", "bom dia", "bom dia!")
        S.record("recebida", "Ana", "bom dia")
        name = S.make_backup()
        S._append_screen("ana", S.opened_conversation("ana"), [{"papel": "eu", "texto": "e o bolo?"}])
        S._write_screen("beto", [{"papel": "eu", "texto": "conversa nova"}])
        S.store_conversation("5511999990000", "e agora?", "nada")
        S.record("recebida", "Ana", "e agora?")
        S.restore_data("backup", name)
        self.assertEqual(([m["texto"] for m in S.conversation_screen("ana")], S.conversation_screen("beto")), (["a receita da avó"], []))
        self.assertEqual(([m["texto"] for m in S.history_log("5511999990000")], [x["texto"] for x in T.whole_log()]), (["bom dia", "bom dia!"], ["bom dia"]))
        before = next(v["nome"] for v in S.backups.list_items(S.VERSIONS_DIR) if "restaurar" in v["nome"])
        S.restore_data("versao", before)
        self.assertEqual([m["texto"] for m in S.conversation_screen("beto")], ["conversa nova"], "a versão de antes do Restaurar desfaz tudo")

    def test_comecar_do_zero_com_as_configuracoes_estragadas(self):
        S.save_config({"cor": "verde"})
        self.spoil("config.json")
        self.assertEqual(S.load_config()["cor"], "")
        self.assertEqual(self.j("/api/dados/zerar", {"confirmar": True})[0], 200)
        self.assertEqual(self.j("/api/config", {"cor": "azul"})[0], 200)
        self.assertEqual((S.load_config()["cor"], len(self.bad("config.json"))), ("azul", 1))

    def test_1_167_as_rondas_puladas_estragadas_nao_param_o_app(self):
        """Sem versão boa, os pulos recomeçam (a cópia fica ao lado): o prazo volta a contar da última vez feita."""
        S.write_file(S.JUMPS_FILE, json.dumps({"casa": {"Sala": S.datetime.now().isoformat(timespec="seconds")}}))
        self.spoil("ronda_pulos.json")
        self.assertEqual((S.round_jumps(), S.DID_NOT_OPEN_LIST, len(self.bad("ronda_pulos.json"))), ({}, set(), 1))

    def test_na_abertura_todos_os_arquivos(self):
        """O check_data do começo: os que outros módulos leem (as IAs conectadas, o Uso da IA) também."""
        S.write_file(S.MCP_FILE, json.dumps({"clientes": {"c-1": {"nome": "Claude"}}, "conexoes": {}}))
        S.USAGE.record("conversa", 10, 10)
        self.version("2026-12-22-221000")
        self.spoil("mcp.json")
        self.spoil("uso_ia.json")
        S.check_data()
        self.assertEqual((S.AUT._read()["clientes"], S.USAGE.summary()["hoje"]["chamadas"]), ({"c-1": {"nome": "Claude"}}, 1))
        self.assertEqual(self.j("/api/estado")[1]["dados"], {"voltou": "2026-12-22T22:10:00", "de": "dos dados"}, "dois arquivos")
        # sem versão boa, a conta das chamadas recomeça (a cópia fica ao lado) e as IAs conectadas esperam o backup
        shutil.rmtree(S.VERSIONS_DIR)
        S.forget_return()
        self.spoil("mcp.json")
        self.spoil("uso_ia.json")
        S.check_data()
        self.assertEqual((S.DID_NOT_OPEN_LIST, S.read_json(S.USAGE.file), len(self.bad("mcp.json"))), ({"mcp.json"}, {}, 1), "o mesmo arquivo ruim: uma cópia só")
        with self.assertRaises(S.oauth.OAuthError) as e:
            S.AUT.record({"client_name": "Claude", "redirect_uris": ["https://claude.ai/volta"]})
        self.assertEqual(e.exception.status, 503)

    def test_o_cartao_que_nao_leu_desta_vez(self):
        """Um erro de leitura não é um arquivo estragado: nada muda no arquivo, e ele volta a valer quando abre."""
        S.save_config({"cor": "verde"})
        before = self.raw("config.json")
        with mock.patch.object(S, "_open_json", side_effect=OSError(5, "Input/output error")):
            self.assertEqual(S.load_config()["cor"], "")
            with self.assertRaises(ValueError):
                S.write_config({"cor": "azul"})
        self.assertEqual((self.raw("config.json"), self.bad("config.json"), S.load_config()["cor"], S.DID_NOT_OPEN_LIST), (before, [], "verde", set()))


if __name__ == "__main__":
    unittest.main()
