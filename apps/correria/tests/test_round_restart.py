"""A ronda continua de onde parou depois de o app reiniciar, na tela e no WhatsApp. A que está em andamento fica no ronda_agora.json, gravada no fim
de cada passo; ao abrir, a parada há mais de 12 horas (2, no WhatsApp) sai sozinha. Apps, cômodos e pessoas de mentira; a hora é sempre dita pelo
teste."""
import io
import json
import os
import time
import unittest
import zipfile
import unittest.mock as mock

import tests.base  # põe a pasta do app no caminho

assert tests.base
from tests.test_rounds import Base, S

CONFIG = os.path.join(os.path.dirname(__file__), "..", "config.yaml")
NUMBER = "5511999990001"
WA = "wa:" + S.whatsapp.canonical(NUMBER)
ANA = {"id": "person.ana", "nome": "Ana"}


class Restarting(Base):
    def setUp(self):
        super().setUp()
        S.finish_rounds()
        S.WA_ROUNDS.clear()
        for clean in (S.finish_rounds, S.WA_ROUNDS.clear, S.build_rounds, lambda: S._remove_datum(S.MINE_FILE)):
            self.addCleanup(clean)
        self.home()
        p = mock.patch.object(S, "answer_ai", return_value=("TOTAL: 5\nVocê tem 5 tarefas.", ["ResolvIA"], False))
        self.ia = p.start()
        self.addCleanup(p.stop)

    def kept(self):
        return S.read_json(S.ROUND_NOW_FILE)

    def restart(self, hour_list=0.0):
        """O app fecha (a memória vai embora) e abre tantas horas depois do último passo."""
        S.ACTIVE_ROUNDS.clear()
        S.back_rounds(time.time() + hour_list * 3600)

    def step(self, action="proxima", **more):
        st, r = self.j("/api/ronda", {"acao": action, **more})
        self.assertEqual(st, 200, r)
        return r["ronda"]

    def start(self):
        return self.step("iniciar", ronda="casa", onde="Sala")["ativa"]

    def active(self):
        return self.j("/api/rondas")[1]["ativa"]

    def test_continua_de_onde_parou_na_tela(self):
        self.start()
        before = self.step()["ativa"]
        self.assertEqual(before["n"], 2)
        self.restart(11.9)
        self.assertEqual(self.active(), before, "a mesma etapa, do mesmo cômodo")
        n = len(self.j("/api/conversa")[1]["mensagens"])
        self.assertEqual(self.step()["ativa"]["n"], 3, "a Próxima segue dali")
        self.assertEqual(len(self.j("/api/conversa")[1]["mensagens"]), n + 2, "na mesma conversa")

    def test_a_parada_ha_mais_de_doze_horas_sai(self):
        self.start()
        self.restart(12.1)
        self.assertIsNone(self.active())
        self.assertFalse(os.path.exists(S.ROUND_NOW_FILE), "e o arquivo some com ela")

    def test_no_whatsapp_valem_as_duas_horas_dele(self):
        for hour_list, stays in ((1.9, True), (2.1, False)):
            S.whatsapp_round(NUMBER, ANA, "ronda da casa na cozinha")
            S.whatsapp_round(NUMBER, ANA, "próxima")
            self.restart(hour_list)
            self.assertEqual(WA in S.ACTIVE_ROUNDS, stays, hour_list)
            if stays:
                self.assertIn("(3 de ", S.whatsapp_round(NUMBER, ANA, "próxima")[0].splitlines()[0])

    def test_gravada_so_com_a_pergunta_ja_na_conversa(self):
        """O app fecha com a IA pensando: a ronda volta na etapa que a pessoa está lendo, e não numa que ela não viu."""
        self.start()
        in_middle = []
        self.ia.side_effect = lambda *a, **k: in_middle.append(self.kept()["u-ana"]["i"]) or ("TOTAL: 1\nUm.", ["InventarIA"], False)
        self.step()
        self.step()
        self.assertTrue(in_middle, "uma das duas etapas pergunta à IA")
        self.assertLess(in_middle[-1], self.kept()["u-ana"]["i"])
        self.assertEqual(self.kept()["u-ana"]["i"], S.ACTIVE_ROUNDS["u-ana"]["i"])

    def test_o_que_tira_a_ronda_do_arquivo(self):
        def finish():
            for _ in range(60):
                if not self.step()["ativa"]:
                    return
        ed = next(r for r in S.round_editor()["rondas"] if r["id"] == "casa")
        change = {"acao": "salvar", "ronda": {"id": "casa", "nome": "Ronda da minha casa", "onde": True, "etapas": [{"de": e["de"], "id": e["id"]} for e in ed["etapas"]]}}
        for name, does in (("Sair", lambda: self.step("sair")), ("a última etapa", finish), ("Nova conversa", lambda: self.j("/api/conversa/nova", {})),
                          ("mudar uma ronda", lambda: self.j("/api/rondas/editor", change)), ("Começar do zero", lambda: self.j("/api/dados/zerar", {"confirmar": True}))):
            self.start()
            self.assertIn("u-ana", self.kept(), name)
            with mock.patch.object(S.admin_only, "manages", return_value=True):
                does()
            self.assertEqual(self.kept(), {}, name)
            self.restart()
            self.assertIsNone(self.active(), name)

    def test_a_de_uma_pessoa_nao_mexe_na_da_outra(self):
        self.start()
        S.whatsapp_round(NUMBER, ANA, "ronda de compras")
        self.assertEqual(set(self.kept()), {"u-ana", WA})
        self.step("sair")
        self.assertEqual(set(self.kept()), {WA})

    def test_com_as_rondas_desligadas_nada_volta(self):
        self.start()
        S.save_config({"rondas_on": False})
        self.restart()
        self.assertEqual((S.ACTIVE_ROUNDS, self.kept()), ({}, {}))

    def test_a_versao_nova_tirou_uma_etapa(self):
        """Ficam as que existem, e ela continua na mesma, ou na seguinte quando foi a de agora que saiu."""
        self.start()
        self.step()
        d = self.kept()
        stages = d["u-ana"]["etapas"]
        self.assertEqual(d["u-ana"]["i"], 1)

        def go_back(new_list, i):
            d["u-ana"].update(etapas=new_list, i=i)
            with open(S.ROUND_NOW_FILE, "w", encoding="utf-8") as f:
                json.dump(d, f)
            self.restart()
            r = S.ACTIVE_ROUNDS.get("u-ana")
            return r and (r["etapas"][r["i"]], r["etapas"])
        self.assertEqual(go_back(["saiu", *stages], 2), (stages[1], stages), "uma de antes saiu")
        self.assertEqual(go_back([stages[0], "saiu", *stages[1:]], 1), (stages[1], stages), "saiu a de agora")
        self.assertEqual(go_back([stages[0], "saiu"], 1), (stages[0], stages[:1]), "saiu a última")
        self.assertEqual(go_back(stages, len(stages) - 1), (stages[-1], stages), "a que estava na última continua nela")
        self.assertIsNone(go_back(["saiu"], 0))
        d["u-ana"]["id"] = "ronda-que-nao-existe"
        self.assertIsNone(go_back(stages, 0))

    def test_um_arquivo_que_nao_e_o_nosso(self):
        for text in ("{", "[]", '{"u-ana": 1}', '{"u-ana": {"id": "casa"}}', '{"u-ana": {"id": "casa", "onde": "", "i": "a", "etapas": ["feita"], "opcoes": [], "em": 1}}'):
            with open(S.ROUND_NOW_FILE, "w", encoding="utf-8") as f:
                f.write(text)
            self.restart()
            self.assertEqual(S.ACTIVE_ROUNDS, {}, text)
            self.assertIsNotNone(self.start(), "e dá para começar outra")
            self.step("sair")

    def test_o_disco_cheio_nao_para_a_ronda(self):
        spoken_list = []
        with mock.patch.object(S, "write_file", side_effect=OSError(28, "No space left on device")), mock.patch.object(S, "log", lambda *a: spoken_list.append(" ".join(map(str, a)))):
            S.ACTIVE_ROUNDS["u-ana"] = {"id": "casa", "onde": "Sala", "i": 0, "etapas": ["feita"], "opcoes": []}
            S.store_round("u-ana")
        self.assertIn("u-ana", S.ACTIVE_ROUNDS)
        self.assertTrue(any("não consegui guardar" in d for d in spoken_list), spoken_list)

    def test_fora_do_exportar_e_dos_backups(self):
        self.start()
        self.assertNotIn("ronda_agora.json", zipfile.ZipFile(io.BytesIO(S.export_zip())).namelist())
        self.assertNotIn("ronda_agora.json", S.backups.FILES)
        with open(CONFIG, encoding="utf-8") as f:
            outside = f.read().split("backup_exclude:")[1]
        self.assertIn('- "**/ronda_agora.json"', outside, "nem no backup do Home Assistant")

    def test_o_app_abre_e_elas_voltam(self):
        """O main chama o back_rounds antes de atender: a primeira mensagem do WhatsApp já pode ser da ronda."""
        with open(S.__file__, encoding="utf-8") as f:
            body = f.read().split("def main(")[1]
        self.assertLess(body.index("back_rounds()"), body.index("WebhookServer("))


if __name__ == "__main__":
    unittest.main()
