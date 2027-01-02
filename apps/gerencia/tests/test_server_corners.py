"""O servidor nos cantos: a resposta que vem torta ou pela metade, a casa sem o Home Assistant, o que vai para os sensores, para o arquivo e para o
WhatsApp. Casa inventada."""
import base64
import csv
import importlib.util
import io
import json
import os
import unittest
from datetime import date, datetime
from unittest import mock

from tests.base import import_server
S = import_server()
from ai import conversation, long_reading, requests_gerencia, speech, tools_gerencia, usage, whatsapp  # noqa: E402
from assistant import definitions_gerencia, energy, values_gerencia  # noqa: E402
from data import exports, store, tables  # noqa: E402
from helpers import pdf_passwords  # noqa: E402
from integrations import apps, central_bank, exchange_rates, fund_quotas, home_assistant, mailbox, notify_gerencia, open_finance, sensors  # noqa: E402
from services import (app_color, benefit_math, card_limit, house_goods, known_banks, mail_servers, miles, peak_hours, subscription_list, work_hours)  # noqa: E402
import settings  # noqa: E402
from shared.live_tables import bundled  # noqa: E402

TODAY = date(2026, 6, 19)
JPG = base64.b64encode(b"\xff\xd8\xff\xe0" + b"0" * 40).decode()


def home(**more):
    d = S.empty()
    d["ajustes"] = {**d["ajustes"], **more.pop("ajustes", {})}
    return {**d, **more}


def spent(value, day, **more):
    return {"id": f"l-{day}-{value}", "tipo": "despesa", "descricao": "Mercado Sol", "valor": value, "data": day, "pago": True, **more}


class HomeAssistant(unittest.TestCase):
    def test_the_slow_one_and_the_absent_one(self):
        with mock.patch.object(settings, "TOKEN", "t"), mock.patch.object(settings, "log"):
            for error, text in ((TimeoutError(), "não respondeu em 7 s"), (ConnectionError("timed out"), "não respondeu em 7 s"), (ConnectionError("recusou"), "Sem resposta")):
                seen = []
                with mock.patch("urllib.request.urlopen", side_effect=error), mock.patch.object(settings, "log", lambda *a: seen.append(" ".join(map(str, a)))), self.assertRaises(home_assistant.HaError):
                    home_assistant.ha_request("GET", "/states", timeout=7)
                self.assertIn(text, seen[0])

    def test_the_token_comes_from_either_name(self):
        for name in ("SUPERVISOR_TOKEN", "HASSIO_TOKEN"):
            with mock.patch.dict(os.environ, {name: "abc"}):
                spec = importlib.util.spec_from_file_location("settings_again", settings.__file__)
                again = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(again)
                self.assertEqual(again.TOKEN, "abc", name)

    def test_without_it_no_sensor_is_sent(self):
        with mock.patch.object(settings, "TOKEN", ""), mock.patch.object(settings, "IA_MOCK", False), mock.patch.object(usage.sensors, "enabled_sensors", lambda d: True), mock.patch.object(home_assistant, "ha_request") as sent:
            usage.publish_usage_of_sensor()
        sent.assert_not_called()

    def test_the_usage_sensor_that_fails_is_told_once_a_day(self):
        told = []
        with (mock.patch.object(settings, "TOKEN", "t"), mock.patch.object(settings, "IA_MOCK", False), mock.patch.object(home_assistant, "ha_request", side_effect=home_assistant.HaError("fora")),
              mock.patch.object(usage.sensors, "enabled_sensors", lambda d: True), mock.patch.object(usage, "is_ai_enabled", lambda d: True), mock.patch.object(usage, "day_usage", lambda ts=None: "2026-06-19"), mock.patch.dict(usage._sensor_of_usage, {"dia": "2026-06-18"}), mock.patch.object(settings, "log", lambda *a: told.append(a))):
            usage.publish_usage_of_sensor()
            self.assertEqual(len(told), 1)
            usage.publish_usage_of_sensor()
        self.assertEqual(len(told), 1, "no mesmo dia, uma vez só")

    def test_turning_them_off_takes_the_bills_too(self):
        gone = []
        with mock.patch.object(sensors, "_delete_sensor", gone.append), mock.patch.dict(sensors._sensors, {"faturas": {"sensor.gerencia_fatura_sol"}}):
            sensors.remove_app_sensors()
        self.assertEqual(gone[0], "sensor.gerencia_fatura_sol")
        with mock.patch.dict(sensors._sensors, {"pub": {"sensor.b"}}), mock.patch.dict(usage._sensor_of_usage, {"apagado": True}):
            self.assertEqual(sensors.sent_sensors(), ["sensor.b"], "com a IA desligada, o dela não conta")
        with mock.patch.dict(sensors._sensors, {"pub": set()}), mock.patch.dict(usage._sensor_of_usage, {"apagado": False}):
            self.assertEqual(sensors.sent_sensors(), [])

    def test_without_the_goods_their_sensor_goes_away_once(self):
        gone, goods = [], [{"desligado": True}, {"desligado": True}, {"hoje": 10, "registrado": 12, "perde_ano": 1, "n": 1, "categorias": []}, {"desligado": True}]
        with (mock.patch.object(settings, "TOKEN", "t"), mock.patch.object(sensors, "enabled_sensors", lambda d: True), mock.patch.object(sensors, "_delete_sensor", gone.append),
              mock.patch("urllib.request.urlopen"), mock.patch.object(usage, "publish_usage_of_sensor"), mock.patch.dict(sensors._sensors, {"bens": None, "faturas": set()})):
            for state in goods:
                with mock.patch.object(sensors.apps, "assets_state", lambda *a, state=state, **k: state):
                    sensors.publish_app_sensors(home())
        self.assertEqual(gone.count("sensor.gerencia_bens"), 2, "uma ao desligar, e outra depois de ligar e desligar de novo")

    def test_the_end_of_the_month(self):
        """Em 19/06: entram R$ 1.000 e saem R$ 1.300, com R$ 2.000 no caixa de maio; o mês fica R$ 300 no vermelho, e o caixa não."""
        name = "sensor.gerencia_saldo_previsto_mes"
        d = home(lancamentos=[spent(2000, "2026-05-04", tipo="receita"), spent(1000, "2026-06-04", tipo="receita"), spent(1300, "2026-06-25", pago=False)])
        r = sensors.month_sensors(d, TODAY)[name]
        self.assertEqual((r["state"], r["attributes"]["icon"], r["attributes"]["mes"], r["attributes"]["negativo_em"]), (-300, "mdi:cash-minus", "2026-06", None))
        d["lancamentos"][2]["valor"] = 1000
        self.assertEqual(sensors.month_sensors(d, TODAY)[name]["attributes"]["icon"], "mdi:cash-plus", "quem fecha em zero não está no vermelho")


class TheReading(unittest.TestCase):
    def test_a_long_text_is_cut_at_the_end_of_a_line(self):
        self.assertEqual(long_reading.text_parts("12345\n6789", 10), ["12345\n6789"])
        self.assertEqual(long_reading.text_parts("12345\n67890", 10), ["12345", "67890"])
        self.assertEqual(long_reading.text_parts("a" * 10 + "\nb", 10), ["a" * 10, "b"])
        self.assertEqual(long_reading.text_parts("a" * 25, 10), ["a" * 10, "a" * 10, "a" * 5])

    def test_how_long_the_speech_took(self):
        noted = []
        with mock.patch.object(speech.central_ai, "transcribe", return_value={"texto": "gastei 45", "uso": None}), mock.patch.object(speech.usage, "record_usage", lambda *a, **k: noted.append(a)):
            self.assertEqual(speech.hub_text("gemini", b"\x00" * 320), "gastei 45")
        self.assertTrue(0 <= noted[0][5] < 60, "os segundos, e não a hora")

    def test_what_a_request_writes_down(self):
        """12 letras de pedido e 2 de resposta, em poucos segundos, também quando a resposta vem vazia."""
        for answer, back in (({"service_response": {"data": "ok"}}, 2), ({}, 0), (None, 0)):
            noted = []
            with (mock.patch.object(home_assistant, "ha_request", return_value=answer), mock.patch.object(requests_gerencia.central_ai, "is_central", lambda e: False),
                  mock.patch.object(requests_gerencia.usage, "record_usage", lambda *a, **k: noted.append(a))):
                try:
                    requests_gerencia._ai_ask("chat", {"entity_id": "ai_task.sol", "instructions": "quanto gasto"}, 0, 5, [])
                except home_assistant.HaError:
                    pass
            self.assertGreaterEqual(noted[0][2], 12, "as letras do pedido, com o que vai na frente")
            self.assertEqual(noted[0][3] if back else 0, back)
            self.assertTrue(0 <= noted[0][5] < 60)
        self.assertTrue(requests_gerencia.MEMORY_FILE.endswith("memoria_ia.json"))

    def test_why_the_ai_is_not_ready(self):
        """Só com a IA do CorrerIA e uma escolhida que saiu; com uma do Home Assistant que não lê fotos; e sem nenhuma."""
        central, blind = {"id": "x", "central": True, "imagens": True}, {"id": "ai_task.sol", "imagens": False}
        for ents, chosen, reason in (([central], "ai_task.saiu", "A IA escolhida não está mais no Home Assistant."), ([blind], "", "A IA escolhida não está mais no Home Assistant."), ([central], "", settings.NO_AI)):
            with mock.patch.object(requests_gerencia, "ai_entities", lambda d, ents=ents: ents), mock.patch.object(requests_gerencia, "ai_entity", lambda d, *a, chosen=chosen: chosen):
                self.assertEqual(requests_gerencia.ia_status(home())["motivo"], reason)

    def test_the_ai_that_searches_the_web(self):
        hubs = [{"id": "claude_correria", "pesquisar": False}, {"id": "gemini_correria", "pesquisar": True}]
        with mock.patch.object(requests_gerencia, "ai_hubs", lambda d=None: hubs), mock.patch.object(requests_gerencia.central_ai, "is_central", lambda e: True):
            for chosen, searches in (("claude_correria", False), ("gemini_correria", True)):
                with mock.patch.object(requests_gerencia, "ai_entity", lambda d, *a, **k: chosen):
                    payload = {"entity_id": chosen}
                    self.assertEqual(requests_gerencia.ai_research(home(), payload), searches, chosen)

    def test_the_file_sent_alone_keeps_its_name(self):
        with mock.patch.object(conversation.time, "sleep"):
            r = S.chat_send({"texto": "", "anexo": {"nome": "nota do mercado.jpg", "b64": JPG}})
        self.assertEqual(r["mensagens"][-2]["anexos"], ["nota do mercado.jpg"])

    def test_the_red_signals_of_a_home_with_only_the_fixed_bills(self):
        """Salário de R$ 1.000 e aluguel de R$ 950: quase toda a renda já tem dono, mesmo antes do primeiro lançamento."""
        recs = [{"id": "s", "tipo": "receita", "descricao": "Salário", "valor": 1000, "dia": 5, "inicio": "2026-01"}, {"id": "a", "tipo": "despesa", "descricao": "Aluguel", "valor": 950, "dia": 10, "inicio": "2026-01"}]
        days = []
        with mock.patch.object(conversation.charts, "signals", lambda d, day: days.append(day) or ["sinal"]):
            self.assertEqual(conversation.chart_signals(home(recorrencias=recs), TODAY), ["sinal"])
            self.assertEqual(conversation.chart_signals(home(lancamentos=[spent(10, "2026-06-01")]), TODAY), ["sinal"])
            self.assertEqual(conversation.chart_signals(home(), TODAY), [])
        self.assertEqual(days, [TODAY, TODAY])


class TheWhatsapp(unittest.TestCase):
    def test_which_files_came(self):
        one = {"b64": "x"}
        self.assertEqual([whatsapp.correria_files(b) for b in ({"anexos": [], "anexo": one}, {"anexos": [one, {"nome": "sem nada"}]}, {"anexos": "x", "anexo": one}, {})], [[one], [one], [one], []])

    def test_the_ai_knows_who_asks(self):
        seen = []
        with mock.patch.object(settings, "IA_MOCK", False), mock.patch.object(whatsapp.chat, "whatsapp_instructions", lambda *a, **k: seen.append(str(a) + str(k)) or "x"), \
                mock.patch.object(whatsapp.requests, "ai_call", lambda *a, **k: {"service_response": {"data": "Saíram R$ 45."}}):
            self.assertEqual(whatsapp.correria_conversation({"texto": "quanto saiu?", "pessoa": {"nome": "Ana Sol"}})["resposta"], "Saíram R$ 45.")
        self.assertIn("Ana Sol", seen[0])

    def test_what_was_read_in_lines(self):
        rows = [{"descricao": f"Compra {k}", "valor": k} for k in range(1, 11)]
        self.assertEqual(whatsapp._read_lines(rows[:8], []).count("\n"), 7, "oito cabem, sem «e mais»")
        self.assertTrue(whatsapp._read_lines(rows[:9], []).endswith("- e mais 1"))
        self.assertEqual(whatsapp._read_lines([], [{"nome": "CDB Sol", "aporte": 50}, {"valor": 20}]), "- CDB Sol: R$ 50,00\n- Investimento: R$ 20,00")

    def test_two_photos_are_two_photos(self):
        with mock.patch.object(whatsapp, "read_correria_files", lambda files, *a: {}):
            say = lambda *files: whatsapp.attachment_conversation({"anexos": [{"nome": f"{k}.jpg", "b64": JPG} for k in files]})["resposta"]  # noqa: E731
            self.assertEqual(say("a", "b"), "Não encontrei gastos nem recebimentos nas 2 fotos.")
            self.assertEqual(say("a"), "Não encontrei gastos nem recebimentos na foto.")

    def test_the_photo_goes_with_its_name(self):
        asked = []
        with mock.patch.object(whatsapp, "_read_group", lambda group, *a: asked.append(group["nome_arquivo"]) or {}):
            whatsapp.read_correria_files([{"nome": "nota.jpg", "b64": JPG}])
            whatsapp.read_correria_files([{"b64": JPG}])
        self.assertEqual(asked, ["nota.jpg", ""])


class TheFiles(unittest.TestCase):
    def test_the_investments_sheet(self):
        d = home(investimentos=[{"id": "i1", "nome": "CDB Sol", "tipo": "cdb", "indexador": "pre", "taxa": 10, "valor": 1000, "data_valor": "2026-06-19", "liquidez": "diaria", "vencimento": "2027-01-10"},
                                {"id": "i2", "nome": "LCI Lua", "tipo": "lci", "indexador": "pre", "taxa": 9, "valor": 500, "data_valor": "2026-06-19", "liquidez": "vencimento"}])
        head, *rows = [[str(c) for c in row] for row in exports.csv_rows(d) if row]
        sol, lua = (next(r for r in [head, *rows] if name in r) for name in ("CDB Sol", "LCI Lua"))
        self.assertTrue({"2026-06-19", "Diária", "2027-01-10"} <= set(sol))
        self.assertIn("No vencimento", lua)

    def test_the_entries_sheet_says_which_installment(self):
        d = home(lancamentos=[spent(50, "2026-06-02", parcela="2/3", grupo="g")])
        out = exports.generate_entries_csv(d)
        text = out.decode("utf-8-sig") if isinstance(out, bytes) else out
        self.assertIn("2/3", next(r for r in csv.reader(io.StringIO(text), delimiter=";") if "Mercado Sol" in r))

    def test_a_home_with_only_the_categories_is_new(self):
        is_new = store.DOCS["dados"]["nova"]
        self.assertTrue(is_new({"categorias": [{"id": "c"}]}))
        self.assertFalse(is_new({"categorias": [], "lancamentos": [spent(1, "2026-06-01")]}))

    def test_the_versions_count_what_was_not_skipped(self):
        S.save(home(lancamentos=[spent(1, "2026-06-01"), spent(2, "2026-06-02"), spent(3, "2026-06-03", pulado=True)]))
        store.store_version("manual", force=True)
        self.assertEqual(store.list_versions()[0]["lancamentos"], 2)

    def test_a_file_that_does_not_open_is_not_a_version(self):
        with mock.patch.dict(store._BAD_FILE, {"erro": "estragado"}), mock.patch.object(store.DATABASE, "exists", lambda name: True):
            self.assertIsNone(store.store_version("manual", force=True))

    def test_what_does_not_open_is_remembered_even_without_a_reason(self):
        with mock.patch.dict(store._BAD_FILE, {"erro": "", "copia": None, "procurado": None}):
            store._bad_file(OSError())
            self.assertEqual(store._BAD_FILE["erro"], "OSError")
            store._bad_file(OSError("disco cheio"))
            self.assertEqual(store._BAD_FILE["erro"], "disco cheio")
        with mock.patch.object(store.safe_files, "read_json", lambda path: ["em"]):
            self.assertNotIn("voltou", store.notice_data())

    def test_it_goes_back_to_the_newest_good_one(self):
        """A versão que ficou de fora leva a hora de agora, mas é antiga: só serve sem outra."""
        file = lambda reason, hour: {"quando": f"2026-06-19T{hour:02d}:00:00", "nome": f"gerencia-{reason}.json", "motivo": reason}  # noqa: E731
        versions, back = [file("ficou-de-fora", 12), file("auto", 10), file("manual", 9)], []
        with (mock.patch.object(store, "list_versions", lambda: versions), mock.patch.object(store, "_open_version", lambda path: {"investimentos": [], "nome": os.path.basename(path)}),
              mock.patch.object(store.DATABASE, "restock"), mock.patch.object(store.DATABASE, "good_backup", lambda: ""), mock.patch.dict(store._BAD_FILE, {"procurado": None}),
              mock.patch.object(store.safe_files, "write", lambda path, text, *a: back.append(json.loads(text)))):
            self.assertEqual(store._rollback_version()["nome"], "gerencia-auto.json")
        self.assertEqual(back, [{"em": "2026-06-19T10:00:00", "versao": "gerencia-auto.json"}])

    def test_the_password_hides_itself(self):
        self.assertEqual([pdf_passwords._mask(p) for p in ("123", "1234", "12345")], ["••••", "••••34", "••••45"])


class TheAnswers(unittest.TestCase):
    def test_what_the_ai_lists_before_changing(self):
        d = home()
        r = tools_gerencia.call_fn("sensores_do_aviso_do_banco", {}, d, TODAY)
        self.assertFalse(r[1], "sem dizer o sensor, só lista")
        with mock.patch.object(tools_gerencia.entries, "_electricity_lock") as lock:
            tools_gerencia.call_fn("lancar", {"descricao": "Pão", "valor": 5, "tipo": "despesa", "data": "2026-06-19"}, d, TODAY, light_power="r-luz")
        lock.assert_not_called()
        with self.assertRaises(LookupError):
            tools_gerencia.call_fn("cambio", {}, d, TODAY)
        self.assertEqual(energy._electricity_per_hour({"erro": "Sem o medidor."}), "Sem o medidor.")
        self.assertEqual(energy._electricity_per_hour({}), "")

    def test_cash_is_not_a_kind_to_change_to(self):
        tool = next(t for t in definitions_gerencia.TOOLS if t["nome"] == "atualizar_investimento")
        kinds = (tool["entrada"].get("properties") or tool["entrada"])["tipo"]["enum"]
        self.assertNotIn("dinheiro", kinds)
        self.assertIn("cdb", kinds)

    def test_days_and_months(self):
        self.assertEqual([values_gerencia._dm(x) for x in ("2026-06-19", "2026", "", None)], ["19/06/2026", "2026", "", ""])
        self.assertEqual([values_gerencia._ym_from(x, TODAY) for x in ("2026-01", "2026-12-05", None)], ["2026-01", "2026-12", "2026-06"])
        only_one = [{"id": "c-casa", "nome": "Casa", "tipo": "despesa"}]
        self.assertEqual(values_gerencia._category({"categorias": only_one}, None, "despesa"), "", "sem os Outros gastos, fica sem categoria")
        self.assertEqual(values_gerencia._category({"categorias": [*only_one, {"id": "c-outros-gastos", "tipo": "despesa"}]}, None, "despesa"), "c-outros-gastos")

    def test_one_benefit_or_two(self):
        rows = [{"nome": "Cartão Sol", "itens": ["Sala VIP"]}]
        with mock.patch.object(notify_gerencia, "item_list", lambda *a: {"message": ""}):
            self.assertEqual([notify_gerencia.benefits_text(rows, n)["title"] for n in (1, 2)], ["🎁 Benefício novo para conferir", "🎁 Benefícios novos para conferir: 2"])


class OtherPlaces(unittest.TestCase):
    def test_the_central_bank_asks_for_the_last_days(self):
        asked = []

        def urlopen(req, timeout=0):
            asked.append(req.full_url)
            return io.BytesIO(b"[]" if len(asked) == 1 else b'[{"data": "18/06/2026", "valor": "0,05"}]')
        with mock.patch.object(central_bank, "BCB", "http://127.0.0.1:9/{s}"), mock.patch("urllib.request.urlopen", urlopen):
            self.assertEqual(central_bank.bcb_last(12)[0], 0.05, "a primeira veio vazia, e a segunda traz")
        start, end = (datetime.strptime(asked[1].split(k + "=")[1][:10], "%d/%m/%Y") for k in ("dataInicial", "dataFinal"))
        self.assertEqual((end - start).days, 75)

    def test_a_coin_worth_cents(self):
        answer = lambda value, day: exchange_rates.from_answer({"value": [{"cotacaoVenda": value, "dataHoraCotacao": day}]})  # noqa: E731
        self.assertEqual(answer(0.035, "2026-06-19"), (0.035, "2026-06-19"))

    def test_who_is_a_fund(self):
        fund = {"tipo": "fundo", "cnpj": "00.000.000/0001-91", "qtd": 10}
        self.assertEqual([len(fund_quotas.funds({"investimentos": [i]})) for i in (fund, {**fund, "tipo": "cdb"}, {**fund, "cnpj": ""}, {**fund, "qtd": 0})], [1, 0, 0, 0])

    def test_the_search_says_when_there_is_more(self):
        rows = lambda n: [f"{k:014d};;FUNDO SOL {k}" for k in range(n)]  # noqa: E731
        for n, more in ((fund_quotas.MAX_FOUND, False), (fund_quotas.MAX_FOUND + 1, True)):
            with mock.patch.object(fund_quotas, "is_on", lambda: True), mock.patch.object(fund_quotas, "_fund_list", lambda n=n: "\n".join(rows(n))):
                self.assertEqual(fund_quotas.search("fundo sol")["mais"], more)

    def test_the_address_of_the_screen(self):
        with mock.patch.dict(apps.SCREEN, {"v": ""}), mock.patch.object(apps, "publish_to_correria"):
            self.addCleanup(lambda: os.path.exists(apps.SCREEN_PATH) and os.remove(apps.SCREEN_PATH))
            path = "/api/hassio_ingress/abcdefghijklmnopqrstuvwxyz0123456789ABCDEFG"
            self.assertEqual([apps.note_screen(h) for h in ({}, {"X-Forwarded-Prefix": path + "/"}, {"X-Ingress-Path": path}, {"X-Ingress-Path": "/outro"})], [False, True, False, False])
            self.assertEqual(apps.SCREEN["v"], path)

    def test_the_last_emails(self):
        """Dos dez da caixa, os três últimos são o 8, o 9 e o 10."""
        box, asked = mailbox.Folder.__new__(mailbox.Folder), []
        box.total, box.c = 10, mock.Mock(fetch=lambda what, how: asked.append(what) or ("OK", [b"8 (UID 80)", b"9 (UID 90)", b"10 (UID 100)"]))
        self.assertEqual((box.latest(3), asked), ([80, 90, 100], ["8:*"]))

    def test_the_email_that_is_the_bill_itself(self):
        """O e-mail sem partes: o PDF é a parte 0."""
        raw = b"Content-Type: application/pdf\r\nContent-Transfer-Encoding: base64\r\n\r\n" + base64.b64encode(b"%PDF-1.4")
        box = mailbox.Mailboxes.__new__(mailbox.Mailboxes)
        box.errors = {}
        with mock.patch.object(box, "_with", lambda cid, make: make(mock.Mock(raw=lambda uid: raw), {}), create=True):
            self.assertEqual(box.part("c", 7, "0"), b"%PDF-1.4")
            with self.assertRaises(ValueError):
                box.part("c", 7, "1")

    def test_why_the_account_stopped(self):
        """O provedor que não aceita mais senha, a não ser que o servidor seja um da própria pessoa."""
        why = mailbox.Mailboxes._refusal
        outlook, gmail = mail_servers.no_password_text("ana@outlook.com"), mail_servers.refused_text("ana@gmail.com")
        self.assertEqual([why({"email": "ana@outlook.com"}), why({"email": "ana@gmail.com"})], [outlook, gmail])
        self.assertNotEqual(why({"email": "ana@outlook.com", "servidor_proprio": True}), outlook)

    def test_open_finance_off_fetches_nothing(self):
        with mock.patch.object(open_finance, "banks_fetch") as fetch, mock.patch.object(open_finance.BANKS_OPEN_FINANCE, "do_change"):
            for on, times in ((False, 0), (True, 1)):
                S.save(home(ajustes={"openfinance": on}))
                open_finance.banks_change({"item": "x"})
                self.assertEqual(fetch.call_count, times)


class TheHouse(unittest.TestCase):
    def test_the_day_the_value_was_given(self):
        data = {"itens": [{"nome": "Sofá", "valor": 100, "valor_em": "2026-01-10"}, {"nome": "Mesa", "valor": 50}], "comodos": {}, "categorias": {}}
        self.assertEqual({i["nome"]: i["valor_em"] for i in house_goods.summary(data, {}, TODAY)["maiores"]}, {"Sofá": "2026-01-10", "Mesa": ""})

    def test_the_colors_of_the_day(self):
        self.assertEqual([c[0] for c in app_color.APP_COLORS if c not in app_color.DAY_COLORS], ["Grafite"])
        for name, color, letter in app_color.APP_COLORS:
            near = "#" + "".join(f"{min(255, int(color[k:k + 2], 16) + 1):02x}" for k in (1, 3, 5))
            self.assertEqual(app_color.letter_color(near), letter, name)

    def test_a_color_of_ones_own_takes_the_letter_of_the_nearest(self):
        rgb = lambda h: (int(h[1:3], 16), int(h[3:5], 16), int(h[5:], 16))  # noqa: E731
        far = lambda a, b: sum((x - y) ** 2 for x, y in zip(rgb(a), rgb(b)))  # noqa: E731
        for mine in ("#102030", "#40C0F0", "#F01080", "#808000", "#20E040", "#C04010", "#8060F0", "#FFFFFF"):
            nearest = sorted(app_color.APP_COLORS, key=lambda c, mine=mine: far(c[1], mine))[0]
            self.assertEqual(app_color.letter_color(mine), nearest[2], mine)

    def test_the_hours_reach_the_salary_and_are_kept(self):
        d = home(ajustes={"hora_on": True, "hora_fixo": "r-sal", "hora_valor": 50, "hora_mes": 200}, horas=[{"id": "h1", "data": "2026-05-04", "horas": 10}],
                 recorrencias=[{"id": "r-sal", "tipo": "receita", "descricao": "Salário", "valor": 1, "dia": 5, "inicio": "2026-01"}])
        S.save(d)
        self.assertTrue(work_hours.hours_on_the_spot(TODAY))
        self.assertEqual({l["competencia"]: l["valor"] for l in S.load()["lancamentos"]}, {"2026-06": 500, "2026-07": 10000})
        self.assertFalse(work_hours.hours_on_the_spot(TODAY), "nada mudou")

    def test_the_card_use_is_of_the_month_asked(self):
        d = home(bancos=[{"id": "b", "nome": "Banco Sol", "contas": [{"id": "c", "pessoa": "Ana", "cartao": True, "limite": 1000}]}], lancamentos=[spent(300, "2026-06-10", conta="c", cartao=True, pago=False)])
        S.save(d)
        store.DATABASE.write("cartoes_uso", {})
        self.assertTrue(card_limit.record_card_usage(d, TODAY))
        self.assertIn("2026-06", str(card_limit.read_usage()))
        self.assertIn("300", str(card_limit.read_usage()))

    def test_the_miles(self):
        b = {"tipo": "milhas", "saldo": 5000, "vencem": [{"qtd": 0, "data": "2026-06-19"}, {"qtd": 100, "data": "2026-06-19"}], "proximo": {"nivel": "Ouro", "pede": 300, "tem": 300},
             "resgates": [{"nome": "Ida", "milhas": 5000, "trecho": "SP e RJ"}, {"nome": "Volta", "milhas": 5001}]}
        r = benefit_math.miles_of(b, TODAY)
        self.assertEqual(r["vence"], {"qtd": 100, "data": "2026-06-19"}, "o que vence hoje ainda vale; o lote vazio não conta")
        self.assertTrue(r["proximo"]["ja"])
        self.assertEqual(([x["nome"] for x in r["da"]], r["da"][0]["trecho"], r["falta"]["nome"]), (["Ida"], "SP e RJ", "Volta"))
        ended = {"recorrencias": [{"id": "r", "descricao": "Clube Sol", "inicio": "2026-01", "fim": "2026-09"}]}
        self.assertEqual([benefit_math.source_of_benefit({"origem": "fixo:r"}, ended, day)["ativa"] for day in (TODAY, date(2026, 9, 2))], [True, False], "o último mês do clube já chegou")
        self.assertEqual(benefit_math.warranty_months({"nome": "Garantia estendida", "garantia_meses": 1}), 1)

    def test_what_the_ai_read_of_the_miles(self):
        self.assertEqual(miles.excerpts("nada de números aqui"), "nada de números aqui")
        r = miles.clear({"programa": "Sol Milhas", "saldo": 1000, "vencem": [{"qtd": 0, "data": "2026-12-01"}, {"qtd": 10, "data": ""}], "proximo": {"nivel": "Ouro", "pede": 0}})
        got = r[0] if isinstance(r, tuple) else r
        self.assertFalse(got.get("vencem"))
        self.assertFalse(got.get("proximo"), "sem quantas pede, não há próximo nível")
        r = miles.clear({"programa": "Sol Milhas", "saldo": 1000, "proximo": {"nivel": "", "pede": 500}})
        self.assertFalse((r[0] if isinstance(r, tuple) else r).get("proximo"))


class TornTables(unittest.TestCase):
    """A tabela que vem torta é recusada com o erro que o atualizador espera, e a casa fica com a de antes."""

    def refused(self, check, data):
        with self.assertRaises(ValueError):
            check(data)

    def test_the_subscriptions(self):
        good = {k: [dict(x) for x in v] for k, v in bundled(tables.SUBSCRIPTIONS).items()}
        kind = "precos"
        for change in ({"id": 5}, {"palavras": [5]}, {"palavras": 5}, {"palavras": []}, {"url": 5}):
            self.refused(subscription_list.check_table, {**good, kind: [{**good[kind][0], **change}, *good[kind][1:]]})
        self.refused(subscription_list.check_table, {**good, kind: [5]})
        for change in ({"onde": [["tv"]]}, {"onde": "tv"}, {"tipo": "outro"}):
            self.refused(subscription_list.check_table, {**good, "promocoes": [{**good["promocoes"][0], **change}, *good["promocoes"][1:]]})
        self.refused(subscription_list.check_table, {"promocoes": 5, "precos": 5})

    def test_the_banks(self):
        good = bundled(tables.BANKS)
        first, rest = good["bancos"][0], good["bancos"][1:]
        for change in ({"nome": 5}, {"apelidos": 5}, {"apelidos": [5], "ofertas": "https://exemplo.com.br"}, {"codigo": rest[0]["codigo"]}, {"nome": rest[0]["nome"]}):
            self.refused(known_banks.check_table, {**good, "bancos": [{**first, **change}, *rest]})
        self.refused(known_banks.check_table, {**good, "bancos": [5, *rest]})
        self.refused(known_banks.check_table, {**good, "bancos": 5})
        nick = next(n for row in known_banks.rows() for n in row.get("apelidos", ()))
        self.assertTrue(known_banks.offers_page(nick))
        self.assertEqual(known_banks.offers_page(nick + " digital"), known_banks.offers_page(nick))
        self.assertEqual(known_banks.offers_page(nick + "x"), "")

    def test_the_peak_hours_and_the_mail_servers(self):
        good = bundled(tables.PEAK_HOURS)
        self.refused(peak_hours.check_table, {**good, "distribuidoras": {**good["distribuidoras"], "SOL": 5}})
        good = bundled(mail_servers.TABLE)
        self.refused(mail_servers.check_table, {**good, "provedores": [{**good["provedores"][0], "dominios": [5]}, *good["provedores"][1:]]})
        self.assertRegex(mail_servers.no_password_text("ana@hotmail.com"), "como o " + next(r["nome"] for r in good["provedores"] if r.get("senha") == "app"))

    def test_a_new_table_nobody_here_uses(self):
        tables.TABLES.changed("nome-que-nao-e-daqui")
