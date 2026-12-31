"""Uso da IA no servidor: o dia (usage_day), a cota (is_quota), o registro de cada chamada (record_usage, AiCall),
o resumo da tela (usage_summary), o sensor no Home Assistant (publish_usage_sensor, remove_usage_sensor) e a
pergunta em texto à IA (ai_call_text) com o Home Assistant simulado. Complementa o test_ia.py, sem repetir."""
import json
import os
import time
import unittest
from datetime import datetime, timedelta
import unittest.mock as mock

from _boot import UnitBase, helpers, server as S
from fake_ha import DEFAULT_STATES, TOKEN

MIDNIGHT_UTC = 1767225600  # 2026-01-01 00:00 UTC
DEFAULT = "padrão do Home Assistant"


def day(behind=0) -> str:
    return S.usage_day(time.time() - behind * 86400)


def write_usage(days: dict, recent: list | None = None):
    """Escreve o arquivo de uso direto, sem disparar o sensor em segundo plano."""
    S.write_json_atomic(S.USAGE_FILE, {"days": days, "recent": recent or []})


def saved_usage() -> dict:
    return S.read_json(S.USAGE_FILE, {}) or {}


def failure(error):
    raise error


class WithHA(UnitBase):
    """Um Home Assistant simulado para a classe toda (subir e parar custa meio segundo), zerado a cada teste."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._ha = helpers.FakeHA(media_root=S.MEDIA_ROOT)
        cls.addClassCleanup(cls._ha.stop)

    def setUp(self):
        super().setUp()
        ha = self.ha = self._ha
        with ha.lock:
            ha.requests.clear()
        ha.token, ha.states, ha.ai_error = TOKEN, json.loads(json.dumps(DEFAULT_STATES)), None
        ha.ai_reply = lambda kind, payload: json.dumps({"items": []})
        ha.conversation_reply = lambda payload: '{"erro": "sem_busca"}'
        for p in (mock.patch.object(S, "SUPERVISOR_TOKEN", ha.token), mock.patch.object(S, "HA_API", ha.api), mock.patch.object(S, "HA_WS", ha.ws)):
            p.start()
            self.addCleanup(p.stop)


class Day(UnitBase):
    def test_sem_fuso_o_dia_vira_as_tres_da_manha_utc(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("TZ", None)
            self.assertEqual(S.usage_day(MIDNIGHT_UTC + 3 * 3600 - 1), "2025-12-31", "23h59 em Brasília ainda é o dia anterior")
            self.assertEqual(S.usage_day(MIDNIGHT_UTC + 3 * 3600), "2026-01-01", "meia-noite em Brasília")

    @unittest.skipUnless(hasattr(time, "tzset"), "o Windows não tem o time.tzset")
    def test_com_fuso_no_ambiente_usa_o_fuso(self):
        before = os.environ.get("TZ")

        def back():
            if before is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = before
            time.tzset()
        self.addCleanup(back)
        os.environ["TZ"] = "JST-9"  # UTC+9, sem precisar da base de fusos
        time.tzset()
        self.assertEqual(S.usage_day(MIDNIGHT_UTC - 5 * 3600), "2026-01-01", "19h UTC de 31/12 já é 1º de janeiro no Japão")

    def test_sem_argumento_e_o_dia_de_agora(self):
        self.assertEqual(S.usage_day(), S.usage_day(time.time()))


class Quota(UnitBase):
    def test_sem_mensagem_nao_e_cota(self):
        for msg in (None, "", 0):
            with self.subTest(msg=msg):
                self.assertFalse(S.is_quota(msg))

    def test_cota_ignora_maiusculas_e_minusculas(self):
        for msg in ("QUOTA EXCEEDED", "Rate Limit hit", '{"status": "resource_exhausted"}'):
            with self.subTest(msg=msg):
                self.assertTrue(S.is_quota(msg))

    def test_cota_le_o_texto_de_um_erro(self):
        self.assertTrue(S.is_quota(S.ApiError(502, "429 Too Many Requests")))
        self.assertTrue(S.is_quota(S.QUOTA_MSG), "a frase da pessoa também é cota (os lotes param com ela)")

    def test_erros_comuns_nao_sao_cota(self):
        for msg in ("Sem resposta do Home Assistant (timed out).", "500 Internal Server Error", "Entity not found.", "A IA não devolveu resposta."):
            with self.subTest(msg=msg):
                self.assertFalse(S.is_quota(msg))


class CallLog(UnitBase):
    def test_tokens_estimados_por_quatro_caracteres(self):
        S.record_usage("foto", "", 30, 10, 1, 0.5, "ok")
        self.assertEqual(saved_usage()["recent"][0]["tokens"], 10)
        self.assertEqual(saved_usage()["days"][day()]["tokens"], 10)

    def test_erros_contam_formato_sem_busca_e_erro_mas_nao_ok_nem_cota(self):
        for result in ("ok", "cota", "formato", "sem_busca", "erro"):
            S.record_usage("busca", "", 1, 1, 0, 0.1, result)
        d = saved_usage()["days"][day()]
        self.assertEqual((d["calls"], d["errors"], d["quota"]), (5, 3, 1))

    def test_segundos_arredondados_a_um_decimo(self):
        S.record_usage("foto", "", 1, 1, 0, 2.345, "ok")
        S.record_usage("foto", "", 1, 1, 0, 1.0, "ok")
        u = saved_usage()
        self.assertEqual(u["recent"][1]["seconds"], 2.3)
        self.assertEqual(u["days"][day()]["seconds"], 3.3)

    def test_ultima_chamada_vem_primeiro(self):
        S.record_usage("foto", "", 1, 1, 0, 0.1, "ok")
        S.record_usage("fala", "", 1, 1, 0, 0.1, "erro")
        self.assertEqual([(r["kind"], r["result"]) for r in saved_usage()["recent"]], [("fala", "erro"), ("foto", "ok")])

    def test_entidade_vazia_fica_como_padrao_do_home_assistant(self):
        S.record_usage("foto", "", 1, 1, 0, 0.1, "ok")
        u = saved_usage()
        self.assertEqual(u["recent"][0]["entity"], DEFAULT)
        self.assertEqual(u["days"][day()]["entities"], {DEFAULT: 1})

    def test_conta_por_entidade_escolhida(self):
        S.record_usage("foto", "ai_task.google_ai_task", 1, 1, 1, 0.1, "ok")
        S.record_usage("busca", "conversation.google_generative_ai", 1, 1, 0, 0.1, "ok")
        S.record_usage("foto", "ai_task.google_ai_task", 1, 1, 1, 0.1, "ok")
        self.assertEqual(saved_usage()["days"][day()]["entities"], {"ai_task.google_ai_task": 2, "conversation.google_generative_ai": 1})

    def test_imagens_somadas_no_dia(self):
        S.record_usage("foto", "", 1, 1, 1, 0.1, "ok")
        S.record_usage("catalogo", "", 1, 1, 1, 0.1, "ok")
        S.record_usage("fala", "", 1, 1, 0, 0.1, "ok")
        self.assertEqual(saved_usage()["days"][day()]["images"], 2)

    def test_cada_chamada_guarda_a_hora_com_fuso(self):
        S.record_usage("foto", "", 1, 1, 0, 0.1, "ok")
        at = datetime.fromisoformat(saved_usage()["recent"][0]["at"])
        self.assertIsNotNone(at.tzinfo)
        self.assertLess(abs(at.timestamp() - time.time()), 60)

    def test_soma_no_dia_que_ja_existia(self):
        write_usage({day(): {"calls": 5, "tokens": 100, "kinds": {"foto": 5}, "entities": {DEFAULT: 5}}})
        S.record_usage("foto", "", 40, 0, 1, 0.1, "ok")
        d = saved_usage()["days"][day()]
        self.assertEqual((d["calls"], d["tokens"], d["kinds"], d["entities"]), (6, 110, {"foto": 6}, {DEFAULT: 6}))


class MeasuredCall(UnitBase):
    def last(self) -> dict:
        return S.usage_summary()["recent"][0]

    def test_chamada_sem_erro_registra_ok(self):
        with S.AiCall("foto", "ai_task.x", "prompt") as c:
            c.answer("resposta")
        self.assertEqual((self.last()["result"], self.last()["kind"], self.last()["entity"]), ("ok", "foto", "ai_task.x"))

    def test_erro_comum_registra_erro_e_repassa_o_mesmo_erro(self):
        error = S.ApiError(504, "Sem resposta do Home Assistant (timed out).")
        with self.assertRaises(S.ApiError) as cm:
            with S.AiCall("catalogo", "", "p"):
                failure(error)
        self.assertIs(cm.exception, error)
        self.assertEqual(self.last()["result"], "erro")

    def test_cota_reconhecida_em_erro_que_nao_e_do_app(self):
        with self.assertRaises(RuntimeError):
            with S.AiCall("fala", "", "p"):
                failure(RuntimeError("Quota exceeded for model"))
        self.assertEqual(self.last()["result"], "cota")

    def test_resultado_marcado_vale_mais_que_o_erro(self):
        with self.assertRaises(S.ApiError):
            with S.AiCall("busca", "", "p") as c:
                c.result = "sem_busca"
                failure(S.ApiError(502, "429 Too Many Requests"))
        self.assertEqual(self.last()["result"], "sem_busca", "não conta como cota quando já se sabe o motivo")

    def test_tempo_da_chamada_medido(self):
        durations, real = iter([1000.0, 1003.26]), time.time
        with mock.patch.object(S.time, "time", side_effect=lambda: next(durations, None) or real()):
            with S.AiCall("foto", "", "p"):
                pass
        self.assertEqual(self.last()["seconds"], 3.3)

    def test_tokens_somam_instrucoes_e_resposta_em_texto(self):
        with S.AiCall("foto", "", "a" * 100) as c:
            c.answer("b" * 20)
        self.assertEqual(self.last()["tokens"], 30)

    def test_resposta_em_objeto_conta_acentos_como_um_caractere(self):
        with S.AiCall("foto", "", "") as c:
            c.answer({"n": "ção"})  # '{"n": "ção"}' tem 12 caracteres; escapado teria 24
        self.assertEqual(self.last()["tokens"], 3)

    def test_resposta_que_nao_vira_json_conta_zero(self):
        with S.AiCall("foto", "", "a" * 40) as c:
            c.answer({"x": object()})
        self.assertEqual(self.last()["tokens"], 10, "só as instruções")

    def test_sem_resposta_conta_so_as_instrucoes(self):
        with self.assertRaises(S.ApiError):
            with S.AiCall("foto", "", "a" * 80):
                failure(S.ApiError(502, "falhou"))
        self.assertEqual(self.last()["tokens"], 20)

    def test_instrucoes_vazias_nao_quebram(self):
        with S.AiCall("foto", "", None) as c:
            c.answer("")
        self.assertEqual(self.last()["tokens"], 0)

    def test_imagens_da_chamada_vao_para_o_registro(self):
        with S.AiCall("catalogo", "", "p", images=1):
            pass
        self.assertEqual(self.last()["images"], 1)
        self.assertEqual(S.usage_summary()["today"]["images"], 1)

    def test_uso_corrompido_nao_derruba_a_chamada(self):
        helpers.write_file(S.USAGE_FILE, "{quebrado")
        with S.AiCall("foto", "", "p") as c:
            c.answer("ok")
            result = "chegou ao fim"
        self.assertEqual(result, "chegou ao fim")


class Summary(UnitBase):
    def test_sem_uso_tudo_zerado(self):
        u = S.usage_summary()
        zeroed = {"calls": 0, "errors": 0, "quota": 0, "tokens": 0, "images": 0, "seconds": 0, "custo_usd": 0, "kinds": {}, "entities": {}}
        self.assertEqual((u["today"], u["week"], u["month"]), (zeroed, zeroed, {**zeroed, "custo_tipos": {}}))
        self.assertEqual((u["recent"], u["since"]), ([], None))
        self.assertEqual([d["calls"] for d in u["days"]], [0] * 7)

    def test_sete_dias_em_ordem_terminando_hoje(self):
        self.assertEqual([d["day"] for d in S.usage_summary()["days"]], [day(n) for n in range(6, -1, -1)])

    def test_semana_conta_seis_dias_atras_mas_nao_sete(self):
        write_usage({day(6): {"calls": 2}, day(7): {"calls": 5}, day(): {"calls": 1}})
        self.assertEqual(S.usage_summary()["week"]["calls"], 3)

    def test_mes_so_do_mes_de_hoje(self):
        # outro dia do mesmo mês, sempre diferente de hoje (no dia 1º, o dia 28, que todo mês tem), e o último dia do mês
        # passado: no dia 1º as duas chaves não viram uma só
        today = day()
        other = f"{today[:7]}-28" if today.endswith("-01") else f"{today[:7]}-01"
        last_month = (datetime.strptime(today[:7] + "-01", "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        write_usage({"2020-01-15": {"calls": 9}, last_month: {"calls": 7}, today: {"calls": 2}, other: {"calls": 1}})
        self.assertEqual(S.usage_summary()["month"]["calls"], 3)

    def test_dias_sem_chamadas_aparecem_com_zero(self):
        write_usage({day(): {"calls": 4, "errors": 1, "quota": 1}})
        days = S.usage_summary()["days"]
        self.assertEqual(days[0], {"day": day(6), "calls": 0, "errors": 0, "quota": 0})
        self.assertEqual(days[-1], {"day": day(), "calls": 4, "errors": 1, "quota": 1})

    def test_por_tipo_soma_os_dias_da_semana(self):
        write_usage({day(2): {"calls": 3, "kinds": {"foto": 2, "fala": 1}}, day(): {"calls": 2, "kinds": {"foto": 1, "busca": 1}}})
        u = S.usage_summary()
        self.assertEqual(u["week"]["kinds"], {"foto": 3, "fala": 1, "busca": 1})
        self.assertEqual(u["today"]["kinds"], {"foto": 1, "busca": 1})

    def test_por_entidade_soma_os_dias_da_semana(self):
        write_usage({day(1): {"calls": 1, "entities": {DEFAULT: 1}}, day(): {"calls": 2, "entities": {DEFAULT: 1, "ai_task.x": 1}}})
        self.assertEqual(S.usage_summary()["week"]["entities"], {DEFAULT: 2, "ai_task.x": 1})

    def test_desde_e_o_dia_mais_antigo_guardado(self):
        write_usage({day(): {"calls": 1}, "2026-03-04": {"calls": 1}, "2025-12-31": {"calls": 1}})
        self.assertEqual(S.usage_summary()["since"], "2025-12-31")

    def test_dia_gravado_sem_alguns_campos(self):
        write_usage({day(): {"calls": 2}})
        t = S.usage_summary()["today"]
        self.assertEqual((t["calls"], t["errors"], t["tokens"], t["kinds"]), (2, 0, 0, {}))

    def test_segundos_somados_sem_casas_a_mais(self):
        write_usage({day(1): {"calls": 1, "seconds": 0.1}, day(): {"calls": 1, "seconds": 0.2}})
        self.assertEqual(S.usage_summary()["week"]["seconds"], 0.3)

    def test_arquivo_sem_dias_nem_chamadas(self):
        S.write_json_atomic(S.USAGE_FILE, {})
        u = S.usage_summary()
        self.assertEqual((u["today"]["calls"], u["recent"], u["since"]), (0, [], None))


class CostByKind(UnitBase):
    """O custo e os tokens de cada tipo por dia (custo_tipos), só nos pedidos com custo (os do CorrerIA), e a soma do mês no month.custo_tipos, para
    a lista do Custo pelo CorrerIA."""

    def records(self, kind, cost, input_data=1000, exit_=200):
        S.record_usage(kind, "correria.claude", 10, 10, 0, 1.0, "ok", usage={"entrada": input_data, "saida": exit_, "custo_usd": cost})

    def test_sem_custo_a_lista_fica_vazia(self):
        self.assertEqual(S.usage_summary()["month"]["custo_tipos"], {})
        S.record_usage("foto", "", 400, 400, 1, 1.0, "ok")  # pelo Home Assistant: sem custo
        self.assertNotIn("custo_tipos", saved_usage()["days"][day()])
        self.assertEqual(S.usage_summary()["month"]["custo_tipos"], {})

    def test_um_tipo(self):
        self.records("chat", 0.0042)
        # Com quantos pedidos e de qual IA (o Agrupar por do custo)
        one = {"usd": 0.0042, "tokens": 1200, "chamadas": 1, "ias": {"claude": {"usd": 0.0042, "tokens": 1200, "chamadas": 1}}}
        self.assertEqual(saved_usage()["days"][day()]["custo_tipos"], {"chat": one})
        self.assertEqual(S.usage_summary()["month"]["custo_tipos"], {"chat": one})

    def test_varios_tipos_e_o_mesmo_tipo_somado(self):
        self.records("chat", 0.01)
        self.records("chat", 0.02, input_data=500, exit_=100)
        self.records("foto", 0.005, input_data=3000, exit_=0)
        self.assertEqual(S.usage_summary()["month"]["custo_tipos"], {
            "chat": {"usd": 0.03, "tokens": 1800, "chamadas": 2, "ias": {"claude": {"usd": 0.03, "tokens": 1800, "chamadas": 2}}},
            "foto": {"usd": 0.005, "tokens": 3000, "chamadas": 1, "ias": {"claude": {"usd": 0.005, "tokens": 3000, "chamadas": 1}}}})

    def test_de_qual_ia(self):
        """A IA de cada pedido pelo nome da entidade; sem saber, sem a IA (fica «IA não anotada» na tela)."""
        S.record_usage("chat", "correria.gemini", 10, 10, 0, 1.0, "ok", usage={"entrada": 100, "saida": 10, "custo_usd": 0.001})
        S.record_usage("chat", "Claude pelo CorrerIA", 10, 10, 0, 1.0, "ok", usage={"entrada": 100, "saida": 10, "custo_usd": 0.002})
        S.record_usage("chat", "ai_task.outra", 10, 10, 0, 1.0, "ok", usage={"entrada": 100, "saida": 10, "custo_usd": 0.004})
        t = S.usage_summary()["month"]["custo_tipos"]["chat"]
        self.assertEqual((t["chamadas"], round(t["usd"], 4)), (3, 0.007))
        self.assertEqual({k: v["chamadas"] for k, v in t["ias"].items()}, {"gemini": 1, "claude": 1})
        self.assertEqual([S.request_ai(x) for x in ("correria.claude", "ai_task.google_ai_task", "", None, "ai_task.openai", "correria.chatgpt", "ai_task.outra")],
                         ["claude", "gemini", "", "", "chatgpt", "chatgpt", ""])

    def test_soma_os_dias_do_mes_e_o_mes_anterior_nao_entra(self):
        today = day()
        other = f"{today[:7]}-28" if today.endswith("-01") else f"{today[:7]}-01"
        last_month = (datetime.strptime(today[:7] + "-01", "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        write_usage({today: {"calls": 1, "custo_usd": 0.5, "custo_tipos": {"chat": {"usd": 0.5, "tokens": 9000}}},
                   other: {"calls": 2, "custo_usd": 0.25, "custo_tipos": {"chat": {"usd": 0.2, "tokens": 1000}, "busca": {"usd": 0.05, "tokens": 300}}},
                   last_month: {"calls": 3, "custo_usd": 9, "custo_tipos": {"chat": {"usd": 9, "tokens": 99999}, "foto": {"usd": 1, "tokens": 5}}},
                   "2020-01-15": {"calls": 1, "custo_tipos": {"mercado": {"usd": 7, "tokens": 7}}}})
        u = S.usage_summary()
        self.assertEqual(u["month"]["custo_tipos"], {"chat": {"usd": 0.7, "tokens": 10000, "chamadas": 0, "ias": {}}, "busca": {"usd": 0.05, "tokens": 300, "chamadas": 0, "ias": {}}})
        self.assertEqual(u["month"]["custo_usd"], 0.75)
        self.assertNotIn("custo_tipos", u["today"], "só o mês leva a lista")

    def test_o_mes_dos_precos(self):
        """O precos_de do CorrerIA fica no dia; o mês leva o do último dia deste mês que trouxe um; o de outro mês não conta; sem ele, nada."""
        self.records("chat", 0.01)
        self.assertNotIn("precos_de", S.usage_summary()["month"], "sem o mês dos preços")
        S.record_usage("chat", "correria.claude", 10, 10, 0, 1.0, "ok", usage={"entrada": 10, "saida": 5, "custo_usd": 0.01, "precos_de": "2026-11"})
        self.assertEqual(saved_usage()["days"][day()]["precos_de"], "2026-11")
        self.assertEqual(S.usage_summary()["month"]["precos_de"], "2026-11")
        today = day()
        other = f"{today[:7]}-28" if today.endswith("-01") else f"{today[:7]}-01"
        last_month = (datetime.strptime(today[:7] + "-01", "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        first, last = sorted([today, other])
        write_usage({first: {"calls": 1, "precos_de": "2026-10"}, last: {"calls": 1, "precos_de": "2026-12"},
                   last_month: {"calls": 1, "precos_de": "2027-01"}})
        self.assertEqual(S.usage_summary()["month"]["precos_de"], "2026-12", "o do último dia deste mês")

    def test_dia_de_antes_com_uma_ia_so_fica_com_ela(self):
        """Um dia de antes da 1.206.0 (sem o ias) que só usou o Gemini do CorrerIA tem o custo do Gemini. A tarefa do Home Assistant (mesmo com
        claude no nome) não tem custo e não conta; o Manual e recall entra com o nome («Gemini pelo CorrerIA»)."""
        write_usage({day(): {"calls": 6, "custo_usd": 0.3, "entities": {"correria.gemini": 3, "Gemini pelo CorrerIA": 1, "ai_task.claude_conversa": 2},
                           "custo_tipos": {"recursos": {"usd": 0.3, "tokens": 9000}, "manual": {"usd": 0.05, "tokens": 700}}}})
        t = S.usage_summary()["month"]["custo_tipos"]
        self.assertEqual(t["recursos"], {"usd": 0.3, "tokens": 9000, "chamadas": 0, "ias": {"gemini": {"usd": 0.3, "tokens": 9000, "chamadas": 0}}})
        self.assertEqual(t["manual"]["ias"], {"gemini": {"usd": 0.05, "tokens": 700, "chamadas": 0}})
        self.assertEqual(S.USAGE.ai_of_day({"entities": {"correria.claude": 1, "correria.gemini": 0}}), "claude", "a que não foi usada não conta")
        self.assertEqual([S.USAGE.ai_of_day(x) for x in (None, {}, "quebrado", {"entities": None}, {"entities": {"ai_task.google_ai_task": 4}})], ["", "", "", "", ""])

    def test_dia_de_antes_com_as_duas_ias_fica_sem_ia(self):
        """O dia que usou o Claude e o Gemini do CorrerIA (ou nenhum dos dois) fica com «IA não anotada»: sem adivinhar."""
        today = day()
        other = f"{today[:7]}-28" if today.endswith("-01") else f"{today[:7]}-01"
        write_usage({today: {"calls": 2, "custo_usd": 0.2, "entities": {"correria.gemini": 1, "Claude pelo CorrerIA": 1},
                          "custo_tipos": {"chat": {"usd": 0.2, "tokens": 2000}}},
                   other: {"calls": 1, "custo_usd": 0.1, "custo_tipos": {"chat": {"usd": 0.1, "tokens": 1000}}}})
        self.assertEqual(S.usage_summary()["month"]["custo_tipos"], {"chat": {"usd": 0.3, "tokens": 3000, "chamadas": 0, "ias": {}}})

    def test_o_que_ja_tem_a_ia_nao_conta_duas_vezes(self):
        """No dia da atualização, só o que ficou sem a IA vai para a única IA do dia; o que já tinha a IA fica como está."""
        write_usage({day(): {"calls": 5, "custo_usd": 0.7, "entities": {"correria.claude": 5},
                           "custo_tipos": {"chat": {"usd": 0.5, "tokens": 5000, "chamadas": 3, "ias": {"claude": {"usd": 0.4, "tokens": 4000, "chamadas": 3}}},
                                           "foto": {"usd": 0.2, "tokens": 800, "chamadas": 1, "ias": {"claude": {"usd": 0.2, "tokens": 800, "chamadas": 1}}}}}})
        t = S.usage_summary()["month"]["custo_tipos"]
        self.assertEqual(t["chat"], {"usd": 0.5, "tokens": 5000, "chamadas": 3, "ias": {"claude": {"usd": 0.5, "tokens": 5000, "chamadas": 3}}})
        self.assertEqual(t["foto"], {"usd": 0.2, "tokens": 800, "chamadas": 1, "ias": {"claude": {"usd": 0.2, "tokens": 800, "chamadas": 1}}})
        # e o registro de agora (record_usage) segue anotando a IA, sem somar de novo
        S.record_usage("foto", "correria.claude", 10, 10, 0, 1.0, "ok", usage={"entrada": 100, "saida": 0, "custo_usd": 0.1})
        self.assertEqual(S.usage_summary()["month"]["custo_tipos"]["foto"]["ias"], {"claude": {"usd": 0.3, "tokens": 900, "chamadas": 2}})

    def test_tipo_estragado_no_arquivo_nao_derruba(self):
        write_usage({day(): {"calls": 1, "custo_tipos": {"chat": "quebrado", "foto": {"usd": None}}}})
        self.assertEqual(S.usage_summary()["month"]["custo_tipos"], {"foto": {"usd": 0, "tokens": 0, "chamadas": 0, "ias": {}}})


class UsageSensor(WithHA):
    def posts(self):
        return self.ha.calls("POST", "/core/api/states/" + S.USAGE_SENSOR)

    def test_atributos_do_sensor(self):
        today, yesterday = day(), day(1)
        write_usage({today: {"calls": 3, "errors": 1, "quota": 1, "tokens": 250, "images": 2, "kinds": {"foto": 2, "fala": 1}},
                   yesterday: {"calls": 4}},
                  [{"at": "2026-01-10T10:00:00-03:00", "kind": "foto", "entity": DEFAULT, "result": "ok", "seconds": 1, "tokens": 1, "images": 1}])
        self.store.settings["ha_sensors"] = True
        S.publish_usage_sensor()
        st = self.ha.state(S.USAGE_SENSOR)
        a = st["attributes"]
        self.assertEqual(st["state"], "3")
        self.assertEqual((a["friendly_name"], a["icon"], a["state_class"]), ("InventarIA: chamadas de IA hoje", "mdi:robot-outline", "total_increasing"))
        self.assertEqual((a["tokens_texto_estimados"], a["imagens"], a["ultimos_7_dias"]), (250, 2, 7))
        self.assertEqual(a["este_mes"], 7 if yesterday[:7] == today[:7] else 3)
        self.assertEqual(a["ultima_chamada"], "2026-01-10T10:00:00-03:00")

    def test_sensor_sem_chamadas_fica_zerado(self):
        self.store.settings["ha_sensors"] = True
        S.publish_usage_sensor()
        st = self.ha.state(S.USAGE_SENSOR)
        self.assertEqual(st["state"], "0")
        self.assertIsNone(st["attributes"]["ultima_chamada"])
        self.assertEqual(st["attributes"]["por_tipo"], {})

    def test_sensor_marca_o_dia_publicado(self):
        self.store.settings["ha_sensors"] = True
        S.publish_usage_sensor()
        self.assertEqual(S._usage_sensor["day"], S.usage_day())

    def test_sensores_desligados_nem_chamam_o_home_assistant(self):
        S.publish_usage_sensor()
        self.assertEqual(self.ha.calls(), [])

    def test_ia_desligada_nem_chama_o_home_assistant(self):
        self.store.settings.update(ha_sensors=True, ai=False)
        S.publish_usage_sensor()
        self.assertEqual(self.ha.calls(), [])

    def test_ia_simulada_nao_publica(self):
        self.store.settings["ha_sensors"] = True
        with mock.patch.object(S, "AI_MOCK", True):
            S.publish_usage_sensor()
        self.assertEqual(self.posts(), [])

    def test_remover_manda_delete_e_esquece_o_dia(self):
        self.store.settings["ha_sensors"] = True
        S.publish_usage_sensor()
        S.remove_usage_sensor()
        self.assertEqual(len(self.ha.calls("DELETE", "/core/api/states/" + S.USAGE_SENSOR)), 1)
        self.assertIsNone(S._usage_sensor["day"], "na próxima vez publica de novo")

    def test_remover_sem_acesso_ao_home_assistant_nao_tenta(self):
        with mock.patch.object(S, "SUPERVISOR_TOKEN", None):
            S.remove_usage_sensor()
        self.assertEqual(self.ha.calls(), [])

    def test_remover_com_ia_simulada_nao_tenta(self):
        with mock.patch.object(S, "AI_MOCK", True):
            S.remove_usage_sensor()
        self.assertEqual(self.ha.calls(), [])

    def test_remover_com_home_assistant_fora_do_ar_nao_quebra(self):
        S._usage_sensor["day"] = S.usage_day()
        with mock.patch.object(S, "HA_API", f"http://127.0.0.1:{helpers.free_port()}/core/api"):
            S.remove_usage_sensor()
        self.assertIsNone(S._usage_sensor["day"])


class TextQuestion(WithHA):
    def last(self, prefix="/core/api/services/"):
        return self.ha.calls("POST", prefix)[-1]

    def test_tarefa_de_ia_devolve_o_texto(self):
        self.ha.ai_reply = lambda kind, body: "resposta da IA"
        self.assertEqual(S.ai_call_text("InventarIA: teste", "instruções", ""), "resposta da IA")
        body = self.last("/core/api/services/ai_task/generate_data")["body"]
        self.assertEqual(body, {"task_name": "InventarIA: teste", "instructions": S.AI_MATERIAL_ONLY + "\n\ninstruções"}, "sem escolha, sem entity_id; 1.83.2: a guarda na frente")
        self.assertEqual((S.only_material(S.only_material("x")), S.only_material("")), (S.AI_MATERIAL_ONLY + "\n\nx", ""), "uma vez só; nada, nada")

    def test_a_memoria_da_ia_vai_para_a_ia(self):
        """A Memória da IA (uma só, da casa, em share/familia/memoria_ia.json) vai logo depois da guarda, em toda instrução, com ou sem o CorrerIA
        ligado aqui."""
        import os, tempfile
        import unittest.mock as mock
        M = S.ai_memory
        file = os.path.join(tempfile.mkdtemp(), "familia", "memoria_ia.json")
        M._STORED.clear()
        self.addCleanup(M._STORED.clear)
        self.assertTrue(S.MEMORY_FILE.endswith(os.path.join("familia", "memoria_ia.json")))
        with mock.patch.object(S, "MEMORY_FILE", file):
            self.store.settings["correria"] = False
            self.assertEqual((S.home_memories(), S.only_material("x")), ("", S.AI_MATERIAL_ONLY + "\n\nx"), "sem nada na memória, nada")
            M.remember("Creme é sempre Higiene", "ResolvIA", file=file)
            block = S.home_memories()
            self.assertEqual(block, M.TITLE + "\n- Creme é sempre Higiene")
            self.assertEqual(S.only_material("x"), S.AI_MATERIAL_ONLY + "\n\n" + block + "\n\nx", "o que outro app escreveu vale aqui, sem o CorrerIA")
            self.assertEqual(S.only_material(S.only_material("x")), S.only_material("x"), "uma vez só")
            self.assertEqual(S.memory_state(), {"lista": M.read(file), "max": 1000})

    def test_tarefa_escolhida_vai_no_pedido(self):
        S.ai_call_text("InventarIA: teste", "x", "ai_task.google_ai_task")
        self.assertEqual(self.last()["body"]["entity_id"], "ai_task.google_ai_task")

    def test_pedido_em_texto_vai_sem_anexos(self):
        S.ai_call_text("InventarIA: teste", "x", "ai_task.google_ai_task")
        self.assertNotIn("attachments", self.last()["body"])

    def test_resposta_em_objeto_volta_como_objeto(self):
        self.ha.ai_reply = lambda kind, body: {"items": [{"name": "Banco"}]}
        self.assertEqual(S.ai_call_text("t", "x", ""), {"items": [{"name": "Banco"}]})

    def test_resposta_vazia_devolve_none(self):
        self.ha.ai_reply = lambda kind, body: None
        self.assertIsNone(S.ai_call_text("t", "x", ""))

    def test_erro_do_provedor_vira_a_frase_e_o_texto_dele_fica_no_registro(self):
        self.ha.ai_error = (500, "Error generating content due to: 503 UNAVAILABLE. {'error': {'code': 503}}")
        with self.assertLogs("inventaria", "INFO") as reg:
            e = self.assertApiError(502, S.ai_call_text, "t", "x", "")
        self.assertEqual(e.msg, S.ai_errors.PHRASES[S.ai_errors.DOWN])
        self.assertTrue(e.technical.startswith("500: Error generating content due to: 503 UNAVAILABLE."))
        self.assertIn("503 UNAVAILABLE", " ".join(reg.output))

    def test_limite_da_ia_vira_a_frase_do_limite(self):
        for status, text in ((500, "Error generating content due to: 429 RESOURCE_EXHAUSTED. {'error': {'code': 429}}"), (429, "Too many requests")):
            with self.subTest(status=status):
                self.ha.ai_error = (status, text)
                e = self.assertApiError(502, S.ai_call_text, "t", "x", "")
                self.assertEqual(e.msg, "A IA chegou ao limite de uso por agora. Tente de novo mais tarde.")
                self.assertIn(text[:20], e.technical)

    def test_uso_da_ia_guarda_o_texto_tecnico_so_do_que_falhou(self):
        self.ha.ai_error = (500, "Erro   ao gerar\ndados")
        self.assertApiError(502, S.ai_identify, {"file": "sala-1.jpg"})
        self.ha.ai_error = None
        self.ha.ai_reply = lambda kind, body: {"items": [{"name": "Banco"}]}
        S.ai_identify({"file": "sala-1.jpg"})
        bom, bad = S.usage_summary()["recent"][:2]
        self.assertEqual((bad["result"], bad["error"]), ("erro", "500: Erro ao gerar dados"))
        self.assertEqual((bom["result"], "error" in bom), ("ok", False))

    def test_ia_que_demorou_nao_e_o_home_assistant_parado(self):
        for text in ("timed out", "The read operation timed out"):
            with self.subTest(text=text), mock.patch.object(S.urllib.request, "urlopen", side_effect=TimeoutError(text)):
                e = self.assertApiError(504, S.ai_call_text, "t", "x", "")
                self.assertEqual(e.msg, "A IA não respondeu. Tente de novo.", "a frase do programa nunca sai como resposta dela")

    def test_a_frase_da_ia_inteira_e_a_recusa_do_home_assistant(self):
        self.ha.ai_error = (500, "Unsupported file type. " + "x " * 700)
        self.assertIn("Resposta dela: «Unsupported file type.", self.assertApiError(502, S.ai_call_text, "t", "x", "").msg)
        self.ha.ai_error = (400, "400: Bad Request")
        self.assertEqual(self.assertApiError(502, S.ai_call_text, "t", "x", "").msg, "A IA não respondeu. Tente de novo.", "é do Home Assistant, não dela")

    def test_lote_para_quando_a_falha_vale_para_todos(self):
        to = (S.ApiError(502, S.QUOTA_MSG), S.ApiError(429, "O limite do dia no CorrerIA acabou."), S.ApiError(409, "A IA está desligada."),
                S.ApiError(503, S.NO_API), S.ApiError(502, "A IA não usou a busca na web."), S.ApiError(502, S.ai_errors.PHRASES[S.ai_errors.DOWN]))
        for e in to:
            with self.subTest(msg=e.msg):
                self.assertTrue(S.ai_stopped(e))
        for e in (S.ApiError(502, S.AI_MUTE), S.ApiError(504, S.HA_MUTE), S.ApiError(404, "Item não encontrado.")):
            with self.subTest(msg=e.msg):
                self.assertFalse(S.ai_stopped(e))

    def test_assistente_de_conversa_recebe_o_texto_e_o_agente(self):
        self.ha.conversation_reply = lambda body: '{"items": []}'
        self.assertEqual(S.ai_call_text("t", "liste os itens", "conversation.google_generative_ai"), '{"items": []}')
        call = self.last("/core/api/services/conversation/process")
        self.assertEqual(call["body"], {"text": S.AI_MATERIAL_ONLY + "\n\nliste os itens", "agent_id": "conversation.google_generative_ai"})
        self.assertEqual(self.ha.calls("POST", "/core/api/services/ai_task"), [], "não usa a tarefa de IA")

    def test_assistente_de_conversa_sem_fala_devolve_texto_vazio(self):
        self.ha.conversation_reply = lambda body: ""
        self.assertEqual(S.ai_call_text("t", "x", "conversation.google_generative_ai"), "")

    def test_erro_do_assistente_resumido_numa_linha_no_registro(self):
        self.ha.conversation_reply = lambda body: "ERRO:" + "não   entendi\n" * 40
        with self.assertLogs("inventaria", "INFO") as reg:
            e = self.assertApiError(502, S.ai_call_text, "t", "x", "conversation.google_generative_ai")
        self.assertRegex(e.msg, r"^A IA recusou o pedido\. Resposta dela: «não entendi( não entendi)* não…»$")
        self.assertTrue(e.technical.startswith("não entendi não entendi"))
        self.assertLessEqual(len(e.technical), 300)
        self.assertNotIn("  ", e.technical)
        self.assertIn("assistente de conversa (conversation.google_generative_ai): não entendi", reg.output[-1])

    def test_limite_dito_pelo_assistente_de_conversa(self):
        self.ha.conversation_reply = lambda body: "ERRO:Sorry, I had a problem talking to Google: 429 RESOURCE_EXHAUSTED"
        e = self.assertApiError(502, S.ai_call_text, "t", "x", "conversation.google_generative_ai")
        self.assertEqual(e.msg, S.QUOTA_MSG)

    def test_erro_do_home_assistant_no_assistente_de_conversa(self):
        self.ha.ai_error = (500, "Agente indisponível")
        e = self.assertApiError(502, S.ai_call_text, "t", "x", "conversation.google_generative_ai")
        self.assertEqual((e.msg, e.technical), ("A IA recusou o pedido. Resposta dela: «Agente indisponível».", "500: Agente indisponível"), "o código nosso, só no Registro")

    def test_home_assistant_fora_do_ar_da_504(self):
        with mock.patch.object(S, "HA_API", f"http://127.0.0.1:{helpers.free_port()}/core/api"):
            self.assertApiError(504, S.ai_call_text, "t", "x", "", msg_part="O Home Assistant não respondeu. Espere um pouco e tente de novo.")


class QuestionWithoutHomeAssistant(UnitBase):
    def test_sem_acesso_a_api_da_503(self):
        self.assertApiError(503, S.ai_call_text, "t", "x", "", msg_part="não consegue falar com o Home Assistant")


if __name__ == "__main__":
    unittest.main()
