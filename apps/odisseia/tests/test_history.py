"""Opções › Guardar o que foi concluído, no servidor, nas ferramentas do CorrerIA e na Conversa."""
import json
import os
import unittest

from tests import support
from tests.support import S, ask_for


class TestKeepCompleted(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()
        S.store_key(support.KEY)
        S.store_igdb(support.IGDB_ID, support.IGDB_SECRET)

    def post(self, route, body):
        return ask_for(self.base, "POST", route, body)

    def state(self):
        return ask_for(self.base, "GET", "/api/estado")[1]

    def disable(self):
        st, r = self.post("/api/ajustes", {"historico": False})
        self.assertEqual((st, r["ajustes"]["historico"]), (200, False))

    def test_de_inicio_guarda_e_o_desligado_esconde(self):
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"}, "person.ana")
        S.add({"tipo": "filme", "tmdb": 103, "situacao": "visto"}, "person.ana")
        e = self.state()
        self.assertIs(e["ajustes"]["historico"], True, "ligado de início: a casa que já usava fica como estava")
        self.assertEqual(sorted(t["situacao"] for t in e["titulos"]), ["quero", "visto"])
        self.assertEqual(self.post("/api/ajustes", {"historico": "não"})[0], 400)
        self.disable()
        e = self.state()
        self.assertEqual([t["nome"] for t in e["titulos"]], ["A Grande Viagem"], "o concluído de antes fica escondido")
        self.assertEqual(len(S.read()["titulos"]), 2, "e guardado")
        # na busca do +, o escondido conta como fora da lista
        r = ask_for(self.base, "GET", "/api/busca?q=farol&tipo=filme")[1]["resultados"]
        self.assertEqual([(x["nome"], x["ja"]) for x in r], [("Farol Distante", None)])
        # pôr de novo é voltar para o Quero ver; já visto, não entra
        self.assertEqual(self.post("/api/titulo", {"acao": "nada"})[0], 400)
        st, r = self.post("/api/titulo", {"acao": "adicionar", "tipo": "filme", "tmdb": 103, "situacao": "visto"})
        self.assertEqual((st, r["erro"]), (400, S.NO_HISTORY))
        st, r = self.post("/api/titulo", {"acao": "adicionar", "tipo": "filme", "tmdb": 105, "situacao": "visto"})
        self.assertEqual(st, 400, "um novo já visto também não")
        st, r = self.post("/api/titulo", {"acao": "adicionar", "tipo": "filme", "tmdb": 103, "situacao": "quero"})
        self.assertEqual((st, r["novo"], r["titulo"]["situacao"]), (200, True, "quero"))
        self.assertEqual(len(self.state()["titulos"]), 2)
        # ligado de novo, tudo volta
        self.post("/api/ajustes", {"historico": True})
        self.assertEqual(len(self.state()["titulos"]), 2)

    def test_concluir_tira_da_lista_com_o_desfazer(self):
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"}, "person.ana")
        S.add({"tipo": "filme", "tmdb": 103, "situacao": "visto"}, "")
        self.disable()
        t = next(x for x in S.read()["titulos"] if x["tmdb"] == 101)
        capa = t["capa"]
        st, r = self.post("/api/titulo", {"acao": "mudar", "id": t["id"], "campos": {"situacao": "visto"}})
        self.assertEqual((st, r["titulo"], [x["situacao"] for x in r["concluidos"]]), (200, None, ["quero"]), "volta como estava antes de concluir")
        self.assertEqual([x["tmdb"] for x in S.read()["titulos"]], [103], "saiu; o concluído de antes continua guardado")
        self.assertTrue(os.path.exists(os.path.join(S.COVERS, "lixo", capa)), "a capa vai para o lixo, como no Apagar")
        st, v = self.post("/api/titulo", {"acao": "restaurar", "titulos": r["concluidos"]})
        self.assertEqual((st, v["titulos"][0]["situacao"], v["titulos"][0]["capa"]), (200, "quero", capa))
        # mudar o que não conclui não tira nada
        st, r = self.post("/api/titulo", {"acao": "mudar", "id": t["id"], "campos": {"notas": "boa"}})
        self.assertEqual((r["titulo"]["notas"], r["concluidos"]), ("boa", []))
        # o Alterar de vários (o lote) também
        st, r = self.post("/api/titulo", {"acao": "lote", "itens": [{"id": t["id"], "campos": {"situacao": "visto"}}]})
        self.assertEqual((st, r["titulos"], len(r["concluidos"])), (200, [], 1))
        # guardando, concluir não tira
        self.post("/api/ajustes", {"historico": True})
        st, v = self.post("/api/titulo", {"acao": "restaurar", "titulos": r["concluidos"]})
        st, r = self.post("/api/titulo", {"acao": "mudar", "id": t["id"], "campos": {"situacao": "visto"}})
        self.assertEqual((r["titulo"]["situacao"], r["concluidos"]), ("visto", []))

    def test_o_ultimo_episodio_e_a_colecao(self):
        S.add({"tipo": "serie", "tmdb": 204, "situacao": "quero"}, "")
        t = S.read()["titulos"][0]
        S.change_title({"acao": "mudar", "id": t["id"], "campos": {"temp": 1, "ep": 1}})
        self.disable()
        st, r = self.post("/api/titulo", {"acao": "proximo", "id": t["id"]})
        self.assertEqual((st, r["titulo"], r["concluidos"][0]["ep"]), (200, None, 1), "a série acabou: sai, e o Desfazer volta no episódio de antes")
        self.assertEqual(S.read()["titulos"], [])
        # a coleção inteira como vista: os que já estavam em Quero ver saem (com o Desfazer); os novos nem entram
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"}, "")
        r = S.add_collection({"colecao": 301, "tipo": "filme", "situacao": "visto"})
        self.assertEqual(([x["tmdb"] for x in r["concluidos"]], S.read()["titulos"]), ([101], []))

    def test_sensores_e_visiveis(self):
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"}, "")
        S.add({"tipo": "filme", "tmdb": 103, "situacao": "visto"}, "")
        d = S.read()
        self.assertIn(S.SENSOR_COMPLETED, S.sensor_states(d))
        d["ajustes"]["historico"] = False
        self.assertNotIn(S.SENSOR_COMPLETED, S.sensor_states(d), "sem guardar o que foi concluído, o sensor sai")
        self.assertEqual([t["tmdb"] for t in S.R.visible(d)], [101])
        self.assertEqual(S.remove_completed(d, None), [], "guardando (sem a cópia de antes), nada sai")
        # trocar o Guardar com os sensores ligados: publica de novo na hora (o publish_app_sensors tira do Home Assistant o dos concluídos, pelo
        # outside_sensors; o test_settings confere)
        self.assertEqual(S.outside_sensors(d), [S.SENSOR_COMPLETED, S.SENSOR_PROMOTION], "0.63.0: e o da promoção, sem o Menor preço")
        run_list = []
        import unittest.mock as mock
        with mock.patch.object(S.threading, "Thread", lambda target, **k: mock.Mock(start=lambda: run_list.append((target, k.get("kwargs"))))):
            S.change_settings({"sensores": True})
            S.change_settings({"historico": False})
            S.change_settings({"historico": True})
        self.assertEqual(run_list, [(S.publish_app_sensors, {"force": True})] * 3)


class TestKeepCompletedCorrerIA(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()
        S.store_key(support.KEY)
        ask_for(self.base, "POST", "/api/ajustes", {"correria": True})

    def tool_def(self, method, body=None):
        return ask_for(self.base, method, "/api/integracao/ferramentas", body, hdr={"Authorization": "Bearer " + S.CORRERIA.key()})

    def use(self, name, arguments=None):
        return self.tool_def("POST", {"nome": name, "argumentos": arguments or {}, "pessoa": {"id": "person.ana", "nome": "Ana"}, "cliente": "WhatsApp"})

    def test_ultimo_episodio_sem_guardar(self):
        """O último episódio de uma série que acabou: sem guardar o que foi concluído, ela sai da lista (sem o Visto); guardando, fica como Visto."""
        for history_log in (True, False):
            support.clear()
            S.store_key(support.KEY)
            ask_for(self.base, "POST", "/api/ajustes", {"correria": True})
            S.add({"tipo": "serie", "tmdb": 204, "situacao": "quero"}, "")
            d = S.read()
            d["titulos"][0].update(temp=1, ep=1)
            d["ajustes"]["historico"] = history_log
            S.save_titles(d)
            st, r = self.use("proximo_episodio", {"titulo": "Casa no Morro"})
            self.assertEqual(st, 200, r)
            self.assertIn("A série acabou: ficou como Visto." if history_log else "A série acabou e sai da lista.", r["texto"])
            self.assertEqual(len(S.read()["titulos"]), 1 if history_log else 0)

    def test_ferramentas(self):
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"}, "")
        S.add({"tipo": "filme", "tmdb": 103, "situacao": "visto"}, "")
        self.assertIs(json.loads(self.use("opcoes")[1]["texto"])["guardar_concluidos"], True)
        self.assertNotIn("Guardar o que foi concluído está desligado", self.tool_def("GET")[1]["instrucoes"])
        self.assertIn("1 visto", self.use("resumo")[1]["texto"])
        st, r = self.use("mudar_opcoes", {"guardar_concluidos": False})
        self.assertEqual((st, r["texto"]), (200, "Opções mudadas: guardar o que foi concluído desligado."))
        self.assertFalse(json.loads(self.use("opcoes")[1]["texto"])["guardar_concluidos"])
        self.assertIn("Guardar o que foi concluído está desligado", self.tool_def("GET")[1]["instrucoes"])
        summary = self.use("resumo")[1]["texto"]
        self.assertTrue(summary.startswith("1 títulos (filmes: 1)."), summary)
        # Os textos e as ferramentas sem as situações; o título só está na lista
        r = self.tool_def("GET")[1]
        self.assertNotIn("as duas situações", r["instrucoes"])
        self.assertNotIn("uma série inteira já vista", r["instrucoes"])
        self.assertIn("Terminou um título: apagar tira da lista", r["instrucoes"])
        fs = {f["nome"]: f for f in r["ferramentas"]}
        for n in ("buscar", "adicionar", "adicionar_colecao", "marcar", "marcar_varios"):
            self.assertNotIn("situacao", fs[n]["entrada"]["properties"], n)
        for n in ("resumo", "adicionar_colecao", "marcar", "marcar_varios", "proximo_episodio", "graficos"):
            self.assertIsNone(S.re.search(r"situa|[Vv]isto|Jogado|Lido|conclu", fs[n]["descricao"]), (n, fs[n]["descricao"]))
        self.assertNotIn("quero ver", self.use("buscar", {})[1]["texto"])
        self.assertRegex(self.use("buscar", {})[1]["texto"], r"\| A Grande Viagem \(2019\) · filme($|\n| · )")
        self.assertIn("Nenhum", self.use("buscar", {"situacao": "visto"})[1]["texto"])
        self.assertIn("não entra na lista", self.use("adicionar", {"nome": "A Grande Viagem 2", "tipo": "filme", "situacao": "visto"})[1]["erro"])
        # concluir pela ferramenta: sai da lista, e o desfazer_apagar o traz de volta como estava
        st, r = self.use("marcar", {"titulo": "A Grande Viagem", "situacao": "visto"})
        self.assertEqual(st, 200, r)
        self.assertIn("saiu da lista", r["texto"])
        self.assertEqual([t["tmdb"] for t in S.read()["titulos"]], [103])
        st, r = self.use("desfazer_apagar")
        self.assertEqual(st, 200, r)
        self.assertEqual(sorted((t["tmdb"], t["situacao"]) for t in S.read()["titulos"]), [(101, "quero"), (103, "visto")])
        # pôr de novo o concluído escondido: volta para o Quero ver
        st, r = self.use("adicionar", {"nome": "Farol Distante", "tipo": "filme"})
        self.assertIn("Já está na lista", r["texto"])
        self.assertEqual(sorted(t["situacao"] for t in S.read()["titulos"]), ["quero", "quero"])
        # a coleção como vista pela ferramenta: a nota e o desfazer
        st, r = self.use("adicionar_colecao", {"nome": "Coleção A Grande Viagem", "situacao": "visto"})
        self.assertIn("saiu da lista", r["texto"])
