"""A luz por horário (a tarifa branca) compensa? Os preços e a bandeira da ANEEL (aneel.py), a conta por hora, a escolha no energia.json e a
ferramenta conta_de_luz. Nenhum teste sai para a internet: as respostas são inventadas."""
import copy
import json
import os
import tempfile
import unittest
from datetime import date, datetime, timedelta
import unittest.mock as mock

from tests.base import import_server
from tests.fakes import FakeWS
S = import_server()
from tests.test_integration import data as dados_base  # noqa: E402
from data import tables  # noqa: E402
from services import aneel as A  # noqa: E402
from services import peak_hours as PH  # noqa: E402
from integrations import energy_meter as E  # noqa: E402
from assistant import energy  # noqa: E402

NOW = datetime(2026, 11, 16, 12, 0)
TODAY = NOW.date()
TABLE = tables.TABLES.table(tables.PEAK_HOURS)


def row(modality, gas_station, thread, energy_value, ini="2026-08-22", end="2027-08-21", who="CELESC", **more):
    return {"SigAgente": who, "NumCNPJDistribuidora": "11222333000181", "DscSubGrupo": "B1", "DscClasse": "Residencial", "DscSubClasse": "Residencial", "DscBaseTarifaria": "Tarifa de Aplicação",
            "DscDetalhe": "Não se aplica", "DatInicioVigencia": ini, "DatFimVigencia": end, "DscModalidadeTarifaria": modality, "NomPostoTarifario": gas_station, "VlrTUSD": thread, "VlrTE": energy_value, **more}


def read_items(dataset, rows):
    """As linhas como o módulo as recebe, com os nomes de dentro."""
    names = A.find_columns(NAMES[dataset], A.COLUMNS[dataset])
    return [{x: y.get(name) for x, name in names.items()} for y in rows]


PRICES = [row("Convencional", "Não se aplica", "400,00", "350,00"), row("Convencional pré-pagamento", "Não se aplica", "1,00", "1,00"),
          row("Branca", "Ponta", "1.000,00", "500,00"), row("Branca", "Intermediário", "600,00", "300,00"), row("Branca", "Fora ponta", "300,00", "300,00"),
          row("Branca", "Ponta", "1,00", "1,00", "2025-08-22", "2026-08-21"), row("Branca", "Outro", "9,00", "9,00"),
          row("Convencional", "Não se aplica", "7,00", "7,00", DscSubClasse="Baixa Renda"), row("Convencional", "Não se aplica", "8,00", "8,00", DscBaseTarifaria="Base Econômica")]
P = {"comum": 0.75, "cara": 1.5, "meio": 0.9, "barata": 0.6, "desde": "2026-08-22", "cnpj": "11222333000181", "sigla": "CELESC"}
BAND = [{"DatCompetencia": "2026-11-01", "NomBandeiraAcionada": "Vermelha P1", "VlrAdicionalBandeira": "44,63"}, {"DatCompetencia": "2026-10-01"}]


def consumption(per_hour, months=("2026-08", "2026-09", "2026-10"), days=31):
    """[(hora, kWh)]: per_hour(t) de cada hora dos meses."""
    out = []
    for m in months:
        t = datetime.fromisoformat(m + "-01")
        while f"{t:%Y-%m}" == m and t.day <= days:
            out.append((t, per_hour(t)))
            t += timedelta(hours=1)
    return out


NAMES = {A.RATES: ["_id", "DatGeracaoConjuntoDados", "SigAgenteAcessante", *PRICES[0]], A.FLAGS: ["_id", "DatCompetencia", "NomBandeiraAcionada", "VlrAdicionalBandeira"]}
OTHER_ONES = ["DatVigencia", "NomBandeiraAcionada", "VlrAdicionalBandeiraRSMWh"]  # a lista dos adicionais, no mesmo conjunto


class Fake:
    """A ANEEL de mentira: a ficha de cada conjunto e as linhas do arquivo de hoje. Conta os pedidos e pode ficar fora do ar."""

    def __init__(self):
        self.outside, self.requests, self.profiles, self.price_values, self.flags = False, [], 0, PRICES, BAND
        self.files = {A.RATES: {"tarifas": NAMES[A.RATES]}, A.FLAGS: {"adicional": OTHER_ONES, "acionamento": NAMES[A.FLAGS]}}

    def __call__(self, dataset, action, **k):
        if self.outside:
            self.requests.append(k)
            raise A.Err("fora do ar")
        if action == "package_show":
            self.profiles += 1
            pdf = {"id": "manual", "format": "PDF", "datastore_active": False}
            return {"resources": [pdf, *({"id": x, "format": "CSV", "datastore_active": True, "last_modified": "2026-11-16"} for x in self.files[dataset])]}
        if k["resource_id"] not in self.files[dataset]:
            raise A.Refused("a ANEEL respondeu 404")
        if k["limit"] == 0:
            return {"fields": [{"id": x, "type": "text"} for x in self.files[dataset][k["resource_id"]]], "records": []}
        self.requests.append(k)
        if dataset == A.FLAGS:
            return {"records": self.flags}
        if "DscModalidadeTarifaria" in k["filters"]:
            return {"records": [{"SigAgente": x, "DatFimVigencia": "2027-08-21"} for x in ("LIGHT SESA", "CELESC", "Não Informado", "EDP SP")] + [{"SigAgente": "ANTIGA", "DatFimVigencia": "2026-01-01"}]}
        return {"records": [{**x, "SigAgente": k["filters"].get("SigAgente", x["SigAgente"])} for x in self.price_values]}


class Account(unittest.TestCase):
    def test_os_precos_de_hoje(self):
        self.assertEqual(A.price_values(read_items(A.RATES, PRICES), TODAY), P)
        self.assertIsNone(A.price_values(read_items(A.RATES, PRICES[:3]), TODAY), "falta um dos três")
        self.assertIsNone(A.price_values(read_items(A.RATES, PRICES), date(2028, 1, 1)), "nenhum vale nesse dia")
        self.assertEqual((A._num("1.049,04"), A._num(",00"), A._num("x")), (1049.04, 0.0, None))

    def test_a_bandeira_do_mes(self):
        self.assertEqual(A.flag(read_items(A.FLAGS, BAND), TODAY), {"mes": "2026-11", "nome": "vermelha, patamar 1", "valor": 0.04463})
        self.assertIsNone(A.flag(read_items(A.FLAGS, BAND), date(2026, 12, 1)), "a de dezembro ainda não saiu")
        self.assertIsNone(A.flag(read_items(A.FLAGS, BAND), date(2026, 10, 1)), "sem o valor")

    def test_em_qual_preco_cai_cada_hora(self):
        q = lambda h, d=16, **k: A.parts(datetime(2026, 11, d, h), k.get("ini", 1080), k.get("before", 60), k.get("after", 60))  # noqa: E731
        self.assertEqual([next(k for k, v in q(h).items() if v == 1) for h in (16, 17, 18, 20, 21, 22)], ["barata", "meio", "cara", "cara", "meio", "barata"])
        self.assertEqual(q(18, ini=1110), {"cara": 0.5, "meio": 0.5, "barata": 0.0}, "das 18h30: meia hora de cada")
        self.assertEqual(q(21, after=0)["barata"], 1)
        self.assertEqual(q(19, 15)["barata"], 1, "domingo")
        self.assertEqual(q(19, 2)["barata"], 1, "Finados, uma segunda-feira")

    def test_compara_os_ultimos_meses(self):
        # tudo de madrugada: paga só o mais barato; a proporção dos preços oficiais vale para o preço com impostos da casa
        c = A.compare(consumption(lambda t: 10 if t.hour == 3 else 0), 1.0, P, 0, (60, 1080, 60), TODAY)
        self.assertEqual((c["meses"], c["kwh"], c["hoje"], c["hora"], c["cara"]), (3, 920, 920, 736, 0))
        self.assertEqual(A.verdict(c), "sim")
        c = A.compare(consumption(lambda t: 1 if 18 <= t.hour < 21 else 0), 1.0, P, 0, (60, 1080, 60), TODAY)
        self.assertEqual(A.verdict(c), "nao")
        self.assertTrue(60 < c["cara"] < 75, "os fins de semana e feriados ficam fora")
        self.assertEqual(A.verdict({"hoje": 100, "hora": 101.9}), "igual")
        # a bandeira entra igual em todos os horários: a diferença entre eles encolhe
        early_hours = consumption(lambda t: 10 if t.hour == 3 else 0)
        self.assertGreater(A.compare(early_hours, 1.0, P, 0.0787, (60, 1080, 60), TODAY)["hora"], 736)

    def test_so_o_mes_inteiro_conta(self):
        self.assertIsNone(A.compare([], 1.0, P, 0, (60, 1080, 60), TODAY))
        self.assertIsNone(A.compare(consumption(lambda t: 1, days=24), 1.0, P, 0, (60, 1080, 60), TODAY))
        self.assertIsNone(A.compare(consumption(lambda t: 0), 1.0, P, 0, (60, 1080, 60), TODAY), "o medidor parado")
        self.assertEqual(A.compare(consumption(lambda t: 1, ("2026-10", "2026-11")), 1.0, P, 0, (60, 1080, 60), TODAY)["meses"], 1, "o mês de hoje fica fora")

    def test_o_pedido_ao_home_assistant_e_as_horas(self):
        a = datetime(2026, 1, 16, 12, 0).astimezone()
        p = A.request("sensor.x", a)
        self.assertEqual((p["start_time"][:19], p["end_time"][:19], p["period"], p["units"]), ("2025-10-01T00:00:00", "2026-01-01T00:00:00", "hour", {"energy": "kWh"}))
        ms = datetime(2026, 10, 1, 18).timestamp() * 1000
        self.assertEqual(A.hour_list({"s": [{"start": ms, "change": 2}, {"start": ms, "change": None}, {"start": ms, "change": -1}, {"change": 1}, 3]}, "s"), [(datetime(2026, 10, 1, 18), 2.0)])
        self.assertEqual((A.hour_list(None, "s"), A.hour_list({}, "s")), ([], []))

    def test_as_horas_das_distribuidoras(self):
        self.assertEqual((PH.hours("CELESC"), PH.hours("LIGHT SESA"), PH.hours("COELBA")), ((60, 1110, 60), (0, 1050, 120), (120, 1080, 0)))
        self.assertEqual((PH.hours("EDP SP"), PH.hours("NAO EXISTE")), ((60, 0, 60), (60, 0, 60)), "quem não está na lista: a pessoa diz")
        self.assertEqual((PH.name("ELETROPAULO"), PH.name("Ceraçá"), PH.name(None)), ("Enel São Paulo", "Ceraçá", ""))

    def test_how_long_the_dear_hours_last(self):
        """Da tabela: se a ANEEL muda a duração, a conta acompanha sem reiniciar."""
        with open(os.path.join(os.path.dirname(S.WWW), "tables", "peak-hours.json"), encoding="utf-8") as f:
            data = json.load(f)["data"]
        self.addCleanup(PH.use_table, data)
        day = datetime(2026, 10, 1, 20)  # uma quinta-feira
        self.assertEqual((PH.length(), A.parts(day, 1080, 60, 60)["cara"], A.parts(day.replace(hour=21), 1080, 60, 60)["meio"]), (data["horas_da_ponta"] * 60, 1.0, 1.0))
        PH.use_table({**data, "horas_da_ponta": 2})
        self.assertEqual((PH.length(), A.parts(day, 1080, 60, 60)["cara"], A.parts(day, 1080, 60, 60)["meio"]), (120, 0.0, 1.0))

    def test_a_tabela_que_nao_confere_nao_entra(self):
        with open(os.path.join(os.path.dirname(S.WWW), "tables", "peak-hours.json"), encoding="utf-8") as f:
            data = json.load(f)["data"]
        PH.check_table(data)
        for change in ({"cara": "18:15"}, {"cara": "14:30"}, {"cara": "21:30"}, {"cara": 1080}, {"antes": -1}, {"antes": True}, {"depois": 200}, {"depois": None}, {"nome": 5}, {"nome": "x" * 90}):
            wrong = copy.deepcopy(data)
            wrong["distribuidoras"]["CELESC"].update(change)
            with self.subTest(change), self.assertRaises(ValueError):
                PH.check_table(wrong)
        for wrong in (None, {}, {"distribuidoras": []}, {"distribuidoras": {"CELESC": {}}}, {"distribuidoras": {**data["distribuidoras"], "CELESC": []}}, *({**data, "horas_da_ponta": bad} for bad in (0, 7, "3", 2.5, True, None)), {**data, "horas_fonte": "https://exemplo.org/x"}):
            with self.assertRaises(ValueError):
                PH.check_table(wrong)
        self.assertEqual((A.clock(1080), A.clock(1110), A.clock(1440)), ("18h", "18h30", "0h"))


class Stored(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.when, self.fake, self.reg = [NOW], Fake(), []
        self.a = A.Aneel(os.path.join(self.folder, "a.json"), lambda *x: self.reg.append(x), self.fake, lambda: self.when[0])

    def test_a_lista_e_os_precos_ficam_guardados(self):
        self.assertEqual(self.a.item_list(), ["CELESC", "EDP SP", "LIGHT SESA"], "pelo nome, sem a que venceu nem a sem nome")
        self.a.item_list()
        self.assertEqual(len(self.fake.requests), 1)
        self.assertEqual(self.a.price_values("CELESC"), P)
        self.a.price_values("CELESC")
        self.assertEqual(len(self.fake.requests), 2)
        self.a.price_values("LIGHT SESA")
        self.assertEqual(self.fake.requests[-1]["filters"]["SigAgente"], "LIGHT SESA", "outra distribuidora: busca de novo")
        # sem resposta, um dia depois, vale o de antes; de outra distribuidora, não
        self.when[0], self.fake.outside = NOW + timedelta(days=2), True
        self.assertEqual(self.a.price_values("LIGHT SESA"), {**P, "sigla": "LIGHT SESA"})
        self.assertTrue(self.reg)
        with self.assertRaises(A.Err):
            self.a.price_values("CELESC")
        self.fake.outside, self.fake.price_values = False, PRICES[:2]
        with self.assertRaises(A.NoPrice):
            self.a.price_values("CELESC")

    def test_o_arquivo_de_hoje_vem_da_ficha_e_fica_uma_semana(self):
        self.a.price_values("CELESC")
        self.a.item_list()
        self.assertEqual((self.fake.profiles, self.a.read()["arquivos"][A.RATES]["id"]), (1, "tarifas"))
        self.a.flag()
        self.assertEqual(self.a.read()["arquivos"][A.FLAGS]["id"], "acionamento", "do conjunto das bandeiras, o que diz a de cada mês")
        # a ANEEL pôs outro no lugar: a pergunta volta à ficha na hora, sem esperar a semana
        self.fake.files[A.RATES] = {"novo": NAMES[A.RATES]}
        self.assertEqual(self.a.price_values("LIGHT SESA")["comum"], 0.75)
        self.assertEqual(self.a.read()["arquivos"][A.RATES]["id"], "novo")
        # uma semana depois, sem resposta da ficha, vale o de antes
        self.when[0] += timedelta(days=8)
        profiles, ask = self.fake.profiles, self.fake

        def without_card(dataset, action, **k):
            if action == "package_show":
                raise A.Err("fora do ar")
            return ask(dataset, action, **k)
        self.a.ask_for = without_card
        self.assertEqual((self.a.price_values("CELESC")["comum"], self.fake.profiles), (0.75, profiles))

    def test_a_coluna_com_outro_nome_serve_e_a_que_falta_nao(self):
        names = {"SigAgente": "NomDistribuidora", "DscModalidadeTarifaria": "Modalidade Tarifária", "VlrTE": "Valor TE", "DatFimVigencia": "DatFimDaVigência"}
        self.fake.files[A.RATES] = {"tarifas": [names.get(x, x) for x in NAMES[A.RATES]]}
        self.fake.price_values = [{names.get(x, x): v for x, v in row.items()} for row in PRICES]
        columns = self.a._file(A.RATES)["colunas"]
        self.assertEqual([columns[x] for x in ("company", "plan", "energy", "end")], ["NomDistribuidora", "Modalidade Tarifária", "Valor TE", "DatFimDaVigência"])
        self.fake.files[A.RATES] = {"tarifas": [x for x in NAMES[A.RATES] if x != "VlrTUSD"]}
        with self.assertRaisesRegex(A.Err, "não têm mais as colunas"):
            self.a._file(A.RATES, again=True)

    def test_a_distribuidora_que_mudou_de_nome_e_achada_pelo_cnpj(self):
        self.a.price_values("CELESC")
        self.when[0] += timedelta(days=2)
        ask = self.fake

        def renamed(dataset, action, **k):
            if "SigAgente" in k.get("filters", {}):
                return {"records": []}
            return ask(dataset, action, **k)
        self.fake.price_values = [{**row, "SigAgente": "CELESC NOVA"} for row in PRICES]
        self.a.ask_for = renamed
        self.assertEqual(self.a.price_values("CELESC"), {**P, "sigla": "CELESC NOVA"})
        with self.assertRaises(A.NoPrice):
            self.a.price_values("LIGHT SESA")

    def test_a_bandeira_so_tenta_a_cada_tres_horas(self):
        self.assertIsNone(self.a.flag(fetch=False))
        self.fake.flags = BAND[1:]
        self.assertIsNone(self.a.flag())
        self.fake.flags = BAND
        self.assertIsNone(self.a.flag(), "ainda não passaram 3 horas")
        self.when[0] += timedelta(hours=4)
        self.assertEqual(self.a.flag()["nome"], "vermelha, patamar 1")
        n = len(self.fake.requests)
        self.assertEqual(self.a.flag(fetch=False)["valor"], 0.04463)
        self.assertEqual(len(self.fake.requests), n)
        self.when[0], self.fake.outside = datetime(2026, 12, 1, 8), True
        self.assertIsNone(self.a.flag(), "virou o mês: a de novembro não vale")

    def test_arquivo_ruim_ou_sem_lugar_para_gravar(self):
        with open(self.a.file, "w", encoding="utf-8") as f:
            f.write("[1]")
        self.assertEqual(self.a.read(), {})
        a = A.Aneel(os.path.join(self.folder, "nao", "existe.json"), lambda *x: self.reg.append(x), self.fake, lambda: NOW)
        self.assertEqual(len(a.item_list()), 3)
        self.assertIn("não consegui guardar", str(self.reg))

    def test_a_pergunta_aos_dados_abertos(self):
        class R:
            def __init__(self, t):
                self.t = t

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def read(self, n):
                return self.t
        with mock.patch.object(A.urllib.request, "urlopen", return_value=R(json.dumps({"result": {"records": [{"a": 1}, 2]}}).encode())) as u:
            self.assertEqual(A.ask_for(A.RATES, "datastore_search", resource_id="rid", filters={"SigAgente": "CELESC"}, limit=3), {"records": [{"a": 1}, 2]})
        self.assertIn("/api/3/action/datastore_search?resource_id=rid&filters=%7B%22SigAgente%22", u.call_args[0][0].full_url)
        for bad in (b"<html>", b'{"result": null}'):
            with mock.patch.object(A.urllib.request, "urlopen", return_value=R(bad)), self.assertRaises(A.Err):
                A.ask_for(A.RATES, "package_show")
        for error, kind in ((OSError("sem rede"), A.Err), (A.urllib.error.HTTPError("u", 404, "", {}, None), A.Refused), (A.urllib.error.HTTPError("u", 500, "", {}, None), A.Err)):
            with mock.patch.object(A.urllib.request, "urlopen", side_effect=error), self.assertRaises(A.Err) as e:
                A.ask_for(A.RATES, "package_show")
            self.assertIs(type(e.exception), kind)
        with mock.patch.object(A, "TEST_SITE", None), mock.patch.object(A.urllib.request, "urlopen", return_value=R(b'{"result": {}}')) as u:
            A.ask_for(A.FLAGS, "package_show", id="bandeiras-tarifarias")
        self.assertEqual(u.call_args[0][0].full_url, "https://dadosabertos.aneel.gov.br/api/3/action/package_show?id=bandeiras-tarifarias")


class Server(unittest.TestCase):
    def setUp(self):
        def clear():
            for x in (S.ENERGY_FILE, S.ANEEL.file):
                if os.path.exists(x):
                    os.remove(x)
        clear()
        self.addCleanup(clear)
        before = S.load()
        self.addCleanup(lambda: S.save(before, version=False))
        S.save(dados_base(), version=False)
        self.fake, self.rows, self.when = Fake(), consumption(lambda t: 10 if t.hour == 3 else 0), [NOW.astimezone()]
        for target, name, val in ((S.ANEEL, "ask_for", self.fake), (S.ANEEL, "now", lambda: self.when[0].replace(tzinfo=None)), (E, "local_now", lambda: self.when[0]), (S, "now_iso", lambda: self.when[0].replace(tzinfo=None).isoformat()),
                                (S, "energy_hours", lambda sensor, now: self.read_meter()), (S, "energy_meters", lambda: []), (S, "energy_kwh", lambda sensor, now: 120)):
            p = mock.patch.object(target, name, val)
            p.start()
            self.addCleanup(p.stop)

    def read_meter(self):
        if isinstance(self.rows, Exception):
            raise self.rows
        return self.rows

    def enable(self, **more):
        return S.change_energy({"hora": True, "sensor": "sensor.casa", "preco": "1,00", **more})["hora"]

    def test_liga_escolhe_e_compara(self):
        self.assertEqual(S.energy_state()["hora"], {"ligado": False, "de": "", "nome": "", "ini": 0, "lista": [], "da_lista": 0, "dura": 180, "propria": False, "lida": TABLE["updated"], "fonte": TABLE["source"], "mudou": "", "conta": None, "erro": ""})
        h = self.enable()
        self.assertEqual([x["nome"] for x in h["lista"]], ["Celesc", "EDP São Paulo", "Light"])
        self.assertIsNone(h["conta"])
        h = S.change_energy({"hora_de": "CELESC"})["hora"]
        self.assertEqual((h["nome"], h["ini"], h["erro"]), ("Celesc", 1110, ""), "a hora vem com a distribuidora")
        self.assertEqual((h["conta"]["meses"], h["conta"]["hoje"], h["conta"]["vale"]), (3, 920, "sim"))
        self.assertEqual(S.energy_state()["bandeira"]["nome"], "vermelha, patamar 1")
        self.assertFalse(S.change_energy({"extra": "10"})["ligado"], "a comparação não liga o fixo pelo consumo")
        # outra hora, outra conta; fora da lista e fora do dia, não
        S.change_energy({"hora_ini": "1080"})
        self.assertEqual(S._energy_read()["hora"]["pedido"][3], 1080)
        for body in ({"hora_de": "NAO EXISTE"}, {"hora_ini": "60"}, {"hora_ini": "x"}):
            with self.assertRaises(ValueError):
                S.change_energy(body)
        self.assertTrue(S.energy_state()["hora"]["propria"])
        h = S.change_energy({"hora_ini": ""})["hora"]
        self.assertEqual((h["ini"], h["propria"], S._energy_read()["hora"]["pedido"][3]), (1110, False, 1110), "vazia, a da lista")
        # quem não está na lista das horas: a pessoa diz
        h = S.change_energy({"hora_de": "EDP SP"})["hora"]
        self.assertEqual((h["ini"], h["conta"]), (0, h["conta"]))
        with self.assertRaises(ValueError):
            S.change_energy({"hora_ini": ""})
        self.assertEqual(S.change_energy({"hora_ini": "1050"})["hora"]["ini"], 1050)
        h = S.change_energy({"hora": False})["hora"]
        self.assertEqual((h["ligado"], h["conta"], h["lista"], h["de"]), (False, None, [], "EDP SP"), "desligado: nada na tela, e a escolha fica")

    def test_a_lista_nova_vale_e_a_hora_da_pessoa_ganha(self):
        self.addCleanup(PH.use_table, TABLE["data"])
        self.enable()
        S.change_energy({"hora_de": "CELESC"})
        new = copy.deepcopy(TABLE["data"])
        new["distribuidoras"]["CELESC"].update(cara="17:30")
        PH.use_table(new)
        self.assertEqual(S.energy_state()["hora"]["ini"], 1050, "sem mexer em nada")
        self.assertTrue(S.energy_live_hour(NOW + timedelta(hours=4)), "e a conta se refaz")
        PH.use_table(TABLE["data"])
        S.change_energy({"hora_ini": "1080"})
        PH.use_table(new)
        self.assertEqual((S.energy_state()["hora"]["ini"], S.energy_state()["hora"]["da_lista"]), (1080, 1050))
        # as escolhas de antes não diziam de quem era a hora: a igual à da lista segue a lista, a diferente é da pessoa
        for kept, own in ((1050, False), (1140, True), (0, False)):
            c = S._energy_read()
            c["hora"].pop("propria", None)
            c["hora"]["ini"] = kept
            S._energy_write(c)
            with self.subTest(kept):
                self.assertEqual(S.energy_state()["hora"]["propria"], own)

    def test_a_tarifa_que_mudou_avisa_ate_a_pessoa_conferir(self):
        self.assertIsNone(S.tariff_notice())
        self.enable()
        S.change_energy({"hora_de": "CELESC"})
        self.assertEqual((S.tariff_notice(), S.tariff_is_due()), (None, False), "a primeira tarifa não é novidade")
        self.when[0] = (NOW + timedelta(days=8)).astimezone()
        self.assertTrue(S.tariff_is_due(), "uma vez por semana")
        today = self.when[0].date().isoformat()
        self.fake.price_values = [{**row, "DatInicioVigencia": today} for row in PRICES[:5]]
        S.check_tariff()
        self.assertFalse(S.tariff_is_due())
        self.assertEqual((S.tariff_notice(), S.energy_state()["hora"]["mudou"]), ({"nome": "Celesc", "desde": today}, today))
        S.change_energy({"hora": False})
        self.assertIsNone(S.tariff_notice(), "desligada, nada")
        S.change_energy({"hora": True})
        self.assertIsNone(S.change_energy({"hora_conferida": True}) and S.tariff_notice())
        self.fake.outside = True
        self.when[0] = (NOW + timedelta(days=20)).astimezone()
        S.check_tariff()
        self.assertEqual((S.tariff_notice(), S.tariff_is_due()), (None, False), "sem a ANEEL, tenta de novo em 3 horas")

    def test_a_escolha_segue_a_distribuidora_que_mudou_de_nome(self):
        self.enable()
        S.change_energy({"hora_de": "CELESC"})
        self.when[0] = (NOW + timedelta(days=8)).astimezone()
        with mock.patch.object(S.ANEEL, "price_values", return_value={**P, "sigla": "CELESC NOVA"}):
            S.check_tariff()
        h = S.energy_state()["hora"]
        self.assertEqual((h["de"], h["nome"], h["ini"], h["propria"]), ("CELESC NOVA", "CELESC NOVA", 1110, True), "a hora que já valia continua, e o nome novo aparece como veio")
        self.assertIn("CELESC NOVA", [x["id"] for x in h["lista"]])

    def test_sem_a_aneel_nao_liga(self):
        self.fake.outside = True
        with self.assertRaisesRegex(ValueError, "A ANEEL não respondeu agora"):
            self.enable()
        self.assertFalse(S.energy_state()["hora"]["ligado"])

    def test_cada_erro_diz_o_que_houve(self):
        self.enable()
        self.rows = []
        self.assertEqual(S.change_energy({"hora_de": "CELESC"})["hora"]["erro"], "O medidor não tem nenhum mês inteiro guardado por hora.")
        self.rows = OSError("sem o Home Assistant")
        self.assertIn("Não consegui ler o medidor", S.change_energy({"atualizar": True})["hora"]["erro"])
        self.fake.price_values = []
        self.assertIn("não tem o preço de hoje", S.change_energy({"hora_de": "LIGHT SESA"})["hora"]["erro"])
        self.fake.outside = True
        self.assertIn("tenta de novo sozinho", S.change_energy({"hora_de": "EDP SP", "hora_ini": 1080})["hora"]["erro"])

    def test_sozinho_quando_o_mes_vira(self):
        self.enable(hora_de="")
        self.assertFalse(S.energy_live_hour(), "sem a distribuidora")
        S.change_energy({"hora_de": "CELESC"})
        self.assertFalse(S.energy_live_hour(NOW))
        ten = datetime(2026, 12, 2, 9, 0)
        self.assertTrue(S.energy_live_hour(ten))
        # sem o medidor na virada, a conta de antes fica e a tentativa espera 3 horas
        self.when[0], self.fake.outside, self.rows = ten.astimezone(), True, OSError("reiniciando")
        S.energy_by_hour()
        h = S.energy_state()["hora"]
        self.assertTrue(h["conta"])
        self.assertIn("Não consegui ler o medidor", h["erro"])
        self.assertFalse(S.energy_live_hour(ten + timedelta(hours=2)))
        self.assertTrue(S.energy_live_hour(ten + timedelta(hours=4)))
        # a ANEEL fora do ar não atrapalha: vale o preço guardado
        self.rows = consumption(lambda t: 1, ("2026-11",))
        S.energy_by_hour()
        self.assertEqual((S.energy_state()["hora"]["conta"]["meses"], S.energy_state()["hora"]["erro"]), (1, ""))

    def test_a_escolha_mudou_enquanto_lia(self):
        self.enable()

        def change(sensor, now):
            c = S._energy_read()
            c["hora"]["ligado"] = False
            S._energy_write(c)
            return self.rows
        with mock.patch.object(S, "energy_hours", change):
            h = S.change_energy({"hora_de": "CELESC"})["hora"]
        self.assertEqual((h["ligado"], S._energy_read()["hora"].get("conta")), (False, None))

    def test_a_ferramenta_diz_se_compensa(self):
        self.enable(hora_de="")
        S.change_energy({"hora_de": "CELESC"})
        t = S.use_tool({"nome": "conta_de_luz", "argumentos": {}})["texto"].replace("\xa0", " ")
        self.assertIn("A conta de luz pelo consumo está desligada", t)
        self.assertRegex(t, r"Luz por horário \(tarifa branca\) na Celesc: compensa\. Sairia por R\$ 7\d\d,\d\d nos últimos 3 meses, contra R\$ 920,00 na tarifa de hoje")
        self.assertIn("das 18h30 às 21h30 nos dias úteis, fica com 0% do consumo", t)
        base = {"ligado": True, "fixo": "x", "preco": 1, "extra": 0, "erro": "", "ultimo": {"dia": 1, "dias": 30, "kwh": 1, "atual": 1, "kwh_projetado": 30, "projetado": 30}}
        c = {"meses": 1, "hoje": 100, "hora": 120, "cara": 40}
        t = energy.electricity_bill_text({**base, "bandeira": {"nome": "verde", "valor": 0}, "hora": {"nome": "Light", "ini": 1050, "conta": c}}, {}).replace("\xa0", " ")
        self.assertIn("Bandeira deste mês: verde, sem custo a mais.", t)
        self.assertIn("não compensa. Sairia por R$ 120,00 no último mês inteiro, contra R$ 100,00 na tarifa de hoje: R$ 20,00 a mais.", t)
        t = energy.electricity_bill_text({**base, "bandeira": {"nome": "amarela", "valor": 0.01885}, "hora": {"nome": "Light", "ini": 1050, "conta": {**c, "hora": 99}}}, {}).replace("\xa0", " ")
        self.assertIn("amarela, R$ 1,89 a mais a cada 100 kWh.", t)
        self.assertIn("dá quase na mesma", t)


class Meter(unittest.TestCase):
    def test_as_horas_pelas_estatisticas(self):
        ms = datetime(2026, 10, 1, 18).timestamp() * 1000
        ws = FakeWS(lambda c: [{"id": c["id"], "type": "result", "success": True, "result": {"sensor.e": [{"start": ms, "change": 4.5}]}}])
        self.addCleanup(ws.close)
        with mock.patch.object(S, "HA_WS", ws.url), mock.patch.object(S, "TOKEN", "token-teste"):
            self.assertEqual(S.energy_hours("sensor.e", NOW.astimezone()), [(datetime(2026, 10, 1, 18), 4.5)])
        with mock.patch.object(S, "ENERGY_MOCK", json.dumps({"horas": [{"start": ms, "change": 1}]})):
            self.assertEqual(len(S.energy_hours("sensor.e", NOW.astimezone())), 1)


if __name__ == "__main__":
    unittest.main()
