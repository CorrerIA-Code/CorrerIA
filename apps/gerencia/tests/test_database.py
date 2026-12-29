"""Os dados no SQLite. O database.py tem os testes dele (test_database_module.py); aqui, o que é do GerencIA: a primeira abertura de uma casa da 1.227.0,
as visões, os dados que estragam, a volta de uma versão antiga e o Baixar banco. Tudo inventado."""
import json
import os
import shutil
import time
import unittest
import unittest.mock as mock

from tests.base import Servidor, banco_de, casa_que_ja_usava, esvaziar, importar_servidor

S = importar_servidor()
from shared import safe_files  # noqa: E402
CASA = {
    "schema": 1, "rev": 41, "exemplo": False,
    "bancos": [{"id": "b-azul", "nome": "Banco Azul", "contas": [{"id": "k-ana", "pessoa": "Ana", "cartao": True, "limite": 5000, "fechamento": 3, "vencimento": 10},
                                                                {"id": "k-casa", "cartao": False}]}],
    "categorias": [{"id": "c-mercado", "nome": "Mercado", "tipo": "despesa", "cor": "#62B5FF", "limite": 900}],
    "lancamentos": [{"id": "l1", "tipo": "despesa", "descricao": "Feira de domingo", "valor": 45.9, "data": "2026-12-20", "categoria": "c-mercado", "conta": "k-ana",
                     "cartao": True, "pago": False},
                    {"id": "l2", "tipo": "receita", "descricao": "Salário", "valor": 5000, "data": "2026-12-05", "recorrencia": "r1", "competencia": "2026-12",
                     "conta": "k-casa", "pago": True, "pago_em": "2026-12-05"}],
    "recorrencias": [{"id": "r1", "tipo": "receita", "descricao": "Salário da Ana", "valor": 5000, "dia": 5, "inicio": "2026-01"}],
    "investimentos": [{"id": "i1", "nome": "CDB Azul", "banco": "b-azul", "tipo": "cdb", "indexador": "cdi_pct", "taxa": 100, "valor": 1000, "data_valor": "2026-11-01"}],
    "historico": [{"d": "2026-12-19", "total": 1000, "meu": 1000, "terceiros": 0}, {"d": "2026-12-20", "total": 1001.5, "meu": 1001.5, "terceiros": 0}],
    "horas": [{"id": "h1", "data": "2026-12-18", "horas": 8, "ini": "08:00", "fim": "17:00", "pausa": 60}],
    "beneficios": [{"id": "bn1", "nome": "Sala VIP", "tipo": "contagem", "total": 6, "renova": "ano"}],
    "metas": [], "cofrinhos": [{"id": "cf1", "nome": "Beto", "mov": [{"id": "m1", "data": "2026-12-01", "nome": "Mesada", "valor": 20}]}],
    "financiamentos": [{"id": "f1", "nome": "Carro", "tipo": "carro", "valor": 30000, "juros": 1.2, "juros_em": "mes", "vezes": 36, "primeira": "2026-02-10"}],
    "indices": {"cdi": 12.5}, "ajustes": {"integracao": False},
}
OUTROS = {
    "chat.json": {"mensagens": [{"id": "m1", "papel": "eu", "texto": "Quanto gastei?"}]},
    "emails.json": {"itens": [{"id": "0123456789ab", "estado": "conferir", "de": "banco"}], "vistos": ["a"]},
    "beneficios_achados.json": {"conta:k-ana": {"nome": "Seguro"}},
    "cartoes_uso.json": {"meses": {"2026-12": {"k-ana": {"pct": 1, "pico": 2, "usado": 45.9, "limite": 5000}}}},
    "uso_ia.json": {"days": {"2026-12-20": {"calls": 3, "tokens": 1200, "custo_usd": 0.02}}, "recent": [{"kind": "ler"}]},
    "senhas_pdf.json": {"senhas": [{"senha": "segredo-inventado"}]},
}


def escreve(pasta, nome, d):
    with open(os.path.join(pasta, nome), "w", encoding="utf-8") as f:
        f.write(d if isinstance(d, str) else json.dumps(d))


class Casa(unittest.TestCase):
    def setUp(self):
        self.addCleanup(casa_que_ja_usava, S.DATA_DIR)
        self.limpar()
        S._ARQ_RUIM.update(erro=None, copia=None, procurado=None)
        S.esquecer_volta()

    def limpar(self):
        esvaziar(S.DATA_DIR)
        for nome in ("antes-do-sqlite", "versoes"):
            shutil.rmtree(os.path.join(S.DATA_DIR, nome), ignore_errors=True)
        for nome in os.listdir(S.DATA_DIR):
            if ".ruim-" in nome or nome in OUTROS:
                os.remove(os.path.join(S.DATA_DIR, nome))

    def antiga(self, **mudar):
        """O /data de uma casa da 1.227.0."""
        escreve(S.DATA_DIR, "gerencia.json", dict(CASA, **mudar))
        for nome, d in OUTROS.items():
            escreve(S.DATA_DIR, nome, d)
        S.abrir_banco()

    def ruins(self):
        return [n for n in os.listdir(S.DATA_DIR) if n.startswith("gerencia.db.ruim-")]

    def test_a_primeira_abertura(self):
        self.antiga()
        d = S.ler()
        self.assertEqual((d["rev"], [x["descricao"] for x in d["lancamentos"]], S.dados_aviso()), (41, ["Feira de domingo", "Salário"], {}))
        for k in S.LISTAS:
            self.assertEqual(S.BANCO.ler("dados")[k], CASA[k], k)
        self.assertEqual((S.CHAT.ler()[0]["texto"], S.emails_ler()["vistos"], S.achados_ler(), S.uso_ler()["meses"]["2026-12"]["k-ana"]["usado"]),
                         ("Quanto gastei?", ["a"], {"conta:k-ana": {"nome": "Seguro"}}, 45.9))
        self.assertEqual(sorted(os.listdir(os.path.join(S.DATA_DIR, "antes-do-sqlite"))),
                         ["beneficios_achados.json", "cartoes_uso.json", "chat.json", "emails.json", "gerencia.json", "uso_ia.json"])
        self.assertTrue(os.path.exists(S.SENHAS_ARQ), "as senhas dos PDFs ficam onde estavam")
        self.assertNotIn(b"segredo-inventado", S.BANCO.baixar())

    def test_as_visoes(self):
        self.antiga()
        with S.BANCO._abrir() as c:
            tudo = {v: c.execute(f"SELECT * FROM {v}").fetchall() for v in S.VISOES}
        self.assertEqual(tudo["v_lancamentos"], [
            ("l1", "2026-12-20", "despesa", "Feira de domingo", 45.9, "Mercado", "Banco Azul · Ana", 1, 0, None, None, None, None, None, None),
            ("l2", "2026-12-05", "receita", "Salário", 5000, None, "Banco Azul", None, 1, "2026-12-05", "2026-12", "Salário da Ana", None, None, None)])
        self.assertEqual(tudo["v_contas"], [("k-ana", "Banco Azul", "Ana", 1, 5000, 3, 10), ("k-casa", "Banco Azul", None, 0, None, None, None)])
        self.assertEqual((tudo["v_investimentos"][0][:4], tudo["v_patrimonio"][1], tudo["v_cofrinhos"], tudo["v_uso_ia"][0][:3]),
                         (("i1", "CDB Azul", "cdb", "Banco Azul"), ("2026-12-20", 1001.5, 1001.5, 0), [("Beto", "2026-12-01", "Mesada", 20)], ("2026-12-20", 3, 1200)))
        self.assertEqual({v for v, linhas in tudo.items() if not linhas}, set(), "nenhuma visão vazia")

    def test_gravar_mexe_so_no_que_mudou(self):
        self.antiga()
        d = S.ler()
        S.salvar(d, versao=False)
        d["lancamentos"][0]["valor"] = 50
        with mock.patch.object(S.BANCO, "_por", side_effect=S.BANCO._por) as por:
            S.salvar(d, versao=False)
        self.assertEqual(por.call_count, 1)
        self.assertEqual(S.ler()["lancamentos"][0]["valor"], 50)

    def test_nao_passou_e_a_tela_avisa(self):
        with mock.patch.object(S.BANCO, "_conferir_igual", side_effect=ValueError("diferente")):
            self.antiga()
        self.assertEqual((S.dados_aviso(), S.ler()["rev"]), ({"sem_banco": True}, 41))
        S.salvar(S.ler(), versao=False)
        safe_files.gravar(S.VOLTOU_ARQ, '{"em": "2026-12-20T10:00:00"}')
        self.assertEqual(S.dados_aviso(), {"sem_banco": True, "voltou": "2026-12-20T10:00:00"})
        self.assertTrue(os.path.exists(os.path.join(S.DATA_DIR, "gerencia.json")))

    def test_o_banco_estraga_e_so_ha_a_copia_do_dia(self):
        self.antiga()
        S.copia_do_dia()
        safe_files.gravar(S.BANCO.arquivo, "o cartão com defeito")
        d = S.ler()
        self.assertEqual((len(d["lancamentos"]), S.CHAT.ler()[0]["texto"], len(self.ruins())), (2, "Quanto gastei?", 1))
        self.assertGreater(d["rev"], 10 ** 9)
        self.assertTrue(S.dados_aviso()["voltou"])

    def test_a_copia_do_dia_que_nao_serve(self):
        self.antiga()
        S.copia_do_dia()
        safe_files.gravar(S.BANCO.arquivo, "o cartão com defeito")
        with mock.patch.object(S.BANCO, "refazer", side_effect=OSError("sem espaço")):
            self.assertEqual((S.ler()["lancamentos"], S.dados_aviso()), ([], {"nao_abriu": True}))
        with mock.patch.object(S.BANCO, "copia_do_dia", side_effect=OSError("sem espaço")):
            S.copia_do_dia()  # só conta no registro

    def test_ao_ligar_um_pedaco_estragado_e_refeito(self):
        self.antiga()
        real, vezes = S.BANCO.conferir, iter(["página 9 com defeito"])
        with mock.patch.object(S.BANCO, "conferir", side_effect=lambda arq=None: next(vezes, None) or real(arq)):
            S.abrir_banco()
        self.assertEqual((len(S.ler()["lancamentos"]), S.dados_aviso(), len(self.ruins())), (2, {}, 1))

    def test_quem_usou_uma_versao_antiga(self):
        self.antiga()
        escreve(S.DATA_DIR, "gerencia.json", S.vazio())
        # mais novo que o banco, e com mais categorias prontas do que a casa tem de tudo: ainda é uma casa vazia
        depois = time.time() + 60
        os.utime(os.path.join(S.DATA_DIR, "gerencia.json"), (depois, depois))
        self.assertGreater(S.BANCO._quantos(S.vazio()), S.BANCO._quantos(CASA))
        S.BANCO.esquecer()  # o app reiniciou
        S.abrir_banco()
        self.assertEqual((len(S.ler()["lancamentos"]), [v["motivo"] for v in S.listar_versoes()]), (2, ["ficou-de-fora"]))

    def test_a_casa_mexida_na_versao_antiga_toma_o_lugar(self):
        self.antiga()
        escreve(S.DATA_DIR, "gerencia.json", dict(CASA, lancamentos=[*CASA["lancamentos"], dict(CASA["lancamentos"][0], id="novo1", descricao="Feira de sábado")]))
        depois = time.time() + 60
        os.utime(os.path.join(S.DATA_DIR, "gerencia.json"), (depois, depois))
        S.BANCO.esquecer()
        S.abrir_banco()
        self.assertEqual((len(S.ler()["lancamentos"]), [v["motivo"] for v in S.listar_versoes()]), (3, ["ficou-de-fora"]))

    def test_sem_nada_gravado_nao_ha_o_que_baixar(self):
        with self.assertRaisesRegex(ValueError, "depois da primeira gravação"):
            S.BANCO.baixar()

    def test_a_versao_que_nao_abre_nao_e_guardada(self):
        self.antiga()
        with mock.patch.object(S.BANCO, "texto", side_effect=ValueError("estragou")):
            self.assertIsNone(S.guardar_versao("teste", forcar=True))
        self.assertEqual(S.listar_versoes(), [])


class PelaRede(unittest.TestCase):
    def test_baixar_o_banco(self):
        s = Servidor(env={"CASA_NOVA": "1"})
        self.addCleanup(s.parar)
        d = s.get("/api/state")[2]
        s.put("/api/state", dict(d, lancamentos=CASA["lancamentos"]))
        st, cab, dado = s.get("/api/export/banco")
        self.assertEqual((st, dado[:15]), (200, b"SQLite format 3"))
        self.assertRegex(cab["Content-Disposition"], r'gerencia-[\d-]+\.db')
        self.assertEqual(len(banco_de(s.dirs["data"]).ler("dados")["lancamentos"]), 2)

    def test_so_quem_administra(self):
        with mock.patch.object(S, "DEV", False):
            self.assertEqual(S.admin_only.recusa(lambda c: [{"id": "u-beto", "group_ids": []}], "u-beto", "banco", False)[1], "Só quem administra baixa o banco de dados.")


if __name__ == "__main__":
    unittest.main()
