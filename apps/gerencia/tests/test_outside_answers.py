"""O que vem de fora no limite: a ANEEL, o medidor da luz, a CVM, a brapi, a BrasilAPI, a Pluggy e a IA dos benefícios, quando a resposta vem torta, no último
dia ou pela metade. Bancos e valores inventados, e nenhum pedido sai daqui."""
import io
import json
import unittest
import zipfile
from datetime import date, datetime, timedelta
from unittest import mock

from tests.base import import_server, temp_folder
S = import_server()
from integrations import brasilapi, cvm, energy, home_assistant, pluggy, quotes, stock_quotes  # noqa: E402
from services import aneel, benefits, known_banks, month_dates  # noqa: E402

NOW = datetime(2026, 6, 19, 10, 0)  # uma sexta-feira


class Light(unittest.TestCase):
    """O preço da luz e o consumo por horário."""

    def test_who_has_the_rate_today(self):
        rows = [{"company": n, "end": end} for n, end in (("Luz do Sol", "2026-06-19"), ("Luz da Lua", "2026-06-18"), ("Não informado", "2027-01-01"))]
        self.assertEqual(aneel.acronyms(rows, NOW.date()), ["Luz do Sol"], "a que vale até hoje ainda vale")

    def test_every_hour_counts_even_with_little_or_nothing(self):
        hour = lambda h, n: {"start": int(datetime(2026, 5, 4, h).timestamp() * 1000), "change": n}  # noqa: E731
        self.assertEqual([(t.hour, n) for t, n in aneel.hour_list({"s": [hour(1, 0), hour(2, 0.3), hour(3, -1), "x", hour(4, None)]}, "s")], [(1, 0), (2, 0.3)])
        self.assertEqual(aneel.hour_list(None, "s"), [])

    def test_how_much_of_the_hour_is_dear(self):
        """Terça; a hora mais cara das 18h30 às 21h30, com o meio uma hora antes e outra depois."""
        at = lambda h, m=0: aneel.parts(datetime(2026, 5, 5, h, m), 18 * 60 + 30)  # noqa: E731
        self.assertEqual([at(18), at(18, 30), at(17, 30), at(10)], [{"cara": 0.5, "meio": 0.5, "barata": 0}, {"cara": 1, "meio": 0, "barata": 0}, {"cara": 0, "meio": 1, "barata": 0}, {"cara": 0, "meio": 0, "barata": 1}])
        self.assertEqual(aneel.parts(datetime(2026, 5, 3, 19), 18 * 60)["barata"], 1, "no domingo, tudo barato")

    def test_twenty_five_days_make_a_month(self):
        """Dois kWh por dia às 3 da manhã: 25 dias são 50 kWh, R$ 50 na de hoje e R$ 40 na outra."""
        prices = {"comum": 1, "cara": 2, "meio": 1.5, "barata": 0.8}
        month = lambda days, kwh=2: aneel.compare([(datetime(2026, 5, d, 3), kwh) for d in range(1, days + 1)], 1, prices, 0, (60, 18 * 60, 60), NOW.date())  # noqa: E731
        self.assertEqual(month(25), {"meses": 1, "kwh": 50, "hoje": 50, "hora": 40, "cara": 0})
        self.assertEqual([month(24), month(31, 0)], [None, None])
        dear = aneel.compare([(datetime(2026, 5, d, 19), 2) for d in range(1, 32)], 0.5, prices, 0, (60, 18 * 60, 60), NOW.date())
        self.assertEqual((dear["kwh"], dear["hoje"], dear["cara"]), (62, 31, 65), "20 dias úteis dos 31: 65%")

    def test_the_newest_file_and_how_long_it_serves(self):
        asked, folder = [], temp_folder(self)
        files = [{"id": "velho", "datastore_active": True, "last_modified": "2026-01-01"}, {"id": "novo", "datastore_active": True, "last_modified": "2026-06-01"}, {"id": "sem-dia", "datastore_active": True}]

        def ask_for(dataset, action, **k):
            asked.append(k.get("resource_id") or action)
            return {"resources": files} if action == "package_show" else {"fields": [{"id": "x"}]}
        now = [NOW]
        a = aneel.Aneel(folder + "/a.json", lambda *x: None, ask_for, lambda: now[0])
        with mock.patch.object(aneel, "find_columns", lambda names, wanted: dict.fromkeys(wanted, "x")):
            self.assertEqual(a._file(aneel.RATES)["id"], "novo")
            for days, again in ((6, False), (8, True)):
                asked.clear()
                now[0] = NOW + timedelta(days=days)
                a._file(aneel.RATES)
                self.assertEqual(bool(asked), again, f"{days} dias depois")
            with mock.patch.object(a, "_rows", return_value=[]) as rows, mock.patch.object(aneel, "acronyms", lambda *x: ["Luz do Sol"]):
                for days, times in ((0, 1), (6, 1), (8, 2)):
                    now[0] = NOW + timedelta(days=days)
                    a.item_list()
                    self.assertEqual(rows.call_count, times, f"a lista, {days} dias depois")

    def test_the_company_that_changed_its_name(self):
        hours = {"Luz Nova": (60, None, 60), "Luz do Sol": (60, 1080, 60), "Luz da Lua": (60, 1110, 60)}
        with mock.patch.object(energy.peak_hours, "hours", lambda code: hours.get(code, (60, None, 60))):
            same, own, known = ({"de": "Luz Velha", "ini": ini, "propria": bool(ini)} for ini in (1110, 1110, 0))
            before = dict(same)
            for code in ("", "Luz Velha"):
                energy._follow_new_name(same, code)
                self.assertEqual(same, before, "sem nome novo, nada muda")
            energy._follow_new_name(own, "Luz Nova")
            self.assertEqual((own["de"], own["ini"], own["propria"]), ("Luz Nova", 1110, True), "a hora que a pessoa escolheu segue")
            energy._follow_new_name(known, "Luz do Sol")
            self.assertEqual((known["de"], known["propria"]), ("Luz do Sol", False), "sem hora própria, vale a da lista")
            listed = {"de": "Luz da Lua"}
            energy._follow_new_name(listed, "Luz do Sol")
            self.assertEqual(listed, {"de": "Luz do Sol"}, "a hora que vinha da lista segue vindo dela")

    def test_when_to_look_again(self):
        choice = {"hora": {"ligado": True, "de": "Luz do Sol", "ini": 1080, "propria": True}, "sensor": "sensor.luz", "preco": 1}
        with mock.patch.object(energy, "_energy_read", lambda: choice):
            asked = energy._request_time(choice, NOW)
            self.assertEqual(asked[-1], "2026-06")
            for hour, due in (({}, True), ({"pedido": asked}, False), ({"tentou": (NOW - timedelta(hours=energy.RETRY_HOUR + 1)).isoformat()}, True), ({"tentou": (NOW - timedelta(minutes=5)).isoformat()}, False)):
                choice["hora"] = {"ligado": True, "de": "Luz do Sol", "ini": 1080, "propria": True, **hour}
                self.assertEqual(energy.energy_live_hour(NOW), due, hour)
            choice["hora"] = {}
            self.assertFalse(energy.energy_live_hour(NOW), "sem a escolha inteira, nada a buscar")
            stale = []
            choice["hora"] = {"ligado": True, "de": "Luz do Sol"}
            with mock.patch.object(energy.ANEEL, "_stale", lambda at, hours: stale.append(hours) or True), mock.patch.object(energy.ANEEL, "read", lambda: {}):
                self.assertTrue(energy.tariff_is_due())
            self.assertEqual(stale[0], energy.TARIFF_DAYS * 24)

    def month(self, *ls, value=5):
        """A leitura do medidor no fixo da luz: o que ficou em junho."""
        d = S.empty()
        d["recorrencias"] = [{"id": "r-gas", "tipo": "despesa", "descricao": "Gás", "valor": 9, "dia": 5, "inicio": "2026-01"}, {"id": "r-luz", "tipo": "despesa", "descricao": "Luz", "valor": value, "dia": 8, "inicio": "2026-01"}]
        d["lancamentos"] = list(ls)
        kept, saved = [], []
        choice = {"ligado": True, "fixo": "r-luz", "sensor": "sensor.luz", "preco": 1, "extra": 0}
        with mock.patch.object(energy, "_energy_read", lambda: dict(choice)), mock.patch.object(energy, "_energy_write", kept.append), mock.patch.object(energy, "energy_kwh", lambda sensor, now: 57 if sensor == "sensor.luz" else None), \
                mock.patch.object(energy.store, "load", lambda: d), mock.patch.object(energy.store, "save", lambda *a, **k: saved.append(1)), mock.patch.object(energy, "energy_state", lambda: {}):
            energy.refresh_energy(NOW)
            energy.refresh_energy(NOW)
        return d["lancamentos"], len(saved), kept[-1]

    def test_the_forecast_goes_to_the_month_of_the_light(self):
        entry = lambda rec, ym, **more: {"id": f"{rec}-{ym}", "tipo": "despesa", "descricao": "x", "valor": 1, "data": f"{ym}-08", "recorrencia": rec, "competencia": ym, "pago": False, **more}  # noqa: E731
        others = [entry("r-gas", "2026-06"), entry("r-luz", "2026-05")]
        ls, saves, kept = self.month(*others)
        self.assertEqual(([l["valor"] for l in ls[:2]], ls[2]["recorrencia"], ls[2]["competencia"]), ([1, 1], "r-luz", "2026-06"), "nem o gás nem o mês passado mudam")
        self.assertEqual((ls[2]["valor"], saves), (kept["ultimo"]["projetado"], 1), "a segunda leitura igual não grava de novo")
        ls, saves, _ = self.month(entry("r-luz", "2026-06", valor=ls[2]["valor"], obs="ver com a Ana"))
        self.assertEqual((ls[0]["obs"].startswith("ver com a Ana · Energia: "), saves), (True, 1), "o valor é o mesmo, e a observação nova entra")
        self.assertTrue(self.month(entry("r-luz", "2026-06", pago=True))[2]["ultimo"]["pago"])

    def test_turning_it_on_asks_for_the_three(self):
        full = {"fixo": "r-luz", "sensor": "sensor.luz", "preco": 1}
        for missing in full:
            with mock.patch.object(energy, "_energy_read", lambda missing=missing: {k: v for k, v in full.items() if k != missing}), mock.patch.object(energy, "_energy_write"), self.assertRaises(ValueError, msg=missing):
                energy.change_energy({"ligado": True})

    def test_what_the_ai_said_of_the_price(self):
        answer, kept = {"preco_kwh": 0.98, "bandeira": "verde", "como": "com os impostos", "distribuidora": "Luz do Sol", "fonte": "http://sem-cadeado"}, []
        with mock.patch.object(energy.settings, "IA_MOCK", False), mock.patch.object(energy.requests, "ai_research", lambda *a: False), mock.patch.object(energy.requests, "ai_call", lambda *a, **k: {"service_response": {"data": answer}}), \
                mock.patch.object(energy, "_energy_read", dict), mock.patch.object(energy, "_energy_write", kept.append), mock.patch.object(energy, "energy_state", lambda: {}), \
                mock.patch.object(energy.usage, "is_ai_enabled", lambda d: True):
            energy.energy_fetch_price("Campinas, SP")
        self.assertEqual({k: kept[0]["tarifa"][k] for k in ("distribuidora", "bandeira", "como", "fonte")}, {"distribuidora": "Luz do Sol", "bandeira": "verde", "como": "com os impostos", "fonte": ""})


class Funds(unittest.TestCase):
    def zipped(self, **files):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            for name, lines in files.items():
                z.writestr(name + ".csv", "\n".join(lines).encode("latin-1"))
        b.seek(0)
        return b

    def test_the_quota_of_today_and_the_short_line(self):
        cnpj = "11222333000144"
        rows = ["CNPJ_FUNDO_CLASSE;ID_SUBCLASSE;DT_COMPTC;VL_QUOTA", f"{cnpj};;2026-06-18;1.5", f"{cnpj};;2026-06-19;0.5", f"{cnpj};;2026-06-20;9", f"{cnpj};;2026-06-19", "x"]
        self.assertEqual(cvm.read_quotas(self.zipped(inf_diario=rows), {(cnpj, "")}, "2026-06-19"), {(cnpj, ""): {"preco": 0.5, "em": "2026-06-19"}}, "a de hoje vale, também abaixo de um real")

    def test_the_sizes_it_accepts(self):
        """O mês tem 12 MB e abre em 60: o limite fica bem acima."""
        self.assertTrue(cvm.MAX_DOWNLOAD > 50 * 2 ** 20 and cvm.MAX_READ > 300 * 2 ** 20 and cvm.MAX_PAGE > 2 ** 19 and cvm.CHUNK > 1000)

    def test_a_fund_without_a_name_or_a_number(self):
        head = "ID_Registro_Fundo;ID_Registro_Classe;CNPJ_Classe;Tipo_Classe;Denominacao_Social;Situacao"
        classes = [head, "1;10;11222333000144;Classe FIF;FUNDO SOL;Em Funcionamento", "1;11;sem;Classe FIF;SEM NUMERO;Em Funcionamento", "1;12;11222333000145;Classe FIF;;Em Funcionamento"]
        subs = ["ID_Registro_Classe;ID_Subclasse;Denominacao_Social;Situacao"]
        found = cvm.read_registry(self.zipped(registro_classe=classes, registro_fundo=["x"], registro_subclasse=subs))
        self.assertEqual([x for x in found if x[2] in ("SEM NUMERO", "")], [])


class Shares(unittest.TestCase):
    def test_what_counts_as_a_share(self):
        d = {"investimentos": [{"ticker": "SOLA3", "qtd": 10}, {"ticker": "", "qtd": 10}, {"ticker": "LUAA4", "qtd": 0}]}
        self.assertEqual([(t, q) for _, t, q in stock_quotes.papers(d)], [("SOLA3", 10)])

    def test_the_value_changes_by_the_cent(self):
        day, price = "2026-06-19", {"SOLA3": {"preco": 2, "em": "x"}}
        one = lambda **more: {"ticker": "SOLA3", "qtd": 10, "valor": 20, "data_valor": day, "cotacao": {"preco": 2, "em": "x"}, **more}  # noqa: E731
        for share, changed in ((one(), 0), (one(valor=20.01), 1), (one(data_valor="2026-06-18"), 1), (one(cotacao={"preco": 1, "em": "x"}), 1)):
            self.assertEqual((stock_quotes.apply({"investimentos": [share]}, price, day), share["valor"], share["data_valor"]), (changed, 20, day))

    def test_a_share_of_cents(self):
        body = {"results": [{"regularMarketPrice": 0.42, "longName": "Sol"}]}
        with mock.patch.object(stock_quotes.key_domains, "open_with_key") as answer:
            for payload, price in ((body, 0.42), ({"results": {"regularMarketPrice": 1}}, None), ({"results": []}, None), ({"results": ["x"]}, None)):
                answer.return_value = mock.MagicMock(headers={})
                answer.return_value.__enter__.return_value = answer.return_value
                answer.return_value.read.return_value = json.dumps(payload).encode()
                if price is None:
                    with self.assertRaises(stock_quotes.Err):
                        stock_quotes.quote("SOLA3", "chave-inventada", base="http://127.0.0.1:9")
                else:
                    self.assertEqual(stock_quotes.quote("SOLA3", "chave-inventada", base="http://127.0.0.1:9")["preco"], price)

    def test_the_quota_it_says(self):
        say = lambda limit, left, reset=None: stock_quotes.read_quota({"RateLimit-Limit": str(limit), "RateLimit-Remaining": str(left), **({"RateLimit-Reset": str(reset)} if reset is not None else {})}, NOW)  # noqa: E731
        self.assertEqual(say(15000, 15000, 0), {"limite": 15000, "restam": 15000, "renova": "2026-06-19T10:00:00"}, "a cota inteira, que volta agora")
        self.assertEqual(say(15000, 14999, 86400)["renova"], "2026-06-20T10:00:00")
        self.assertEqual(say(15000, 1, int((NOW + timedelta(hours=2)).timestamp()))["renova"], "2026-06-19T12:00:00", "o dia da volta, no lugar dos segundos")

    def test_the_count_of_the_month(self):
        """Duas buscas de três papéis somam seis; no mês seguinte, começa do zero."""
        b = {}
        with mock.patch.object(quotes.settings, "now_iso", lambda: "2026-06-19T10:00:00"):
            quotes._brapi_sum(b, 3)
            quotes._brapi_sum(b, 3)
        self.assertEqual(b["cota"], {"mes": "2026-06", "usadas": 6})
        with mock.patch.object(quotes.settings, "now_iso", lambda: "2026-07-01T10:00:00"):
            quotes._brapi_sum(b, 2)
        self.assertEqual(b["cota"], {"mes": "2026-07", "usadas": 2})

    def test_when_the_quota_ran_out(self):
        plan = lambda left, renews: quotes._brapi_quota({"plano": {"limite": 100, "restam": left, "renova": renews}}, NOW)  # noqa: E731
        self.assertEqual((plan(0, "2026-06-20T00:00:00")["real"], plan(0, "2026-06-20T00:00:00")["usadas"]), (True, 100), "nenhuma consulta sobrando também é uma resposta")
        self.assertEqual(plan(3, "2026-06-19T10:00:00")["restam"], 100, "na hora em que volta, ela é inteira")

    def test_only_the_currencies_it_knows(self):
        folder = temp_folder(self)
        with open(folder + "/c.json", "w", encoding="utf-8") as f:
            f.write('{"moedas": {"USD": {"valor": 5, "data": "2026-06-18"}, "XYZ": {"valor": 1}, "EUR": "x", "GBP": {"valor": 0}}, "buscado_em": "2026-06-19T09:00:00"}')
        with mock.patch.object(quotes, "EXCHANGE_FILE", folder + "/c.json"):
            self.assertEqual(quotes.exchange_state(fetch=False), {"moedas": {"USD": {"valor": 5, "data": "2026-06-18"}}, "buscado_em": "2026-06-19T09:00:00"})


class Brazil(unittest.TestCase):
    def test_the_holidays_that_came(self):
        good = [{"date": f"2026-0{k}-01", "name": f"Dia {k}"} for k in range(1, 6)]
        with mock.patch.object(brasilapi, "_get", lambda *a, **k: [*good, {"date": "2025-01-01", "name": "De outro ano"}, {"date": "2026-01-01", "name": "De novo"}, {"date": "", "name": "Sem dia"}, "x"]):
            self.assertEqual(brasilapi.api_holidays(2026), {f"2026-0{k}-01": f"Dia {k}" for k in range(1, 6)})
        with mock.patch.dict(month_dates.HOLIDAYS, {y: {"x": str(y)} for y in range(2024, 2030)}, clear=True):
            self.assertEqual(sorted(brasilapi.screen_holidays(date(2026, 6, 19))), ["2025", "2026", "2027"])

    def test_the_bank_by_its_code(self):
        banks = [{"codigo": "001", "ispb": "00000000", "nome": "Banco Sol", "oficial": "BCO SOL S.A."}]
        self.assertEqual([(brasilapi.by_code(c, banks) or {}).get("nome") for c in ("1", "001", "00000000", "", None, "0001", "12")], ["Banco Sol"] * 3 + [None] * 4)
        self.assertIn("(BCO SOL S.A.)", brasilapi.row(banks[0]))
        self.assertNotIn("(", brasilapi.row({"codigo": "001", "nome": "Banco Sol", "oficial": "", "ispb": ""}))
        self.assertEqual(brasilapi._tidy("BCO ABCD SOL S.A."), "Banco Abcd SOL S.A.", "quatro letras já são um nome; três ficam como sigla")

    def test_the_friendly_name_of_now(self):
        code, name = next(iter(known_banks.friendly().items()))
        self.assertEqual([b["nome"] for b in brasilapi._with_friendly([{"codigo": code, "nome": "Velho", "oficial": "VELHO S.A."}, {"codigo": "998", "nome": "Velho", "oficial": "BANCO NOVO S.A."}, {"codigo": "999", "nome": "Velho"}])],
                         [name, "Banco Novo S.A.", "Velho"])

    def test_the_list_once_a_month(self):
        ago = lambda **delta: (datetime.now() - timedelta(**delta)).isoformat()  # noqa: E731
        for kept, looks in (({"bancos": [1], "buscado_em": ago(days=29)}, False), ({"bancos": [1], "buscado_em": ago(days=31)}, True), ({"buscado_em": ago(days=1)}, True), ({}, True), ({"falhou_em": ago(hours=1)}, False)):
            with mock.patch.object(brasilapi, "_read", lambda file, kept=kept: dict(kept)), mock.patch.object(brasilapi, "api_banks", lambda **k: [1]), mock.patch.object(brasilapi, "_write"), mock.patch.object(brasilapi, "load_banks"):
                self.assertEqual(brasilapi.refresh_banks("x"), looks, kept)


class OpenFinance(unittest.TestCase):
    def banks(self, **kept):
        written = []
        b = pluggy.Banks("x", written.append, lambda *a: None, lambda: NOW)
        b.read = lambda: kept
        return b, written

    def test_the_bank_of_the_account(self):
        ours = {"connector": {"name": "MeuPluggy", "id": 200}}
        with mock.patch.object(pluggy.brasilapi, "by_code", lambda c: {"nome": "Banco " + c}):
            got = [pluggy.bank_name(ours, [{"bankData": {"transferNumber": n}}]) for n in ("77/0001/123", "0077/1/2", "abc/1", "/1")]
        self.assertEqual(got[0], "Banco 077")
        self.assertEqual(len(set(got[1:])), 1, "sem um código de banco, o nome da conexão")
        self.assertNotIn("Banco", got[1])

    def test_which_side_the_money_went(self):
        account = {"id": "a", "cartao": False}
        row = lambda amount, card=False, **more: pluggy.row({"id": "t", "date": "2026-06-10T12:00:00Z", "amount": amount, "description": "Mercado Sol", **more}, {**account, "cartao": card}, "2026-06-19")["valor"]  # noqa: E731
        self.assertEqual([row(-0.5), row(0.5), row(0.5, type="DEBIT"), row(-0.5, type="CREDIT"), row(0.5, True), row(-0.5, True)], [-0.5, 0.5, -0.5, 0.5, -0.5, 0.5], "no cartão, o positivo é a compra")
        twice = pluggy.row({"id": "t", "date": "2026-06-10", "amount": 10, "description": "Loja", "creditCardMetadata": {"installmentNumber": 1, "totalInstallments": 2}}, {"id": "a", "cartao": True}, "2026-06-19")
        self.assertEqual((twice["parcela_atual"], twice["parcelas_total"]), (1, 2))

    def test_what_the_person_has_to_do(self):
        item = {"item": "i", "nome": "Banco Sol", "ate": "2026-07-01"}
        self.assertEqual(self.banks(tipo="chaves", erro="A chave saiu.", itens=[item])[0].idle(), [("chaves", "Open Finance", "A chave saiu.")])
        self.assertEqual([len(self.banks(itens=[{**item, **s}])[0].expiring()) for s in ({}, {"situacao": "ok"}, {"situacao": "entrar"}, {"ate": "2026-12-01"}, {"ate": ""})], [1, 1, 0, 0, 0])
        self.assertEqual([self.banks(**k)[0].state()["tem"] for k in ({"id": "a"}, {"segredo": "b"}, {"id": "a", "segredo": "b"})], [False, False, True])

    def test_the_keys_serve_until_they_change(self):
        b, _ = self.banks()
        first = b._client({"id": "a", "segredo": "s1"})
        self.assertIs(b._client({"id": "a", "segredo": "s1"}), first)
        self.assertIsNot(b._client({"id": "a", "segredo": "s2"}), first)
        for half in ({"id": "a"}, {"segredo": "s"}):
            with self.assertRaises(pluggy.Err):
                b._client(half)

    def test_changing_only_the_secret(self):
        """A pessoa cola só o Client Secret novo: o Client ID que já estava continua."""
        cid = "11111111-2222-3333-4444-555555555555"
        b, written = self.banks(id=cid, segredo="segredo-velho", erro="A chave saiu.", tipo="chaves")
        with mock.patch.object(pluggy.Client, "enter"):
            b.do_change({"segredo": "segredo-novo"})
        self.assertEqual({k: json.loads(written[-1])[k] for k in ("id", "segredo", "erro", "tipo")}, {"id": cid, "segredo": "segredo-novo", "erro": "", "tipo": ""})

    def test_a_line_without_a_number_does_not_stop_the_rest(self):
        c = pluggy.Client("a", "b")
        c.read = lambda path: {"results": ["x", {"nome": "sem id"}, {"id": "1"}]}
        self.assertEqual((c.accounts("i"), c.entries("a", "2026-06-01", "2026-06-19")), ([{"id": "1"}], [{"id": "1"}]))

    def test_the_first_day_it_reads(self):
        """A conta ligada em 1º de junho: o que é de 1º de junho entra, o de maio e o sem dia não."""
        b, _ = self.banks()
        got, kept = [], {}
        rows = [{"id": str(k), "date": day, "amount": -10, "description": "Mercado Sol"} for k, day in enumerate(("2026-06-01", "2026-05-31", "", "2026-06-19"))]
        receive = lambda name, account, arrived: got.extend(x["data"] for x in arrived) or {x["id"] for x in arrived}  # noqa: E731
        b._account(mock.Mock(entries=lambda *a: rows), kept, {"nome": "Banco Sol"}, {"id": "c", "cartao": False, "desde": "2026-06-01"}, NOW.date(), receive)
        self.assertEqual((sorted(got), sorted(kept["vistos"]["c"])), (["2026-06-01", "2026-06-19"], ["0", "3"]))


class BenefitsReading(unittest.TestCase):
    """O que vai para a IA e o que volta, com uma IA de mentira."""

    def read(self, answers, text="", files=(), url="", what="benefits_read", **body):
        asked, queue = [], list(answers)

        def ai_task(d, kind, name, instructions, files=(), **k):
            asked.append(instructions)
            r = queue.pop(0)
            if isinstance(r, Exception):
                raise r
            return r
        d = S.empty()
        d["bancos"] = [{"nome": "Banco Sol", "contas": [{"id": "k", "pessoa": "Ana"}]}]
        d["recorrencias"] = [{"id": "r0", "tipo": "despesa", "descricao": "Aluguel", "valor": 900, "dia": 5, "inicio": "2026-01"}, {"id": "r1", "tipo": "despesa", "descricao": "Clube Lua", "valor": 39.9, "dia": 5, "inicio": "2026-01"}]
        with mock.patch.object(benefits.settings, "IA_MOCK", False), mock.patch.object(benefits.store, "load", lambda: d), mock.patch.object(benefits.reading, "_ai_source", lambda b, kind, **k: (d, text, list(files), url)), \
                mock.patch.object(benefits.reading, "ai_task", ai_task), mock.patch.object(benefits, "_check_sites", lambda items: None), mock.patch.object(benefits.savings_tips, "is_ai_available", lambda d: True), \
                mock.patch.object(benefits, "_site_opens", lambda u: True), mock.patch.object(benefits.prompts, "pdf_text", lambda raw: "Sala VIP no clube"):
            return getattr(benefits, what)(body), asked

    def test_what_is_not_written_is_counted(self):
        text = "Sala VIP 4 vezes por ano. Invista R$ 50 mil e ganhe Cashback"
        r, asked = self.read([{"beneficios": [{"nome": "Sala VIP", "tipo": "contagem", "total": 4, "renova": "ano", "trecho": "Sala VIP 4 vezes por ano"}, {"nome": "Inventado", "trecho": "não está"}],
                               "oportunidades": [{"tipo": "investido", "ganha": "Cashback", "valor": 50000, "trecho": "Invista R$ 50 mil e ganhe Cashback"}, {"tipo": "investido", "ganha": "Nada", "valor": 9, "trecho": "Invista R$ 9 e ganhe Nada"},
                                                 {"tipo": "investido", "ganha": "Outro", "valor": 8, "trecho": "Invista R$ 8 e ganhe Outro"}]}], text, origem="fixo:r1")
        self.assertEqual(([b["nome"] for b in r["beneficios"]], [o["ganha"] for o in r["oportunidades"]], r["recusados"]), (["Sala VIP"], ["Cashback"], 3))
        self.assertIn("A pessoa paga hoje R$ 39,90 por mês", asked[0], "o preço do clube de agora")
        self.assertNotIn("paga hoje", self.read([{"beneficios": [{"nome": "Sala VIP"}]}], origem="conta:k")[1][0])

    def test_the_next_level_and_the_goal_near_it(self):
        """A mesma condição não vem duas vezes, e a de outro valor fica."""
        goal = lambda v: {"tipo": "investido", "ganha": f"Nível {v}", "valor": v}  # noqa: E731
        r, _ = self.read([{"beneficios": [{"nome": "Sala VIP"}], "oportunidades": [goal(50000), goal(50000.5)], "proximo_nivel": {"nivel": "Ouro", "valor": 50000}}], origem="conta:k")
        self.assertEqual(([o["valor"] for o in r["oportunidades"]], r["proximo"]["nivel"]), ([50000.5], "Ouro"))
        r, _ = self.read([{"beneficios": [{"nome": "Sala VIP", "trecho": "Sala VIP"}], "proximo_nivel": {"nivel": "Ouro", "valor": 50000, "trecho": "Ouro com R$ 50 mil"}}], "Sala VIP", origem="conta:k")
        self.assertNotIn("proximo", r, "o nível que não está escrito no texto")

    def test_an_ai_that_does_not_read_pdf(self):
        down = home_assistant.HaError("não leio PDF")
        r, asked = self.read([down, {"beneficios": [{"nome": "Sala VIP", "trecho": "Sala VIP no clube"}]}], files=[(b"x", "application/pdf")], origem="fixo:r1")
        self.assertEqual((len(asked), [b["nome"] for b in r["beneficios"]]), (2, ["Sala VIP"]))
        for what in ("benefits_read", "read_miles"):
            for files in ([], [(b"x", "image/jpeg")]):
                with self.assertRaises(ValueError, msg=(what, files)):
                    self.read([down], "texto", files, what=what, origem="fixo:r1", programa="Sol")

    def test_the_level_goes_in_the_request_of_the_miles(self):
        _, asked = self.read([{"saldo": 1000}], "Saldo de 1000 milhas", what="read_miles", programa="Sol Milhas", nivel="Prata")
        self.assertIn('"Prata"', asked[0])

    def test_where_the_benefit_comes_from(self):
        _, asked = self.read([{"descricao": "Um lugar para esperar o voo."}], what="benefits_explain", nome="Sala VIP", origem="fixo:r1")
        self.assertIn("Clube Lua", asked[0])

    def test_the_site_that_answers(self):
        for status, opens in ((200, True), (399, True), (400, False), (404, False)):
            page = mock.MagicMock()
            page.__enter__.return_value = mock.Mock(status=status)
            with mock.patch.object(benefits.investment_offers, "_open_url", lambda *a, page=page, **k: page):
                self.assertEqual(benefits._site_opens("https://exemplo.com"), opens)

    def test_three_names_fit(self):
        self.assertEqual([benefits.benefit_line("Ana", list("abcde")[:n]) for n in (3, 4)], ["Ana: a, b, c", "Ana: a, b, c e mais 1"])
