"""Quantas cópias cada casa guarda, de quanto em quanto tempo e quanto deixa livre: a mesma faixa na tela, no Python e no Node, e o Todas que não enche o disco."""
import importlib.util
import json
import subprocess
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

SHARED = Path(__file__).resolve().parents[1]


def load():
    pack = types.ModuleType("shared")
    pack.__path__ = [str(SHARED / "python")]
    with mock.patch.dict(sys.modules, {"shared": pack}):
        spec = importlib.util.spec_from_file_location("shared.kept_copies", SHARED / "python" / "kept_copies.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


K = load()
EVERY = {**K.NUMBERS, **K.DELETED_NUMBERS, **K.HISTORY_NUMBERS, **K.VOICE_NUMBERS}


def node(code):
    out = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8", timeout=60, check=True, cwd=SHARED)
    return json.loads(out.stdout)


class TestSameRange(unittest.TestCase):
    def test_a_tela_o_python_e_o_node(self):
        there = node("import { COPY_NUMBERS as a } from './node/kept-copies.js'; import * as b from './browser/number-field.js'; console.log(JSON.stringify([a, { ...b.COPY_NUMBERS, ...b.DELETED_NUMBERS, ...b.HISTORY_NUMBERS, ...b.VOICE_NUMBERS }]));")
        for where in there:
            self.assertEqual({k: [x["start"], x["low"], x["high"], x.get("unlimited", "")] for k, x in where.items()},
                             {k: [x.start, x.low, x.high, x.unlimited] for k, x in EVERY.items()})
        free = node("import { FREE_NUMBERS as f } from './browser/number-field.js'; console.log(JSON.stringify(f));")["google_pct"]
        self.assertEqual((free["start"], free["low"], free["high"], free["start"] in free["ready"]), (90, 10, 100, True), "o do google_limits.py")
        photos = node("import { WITH_PHOTOS as a } from './node/kept-copies.js'; import { PHOTO_NUMBERS as b } from './browser/number-field.js'; console.log(JSON.stringify([a, b]));")
        side = K.PHOTO_NUMBERS["foto_lado"]
        self.assertEqual([[x["foto_lado"][k] for k in ("start", "low", "high")] for x in photos], [[side.start, side.low, side.high]] * 2)
        for key, x in there[1].items():
            self.assertIn(x["start"], x["ready"], f"{key}: o de início é um dos botões")
        self.assertEqual({k: x["label"] for k, x in there[0].items()}, {k: x.label for k, x in EVERY.items()})


class TestHowMany(unittest.TestCase):
    def test_o_numero_da_casa(self):
        self.assertEqual([K.how_many(aj, "backup_guardar", ".") for aj in (None, {}, {"backup_guardar": 30}, {"backup_guardar": -1}, {"backup_guardar": "x"})], [10, 10, 30, 10, 10])
        self.assertEqual((K.surplus([5, 4, 3], 2), K.surplus([5, 4, 3], 0)), ([3], []), "com o Todas, nenhuma sai")
        self.assertEqual((K.surplus([9, 8, 3, 2, 1], 3, made=3), K.surplus([3, 2, 1], 2, made=3), K.surplus([3, 2], 1, made=7)), ([9, 8], [1], [2]),
                         "a feita agora nunca sai; as de data no futuro (o relógio estava adiantado) são as primeiras")
        self.assertEqual((K.days({}), K.days({"backup_dias": 1}), K.spare({}), K.spare({"backup_livre": 500})), (7, 1, 2_000_000_000, 500_000_000))

    def test_duas_no_mesmo_segundo(self):
        at = "config-20261230-101010"
        before = [f"{at}-zerar.json", f"{at}-restaurar.json", "config-20261230-101009-restaurar.json", "config-20261230-101008-importar.json"]
        self.assertEqual(K.surplus(before, 3, made=before[1]), [before[3]], "a de antes de começar do zero, do mesmo segundo, é de agora: sai a mais velha")
        ahead = "correria-2027-01-01-000000-zero.zip"
        dashed = ["correria-2026-12-30-101010-zero.zip", "correria-2026-12-30-101010-restaurar.zip", "correria-2026-12-29-101010-importar.zip"]
        self.assertEqual(K.surplus([ahead, *dashed], 3, made=dashed[1]), [ahead], "a do futuro continua a primeira a sair")

    def test_o_todas_nao_enche_o_disco(self):
        every = {"backup_guardar": 0, "versoes_guardar": 0}
        with mock.patch.object(K.shutil, "disk_usage", return_value=mock.Mock(free=999_999_999)):
            self.assertEqual((K.how_many(every, "backup_guardar", "."), K.how_many(every, "versoes_guardar", ".")), (10, 3))
        with mock.patch.object(K.shutil, "disk_usage", return_value=mock.Mock(free=1_000_000_000)):
            self.assertEqual(K.how_many(every, "backup_guardar", "."), 0)
        with mock.patch.object(K.shutil, "disk_usage", side_effect=OSError):
            self.assertEqual(K.how_many(every, "backup_guardar", "."), 0, "sem a resposta do sistema, vale que há espaço")

    def test_o_node_igual(self):
        got = node("import { howMany as h, everyDays, spare } from './node/kept-copies.js'; import { changes, toolFields } from './node/house-numbers.js'; import { COPY_NUMBERS } from './node/kept-copies.js';"
                   "const all = { backup_guardar: 0 }, low = () => 999999999, off = () => { throw new Error('x'); };"
                   "let bad = ''; try { changes(COPY_NUMBERS, { backup_dias: 0 }); } catch (e) { bad = e.message; }"
                   "console.log(JSON.stringify([h({}, 'backup_guardar', '.', low), h(all, 'backup_guardar', '.', low), String(h(all, 'backup_guardar', '.', () => 1e9)), String(h(all, 'backup_guardar', '.', off)),"
                   "h({ versoes_guardar: 30 }, 'versoes_guardar', '.'), everyDays({ backup_dias: 1 }), spare(null), changes(COPY_NUMBERS, { versoes_guardar: 0, backup_dias: 1 }), bad, toolFields(COPY_NUMBERS).backup_guardar]));")
        self.assertEqual(got, [10, 10, "Infinity", "Infinity", 30, 1, 2_000_000_000,
                               [{"key": "backup_dias", "value": 1, "text": "De quantos em quantos dias criar o backup sozinho: 1 dia"},
                                {"key": "versoes_guardar", "value": 0, "text": "Quantas Versões anteriores ficam, das automáticas e das de antes de uma mudança: Todas"}],
                               "backup_dias: de 1 a 90 dias.", {"type": "integer", "description": "Quantos backups ficam na pasta share. De 1 a 1000 backups, ou 0 para «Todos»."}])


if __name__ == "__main__":
    unittest.main()
