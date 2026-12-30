"""As conversas, as rondas e o Uso da IA no banco SQLite (correria.db). O módulo tem o teste dele (test_database_module.py, igual nos apps em Python);
aqui, o que é do CorrerIA: o que muda de lugar e o que continua em arquivo, a volta quando o banco estraga, e o Baixar banco de dados."""
import base64
import contextlib
import io
import json
import os
import sqlite3
import time
import unittest
import urllib.error
import urllib.request
import zipfile
import unittest.mock as mock

from tests import base as T
from tests import test_data_panel as TD
from tests.base import says_who_manages, remove
from tests.test_rounds import Base, S

KEY = "token-inventado-1234"
BEFORE = {
    "conversas.json": {"tela": {"u-ana": {"atual": "c1", "lista": [{"id": "c1", "titulo": "Gastos", "criada": "2026-12-01T10:00:00", "atualizada": "2026-12-01T10:05:00",
                                                                   "mensagens": [{"papel": "eu", "texto": "Quanto gastei?", "em": "2026-12-01T10:00:00"}, {"papel": "ia", "texto": "R$ 10,00", "em": "2026-12-01T10:05:00"}]}]}},
                       "conversas": {"numero-da-ana": [{"papel": "eu", "texto": "oi", "em": "2026-12-02T08:00:00"}]}, "vistas": ["wamid.1"],
                       "registro": [{"em": "2026-12-02T08:00:00", "tipo": "recebida", "quem": "Ana", "texto": "oi", "app": "", "canal": "whatsapp"}]},
    "rondas.json": {"historico": [{"ronda": "casa", "onde": "Sala", "em": "2026-12-03T10:00:00", "pessoa": "Ana", "perguntas": 3}], "avisado": "2026-12-03"},
    "rondas_minhas.json": {"rondas": {"garagem": {"nome": "Garagem", "etapas": [{"de": "casa.item_novo"}]}}},
    "ronda_pulos.json": {"casa": {"Sala": "2026-12-04T10:00:00"}},
    "uso_ia.json": {"dias": {"2026-12-05": {"chamadas": 2, "tokens": 900, "segundos": 3.5}}, "ultimas": [{"em": "2026-12-05T10:00:00", "tipo": "conversa", "res": "ok"}]},
    "custo_ia.json": {"dias": {"2026-12-05": {"conversa": {"ia": "claude", "chamadas": 2, "entrada": 800, "saida": 100, "usd": 0.01}}}},
}


class DatabaseBase(Base):
    clear = TD.TestCorruptFile.clear
    full_path = TD.TestCorruptFile.full_path
    version = TD.TestCorruptFile.version

    def setUp(self):
        super().setUp()
        self.clear()
        self.addCleanup(self.clear)
        self.addCleanup(T.delete_folder, S.DATABASE.before)
        S._auto_version["t"] = time.time()
        says_who_manages(self, S)

    def old(self, outside=()):
        """A casa como estava numa versão de antes: os arquivos JSON, sem banco."""
        for name, d in BEFORE.items():
            if name not in outside:
                with open(self.full_path(name), "w", encoding="utf-8") as f:
                    json.dump(d, f)

    def as_before(self):
        """Tudo o que há no banco, com as conversas da tela e as últimas mensagens de volta no conversas.json, como antes de passarem para a linha de cada uma."""
        out = {n: json.loads(S.DATABASE.text(S.OF_BANK[n])) for n in BEFORE}
        store = S.conversation_store
        chats = [{**{k: v for k, v in h.items() if k not in ("quem", "quantas")}, "mensagens": store.messages("u-ana", h["id"])} for h in store.heads("u-ana")]
        out["conversas.json"] = {**out["conversas.json"], "tela": {"u-ana": {"atual": store.opened("u-ana"), "lista": chats}} if chats else {}, "registro": T.whole_log()}
        return out

    def destroy(self):
        with open(S.DATABASE.file, "wb") as f:
            f.write(b"o cartao com defeito " * 40)

    def download(self, full_path="/api/dados/banco"):
        try:
            with urllib.request.urlopen(urllib.request.Request(self.url + full_path, headers=self.HDR), timeout=10) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), json.loads(e.read())


class TestTicket(DatabaseBase):
    def test_os_arquivos_de_antes_passam_na_primeira_abertura(self):
        S.save_config({"numero_id": "123456", "token": KEY})
        self.old()
        S.open_datastore()
        for name, d in BEFORE.items():
            self.assertEqual(self.as_before()[name], d, name)
            self.assertEqual((os.path.exists(self.full_path(name)), os.path.exists(os.path.join(S.DATABASE.before, name))), (False, True), name)
        self.assertEqual((T.whole_log()[0]["texto"], S.rounds_history()[0]["onde"], S.USAGE.read()["dias"]["2026-12-05"]["chamadas"], S.COSTS._read(S.COSTS.file)["dias"].keys()),
                         ("oi", "Sala", 2, BEFORE["custo_ia.json"]["dias"].keys()))
        # as configurações, com as chaves, continuam no arquivo: o banco, que se baixa, não as tem
        self.assertTrue(os.path.exists(S.CONFIG_FILE))
        with open(S.DATABASE.file, "rb") as f:
            self.assertNotIn(KEY.encode(), f.read())

    def test_o_disco_cheio_deixa_nos_arquivos(self):
        self.old()
        with mock.patch.object(S.DATABASE, "_create", side_effect=OSError(28, "No space left on device")):
            S.open_datastore()
            self.assertEqual(self.j("/api/estado")[1]["sem_banco"], True)
            S.record("recebida", "Ana", "nova")
            self.assertEqual([x["texto"] for x in T.whole_log()], ["nova", "oi"])
        S.DATABASE.forget()  # reiniciou, com espaço
        S.open_datastore()
        self.assertEqual((self.j("/api/estado")[1]["sem_banco"], [x["texto"] for x in T.whole_log()], S.DID_NOT_OPEN_LIST), (False, ["nova", "oi"], set()))

    def test_as_visoes_abrem(self):
        self.old()
        S.open_datastore()
        with contextlib.closing(sqlite3.connect(S.DATABASE.file)) as c:
            c.row_factory = sqlite3.Row
            everything = {v: [dict(r) for r in c.execute(f"SELECT * FROM {v}")] for v in S.VIEW_MODES}
        self.assertEqual(everything["v_conversas"], [{"quem": "u-ana", "conversa": "c1", "titulo": "Gastos", "criada_em": "2026-12-01T10:00:00", "mudou_em": "2026-12-01T10:05:00", "mensagens": 2}])
        self.assertEqual([(x["papel"], x["texto"]) for x in everything["v_mensagens"]], [("eu", "Quanto gastei?"), ("ia", "R$ 10,00")])
        self.assertEqual(everything["v_mensagens_do_whatsapp"], [{"numero": "numero-da-ana", "papel": "eu", "texto": "oi", "em": "2026-12-02T08:00:00"}])
        self.assertEqual((everything["v_registro"][0]["quem"], everything["v_rondas"][0]["comodo"], everything["v_uso_ia"][0]["pedidos"]), ("Ana", "Sala", 2))
        self.assertEqual(everything["v_custo_ia"], [{"dia": "2026-12-05", "tipo": "conversa", "ia": "claude", "pedidos": 2, "tokens_de_ida": 800, "tokens_de_volta": 100, "custo_dolar": 0.01}])

    def test_quem_usou_uma_versao_antiga(self):
        """O conversas.json de uma versão antiga, mais novo, vale; o que estava no banco vai para as Versões anteriores."""
        self.old()
        S.open_datastore()
        new_item = json.loads(json.dumps(BEFORE["conversas.json"]))
        new_item["registro"].insert(0, {"em": "2026-12-06T08:00:00", "tipo": "recebida", "quem": "Ana", "texto": "na antiga"})
        with open(S.CONVERSATIONS_FILE, "w", encoding="utf-8") as f:
            json.dump(new_item, f)
        os.utime(S.CONVERSATIONS_FILE, (time.time() + 60,) * 2)
        S.DATABASE.forget()
        S.open_datastore()
        self.assertEqual([x["texto"] for x in T.whole_log()], ["na antiga", "oi"])
        v = S.backups.list_items(S.VERSIONS_DIR)
        self.assertEqual([x["motivo"] for x in v], ["de quando o CorrerIA estava numa versão antiga"])
        kept = S.backups.open_(S.VERSIONS_DIR, v[0]["nome"])
        self.assertEqual(json.loads(S.backups.one_file(kept, "conversas.json"))["conversas"], BEFORE["conversas.json"]["conversas"])
        self.assertIn("Quanto gastei?", S.backups.one_file(kept, "conversas_da_tela.json"))
        self.assertEqual(json.loads(S.backups.one_file(kept, "rondas.json")), BEFORE["rondas.json"])


class TestBroke(DatabaseBase):
    def setUp(self):
        super().setUp()
        S.save_config({"cor": "verde"})
        self.old()
        S.open_datastore()

    def text(self, name):
        return json.loads(S.DATABASE.text(S.OF_BANK[name]))

    def test_o_banco_inteiro_volta_da_versao(self):
        self.version("2026-12-22-221000")
        S.record("recebida", "Ana", "depois")
        self.destroy()
        self.assertEqual(T.whole_log()[0]["texto"], "oi")
        self.assertEqual(self.as_before(), BEFORE, "todos voltam, não só o que foi pedido")
        self.assertEqual((S.DID_NOT_OPEN_LIST, S.load_config()["cor"], len(T.bad(S, "conversas.json"))), (set(), "verde", 1))
        self.assertEqual(self.j("/api/estado")[1]["dados"], {"voltou": "2026-12-22T22:10:00", "de": "dos dados"})

    def test_a_copia_do_dia_mais_nova_que_a_versao(self):
        self.version("2026-12-22-221000")
        S.record("recebida", "Ana", "depois")
        self.assertTrue(S.DATABASE.daily_backup())
        self.destroy()
        self.assertEqual([x["texto"] for x in T.whole_log()], ["depois", "oi"])
        self.assertEqual(S.notice_data()["voltou"][:13], S.datetime.fromtimestamp(os.path.getmtime(S.DATABASE.backup)).isoformat()[:13])

    def test_so_o_ruim_volta_e_os_outros_ficam_como_estao(self):
        self.version("2026-12-22-221000")
        S.record("recebida", "Ana", "depois")
        T.spoil(S, "rondas.json")
        self.assertEqual(S.rounds_history()[0]["onde"], "Sala")
        self.assertEqual([x["texto"] for x in T.whole_log()], ["depois", "oi"])
        self.assertEqual(S.notice_data(), {"voltou": "2026-12-22T22:10:00", "de": S.OF_WHAT.get("rondas.json", "dos dados")})

    def test_sem_nada_bom_so_as_contas_recomecam(self):
        T.spoil(S, "uso_ia.json")
        self.assertEqual((S.USAGE.read(), S.DID_NOT_OPEN_LIST, self.text("rondas.json")), ({}, set(), BEFORE["rondas.json"]))
        T.spoil(S, "conversas.json")
        for _ in range(3):
            self.assertEqual(S.read_json(S.CONVERSATIONS_FILE), {})
            S.USAGE.record("conversa", 10, 10)  # os outros seguem gravando no mesmo banco
        self.assertEqual((S.DID_NOT_OPEN_LIST, S.USAGE.summary()["hoje"]["chamadas"]), ({"conversas.json"}, 3))
        self.assertLessEqual(len(T.bad(S, "conversas.json")), 2, "uma cópia para cada defeito, e não uma por leitura")
        self.assertEqual(self.download()[0], 400, "o que não abre não se baixa como se estivesse inteiro")

    def test_importar_e_comecar_do_zero_com_o_banco_ruim(self):
        zip_ = S.export_zip()
        self.destroy()
        self.assertEqual((S.read_json(S.CONVERSATIONS_FILE), "conversas.json" in S.DID_NOT_OPEN_LIST), ({}, True))
        self.assertEqual(self.j("/api/dados/importar", {"zip": base64.b64encode(zip_).decode()})[0], 200)
        self.assertEqual((self.as_before(), S.DID_NOT_OPEN_LIST), (BEFORE, set()))
        T.delete_folder(S.VERSIONS_DIR)
        self.destroy()
        S.read_conversations()
        self.assertEqual(self.j("/api/dados/zerar", {"confirmar": True})[0], 200)
        self.assertEqual((T.whole_log(), S.rounds_history(), S.DATABASE.check(), S.DID_NOT_OPEN_LIST, S.load_config()["cor"]), ([], [], "", set(), "verde"))

    def test_estragou_depois_da_ultima_leitura(self):
        """A gravação que acha o banco ruim: ele volta da versão, e a gravação entra."""
        self.version("2026-12-22-221000")
        S.DATABASE.read("rondas")
        self.destroy()
        S._write(S.JUMPS_FILE, {"casa": {"": "2026-12-07T10:00:00"}})
        self.assertEqual((self.text("ronda_pulos.json"), self.as_before()["conversas.json"]), ({"casa": {"": "2026-12-07T10:00:00"}}, BEFORE["conversas.json"]))
        T.delete_folder(S.VERSIONS_DIR)
        self.destroy()
        with self.assertRaises(S.backups.DataError):
            S._write(S.JUMPS_FILE, {})
        with self.assertRaises(OSError):
            S._store_account(S.USAGE.file, {})
        S.count_usage("conversa", 10, 10)  # a conta que não grava não tira a resposta

    def test_ao_ligar_um_defeito_que_ainda_deixa_ler(self):
        with mock.patch.object(S.DATABASE, "check", side_effect=["página 9 com defeito", "", "", ""]):
            S.open_datastore()
        self.assertEqual((self.as_before(), S.notice_data(), len(T.bad(S, "conversas.json"))), (BEFORE, {}, 1), "nada se perdeu")
        with mock.patch.object(S.DATABASE, "check", side_effect=OSError("ocupado")), mock.patch.object(S.DATABASE, "redo") as redo:
            S.open_datastore()
        self.assertFalse(redo.called, "não deu para olhar: nada é refeito")

    def test_sem_espaco_para_refazer(self):
        self.version("2026-12-22-221000")
        self.destroy()
        with mock.patch.object(S.DATABASE, "redo", side_effect=OSError(28, "No space left on device")):
            self.assertEqual(S.read_json(S.CONVERSATIONS_FILE), {})
        self.assertEqual((S.notice_data(), "conversas.json" in S.DID_NOT_OPEN_LIST), ({"nao_abriu": True}, True))

    def test_o_cartao_que_nao_leu(self):
        with mock.patch.object(S.DATABASE, "_build", side_effect=OSError(5, "Input/output error")):
            self.assertEqual(S.read_json(S.CONVERSATIONS_FILE), {})
        self.assertIn("conversas", S.read_json(S.CONVERSATIONS_FILE))
        self.assertEqual((T.whole_log()[0]["texto"], T.bad(S, "conversas.json"), S.DID_NOT_OPEN_LIST), ("oi", [], set()))


class TestDownload(DatabaseBase):
    def test_o_banco_de_dados_para_quem_administra(self):
        self.assertEqual(self.download()[0], 400, "uma casa sem nada guardado")
        S.save_config({"token": KEY, "numero_id": "123456"})
        self.old()
        S.open_datastore()
        st, hdr, body = self.download()
        self.assertEqual((st, hdr["Content-Type"], body[:15]), (200, "application/vnd.sqlite3", b"SQLite format 3"))
        self.assertRegex(hdr["Content-Disposition"], r'^attachment; filename="correria-\d{4}-\d\d-\d\d\.db"$')
        self.assertNotIn(KEY.encode(), body)
        file = os.path.join(S.DATA_DIR, "baixado.db")
        self.addCleanup(remove, file)
        with open(file, "wb") as f:
            f.write(body)
        with contextlib.closing(sqlite3.connect(file)) as c:
            self.assertEqual(c.execute("SELECT texto FROM v_registro").fetchall(), [("oi",)])
        self.assertFalse(os.path.exists(self.full_path("correria-baixar.db")))
        self.HDR = {"X-Remote-User-Id": "u-beto", "X-Remote-User-Display-Name": "Beto Exemplo"}
        self.assertEqual((self.download()[0], self.download()[2]), (403, {"erro": "Só quem administra baixa o banco de dados."}))

    def test_o_exportar_continua_igual(self):
        """O .zip leva os mesmos arquivos de antes, e um de antes do banco entra."""
        self.old()
        with zipfile.ZipFile(io.BytesIO(S.export_zip())) as z:
            names, inside = set(z.namelist()), {n: json.loads(z.read(n)) for n in BEFORE}
        self.assertEqual((names - {"config.json"}, inside), ({*BEFORE, "correria.json"}, BEFORE))


if __name__ == "__main__":
    unittest.main()
