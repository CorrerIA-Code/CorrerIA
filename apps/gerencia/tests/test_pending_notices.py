"""O aviso que nenhum celular recebeu, com o Home Assistant reiniciando bem na hora: ele contava como mandado, e se perdia. O Home Assistant é de mentira; as pessoas
e os valores são inventados (Ana, Beto)."""
import os
import unittest
from datetime import datetime, timedelta
from unittest import mock

from tests.base import home_already_using, import_server
S = import_server()
from tests.test_notices import HINT_SP, A, Replacing, fake_ha, fake_ws  # noqa: E402

REFUSED = ("mobile_app_celular_da_ana", "mobile_app_relogio_da_ana")
LATER = timedelta(minutes=11)
OFFER = {"id": "td:x", "eq": {"grupo": "pre", "valor": 14.0}, "passa": "alvo", "nome": "Tesouro Prefixado 2032", "indexador": "pre", "taxa": 14.0}
PROMO = {"id": "promo:netflix:1", "nome": "Netflix", "preco": 9.9, "visto": ""}


class Refusing(unittest.TestCase):
    def setUp(self):
        home_already_using(S.DATA_DIR)
        for path in (S.WAITING_FILE, S.TIPS_FILE, S.OPPORT_FILE, S.PROMOS_FILE):
            if os.path.exists(path):
                os.remove(path)
        self.addCleanup(S._notify_at.clear)
        S._last_try["at"] = None
        self.sent = []
        self.ha(REFUSED)

    def ha(self, failure=()):
        """failure: os celulares que o Home Assistant recusa; None, ele nem responde."""
        rest = fake_ha(self.sent, failure) if failure is not None else mock.Mock(side_effect=S.HaError("fora"))
        Replacing(self, TIP_NOTICES=A.Notices(rest, fake_ws, lambda *a: None), IA_MOCK=True)

    def options(self, **aj):
        with S.LOCK:
            d = S.load()
            d["ajustes"].update(aj)
            S.save(d, version=False)
        return S.load()

    def messages(self):
        return [body["message"] for target, body in self.sent if target == "mobile_app_celular_da_ana"]


class TestWithWhatCountsNow(Refusing):
    """A dica, a oportunidade e a promoção: sem a marca de avisadas, a próxima tentativa leva as que ainda valem."""

    def test_a_dica_vai_na_proxima_volta(self):
        d = self.options(dicas_aviso=True, dicas_para=["person.ana"])
        with mock.patch.object(S, "valid_tips", return_value=[dict(HINT_SP, real=40.0)]):
            self.assertEqual(S.notify_tips(d), 0)
            self.assertNotIn("avisadas", S.read_tips())
            self.ha()
            self.assertEqual(S.notify_tips(d), 2)
            self.assertEqual(S.notify_tips(d), 0, "uma vez só")

    def test_a_oportunidade_e_a_promocao_em_10_minutos(self):
        d, now = self.options(op_aviso=True, op_para=["person.ana"]), datetime.now().timestamp()
        with mock.patch.object(S, "oport_all", return_value=[]), mock.patch.object(S.rate_opportunities, "rate", return_value=[OFFER]), \
                mock.patch.object(S, "promos_on", return_value=True), mock.patch.object(S, "promos_state", return_value={"promocoes": [PROMO]}):
            self.assertEqual((S.notify_opportunity(d), S.notify_promos(d)), (0, 0))
            self.assertEqual((S.oport_read(), S.promos_read()), ({}, {}), "nenhuma ficou como avisada")
            self.ha()
            S.notify_again(d, now + 60)
            self.assertEqual(self.sent, [], "ainda não deu os 10 minutos")
            S.notify_again(d, now + 700)
            self.assertEqual(self.messages(), ["• Tesouro Prefixado 2032: 14,00% ao ano", "• Netflix: R$ 9,90 por mês"])
            S.notify_again(d, now + 1400)
            self.assertEqual((S.notify_opportunity(d), S.notify_promos(d), len(self.messages())), (0, 0, 2), "cada uma uma vez")


class TestThatWait(Refusing):
    """Os benefícios achados, o preço da luz e a fatura do e-mail: o texto não dá para refazer depois, e o aviso espera."""

    def setUp(self):
        super().setUp()
        self.options(ben_auto=True, ben_para=["person.ana"], en_aviso=True, en_para=["person.ana"], email_aviso=True, email_para=["person.ana"])

    def test_os_beneficios_e_o_preco_da_luz(self):
        now = datetime.now()
        self.assertEqual(S.ben_auto_end([("Banco Azul · Ana", ["Frete grátis"])]), 0)
        with mock.patch.object(S, "_energy_read", side_effect=[{"preco": 0.9}, {"preco": 0.95}]), mock.patch.object(S, "_energy_write"), mock.patch.object(S, "energy_fetch_price"):
            self.assertEqual(S.energy_price_auto(), 0)
        self.ha(None)
        self.assertEqual(S.retry_waiting(now + LATER), 0, "ainda fora do ar")
        self.ha()
        self.assertEqual(S.retry_waiting(now + LATER + timedelta(minutes=1)), 0, "de 10 em 10 minutos")
        self.assertEqual(S.retry_waiting(now + 2 * LATER), 4, "os dois avisos, nos dois celulares da Ana")
        self.assertEqual(self.messages(), ["• Banco Azul · Ana: Frete grátis", "O kWh foi de R$ 0,90 para R$ 0,95. A conta de luz já usa o novo."])
        self.assertFalse(os.path.exists(S.WAITING_FILE))
        self.assertEqual(S.retry_waiting(now + 3 * LATER), 0)

    def test_a_fatura_so_enquanto_espera_a_conferencia(self):
        it = {"id": "aaaaaaaaaaaa", "de": "Banco Azul <fatura@bancoazul.exemplo>", "estado": "conferir", "resultado": {"lancamentos": [{"tipo": "despesa", "valor": 45.5, "descricao": "Feira"}]}}
        for state, received in (("feito", 0), ("conferir", 2)):
            self.ha(REFUSED)
            self.assertEqual(S.notify_statement(it), 0)
            self.ha()
            with mock.patch.object(S, "read_emails", return_value={"itens": [dict(it, estado=state)], "vistos": []}):
                self.assertEqual(S.retry_waiting(datetime.now() + LATER), received, state)
            self.assertFalse(os.path.exists(S.WAITING_FILE))
        self.assertEqual(self.messages(), ["• Banco Azul: 1 lançamento · R$ 45,50"])

    def test_o_que_nao_espera_mais(self):
        found = [("Banco Azul · Ana", ["Frete grátis"])]
        S.ben_auto_end(found)
        self.ha()
        self.assertEqual(S.retry_waiting(datetime.now() + timedelta(days=3, minutes=1)), 0, "um aviso de três dias atrás")
        self.assertFalse(os.path.exists(S.WAITING_FILE))
        self.ha(REFUSED)
        S.ben_auto_end(found)
        self.ha()
        self.options(ben_auto=False)
        self.assertEqual(S.retry_waiting(datetime.now() + LATER), 0, "a chave desligada")
        self.assertFalse(os.path.exists(S.WAITING_FILE))
        self.options(ben_auto=True)
        self.ha(REFUSED)
        S.ben_auto_end(found)
        S.reset_extras()
        self.assertFalse(os.path.exists(S.WAITING_FILE), "o Começar do zero")
        self.assertEqual(self.sent, [])


if __name__ == "__main__":
    unittest.main()
