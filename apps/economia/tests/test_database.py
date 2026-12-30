"""Os dados no banco SQLite (o database.py é igual nos apps; aqui, o que é do EconomIA): os arquivos de antes que passam sozinhos, as visões, o banco
que estraga, os dados que não passaram, o restaurar, o começar do zero e o Baixar banco de dados. Casa inventada."""
import json
import os
import sqlite3
import time
import zipfile
from unittest import mock

from support import CEP, spoils, exists, kept, bad
from test_api_routes import RouteList

HOME = {"rev": 7, "cep": CEP, "categorias": ["mercados"],
        "lista": [{"produto": "Café Serra Azul", "qtd": 2, "compras": ["2026-12-01", "2026-12-15"]}, {"produto": "Leite de Exemplo", "compras": []}],
        "historico": [{"produto": "Sabão Brilhex", "compras": ["2026-10-02"], "saiu": "2026-11-05"}],
        "reposicao": [{"id": "r1", "nome": "Filtro de água", "cada": 6, "unidade": "mes", "desde": "2026-11-04"}],
        "cupons_meus": [{"id": "c1", "rede": "merc-sol", "beneficio": "Frete grátis", "produto": "Café", "valido_ate": "2027-01-10"}]}
BEFORE = {
    "config.json": HOME,
    "ofertas.json": {"versao": 2, "gerado_em": "2026-12-20T10:00:00+00:00",
                     "categorias": [{"id": "mercados", "nome": "Mercados", "redes": [{"id": "merc-sol", "nome": "Mercado Sol"}],
                                     "ofertas": [{"rede": "merc-sol", "produto": "Arroz de Exemplo", "preco": 19.9, "preco_de": 25}]}],
                     "lista": [{"produto": "Café Serra Azul", "precos": {"merc-sol": 21.5, "merc-lua": 19.9}}]},
    "comparacoes.json": {"o-1": {"em": "2026-12-01T10:00:00-03:00", "precos": []}},
    "precos_dia.json": {"cafe serra azul": {"nome": "Café Serra Azul", "dias": {"2026-12-01": [20, "Mercado Sol"], "2026-12-02": [19.5, "Mercado Lua", 21.1]}}},
    "pagos.json": {"cafe serra azul": [["2026-12-01", 20.5, "Mercado Sol"]]},
    "gastos.json": {"versao": 1, "dias": {"2026-12-01": [{"loja": "Mercado Sol", "total": 41, "fonte": "item", "produto": "Café Serra Azul"}]}},
    "combustivel_mes.json": {"versao": 1, "cidade": "Cidade Exemplo", "uf": "ES", "meses": {"2026-11": {"gasolina": 6.1}}},
    "baixou.json": {"cafe serra azul": {"preco": 19.5, "visto": "2026-12-02"}},
    "uso_ia.json": {"dias": {"2026-12-01": {"chamadas": 3, "tokens": 900, "segundos": 4.5, "erros": 1, "cota": 0, "custo_usd": 0.02}}, "ultimas": [{"tipo": "busca", "resultado": "ok"}]},
}


class Base(RouteList):
    """A casa ainda sem nada gravado."""
    def setUp(self):
        super().setUp()
        self.S.DATABASE.forget()
        for n in os.listdir(self.S.DATA):
            if n.startswith("economia") and n.endswith(".db"):
                os.remove(os.path.join(self.S.DATA, n))

    def before(self, **swap):
        """Os arquivos de uma versão."""
        for n, d in {**BEFORE, **swap}.items():
            with open(os.path.join(self.S.DATA, n), "w", encoding="utf-8") as f:
                f.write(d if isinstance(d, str) else json.dumps(d, ensure_ascii=False, indent=2))

    def overview(self, v):
        c = sqlite3.connect(self.S.DATABASE.file)
        try:
            c.row_factory = sqlite3.Row
            return [dict(r) for r in c.execute(f"SELECT * FROM {v}")]
        finally:
            c.close()

    def read_set(self):
        return {n: self.S.read_json(os.path.join(self.S.DATA, n)) for n in BEFORE}

    def products(self):
        return [i["produto"] for i in self.S.load_config().get("lista") or []]


class FirstOpening(Base):
    def test_os_arquivos_de_antes_passam_sozinhos(self):
        S = self.S
        self.before()
        S.open_datastore()
        self.assertEqual(self.read_set(), BEFORE)
        self.assertEqual(sorted(os.listdir(S.DATABASE.before)), sorted(BEFORE), "guardados, e fora do caminho")
        self.assertEqual([n for n in BEFORE if os.path.exists(os.path.join(S.DATA, n))], [])
        _st, e = self.asks("GET", "/api/estado")
        self.assertEqual((e["config"]["cep"], e["dados"], e["sem_banco"]), (CEP, {}, False))
        S.write_config(dict(S.load_config(), cep="13000000"))
        self.assertEqual((S.load_config()["cep"], S.load_config()["rev"]), ("13000000", 8))

    def test_as_visoes(self):
        self.before()
        self.S.open_datastore()
        for v in self.S.VIEW_MODES:
            self.assertTrue(self.overview(v), v)
        self.assertEqual(self.overview("v_lista")[0], {"produto": "Café Serra Azul", "quantidade": 2, "compras": 2, "ultima_compra": "2026-12-15"})
        self.assertEqual([(x["data"], x["produto"]) for x in self.overview("v_compras")],
                         [("2026-10-02", "Sabão Brilhex"), ("2026-12-01", "Café Serra Azul"), ("2026-12-15", "Café Serra Azul")])
        self.assertEqual([(x["loja"], x["preco"]) for x in self.overview("v_precos_das_lojas")], [("merc-lua", 19.9), ("Mercado Sol", 21.5)], "o nome da loja, quando se sabe")
        self.assertEqual(self.overview("v_ofertas"), [{"categoria": "Mercados", "loja": "Mercado Sol", "produto": "Arroz de Exemplo", "preco": 19.9, "preco_de": 25}])
        self.assertEqual(self.overview("v_cupons")[0]["loja"], "Mercado Sol")
        self.assertEqual(self.overview("v_precos_por_dia")[1], {"produto": "Café Serra Azul", "dia": "2026-12-02", "menor_preco": 19.5, "loja": "Mercado Lua", "preco_medio": 21.1})
        self.assertEqual(self.overview("v_pagos"), [{"produto": "cafe serra azul", "data": "2026-12-01", "preco": 20.5, "loja": "Mercado Sol"}])
        self.assertEqual(self.overview("v_gastos")[0]["total"], 41)
        self.assertEqual(self.overview("v_uso_ia")[0]["custo_dolar"], 0.02)

    def test_o_config_que_nao_abre_volta_a_uma_versao_e_so_entao_passa(self):
        S = self.S
        os.makedirs(S.VERSIONS, exist_ok=True)
        S.write_json(os.path.join(S.VERSIONS, "config-20261201-100000-auto.json"), dict(HOME, cep="1"))
        self.before(**{"config.json": '{"lista": [', "pagos.json": "{", "gastos.json": "[1]"})
        self.assertEqual(S.notice_data(), {"voltou": "2026-12-01T10:00:00"})
        self.assertEqual((S.load_config()["cep"], S.read_json(S.PAID_ALL, {}), S.read_json(S.EXPENSES)), ("1", {}, None), "o que não abre recomeça vazio")
        self.assertTrue(os.path.exists(S.DATABASE.file))
        self.assertTrue({"config.json", "pagos.json", "gastos.json"} <= set(os.listdir(S.DATABASE.before)), "guardado como estava")

    def test_o_config_que_nao_abre_sem_versao_espera(self):
        S = self.S
        self.before(**{"config.json": '{"lista": ['})
        S.open_datastore()
        self.assertEqual((S.notice_data(), os.path.exists(S.DATABASE.file)), ({"nao_abriu": True}, False))
        self.assertEqual(S.read_json(S.PAID_ALL), BEFORE["pagos.json"])
        with self.assertRaises(S.UnreadableData):
            S.write_config({"cep": "2"})
        S.store_version("zerar", force=True)
        self.assertTrue(any(n.startswith("pagos.json.ruim-") for n in os.listdir(S.DATA)), "o que vai ser trocado fica ao lado")
        S.write_config({"cep": "3", "rev": 1}, swap=True)
        self.assertEqual((S.load_config()["cep"], S.notice_data(), S.read_json(S.PAID_ALL), S.DATABASE.failed), ("3", {}, BEFORE["pagos.json"], ""))
        self.assertTrue(os.path.exists(S.DATABASE.file), "e agora passou")

    def test_a_versao_antiga_do_app_e_de_novo_esta(self):
        """O banco e um config.json gravado depois por uma versão antiga: vale o mais novo; o outro vai para as Versões anteriores, e só por
        último serve para voltar."""
        S = self.S
        self.before()
        S.open_datastore()
        S.write_config(dict(S.load_config(), cep="1"))
        S.DATABASE.forget()
        self.before(**{"config.json": dict(HOME, cep="2")})
        t = time.time() + 5
        os.utime(S.CONFIG, (t, t))
        self.assertEqual(S.load_config()["cep"], "2")
        v = S.list_versions()
        self.assertEqual([(x["motivo"], x["cep"]) for x in v], [("de quando o EconomIA estava numa versão antiga", "1")])
        S.write_json(os.path.join(S.VERSIONS, "config-20261201-100000-auto.json"), dict(HOME, cep="4"))
        spoils(S, S.CONFIG)
        self.assertEqual(S.load_config()["cep"], "4", "a de fora leva a hora de agora, mas é de uma versão antiga")


class DatabaseDamaged(Base):
    def setUp(self):
        super().setUp()
        self.before()
        self.S.open_datastore()

    def garbage(self):
        with open(self.S.DATABASE.file, "r+b") as f:
            f.write(b"isto nao e um banco" * 40)

    def test_o_banco_inteiro_volta_da_copia_do_dia(self):
        S = self.S
        self.assertTrue(S.DATABASE.daily_backup())
        os.makedirs(S.VERSIONS, exist_ok=True)
        S.write_json(os.path.join(S.VERSIONS, "config-20200101-100000-auto.json"), dict(HOME, lista=[]))
        self.garbage()
        self.assertEqual(S.read_json(S.PAID_ALL), BEFORE["pagos.json"], "quem percebe pode ser qualquer leitura")
        self.assertEqual({n: d for n, d in self.read_set().items() if n != "config.json"}, {n: d for n, d in BEFORE.items() if n != "config.json"})
        self.assertEqual(self.products(), ["Café Serra Azul", "Leite de Exemplo"])
        self.assertTrue(S.notice_data()["voltou"])
        self.assertGreater(S.load_config()["rev"], 1_000_000)
        self.assertEqual(len(bad(S)), 1)

    def test_a_versao_mais_nova_que_a_copia(self):
        S = self.S
        S.DATABASE.daily_backup()
        t = time.time() - 9000
        os.utime(S.DATABASE.backup, (t, t))
        S.write_config(dict(S.load_config(), cep="nova"))
        S.store_version("auto", force=True)
        self.garbage()
        self.assertEqual(S.load_config()["cep"], "nova")
        self.assertEqual(S.read_json(S.EXPENSES), BEFORE["gastos.json"], "o que as versões não têm vem da cópia do dia")

    def test_so_um_pedaco(self):
        S = self.S
        cfg = S.load_config()
        spoils(S, S.DAY_PRICES)
        self.assertEqual((S.read_json(S.DAY_PRICES, {}), S.load_config(), S.notice_data()), ({}, cfg, {}), "sem a cópia do dia, recomeça; o resto fica como estava")
        self.assertEqual(S.read_json(S.PAID_ALL), BEFORE["pagos.json"])
        self.assertEqual(len(bad(S)), 1)
        S.write_json(S.DAY_PRICES, BEFORE["precos_dia.json"])
        self.assertEqual(S.read_json(S.DAY_PRICES), BEFORE["precos_dia.json"])

    def test_o_que_nao_havia_nao_volta_da_copia(self):
        S = self.S
        S.DATABASE.daily_backup()
        S.reset()
        self.assertEqual({n: d for n, d in self.read_set().items() if d is not None and n != "uso_ia.json"}.keys(), {"config.json"})
        spoils(S, S.USAGE_FILE)
        self.assertEqual(S.read_json(S.USAGE_FILE), BEFORE["uso_ia.json"])
        self.assertEqual([n for n, d in self.read_set().items() if d is None], [n for n in BEFORE if n not in ("config.json", "uso_ia.json")])

    def test_estraga_entre_a_leitura_e_a_gravacao(self):
        S = self.S
        S.store_version("auto", force=True)
        cfg = dict(S.load_config(), cep="de agora")
        real = S.data_did_not_open
        with mock.patch.object(S, "data_did_not_open", lambda: (self.garbage(), False)[1] if S.DATABASE.check() == "" else real()):
            S.write_config(cfg)
        self.assertEqual(S.load_config()["cep"], "de agora", "o que a pessoa acabou de gravar vale mais que a versão")

    def test_sem_volta_a_gravacao_falha_e_nada_muda(self):
        S = self.S
        self.garbage()
        self.assertTrue(S.data_did_not_open())
        with open(S.DATABASE.file, "rb") as f:
            bad_value = f.read()
        with self.assertRaises(OSError):
            S.write_json(S.PAID_ALL, {"x": []})
        self.assertEqual(S.read_json(S.PAID_ALL, {}), {})
        with self.assertRaises(S.UnreadableData):
            S.download_database()
        with open(S.DATABASE.file, "rb") as f:
            self.assertEqual(f.read(), bad_value)
        self.assertEqual(len(bad(S)), 1)

    def test_o_disco_que_nao_leu(self):
        S = self.S
        before = kept(S, S.CONFIG)
        with mock.patch.object(S.DATABASE, "read", side_effect=OSError("ocupado")):
            S._redo_database("x")
        self.assertEqual((kept(S, S.CONFIG), bad(S)), (before, []))

    def test_ao_ligar_o_defeito_que_ainda_deixa_ler(self):
        S = self.S
        with mock.patch.object(S.DATABASE, "check", return_value="row 3 missing from index"):
            S.open_datastore()
        self.assertEqual((self.read_set(), len(bad(S)), S.notice_data()), (BEFORE, 1, {}))
        with mock.patch.object(S.DATABASE, "check", side_effect=OSError("ocupado")):
            S.open_datastore()
        self.assertEqual(len(bad(S)), 1, "não deu para olhar: não é um estragado")


class NoPassing(Base):
    """Sem espaço para o banco: o app segue nos arquivos de antes, e tudo funciona."""
    def setUp(self):
        super().setUp()
        self.before()
        with mock.patch.object(self.S.DATABASE, "_replace", side_effect=OSError("sem espaço")):
            self.S.open_datastore()

    def test_segue_nos_arquivos(self):
        S = self.S
        self.assertTrue(self.asks("GET", "/api/estado")[1]["sem_banco"])
        self.assertEqual(self.read_set(), BEFORE)
        S.write_config(dict(S.load_config(), cep="1"))
        self.assertEqual((S.load_config()["cep"], os.path.exists(S.DATABASE.file), os.path.exists(S.CONFIG)), ("1", False, True))
        self.assertEqual(self.asks("GET", "/api/dados/banco")[0], 409)

    def test_o_restaurar_e_tudo_ou_nada(self):
        S = self.S
        name = S.store_version("zerar", force=True)
        S.write_config(dict(S.load_config(), cep="1"))
        S.write_json(S.PAID_ALL, {"arroz": []})
        S.DATABASE.delete("baixou")
        before, write = self.read_set(), S.DATABASE.write
        with mock.patch.object(S.DATABASE, "write", lambda doc, d: write(doc, d) if doc != "config" else (_ for _ in ()).throw(OSError("sem espaço"))):
            with self.assertRaisesRegex(S.SearchError, "^Não consegui restaurar"):
                S.restore_version(name)
        self.assertEqual(self.read_set(), before)
        times = []

        def one_only(doc, d):  # nem o que havia volta: o registro conta
            times.append(doc)
            if len(times) > 1:
                raise OSError("sem espaço")
            write(doc, d)
        with mock.patch.object(S.DATABASE, "write", one_only), self.assertRaises(S.SearchError):
            S.restore_version(name)
        self.assertTrue(any("não deu para voltar o ofertas.json" in m for m in self.log), self.log[-3:])
        S.restore_version(name)
        self.assertEqual((S.load_config()["cep"], S.read_json(S.PAID_ALL), S.read_json(S.DROPPED)), (CEP, BEFORE["pagos.json"], BEFORE["baixou.json"]))
        S.reset()
        self.assertEqual((self.products(), S.read_json(S.PAID_ALL), S.read_json(S.OFFERS)), ([], None, None))


class ReplaceAll(Base):
    def test_um_backup_com_um_pedaco_ruim(self):
        S = self.S
        S.write_config({"cep": "2"})
        S.write_json(S.EXPENSES, BEFORE["gastos.json"])
        self.assertTrue(S.share_ok())
        name = "economia-20260101-000000.zip"
        with zipfile.ZipFile(os.path.join(S.SHARE, name), "w") as z:
            z.writestr("config.json", json.dumps(HOME))
            z.writestr("pagos.json", '{"cafe')
            z.writestr("comparacoes.json", "[1]")
            z.writestr("baixou.json", json.dumps(BEFORE["baixou.json"]))
        S.restore_backup(name)
        self.assertEqual((S.load_config()["cep"], S.read_json(S.DROPPED)), (CEP, BEFORE["baixou.json"]))
        self.assertEqual([exists(S, a) for a in (S.PAID_ALL, S.COMPARISONS, S.EXPENSES)], [False] * 3)
        self.assertTrue(any("o pagos.json não abriu" in m for m in self.log))

    def test_o_nome_cortado_no_meio_de_um_emoji(self):
        """Como nos arquivos de antes: sem as metades de emoji, que não têm UTF-8."""
        S = self.S
        S.write_config({"cep": "1", "lista": [{"produto": "Bolo \ud83c"}, {"produto": "Bala 🍬"}]})
        self.assertEqual(self.products(), ["Bolo ", "Bala 🍬"])
        S.write_config({"cep": "1", "lista": [{"produto": "Bolo \udf82"}]}, swap=True)
        self.assertEqual(self.products(), ["Bolo "])

    def test_a_copia_do_dia(self):
        S = self.S
        S.write_config({"cep": "1"})
        steps = iter([None, None, KeyboardInterrupt])

        def sleeps(_):
            p = next(steps)
            if p:
                raise p
        with mock.patch.object(S.time, "sleep", sleeps), mock.patch.object(S, "auto_backup") as alone:
            with mock.patch.object(S.DATABASE, "daily_backup", side_effect=[OSError("sem espaço"), True]) as backup, self.assertRaises(KeyboardInterrupt):
                S.backup_loop()
        self.assertEqual((backup.call_count, alone.call_count), (2, 2), "sem a cópia do dia, o backup da semana segue")
        self.assertTrue(any("sem a cópia do dia" in m for m in self.log))


class Download(Base):
    def test_o_banco(self):
        S = self.S
        self.assertEqual(self.asks("GET", "/api/dados/banco"), (409, {"erro": "O banco de dados aparece depois da primeira gravação."}))
        self.before()
        S.open_datastore()
        S.write_json(S.SECRETS, {"google": {"key": "chave-inventada"}})
        st, body = self.asks("GET", "/api/dados/banco")
        self.assertEqual((st, body[:15]), (200, b"SQLite format 3"))
        self.assertIn(f'filename="economia-{S.today_br()}.db"', self.hdr["Content-Disposition"])
        self.assertNotIn(b"chave-inventada", body)
        self.assertEqual([n for n in os.listdir(S.DATA) if "baixar" in n], [])
        with mock.patch.object(S.admin_only, "refusal", return_value=(403, S.admin_only.ONLY_WHO["banco"])):
            self.assertEqual(self.asks("GET", "/api/dados/banco"), (403, {"erro": "Só quem administra baixa o banco de dados.", "codigo": "so_adm"}))
        spoils(S, S.CONFIG)
        self.assertEqual(self.asks("GET", "/api/dados/banco"), (503, {"erro": S.DID_NOT_OPEN_TXT}))
