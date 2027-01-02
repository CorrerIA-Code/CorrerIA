"""As escolhas do CorrerIA (services/config.py), o Tavily (integrations/tavily.py) e as tabelas vivas (data/tables.py) no limite: o que é aceito, o que cada escolha mexe e a conta do mês. Sem rede."""
import contextlib
import io
import json
import os
import unittest
import unittest.mock as mock

from tests.base import import_server, temp_folder

import_server()
from ai import openrouter  # noqa: E402
from data import tables as B  # noqa: E402
from integrations import tavily as T  # noqa: E402
from services import config as C  # noqa: E402

NOW = 1_800_000_000.0
MB = 1024 * 1024


class Base(unittest.TestCase):
    def swap(self, target, name, value):
        p = mock.patch.object(target, name, value)
        p.start()
        self.addCleanup(p.stop)
        return value


class TheChoices(Base):
    def setUp(self):
        self.swap(C.settings, "CONFIG_FILE", os.path.join(temp_folder(self), "config.json"))
        state = mock.patch.dict(C.settings.STATE)
        state.start()
        self.addCleanup(state.stop)
        self.models = self.swap(C.context, "MODELS", mock.Mock(item_list=lambda *a: [{"id": "pago/modelo"}, {"id": "gratis/modelo:free"}]))
        for target, name in ((C.providers, "publish_central"), (C.number_options, "publish"), (C.mcp_server, "_try"), (C.alexa_devices.ALEXA, "wakes")):
            self.swap(target, name, mock.Mock())

    def refused(self, **body):
        with self.assertRaises(ValueError, msg=str(body)[:80]) as e:
            C.save_config(body)
        return str(e.exception)

    def save(self, **body):
        C.save_config(body)
        return C.load_config()

    def test_the_price_of_the_kwh(self):
        """De um centavo a dez reais; um real é um preço como os outros."""
        self.assertEqual([C.kwh_price(v) for v in (0, 1, "1,00", 0.01, 10, "R$ 0,95", "0")], [0, 1, 1, 0.01, 10, 0.95, 0])
        for v in (10.5, 0.009, "abc", -1):
            self.assertRaises(ValueError, C.kwh_price, v)
            self.assertEqual(C.kwh_price(v, silenced=True), 0)

    def test_the_end_of_a_secret(self):
        self.assertEqual([C._end(s) for s in ("", "1234567", "12345678", "123456789")], ["", "••••", "••••5678", "••••6789"])

    def test_whatsapp_without_a_choice(self):
        """Sem a pessoa escolher, está ligado quando tem o número e o token."""
        for c, on in (({"numero_id": "1", "token": "x"}, True), ({"numero_id": "1", "token": ""}, False), ({"numero_id": "", "token": "x"}, False), ({"whatsapp": False, "numero_id": "1", "token": "x"}, False)):
            self.assertIs(C.wa_enabled(c), on)

    def test_the_token_and_the_secret(self):
        """Oito letras bastam. Só uma chave secreta nova apaga o aviso de assinatura errada."""
        for k in ("token", "segredo"):
            self.assertIn("incomplet", self.refused(**{k: "1234567"}))
            self.assertEqual(self.save(**{k: "12345678"})[k], "12345678")
        for body, gone in (({"token": "outro-token"}, False), ({"segredo": "12345678"}, False), ({"segredo": "chave-nova"}, True)):
            C.settings.STATE["assinatura_errada"] = "ontem"
            self.save(**body)
            self.assertEqual(C.settings.STATE["assinatura_errada"] is None, gone, body)

    def test_the_lists(self):
        """A lista cheia ainda vale; o que não é uma lista é recusado com a frase, e não derruba o pedido."""
        people = [f"person.p{n}" for n in range(31)]
        for k in ("resumo_para", "aprovar_para"):
            self.assertEqual(self.save(**{k: people[:30]})[k], people[:30])
            self.assertIn("pessoas da casa", self.refused(**{k: people}))
        with mock.patch.object(C, "MAX_CARDS", 2):
            self.assertEqual(self.save(graficos_ordem=["cotas", "hoje"])["graficos_ordem"], ["cotas", "hoje"])
            self.assertIn("ordem dos cartões", self.refused(graficos_ordem=["cotas", "hoje", "uso_ia"]))
        self.assertIn("ordem dos cartões", self.refused(graficos_ordem=5))

    def test_the_days_of_a_round(self):
        """De 0 a 365, em número."""
        kind = next(iter(C.rounds.ROUNDS))
        self.assertEqual(self.save(ronda_prazo={"ronda": kind, "dias": 365})["ronda_prazos"][kind], 365)
        for days in (366, "5", True, None, -1):
            self.assertEqual(self.refused(ronda_prazo={"ronda": kind, "dias": days}), "Escolha de 1 a 365 dias.")

    def test_the_free_model(self):
        """Sem os pagos, o modelo pago escolhido volta para o grátis; um grátis escolhido fica, e com os pagos ligados fica qualquer um."""
        self.swap(openrouter, "is_free", lambda model: model.endswith(":free"))
        for paid, model, kept in ((True, "pago/modelo", "pago/modelo"), (False, "pago/modelo", openrouter.FREE), (False, "gratis/modelo:free", "gratis/modelo:free"), (True, "gratis/modelo:free", "gratis/modelo:free")):
            self.assertEqual(self.save(openrouter_pagos=paid, openrouter_modelo=model)["openrouter_modelo"], kept)

    def test_what_each_choice_moves(self):
        """Apagar uma chave tira a lista de modelos dela, e só a dela; cada aviso acorda quem precisa com qualquer uma das duas escolhas."""
        self.save(claude_chave="")
        self.assertEqual([c.args for c in self.models.delete.call_args_list], [("claude",)])
        self.models.delete.reset_mock()
        self.save(claude_chave="sk-ant-" + "a" * 30)
        self.models.delete.assert_not_called()
        for body, target in (({"quieto_de": "22:00", "quieto_ate": "07:00"}, C.number_options.publish), ({"ronda_dias": 5}, C.mcp_server._try), ({"alexa_compras": False}, C.alexa_devices.ALEXA.wakes.set), ({"ia_on": True}, None)):
            for m in (C.number_options.publish, C.mcp_server._try, C.alexa_devices.ALEXA.wakes.set):
                m.reset_mock()
            self.save(**body)
            self.assertEqual([m is target for m in (C.number_options.publish, C.mcp_server._try, C.alexa_devices.ALEXA.wakes.set)], [m.called for m in (C.number_options.publish, C.mcp_server._try, C.alexa_devices.ALEXA.wakes.set)], body)

    def test_the_rounds_need_the_ai(self):
        self.assertEqual([bool(C.enabled_rounds({"rondas_on": a, "ia_on": b})) for a, b in ((True, True), (True, False), (False, True))], [True, False, False])

    def test_the_old_memories(self):
        """Só uma lista de verdade vai para a memória da casa."""
        for kept, moved in ((["Ana é alérgica a amendoim"], 1), ([], 0), ("texto", 0), (None, 0)):
            with mock.patch.object(C.store, "read_json", lambda f, k=kept: {"lista": k}), mock.patch.object(C.ai_memory, "do_merge", return_value=1) as merge, mock.patch.object(C.os, "remove"), \
                    mock.patch.object(C.settings, "log"):
                C.migrate_memories()
            self.assertEqual(merge.call_count, moved, kept)


class TheTavily(Base):
    def setUp(self):
        self.state, self.threads, self.now = {}, [], NOW
        self.t = T.Tavily("x", lambda path: dict(self.state), self.write, lambda: {"tavily_key": "tvly-inventada", "tavily_on": True}, lambda *a: None)
        self.swap(T.time, "time", lambda: self.now)

    def write(self, path, text):
        self.state = json.loads(text)

    def test_the_biggest_answer(self):
        """Uma resposta de quase dois megabytes chega inteira."""
        text = json.dumps({"results": ["a" * (2 * MB - 100)]})
        with mock.patch.object(T.key_domains, "open_with_key", lambda *a, **k: io.BytesIO(text.encode())):
            self.assertEqual(T._ask("tvly-inventada", "/search"), json.loads(text))

    def test_the_account_of_the_month(self):
        """Vale o limite que acaba antes: o da chave ou o do plano. Zero usado é um número."""
        for answer, got in (({"key": {"usage": 900, "limit": 1000}, "account": {"plan_usage": 50, "plan_limit": 200}}, (900, 1000)), ({"key": {"usage": 0, "limit": 1000}}, (0, 1000)), ({"key": {"usage": 1, "limit": 1000}}, (1, 1000)),
                            ({"key": {"usage": 5}}, (5, None)), ({"account": {"plan_usage": 10, "plan_limit": 20}, "key": {"usage": 10, "limit": None}}, (10, 20)), ({}, (0, None))):
            self.assertEqual(T.read_usage(answer), got, answer)

    def sync(self, used, **state):
        self.state = state
        with mock.patch.object(T, "_ask", lambda *a, **k: {"key": {"usage": used, "limit": 100}}):
            self.t.sync(self.now)
        return self.state.get("wait_until"), self.state.get("spent")

    def test_when_the_credits_come_back(self):
        """A espera só acaba quando os créditos tinham acabado e voltaram."""
        for used, before, after in ((5, True, (0, False)), (100, True, (77, True)), (5, False, (77, False))):
            self.assertEqual(self.sync(used, spent=before, wait_until=77, error="x"), after)

    def test_every_six_hours(self):
        """A conta é relida depois de seis horas, e o cartão a pede sozinho."""
        self.swap(T.threading, "Thread", lambda target, daemon: mock.Mock(start=lambda: self.threads.append(target)))
        for age, asks in ((6 * 3600 - 1, 0), (6 * 3600, 1), (None, 1)):
            self.threads.clear()
            self.state = {"synced": NOW - age} if age else {}
            self.t.card()
            self.assertEqual(len(self.threads), asks, age)
            self.assertEqual(self.sync(5, **self.state)[1] is False, bool(asks))


class TheTables(Base):
    def refused(self, f, data):
        with self.assertRaises(ValueError):
            f(data)

    def test_the_airports(self):
        names = [a + b + c for a in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" for b in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]
        self.assertEqual(len(names), 17576)
        for data in ({"GRU": "S"}, {"GRU": "a" * 60}, dict.fromkeys(names, "Cidade")):
            B.check_airports(data)
        for data in ({}, [], "GRU", {"GRU": "a" * 61}, {"GRU": ""}, {"gru": "São Paulo"}, {"GRU": 5}):
            self.refused(B.check_airports, data)

    def test_the_addresses(self):
        """A tabela de antes de um endereço novo ainda vale; o que não é uma tabela, não."""
        data = B.OTHERS.data(B.ADDRESSES)
        B.check_services(data)
        B.check_services({"telegram": data["telegram"]})
        self.refused(B.check_services, {"telegram": "https://golpe.exemplo"})
        self.refused(B.check_services, [])

    def test_the_bands_of_the_air(self):
        good = B.OTHERS.data(B.LIMITS)
        B.check_limits({**good, "ar_da_rua": [1, 2, 3, 4, 2000]})
        for bands in ([0, 2, 3, 4, 5], [1, 2, 3, 4, 2001], [1, 2, 3, 4], [2, 1, 3, 4, 5]):
            self.refused(B.check_limits, {**good, "ar_da_rua": bands})

    def test_the_price_of_whatsapp(self):
        for free, price in ((0, 0), (1_000_000, 1), (1000, 0.5)):
            B.check_whatsapp_price({"gratis_por_mes": free, "dolar_por_resposta": price})
        for free, price in ((-1, 0), (1_000_001, 0), ("1", 0), (None, 0), (1, 1.5), (1, -0.1), (1, "0")):
            self.refused(B.check_whatsapp_price, {"gratis_por_mes": free, "dolar_por_resposta": price})

    def test_who_hears_the_voice(self):
        with mock.patch.object(B, "speech_notice", lambda i: "vai ao Google"):
            self.assertEqual(B.with_speech_notices({"a": 1, "opcoes": [{"id": "correria.gemini"}, {"id": "stt.casa"}]})["opcoes"], [{"id": "correria.gemini", "aviso": "vai ao Google"}, {"id": "stt.casa"}])
            self.assertEqual(B.with_speech_notices({})["opcoes"], [])

    def refresh(self, changed, ai=True, searches=(1, 1), leaving=(1, 1), failed=(0, 0)):
        left, limits = iter(leaving), iter(searches)
        others = mock.Mock(refresh=lambda force: {"changed": list(changed), "failed": [1] * failed[1]}, data=lambda name: {"saem": next(left)})
        with contextlib.ExitStack() as s:
            for name, value in (("OTHERS", others), ("TABLES", mock.Mock(refresh=lambda force: {"failed": [1] * failed[0]})), ("_prices", lambda: 1), ("searches", lambda *a: next(limits)), ("for_screen", lambda ai: [])):
                s.enter_context(mock.patch.object(B, name, value))
            r = B.refresh_now(ai)
        return r["changed"], r["failed"]

    def test_what_changed(self):
        """O nome do que mudou; a do Google só com outro número; sem a IA, nada do que é só dela; e quantas não vieram, das duas."""
        names, google = B.OTHER_NAMES, B.google_limits.TABLE
        self.assertEqual(self.refresh([B.AIRPORTS, "sem-nome"]), ([names[B.AIRPORTS]], 0))
        self.assertEqual([self.refresh([google], searches=s)[0] for s in ((1, 1), (1, 2))], [[], [names[google]]])
        self.assertEqual([self.refresh([B.WHATSAPP, B.AIRPORTS], ai=ai)[0] for ai in (True, False)], [[names[B.WHATSAPP], names[B.AIRPORTS]], [names[B.AIRPORTS]]])
        self.assertEqual(self.refresh([], failed=(3, 1))[1], 4)


if __name__ == "__main__":
    unittest.main()
