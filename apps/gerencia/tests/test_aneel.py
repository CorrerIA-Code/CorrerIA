"""A luz por horário (a tarifa branca) compensa? Os preços e a bandeira da ANEEL (aneel.py), a conta por hora, a escolha no energia.json e a
ferramenta conta_de_luz. Nenhum teste sai para a internet: as respostas são inventadas."""
import copy
import json
import os
import tempfile
import unittest
from datetime import date, datetime, timedelta
import unittest.mock as mock

from tests.base import importar_servidor
from tests.fakes import WSFalso
S = importar_servidor()
from tests.test_integration import dados as dados_base  # noqa: E402
from data import tables  # noqa: E402
from services import aneel as A  # noqa: E402
from services import peak_hours as PH  # noqa: E402
from integrations import energy_meter as E  # noqa: E402
from assistant import energy  # noqa: E402

AGORA = datetime(2026, 11, 16, 12, 0)
HOJE = AGORA.date()
TABLE = tables.TABLES.table(tables.PEAK_HOURS)


def linha(modalidade, posto, fio, energia, ini="2026-08-22", fim="2027-08-21", quem="CELESC", **mais):
    return {"SigAgente": quem, "NumCNPJDistribuidora": "11222333000181", "DscSubGrupo": "B1", "DscClasse": "Residencial", "DscSubClasse": "Residencial", "DscBaseTarifaria": "Tarifa de Aplicação",
            "DscDetalhe": "Não se aplica", "DatInicioVigencia": ini, "DatFimVigencia": fim, "DscModalidadeTarifaria": modalidade, "NomPostoTarifario": posto, "VlrTUSD": fio, "VlrTE": energia, **mais}


def lidas(dataset, linhas):
    """As linhas como o módulo as recebe, com os nomes de dentro."""
    nomes = A.find_columns(NOMES[dataset], A.COLUMNS[dataset])
    return [{x: y.get(nome) for x, nome in nomes.items()} for y in linhas]


PRECOS = [linha("Convencional", "Não se aplica", "400,00", "350,00"), linha("Convencional pré-pagamento", "Não se aplica", "1,00", "1,00"),
          linha("Branca", "Ponta", "1.000,00", "500,00"), linha("Branca", "Intermediário", "600,00", "300,00"), linha("Branca", "Fora ponta", "300,00", "300,00"),
          linha("Branca", "Ponta", "1,00", "1,00", "2025-08-22", "2026-08-21"), linha("Branca", "Outro", "9,00", "9,00"),
          linha("Convencional", "Não se aplica", "7,00", "7,00", DscSubClasse="Baixa Renda"), linha("Convencional", "Não se aplica", "8,00", "8,00", DscBaseTarifaria="Base Econômica")]
P = {"comum": 0.75, "cara": 1.5, "meio": 0.9, "barata": 0.6, "desde": "2026-08-22", "cnpj": "11222333000181", "sigla": "CELESC"}
BAND = [{"DatCompetencia": "2026-11-01", "NomBandeiraAcionada": "Vermelha P1", "VlrAdicionalBandeira": "44,63"}, {"DatCompetencia": "2026-10-01"}]


def consumo(por_hora, meses=("2026-08", "2026-09", "2026-10"), dias=31):
    """[(hora, kWh)]: por_hora(t) de cada hora dos meses."""
    out = []
    for m in meses:
        t = datetime.fromisoformat(m + "-01")
        while f"{t:%Y-%m}" == m and t.day <= dias:
            out.append((t, por_hora(t)))
            t += timedelta(hours=1)
    return out


NOMES = {A.RATES: ["_id", "DatGeracaoConjuntoDados", "SigAgenteAcessante", *PRECOS[0]], A.FLAGS: ["_id", "DatCompetencia", "NomBandeiraAcionada", "VlrAdicionalBandeira"]}
OUTRAS = ["DatVigencia", "NomBandeiraAcionada", "VlrAdicionalBandeiraRSMWh"]  # a lista dos adicionais, no mesmo conjunto


class Falsa:
    """A ANEEL de mentira: a ficha de cada conjunto e as linhas do arquivo de hoje. Conta os pedidos e pode ficar fora do ar."""

    def __init__(self):
        self.fora, self.pedidos, self.fichas, self.precos, self.bandeiras = False, [], 0, PRECOS, BAND
        self.arquivos = {A.RATES: {"tarifas": NOMES[A.RATES]}, A.FLAGS: {"adicional": OUTRAS, "acionamento": NOMES[A.FLAGS]}}

    def __call__(self, dataset, action, **k):
        if self.fora:
            self.pedidos.append(k)
            raise A.Erro("fora do ar")
        if action == "package_show":
            self.fichas += 1
            pdf = {"id": "manual", "format": "PDF", "datastore_active": False}
            return {"resources": [pdf, *({"id": x, "format": "CSV", "datastore_active": True, "last_modified": "2026-11-16"} for x in self.arquivos[dataset])]}
        if k["resource_id"] not in self.arquivos[dataset]:
            raise A.Refused("a ANEEL respondeu 404")
        if k["limit"] == 0:
            return {"fields": [{"id": x, "type": "text"} for x in self.arquivos[dataset][k["resource_id"]]], "records": []}
        self.pedidos.append(k)
        if dataset == A.FLAGS:
            return {"records": self.bandeiras}
        if "DscModalidadeTarifaria" in k["filters"]:
            return {"records": [{"SigAgente": x, "DatFimVigencia": "2027-08-21"} for x in ("LIGHT SESA", "CELESC", "Não Informado", "EDP SP")] + [{"SigAgente": "ANTIGA", "DatFimVigencia": "2026-01-01"}]}
        return {"records": [{**x, "SigAgente": k["filters"].get("SigAgente", x["SigAgente"])} for x in self.precos]}


class Conta(unittest.TestCase):
    def test_os_precos_de_hoje(self):
        self.assertEqual(A.precos(lidas(A.RATES, PRECOS), HOJE), P)
        self.assertIsNone(A.precos(lidas(A.RATES, PRECOS[:3]), HOJE), "falta um dos três")
        self.assertIsNone(A.precos(lidas(A.RATES, PRECOS), date(2028, 1, 1)), "nenhum vale nesse dia")
        self.assertEqual((A._num("1.049,04"), A._num(",00"), A._num("x")), (1049.04, 0.0, None))

    def test_a_bandeira_do_mes(self):
        self.assertEqual(A.bandeira(lidas(A.FLAGS, BAND), HOJE), {"mes": "2026-11", "nome": "vermelha, patamar 1", "valor": 0.04463})
        self.assertIsNone(A.bandeira(lidas(A.FLAGS, BAND), date(2026, 12, 1)), "a de dezembro ainda não saiu")
        self.assertIsNone(A.bandeira(lidas(A.FLAGS, BAND), date(2026, 10, 1)), "sem o valor")

    def test_em_qual_preco_cai_cada_hora(self):
        q = lambda h, d=16, **k: A.partes(datetime(2026, 11, d, h), k.get("ini", 1080), k.get("antes", 60), k.get("depois", 60))  # noqa: E731
        self.assertEqual([next(k for k, v in q(h).items() if v == 1) for h in (16, 17, 18, 20, 21, 22)], ["barata", "meio", "cara", "cara", "meio", "barata"])
        self.assertEqual(q(18, ini=1110), {"cara": 0.5, "meio": 0.5, "barata": 0.0}, "das 18h30: meia hora de cada")
        self.assertEqual(q(21, depois=0)["barata"], 1)
        self.assertEqual(q(19, 15)["barata"], 1, "domingo")
        self.assertEqual(q(19, 2)["barata"], 1, "Finados, uma segunda-feira")

    def test_compara_os_ultimos_meses(self):
        # tudo de madrugada: paga só o mais barato; a proporção dos preços oficiais vale para o preço com impostos da casa
        c = A.comparar(consumo(lambda t: 10 if t.hour == 3 else 0), 1.0, P, 0, (60, 1080, 60), HOJE)
        self.assertEqual((c["meses"], c["kwh"], c["hoje"], c["hora"], c["cara"]), (3, 920, 920, 736, 0))
        self.assertEqual(A.veredito(c), "sim")
        c = A.comparar(consumo(lambda t: 1 if 18 <= t.hour < 21 else 0), 1.0, P, 0, (60, 1080, 60), HOJE)
        self.assertEqual(A.veredito(c), "nao")
        self.assertTrue(60 < c["cara"] < 75, "os fins de semana e feriados ficam fora")
        self.assertEqual(A.veredito({"hoje": 100, "hora": 101.9}), "igual")
        # a bandeira entra igual em todos os horários: a diferença entre eles encolhe
        madruga = consumo(lambda t: 10 if t.hour == 3 else 0)
        self.assertGreater(A.comparar(madruga, 1.0, P, 0.0787, (60, 1080, 60), HOJE)["hora"], 736)

    def test_so_o_mes_inteiro_conta(self):
        self.assertIsNone(A.comparar([], 1.0, P, 0, (60, 1080, 60), HOJE))
        self.assertIsNone(A.comparar(consumo(lambda t: 1, dias=24), 1.0, P, 0, (60, 1080, 60), HOJE))
        self.assertIsNone(A.comparar(consumo(lambda t: 0), 1.0, P, 0, (60, 1080, 60), HOJE), "o medidor parado")
        self.assertEqual(A.comparar(consumo(lambda t: 1, ("2026-10", "2026-11")), 1.0, P, 0, (60, 1080, 60), HOJE)["meses"], 1, "o mês de hoje fica fora")

    def test_o_pedido_ao_home_assistant_e_as_horas(self):
        a = datetime(2026, 1, 16, 12, 0).astimezone()
        p = A.pedido("sensor.x", a)
        self.assertEqual((p["start_time"][:19], p["end_time"][:19], p["period"], p["units"]), ("2025-10-01T00:00:00", "2026-01-01T00:00:00", "hour", {"energy": "kWh"}))
        ms = datetime(2026, 10, 1, 18).timestamp() * 1000
        self.assertEqual(A.horas({"s": [{"start": ms, "change": 2}, {"start": ms, "change": None}, {"start": ms, "change": -1}, {"change": 1}, 3]}, "s"), [(datetime(2026, 10, 1, 18), 2.0)])
        self.assertEqual((A.horas(None, "s"), A.horas({}, "s")), ([], []))

    def test_as_horas_das_distribuidoras(self):
        self.assertEqual((PH.hours("CELESC"), PH.hours("LIGHT SESA"), PH.hours("COELBA")), ((60, 1110, 60), (0, 1050, 120), (120, 1080, 0)))
        self.assertEqual((PH.hours("EDP SP"), PH.hours("NAO EXISTE")), ((60, 0, 60), (60, 0, 60)), "quem não está na lista: a pessoa diz")
        self.assertEqual((PH.name("ELETROPAULO"), PH.name("Ceraçá"), PH.name(None)), ("Enel São Paulo", "Ceraçá", ""))

    def test_a_tabela_que_nao_confere_nao_entra(self):
        with open(os.path.join(os.path.dirname(S.WWW), "tables", "peak-hours.json"), encoding="utf-8") as f:
            data = json.load(f)["data"]
        PH.check_table(data)
        for change in ({"cara": "18:15"}, {"cara": "14:30"}, {"cara": "21:30"}, {"cara": 1080}, {"antes": -1}, {"antes": True}, {"depois": 200}, {"depois": None}, {"nome": 5}, {"nome": "x" * 90}):
            wrong = copy.deepcopy(data)
            wrong["distribuidoras"]["CELESC"].update(change)
            with self.subTest(change), self.assertRaises(ValueError):
                PH.check_table(wrong)
        for wrong in (None, {}, {"distribuidoras": []}, {"distribuidoras": {"CELESC": {}}}, {"distribuidoras": {**data["distribuidoras"], "CELESC": []}}):
            with self.assertRaises(ValueError):
                PH.check_table(wrong)
        self.assertEqual((A.relogio(1080), A.relogio(1110), A.relogio(1440)), ("18h", "18h30", "0h"))


class Guardado(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.quando, self.falsa, self.reg = [AGORA], Falsa(), []
        self.a = A.Aneel(os.path.join(self.pasta, "a.json"), lambda *x: self.reg.append(x), self.falsa, lambda: self.quando[0])

    def test_a_lista_e_os_precos_ficam_guardados(self):
        self.assertEqual(self.a.lista(), ["CELESC", "EDP SP", "LIGHT SESA"], "pelo nome, sem a que venceu nem a sem nome")
        self.a.lista()
        self.assertEqual(len(self.falsa.pedidos), 1)
        self.assertEqual(self.a.precos("CELESC"), P)
        self.a.precos("CELESC")
        self.assertEqual(len(self.falsa.pedidos), 2)
        self.a.precos("LIGHT SESA")
        self.assertEqual(self.falsa.pedidos[-1]["filters"]["SigAgente"], "LIGHT SESA", "outra distribuidora: busca de novo")
        # sem resposta, um dia depois, vale o de antes; de outra distribuidora, não
        self.quando[0], self.falsa.fora = AGORA + timedelta(days=2), True
        self.assertEqual(self.a.precos("LIGHT SESA"), {**P, "sigla": "LIGHT SESA"})
        self.assertTrue(self.reg)
        with self.assertRaises(A.Erro):
            self.a.precos("CELESC")
        self.falsa.fora, self.falsa.precos = False, PRECOS[:2]
        with self.assertRaises(A.SemPreco):
            self.a.precos("CELESC")

    def test_o_arquivo_de_hoje_vem_da_ficha_e_fica_uma_semana(self):
        self.a.precos("CELESC")
        self.a.lista()
        self.assertEqual((self.falsa.fichas, self.a.ler()["arquivos"][A.RATES]["id"]), (1, "tarifas"))
        self.a.bandeira()
        self.assertEqual(self.a.ler()["arquivos"][A.FLAGS]["id"], "acionamento", "do conjunto das bandeiras, o que diz a de cada mês")
        # a ANEEL pôs outro no lugar: a pergunta volta à ficha na hora, sem esperar a semana
        self.falsa.arquivos[A.RATES] = {"novo": NOMES[A.RATES]}
        self.assertEqual(self.a.precos("LIGHT SESA")["comum"], 0.75)
        self.assertEqual(self.a.ler()["arquivos"][A.RATES]["id"], "novo")
        # uma semana depois, sem resposta da ficha, vale o de antes
        self.quando[0] += timedelta(days=8)
        fichas, ask = self.falsa.fichas, self.falsa

        def without_card(dataset, action, **k):
            if action == "package_show":
                raise A.Erro("fora do ar")
            return ask(dataset, action, **k)
        self.a.pedir = without_card
        self.assertEqual((self.a.precos("CELESC")["comum"], self.falsa.fichas), (0.75, fichas))

    def test_a_coluna_com_outro_nome_serve_e_a_que_falta_nao(self):
        names = {"SigAgente": "NomDistribuidora", "DscModalidadeTarifaria": "Modalidade Tarifária", "VlrTE": "Valor TE", "DatFimVigencia": "DatFimDaVigência"}
        self.falsa.arquivos[A.RATES] = {"tarifas": [names.get(x, x) for x in NOMES[A.RATES]]}
        self.falsa.precos = [{names.get(x, x): v for x, v in row.items()} for row in PRECOS]
        columns = self.a._file(A.RATES)["colunas"]
        self.assertEqual([columns[x] for x in ("company", "plan", "energy", "end")], ["NomDistribuidora", "Modalidade Tarifária", "Valor TE", "DatFimDaVigência"])
        self.falsa.arquivos[A.RATES] = {"tarifas": [x for x in NOMES[A.RATES] if x != "VlrTUSD"]}
        with self.assertRaisesRegex(A.Erro, "não têm mais as colunas"):
            self.a._file(A.RATES, again=True)

    def test_a_distribuidora_que_mudou_de_nome_e_achada_pelo_cnpj(self):
        self.a.precos("CELESC")
        self.quando[0] += timedelta(days=2)
        ask = self.falsa

        def renamed(dataset, action, **k):
            if "SigAgente" in k.get("filters", {}):
                return {"records": []}
            return ask(dataset, action, **k)
        self.falsa.precos = [{**row, "SigAgente": "CELESC NOVA"} for row in PRECOS]
        self.a.pedir = renamed
        self.assertEqual(self.a.precos("CELESC"), {**P, "sigla": "CELESC NOVA"})
        with self.assertRaises(A.SemPreco):
            self.a.precos("LIGHT SESA")

    def test_a_bandeira_so_tenta_a_cada_tres_horas(self):
        self.assertIsNone(self.a.bandeira(buscar=False))
        self.falsa.bandeiras = BAND[1:]
        self.assertIsNone(self.a.bandeira())
        self.falsa.bandeiras = BAND
        self.assertIsNone(self.a.bandeira(), "ainda não passaram 3 horas")
        self.quando[0] += timedelta(hours=4)
        self.assertEqual(self.a.bandeira()["nome"], "vermelha, patamar 1")
        n = len(self.falsa.pedidos)
        self.assertEqual(self.a.bandeira(buscar=False)["valor"], 0.04463)
        self.assertEqual(len(self.falsa.pedidos), n)
        self.quando[0], self.falsa.fora = datetime(2026, 12, 1, 8), True
        self.assertIsNone(self.a.bandeira(), "virou o mês: a de novembro não vale")

    def test_arquivo_ruim_ou_sem_lugar_para_gravar(self):
        with open(self.a.arq, "w", encoding="utf-8") as f:
            f.write("[1]")
        self.assertEqual(self.a.ler(), {})
        a = A.Aneel(os.path.join(self.pasta, "nao", "existe.json"), lambda *x: self.reg.append(x), self.falsa, lambda: AGORA)
        self.assertEqual(len(a.lista()), 3)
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
            self.assertEqual(A.pedir(A.RATES, "datastore_search", resource_id="rid", filters={"SigAgente": "CELESC"}, limit=3), {"records": [{"a": 1}, 2]})
        self.assertIn("/api/3/action/datastore_search?resource_id=rid&filters=%7B%22SigAgente%22", u.call_args[0][0].full_url)
        for ruim in (b"<html>", b'{"result": null}'):
            with mock.patch.object(A.urllib.request, "urlopen", return_value=R(ruim)), self.assertRaises(A.Erro):
                A.pedir(A.RATES, "package_show")
        for error, kind in ((OSError("sem rede"), A.Erro), (A.urllib.error.HTTPError("u", 404, "", {}, None), A.Refused), (A.urllib.error.HTTPError("u", 500, "", {}, None), A.Erro)):
            with mock.patch.object(A.urllib.request, "urlopen", side_effect=error), self.assertRaises(A.Erro) as e:
                A.pedir(A.RATES, "package_show")
            self.assertIs(type(e.exception), kind)
        with mock.patch.object(A, "TEST_SITE", None), mock.patch.object(A.urllib.request, "urlopen", return_value=R(b'{"result": {}}')) as u:
            A.pedir(A.FLAGS, "package_show", id="bandeiras-tarifarias")
        self.assertEqual(u.call_args[0][0].full_url, "https://dadosabertos.aneel.gov.br/api/3/action/package_show?id=bandeiras-tarifarias")


class Servidor(unittest.TestCase):
    def setUp(self):
        def limpar():
            for x in (S.ENERGIA_ARQ, S.ANEEL.arq):
                if os.path.exists(x):
                    os.remove(x)
        limpar()
        self.addCleanup(limpar)
        antes = S.ler()
        self.addCleanup(lambda: S.salvar(antes, versao=False))
        S.salvar(dados_base(), versao=False)
        self.falsa, self.linhas, self.quando = Falsa(), consumo(lambda t: 10 if t.hour == 3 else 0), [AGORA.astimezone()]
        for alvo, nome, val in ((S.ANEEL, "pedir", self.falsa), (S.ANEEL, "agora", lambda: self.quando[0].replace(tzinfo=None)), (E, "agora_local", lambda: self.quando[0]), (S, "agora_iso", lambda: self.quando[0].replace(tzinfo=None).isoformat()),
                                (S, "energia_horas", lambda sensor, agora: self.ler_medidor()), (S, "energia_medidores", lambda: []), (S, "energia_kwh", lambda sensor, agora: 120)):
            p = mock.patch.object(alvo, nome, val)
            p.start()
            self.addCleanup(p.stop)

    def ler_medidor(self):
        if isinstance(self.linhas, Exception):
            raise self.linhas
        return self.linhas

    def ligar(self, **mais):
        return S.energia_mudar({"hora": True, "sensor": "sensor.casa", "preco": "1,00", **mais})["hora"]

    def test_liga_escolhe_e_compara(self):
        self.assertEqual(S.energia_estado()["hora"], {"ligado": False, "de": "", "nome": "", "ini": 0, "lista": [], "da_lista": 0, "propria": False, "lida": TABLE["updated"], "fonte": TABLE["source"], "mudou": "", "conta": None, "erro": ""})
        h = self.ligar()
        self.assertEqual([x["nome"] for x in h["lista"]], ["Celesc", "EDP São Paulo", "Light"])
        self.assertIsNone(h["conta"])
        h = S.energia_mudar({"hora_de": "CELESC"})["hora"]
        self.assertEqual((h["nome"], h["ini"], h["erro"]), ("Celesc", 1110, ""), "a hora vem com a distribuidora")
        self.assertEqual((h["conta"]["meses"], h["conta"]["hoje"], h["conta"]["vale"]), (3, 920, "sim"))
        self.assertEqual(S.energia_estado()["bandeira"]["nome"], "vermelha, patamar 1")
        self.assertFalse(S.energia_mudar({"extra": "10"})["ligado"], "a comparação não liga o fixo pelo consumo")
        # outra hora, outra conta; fora da lista e fora do dia, não
        S.energia_mudar({"hora_ini": "1080"})
        self.assertEqual(S._energia_ler()["hora"]["pedido"][3], 1080)
        for corpo in ({"hora_de": "NAO EXISTE"}, {"hora_ini": "60"}, {"hora_ini": "x"}):
            with self.assertRaises(ValueError):
                S.energia_mudar(corpo)
        self.assertTrue(S.energia_estado()["hora"]["propria"])
        h = S.energia_mudar({"hora_ini": ""})["hora"]
        self.assertEqual((h["ini"], h["propria"], S._energia_ler()["hora"]["pedido"][3]), (1110, False, 1110), "vazia, a da lista")
        # quem não está na lista das horas: a pessoa diz
        h = S.energia_mudar({"hora_de": "EDP SP"})["hora"]
        self.assertEqual((h["ini"], h["conta"]), (0, h["conta"]))
        with self.assertRaises(ValueError):
            S.energia_mudar({"hora_ini": ""})
        self.assertEqual(S.energia_mudar({"hora_ini": "1050"})["hora"]["ini"], 1050)
        h = S.energia_mudar({"hora": False})["hora"]
        self.assertEqual((h["ligado"], h["conta"], h["lista"], h["de"]), (False, None, [], "EDP SP"), "desligado: nada na tela, e a escolha fica")

    def test_a_lista_nova_vale_e_a_hora_da_pessoa_ganha(self):
        self.addCleanup(PH.use_table, TABLE["data"])
        self.ligar()
        S.energia_mudar({"hora_de": "CELESC"})
        new = copy.deepcopy(TABLE["data"])
        new["distribuidoras"]["CELESC"].update(cara="17:30")
        PH.use_table(new)
        self.assertEqual(S.energia_estado()["hora"]["ini"], 1050, "sem mexer em nada")
        self.assertTrue(S.energia_hora_na_hora(AGORA + timedelta(hours=4)), "e a conta se refaz")
        PH.use_table(TABLE["data"])
        S.energia_mudar({"hora_ini": "1080"})
        PH.use_table(new)
        self.assertEqual((S.energia_estado()["hora"]["ini"], S.energia_estado()["hora"]["da_lista"]), (1080, 1050))
        # as escolhas de antes não diziam de quem era a hora: a igual à da lista segue a lista, a diferente é da pessoa
        for kept, own in ((1050, False), (1140, True), (0, False)):
            c = S._energia_ler()
            c["hora"].pop("propria", None)
            c["hora"]["ini"] = kept
            S._energia_gravar(c)
            with self.subTest(kept):
                self.assertEqual(S.energia_estado()["hora"]["propria"], own)

    def test_a_tarifa_que_mudou_avisa_ate_a_pessoa_conferir(self):
        self.assertIsNone(S.tariff_notice())
        self.ligar()
        S.energia_mudar({"hora_de": "CELESC"})
        self.assertEqual((S.tariff_notice(), S.tariff_is_due()), (None, False), "a primeira tarifa não é novidade")
        self.quando[0] = (AGORA + timedelta(days=8)).astimezone()
        self.assertTrue(S.tariff_is_due(), "uma vez por semana")
        today = self.quando[0].date().isoformat()
        self.falsa.precos = [{**row, "DatInicioVigencia": today} for row in PRECOS[:5]]
        S.check_tariff()
        self.assertFalse(S.tariff_is_due())
        self.assertEqual((S.tariff_notice(), S.energia_estado()["hora"]["mudou"]), ({"nome": "Celesc", "desde": today}, today))
        S.energia_mudar({"hora": False})
        self.assertIsNone(S.tariff_notice(), "desligada, nada")
        S.energia_mudar({"hora": True})
        self.assertIsNone(S.energia_mudar({"hora_conferida": True}) and S.tariff_notice())
        self.falsa.fora = True
        self.quando[0] = (AGORA + timedelta(days=20)).astimezone()
        S.check_tariff()
        self.assertEqual((S.tariff_notice(), S.tariff_is_due()), (None, False), "sem a ANEEL, tenta de novo em 3 horas")

    def test_a_escolha_segue_a_distribuidora_que_mudou_de_nome(self):
        self.ligar()
        S.energia_mudar({"hora_de": "CELESC"})
        self.quando[0] = (AGORA + timedelta(days=8)).astimezone()
        with mock.patch.object(S.ANEEL, "precos", return_value={**P, "sigla": "CELESC NOVA"}):
            S.check_tariff()
        h = S.energia_estado()["hora"]
        self.assertEqual((h["de"], h["nome"], h["ini"], h["propria"]), ("CELESC NOVA", "CELESC NOVA", 1110, True), "a hora que já valia continua, e o nome novo aparece como veio")
        self.assertIn("CELESC NOVA", [x["id"] for x in h["lista"]])

    def test_sem_a_aneel_nao_liga(self):
        self.falsa.fora = True
        with self.assertRaisesRegex(ValueError, "A ANEEL não respondeu agora"):
            self.ligar()
        self.assertFalse(S.energia_estado()["hora"]["ligado"])

    def test_cada_erro_diz_o_que_houve(self):
        self.ligar()
        self.linhas = []
        self.assertEqual(S.energia_mudar({"hora_de": "CELESC"})["hora"]["erro"], "O medidor não tem nenhum mês inteiro guardado por hora.")
        self.linhas = OSError("sem o Home Assistant")
        self.assertIn("Não consegui ler o medidor", S.energia_mudar({"atualizar": True})["hora"]["erro"])
        self.falsa.precos = []
        self.assertIn("não tem o preço de hoje", S.energia_mudar({"hora_de": "LIGHT SESA"})["hora"]["erro"])
        self.falsa.fora = True
        self.assertIn("tenta de novo sozinho", S.energia_mudar({"hora_de": "EDP SP", "hora_ini": 1080})["hora"]["erro"])

    def test_sozinho_quando_o_mes_vira(self):
        self.ligar(hora_de="")
        self.assertFalse(S.energia_hora_na_hora(), "sem a distribuidora")
        S.energia_mudar({"hora_de": "CELESC"})
        self.assertFalse(S.energia_hora_na_hora(AGORA))
        dez = datetime(2026, 12, 2, 9, 0)
        self.assertTrue(S.energia_hora_na_hora(dez))
        # sem o medidor na virada, a conta de antes fica e a tentativa espera 3 horas
        self.quando[0], self.falsa.fora, self.linhas = dez.astimezone(), True, OSError("reiniciando")
        S.energia_por_hora()
        h = S.energia_estado()["hora"]
        self.assertTrue(h["conta"])
        self.assertIn("Não consegui ler o medidor", h["erro"])
        self.assertFalse(S.energia_hora_na_hora(dez + timedelta(hours=2)))
        self.assertTrue(S.energia_hora_na_hora(dez + timedelta(hours=4)))
        # a ANEEL fora do ar não atrapalha: vale o preço guardado
        self.linhas = consumo(lambda t: 1, ("2026-11",))
        S.energia_por_hora()
        self.assertEqual((S.energia_estado()["hora"]["conta"]["meses"], S.energia_estado()["hora"]["erro"]), (1, ""))

    def test_a_escolha_mudou_enquanto_lia(self):
        self.ligar()

        def muda(sensor, agora):
            c = S._energia_ler()
            c["hora"]["ligado"] = False
            S._energia_gravar(c)
            return self.linhas
        with mock.patch.object(S, "energia_horas", muda):
            h = S.energia_mudar({"hora_de": "CELESC"})["hora"]
        self.assertEqual((h["ligado"], S._energia_ler()["hora"].get("conta")), (False, None))

    def test_a_ferramenta_diz_se_compensa(self):
        self.ligar(hora_de="")
        S.energia_mudar({"hora_de": "CELESC"})
        t = S.usar_ferramenta({"nome": "conta_de_luz", "argumentos": {}})["texto"].replace("\xa0", " ")
        self.assertIn("A conta de luz pelo consumo está desligada", t)
        self.assertRegex(t, r"Luz por horário \(tarifa branca\) na Celesc: compensa\. Sairia por R\$ 7\d\d,\d\d nos últimos 3 meses, contra R\$ 920,00 na tarifa de hoje")
        self.assertIn("das 18h30 às 21h30 nos dias úteis, fica com 0% do consumo", t)
        base = {"ligado": True, "fixo": "x", "preco": 1, "extra": 0, "erro": "", "ultimo": {"dia": 1, "dias": 30, "kwh": 1, "atual": 1, "kwh_projetado": 30, "projetado": 30}}
        c = {"meses": 1, "hoje": 100, "hora": 120, "cara": 40}
        t = energy.texto_conta_de_luz({**base, "bandeira": {"nome": "verde", "valor": 0}, "hora": {"nome": "Light", "ini": 1050, "conta": c}}, {}).replace("\xa0", " ")
        self.assertIn("Bandeira deste mês: verde, sem custo a mais.", t)
        self.assertIn("não compensa. Sairia por R$ 120,00 no último mês inteiro, contra R$ 100,00 na tarifa de hoje: R$ 20,00 a mais.", t)
        t = energy.texto_conta_de_luz({**base, "bandeira": {"nome": "amarela", "valor": 0.01885}, "hora": {"nome": "Light", "ini": 1050, "conta": {**c, "hora": 99}}}, {}).replace("\xa0", " ")
        self.assertIn("amarela, R$ 1,89 a mais a cada 100 kWh.", t)
        self.assertIn("dá quase na mesma", t)


class Medidor(unittest.TestCase):
    def test_as_horas_pelas_estatisticas(self):
        ms = datetime(2026, 10, 1, 18).timestamp() * 1000
        ws = WSFalso(lambda c: [{"id": c["id"], "type": "result", "success": True, "result": {"sensor.e": [{"start": ms, "change": 4.5}]}}])
        self.addCleanup(ws.fechar)
        with mock.patch.object(S, "HA_WS", ws.url), mock.patch.object(S, "TOKEN", "token-teste"):
            self.assertEqual(S.energia_horas("sensor.e", AGORA.astimezone()), [(datetime(2026, 10, 1, 18), 4.5)])
        with mock.patch.object(S, "ENERGIA_MOCK", json.dumps({"horas": [{"start": ms, "change": 1}]})):
            self.assertEqual(len(S.energia_horas("sensor.e", AGORA.astimezone())), 1)


if __name__ == "__main__":
    unittest.main()
