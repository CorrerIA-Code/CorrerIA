"""Uso da IA (app/usage_estimate.py): as chamadas da IA do WhatsApp e da tela, contadas aqui (o Home Assistant não
devolve tokens nem custo), por dia, tipo e resultado; os tokens estimados pelo tamanho do texto."""
import os
import shutil
import tempfile
import unittest
from datetime import date, datetime, timedelta

from tests.base import import_server
S = import_server()
from shared import usage_estimate  # noqa: E402


class Usage(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="correria-uso-")
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.u = usage_estimate.Usage(os.path.join(self.folder, "uso_ia.json"))

    def test_resultado(self):
        self.assertEqual(usage_estimate.result(None), "ok")
        for m in ("Quota exceeded", "HTTP 429", "RESOURCE_EXHAUSTED", "rate limit", "Too Many Requests", "sem cota"):
            self.assertEqual(usage_estimate.result(m), "cota", m)
        for m in ("invalid json", "fora do formato", "could not parse", "Não deu para ler a resposta da IA. Tente de novo."):
            self.assertEqual(usage_estimate.result(m), "formato", m)
        self.assertEqual(usage_estimate.result("O Home Assistant respondeu 500."), "erro")

    def test_conta_por_dia_tipo_e_resultado(self):
        today = datetime(2026, 11, 10, 9, 30)
        self.u.record("whatsapp", 4000, 400, 3.24, now=today)
        self.u.record("conversa", 800, 0, 1.0, "HTTP 429", now=today)
        self.u.record("conversa", 100, 100, 0.5, "O Home Assistant respondeu 500.", now=today - timedelta(days=2))
        self.u.record("whatsapp", 40, 0, 0.1, now=today - timedelta(days=40))
        r = self.u.summary(today.date())
        self.assertEqual({k: r["hoje"][k] for k in ("chamadas", "erros", "cota", "tokens")}, {"chamadas": 2, "erros": 0, "cota": 1, "tokens": 1100 + 200})
        self.assertEqual(r["hoje"]["tipos"], {"whatsapp": 1, "conversa": 1})
        self.assertEqual((r["semana"]["chamadas"], r["semana"]["erros"]), (3, 1))
        self.assertEqual(r["mes"]["chamadas"], 3, "o de 40 dias atrás é de outro mês")
        self.assertEqual([d["chamadas"] for d in r["dias"]], [0, 0, 0, 0, 1, 0, 2])
        self.assertEqual(r["dias"][-1]["dia"], "2026-11-10")
        self.assertEqual([(c["tipo"], c["resultado"]) for c in r["ultimas"][:3]], [("whatsapp", "ok"), ("conversa", "erro"), ("conversa", "cota")])
        self.assertEqual([d["cota"] for d in r["dias"]][-1], 1, "0.15.0: a cota de cada dia, para a legenda do dia tocado")
        self.assertNotIn("erro", r["ultimas"][0], "deu certo: sem motivo")
        self.assertEqual(r["ultimas"][1]["erro"], "O Home Assistant respondeu 500.", "0.15.0: o motivo, embaixo da chamada")

    def test_guarda_120_dias_e_40_chamadas(self):
        d0 = datetime(2026, 1, 1, 12)
        for i in range(130):
            self.u.record("whatsapp", 4, 0, 0, now=d0 + timedelta(days=i))
        u = self.u.read()
        self.assertEqual(len(u["dias"]), 120)
        self.assertEqual(len(u["ultimas"]), usage_estimate.LATEST)
        self.assertEqual(min(u["dias"]), (d0 + timedelta(days=10)).date().isoformat())
        for chosen, stay in ((200, 150), (0, 1150)):  # a casa que escolheu guardar mais; 0 é o Sempre
            self.u.options = lambda c=chosen: {"uso_ia_dias": c}
            days = len(self.u.read()["dias"])
            for i in range(stay - days):
                self.u.record("whatsapp", 4, 0, 0, now=d0 + timedelta(days=130 + (days - 120) + i))
            self.assertEqual(len(self.u.read()["dias"]), stay)

    def test_arquivo_estragado(self):
        with open(self.u.file, "w") as f:
            f.write("[1, 2")
        self.assertEqual(self.u.summary(date(2026, 11, 10))["hoje"]["chamadas"], 0)
        self.u.record("conversa", 8, 8, 1, now=datetime(2026, 11, 10, 8))
        self.assertEqual(self.u.summary(date(2026, 11, 10))["hoje"]["chamadas"], 1)

    def test_a_ia_conta_o_canal(self):
        """call_ai conta cada chamada com o canal da pergunta (o WhatsApp ou a conversa da tela), também as que falham."""
        import unittest.mock as mock
        u = usage_estimate.Usage(os.path.join(self.folder, "s.json"))
        with mock.patch.object(S, "USAGE", u), mock.patch.object(S, "TOKEN", "x"), \
                mock.patch.object(S, "ha_post", return_value={"service_response": {"data": {"resposta": "oi"}}}):
            S.CHANNEL.kind = "whatsapp"
            self.assertEqual(S.call_ai("pergunta"), {"resposta": "oi"})
        with mock.patch.object(S, "USAGE", u), mock.patch.object(S, "TOKEN", "x"), mock.patch.object(S, "ha_post", return_value={}):
            S.CHANNEL.kind = "conversa"
            with self.assertRaises(S.ia.AiError):
                S.call_ai("outra")
        r = u.summary()
        self.assertEqual(r["hoje"]["tipos"], {"whatsapp": 1, "conversa": 1})
        self.assertEqual(r["hoje"]["erros"], 1)


if __name__ == "__main__":
    unittest.main()
