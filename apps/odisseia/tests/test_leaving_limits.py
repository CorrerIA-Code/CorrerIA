"""O que sai do streaming, a continuação de uma saga e os streamings da casa, no limite: o que sai hoje, a última página do serviço, a chave desligada, o erro que não gasta a cota e quem
não tem nada dele. O serviço é o de mentira do test_leaving.py; hoje é 24/11/2026."""
import json
import unittest
from datetime import datetime
from unittest import mock

from tests import support  # noqa: F401 (a pasta do app no caminho, e nada fora dela)
from tests import test_leaving as TL
from tests.support import S
from integrations import streaming_services as ST
from services import leaving_soon as SD, sagas as SG, streaming

TODAY, NOW = "2026-11-24", datetime(2026, 11, 24, 10)


class Leaving(TL.Base):
    def test_a_ultima_pagina_nao_pede_outra(self):
        for body, times in (({"changes": [], "hasMore": False, "nextCursor": "1"}, 1), ({"changes": [], "hasMore": True}, 1), ({"changes": []}, 1)):
            self.api.requests.clear()
            self.api.body = json.dumps(body).encode()
            SD.LeavingTitles(TL.KEY, self.api.url).from_here(["Netflix"])
            self.assertEqual(len(self.api.requests), times, body)

    def test_o_que_sai_hoje_ainda_aparece(self):
        t = lambda n: TL.tit(n, "filme", f"Filme {n}", n, ["Netflix"])  # noqa: E731
        days = {"filme:1": {"Netflix": TODAY}, "filme:2": {"Netflix": "2026-11-23"}, "filme:3": {"Netflix": "2026-11-25"}}
        self.assertEqual({k: v["dia"] for k, v in SD.of_list([t(1), t(2), t(3)], ["Netflix"], days, TODAY).items()}, {"t0000f001": TODAY, "t0000f003": "2026-11-25"})

    def test_depois_de_um_erro_espera_seis_horas(self):
        self.home(ser_saida=True, ser_para=[TL.ANA])
        state = lambda **x: streaming.stores._write_json(streaming.RELEASES_DATES_FILE, dict({"em": "", "casa": ["Netflix"], "itens": {}}, **x))  # noqa: E731
        with mock.patch.object(streaming, "exits_refresh") as read:
            for x, times in (({"erro": "As consultas do mês acabaram.", "tentativa": "2026-11-24T09:00:00"}, 0), ({"erro": "As consultas do mês acabaram.", "tentativa": "2026-11-24T04:00:00"}, 1),
                             ({"tentativa": "2026-11-24T09:00:00"}, 1), ({"tentativa": "2026-11-24T09:45:00"}, 0)):
                state(**x)
                read.reset_mock()
                streaming.exits_return(NOW)
                self.assertEqual(read.call_count, times, x)  # a casa marcou a HBO Max depois da última leitura

    def test_quem_nao_tem_nada_dele_nao_recebe(self):
        self.home(TL.tit(1, "filme", "Mar Alto", 1, ["Netflix"], quem=[TL.ANA]), ser_saida=True, ser_para=[TL.ANA, TL.BETO], ser_hora="10:00")
        streaming.stores._write_json(streaming.RELEASES_DATES_FILE, {"em": TODAY, "casa": ["Netflix", "HBO Max"], "itens": {"filme:1": {"Netflix": "2026-11-27"}}})
        self.assertEqual(streaming.exits_notify(S.read(), NOW), 1)
        self.assertEqual([cels for cels, *_ in self.notices], [["notify.mobile_app_ana"]])

    def test_o_gerencia_fechado_vai_uma_vez_ao_registro(self):
        self.home()
        logs = []
        with mock.patch.object(ST, "connection", lambda _: {"url": "x"}), mock.patch.object(streaming.streaming_list, "is_watching", lambda _: True), \
                mock.patch.object(streaming.settings, "log", lambda *a: logs.append(a[0])), mock.patch.dict(streaming.GERENCIA_FAILURE, {"dito": False}):
            with mock.patch.object(ST, "read_subscriptions", side_effect=OSError("fechado")):
                streaming.gerencia_return()
                streaming.gerencia_return()
                self.assertEqual(len(logs), 1)
            with mock.patch.object(ST, "read_subscriptions", return_value=[]):
                streaming.gerencia_return()
            with mock.patch.object(ST, "read_subscriptions", side_effect=OSError("fechado")):
                streaming.gerencia_return()
            self.assertEqual(len(logs), 2, "voltou e fechou de novo")


class Sagas(TL.Base):
    def test_desligada_nao_le_nada(self):
        seen = TL.tit(1, "filme", "Viagem", 101, situacao="visto", visto_em="2026-01-01", data="2020-01-01", colecao={"id": 301, "nome": "Saga", "capa": ""})
        for on, times in ((False, 0), (True, 1)):
            self.home(seen, sagas=on)
            with mock.patch.object(streaming.search, "collection_of", return_value={"nome": "Saga", "itens": []}) as read:
                streaming.sagas_return(NOW)
            self.assertEqual(read.call_count, times, on)

    def test_so_parar_ou_voltar(self):
        self.home(TL.tit(1, "filme", "Viagem", 101, situacao="visto", colecao={"id": 301, "nome": "Saga", "capa": ""}), sagas=True)
        for body in ({"acao": "outra", "tipo": "filme", "id": 301}, {"acao": "parar", "tipo": "serie", "id": 301}, {"acao": "parar", "tipo": "filme", "id": "301"}):
            self.assertRaisesRegex(ValueError, "Escolha uma saga da lista", streaming.sagas_change, body)
        self.assertEqual(streaming.sagas_change({"acao": "parar", "tipo": "filme", "id": 301})["ajustes"]["sagas_fora"], [{"tipo": "filme", "id": 301, "nome": "Saga"}])
        self.assertEqual(streaming.sagas_change({"acao": "voltar", "tipo": "filme", "id": 301})["ajustes"]["sagas_fora"], [])

    def test_a_capa_de_cada_parte(self):
        col = {"nome": "Saga", "itens": [{"tmdb": 1, "nome": "Um", "data": "2020-01-01", "capa": "/um.jpg"}, {"tmdb": 2, "nome": "Dois", "data": "2021-01-01"}, {"tmdb": 3, "nome": "Sem data", "data": ""}]}
        self.assertEqual([(i["id"], i["capa"]) for i in SG.stash(col, "filme")["itens"]], [(1, "/um.jpg"), (2, "")])


class Lines(unittest.TestCase):
    """Os avisos compridos: até sete linhas."""

    def test_sete_cabem_e_oito_nao(self):
        leaving = lambda n: SD.text([(f"Filme {k}", {"onde": "Netflix", "dia": "2026-11-27"}) for k in range(n)])["message"].split("\n")  # noqa: E731
        saga = lambda n: SG.text([{"nome": f"Parte {k}", "data": "2027-03-12"} for k in range(n)], TODAY)["message"].split("\n")  # noqa: E731
        entered = lambda n: streaming.entered_text([(f"Filme {k}", ["Netflix"]) for k in range(n)])["message"].split("\n")  # noqa: E731
        for lines in (leaving, saga, entered):
            self.assertEqual([(len(lines(n)), "e mais" in lines(n)[-1]) for n in (7, 8)], [(7, False), (7, True)])
            self.assertEqual(lines(8)[-1], "e mais 2")


class Names(unittest.TestCase):
    """O nome de cada streaming."""

    def test_o_nome_que_a_fonte_da(self):
        self.assertEqual([ST.recognize(n) for n in ("Amazon Prime Video", "Plano Netflix com anúncios", "Canal Inventado")], ["Prime Video", "Netflix", ""])
        with mock.patch.dict(ST._now, {"same": {"canal velho": "Canal Novo"}, "alone": {"lume": "Lume"}}):
            self.assertEqual([ST.recognize(n) for n in ("Canal Velho", "Lume")], ["Canal Novo", "Lume"], "o que mudou de nome, e o que só vale inteiro")

    def test_a_assinatura_de_um_servico_que_so_a_casa_tem(self):
        self.assertEqual(ST.from_subscriptions(["Plano Lume anual", "Conta de Sol"], ["Lume", "Sol"]), ["Lume"], "três letras casam com qualquer coisa")

    def test_a_tabela_torta_nao_vale(self):
        good = {"servicos": [{"nome": n, "palavras": [n.lower()]} for n in ("Netflix", "Lume", "Canal", "Torre", "Farol")], "iguais": {"lume plus": "Lume"}}
        ST.check_table(good)
        for bad in (dict(good, iguais={"<b>": "Lume"}), dict(good, iguais={"lume plus": "Outro"}), dict(good, servicos=good["servicos"][:4])):
            self.assertRaises(ValueError, ST.check_table, bad)


if __name__ == "__main__":
    unittest.main()
