"""server.py, as partes sem rede: dados, versões, o que a IA devolve (limpo), exportações e importação."""
import csv
import io
import json
import os
import unittest
import zipfile
from datetime import date, datetime, timedelta
import unittest.mock as mock

from tests.base import home_already_using, empty_out, import_server

S = import_server()
from shared import safe_files  # noqa: E402
from services import calc  # noqa: E402


def example():
    d = S.empty()
    d["bancos"] = [{"id": "b1", "nome": "Banco Azul", "contas": [{"id": "c1", "pessoa": "Ana"}]}]
    d["investimentos"] = [
        {"id": "i1", "nome": "CDB Azul", "banco": "b1", "tipo": "cdb", "valor": 1000, "indexador": "parado", "titular": "meu"},
        {"id": "i2", "nome": "Poupança da Carla", "banco": "b1", "tipo": "poupanca", "valor": 500, "indexador": "parado", "titular": "terceiros", "terceiro": "Carla"},
    ]
    d["lancamentos"] = [{"id": "l1", "tipo": "despesa", "descricao": "Mercado; feira", "valor": 120.5, "data": "2026-11-03", "categoria": "c-mercado", "conta": "c1", "pago": True}]
    return d


class TestData(unittest.TestCase):
    def test_vazio(self):
        d = S.empty()
        self.assertEqual((d["schema"], d["rev"], d["exemplo"], d["investimentos"]), (1, 0, False, []))
        self.assertEqual(d["ajustes"]["sensores"], False)
        self.assertTrue(d["categorias"])
        self.assertIsNot(d["ajustes"], S.DEFAULT_SETTINGS, "uma cópia")

    def test_normalizar(self):
        self.assertEqual(S.normalize("lixo"), S.empty())
        d = S.normalize({"rev": "7", "investimentos": [{"id": "a"}, "lixo", 3], "ajustes": {"tema": "escuro", "sensores": True}, "indices": {"cdi": 10}, "outro": 1})
        self.assertEqual((d["rev"], len(d["investimentos"]), d["ajustes"]["tema"], d["indices"]["cdi"], d["indices"]["selic"]), (7, 1, "escuro", 10, S.DEFAULT_INDICES["selic"]))
        self.assertFalse(d["ajustes"]["sensores"], "sem sensores_v: os sensores antigos ficam desligados até ligar")
        self.assertTrue(S.normalize({"ajustes": {"sensores": True, "sensores_v": 2}})["ajustes"]["sensores"])
        self.assertEqual(S.normalize({"rev": "abc"})["rev"], 0)
        self.assertNotIn("outro", d)
        # O Salário fixo volta, com o nome de sempre
        cats = S.normalize({"categorias": [{"id": "c-salario", "nome": "Ordenado", "tipo": "receita"}, {"id": "c-x", "nome": "Mercado"}]})["categorias"]
        self.assertEqual([(c["id"], c["nome"]) for c in cats], [("c-salario", "Salário"), ("c-x", "Mercado")])
        self.assertIn("c-salario", [c["id"] for c in S.normalize({"categorias": []})["categorias"]])
        # O Limite por mês fica só nas categorias de gasto, com um valor que vale
        cats = S.normalize({"categorias": [{"id": "a", "tipo": "despesa", "limite": 800.004}, {"id": "b", "tipo": "despesa", "limite": "800"}, {"id": "c", "tipo": "receita", "limite": 50},
                                            {"id": "d", "tipo": "despesa", "limite": 0}]})["categorias"]
        self.assertEqual([c.get("limite") for c in cats if len(c["id"]) == 1], [800, None, None, None])

    def test_cor_do_dia_ligada_por_padrao(self):
        self.assertIs(S.empty()["ajustes"]["cor_dia"], True)
        self.assertIs(S.normalize({"ajustes": {"cor": "#8BD45F"}})["ajustes"]["cor_dia"], True, "quem já tinha escolhido uma cor também fica com a do dia")
        self.assertIs(S.normalize({"ajustes": {"cor": "#8BD45F", "cor_dia": False}})["ajustes"]["cor_dia"], False, "desligada continua desligada")
        for garbage in (None, "nao", 0, []):
            with self.subTest(cor_dia=garbage):
                self.assertIs(S.normalize({"ajustes": {"cor_dia": garbage}})["ajustes"]["cor_dia"], True, "só um False desliga")

    def test_o_azul_de_antes_vira_o_da_paleta_da_familia(self):
        self.assertEqual(S.empty()["ajustes"]["cor"], "#62B5FF")
        self.assertEqual(S.normalize({"ajustes": {"cor": "#56aeff", "cor_dia": False}})["ajustes"]["cor"], "#62B5FF")
        self.assertEqual(S.normalize({"ajustes": {"cor": "#8BD45F"}})["ajustes"]["cor"], "#8BD45F", "as outras ficam")

    def test_historico_um_ponto_por_dia(self):
        d = example()
        S.record_history(d, today=date(2026, 11, 1))
        S.record_history(d, today=date(2026, 11, 2))
        d["investimentos"][0]["valor"] = 2000
        S.record_history(d, today=date(2026, 11, 2))
        self.assertEqual([(h["d"], h["total"], h["meu"], h["terceiros"]) for h in d["historico"]], [("2026-11-01", 1500, 1000, 500), ("2026-11-02", 2500, 2000, 500)])
        empty = S.empty()
        S.record_history(empty)
        self.assertEqual(empty["historico"], [], "sem investimentos e sem histórico: nada")

    def test_salvar_ler_e_versoes(self):
        d = example()
        S.last_version = 0
        S.save(d)
        self.assertEqual(S.load()["investimentos"][0]["nome"], "CDB Azul")
        self.assertIsNotNone(S.store_version("teste", force=True))
        self.assertIsNone(S.store_version("teste"), "no máximo uma a cada 10 minutos")
        for k in range(4):
            S.store_version(f"v{k}", force=True)
        self.assertLessEqual(len(os.listdir(S.VERSIONS)), 2 * 3, "guarda só as 3 últimas de cada jeito")
        # a revisão completa de 9/12: as automáticas e as de antes contam à parte
        for f in os.listdir(S.VERSIONS):
            os.remove(os.path.join(S.VERSIONS, f))
        when = iter(datetime(2030, 1, 1, 12, 0, s) for s in range(20))
        with mock.patch.object(S, "datetime", wraps=S.datetime) as dt:
            dt.now.side_effect = lambda *a: next(when)
            for reason in ["antes-de-importar"] * 4 + ["auto"] * 5:
                S.store_version(reason, force=True)
        self.assertEqual(sorted(os.listdir(S.VERSIONS)), [f"gerencia-20300101-1200{s:02d}-{m}.json" for s, m in
                                                         ((1, "antes-de-importar"), (2, "antes-de-importar"), (3, "antes-de-importar"),
                                                          (6, "auto"), (7, "auto"), (8, "auto"))])
        vs = S.list_versions()
        self.assertTrue(vs and all("nome" in v for v in vs))
        # o relógio estava adiantado e foi acertado: as feitas agora são as que a pessoa vai querer de volta
        first = S.store_version("antes-de-importar", force=True)
        second = S.store_version("antes-de-restaurar", force=True)
        self.assertEqual(sorted(f for f in os.listdir(S.VERSIONS) if not f.endswith("-auto.json")), sorted([first, second, "gerencia-20300101-120003-antes-de-importar.json"]))

    def no_versions(self):
        """Nenhuma versão anterior: os dados que não abrem não têm para onde voltar."""
        for f in os.listdir(S.VERSIONS) if os.path.isdir(S.VERSIONS) else []:
            os.remove(os.path.join(S.VERSIONS, f))

    def test_ler_arquivo_ruim(self):
        self.no_versions()
        safe_files.write(S.DATABASE.file, "{quebrado")
        self.assertEqual(S.load(), S.empty())
        empty_out(S.DATA_DIR)
        self.addCleanup(home_already_using, S.DATA_DIR)
        self.assertEqual(S.load(), S.new_home())

    def test_arquivo_que_nao_abre_nao_e_apagado(self):
        """Um erro de leitura (o arquivo cortado, o cartão) dava a casa vazia, e quem gravava depois (a tela, os índices do Banco Central, sem
        versão) apagava tudo. Agora, sem uma versão que abra (com ela, o app volta sozinho), ninguém grava por cima: uma cópia fica ao lado e o
        Importar e o Restaurar, que trazem os dados de outro lugar, continuam valendo."""
        self.addCleanup(home_already_using, S.DATA_DIR)
        self.no_versions()
        bad = lambda: sorted(f for f in os.listdir(S.DATA_DIR) if f.startswith("gerencia.db.ruim-"))  # noqa: E731
        for f in bad():
            os.remove(os.path.join(S.DATA_DIR, f))
        for content in ('{"investimentos": [{"id": "i1", "nome": "CDB Az', "[1, 2]"):
            with self.subTest(conteudo=content):
                safe_files.write(S.DATABASE.file, content)
                with S.LOCK:
                    d = S.load()
                    self.assertEqual(d, S.empty())
                    with self.assertRaisesRegex(S.DataError, "nada foi gravado"):
                        S.save(d, version=False)
                S.load()
                with open(S.DATABASE.file, encoding="utf-8") as f:
                    self.assertEqual(f.read(), content, "o arquivo fica como estava")
                with open(os.path.join(S.DATA_DIR, bad()[-1]), encoding="utf-8") as f:
                    self.assertEqual(f.read(), content, "a cópia ao lado")
                for f in bad():
                    os.remove(os.path.join(S.DATA_DIR, f))
        S.load()
        self.assertEqual(bad(), [], "o mesmo arquivo ruim: uma cópia só")
        r = S.do_import(json.dumps(example()).encode(), "dados.json")
        self.assertEqual(len(r["investimentos"]), 2, "o Importar grava por cima")
        S.save(S.load(), version=False)  # abriu de novo: grava como sempre
        self.assertEqual(len(S.load()["investimentos"]), 2)

    def test_1_192_o_que_ja_foi_pago_nao_muda_com_o_dia_do_fechamento(self):
        """Quem já usava o app abre os dados e nada muda de mês, de valor nem de saldo; mudar o Fecha dia do cartão (pela página nova ou por uma
        aberta antes da atualização) não mexe no que já foi pago."""
        self.addCleanup(home_already_using, S.DATA_DIR)
        d = S.empty()
        d["bancos"] = [{"id": "b", "nome": "Banco Lua", "contas": [{"id": "k", "pessoa": "Ana", "cartao": True, "fechamento": 31, "vencimento": 10}]}]
        purchase = lambda i, day, v, **x: dict({"id": i, "tipo": "despesa", "descricao": "Compra", "valor": v, "data": day, "conta": "k", "cartao": True, "pago": False}, **x)  # noqa: E731
        d["lancamentos"] = [purchase("a", "2026-04-30", 500, pago=True), purchase("b", "2026-05-12", 70, pago=True), purchase("c", "2026-06-30", 30)]
        S.DATABASE.write("dados", d)  # como a 1.191.0 gravava: sem a fatura
        when = lambda x: {l["id"]: calc.cash_date(l, calc.accounts_map(x), x).isoformat() for l in x["lancamentos"]}  # noqa: E731
        read_data = S.load()
        self.assertEqual(when(read_data), {"a": "2026-05-10", "b": "2026-06-10", "c": "2026-08-10"},
                         "o pago fica na fatura em que estava; o que falta pagar, no fim do mês, vai para a certa")
        self.assertEqual([l["valor"] for l in read_data["lancamentos"]], [500, 70, 30])
        stale = json.loads(json.dumps(read_data))
        for l in stale["lancamentos"]:
            l.pop("fatura", None)  # a página aberta antes da atualização não conhece o campo
        for name, x in (("a página nova", json.loads(json.dumps(read_data))), ("a página de antes", stale)):
            with self.subTest(name):
                x["bancos"][0]["contas"][0]["fechamento"] = 5
                with S.LOCK:
                    S.load()
                    S.save(x, version=False)
                y = S.load()
                self.assertEqual(when(y), {"a": "2026-05-10", "b": "2026-06-10", "c": "2026-07-10"})
                self.assertEqual(calc.box(y)["saldo"], -570)

    def test_1_192_pago_antes_de_vencer_guarda_o_dia(self):
        self.addCleanup(home_already_using, S.DATA_DIR)
        today, future = date.today(), date.today() + timedelta(days=9)
        d = S.empty()
        d["lancamentos"] = [{"id": "sal", "tipo": "receita", "descricao": "Salário", "valor": 3000, "data": today.isoformat(), "pago": True},
                            {"id": "bol", "tipo": "despesa", "descricao": "Boleto", "valor": 900, "data": future.isoformat(), "pago": False}]
        S.save(d, version=False)
        d = S.load()
        self.assertEqual(calc.box(d)["saldo"], 3000)
        d["lancamentos"][1]["pago"] = True
        S.save(d, version=False)
        d = S.load()
        self.assertEqual((d["lancamentos"][1]["pago_em"], calc.box(d)["saldo"], calc.box(d, future)["saldo"]), (today.isoformat(), 2100, 2100))
        d["lancamentos"][1]["pago"] = False
        S.save(d, version=False)
        d = S.load()
        self.assertEqual(("pago_em" in d["lancamentos"][1], calc.box(d)["saldo"]), (False, 3000), "voltou para a pagar")

    def test_1_109_casa_nova_comeca_no_basico(self):
        """Numa casa nova, o CronologIA, os Bens da casa e as Dicas de economia começam desligados; uma casa que já usava (sem a chave gravada) fica
        como estava."""
        empty_out(S.DATA_DIR)
        self.addCleanup(home_already_using, S.DATA_DIR)
        aj = S.load()["ajustes"]
        self.assertEqual((aj["integracao"], aj["bens"], aj["dicas"]), (False, False, False))
        self.assertFalse(S.is_integration_enabled(S.load()))
        from_before = S.normalize({"ajustes": {"tema": "auto"}})["ajustes"]
        self.assertEqual((from_before["integracao"], from_before["bens"], from_before["dicas"]), (True, True, True))


class TestAIAnswer(unittest.TestCase):
    def test_extrair_json(self):
        self.assertEqual(S.extract_json('```json\n{"a": 1}\n```'), {"a": 1})
        self.assertEqual(S.extract_json('Claro! Aqui está: {"itens": [1, 2]} Espero ter ajudado.'), {"itens": [1, 2]})
        self.assertEqual(S.extract_json("lista: [1, 2] fim"), [1, 2])
        self.assertEqual(S.extract_json({"x": 1}), {"x": 1})
        with self.assertRaisesRegex(ValueError, "Não consegui entender"):
            S.extract_json("nada aqui")
        with self.assertRaises(ValueError):
            S.extract_json(None)

    def test_investimentos(self):
        d = example()
        r = S.ai_clean({"itens": [
            {"nome": "  CDB Azul 2028  ", "banco": "Azul", "tipo": "CDB", "valor": "R$ 15.412,37", "aplicado": "15.000", "data_valor": "2026-11-01", "indexador": "CDI_PCT", "taxa": "112", "vencimento": "2028-03-13", "liquidez": "Diária", "existente": "i1", "dono": "Carla", "confianca": "alta"},
            {"tipo": "cripto", "valor": -5, "indexador": "nenhum", "data_valor": "31/12/2026", "vencimento": "2026-02-30", "existente": "nao-existe", "dono": "eu", "confianca": "total"},
            "lixo",
        ]}, d)
        self.assertEqual(r[0], {"nome": "CDB Azul 2028", "banco": "Azul", "tipo": "cdb", "valor": 15412.37, "aplicado": 15000.0, "data_valor": "2026-11-01", "aplicado_em": "", "indexador": "cdi_pct", "taxa": 112.0,
                                "vencimento": "2028-03-13", "liquidez": "diaria", "existente": "i1", "aporte": 0.0, "dono": "Carla", "confianca": "alta"})
        self.assertEqual((r[1]["nome"], r[1]["tipo"], r[1]["valor"], r[1]["indexador"], r[1]["data_valor"], r[1]["vencimento"], r[1]["existente"], r[1]["dono"], r[1]["confianca"]),
                         ("Investimento", "outro", 0.0, "cdi_pct", "", "", "", "", "media"))
        self.assertEqual(len(S.ai_clean({"itens": [{}] * 30}, d)), 30, "todos")

    def test_lancamentos(self):
        d = example()
        r = S.ai_clean_cash([
            {"tipo": "Receita", "descricao": "Pix do Beto", "valor": "150,00", "data": "2026-11-02", "categoria": "c-salario", "situacao": "feito"},
            {"tipo": "despesa", "descricao": "", "valor": -89.9, "categoria": "c-salario", "parcela_atual": 2, "parcelas_total": 6, "cartao": 1, "banco": "Azul"},
            {"tipo": "despesa", "valor": 10, "parcela_atual": 7, "parcelas_total": 6},
            {"tipo": "despesa", "valor": 0},
        ], d)
        self.assertEqual(len(r), 3, "valor zero sai")
        self.assertEqual((r[0]["tipo"], r[0]["valor"], r[0]["categoria"], r[0]["situacao"]), ("receita", 150.0, "c-salario", "feito"))
        self.assertEqual((r[1]["descricao"], r[1]["valor"], r[1]["categoria"], r[1]["parcela_atual"], r[1]["parcelas_total"], r[1]["cartao"]), ("Gasto", 89.9, "", 2, 6, True), "categoria de receita numa despesa sai")
        self.assertEqual(r[1]["data"], date.today().isoformat(), "sem data: hoje")
        self.assertEqual((r[2]["parcela_atual"], r[2]["parcelas_total"]), (0, 0), "parcela 7 de 6: ignora")

    def test_automatico_separa_sozinho(self):
        d = example()
        r = S.ai_clean_auto({"lancamentos": [{"tipo": "despesa", "valor": 10}], "investimentos": [{"nome": "Caixinha", "aporte": 300}]}, d)
        self.assertEqual((len(r["lancamentos"]), r["investimentos"][0]["valor"]), (1, 300.0), "novo só com aporte: o aporte é o valor")
        r = S.ai_clean_auto([{"descricao": "Mercado", "valor": 50}, {"nome": "CDB", "indexador": "pre", "valor": 1000}], d)
        self.assertEqual((len(r["lancamentos"]), len(r["investimentos"])), (1, 1), "uma lista só: separa pelo jeito")
        self.assertEqual(S.ai_clean_auto("lixo", d), {"lancamentos": [], "investimentos": []})

    def test_atualizar_saldos_nunca_soma_aporte(self):
        r = S._balances_only({"lancamentos": [1], "investimentos": [{"valor": 0, "aporte": 500}, {"valor": 800, "aporte": 100}]}, True)
        self.assertEqual((r["lancamentos"], [(i["valor"], i["aporte"]) for i in r["investimentos"]]), ([], [(500, 0), (800, 0)]))
        same = {"lancamentos": [1], "investimentos": [{"valor": 0, "aporte": 5}]}
        self.assertEqual(S._balances_only(same, False)["investimentos"][0]["aporte"], 5)

    def test_holerite(self):
        h = S.ai_clean_payslip({"data": "2026-10-31", "creditos": [{"descricao": "Salário", "valor": "5.000,00"}, {"valor": 0}],
                                  "debitos": [{"descricao": "INSS", "valor": -550, "tipo": "Imposto"}, {"valor": 10, "tipo": "x"}], "total_creditos": 5000, "liquido": "4.440"})
        self.assertEqual(h["creditos"], [{"descricao": "Salário", "valor": 5000.0}])
        self.assertEqual(h["debitos"], [{"descricao": "INSS", "valor": 550.0, "tipo": "imposto"}, {"descricao": "Desconto", "valor": 10.0, "tipo": "outro"}])
        self.assertEqual((h["data"], h["liquido"], h["total_debitos"]), ("2026-10-31", 4440.0, 0.0))
        self.assertEqual(S.ai_clean_payslip([])["creditos"], [])

    def test_prompt(self):
        d = example()
        p = S.ia_prompt(d, "auto", True, "", balances=True, person="Carla")
        self.assertIsInstance(p, str)
        self.assertIn("Poupança da Carla", p, "a IA vê os investimentos para achar cada um")
        self.assertIn("Leia o anexo", S.ia_prompt(d, "caixa", True, ""))
        self.assertIn("gastei 45", S.ia_prompt(d, "caixa", False, "gastei 45"))


class TestSimulations(unittest.TestCase):
    def test_saldos_simulados_acham_o_investimento(self):
        d = example()
        r = S.simulated_ai_balances("Azul, valor atualizado, R$ 1.250,50\nDinheiro 300\nNovo Banco 2 mil", d)
        inv = r["investimentos"]
        self.assertEqual([(i["nome"], i["valor"], i["existente"]) for i in inv], [("CDB Azul", 1250.5, "i1"), ("Dinheiro", 300, ""), ("Novo Banco", 2000, "")], "o nome como foi escrito, com a primeira letra maiúscula")
        self.assertEqual((inv[1]["tipo"], inv[1]["indexador"]), ("dinheiro", "parado"))
        m = S.simulated_ai_balances("Tudo dinheiro da Carla\nAzul 600", d)["investimentos"]
        self.assertEqual((m[0]["nome"], m[0]["dono"]), ("Poupança da Carla", "Carla"))

    def test_auto_simulado(self):
        d = example()
        self.assertTrue(S.simulated_ai_auto("gastei 50 no mercado", "caixa", d)["lancamentos"])
        self.assertTrue(S.simulated_ai_auto("um cdb a 110% do cdi", "caixa", d)["investimentos"])
        r = S.simulated_ai_auto("apliquei 3 mil no cdb", "invest", d)
        self.assertEqual((r["investimentos"][0]["existente"], r["investimentos"][0]["aporte"]), ("i1", 3000))
        self.assertEqual(S.simulated_ai_auto("texto qualquer", "invest", d)["lancamentos"], [])


class TestFiles(unittest.TestCase):
    def test_csv_dos_investimentos(self):
        rows = list(csv.reader(io.StringIO(S.generate_csv(example()).decode("utf-8-sig")), delimiter=";"))
        self.assertGreaterEqual(len(rows), 3)
        self.assertTrue(any("CDB Azul" in l for l in rows[1:]))

    def test_csv_dos_lancamentos(self):
        text = S.generate_entries_csv(example()).decode("utf-8-sig")
        self.assertIn('"Mercado; feira"', text, "o separador dentro do texto fica entre aspas")

    def test_1_192_o_estorno_na_planilha(self):
        d = example()
        d["bancos"][0]["contas"][0].update(cartao=True, fechamento=25, vencimento=5)
        d["lancamentos"] = [{"id": "e1", "tipo": "receita", "descricao": "Estorno da loja", "valor": 80, "data": "2026-11-12", "conta": "c1", "cartao": True, "pago": False},
                            {"id": "e2", "tipo": "receita", "descricao": "Outro", "valor": 5, "data": "2026-10-12", "conta": "c1", "cartao": True, "pago": True}]
        rows = list(csv.reader(io.StringIO(S.generate_entries_csv(d).decode("utf-8-sig")), delimiter=";"))
        self.assertEqual([(x[2], x[1], x[8]) for x in rows[1:]], [("Estorno", "2026-11-05", "Descontado"), ("Estorno", "2026-12-05", "A descontar")])

    def test_zip_e_importar_de_volta(self):
        d = example()
        z = S.generate_zip(d)
        names = zipfile.ZipFile(io.BytesIO(z)).namelist()
        self.assertIn("gerencia.json", names)
        S.save(S.empty(), version=False)
        r = S.do_import(z, "backup.zip")
        self.assertEqual([i["nome"] for i in r["investimentos"]], ["CDB Azul", "Poupança da Carla"])
        r = S.do_import(json.dumps(d).encode(), "dados.json")
        self.assertEqual(len(r["lancamentos"]), 1)

    def test_o_zip_que_cresce_demais_ao_abrir_nao_entra(self):
        """Um .zip de poucos KB pode abrir em gigas. O tamanho é visto antes de ler, e nenhuma foto é gravada."""
        def zip_of(photos, data=b'{"lancamentos": []}'):
            b = io.BytesIO()
            with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("gerencia.json", data)
                for n, size in photos:
                    z.writestr(n, b"0" * size)
            return b.getvalue()
        photo = "fotos/20261102-100000-abcdef.jpg"
        self.assertTrue(S.RE_PHOTO.fullmatch(os.path.basename(photo)), "o nome de uma foto do app")
        where = os.path.join(S.PHOTOS, os.path.basename(photo))
        self.addCleanup(lambda: os.path.exists(where) and os.remove(where))
        with mock.patch.object(S, "MAX_OPEN", 2 * 1048576):
            for bad in (zip_of([(photo, 3 * 1048576)]), zip_of([], b'{"x": "' + b"0" * (3 * 1048576) + b'"}')):
                self.assertLess(len(bad), 8000)
                with self.assertRaisesRegex(ValueError, "^O arquivo está danificado."):
                    S._read_zip(io.BytesIO(bad), len(bad))
            self.assertFalse(os.path.exists(where))
            good = zip_of([(photo, 1048576), ("outra/coisa.bin", 3 * 1048576)])
            self.assertEqual(S._read_zip(io.BytesIO(good), len(good)), {"lancamentos": []}, "o que não se usa não conta")
            self.assertEqual(os.path.getsize(where), 1048576)

    def test_importar_e_restaurar_publicam_de_novo(self):
        """O Importar e o Restaurar gravam de novo o integracao.json (o CronologIA) e o correria.json quando o que vai neles
        muda, como o Salvar da tela (antes, ficavam velhos até a rotina, até 15 minutos)."""
        class Response:
            def submit(self, st, body):
                return st, body
        has = lambda c: os.path.exists(c.share_file)  # noqa: E731
        a = example()
        a["ajustes"].update(integracao=True, correria=False)
        S.save(a, version=False)
        S.publish_integration()
        S.publish_to_correria()
        self.addCleanup(lambda: (S.save(S.empty(), version=False), S.publish_integration(), S.publish_to_correria()))
        self.assertEqual((has(S.CONNECTION), has(S.CORRERIA)), (True, False))
        name = S.store_version("teste", force=True)
        b = example()
        b["ajustes"].update(integracao=False, correria=True)
        S.do_import(json.dumps(b).encode(), "dados.json")
        self.assertEqual((has(S.CONNECTION), has(S.CORRERIA)), (False, True), "importou: o CronologIA desligado, o CorrerIA ligado")
        self.assertEqual(S.Handler.restore(Response(), name)[0], 200)
        self.assertEqual((has(S.CONNECTION), has(S.CORRERIA)), (True, False), "restaurou: como era")

    def test_importar_ruim(self):
        with self.assertRaises((ValueError, zipfile.BadZipFile)):
            S.do_import(b"PK\x03\x04quebrado", "x.zip")
        with self.assertRaises(ValueError):
            S.do_import(b"nem json nem zip", "x.txt")

    def test_relatorio(self):
        h = S.generate_report(example())
        h = h.decode() if isinstance(h, bytes) else h
        self.assertIn("CDB Azul", h)
        self.assertIn("<html", h.lower())
        # O fundo e o cartão do tema do Home Assistant, como o app
        self.assertIn('<script src="ha-theme.js"></script>', h)
        self.assertIn("--bg:var(--ha-bg-light,#fafafa);--card:var(--ha-card-light,#fff);", h)
        self.assertIn("--bg:var(--ha-bg-dark,#111111);--card:var(--ha-card-dark,#1c1c1c);", h)


class TestUsage(unittest.TestCase):
    def test_cota(self):
        self.assertTrue(S.is_quota("429 Too Many Requests: quota exceeded"))
        self.assertFalse(S.is_quota("Timeout"))

    def test_registrar_e_resumir(self):
        S.record_usage("ler", "ai_task.simulada", 1000, 300, 2, 1.5, "ok")
        S.record_usage("ler", "ai_task.simulada", 1000, 0, 0, 0.5, "cota")
        u = S.usage_summary()
        self.assertGreaterEqual(u["today"]["calls"], 2)
        self.assertGreaterEqual(u["today"]["quota"], 1)
        self.assertGreaterEqual(u["today"]["images"], 2)
        self.assertEqual(len(u["days"]), 7)
        self.assertEqual(u["days"][-1]["day"], S.day_usage())

    def test_o_motivo_do_erro_fica_na_chamada(self):
        import unittest.mock as mock
        with mock.patch.object(S, "ha_request", side_effect=S.HaError("O Home Assistant recusou o pedido: Error generating data:\n  arquivo grande demais")):
            with self.assertRaises(S.HaError):
                S.ai_call("caixa", {"task_name": "x", "instructions": "y"}, 1)
        c = S.usage_summary()["recent"][0]
        self.assertEqual((c["kind"], c["result"], c["error"]), ("caixa", "erro", "O Home Assistant recusou o pedido: Error generating data: arquivo grande demais"))
        S.record_usage("caixa", "", 10, 10, 0, 0.1, "ok", "não guarda")
        self.assertNotIn("error", S.usage_summary()["recent"][0], "só a chamada com erro guarda o motivo")

    def test_o_tempo_esgotado_em_portugues(self):
        import unittest.mock as mock
        with mock.patch.object(S, "TOKEN", "x"), mock.patch("urllib.request.urlopen", side_effect=TimeoutError("timed out")):
            with self.assertRaisesRegex(S.HaError, "^O Home Assistant não respondeu. Espere um pouco e tente de novo.$") as cm:
                S.ha_request("POST", "/services/ai_task/generate_data", {}, timeout=180)
            self.assertEqual(cm.exception.technical, "O Home Assistant não respondeu em 180 s.", "quanto esperou, no Registro e no Uso da IA")
            with self.assertRaisesRegex(S.HaError, "^A IA não respondeu. Tente de novo.$"):  # A IA demorou, o Home Assistant está de pé
                S.ai_call("caixa", {"task_name": "x", "instructions": "y"}, 1)
        self.assertEqual(S.usage_summary()["recent"][0]["error"], "O Home Assistant não respondeu em 180 s.")


if __name__ == "__main__":
    unittest.main()
