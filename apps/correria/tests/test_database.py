"""As conversas, as rondas e o Uso da IA no banco SQLite (correria.db). O módulo tem o teste dele (test_database_module.py, igual nos apps em Python);
aqui, o que é do CorrerIA: o que muda de lugar e o que continua em arquivo, a volta quando o banco estraga, e o Baixar banco."""
import base64
import contextlib
import io
import json
import os
import sqlite3
import time
import unittest
import urllib.error
import urllib.request
import zipfile
import unittest.mock as mock

from tests import base as T
from tests import test_data_panel as TD
from tests.base import diz_quem_administra, remover
from tests.test_rounds import Base, S

CHAVE = "token-inventado-1234"
ANTES = {
    "conversas.json": {"tela": {"u-ana": {"atual": "c1", "lista": [{"id": "c1", "titulo": "Gastos", "criada": "2026-12-01T10:00:00", "atualizada": "2026-12-01T10:05:00",
                                                                   "mensagens": [{"papel": "eu", "texto": "Quanto gastei?", "em": "2026-12-01T10:00:00"}, {"papel": "ia", "texto": "R$ 10,00", "em": "2026-12-01T10:05:00"}]}]}},
                       "conversas": {"numero-da-ana": [{"papel": "eu", "texto": "oi", "em": "2026-12-02T08:00:00"}]}, "vistas": ["wamid.1"],
                       "registro": [{"em": "2026-12-02T08:00:00", "tipo": "recebida", "quem": "Ana", "texto": "oi", "app": "", "canal": "whatsapp"}]},
    "rondas.json": {"historico": [{"ronda": "casa", "onde": "Sala", "em": "2026-12-03T10:00:00", "pessoa": "Ana", "perguntas": 3}], "avisado": "2026-12-03"},
    "rondas_minhas.json": {"rondas": {"garagem": {"nome": "Garagem", "etapas": [{"de": "casa.item_novo"}]}}},
    "ronda_pulos.json": {"casa": {"Sala": "2026-12-04T10:00:00"}},
    "uso_ia.json": {"dias": {"2026-12-05": {"chamadas": 2, "tokens": 900, "segundos": 3.5}}, "ultimas": [{"em": "2026-12-05T10:00:00", "tipo": "conversa", "res": "ok"}]},
    "custo_ia.json": {"dias": {"2026-12-05": {"conversa": {"ia": "claude", "chamadas": 2, "entrada": 800, "saida": 100, "usd": 0.01}}}},
}


class BaseBanco(Base):
    limpar = TD.TestArquivoEstragado.limpar
    caminho = TD.TestArquivoEstragado.caminho
    versao = TD.TestArquivoEstragado.versao

    def setUp(self):
        super().setUp()
        self.limpar()
        self.addCleanup(self.limpar)
        self.addCleanup(T.apagar_pasta, S.BANCO.antes)
        S._versao_auto["t"] = time.time()
        diz_quem_administra(self, S)

    def antiga(self, fora=()):
        """A casa como estava numa versão de antes: os arquivos JSON, sem banco."""
        for nome, d in ANTES.items():
            if nome not in fora:
                with open(self.caminho(nome), "w", encoding="utf-8") as f:
                    json.dump(d, f)

    def destruir(self):
        with open(S.BANCO.arquivo, "wb") as f:
            f.write(b"o cartao com defeito " * 40)

    def baixar(self, caminho="/api/dados/banco"):
        try:
            with urllib.request.urlopen(urllib.request.Request(self.url + caminho, headers=self.CAB), timeout=10) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), json.loads(e.read())


class TestPassagem(BaseBanco):
    def test_os_arquivos_de_antes_passam_na_primeira_abertura(self):
        S.salvar_config({"numero_id": "123456", "token": CHAVE})
        self.antiga()
        S.abrir_dados()
        for nome, d in ANTES.items():
            self.assertEqual(json.loads(S.BANCO.texto(S.DO_BANCO[nome])), d, nome)
            self.assertEqual((os.path.exists(self.caminho(nome)), os.path.exists(os.path.join(S.BANCO.antes, nome))), (False, True), nome)
        self.assertEqual((S.ler_conversas()["registro"][0]["texto"], S.historico_rondas()[0]["onde"], S.USO.ler()["dias"]["2026-12-05"]["chamadas"], S.CUSTOS._ler(S.CUSTOS.arq)["dias"].keys()),
                         ("oi", "Sala", 2, ANTES["custo_ia.json"]["dias"].keys()))
        # as configurações, com as chaves, continuam no arquivo: o banco, que se baixa, não as tem
        self.assertTrue(os.path.exists(S.CONFIG_ARQ))
        with open(S.BANCO.arquivo, "rb") as f:
            self.assertNotIn(CHAVE.encode(), f.read())

    def test_o_disco_cheio_deixa_nos_arquivos(self):
        self.antiga()
        with mock.patch.object(S.BANCO, "_criar", side_effect=OSError(28, "No space left on device")):
            S.abrir_dados()
            self.assertEqual(self.j("/api/estado")[1]["sem_banco"], True)
            S.registrar("recebida", "Ana", "nova")
        self.assertEqual([x["texto"] for x in json.loads(T.lido(S.CONVERSAS_ARQ))["registro"]], ["nova", "oi"])
        S.BANCO.esquecer()  # reiniciou, com espaço
        S.abrir_dados()
        self.assertEqual((self.j("/api/estado")[1]["sem_banco"], [x["texto"] for x in S.ler_conversas()["registro"]], S.NAO_ABRIRAM), (False, ["nova", "oi"], set()))

    def test_as_visoes_abrem(self):
        self.antiga()
        S.abrir_dados()
        with contextlib.closing(sqlite3.connect(S.BANCO.arquivo)) as c:
            c.row_factory = sqlite3.Row
            tudo = {v: [dict(r) for r in c.execute(f"SELECT * FROM {v}")] for v in S.VISOES}
        self.assertEqual(tudo["v_conversas"], [{"quem": "u-ana", "conversa": "c1", "titulo": "Gastos", "criada_em": "2026-12-01T10:00:00", "mudou_em": "2026-12-01T10:05:00", "mensagens": 2}])
        self.assertEqual([(x["papel"], x["texto"]) for x in tudo["v_mensagens"]], [("eu", "Quanto gastei?"), ("ia", "R$ 10,00")])
        self.assertEqual(tudo["v_mensagens_do_whatsapp"], [{"numero": "numero-da-ana", "papel": "eu", "texto": "oi", "em": "2026-12-02T08:00:00"}])
        self.assertEqual((tudo["v_registro"][0]["quem"], tudo["v_rondas"][0]["comodo"], tudo["v_uso_ia"][0]["pedidos"]), ("Ana", "Sala", 2))
        self.assertEqual(tudo["v_custo_ia"], [{"dia": "2026-12-05", "tipo": "conversa", "ia": "claude", "pedidos": 2, "tokens_de_ida": 800, "tokens_de_volta": 100, "custo_dolar": 0.01}])

    def test_quem_usou_uma_versao_antiga(self):
        """O conversas.json de uma versão antiga, mais novo, vale; o que estava no banco vai para as Versões anteriores."""
        self.antiga()
        S.abrir_dados()
        novo = json.loads(json.dumps(ANTES["conversas.json"]))
        novo["registro"].insert(0, {"em": "2026-12-06T08:00:00", "tipo": "recebida", "quem": "Ana", "texto": "na antiga"})
        with open(S.CONVERSAS_ARQ, "w", encoding="utf-8") as f:
            json.dump(novo, f)
        os.utime(S.CONVERSAS_ARQ, (time.time() + 60,) * 2)
        S.BANCO.esquecer()
        S.abrir_dados()
        self.assertEqual([x["texto"] for x in S.ler_conversas()["registro"]], ["na antiga", "oi"])
        v = S.copias.listar(S.VERSOES_DIR)
        self.assertEqual([x["motivo"] for x in v], ["de quando o CorrerIA estava numa versão antiga"])
        guardado = S.copias.abrir(S.VERSOES_DIR, v[0]["nome"])
        self.assertEqual(json.loads(S.copias.um_arquivo(guardado, "conversas.json")), ANTES["conversas.json"])
        self.assertEqual(json.loads(S.copias.um_arquivo(guardado, "rondas.json")), ANTES["rondas.json"])


class TestEstragou(BaseBanco):
    def setUp(self):
        super().setUp()
        S.salvar_config({"cor": "verde"})
        self.antiga()
        S.abrir_dados()

    def texto(self, nome):
        return json.loads(S.BANCO.texto(S.DO_BANCO[nome]))

    def test_o_banco_inteiro_volta_da_versao(self):
        self.versao("2026-12-22-221000")
        S.registrar("recebida", "Ana", "depois")
        self.destruir()
        self.assertEqual(S.ler_conversas()["registro"][0]["texto"], "oi")
        self.assertEqual({n: self.texto(n) for n in ANTES}, ANTES, "todos voltam, não só o que foi pedido")
        self.assertEqual((S.NAO_ABRIRAM, S.ler_config()["cor"], len(T.ruins(S, "conversas.json"))), (set(), "verde", 1))
        self.assertEqual(self.j("/api/estado")[1]["dados"], {"voltou": "2026-12-22T22:10:00", "de": "dos dados"})

    def test_a_copia_do_dia_mais_nova_que_a_versao(self):
        self.versao("2026-12-22-221000")
        S.registrar("recebida", "Ana", "depois")
        self.assertTrue(S.BANCO.copia_do_dia())
        self.destruir()
        self.assertEqual([x["texto"] for x in S.ler_conversas()["registro"]], ["depois", "oi"])
        self.assertEqual(S.dados_aviso()["voltou"][:13], S.datetime.fromtimestamp(os.path.getmtime(S.BANCO.copia)).isoformat()[:13])

    def test_so_o_ruim_volta_e_os_outros_ficam_como_estao(self):
        self.versao("2026-12-22-221000")
        S.registrar("recebida", "Ana", "depois")
        T.estragar(S, "rondas.json")
        self.assertEqual(S.historico_rondas()[0]["onde"], "Sala")
        self.assertEqual([x["texto"] for x in S.ler_conversas()["registro"]], ["depois", "oi"])
        self.assertEqual(S.dados_aviso(), {"voltou": "2026-12-22T22:10:00", "de": S.DE_QUE.get("rondas.json", "dos dados")})

    def test_sem_nada_bom_so_as_contas_recomecam(self):
        T.estragar(S, "uso_ia.json")
        self.assertEqual((S.USO.ler(), S.NAO_ABRIRAM, self.texto("rondas.json")), ({}, set(), ANTES["rondas.json"]))
        T.estragar(S, "conversas.json")
        for _ in range(3):
            self.assertEqual(S.ler_json(S.CONVERSAS_ARQ), {})
            S.USO.registrar("conversa", 10, 10)  # os outros seguem gravando no mesmo banco
        self.assertEqual((S.NAO_ABRIRAM, S.USO.resumo()["hoje"]["chamadas"]), ({"conversas.json"}, 3))
        self.assertLessEqual(len(T.ruins(S, "conversas.json")), 2, "uma cópia para cada defeito, e não uma por leitura")
        self.assertEqual(self.baixar()[0], 400, "o que não abre não se baixa como se estivesse inteiro")

    def test_importar_e_comecar_do_zero_com_o_banco_ruim(self):
        zip_ = S.exportar_zip()
        self.destruir()
        self.assertEqual((S.ler_json(S.CONVERSAS_ARQ), "conversas.json" in S.NAO_ABRIRAM), ({}, True))
        self.assertEqual(self.j("/api/dados/importar", {"zip": base64.b64encode(zip_).decode()})[0], 200)
        self.assertEqual(({n: self.texto(n) for n in ANTES}, S.NAO_ABRIRAM), (ANTES, set()))
        T.apagar_pasta(S.VERSOES_DIR)
        self.destruir()
        S.ler_conversas()
        self.assertEqual(self.j("/api/dados/zerar", {"confirmar": True})[0], 200)
        self.assertEqual((S.ler_conversas()["registro"], S.historico_rondas(), S.BANCO.conferir(), S.NAO_ABRIRAM, S.ler_config()["cor"]), ([], [], "", set(), "verde"))

    def test_estragou_depois_da_ultima_leitura(self):
        """A gravação que acha o banco ruim: ele volta da versão, e a gravação entra."""
        self.versao("2026-12-22-221000")
        S.BANCO.ler("rondas")
        self.destruir()
        S._gravar(S.PULOS_ARQ, {"casa": {"": "2026-12-07T10:00:00"}})
        self.assertEqual((self.texto("ronda_pulos.json"), self.texto("conversas.json")), ({"casa": {"": "2026-12-07T10:00:00"}}, ANTES["conversas.json"]))
        T.apagar_pasta(S.VERSOES_DIR)
        self.destruir()
        with self.assertRaises(S.copias.ErroDados):
            S._gravar(S.PULOS_ARQ, {})
        with self.assertRaises(OSError):
            S._guardar_conta(S.USO.arquivo, {})
        S.contar_uso("conversa", 10, 10)  # a conta que não grava não tira a resposta

    def test_ao_ligar_um_defeito_que_ainda_deixa_ler(self):
        with mock.patch.object(S.BANCO, "conferir", side_effect=["página 9 com defeito", "", "", ""]):
            S.abrir_dados()
        self.assertEqual(({n: self.texto(n) for n in ANTES}, S.dados_aviso(), len(T.ruins(S, "conversas.json"))), (ANTES, {}, 1), "nada se perdeu")
        with mock.patch.object(S.BANCO, "conferir", side_effect=OSError("ocupado")), mock.patch.object(S.BANCO, "refazer") as refazer:
            S.abrir_dados()
        self.assertFalse(refazer.called, "não deu para olhar: nada é refeito")

    def test_sem_espaco_para_refazer(self):
        self.versao("2026-12-22-221000")
        self.destruir()
        with mock.patch.object(S.BANCO, "refazer", side_effect=OSError(28, "No space left on device")):
            self.assertEqual(S.ler_json(S.CONVERSAS_ARQ), {})
        self.assertEqual((S.dados_aviso(), "conversas.json" in S.NAO_ABRIRAM), ({"nao_abriu": True}, True))

    def test_o_cartao_que_nao_leu(self):
        with mock.patch.object(S.BANCO, "_montar", side_effect=OSError(5, "Input/output error")):
            self.assertEqual(S.ler_json(S.CONVERSAS_ARQ), {})
        self.assertEqual((S.ler_conversas()["registro"][0]["texto"], T.ruins(S, "conversas.json"), S.NAO_ABRIRAM), ("oi", [], set()))


class TestBaixar(BaseBanco):
    def test_o_banco_de_dados_para_quem_administra(self):
        self.assertEqual(self.baixar()[0], 400, "uma casa sem nada guardado")
        S.salvar_config({"token": CHAVE, "numero_id": "123456"})
        self.antiga()
        S.abrir_dados()
        st, cab, corpo = self.baixar()
        self.assertEqual((st, cab["Content-Type"], corpo[:15]), (200, "application/vnd.sqlite3", b"SQLite format 3"))
        self.assertRegex(cab["Content-Disposition"], r'^attachment; filename="correria-\d{4}-\d\d-\d\d\.db"$')
        self.assertNotIn(CHAVE.encode(), corpo)
        arq = os.path.join(S.DATA_DIR, "baixado.db")
        self.addCleanup(remover, arq)
        with open(arq, "wb") as f:
            f.write(corpo)
        with contextlib.closing(sqlite3.connect(arq)) as c:
            self.assertEqual(c.execute("SELECT texto FROM v_registro").fetchall(), [("oi",)])
        self.assertFalse(os.path.exists(self.caminho("correria-baixar.db")))
        self.CAB = {"X-Remote-User-Id": "u-beto", "X-Remote-User-Display-Name": "Beto Exemplo"}
        self.assertEqual((self.baixar()[0], self.baixar()[2]), (403, {"erro": "Só quem administra baixa o banco de dados."}))

    def test_o_exportar_continua_igual(self):
        """O .zip leva os mesmos arquivos de antes, e um de antes do banco entra."""
        self.antiga()
        with zipfile.ZipFile(io.BytesIO(S.exportar_zip())) as z:
            nomes, dentro = set(z.namelist()), {n: json.loads(z.read(n)) for n in ANTES}
        self.assertEqual((nomes - {"config.json"}, dentro), ({*ANTES, "correria.json"}, ANTES))


if __name__ == "__main__":
    unittest.main()
