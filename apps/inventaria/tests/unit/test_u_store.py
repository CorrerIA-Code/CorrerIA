"""Armazenamento (Store): carregar (primeira vez, casa inicial, arquivos corrompidos), gravar (revisão, data, arquivo
legível e atômico), configurações, versões anteriores (a cada HISTORY_EVERY, só as da casa, motivos), has_data,
public, replace_all e a revisão entre as operações.

O relógio das versões é de mentira (Relogio): o tempo só anda quando o teste manda, sem sleep.
Complementa test_basics.py (Carga) e test_data_panel.py (Versoes), sem repetir o que eles já conferem.
"""
import errno
import io
import json
import os
import shutil
import tempfile
import time
import unittest
import zipfile
from datetime import datetime
import unittest.mock as mock

from _boot import UnitBase, helpers, server as S

HOME_DATE = "2026-10-18T18:00:00-03:00"  # updatedAt gravado em tests/fixtures/home/inventario.json


class Clock:
    """time.time e datetime.now do servidor: só andam com passa."""

    def __init__(self, t):
        self.t = float(t)

    def time(self):
        return self.t

    def passes(self, seconds):
        self.t += seconds


def clock(case, t=None) -> Clock:
    r = Clock(time.time() if t is None else t)

    class Now(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.fromtimestamp(r.t, tz)

    for p in (mock.patch.object(S, "time", r), mock.patch.object(S, "datetime", Now)):
        p.start()
        case.addCleanup(p.stop)
    return r


def backups():
    try:
        return sorted(n for n in os.listdir(S.HISTORY_DIR) if S.HISTORY_NAME.fullmatch(n))
    except FileNotFoundError:
        return []


def bytes_of(path):
    with open(path, "rb") as f:
        return f.read()


class Workload(UnitBase):
    def test_primeira_vez_nao_troca_fotos_que_ja_existem(self):
        shutil.rmtree(S.DATA_DIR)
        another = helpers.fixture_photo("cozinha-1.jpg")
        helpers.write_file(os.path.join(S.PHOTOS_DIR, "sala-1.jpg"), another)
        S.Store().load()
        self.assertEqual(bytes_of(os.path.join(S.PHOTOS_DIR, "sala-1.jpg")), another, "a foto que já estava lá fica")
        self.assertEqual(bytes_of(os.path.join(S.PHOTOS_DIR, "sala-2.jpg")), helpers.fixture_photo("sala-2.jpg"), "as outras são copiadas")

    def test_primeira_vez_marca_a_data_de_agora(self):
        when = self.store.data["updatedAt"]
        self.assertNotEqual(when, HOME_DATE)
        self.assertLess(abs(datetime.fromisoformat(when).timestamp() - time.time()), 120)

    def test_quem_apagou_tudo_nao_ganha_a_casa_inicial_de_volta(self):
        self.store.data["items"], self.store.data["rooms"] = [], []
        self.store.save()
        st = S.Store()
        st.load()
        self.assertEqual((st.data["rooms"], st.data["items"]), ([], []))

    def test_cria_as_pastas_de_trabalho(self):
        shutil.rmtree(S.DATA_DIR)
        S.Store().load()
        for d in (S.PHOTOS_DIR, S.THUMBS_DIR, S.HISTORY_DIR, S.TMP_DIR):
            self.assertTrue(os.path.isdir(d), d)

    def test_casa_inicial_sem_pasta_de_fotos(self):
        seed = tempfile.mkdtemp(prefix="inventaria-seed-")
        self.addCleanup(shutil.rmtree, seed, True)
        S.write_json_atomic(os.path.join(seed, "inventario.json"), {"rooms": [{"id": "sala", "name": "Sala", "code": "SAL"}], "items": []})
        shutil.rmtree(S.DATA_DIR)
        with mock.patch.object(S, "SEED_DIR", seed):
            st = S.Store()
            st.load()
        self.assertEqual([r["id"] for r in st.data["rooms"]], ["sala"])
        self.assertEqual(os.listdir(S.PHOTOS_DIR), [])

    def test_instalacao_nova_comeca_sem_as_novidades(self):
        """Numa casa nova, as Novidades começam desligadas; numa casa que já usava (com itens, sem a chave gravada), continuam ligadas."""
        seed = tempfile.mkdtemp(prefix="inventaria-seed-")
        self.addCleanup(shutil.rmtree, seed, True)
        shutil.rmtree(S.DATA_DIR)
        with mock.patch.object(S, "SEED_DIR", seed):
            st = S.Store()
            st.load()
        self.assertEqual(st.settings, {"news": False, "garantia": False}, "1.124.0: e a Garantia até")
        S.STORE, before = st, S.STORE
        self.addCleanup(setattr, S, "STORE", before)
        self.assertFalse(S.news_enabled())
        self.assertFalse(S.warranty_enabled())
        self.assertTrue(self.store.data["items"] and "news" not in self.store.settings)
        S.STORE = self.store
        self.assertTrue(S.news_enabled(), "a casa que já usava fica como estava")

    def test_lembra_a_ultima_copia_ao_reiniciar(self):
        r = clock(self)
        self.store.save()
        self.assertEqual(len(backups()), 1)
        st = S.Store()
        st.load()
        self.assertEqual(st.last_snapshot, os.path.getmtime(os.path.join(S.HISTORY_DIR, backups()[0])))
        r.passes(1)
        st.save()
        self.assertEqual(len(backups()), 1, "reiniciar o app não faz uma cópia nova se a última é recente")

    def test_inventario_corrompido_nao_derruba_e_nao_se_perde(self):
        self.store.save()  # guarda uma versão anterior com a casa inteira
        broken = '{"rooms": [{"id": "sala", "name": "Sala de es'
        helpers.write_file(S.DATABASE.file, broken)
        st = S.Store()
        st.load()
        self.assertEqual(len(st.data["rooms"]), 6, "volta para a última versão anterior")
        st.save()
        stored = [os.path.join(d, n) for d, _, ns in os.walk(S.DATA_DIR) for n in ns]
        self.assertTrue(any(bytes_of(p) == broken.encode() for p in stored), "o arquivo corrompido fica guardado")

    def test_inventario_vazio_em_bytes_nao_derruba(self):
        self.store.save()
        helpers.write_file(S.DATABASE.file, b"")
        st = S.Store()
        st.load()
        self.assertEqual(len(st.data["rooms"]), 6, "volta para a última versão anterior")

    def test_versao_anterior_cortada_nao_derruba(self):
        self.store.save()
        helpers.write_file(os.path.join(S.HISTORY_DIR, backups()[0]), '{"rooms": [')
        st = S.Store()
        st.load()
        self.assertEqual(len(st.data["rooms"]), 6)
        self.assertEqual(len(st.history_list()), 1, "a lista de versões continua abrindo")

    def test_configuracoes_corrompidas_nao_derrubam(self):
        from_before(S.SETTINGS_FILE, '{"zones": tr')
        st = S.Store()
        st.load()
        self.assertEqual(st.settings, {})
        self.assertEqual(len(st.data["rooms"]), 6)


def bad():
    """As cópias dos arquivos estragados, ao lado do banco."""
    return sorted(n for n in os.listdir(S.DATA_DIR) if ".corrompido-" in n)


def from_before(file, text):
    """A pasta como a de uma versão sem o banco, com este arquivo dentro."""
    data = S.DATABASE.read("inventario")
    os.remove(S.DATABASE.file)
    S.DATABASE.forget()
    helpers.write_file(S.DATA_FILE, json.dumps(data))
    helpers.write_file(file, text)


class DoesNotOpen(UnitBase):
    """O arquivo dos dados que não abre. Fica uma cópia dele, o app volta à versão anterior mais nova que abre e avisa (até alguém tocar em Entendi,
    também depois de reiniciar); sem versão boa, nada é gravado por cima até importar, restaurar ou começar do zero."""
    BROKEN = '{"rooms": [{"id": "sala", "name": "Sala de es'

    def open_(self):
        st = S.Store()
        st.load()
        S.STORE = st
        return st

    def spoils(self, text=BROKEN, version=False):
        if version:
            self.store.save()  # guarda uma versão com a casa inteira
        helpers.write_file(S.DATABASE.file, text)
        S.DATABASE.forget()

    def test_volta_a_versao_boa_e_avisa_tambem_depois_de_reiniciar(self):
        self.spoils(version=True)
        st = self.open_()
        data = st.history_list()[0]["date"]
        self.assertEqual((st.bad, st.came_back, len(st.data["items"])), (False, data, 38))
        self.assertEqual([bytes_of(os.path.join(S.DATA_DIR, n)) for n in bad()], [self.BROKEN.encode()], "uma cópia do arquivo estragado")
        self.assertEqual(len(S.read_json(S.DATA_FILE)["items"]), 38, "a versão boa virou o arquivo de agora")
        st = self.open_()
        self.assertEqual((st.came_back, len(bad())), (data, 1), "reiniciar não tira o aviso nem faz outra cópia")
        st.got_it()
        self.assertEqual((st.came_back, self.open_().came_back), ("", ""), "o Entendi vale para a casa toda")

    def test_a_versao_cortada_e_pulada(self):
        clock(self)
        self.store.save()
        good = backups()[0]
        helpers.write_file(os.path.join(S.HISTORY_DIR, "inventario-20990101-000000.json"), '{"rooms": [')
        self.spoils()
        st = self.open_()
        self.assertEqual((st.bad, len(st.data["items"])), (False, 38))
        self.assertEqual(st.came_back, next(v["date"] for v in st.history_list() if v["name"] == good))

    def test_vazio_de_verdade_continua_valendo_e_outra_coisa_nao(self):
        for text, bad in (('{"rooms": [], "items": []}', False), ("{}", True), ("null", True), ("[]", True), ('{"rooms": {}, "items": []}', True), ("", True)):
            with self.subTest(texto=text):
                from_before(S.DATA_FILE, text)
                self.assertEqual(self.open_().bad, bad)
                S.DATABASE.write("inventario", helpers.fixture_data())
                S.DATABASE.forget()
                self.open_()  # e o arquivo bom passa para o banco
                self.assertTrue(os.path.exists(S.DATABASE.file))

    def test_sem_versao_boa_nada_e_gravado_por_cima(self):
        self.spoils()
        st = self.open_()
        self.assertEqual((st.bad, st.came_back, st.data["rooms"], st.data["items"]), (True, "", [], []))
        self.open_()
        self.assertEqual(len(bad()), 1, "abrir de novo não faz outra cópia")
        st = S.STORE
        for fn, *a in ((st.create_room, {"name": "Sala"}), (st.create_room, {"kind": "bens"}), (st.create_cat, {"name": "Nova"}), (st.save,),
                       (S.create_backup,), (S.r_export, mock.Mock(), "zip")):
            with self.subTest(fn=fn.__name__):
                self.assertApiError(409, fn, *a, **({"query": {}} if fn is S.r_export else {}), msg_part="Não consegui abrir os dados guardados")
        self.assertEqual((st.data["rooms"], S.backups_list(), backups()), ([], [], []))
        st.snapshot_if_due(force=True, reason="import")
        self.assertEqual(backups(), [], "o arquivo que não abre não vira versão")
        self.assertEqual(bytes_of(S.DATABASE.file), self.BROKEN.encode(), "o arquivo fica como está")

    def test_sem_os_dados_nenhum_anexo_e_apagado(self):
        p = helpers.write_file(os.path.join(S.ATTACHMENTS_DIR, "a" * 24 + ".pdf"), b"%PDF-1.4")
        os.utime(p, (1, 1))
        self.spoils()
        self.open_()
        self.assertEqual((S.attachments_sweep(), os.path.exists(p)), (0, True), "sem os dados, nenhum anexo parece ter dono")

    def test_sem_os_dados_nada_se_confere_sozinho_nem_muda_nos_sensores(self):
        """Uma casa vazia ficaria como conferida, e a automação do Home Assistant veria zero consumíveis e nenhum recall."""
        ha = self.fake_ha()
        self.store.settings.update(ha_sensors=True, news_every=7, news_hora="10:00", recall_mensal=True, recall_hora="09:00")
        self.store.save_settings()
        when = datetime(2026, 11, 4, 12, 0)
        with mock.patch.object(S, "recall_enabled", return_value=True):
            self.assertEqual((S.news_auto_due(when.timestamp()), S.recall_right_away(when)), (True, True))
            self.spoils()
            self.open_()
            self.assertEqual((S.news_auto_due(when.timestamp()), S.recall_right_away(when)), (False, False))
        S.publish_more_sensors(force=True)
        S.publish_recall_sensor(force=True)
        S.record_indicators()
        self.assertEqual((ha.calls("POST"), bytes_of(S.DATABASE.file)), ([], self.BROKEN.encode()))

    def test_importar_ou_comecar_do_zero_resolve(self):
        for manner in ("importar", "zero"):
            with self.subTest(jeito=manner):
                self.spoils()
                st = self.open_()
                if manner == "importar":
                    self.assertIsNone(S.safety_backup("antes-de-importar"), "não há o que guardar")
                    st.replace_all({"rooms": [{"id": "r", "name": "Só um"}], "items": []}, "import")
                else:
                    h = mock.Mock()
                    h.read_body.return_value = {"confirm": True}
                    S.r_erase(h, {})
                self.assertFalse(st.bad)
                self.assertEqual(len(S.read_json(S.DATA_FILE)["rooms"]), 1 if manner == "importar" else 0)
                self.assertEqual(len(bad()), 1, "a cópia do arquivo estragado fica")
                st.create_room({"name": "Copa"})

    def test_o_importar_que_nao_grava_continua_sem_abrir(self):
        self.spoils()
        st = self.open_()
        with mock.patch.object(S.DATABASE, "_by", side_effect=OSError("o banco não abriu: database or disk is full")):
            self.assertApiError(507, st.replace_all, {"rooms": [], "items": []}, "import")
        self.assertTrue(st.bad)
        self.assertEqual(bytes_of(S.DATABASE.file), self.BROKEN.encode(), "o ruim continua no lugar: reiniciar não abre uma casa nova")

    def test_sem_conseguir_guardar_a_copia_nada_muda(self):
        self.spoils(version=True)
        with mock.patch.object(S.shutil, "copy2", side_effect=OSError(errno.ENOSPC, "cheio")):
            st = self.open_()
        self.assertEqual((st.bad, bytes_of(S.DATABASE.file)), (True, self.BROKEN.encode()), "nem com uma versão boa: o arquivo se perderia")
        st.reopen()  # o disco voltou
        self.assertEqual((st.bad, bool(st.came_back), len(st.data["items"])), (False, True, 38))

    def test_sem_conseguir_gravar_a_versao_o_aviso_nao_mente(self):
        self.spoils(version=True)
        with mock.patch.object(S.DATABASE, "_by", side_effect=OSError(errno.ENOSPC, "cheio")):
            st = self.open_()
        self.assertEqual((st.bad, st.came_back, os.path.exists(S.CAME_BACK_FILE)), (True, "", False))

    def test_erro_de_leitura_nao_troca_de_versao(self):
        self.store.save()
        real = S.read_json

        def failure(path, default=None):
            if path == S.DATA_FILE:
                raise OSError(errno.EIO, "Input/output error")
            return real(path, default)
        with mock.patch.object(S, "read_json", failure):
            st = self.open_()
            self.assertEqual((st.bad, st.came_back, bad()), (True, "", []))
        st.reopen()
        self.assertEqual((st.bad, len(st.data["items"])), (False, 38), "a leitura voltou: os dados de agora, sem perder nada")

    def test_opcoes_que_nao_abrem_ficam_guardadas(self):
        from_before(S.SETTINGS_FILE, '{"zones": tr')
        st = self.open_()
        self.assertEqual((st.settings, len(st.data["items"])), ({}, 38))
        self.assertEqual(bytes_of(os.path.join(S.DATA_DIR, "antes-do-sqlite", "settings.json")), b'{"zones": tr')

    def test_um_arquivo_de_apoio_estragado_nao_derruba_a_tela(self):
        for file in (S.SECRETS_FILE, S.APIS_CACHE_FILE, S.REC_FILE, S.PAR_FILE, S.MARKET_FILE, S.USAGE_FILE):
            from_before(file, '{"x": ')
        iid = self.store.data["items"][0]["id"]
        self.assertIsNone(S.vision_key())
        self.assertEqual(S.vision_quota()["usadas"], 0)
        self.assertEqual((S.rec_of(iid), S.par_of(iid), S.usage_summary()["recent"]), ({}, {}, []))


class DoesNotWrite(UnitBase):
    """Com o disco cheio ou com defeito, o pedido dá erro e nada muda na memória: antes, o item recusado já estava na lista, e quem tentava de novo
    ficava com repetidos."""

    def disco(self, number=errno.ENOSPC):
        p = mock.patch.object(S, "write_json_atomic", side_effect=OSError(number, "não gravou"))
        p.start()
        return p

    def test_nenhum_caminho_muda_a_memoria(self):
        st = self.store
        st.settings.update(consumiveis=True, bens=True)
        st.create_items([{"room": "sala", "name": "Para vender", "value": 100}], None)
        vend = st.sell_item(st.data["items"][-1]["id"], 50, None, None)
        cons = st.create_room({"kind": "consumiveis"})["id"]
        spends, other = st.create_items([{"room": cons, "name": "Pasta de polir"}, {"room": cons, "name": "Sabão"}], None)
        iid, before = st.data["items"][0]["id"], json.dumps(st.data, sort_keys=True)
        st.last_snapshot = 0  # a cópia automática também está na hora
        h = mock.Mock()
        h.read_body.return_value = {"confirm": True}
        paths = [
            ("criar", lambda: st.create_items([{"room": "sala", "name": "Disco cheio"}], None)),
            ("editar", lambda: st.update_item(iid, {"name": "Outro nome"}, None)),
            ("vários", lambda: st.update_items([{"id": iid, "zone": "Estante"}], None)),
            ("apagar", lambda: st.delete_item(iid)),
            ("vender", lambda: st.sell_item(iid, 10, None, None)),
            ("desfazer a venda", lambda: st.unsell_item(vend["id"])),
            ("apagar o vendido", lambda: st.delete_sold(vend["id"])),
            ("recebido", lambda: st.mark_received(vend["id"], "Conta")),
            ("anexo", lambda: st.add_attachment(iid, {"file": "b" * 24 + ".pdf", "nome": "Nota", "tipo": "application/pdf", "tam": 1, "em": "2026-11-04"})),
            ("arquivar", lambda: st.archive_item(spends["id"], True, None)),
            ("substituir", lambda: st.substitute(spends["id"], {"id": other["id"]}, None)),
            ("categoria", lambda: st.create_cat({"name": "Ferramentas"})),
            ("apagar a categoria", lambda: st.delete_cat("moveis")),
            ("cômodo", lambda: st.create_room({"name": "Garagem"})),
            ("bens", lambda: st.create_room({"kind": "bens"})),
            ("editar o cômodo", lambda: st.update_room("sala", {"name": "Sala de TV"})),
            ("foto do cômodo", lambda: st.add_room_photo("sala", {"file": "sala-1.jpg"})),
            ("ordem", lambda: st.reorder_rooms(["cozinha", "sala"])),
            ("apagar tudo", lambda: S.r_erase(h, {})),
        ]
        p = self.disco()
        try:
            for name, fn in paths:
                with self.subTest(caminho=name):
                    self.assertApiError(507, fn, msg_part="O disco do Home Assistant está cheio. Nada foi salvo.")
                    self.assertEqual(json.dumps(st.data, sort_keys=True), before)
        finally:
            p.stop()
        st.create_items([{"room": "sala", "name": "Disco cheio"}], None)
        self.assertEqual(sum(i["name"] == "Disco cheio" for i in S.read_json(S.DATA_FILE)["items"]), 1, "liberado o espaço, entra uma vez só")

    def test_as_opcoes_voltam_e_a_causa_que_nao_e_espaco(self):
        self.store.settings.update(zones=True)
        self.store.save_settings()
        p = self.disco(errno.EIO)
        try:
            self.assertApiError(500, S.apply_settings, {"zones": False}, msg_part="Não consegui gravar no disco do Home Assistant. Nada foi salvo.")
        finally:
            p.stop()
        self.assertTrue(self.store.settings["zones"])

    def test_com_o_disco_cheio_o_app_abre(self):
        self.store.save()
        helpers.write_file(os.path.join(S.HISTORY_DIR, S.HISTORY_REASONS), '{"inventario-20200101-000000.json": "import"}')
        p = self.disco()
        try:
            st = S.Store()
            st.load()
            st.settings["recall_mensal"] = True
            with mock.patch.object(S, "STORE", st):
                S.search_migrate()
        finally:
            p.stop()
        self.assertEqual((st.bad, len(st.data["items"])), (False, 38))

    def test_a_copia_cortada_e_a_foto_pela_metade_nao_ficam(self):
        with mock.patch.object(S.os, "replace", side_effect=OSError(errno.ENOSPC, "cheio")):
            self.assertApiError(507, self.store.create_room, {"name": "Garagem"})
        self.assertEqual([n for n in os.listdir(S.HISTORY_DIR) if n.endswith(".tmp")], [])
        import base64
        photo = {"full": base64.b64encode(helpers.jpeg()).decode()}
        before = [sorted(os.listdir(d)) for d in (S.PHOTOS_DIR, S.THUMBS_DIR)]
        with mock.patch.object(S.os, "replace", side_effect=OSError(errno.ENOSPC, "cheio")):
            self.assertApiError(507, S.save_photo, photo)
        self.assertEqual([sorted(os.listdir(d)) for d in (S.PHOTOS_DIR, S.THUMBS_DIR)], before)
        # as fotos de um backup, ao importar
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("photos/nova-1.jpg", helpers.jpeg())
        with zipfile.ZipFile(z) as f, mock.patch.object(S.shutil, "copyfileobj", side_effect=OSError(errno.ENOSPC, "cheio")):
            self.assertApiError(507, S._extract_media, f, msg_part="O disco do Home Assistant está cheio.")
        self.assertEqual(sorted(os.listdir(S.PHOTOS_DIR)), before[0])


class Write(UnitBase):
    def test_revisao_sobe_um_e_data_de_agora(self):
        rev = self.store.data["rev"]
        self.store.save()
        disco = S.read_json(S.DATA_FILE)
        self.assertEqual((self.store.data["rev"], disco["rev"]), (rev + 1, rev + 1))
        self.assertRegex(disco["updatedAt"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$", "com o fuso, sem frações de segundo")
        self.assertEqual(disco["updatedAt"], self.store.data["updatedAt"])

    def test_revisao_em_texto_vira_numero(self):
        self.store.data["rev"] = "7"
        self.store.save()
        self.assertEqual(S.read_json(S.DATA_FILE)["rev"], 8)

    def test_arquivo_legivel_com_acentos(self):
        self.store.save()
        with open(os.path.join(S.HISTORY_DIR, backups()[0]), encoding="utf-8") as f:  # As versões continuam em JSON
            text = f.read()
        self.assertIn('"Escritório"', text, "acentos sem escapar: dá para abrir em qualquer editor")
        self.assertNotIn("\\u00", text)
        self.assertGreater(text.count("\n"), 100, "uma informação por linha")

    def test_gravacao_nao_deixa_temporarios(self):
        for _ in range(3):
            self.store.save()
        self.assertEqual([n for n in os.listdir(S.DATA_DIR) if n.startswith(".tmp-")], [])

    def test_configuracoes_nao_mexem_no_inventario(self):
        before = S.DATABASE.occasion("inventario")
        rev = self.store.data["rev"]
        self.store.settings["zones"] = True
        self.store.save_settings()
        self.assertEqual(S.DATABASE.occasion("inventario"), before)
        self.assertEqual(self.store.data["rev"], rev, "mudar uma opção não muda a revisão do inventário")
        self.assertEqual(backups(), [], "nem guarda versão")


class Versions(UnitBase):
    def test_copia_guarda_o_que_havia_antes_da_gravacao(self):
        clock(self)
        rev, when = self.store.data["rev"], self.store.data["updatedAt"]
        self.store.save()
        backup = S.read_json(os.path.join(S.HISTORY_DIR, backups()[0]))
        self.assertEqual((backup["rev"], backup["updatedAt"]), (rev, when))
        self.assertEqual(S.read_json(S.DATA_FILE)["rev"], rev + 1)

    def test_sem_arquivo_nao_copia(self):
        os.remove(S.DATABASE.file)
        self.store.snapshot_if_due(force=True, reason="import")
        self.assertEqual(backups(), [])
        self.store.save()
        self.assertTrue(os.path.isfile(S.DATABASE.file), "a gravação recria o banco")
        self.assertEqual(backups(), [])

    def test_copia_exatamente_a_cada_10_minutos(self):
        r = clock(self)
        self.store.save()
        self.assertEqual(len(backups()), 1)
        r.passes(S.HISTORY_EVERY - 1)
        self.store.save()
        self.assertEqual(len(backups()), 1, "um segundo antes dos 10 minutos, não")
        r.passes(1)
        self.store.save()
        self.assertEqual(len(backups()), 2, "aos 10 minutos, sim")

    def test_copia_forcada_sem_motivo_e_automatica(self):
        clock(self)
        self.store.snapshot_if_due(force=True)
        self.assertEqual(len(backups()), 1)
        self.assertFalse(os.path.exists(os.path.join(S.HISTORY_DIR, S.HISTORY_REASONS)), "motivo só para importar e restaurar")
        self.assertEqual(self.store.history_list()[0]["reason"], "auto")

    def test_copia_forcada_logo_depois_com_mudanca_copia_de_novo(self):
        r = clock(self, time.time() - 30)
        self.store.snapshot_if_due(force=True, reason="import")
        r.passes(2)
        self.store.create_room({"name": "Depois da cópia"})  # muda o arquivo, dentro dos 10 minutos (sem cópia automática)
        self.assertEqual(len(backups()), 1)
        self.store.snapshot_if_due(force=True, reason="restore")
        self.assertEqual(len(backups()), 2, "o arquivo mudou depois da última cópia")
        self.assertEqual([v["reason"] for v in self.store.history_list()], ["restore", "import"])
        self.assertEqual(self.store.history_list()[0]["rooms"], 7)

    def test_copia_forcada_depois_de_5_segundos_copia_de_novo(self):
        r = clock(self)
        self.store.snapshot_if_due(force=True, reason="import")
        r.passes(5)
        self.store.snapshot_if_due(force=True, reason="restore")
        self.assertEqual(len(backups()), 2)

    def test_duas_copias_no_mesmo_segundo_ficam_as_duas(self):
        # a segunda cópia do mesmo segundo ganha o -2 e não passa por cima da primeira (antes, a de antes de restaurar sumia)
        clock(self, time.time() - 30)
        self.store.snapshot_if_due(force=True, reason="import")
        self.store.create_room({"name": "Depois da cópia"})
        self.store.snapshot_if_due(force=True, reason="restore")
        self.assertEqual(len(backups()), 2, backups())
        item_list = self.store.history_list()
        self.assertEqual([(v["reason"], v["rooms"]) for v in item_list], [("restore", 7), ("import", 6)], "as duas, a mais nova primeiro")
        self.assertTrue(item_list[0]["name"].endswith("-2.json"), item_list[0]["name"])
        self.store.create_room({"name": "Mais um"})
        self.store.snapshot_if_due(force=True, reason="erase")
        self.assertEqual([v["name"][-7:] for v in self.store.history_list()][:2], ["-3.json", "-2.json"], "a terceira ganha o -3")

    def test_guarda_so_history_keep_e_apaga_as_mais_antigas(self):
        r = clock(self)
        done_list = []
        with mock.patch.dict(self.store.settings, versoes_guardar=2):
            for _ in range(4):
                self.store.save()
                done_list.append(backups()[-1])
                r.passes(S.HISTORY_EVERY + 1)
        self.assertEqual(backups(), done_list[-2:])

    def test_o_relogio_que_estava_adiantado_e_foi_acertado(self):
        r = clock(self)
        r.passes(400 * 86400)
        for _ in range(3):
            self.store.save()
            r.passes(S.HISTORY_EVERY + 1)
        future = backups()
        r.passes(-400 * 86400 - 3600)
        self.store.save()
        now = sorted(set(backups()) - set(future))
        self.assertEqual((len(now), len(backups())), (1, 3), "a de agora é feita e fica; sai uma das do futuro")

    def test_as_automaticas_nao_tiram_as_de_antes(self):
        # As automáticas e as de antes de uma mudança contam à parte, 3 de cada (o número da casa); antes, 3 automáticas seguidas tiravam a cópia de antes de
        # importar
        r = clock(self)
        done_list = {True: [], False: []}
        for reason in ("import", "restore", "erase", "import", "auto", "auto", "auto", "auto", "auto"):
            self.store.snapshot_if_due(force=True, reason=reason)
            done_list[reason != "auto"].append(backups()[-1])
            r.passes(10)
        before, autos = done_list[True][-3:], done_list[False][-3:]
        self.assertEqual(backups(), sorted(before + autos), "ficam as 3 de antes e as 3 automáticas mais novas")
        with open(os.path.join(S.HISTORY_DIR, S.HISTORY_REASONS), encoding="utf-8") as f:
            self.assertEqual(sorted(json.load(f)), sorted(before), "o motivos.json só com as que ficaram")
        self.assertEqual([v["reason"] for v in self.store.history_list()][:3], ["auto"] * 3)

    def test_outros_arquivos_da_pasta_ficam(self):
        r = clock(self)
        other_items = ("notas.txt", "inventario-copia.json", "inventario-2026.json")
        for n in other_items:
            helpers.write_file(os.path.join(S.HISTORY_DIR, n), "{}")
        for _ in range(3 + 2):
            self.store.save()
            r.passes(S.HISTORY_EVERY)
        self.assertEqual(len(backups()), 3)
        for n in other_items:
            self.assertTrue(os.path.exists(os.path.join(S.HISTORY_DIR, n)), n)
        self.assertNotIn("notas.txt", [v["name"] for v in self.store.history_list()])

    def test_lista_sem_detalhes_nao_abre_as_copias(self):
        clock(self)
        self.store.save()
        self.assertEqual(set(self.store.history_list(details=False)[0]), {"name", "size", "date"})

    def test_lista_sem_pasta_fica_vazia(self):
        shutil.rmtree(S.HISTORY_DIR)
        self.assertEqual(self.store.history_list(), [])
        self.store.prune_history()  # e não dá erro

    def test_tamanho_e_data_de_cada_copia(self):
        clock(self)
        self.store.save()
        v = self.store.history_list()[0]
        p = os.path.join(S.HISTORY_DIR, v["name"])
        self.assertEqual(v["size"], os.path.getsize(p))
        self.assertLess(abs(datetime.fromisoformat(v["date"]).timestamp() - os.path.getmtime(p)), 1)
        self.assertEqual((v["items"], v["rooms"], v["reason"]), (38, 6, "auto"))


class StoreQueries(UnitBase):
    def test_tem_dados_so_com_comodos(self):
        self.store.data["items"] = []
        self.assertTrue(self.store.has_data())

    def test_sem_comodos_nem_itens_nao_tem_dados(self):
        self.store.data["items"], self.store.data["rooms"] = [], []
        self.assertFalse(self.store.has_data())

    def test_publico_tem_so_o_que_a_tela_usa(self):
        self.store.data["segredo"] = "não vai"
        self.store.settings["ai_entity"] = "ai_task.x"
        out = self.store.public()
        self.assertEqual(set(out), {"rev", "updatedAt", "rooms", "items", "cats", "consCats", "sold", "odiados", "amados", "lentNames"})
        self.assertEqual((out["rev"], len(out["rooms"]), len(out["items"]), len(out["cats"])), (self.store.data["rev"], 6, 38, 15))

    def test_publico_sem_data_de_atualizacao(self):
        self.store.data.pop("updatedAt")
        self.assertIsNone(self.store.public()["updatedAt"])


class ReplaceAll(UnitBase):
    def new_item(self, **kw):
        return {"rooms": [{"id": "r", "name": "Único"}], "items": [{"id": "i1", "room": "r", "name": "Coisa"}], **kw}

    def test_revisao_do_arquivo_maior_e_respeitada(self):
        self.store.replace_all(self.new_item(rev=500))
        self.assertEqual(self.store.data["rev"], 501)
        self.assertEqual(S.read_json(S.DATA_FILE)["rev"], 501)

    def test_arquivo_invalido_nao_muda_nada(self):
        before = S.DATABASE.occasion("inventario")
        rev = self.store.data["rev"]
        self.assertApiError(400, self.store.replace_all, {"rooms": "x", "items": []})
        self.assertEqual((self.store.data["rev"], len(self.store.data["items"])), (rev, 38))
        self.assertEqual(S.DATABASE.occasion("inventario"), before)
        self.assertEqual(backups(), [], "nem guarda cópia")

    def test_configuracoes_continuam(self):
        self.store.settings.update(zones=True, ai=False)
        self.store.save_settings()
        self.store.replace_all(self.new_item())
        self.assertEqual(self.store.settings, {"zones": True, "ai": False})
        self.assertEqual(S.read_json(S.SETTINGS_FILE), {"zones": True, "ai": False})

    def test_ordem_do_arquivo_e_normalizada(self):
        d = {"rooms": [{"id": "a", "name": "A", "order": 7}, {"id": "b", "name": "B", "order": 3}, {"id": "c", "name": "C"}], "items": []}
        self.store.replace_all(d)
        self.assertEqual([(r["id"], r["order"]) for r in self.store.data["rooms"]], [("c", 0), ("b", 1), ("a", 2)])

    def test_arquivo_sem_formato_ganha_formato(self):
        self.store.replace_all(self.new_item())
        disco = S.read_json(S.DATA_FILE)
        self.assertEqual((disco["format"], disco["schema"]), ("inventario-casa", 1))
        self.assertEqual(disco["rooms"][0]["code"], "R")


class Revision(UnitBase):
    def test_cada_operacao_de_comodo_sobe_um(self):
        operations = [
            ("criar", lambda: self.store.create_room({"name": "Garagem"})),
            ("editar", lambda: self.store.update_room("garagem", {"name": "Garagem coberta"})),
            ("foto", lambda: self.store.add_room_photo("garagem", {"file": "sala-1.jpg"})),
            ("ordem", lambda: self.store.reorder_rooms(["garagem"])),
            ("excluir", lambda: self.store.delete_room("garagem")),
        ]
        for name, fn in operations:
            with self.subTest(operacao=name):
                rev = self.store.data["rev"]
                fn()
                self.assertEqual(self.store.data["rev"], rev + 1)
                self.assertEqual(S.read_json(S.DATA_FILE)["rev"], rev + 1)

    def test_operacao_recusada_nao_muda_revisao_nem_arquivo(self):
        before = S.DATABASE.occasion("inventario")
        rev = self.store.data["rev"]
        refused = [
            (400, self.store.delete_room, "sala"), (404, self.store.delete_room, "nao-existe"),
            (404, self.store.update_room, "nao-existe", {"name": "X"}), (400, self.store.add_room_photo, "sala", {"file": "sumiu.jpg"}),
            (400, self.store.create_room, {"name": ""}), (400, self.store.update_room, "sala", {"code": "--"}),
        ]
        for status, fn, *args in refused:
            with self.subTest(fn=fn.__name__, args=args):
                self.assertApiError(status, fn, *args)
        self.assertEqual(self.store.data["rev"], rev)
        self.assertEqual(S.DATABASE.occasion("inventario"), before)


if __name__ == "__main__":
    unittest.main()
