"""A continuação do que a casa já viu. As coleções vêm do TMDB e do IGDB de mentira do support.py e a casa é inventada (Ana e Beto); hoje é 24/11/2026."""
import json
import unittest
from datetime import datetime
import unittest.mock as mock

from tests import support
from tests.support import S, pedir

from services import sagas as SG  # noqa: E402

ANA, BETO = "person.ana", "person.beto"
HOJE = "2026-11-24"
VIAGEM, TORRE = {"id": 301, "nome": "Coleção A Grande Viagem", "capa": ""}, {"id": 501, "nome": "Saga da Torre", "capa": ""}


def filme(i, tmdb, nome="A Grande Viagem", **k):
    return dict({"id": f"t0000f{i:03d}", "tipo": "filme", "tmdb": tmdb, "nome": nome, "situacao": "visto", "quem": [], "criado": "2026-11-01T10:00:00", "atualizado": "2026-11-01T10:00:00",
                 "colecao": VIAGEM, "data": "2020-01-01"}, **k)


def jogo(i, igdb, nome="Torre do Relógio", **k):
    return dict(filme(i, None, nome), **dict({"id": f"t0000b{i:03d}", "tipo": "jogo", "igdb": igdb, "colecao": TORRE}, **k))


def parte(n, data, nome=None):
    return {"id": n, "nome": nome or f"Parte {n}", "data": data, "capa": ""}


def col(*itens, nome="Coleção A Grande Viagem"):
    return {"em": "2026-11-24T10:00:00", "tentativa": "", "nome": nome, "itens": list(itens)}


class AConta(unittest.TestCase):
    """O que é continuação, sem servidor nenhum."""

    def nomes(self, titulos, colecoes, fora=()):
        return [x["nome"] for x in SG.novas([S.R.limpar_dados({"titulos": [t]})["titulos"][0] for t in titulos], list(fora), colecoes, HOJE)]

    def test_a_parte_depois_da_ultima_vista(self):
        c = {"filme:301": col(parte(1, "2019-01-01"), parte(2, "2021-01-01"), parte(3, "2026-02-01"), parte(4, "2027-03-12"))}
        self.assertEqual(self.nomes([filme(1, 1)], c), ["Parte 3", "Parte 4"], "a de 2021 é velha: já não é novidade")
        self.assertEqual(self.nomes([filme(1, 1), filme(2, 3)], c), ["Parte 4"], "conta da última que a casa viu")
        self.assertEqual(self.nomes([filme(1, 4)], c), [])

    def test_a_que_ja_esta_na_lista_nao_conta(self):
        c = {"filme:301": col(parte(1, "2019-01-01"), parte(4, "2027-03-12"))}
        for sit in ("quero", "visto"):
            self.assertEqual(self.nomes([filme(1, 1), filme(2, 4, situacao=sit)], c), [])

    def test_so_o_que_a_casa_viu_e_acompanha(self):
        c = {"filme:301": col(parte(1, "2019-01-01"), parte(4, "2027-03-12"))}
        self.assertEqual(self.nomes([filme(1, 1, situacao="quero")], c), [], "quer ver não é já viu")
        self.assertEqual(self.nomes([filme(1, 1, colecao=None)], c), [])
        self.assertEqual(self.nomes([filme(1, 1)], c, [{"tipo": "filme", "id": 301, "nome": ""}]), [])
        self.assertEqual(self.nomes([filme(1, 1)], c, [{"tipo": "jogo", "id": 301, "nome": ""}]), ["Parte 4"], "o mesmo número, de jogos, é outra saga")

    def test_sem_a_data_de_nenhuma_vista_nao_adivinha(self):
        self.assertEqual(self.nomes([filme(1, 99, data="")], {"filme:301": col(parte(4, "2027-03-12"))}), [])
        self.assertEqual(self.nomes([filme(1, 99, data="2020-01-01")], {"filme:301": col(parte(4, "2027-03-12"))}), ["Parte 4"], "vale a data do título, fora da coleção")

    def test_de_quem_viu(self):
        c = {"filme:301": col(parte(1, "2019-01-01"), parte(2, "2020-01-01"), parte(4, "2027-03-12"))}
        ver = lambda *ts: SG.novas([S.R.limpar_dados({"titulos": [t]})["titulos"][0] for t in ts], [], c, HOJE)[0]["viu"]  # noqa: E731
        self.assertEqual(ver(filme(1, 1, quem=[ANA]), filme(2, 2, quem=[ANA, BETO])), [ANA, BETO])
        self.assertEqual(ver(filme(1, 1, quem=[ANA]), filme(2, 2)), [], "um deles é de todos")

    def test_as_frases(self):
        self.assertEqual([SG.linha({"data": d}, HOJE) for d in (HOJE, "2027-03-12", "2026-02-01")], ["sai hoje", "sai em 12/03/2027", "saiu em 01/02/2026"])
        x = SG.texto([parte(i, "2027-03-12") for i in range(1, 10)], HOJE)
        self.assertEqual((x["title"], x["message"].split("\n")[0], x["message"].split("\n")[-1]), ("🎬 Continuação do que vocês já viram", "Parte 1: sai em 12/03/2027", "e mais 3"))

    def test_o_arquivo_estragado_nao_derruba(self):
        self.assertEqual(SG.limpar(None), {"colecoes": {}, "avisados": {}})
        m = SG.limpar({"colecoes": {"filme:1": {"nome": 3, "itens": ["x", {"id": "a"}, parte(1, HOJE)]}, "filme:2": 3, "filme:3": {"itens": 1}}, "avisados": {"filme:9": "ontem", "filme:8": HOJE}})
        self.assertEqual((list(m["colecoes"]), [i["id"] for i in m["colecoes"]["filme:1"]["itens"]], m["avisados"]), (["filme:1"], [1], {"filme:8": HOJE}))
        self.assertEqual(S.R.limpar_sagas_fora([1, {"tipo": "livro", "id": 1}, {"tipo": "filme", "id": 0}, {"tipo": "filme", "id": 3, "nome": " A  B "}, {"tipo": "filme", "id": 3, "nome": "C"}]),
                         [{"tipo": "filme", "id": 3, "nome": "C"}])
        self.assertEqual(S.R.limpar_sagas_fora("x"), [])


class Base(unittest.TestCase):
    def setUp(self):
        support.limpar()
        support.fixar_hoje(self)
        S.guardar_chave(support.CHAVE)
        S.guardar_igdb(support.IGDB_ID, support.IGDB_SEGREDO)
        self.avisos = []
        pessoas = [{"id": ANA, "nome": "Ana", "celulares": ["notify.mobile_app_ana"]}, {"id": BETO, "nome": "Beto", "celulares": ["notify.mobile_app_beto"]}]
        for nome, f in (("pessoas", lambda: pessoas), ("enviar", lambda cels, texto, tag, caminho, canal: self.avisos.append((cels[0], texto["message"], tag, canal)) or len(cels))):
            p = mock.patch.object(S.AVISOS, nome, f)
            p.start()
            self.addCleanup(p.stop)

    def casa(self, *titulos, **ajustes):
        d = S.ler()
        d["titulos"] = list(titulos)
        d["ajustes"].update(dict({"sagas": True, "quem": True}, **ajustes))
        with S.TRAVA:
            S.salvar_titulos(S.R.limpar_dados(d))

    def volta(self, quando="2026-11-24T08:00:00"):
        return S.sagas_volta(datetime.fromisoformat(quando))

    def nomes(self):
        return [x["nome"] for x in S.estado()["sagas"]]


class ALeitura(Base):
    def test_le_as_duas_fontes_e_mostra(self):
        self.casa(filme(1, 101), jogo(1, 701))
        self.assertEqual(self.nomes(), [], "nada antes da primeira leitura")
        rev = S.ler()["rev"]
        self.assertEqual(self.volta(), 0)
        xs = S.estado()["sagas"]
        self.assertIn("Torre do Relógio 3", [x["nome"] for x in xs])
        t = next(x for x in xs if x["nome"] == "Torre do Relógio 3")
        self.assertEqual((t["tipo"], t["id"], t["data"], t["col"]), ("jogo", 703, "2027-03-01", 501))
        self.assertGreater(S.ler()["rev"], rev, "as telas abertas ficam sabendo")
        rev = S.ler()["rev"]
        with mock.patch.object(S, "colecao_de", side_effect=AssertionError("não lê de novo na mesma semana")):
            self.volta("2026-11-30T08:00:00")
        self.assertEqual(S.ler()["rev"], rev)

    def test_le_de_novo_depois_de_uma_semana_e_a_falha_guarda_a_anterior(self):
        self.casa(filme(1, 101))
        with mock.patch.object(S, "colecao_de", return_value={"nome": "A Saga", "itens": [{"tmdb": 101, "nome": "Um", "data": "2020-01-01"}, {"tmdb": 9, "nome": "Dois", "data": "2027-03-12"}, {"tmdb": 10, "nome": "Sem data", "data": ""}]}) as f:
            self.volta()
            self.assertEqual(self.nomes(), ["Dois"])
            self.volta("2026-12-01T08:00:00")
            self.assertEqual(f.call_count, 2)
        with mock.patch.object(S, "colecao_de", side_effect=S.T.ErroTMDB("sem internet")) as f:
            self.volta("2026-12-08T09:00:00")
            self.volta("2026-12-08T10:00:00")
            self.assertEqual((f.call_count, self.nomes()), (1, ["Dois"]), "não insiste antes de 6 horas, e a de antes vale")
            self.volta("2026-12-08T16:00:00")
            self.assertEqual(f.call_count, 2)

    def test_desligada_nao_le_nem_mostra(self):
        self.casa(filme(1, 101), sagas=False)
        with mock.patch.object(S, "colecao_de", side_effect=AssertionError("desligada")):
            self.assertEqual(self.volta(), 0)
        self.assertEqual(self.nomes(), [])

    def test_ligar_le_na_hora(self):
        self.casa(filme(1, 101), sagas=False)
        with mock.patch.object(S, "sagas_volta") as f:
            S.mudar_ajustes({"sagas": True})
            for t in S.threading.enumerate():
                if t is not S.threading.current_thread() and t._target is S.sagas_ja:
                    t.join(5)
            f.assert_called_once_with()
            S.mudar_ajustes({"sai_aviso": True})
            f.assert_called_once_with()
        with mock.patch.object(S, "sagas_volta", side_effect=RuntimeError("x")):
            S.sagas_ja()  # não derruba nada

    def test_quinze_por_vez(self):
        self.casa(*[filme(i, 1000 + i, colecao={"id": 400 + i, "nome": f"Saga {i}", "capa": ""}) for i in range(20)])
        with mock.patch.object(S, "colecao_de", return_value={"nome": "S", "itens": []}) as f:
            self.volta()
            self.assertEqual(f.call_count, 15)
            self.volta()
            self.assertEqual(f.call_count, 20)
        self.casa(filme(1, 1001, colecao={"id": 401, "nome": "Saga 1", "capa": ""}))
        with mock.patch.object(S, "colecao_de", return_value={"nome": "S", "itens": []}):
            self.volta("2026-12-02T08:00:00")
        self.assertEqual(list(S.sagas_ler()["colecoes"]), ["filme:401"], "a coleção que saiu da lista sai do arquivo")


class OAviso(Base):
    def le(self, *partes, quando="2026-11-24T08:00:00"):
        itens = [{"tmdb": 101, "nome": "Um", "data": "2020-01-01"}] + [{"tmdb": n, "nome": f"Parte {n}", "data": d} for n, d in partes]
        with mock.patch.object(S, "colecao_de", return_value={"nome": "A Saga", "itens": itens}):
            return self.volta(quando)

    def test_so_a_parte_nova_uma_vez_e_a_quem_viu(self):
        self.casa(filme(1, 101, quem=[ANA]), sai_aviso=True, sai_para=[ANA, BETO], sai_hora="10:00")
        self.assertEqual(self.le((9, "2027-03-12"), quando="2026-11-24T10:05:00"), 0, "o que já existia quando ligou não avisa")
        self.assertEqual(self.le((9, "2027-03-12"), (10, "2028-05-01"), quando="2026-12-01T10:05:00"), 1)
        self.assertEqual(self.avisos, [("notify.mobile_app_ana", "Parte 10: sai em 01/05/2028", "odisseia-sagas", "O que sai hoje")])
        self.assertEqual(self.volta("2026-12-02T10:05:00"), 0, "uma vez só")

    def test_espera_o_horario_e_o_aviso_ligado(self):
        self.casa(filme(1, 101), sai_aviso=False, sai_para=[ANA], sai_hora="10:00")
        self.le()
        self.assertEqual(self.le((9, "2027-03-12"), quando="2026-12-01T10:05:00"), 0, "sem o Avisar no celular")
        S.mudar_ajustes({"sai_aviso": True})
        self.assertEqual(self.volta("2026-12-01T09:00:00"), 0, "antes do Horário")
        self.assertEqual(self.volta("2026-12-01T23:00:00"), 0, "de noite, espera o dia seguinte")
        with mock.patch.object(S.AVISOS, "pessoas", side_effect=ValueError("reiniciando")):
            self.assertEqual(self.volta("2026-12-02T10:05:00"), 0)
        with mock.patch.object(S.AVISOS, "enviar", return_value=0):
            self.assertEqual(self.volta("2026-12-02T10:10:00"), 0)
        self.assertEqual(self.volta("2026-12-02T10:20:00"), 1, "e tenta de novo na próxima passada")

    def test_a_que_ja_saiu_nao_avisa(self):
        self.casa(filme(1, 101), sai_aviso=True, sai_para=[ANA], sai_hora="10:00")
        self.le()
        self.assertEqual(self.le((9, "2026-02-01"), quando="2026-12-01T10:05:00"), 0)
        self.assertEqual(self.nomes(), ["Parte 9"], "mas aparece no Agora")


class ParaDeAcompanhar(Base):
    def setUp(self):
        super().setUp()
        self.casa(filme(1, 101))
        with mock.patch.object(S, "colecao_de", return_value={"nome": "A Grande Viagem", "itens": [{"tmdb": 101, "nome": "Um", "data": "2020-01-01"}, {"tmdb": 9, "nome": "Dois", "data": "2026-11-20"}]}):
            self.volta()

    def test_parar_e_voltar(self):
        x = S.sagas_mudar({"acao": "parar", "tipo": "filme", "id": 301})
        self.assertEqual((x["sagas"], x["ajustes"]["sagas_fora"]), ([], [{"tipo": "filme", "id": 301, "nome": "Coleção A Grande Viagem"}]))
        x = S.sagas_mudar({"acao": "voltar", "tipo": "filme", "id": 301})
        self.assertEqual(([s["nome"] for s in x["sagas"]], x["ajustes"]["sagas_fora"]), (["Dois"], []))
        for ruim in ({}, {"acao": "parar", "tipo": "livro", "id": 1}, {"acao": "parar", "tipo": "filme", "id": True}, {"acao": "parar", "tipo": "filme", "id": 77}):
            with self.assertRaises(ValueError):
                S.sagas_mudar(ruim)

    def test_comecar_do_zero_leva_tudo(self):
        S.sagas_mudar({"acao": "parar", "tipo": "filme", "id": 301})
        S.zerar()
        self.assertEqual((S.ler()["ajustes"]["sagas_fora"], S.ler()["ajustes"]["sagas"], S.sagas_ler()), ([], True, {"colecoes": {}, "avisados": {}}))

    def usa(self, nome, **args):
        return S.usar_ferramenta({"nome": nome, "argumentos": args})["texto"]

    def test_pelo_correria(self):
        self.assertEqual(self.usa("continuacoes"), "Dois: saiu em 20/11/2026 (filme, A Grande Viagem).")
        self.assertIn({"texto": "Dois", "detalhe": "saiu em 20/11/2026: continuação de A Grande Viagem", "tipo": "filme"}, json.loads(self.usa("agora"))["linhas"])
        self.assertIn("sem acompanhar", self.usa("mudar_opcoes", parar_saga="grande viagem"))
        self.assertEqual(self.usa("continuacoes"), "Nenhuma continuação do que a casa já viu.")
        op = json.loads(self.usa("opcoes"))
        self.assertEqual((op["continuacao_das_sagas"], op["sagas_sem_acompanhar"]), (True, ["Coleção A Grande Viagem"]))
        self.assertIn("de volta", self.usa("mudar_opcoes", voltar_saga="Coleção A Grande Viagem"))
        with self.assertRaisesRegex(S.ferramentas.ErroFerramenta, "Não achei a saga"):
            self.usa("mudar_opcoes", parar_saga="Outra Coisa")
        self.usa("mudar_opcoes", continuacao_das_sagas=False)
        with self.assertRaisesRegex(S.ferramentas.ErroFerramenta, "Continuações estão desligadas"):
            self.usa("continuacoes")


class PelaRota(Base):
    def test_a_rota(self):
        base = support.Servidor.subir()
        self.casa(filme(1, 101))
        st, x = pedir(base, "POST", "/api/sagas", {"acao": "parar", "tipo": "filme", "id": 301})[:2]
        self.assertEqual((st, x["ajustes"]["sagas_fora"][0]["id"]), (200, 301))
        self.assertEqual(pedir(base, "POST", "/api/sagas", {"acao": "x"})[0], 400)


if __name__ == "__main__":
    unittest.main()
