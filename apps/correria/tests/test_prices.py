"""Os preços do models.dev (prices.py): a leitura do dia, o que vale antes da tabela fixa, o valor absurdo, o modelo novo e o gasto que já foi somado.
Sem rede: um models.dev de mentira. Dados inventados."""
import gzip
import json
import os
import time
import unittest
import unittest.mock as mock
from datetime import date, datetime

from tests.base import ServidorFalso, importar_servidor, pasta_temp, remover
from tests.test_central import CLAUDE, GEMINI, Base

S = importar_servidor()
from ai import central as C  # noqa: E402
from ai import prices as PR  # noqa: E402
from ai import provider_apis as P  # noqa: E402
from shared import internet  # noqa: E402

DAY = 24 * 3600


def cost(entry, out, read=None, write=None, big=None, size=272000):
    row = {"input": entry, "output": out, **({"cache_read": read} if read is not None else {}), **({"cache_write": write} if write is not None else {})}
    return dict(row, **({"tiers": [dict(cost(*big), tier={"type": "context", "size": size})]} if big else {}))


def catalog(**changes):
    """A resposta do models.dev, só com o que interessa e um pouco do que não interessa."""
    models = {"anthropic": {"claude-opus-5-6": cost(4, 20, 0.2, 5), "claude-haiku-4-5-20251001": cost(1, 5, 0.1, 1.25), "claude-haiku-5-5": cost(0.1, 0.5, 0.01, 0.125, (0.6, 2.5, 0.05, 0.625), 100000)},
              "google": {"gemini-helium": dict(cost(1.5, 7.5, 0.075), input_audio=1.5), "gemini-3.8-flash": cost(1.5, 7.5, 0.15), "gemma-4-31b-it": cost(0, 0)},
              "openai": {"gpt-6.2-sol": cost(2, 10, 0.1, 2.5, (4, 15, 0.2, 5)), "gpt-image-2": None}}
    for name, value in changes.items():
        source = {"claude": "anthropic", "gemini": "google"}.get(name.split("_")[0], "openai")
        models[source][name.replace("__", ".").replace("_", "-")] = value
    return {"mistral": {"models": {"mistral-large": {"cost": cost(9, 9)}}},
            **{k: {"id": k, "models": {i: {"id": i, **({"cost": c} if c is not None else {})} for i, c in v.items()}} for k, v in models.items()}}


class WithModelsDev:
    def models_dev(self, answer, status=200, zipped=True):
        """answer: o que ele responde (um dicionário, ou os bytes como estão)."""
        body = answer if isinstance(answer, bytes) else json.dumps(answer).encode()

        def give(h, c):
            if zipped:
                h.cabecalhos = {"Content-Encoding": "gzip"}
            return status, gzip.compress(body) if zipped else body
        self.dev = ServidorFalso({"/api.json": give})
        self.addCleanup(self.dev.fechar)
        for target, k, v in ((PR, "URL", self.dev.url + "/api.json"), (internet, "REDE_LOCAL_TESTE", True)):
            p = mock.patch.object(target, k, v)
            p.start()
            self.addCleanup(p.stop)
        return self.dev


class TestPrices(WithModelsDev, unittest.TestCase):
    def setUp(self):
        self.path, self.logs, self.time = os.path.join(pasta_temp(self), "precos_ia.json"), [], time.time()
        self.addCleanup(self.reset)

    def reset(self):
        P.LATEST.clear()
        C.PRICES_FROM["month"] = P.PRECOS_DE

    def prices(self):
        return PR.Prices(self.path, self.logs.append, lambda: self.time)

    def read(self, answer, **kw):
        self.models_dev(answer, **kw)
        p = self.prices()
        p.refresh()
        return p

    def test_a_good_answer(self):
        p = self.read(catalog(claude_nova_1=cost(3, 9, 0.3, 4), claude_opus_5_6=cost(3, 15, 0.15, 3.75)))
        self.assertEqual(P.preco("claude-opus-5-6"), (3.0, 15.0, 0.15, 3.75), "o de lá vale antes da tabela")
        self.assertEqual(P.preco("claude-nova-1"), (3.0, 9.0, 0.3, 4.0), "um modelo que a tabela não tem")
        self.assertEqual(P.preco("claude-haiku-4-5"), (1.0, 5.0, 0.1, 1.25), "o id de lá tem a data")
        self.assertEqual(P.preco("gemini-helium"), (1.5, 7.5, 0.0, 0.0), "no Gemini, o cache vem dentro da entrada")
        self.assertEqual(P.preco("claude-sonnet-5-6"), P.PRECOS["claude-sonnet-5-6"], "o que não veio fica na tabela fixa")
        self.assertIsNone(P.preco("mistral-large"))
        self.assertAlmostEqual(P.custo("claude-haiku-5-5", {"entrada": 200_000}), 0.12, msg="o pedido grande, pelo preço de lá")
        self.assertAlmostEqual(P.custo("claude-opus-5-6", {"entrada": 1e6, "buscas": 2}), 3 + 2 * P.BUSCA_CLAUDE, msg="a busca continua na tabela daqui")
        self.assertEqual((p.day(), C.PRICES_FROM["month"]), (date.today().isoformat(), date.today().isoformat()[:7]))
        self.assertEqual(self.logs, [])
        with open(self.path, encoding="utf-8") as f:
            self.assertEqual(sorted(json.load(f)), ["em", "precos"])

    def test_the_price_of_2027_only_in_2027(self):
        self.read(catalog())
        self.assertEqual([P.preco("gemini-3.8-flash", d)[:2] for d in (date(2026, 12, 31), date(2027, 1, 1))], [(0.75, 3.75), (1.5, 7.5)])
        self.reset()
        self.assertEqual(P.preco("gemini-3.8-flash", date(2027, 1, 1))[:2], (1.5, 7.5), "e na reserva também")

    def test_once_a_day_also_after_a_restart(self):
        dev = self.models_dev(catalog())
        self.prices().refresh()
        P.LATEST.clear()
        p = self.prices()
        self.assertEqual(P.preco("gpt-6.2-sol"), (2.0, 10.0, 0.1, 2.5))
        self.assertIn("gpt-6.2-sol", P.LATEST, "o guardado vale ao ligar")
        p.refresh()
        self.time += DAY - 60
        p.refresh()
        self.assertEqual(len(dev.pedidos), 1)
        self.time += 120
        p.refresh()
        self.assertEqual(len(dev.pedidos), 2)

    def test_absurd_values_keep_the_one_before(self):
        self.read(catalog(claude_opus_5_6=cost(3, 15, 0.15, 3.75)))
        self.time += DAY + 1
        bad = {"claude_opus_5_6": cost(61, 15, 0.15, 3.75), "claude_haiku_5_5": cost(-1, 0.5), "gemini_helium": cost("1.5", 7.5), "gpt_6__2_sol": cost(2, 0.4, 0.1, 2.5),
               "gpt_7_sol": cost(5000, 10), "gpt_7_luna": cost(1, 5, 0.1, 1, (100, 500, 1, 1)), "gpt_7_terra": cost(True, 5), "gpt_7_vega": cost(0, 0), "gpt_7_nova": "caro"}
        p = self.read(catalog(**bad))
        self.assertEqual([P.preco(m) for m in ("claude-opus-5-6", "claude-haiku-5-5", "gemini-helium", "gpt-6.2-sol")],
                         [(3.0, 15.0, 0.15, 3.75), (0.1, 0.5, 0.01, 0.125), (1.5, 7.5, 0.0, 0.0), (2.0, 10.0, 0.1, 2.5)])
        self.assertEqual([P.preco(f"gpt-7-{x}") for x in ("sol", "luna", "terra", "vega", "nova")], [None] * 5)
        self.assertEqual(p.day(), datetime.fromtimestamp(self.time).date().isoformat(), "os outros valem")
        self.assertIn("preço estranho de", self.logs[0])
        for name in ("claude-opus-5-6", "claude-haiku-5-5", "gemini-helium", "gpt-6.2-sol", "gpt-7-sol", "gpt-7-luna", "gpt-7-terra", "gpt-7-vega", "gpt-7-nova"):
            self.assertIn(name, self.logs[0])
        self.assertTrue(PR.is_jump((1, 1), (1, 21)) and PR.is_jump((1, 1), (0.04, 1)) and not PR.is_jump((1, 1, 0), (20, 0.05, 9)))

    def test_out_of_the_air_tries_the_next_hour(self):
        p = self.prices()
        p.refresh()  # sem o de mentira, o endereço não é da internet: nem abre
        self.assertIn("o models.dev não respondeu", self.logs[0])
        self.assertEqual((p.day(), P.LATEST, os.path.exists(self.path)), ("", {}, False), "vale a tabela fixa")
        self.models_dev({}, status=503)
        p.refresh()
        self.assertIn("503", self.logs[1])
        dev = self.models_dev(catalog())
        p.refresh()
        self.assertEqual((len(dev.pedidos), p.day() != ""), (1, True))

    def test_a_strange_answer_waits_for_the_next_day(self):
        for answer, kw, why in ((b"<html>oi</html>", {}, "não abre"), ([1], {}, "sem nenhum preço"), ({"openai": {"models": []}, "google": 1}, {}, "sem nenhum preço")):
            self.logs.clear()
            p = self.read(answer, **kw)
            p.refresh()
            self.assertEqual(len(self.dev.pedidos), 1, why)
            self.assertIn(why, self.logs[0])
            self.assertEqual(P.LATEST, {})
        self.logs.clear()
        self.read(b"xx", zipped=False)
        self.assertIn("não abre", self.logs[0])
        with mock.patch.object(PR, "MAX_BYTES", 500):
            for zipped in (True, False):  # o arquivo que cresce ao abrir
                self.logs.clear()
                p = self.read(b" " * 100_000, zipped=zipped)
                self.assertIn("grande demais", self.logs[0])
        broken = self.models_dev(catalog())
        broken.rotas["/api.json"] = lambda h, c: (setattr(h, "cabecalhos", {"Content-Encoding": "gzip"}), (200, b"nada"))[1]
        self.logs.clear()
        self.prices().refresh()
        self.assertIn("comprimida não abre", self.logs[0])

    def test_a_broken_file_is_ignored(self):
        for saved in ("{torto", '{"em": "ontem", "precos": {"gpt-6.2-sol": {"preco": [1, 1, 1, 1]}}}', '{"em": "2026-12-29T10:00:00-03:00", "precos": {"gpt-6.2-sol": {"preco": [1, "x", 1, 1]}, "b": 3}}',
                      '{"em": "2026-12-29T10:00:00-03:00", "precos": {"gpt-6.2-sol": {"preco": [1, 1, 1, 1], "grande": [2]}}}', '{"precos": []}'):
            with open(self.path, "w", encoding="utf-8") as f:
                f.write(saved)
            self.assertEqual((self.prices().day(), P.preco("gpt-6.2-sol")), ("", P.PRECOS["gpt-6.2-sol"]), saved)

    def test_no_room_on_the_disk(self):
        with mock.patch.object(C, "_gravar_json", side_effect=OSError("cheio")):
            self.read(catalog(claude_opus_5_6=cost(3, 15)))
        self.assertEqual(P.preco("claude-opus-5-6")[:2], (3.0, 15.0), "vale até reiniciar")
        self.assertIn("não consegui guardar", self.logs[0])


class TestServer(WithModelsDev, Base):
    def setUp(self):
        super().setUp()
        remover(S.PRICES.path)
        S.PRICES.asked_at = None
        S.PRICES._use({})
        self.addCleanup(lambda: (S.PRICES._use({}), remover(S.PRICES.path)))

    def test_what_was_spent_does_not_change(self):
        """O custo de cada pedido é somado na hora dele: o preço novo só vale daí em diante."""
        dev = self.models_dev(catalog(claude_opus_5_6=cost(8, 40, 0.4, 10)))
        S.conferir_modelos()
        self.assertEqual(dev.pedidos, [], "sem uma chave que gasta, nada sai")
        S.salvar_config({"claude_chave": CLAUDE, "gemini_chave": GEMINI})
        self.assertEqual((S.custo_estado()["precos_em"], S.custo_estado()["precos_de"]), ("", P.PRECOS_DE))
        S.registrar_direta("conversa:claude", "claude-opus-5-6", {"entrada": 1_000_000}, 1.0, None)
        S.conferir_modelos()
        S.conferir_modelos()
        self.assertEqual(len(dev.pedidos), 1)
        self.assertEqual(S.custo_estado()["mes"], 4.0)
        S.registrar_direta("conversa:claude", "claude-opus-5-6", {"entrada": 1_000_000}, 1.0, None)
        state = S.custo_estado()
        self.assertEqual((state["mes"], state["precos_em"]), (12.0, date.today().isoformat()))
        models = {m["id"]: m.get("preco") for m in S.estado()["central"]["claude"]["modelos"]}
        self.assertEqual((models["claude-opus-5-6"], models["claude-sonnet-5-6"]), ([8.0, 40.0], [2.0, 10.0]), "o preço que a lista de modelos mostra")
        st, r = self.central("gerar", {"ia": "correria.claude", "task_name": "x", "instructions": "Diga olá"})
        self.assertEqual((st, r["uso"]["precos_de"]), (200, date.today().isoformat()[:7]))


if __name__ == "__main__":
    unittest.main()
