"""Os dados no banco SQLite (o banco.py é igual nos apps; aqui, o que é do EconomIA): os arquivos de antes que passam sozinhos, as visões, o banco
que estraga, os dados que não passaram, o restaurar, o começar do zero e o Baixar banco. Casa inventada."""
import json
import os
import sqlite3
import time
import zipfile
from unittest import mock

from apoio import CEP, estraga, existe, guardado, ruins
from test_api_rotas import Rotas

CASA = {"rev": 7, "cep": CEP, "categorias": ["mercados"],
        "lista": [{"produto": "Café Serra Azul", "qtd": 2, "compras": ["2026-12-01", "2026-12-15"]}, {"produto": "Leite de Exemplo", "compras": []}],
        "historico": [{"produto": "Sabão Brilhex", "compras": ["2026-10-02"], "saiu": "2026-11-05"}],
        "reposicao": [{"id": "r1", "nome": "Filtro de água", "cada": 6, "unidade": "mes", "desde": "2026-11-04"}],
        "cupons_meus": [{"id": "c1", "rede": "merc-sol", "beneficio": "Frete grátis", "produto": "Café", "valido_ate": "2027-01-10"}]}
ANTES = {
    "config.json": CASA,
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


class Base(Rotas):
    """A casa ainda sem nada gravado."""
    def setUp(self):
        super().setUp()
        self.S.BANCO.esquecer()
        for n in os.listdir(self.S.DATA):
            if n.startswith("economia") and n.endswith(".db"):
                os.remove(os.path.join(self.S.DATA, n))

    def antes(self, **troca):
        """Os arquivos de uma versão até a 1.172.0."""
        for n, d in {**ANTES, **troca}.items():
            with open(os.path.join(self.S.DATA, n), "w", encoding="utf-8") as f:
                f.write(d if isinstance(d, str) else json.dumps(d, ensure_ascii=False, indent=2))

    def visao(self, v):
        c = sqlite3.connect(self.S.BANCO.arquivo)
        try:
            c.row_factory = sqlite3.Row
            return [dict(r) for r in c.execute(f"SELECT * FROM {v}")]
        finally:
            c.close()

    def lidos(self):
        return {n: self.S.ler_json(os.path.join(self.S.DATA, n)) for n in ANTES}

    def produtos(self):
        return [i["produto"] for i in self.S.ler_config().get("lista") or []]


class PrimeiraAbertura(Base):
    def test_os_arquivos_de_antes_passam_sozinhos(self):
        S = self.S
        self.antes()
        S.abrir_dados()
        self.assertEqual(self.lidos(), ANTES)
        self.assertEqual(sorted(os.listdir(S.BANCO.antes)), sorted(ANTES), "guardados, e fora do caminho")
        self.assertEqual([n for n in ANTES if os.path.exists(os.path.join(S.DATA, n))], [])
        _st, e = self.pede("GET", "/api/estado")
        self.assertEqual((e["config"]["cep"], e["dados"], e["sem_banco"]), (CEP, {}, False))
        S.gravar_config(dict(S.ler_config(), cep="13000000"))
        self.assertEqual((S.ler_config()["cep"], S.ler_config()["rev"]), ("13000000", 8))

    def test_as_visoes(self):
        self.antes()
        self.S.abrir_dados()
        for v in self.S.VISOES:
            self.assertTrue(self.visao(v), v)
        self.assertEqual(self.visao("v_lista")[0], {"produto": "Café Serra Azul", "quantidade": 2, "compras": 2, "ultima_compra": "2026-12-15"})
        self.assertEqual([(x["data"], x["produto"]) for x in self.visao("v_compras")],
                         [("2026-10-02", "Sabão Brilhex"), ("2026-12-01", "Café Serra Azul"), ("2026-12-15", "Café Serra Azul")])
        self.assertEqual([(x["loja"], x["preco"]) for x in self.visao("v_precos_das_lojas")], [("merc-lua", 19.9), ("Mercado Sol", 21.5)], "o nome da loja, quando se sabe")
        self.assertEqual(self.visao("v_ofertas"), [{"categoria": "Mercados", "loja": "Mercado Sol", "produto": "Arroz de Exemplo", "preco": 19.9, "preco_de": 25}])
        self.assertEqual(self.visao("v_cupons")[0]["loja"], "Mercado Sol")
        self.assertEqual(self.visao("v_precos_por_dia")[1], {"produto": "Café Serra Azul", "dia": "2026-12-02", "menor_preco": 19.5, "loja": "Mercado Lua", "preco_medio": 21.1})
        self.assertEqual(self.visao("v_pagos"), [{"produto": "cafe serra azul", "data": "2026-12-01", "preco": 20.5, "loja": "Mercado Sol"}])
        self.assertEqual(self.visao("v_gastos")[0]["total"], 41)
        self.assertEqual(self.visao("v_uso_ia")[0]["custo_dolar"], 0.02)

    def test_o_config_que_nao_abre_volta_a_uma_versao_e_so_entao_passa(self):
        S = self.S
        os.makedirs(S.VERSOES, exist_ok=True)
        S.gravar_json(os.path.join(S.VERSOES, "config-20261201-100000-auto.json"), dict(CASA, cep="1"))
        self.antes(**{"config.json": '{"lista": [', "pagos.json": "{", "gastos.json": "[1]"})
        self.assertEqual(S.dados_aviso(), {"voltou": "2026-12-01T10:00:00"})
        self.assertEqual((S.ler_config()["cep"], S.ler_json(S.PAGOS, {}), S.ler_json(S.GASTOS)), ("1", {}, None), "o que não abre recomeça vazio")
        self.assertTrue(os.path.exists(S.BANCO.arquivo))
        self.assertTrue({"config.json", "pagos.json", "gastos.json"} <= set(os.listdir(S.BANCO.antes)), "guardado como estava")

    def test_o_config_que_nao_abre_sem_versao_espera(self):
        S = self.S
        self.antes(**{"config.json": '{"lista": ['})
        S.abrir_dados()
        self.assertEqual((S.dados_aviso(), os.path.exists(S.BANCO.arquivo)), ({"nao_abriu": True}, False))
        self.assertEqual(S.ler_json(S.PAGOS), ANTES["pagos.json"])
        with self.assertRaises(S.DadosNaoAbriram):
            S.gravar_config({"cep": "2"})
        S.guardar_versao("zerar", forcar=True)
        self.assertTrue(any(n.startswith("pagos.json.ruim-") for n in os.listdir(S.DATA)), "o que vai ser trocado fica ao lado")
        S.gravar_config({"cep": "3", "rev": 1}, troca=True)
        self.assertEqual((S.ler_config()["cep"], S.dados_aviso(), S.ler_json(S.PAGOS), S.BANCO.falhou), ("3", {}, ANTES["pagos.json"], ""))
        self.assertTrue(os.path.exists(S.BANCO.arquivo), "e agora passou")

    def test_a_versao_antiga_do_app_e_de_novo_esta(self):
        """O banco e um config.json gravado depois por uma versão antiga: vale o mais novo; o outro vai para as Versões anteriores, e só por
        último serve para voltar."""
        S = self.S
        self.antes()
        S.abrir_dados()
        S.gravar_config(dict(S.ler_config(), cep="1"))
        S.BANCO.esquecer()
        self.antes(**{"config.json": dict(CASA, cep="2")})
        t = time.time() + 5
        os.utime(S.CONFIG, (t, t))
        self.assertEqual(S.ler_config()["cep"], "2")
        v = S.listar_versoes()
        self.assertEqual([(x["motivo"], x["cep"]) for x in v], [("de quando o EconomIA estava numa versão antiga", "1")])
        S.gravar_json(os.path.join(S.VERSOES, "config-20261201-100000-auto.json"), dict(CASA, cep="4"))
        estraga(S, S.CONFIG)
        self.assertEqual(S.ler_config()["cep"], "4", "a de fora leva a hora de agora, mas é de uma versão antiga")


class Estragou(Base):
    def setUp(self):
        super().setUp()
        self.antes()
        self.S.abrir_dados()

    def lixo(self):
        with open(self.S.BANCO.arquivo, "r+b") as f:
            f.write(b"isto nao e um banco" * 40)

    def test_o_banco_inteiro_volta_da_copia_do_dia(self):
        S = self.S
        self.assertTrue(S.BANCO.copia_do_dia())
        os.makedirs(S.VERSOES, exist_ok=True)
        S.gravar_json(os.path.join(S.VERSOES, "config-20200101-100000-auto.json"), dict(CASA, lista=[]))
        self.lixo()
        self.assertEqual(S.ler_json(S.PAGOS), ANTES["pagos.json"], "quem percebe pode ser qualquer leitura")
        self.assertEqual({n: d for n, d in self.lidos().items() if n != "config.json"}, {n: d for n, d in ANTES.items() if n != "config.json"})
        self.assertEqual(self.produtos(), ["Café Serra Azul", "Leite de Exemplo"])
        self.assertTrue(S.dados_aviso()["voltou"])
        self.assertGreater(S.ler_config()["rev"], 1_000_000)
        self.assertEqual(len(ruins(S)), 1)

    def test_a_versao_mais_nova_que_a_copia(self):
        S = self.S
        S.BANCO.copia_do_dia()
        t = time.time() - 9000
        os.utime(S.BANCO.copia, (t, t))
        S.gravar_config(dict(S.ler_config(), cep="nova"))
        S.guardar_versao("auto", forcar=True)
        self.lixo()
        self.assertEqual(S.ler_config()["cep"], "nova")
        self.assertEqual(S.ler_json(S.GASTOS), ANTES["gastos.json"], "o que as versões não têm vem da cópia do dia")

    def test_so_um_pedaco(self):
        S = self.S
        cfg = S.ler_config()
        estraga(S, S.PRECOS_DIA)
        self.assertEqual((S.ler_json(S.PRECOS_DIA, {}), S.ler_config(), S.dados_aviso()), ({}, cfg, {}), "sem a cópia do dia, recomeça; o resto fica como estava")
        self.assertEqual(S.ler_json(S.PAGOS), ANTES["pagos.json"])
        self.assertEqual(len(ruins(S)), 1)
        S.gravar_json(S.PRECOS_DIA, ANTES["precos_dia.json"])
        self.assertEqual(S.ler_json(S.PRECOS_DIA), ANTES["precos_dia.json"])

    def test_o_que_nao_havia_nao_volta_da_copia(self):
        S = self.S
        S.BANCO.copia_do_dia()
        S.zerar()
        self.assertEqual({n: d for n, d in self.lidos().items() if d is not None and n != "uso_ia.json"}.keys(), {"config.json"})
        estraga(S, S.USO_FILE)
        self.assertEqual(S.ler_json(S.USO_FILE), ANTES["uso_ia.json"])
        self.assertEqual([n for n, d in self.lidos().items() if d is None], [n for n in ANTES if n not in ("config.json", "uso_ia.json")])

    def test_estraga_entre_a_leitura_e_a_gravacao(self):
        S = self.S
        S.guardar_versao("auto", forcar=True)
        cfg = dict(S.ler_config(), cep="de agora")
        real = S.dados_nao_abriram
        with mock.patch.object(S, "dados_nao_abriram", lambda: (self.lixo(), False)[1] if S.BANCO.conferir() == "" else real()):
            S.gravar_config(cfg)
        self.assertEqual(S.ler_config()["cep"], "de agora", "o que a pessoa acabou de gravar vale mais que a versão")

    def test_sem_volta_a_gravacao_falha_e_nada_muda(self):
        S = self.S
        self.lixo()
        self.assertTrue(S.dados_nao_abriram())
        with open(S.BANCO.arquivo, "rb") as f:
            ruim = f.read()
        with self.assertRaises(OSError):
            S.gravar_json(S.PAGOS, {"x": []})
        self.assertEqual(S.ler_json(S.PAGOS, {}), {})
        with self.assertRaises(S.DadosNaoAbriram):
            S.baixar_banco()
        with open(S.BANCO.arquivo, "rb") as f:
            self.assertEqual(f.read(), ruim)
        self.assertEqual(len(ruins(S)), 1)

    def test_o_disco_que_nao_leu(self):
        S = self.S
        antes = guardado(S, S.CONFIG)
        with mock.patch.object(S.BANCO, "ler", side_effect=OSError("ocupado")):
            S._refazer_banco("x")
        self.assertEqual((guardado(S, S.CONFIG), ruins(S)), (antes, []))

    def test_ao_ligar_o_defeito_que_ainda_deixa_ler(self):
        S = self.S
        with mock.patch.object(S.BANCO, "conferir", return_value="row 3 missing from index"):
            S.abrir_dados()
        self.assertEqual((self.lidos(), len(ruins(S)), S.dados_aviso()), (ANTES, 1, {}))
        with mock.patch.object(S.BANCO, "conferir", side_effect=OSError("ocupado")):
            S.abrir_dados()
        self.assertEqual(len(ruins(S)), 1, "não deu para olhar: não é um estragado")


class SemPassar(Base):
    """Sem espaço para o banco: o app segue nos arquivos de antes, e tudo funciona."""
    def setUp(self):
        super().setUp()
        self.antes()
        with mock.patch.object(self.S.BANCO, "_trocar", side_effect=OSError("sem espaço")):
            self.S.abrir_dados()

    def test_segue_nos_arquivos(self):
        S = self.S
        self.assertTrue(self.pede("GET", "/api/estado")[1]["sem_banco"])
        self.assertEqual(self.lidos(), ANTES)
        S.gravar_config(dict(S.ler_config(), cep="1"))
        self.assertEqual((S.ler_config()["cep"], os.path.exists(S.BANCO.arquivo), os.path.exists(S.CONFIG)), ("1", False, True))
        self.assertEqual(self.pede("GET", "/api/dados/banco")[0], 409)

    def test_o_restaurar_e_tudo_ou_nada(self):
        S = self.S
        nome = S.guardar_versao("zerar", forcar=True)
        S.gravar_config(dict(S.ler_config(), cep="1"))
        S.gravar_json(S.PAGOS, {"arroz": []})
        S.BANCO.apagar("baixou")
        antes, gravar = self.lidos(), S.BANCO.gravar
        with mock.patch.object(S.BANCO, "gravar", lambda doc, d: gravar(doc, d) if doc != "config" else (_ for _ in ()).throw(OSError("sem espaço"))):
            with self.assertRaisesRegex(S.ErroBusca, "^Não consegui restaurar"):
                S.restaurar_versao(nome)
        self.assertEqual(self.lidos(), antes)
        vezes = []

        def so_uma(doc, d):  # nem o que havia volta: o registro conta
            vezes.append(doc)
            if len(vezes) > 1:
                raise OSError("sem espaço")
            gravar(doc, d)
        with mock.patch.object(S.BANCO, "gravar", so_uma), self.assertRaises(S.ErroBusca):
            S.restaurar_versao(nome)
        self.assertTrue(any("não deu para voltar o ofertas.json" in m for m in self.log), self.log[-3:])
        S.restaurar_versao(nome)
        self.assertEqual((S.ler_config()["cep"], S.ler_json(S.PAGOS), S.ler_json(S.BAIXOU)), (CEP, ANTES["pagos.json"], ANTES["baixou.json"]))
        S.zerar()
        self.assertEqual((self.produtos(), S.ler_json(S.PAGOS), S.ler_json(S.OFERTAS)), ([], None, None))


class TrocarTudo(Base):
    def test_um_backup_com_um_pedaco_ruim(self):
        S = self.S
        S.gravar_config({"cep": "2"})
        S.gravar_json(S.GASTOS, ANTES["gastos.json"])
        self.assertTrue(S.share_ok())
        nome = "economia-20260101-000000.zip"
        with zipfile.ZipFile(os.path.join(S.SHARE, nome), "w") as z:
            z.writestr("config.json", json.dumps(CASA))
            z.writestr("pagos.json", '{"cafe')
            z.writestr("comparacoes.json", "[1]")
            z.writestr("baixou.json", json.dumps(ANTES["baixou.json"]))
        S.restaurar_backup(nome)
        self.assertEqual((S.ler_config()["cep"], S.ler_json(S.BAIXOU)), (CEP, ANTES["baixou.json"]))
        self.assertEqual([existe(S, a) for a in (S.PAGOS, S.COMPARACOES, S.GASTOS)], [False] * 3)
        self.assertTrue(any("o pagos.json não abriu" in m for m in self.log))

    def test_o_nome_cortado_no_meio_de_um_emoji(self):
        """Como nos arquivos de antes: sem as metades de emoji, que não têm UTF-8."""
        S = self.S
        S.gravar_config({"cep": "1", "lista": [{"produto": "Bolo \ud83c"}, {"produto": "Bala 🍬"}]})
        self.assertEqual(self.produtos(), ["Bolo ", "Bala 🍬"])
        S.gravar_config({"cep": "1", "lista": [{"produto": "Bolo \udf82"}]}, troca=True)
        self.assertEqual(self.produtos(), ["Bolo "])

    def test_a_copia_do_dia(self):
        S = self.S
        S.gravar_config({"cep": "1"})
        passos = iter([None, None, KeyboardInterrupt])

        def dorme(_):
            p = next(passos)
            if p:
                raise p
        with mock.patch.object(S.time, "sleep", dorme), mock.patch.object(S, "backup_sozinho") as sozinho:
            with mock.patch.object(S.BANCO, "copia_do_dia", side_effect=[OSError("sem espaço"), True]) as copia, self.assertRaises(KeyboardInterrupt):
                S.laco_backup()
        self.assertEqual((copia.call_count, sozinho.call_count), (2, 2), "sem a cópia do dia, o backup da semana segue")
        self.assertTrue(any("sem a cópia do dia" in m for m in self.log))


class Baixar(Base):
    def test_o_banco(self):
        S = self.S
        self.assertEqual(self.pede("GET", "/api/dados/banco"), (409, {"erro": "O banco de dados aparece depois da primeira gravação."}))
        self.antes()
        S.abrir_dados()
        S.gravar_json(S.SEGREDOS, {"google": {"key": "chave-inventada"}})
        st, corpo = self.pede("GET", "/api/dados/banco")
        self.assertEqual((st, corpo[:15]), (200, b"SQLite format 3"))
        self.assertIn(f'filename="economia-{S.hoje_br()}.db"', self.cab["Content-Disposition"])
        self.assertNotIn(b"chave-inventada", corpo)
        self.assertEqual([n for n in os.listdir(S.DATA) if "baixar" in n], [])
        with mock.patch.object(S.administra, "recusa", return_value=(403, S.administra.SO_QUEM["banco"])):
            self.assertEqual(self.pede("GET", "/api/dados/banco"), (403, {"erro": "Só quem administra baixa o banco de dados.", "codigo": "so_adm"}))
        estraga(S, S.CONFIG)
        self.assertEqual(self.pede("GET", "/api/dados/banco"), (503, {"erro": S.NAO_ABRIU_TXT}))
