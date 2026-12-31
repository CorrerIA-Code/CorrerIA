"""O servidor: as Novidades dos jogos. A IA de mentira (ha_post) devolve novidades inventadas de jogos inventados (Torre do Relógio, Ilha dos
Ventos); as pessoas são Ana e Beto."""
import json
import os
import unittest
from datetime import datetime, timedelta
import unittest.mock as mock

from tests import support
from tests.support import S
from shared import phone_notice  # noqa: E402

NV, IA = S.NV, S.IA
TODAY = datetime(2026, 11, 24, 10, 0)


def response(*items, game="Torre do Relógio"):
    return {"jogo": game, "novidades": [dict({"resumo": "Um resumo curto.", "fonte_url": f"https://exemplo.com/{i}"}, **x) for i, x in enumerate(items)]}


class Base(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()
        S.store_igdb(support.IGDB_ID, support.IGDB_SECRET)
        S.NEWS_JOB.update(ativo=False, feitos=0, total=0, com=0, erro="", fim="")
        S.NOTICES.sent.clear()
        self.tower = S.add({"tipo": "jogo", "igdb": 701, "situacao": "quero"}, "person.ana")["titulo"]["id"]
        self.island = S.add({"tipo": "jogo", "igdb": 705, "situacao": "visto"}, "person.beto")["titulo"]["id"]
        self.requests = []

    def ask_for(self, method, route, body=None, hdr=None):
        return support.ask_for(self.base, method, route, body, hdr)

    def enable(self, **more):
        st, r = self.ask_for("POST", "/api/ajustes", dict({"novidades": True}, **more))
        self.assertEqual(st, 200, r)
        return r["ajustes"]

    def ia(self, *responses):
        """A IA de verdade (pelo Home Assistant de mentira), com estas respostas em ordem."""
        queue = list(responses)

        def post(full_path, payload, timeout=180):
            self.requests.append((full_path, payload))
            r = queue.pop(0)
            if isinstance(r, Exception):
                raise r
            return {"service_response": {"data": r}}
        for p in (mock.patch.object(S, "IA_MOCK", False), mock.patch.object(S, "ha_post", side_effect=post)):
            p.start()
            self.addCleanup(p.stop)


class TestDisabled(Base):
    def test_desligado_de_inicio_nada_aparece_e_nada_chama_a_ia(self):
        aj = self.ask_for("GET", "/api/estado")[1]["ajustes"]
        self.assertEqual((aj["novidades"], aj["nov_cada"], aj["nov_hora"], aj["nov_aviso"], aj["nov_para"], aj["nov_grandes"]), (False, 7, "10:00", False, [], True))
        self.ia()  # nenhuma resposta: um pedido à IA quebraria o teste
        for method, route, body in (("GET", "/api/novidades", None), ("GET", "/api/novidades/pessoas", None),
                                    ("POST", "/api/novidades", {"acao": "buscar", "id": self.tower}),
                                    ("POST", "/api/novidades", {"acao": "conferir"})):
            st, r = self.ask_for(method, route, body)
            self.assertEqual(st, 409, (route, r))
            self.assertIn("Novidades dos jogos estão desligadas", r["erro"])
        self.assertNotIn("novidades", [f["nome"] for f in self.ask_for("GET", "/api/integracao/ferramentas", hdr=self.correria())[1]["ferramentas"]])
        self.assertFalse(S.features(S.read())["novidades"])
        self.assertFalse(S.news_return(TODAY + timedelta(days=30)), "a conferência sozinha não roda")
        self.assertEqual(self.requests, [])
        self.assertFalse(os.path.exists(S.NEWS_ITEMS_FILE))

    def correria(self):
        self.ask_for("POST", "/api/ajustes", {"correria": True})
        return {"Authorization": "Bearer " + S.CORRERIA.key()}

    def test_sem_a_ia_ou_sem_os_jogos_fica_desligado(self):
        self.enable()
        self.assertTrue(S.features(S.read())["novidades"])
        self.ask_for("POST", "/api/ajustes", {"ia": False})
        st, r = self.ask_for("GET", "/api/novidades")
        self.assertEqual(st, 409)
        self.assertIn("IA está desligada", r["erro"])
        self.assertFalse(S.features(S.read())["novidades"])
        self.ask_for("POST", "/api/ajustes", {"ia": True, "tipos": {"jogo": False}})
        self.assertEqual(self.ask_for("GET", "/api/novidades")[0], 409)
        self.assertFalse(S.features(S.read())["novidades"])
        st, r = self.ask_for("POST", "/api/integracao/ferramentas", {"nome": "novidades", "argumentos": {}}, hdr=self.correria())
        self.assertEqual(st, 400)
        self.assertIn("Novidades dos jogos", r["erro"])


class TestFetch(Base):
    def test_a_ia_acha_confere_e_guarda(self):
        self.enable()
        self.ia(json.dumps(response(
            {"tipo": "temporada", "titulo": "Temporada 4 com mapa novo", "data": "2026-11-20"},
            {"tipo": "expansao", "titulo": "Expansão anunciada", "data": ""},
            {"tipo": "patch", "titulo": "Correção do online", "data": "2026-13-40"},  # tipo e data inventados: outro, sem data
            {"tipo": "atualizacao", "titulo": "Atualização velha", "data": "2024-01-10"},  # de anos atrás: fora
            {"tipo": "evento", "titulo": "Sem fonte", "fonte_url": "nao é endereço"},  # sem fonte: fora
            {"tipo": "evento", "titulo": "Evento de inverno", "data": "2026-12"},
            {"tipo": "evento", "titulo": "Mais um", "data": "2026-10-01"})))
        st, r = self.ask_for("POST", "/api/novidades", {"acao": "buscar", "id": self.tower})
        self.assertEqual(st, 200, r)
        g = next(j for j in r["jogos"] if j["id"] == self.tower)["res"]
        self.assertEqual([(n["tipo"], n["titulo"], n["data"]) for n in g["novidades"]],
                         [("evento", "Evento de inverno", "2026-12"), ("temporada", "Temporada 4 com mapa novo", "2026-11-20"),
                          ("evento", "Mais um", "2026-10-01"), ("expansao", "Expansão anunciada", "")], "as 4 mais novas, sem data no fim")
        self.assertTrue(all(n["nova"] and n["site"] == "exemplo.com" and n["fonte_url"].startswith("https://") for n in g["novidades"]))
        self.assertEqual(g["at"], support.TODAY)
        full_path, p = self.requests[0]
        self.assertEqual(full_path, "/services/ai_task/generate_data?return_response")
        self.assertIn("Jogo: Torre do Relógio (2021)", p["instructions"])
        self.assertIn("Use a busca na web agora", p["instructions"])
        self.assertIn("Hoje é 2026-11-24.", p["instructions"])
        self.assertTrue(p["instructions"].startswith(S.AI_MATERIAL_ONLY), "a guarda na frente")
        u = self.ask_for("GET", "/api/uso")[1]
        self.assertEqual(u["hoje"]["tipos"], {"novidades": 1}, "contada no Uso da IA")
        # guardado em /data, 600, gravado de uma vez
        self.assertTrue(os.path.exists(S.NEWS_ITEMS_FILE))
        if os.name != "nt":
            self.assertEqual(os.stat(S.NEWS_ITEMS_FILE).st_mode & 0o777, 0o600)
        self.assertEqual(S.news_read_state()["jogos"][self.tower]["nome"], "Torre do Relógio")

    def test_a_ia_de_pesquisar_e_sem_busca_na_web(self):
        self.enable()
        self.ask_for("POST", "/api/ajustes", {"ia_pesquisa": "ai_task.busca"})
        self.ia('{"erro": "sem_busca"}', "não é json nenhum")
        st, r = self.ask_for("POST", "/api/novidades", {"acao": "buscar", "id": self.tower})
        self.assertEqual(st, 502)
        self.assertIn("sem usar a busca na web", r["erro"])
        self.assertEqual(self.requests[0][1]["entity_id"], "ai_task.busca", "a IA de pesquisar na internet")
        st, r = self.ask_for("POST", "/api/novidades", {"acao": "buscar", "id": self.tower})
        self.assertEqual(st, 200, "texto sem JSON: nada achado")
        self.assertEqual(next(j for j in r["jogos"] if j["id"] == self.tower)["res"]["novidades"], [])

    def test_novo_desde_a_ultima_olhada_e_o_cache(self):
        self.enable()
        a = {"tipo": "temporada", "titulo": "Temporada 4 com mapa novo", "data": "2026-11-20"}
        b = {"tipo": "atualizacao", "titulo": "Atualização 4.1", "data": "2026-11-23"}
        self.ia(json.dumps(response(a)), json.dumps(response(dict(a, titulo="Temporada 4 com mapa novo!"), b)))
        self.ask_for("POST", "/api/novidades", {"acao": "buscar", "id": self.tower})
        st, r = self.ask_for("POST", "/api/novidades", {"acao": "visto", "id": self.tower})
        self.assertEqual(st, 200)
        self.assertNotIn("nova", next(j for j in r["jogos"] if j["id"] == self.tower)["res"]["novidades"][0], "abriu: deixa de ser nova")
        # buscar de novo (sem forcar, há menos de 3 dias): o guardado, sem a IA
        self.ask_for("POST", "/api/novidades", {"acao": "buscar", "id": self.tower, "forcar": False})[1]
        self.assertEqual(len(self.requests), 1, "o guardado: sem chamar a IA")
        # forçado (o Buscar de novo): a mesma temporada, escrita de outro jeito, não é nova; a atualização é
        r = self.ask_for("POST", "/api/novidades", {"acao": "buscar", "id": self.tower, "forcar": True})[1]
        g = next(j for j in r["jogos"] if j["id"] == self.tower)["res"]
        self.assertEqual([(n["titulo"], n.get("nova", False)) for n in g["novidades"]], [("Atualização 4.1", True), ("Temporada 4 com mapa novo!", False)])
        self.assertEqual(g["novas_agora"], 1)
        self.assertEqual(g["novidades"][1]["desde"], support.TODAY, "desde quando aparece")

    def test_078_as_de_antes_voltam_a_contar_uma_vez(self):
        """Até a 0.77, abrir a ficha dava as novidades como lidas também com a seção fechada. No arquivo de antes (versao 1), as achadas nos últimos
        30 dias voltam a contar como por ler; lidas ou conferidas de novo, o arquivo já é o novo."""
        day = lambda n: (S.news_now() - timedelta(days=n)).isoformat(timespec="seconds")  # noqa: E731
        ns = [{"tipo": "evento", "titulo": f"Evento inventado {n}", "desde": day(n)} for n in (2, 29, 31)] + [{"tipo": "evento", "titulo": "Sem data"}, "torta"]
        S.safe_files.write(S.NEWS_ITEMS_FILE, json.dumps({"versao": 1, "acompanhar": {}, "jogos": {self.tower: {"at": day(2), "novidades": ns}, "vazio": None}}), 0o600)
        new_list = lambda: [n["titulo"] for n in S.news_read_state()["jogos"][self.tower]["novidades"] if isinstance(n, dict) and n.get("nova")]  # noqa: E731
        self.assertEqual(new_list(), ["Evento inventado 2", "Evento inventado 29"])
        d = S.news_read_state()
        d["jogos"][self.tower]["novidades"].pop()
        S.NV.seen(d["jogos"][self.tower])
        S.news_write(d)
        self.assertEqual((new_list(), S.news_read_state()["versao"]), ([], 2), "depois de lidas, não voltam")

    def test_acompanhar_e_deixar_de_fora(self):
        self.enable()
        r = self.ask_for("GET", "/api/novidades")[1]
        games = {j["id"]: j["acompanhado"] for j in r["jogos"]}
        self.assertEqual(games, {self.tower: True, self.island: False}, "em Quero jogar, sim; jogado, só pedindo")
        r = self.ask_for("POST", "/api/novidades", {"acao": "acompanhar", "id": self.island, "sim": True})[1]
        self.assertTrue(next(j for j in r["jogos"] if j["id"] == self.island)["acompanhado"])
        r = self.ask_for("POST", "/api/novidades", {"acao": "acompanhar", "id": self.tower, "sim": False})[1]
        j = next(j for j in r["jogos"] if j["id"] == self.tower)
        self.assertEqual((j["acompanhado"], j["escolha"]), (False, False))
        self.assertEqual(self.ask_for("POST", "/api/novidades", {"acao": "acompanhar", "id": self.tower, "sim": "x"})[0], 400)
        self.assertEqual(self.ask_for("POST", "/api/novidades", {"acao": "acompanhar", "id": "t00000000", "sim": True})[0], 400)
        self.assertEqual(self.ask_for("POST", "/api/novidades", {"acao": "nada", "id": self.tower})[0], 400)
        # sem guardar o que foi concluído, o jogado some (também das novidades), mesmo acompanhado
        self.ask_for("POST", "/api/ajustes", {"historico": False})
        r = self.ask_for("GET", "/api/novidades")[1]
        self.assertEqual([j["id"] for j in r["jogos"]], [self.tower])
        self.assertEqual(S.news_games(S.read()), [])
        self.assertEqual(self.ask_for("POST", "/api/novidades", {"acao": "buscar", "id": self.island})[0], 400)


class TestToRead(Base):
    """As novidades que ninguém leu ainda, {id do jogo: quantas}."""
    def stash(self, **games):
        S.news_write({"acompanhar": {}, "jogos": {i: {"at": S.now_iso(), "novidades": [
            dict({"tipo": "evento", "titulo": f"Novidade {k}", "fonte_url": "https://exemplo.com/n", "site": "exemplo.com"}, **({"nova": True} if new_one else {}))
            for k, new_one in enumerate(new_list)]} for i, new_list in games.items()}})

    def new_list(self):
        r = [self.ask_for("GET", "/api/" + route)[1]["novas"] for route in ("estado", "rev")]
        self.assertEqual(r[0], r[1], "o estado e a revisão dizem o mesmo")
        return r[0]

    def test_no_estado_na_revisao_e_na_ferramenta_agora(self):
        read = S.add({"tipo": "jogo", "igdb": 703, "situacao": "quero"}, "")["titulo"]["id"]
        self.stash(**{self.tower: (1, 0, 1), self.island: (1,), read: (0, 0)})
        self.assertEqual(self.new_list(), {}, "desligadas: nada")
        self.assertEqual(S.use_tool({"nome": "agora", "argumentos": {}})["texto"].count("para ler"), 0)
        self.enable()
        self.assertEqual(self.new_list(), {self.tower: 2}, "só as novas, e só dos acompanhados (o jogado, só pedindo)")
        self.assertEqual(self.ask_for("GET", "/api/novidades")[1]["novas"], {self.tower: 2})
        now = lambda: json.loads(S.use_tool({"nome": "agora", "argumentos": {}})["texto"])  # noqa: E731
        self.assertEqual(now(), {"linhas": [{"texto": "Torre do Relógio", "detalhe": "2 novidades para ler", "tipo": "jogo"}], "total": 1})
        # acompanhado, o jogado entra; deixado de fora, o de Quero jogar sai
        r = self.ask_for("POST", "/api/novidades", {"acao": "acompanhar", "id": self.island, "sim": True})[1]
        self.assertEqual(r["novas"], {self.tower: 2, self.island: 1})
        self.assertEqual({(x["texto"], x["detalhe"]) for x in now()["linhas"]}, {("Torre do Relógio", "2 novidades para ler"), ("Ilha dos Ventos", "1 novidade para ler")})
        self.assertEqual(self.ask_for("POST", "/api/novidades", {"acao": "acompanhar", "id": self.tower, "sim": False})[1]["novas"], {self.island: 1})
        # lida: sai de tudo, sem mexer na revisão dos dados
        rev = S.read()["rev"]
        self.assertEqual(self.ask_for("POST", "/api/novidades", {"acao": "visto", "id": self.island})[1]["novas"], {})
        self.assertEqual((self.new_list(), now(), S.read()["rev"]), ({}, {"linhas": [], "total": 0}, rev))
        # sem a IA ou sem os jogos, nada
        self.ask_for("POST", "/api/novidades", {"acao": "acompanhar", "id": self.tower, "sim": True})
        self.assertEqual(self.new_list(), {self.tower: 2})
        for body in ({"ia": False}, {"ia": True, "tipos": {"jogo": False}}):
            self.ask_for("POST", "/api/ajustes", body)
            self.assertEqual(self.new_list(), {}, body)
        # um arquivo mexido à mão não derruba a revisão
        self.ask_for("POST", "/api/ajustes", {"tipos": {"jogo": True}})
        S.news_write({"acompanhar": {}, "jogos": {self.tower: {"novidades": ["texto", {"nova": True}]}, self.island: None}})
        self.assertEqual(self.new_list(), {self.tower: 1})


class TestCheck(Base):
    def wait(self):
        for _ in range(200):
            if not S.NEWS_JOB["ativo"]:
                return
            import time
            time.sleep(0.05)
        self.fail("a conferência não acabou")

    def test_conferir_todos_com_limite_e_cache(self):
        self.enable()
        self.ask_for("POST", "/api/novidades", {"acao": "acompanhar", "id": self.island, "sim": True})
        self.ia(json.dumps(response({"tipo": "evento", "titulo": "Evento", "data": "2026-11-01"})), json.dumps(response()))
        st, r = self.ask_for("POST", "/api/novidades", {"acao": "conferir"})
        self.assertEqual(st, 200, r)
        self.wait()
        r = self.ask_for("GET", "/api/novidades")[1]
        self.assertEqual((r["job"]["feitos"], r["job"]["total"], r["job"]["com"]), (2, 2, 1))
        self.assertEqual((r["ultima"]["jogos"], r["ultima"]["com"]), (2, 1))
        # logo depois: todos conferidos há menos de 3 dias, nada a fazer (sem a IA)
        self.ask_for("POST", "/api/novidades", {"acao": "conferir"})
        self.wait()
        self.assertEqual(len(self.requests), 2)
        self.assertEqual(S.NEWS_JOB["total"], 0)
        # o limite por vez: os mais antigos primeiro
        with mock.patch.object(NV, "LIMIT", 1):
            item_list = NV.queue(S.news_games(S.read()), S.news_read_state()["jogos"], TODAY + timedelta(days=4))
        self.assertEqual(len(item_list), 1)

    def test_068_o_todos_e_o_limpar(self):
        """O Todos confere de novo também os de há pouco (até o limite); o Limpar apaga as novidades achadas de todos, e o Acompanhar e a última
        conferência ficam; conferindo, o Limpar espera."""
        self.enable()
        self.ask_for("POST", "/api/novidades", {"acao": "acompanhar", "id": self.island, "sim": True})
        self.ia(json.dumps(response({"tipo": "evento", "titulo": "Evento", "data": "2026-11-01"})), json.dumps(response()))
        self.ask_for("POST", "/api/novidades", {"acao": "conferir"})
        self.wait()
        self.assertEqual(len(self.requests), 2)
        # os dois conferidos agora: o Os que faltam não faz nada; o Todos confere os dois de novo
        self.ia(json.dumps(response()), json.dumps(response()))
        st, r = self.ask_for("POST", "/api/novidades", {"acao": "conferir", "todos": True})
        self.assertEqual(st, 200, r)
        self.wait()
        self.assertEqual((len(self.requests), S.NEWS_JOB["total"]), (4, 2))
        with mock.patch.object(NV, "LIMIT", 1):
            self.ia(json.dumps(response()))
            self.ask_for("POST", "/api/novidades", {"acao": "conferir", "todos": True})
            self.wait()
        self.assertEqual(S.NEWS_JOB["total"], 1, "o Todos também até o limite")
        # o Limpar
        S.NEWS_JOB["ativo"] = True
        st, r = self.ask_for("POST", "/api/novidades", {"acao": "limpar"})
        self.assertEqual(st, 400)
        self.assertIn("espere terminar", r["erro"])
        S.NEWS_JOB["ativo"] = False
        last = S.news_read_state()["ultima"]
        st, r = self.ask_for("POST", "/api/novidades", {"acao": "limpar"})
        self.assertEqual(st, 200, r)
        self.assertTrue(all(j["res"] is None for j in r["jogos"]))
        data = S.news_read_state()
        self.assertEqual((data["jogos"], data["acompanhar"].get(self.island), data["ultima"]), ({}, True, last))
        st, r = self.ask_for("POST", "/api/novidades", {"acao": "outra"})
        self.assertIn("limpar", r["erro"])

    def test_a_cota_para_a_conferencia(self):
        self.enable()
        self.ask_for("POST", "/api/novidades", {"acao": "acompanhar", "id": self.island, "sim": True})
        self.ia(IA.AiError("429 quota exceeded"))
        S.news_check()
        self.assertEqual(len(self.requests), 1, "sem a IA agora: os outros ficam para a próxima")
        self.assertEqual(S.NEWS_JOB["erro"], "A IA chegou ao limite de uso por agora. Tente de novo mais tarde.")
        self.requests.clear()
        self.ia(IA.AiError('{"code": 503, "status": "UNAVAILABLE"}'))
        S.news_check()
        self.assertEqual((len(self.requests), S.NEWS_JOB["erro"]), (1, S.ai_errors.PHRASES[S.ai_errors.DOWN]), "fora do ar: também para")
        self.ia(IA.AiError("outro erro"), json.dumps(response()))
        S.news_check()
        self.assertEqual(S.NEWS_JOB["feitos"], 2, "um erro qualquer: segue para o próximo")

    def test_conferir_ja_em_andamento(self):
        self.enable()
        S.NEWS_JOB["ativo"] = True
        st, r = self.ask_for("POST", "/api/novidades", {"acao": "conferir"})
        self.assertEqual(st, 400)
        self.assertIn("Já estou conferindo", r["erro"])
        self.assertFalse(S.news_return(TODAY + timedelta(days=30)))


class TestAloneAndNotice(Base):
    def test_a_hora_de_conferir_sozinho(self):
        aj = {"nov_cada": 7, "nov_hora": "10:00"}
        self.assertTrue(NV.is_due(aj, {}, datetime(2026, 11, 24, 10, 0)), "nunca conferido: hoje, a partir do horário")
        self.assertFalse(NV.is_due(aj, {}, datetime(2026, 11, 24, 9, 30)))
        last = {"ultima": {"at": "2026-11-20T10:05:00"}}
        self.assertFalse(NV.is_due(aj, last, datetime(2026, 11, 26, 12, 0)))
        self.assertTrue(NV.is_due(aj, last, datetime(2026, 11, 27, 10, 0)), "7 dias depois do dia da última")
        self.assertTrue(NV.is_due({"nov_cada": 1, "nov_hora": "08:30"}, last, datetime(2026, 11, 21, 8, 30)))
        self.assertFalse(NV.is_due(dict(aj, nov_cada=0), {}, datetime(2026, 11, 24, 23, 0)), "Só quando eu pedir")
        self.assertFalse(NV.is_due(aj, {"tentativa": "2026-11-24T08:00:00"}, datetime(2026, 11, 24, 10, 0)), "6 horas depois de tentar")

    def test_sozinho_respeita_o_periodo_e_avisa_so_quem_recebe(self):
        self.enable(nov_cada=3, nov_hora="09:00", nov_aviso=True, nov_para=["person.ana", "person.beto"])
        self.ia(json.dumps(response({"tipo": "temporada", "titulo": "Temporada 4", "data": "2026-11-20"},
                                    {"tipo": "atualizacao", "titulo": "Atualização 4.1", "data": "2026-11-21"})))
        self.assertFalse(S.news_return(datetime(2026, 11, 24, 8, 59)), "antes do horário")
        with mock.patch.dict(os.environ, {"ODISSEIA_HOST": "a1b2c3d4-odisseia"}):
            self.assertTrue(S.news_return(datetime(2026, 11, 24, 9, 0)))
        self.assertEqual(len(self.requests), 1)
        self.assertEqual(len(S.NOTICES.sent), 1, "só o celular da Ana: o Beto não tem")
        target, title, msg, data = S.NOTICES.sent[0]
        self.assertEqual((target, title), ("mobile_app_celular_da_ana", "OdisseIA · 🎮 Novidade de jogo"))
        self.assertEqual(msg, "• Torre do Relógio: Temporada 4")
        self.assertEqual(data["url"], "/app/a1b2c3d4_odisseia/pesquisas", "o toque abre as Pesquisas da IA")
        d = S.news_read_state()
        self.assertEqual(d["tentativa"], "2026-11-24T09:00:00")
        # o período: 3 dias depois do dia da última conferência
        self.assertFalse(S.news_return(datetime(2026, 11, 26, 23, 0)))
        self.assertFalse(NV.is_due(S.read()["ajustes"], dict(d, tentativa=""), datetime(2026, 11, 26, 23, 0)))
        self.assertTrue(NV.is_due(S.read()["ajustes"], dict(d, tentativa=""), datetime(2026, 11, 27, 9, 0)))

    def test_a_novidade_que_nenhum_celular_recebeu_vai_com_a_proxima(self):
        self.enable(nov_cada=1, nov_aviso=True, nov_para=["person.ana"])
        self.ia(json.dumps(response({"tipo": "temporada", "titulo": "Temporada 4", "data": "2026-11-20"})),
                json.dumps(response({"tipo": "expansao", "titulo": "Expansão do Mar", "data": "2026-11-26"})))
        with mock.patch.object(S.NOTICES, "submit", return_value=0):  # o Home Assistant reiniciando
            self.assertTrue(S.news_return(datetime(2026, 11, 24, 10, 0)))
        self.assertEqual(S.news_notify([]), 1, "o laço tenta de novo")
        self.assertEqual([msg for _, _, msg, _ in S.NOTICES.sent], ["• Torre do Relógio: Temporada 4"])
        self.assertEqual((S.news_notify([]), len(S.NOTICES.sent)), (0, 1), "uma vez só")

    def test_ninguem_escolhido_ou_so_as_grandes_sem_aviso(self):
        self.enable(nov_cada=1, nov_aviso=True, nov_para=[])
        self.ia(json.dumps(response({"tipo": "temporada", "titulo": "Temporada 4", "data": "2026-11-20"})),
                json.dumps(response({"tipo": "atualizacao", "titulo": "Atualização 4.1", "data": "2026-11-21"})))
        self.assertTrue(S.news_return(datetime(2026, 11, 24, 10, 0)))
        self.assertEqual(S.NOTICES.sent, [], "ninguém escolhido: confere, sem aviso")
        self.assertEqual(len(self.requests), 1)
        # Ana escolhida, só as grandes: uma atualização não avisa
        self.ask_for("POST", "/api/ajustes", {"nov_para": ["person.ana"]})
        self.assertTrue(S.news_return(datetime(2026, 11, 28, 10, 0)))
        self.assertEqual(S.NOTICES.sent, [])
        self.assertEqual(S.news_notify([("Torre do Relógio", [{"tipo": "atualizacao", "titulo": "Atualização 4.1"}])]), 0)
        self.ask_for("POST", "/api/ajustes", {"nov_grandes": False})
        self.assertEqual(S.news_notify([("Torre do Relógio", [{"tipo": "atualizacao", "titulo": "Atualização 4.1"}]),
                                        ("Ilha dos Ventos", [{"tipo": "evento", "titulo": "Evento"}])]), 1)
        self.assertEqual(S.NOTICES.sent[-1][1:3], ("OdisseIA · 🎮 Novidades em 2 jogos", "• Torre do Relógio: Atualização 4.1\n• Ilha dos Ventos: Evento"))
        self.ask_for("POST", "/api/ajustes", {"nov_aviso": False})
        self.assertEqual(S.news_notify([("Torre do Relógio", [{"tipo": "temporada", "titulo": "T"}])]), 0, "Avisar desligado")

    def test_pessoas_e_testar_no_meu_celular(self):
        self.enable()
        r = self.ask_for("GET", "/api/novidades/pessoas")[1]
        self.assertEqual(r["pessoas"], [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True},
                                        {"id": "person.beto", "nome": "Beto", "celular": False, "eu": False}])
        st, r = self.ask_for("POST", "/api/novidades", {"acao": "testar"})
        self.assertEqual((st, r["celulares"]), (200, 1))
        self.assertEqual(S.NOTICES.sent[-1][:2], ("mobile_app_celular_da_ana", "OdisseIA · 🎮 Novidade de jogo"))
        st, r = self.ask_for("POST", "/api/novidades", {"acao": "testar"}, hdr={"X-Remote-User-Id": "u-beto"})
        self.assertEqual(st, 400)
        self.assertEqual(r["erro"], "Nenhum celular ligado a você.")
        st, r = self.ask_for("POST", "/api/novidades", {"acao": "testar"}, hdr={"X-Remote-User-Id": "u-outro"})
        self.assertIn("não está ligada a uma pessoa", r["erro"])

    def test_os_ajustes_conferidos(self):
        self.enable()
        for body in ({"nov_cada": 366}, {"nov_cada": -1}, {"nov_cada": "3"}, {"nov_cada": True}, {"nov_hora": "10:15"}, {"nov_para": ["ana"]}, {"nov_para": "person.ana"},
                      {"nov_aviso": "sim"}, {"novidades": 1}):
            self.assertEqual(self.ask_for("POST", "/api/ajustes", body)[0], 400, body)
        aj = self.enable(nov_cada=30, nov_hora="23:30", nov_para=["person.beto", "person.beto"], nov_grandes=False)
        self.assertEqual((aj["nov_cada"], aj["nov_hora"], aj["nov_para"], aj["nov_grandes"]), (30, "23:30", ["person.beto"], False))

    def test_o_outro_qualquer_numero_de_dias(self):
        """De 1 a 365 dias, no servidor também; o que não vale fica como estava."""
        for n in (1, 2, 10, 364, 365):
            self.assertEqual(self.enable(nov_cada=n)["nov_cada"], n)
        st, r = self.ask_for("POST", "/api/ajustes", {"nov_cada": 366})
        self.assertEqual((st, r["erro"]), (400, "nov_cada: de 1 a 365 dias (0: só quando pedir)."))
        self.assertEqual(S.read()["ajustes"]["nov_cada"], 365, "fora da faixa: nada gravado")
        # o arquivo com o número da pessoa abre com ele; estragado, volta ao de início (toda semana e todo dia)
        for kept, nov, pre in ((10, 10, 10), (0, 0, 0), (400, 7, 1), (True, 7, 1), ("10", 7, 1), (None, 7, 1)):
            aj = S.R.clear_data({"ajustes": {"nov_cada": kept, "pre_cada": kept}})["ajustes"]
            self.assertEqual((aj["nov_cada"], aj["pre_cada"]), (nov, pre), kept)
        # a conferência sozinha conta os dias da pessoa
        aj, last = {"nov_cada": 10, "nov_hora": "09:00"}, {"ultima": {"at": "2026-11-20T21:00:00"}}
        self.assertFalse(NV.is_due(aj, last, datetime(2026, 11, 30, 8, 59)))
        self.assertTrue(NV.is_due(aj, last, datetime(2026, 11, 30, 9, 0)), "10 dias depois do dia da última")
        self.assertEqual([NV.each_name(n) for n in (0, 1, 3, 7, 10, 15, 30, 365)],
                         ["Só quando eu pedir", "Todo dia", "A cada 3 dias", "Toda semana", "A cada 10 dias", "A cada 15 dias", "Todo mês", "A cada 365 dias"])

    def test_apagar_novidades_e_fase_acompanhando(self):
        # Apagar novidades encontradas + fase Acompanhando (antes de concluir)
        self.enable()
        j1 = next(x["id"] for x in S.read()["titulos"] if x["tipo"] == "jogo")
        self.ia(json.dumps(response({"tipo": "expansao", "titulo": "DLC Novo Horizonte", "data": "2026-11-20"})))
        st, r = self.ask_for("POST", "/api/novidades", {"acao": "buscar", "id": j1})
        self.assertEqual(st, 200)
        j = next(x for x in r["jogos"] if x["id"] == j1)
        self.assertTrue(j["res"] and j["res"]["novidades"])
        st, r2 = self.ask_for("POST", "/api/novidades", {"acao": "apagar", "id": j1})
        self.assertEqual(st, 200)
        j2 = next(x for x in r2["jogos"] if x["id"] == j1)
        self.assertIsNone(j2["res"])
        # Fase Acompanhando: liga acompanhando e desliga jogando; ao concluir limpa ambos
        st, _ = self.ask_for("POST", "/api/titulo", {"acao": "mudar", "id": j1, "campos": {"jogando": True}})
        self.assertEqual(st, 200)
        st, _ = self.ask_for("POST", "/api/titulo", {"acao": "mudar", "id": j1, "campos": {"acompanhando": True}})
        self.assertEqual(st, 200)
        t = next(x for x in S.read()["titulos"] if x["id"] == j1)
        self.assertTrue(S.R.followed(t))
        self.assertFalse(S.R.playing(t))
        from services import game_library as B
        self.assertEqual(B.situation(t), "acompanhando")
        st, _ = self.ask_for("POST", "/api/titulo", {"acao": "mudar", "id": j1, "campos": {"situacao": "visto"}})
        self.assertEqual(st, 200)
        t2 = next(x for x in S.read()["titulos"] if x["id"] == j1)
        self.assertFalse(S.R.followed(t2))
        self.assertFalse(S.R.playing(t2))


class TestNotices(unittest.TestCase):
    """O phone_notices.py com o Home Assistant de mentira: as pessoas e os celulares delas, e o envio."""

    def test_pessoas_celulares_e_envio(self):
        requests = []

        def rest(method, full_path, body=None):
            requests.append((method, full_path, body))
            if full_path == "/services":
                return [{"domain": "light", "services": {}}, {"domain": "notify", "services": {"mobile_app_celular_da_ana": {}, "alexa": {}}}]
            if full_path == "/states":
                return [{"entity_id": "person.ana", "attributes": {"friendly_name": "Ana", "user_id": "u1", "device_trackers": ["device_tracker.celular_da_ana", "device_tracker.roteador"]}},
                        {"entity_id": "person.beto", "attributes": {"device_trackers": "nenhum"}}, {"entity_id": "sun.sun"}]
            if full_path.endswith("quebrado"):
                raise OSError("fora do ar")
            return None
        av = S.notices.Notices(rest, None, lambda *a: None)
        ps = av.people_list()
        self.assertEqual([(p["id"], p["nome"], p["celulares"]) for p in ps], [("person.ana", "Ana", ["mobile_app_celular_da_ana"]), ("person.beto", "beto", [])])
        n = len(requests)
        av.people_list()
        self.assertEqual(len(requests), n, "guardadas por um minuto")
        with mock.patch.dict(os.environ, {"ODISSEIA_HOST": "maquina-qualquer"}):
            self.assertEqual(av.submit(["mobile_app_celular_da_ana", "mobile_app_quebrado"], {"title": "Teste", "message": "Oi"}, "tag"), 1)
        method, full_path, body = requests[-2]
        self.assertEqual((method, full_path, body["title"]), ("POST", "/services/notify/mobile_app_celular_da_ana", "OdisseIA · Teste"))
        self.assertNotIn("url", body["data"], "fora do Home Assistant, sem o endereço")
        self.assertEqual(S.notices.app_title("OdisseIA · X"), "OdisseIA · X")
        self.assertEqual(S.notices.app_title(""), "OdisseIA")


class TestPhoneByDevice(unittest.TestCase):
    """O aviso de cada celular tem o nome do aparelho, não o do rastreador, como no GerencIA. Os registros vêm da API WebSocket."""
    ENTITIES = {"entities": [{"ei": "device_tracker.meu_celular", "di": "d1"}, {"ei": "device_tracker.relogio", "di": "d2"},
                              {"ei": "device_tracker.roteador_beto", "di": "d3"}, {"ei": "light.sala", "di": "d4"}]}
    DEVICES = [{"id": "d1", "name": "Celular da Ana", "identifiers": [["mobile_app", "abc"]]},
                 {"id": "d2", "name": "Relógio da Ana", "identifiers": [["mobile_app", "def"]]},
                 {"id": "d3", "name": "Roteador", "identifiers": [["unifi", "x"]]}]

    def test_slug_e_aparelhos(self):
        self.assertEqual(phone_notice.slug("Relógio da Ana"), "relogio_da_ana")
        self.assertEqual(phone_notice.slug(None), "")
        ap = phone_notice.devices(self.ENTITIES, self.DEVICES)
        self.assertEqual(ap["device_tracker.meu_celular"], {"nome": "Celular da Ana", "app": True})
        self.assertEqual(ap["device_tracker.roteador_beto"], {"nome": "Roteador", "app": False})
        self.assertNotIn("light.sala", ap)
        self.assertIsNone(phone_notice.devices(None, self.DEVICES), "sem os registros")
        self.assertEqual(phone_notice.devices({"entities": [{"ei": "device_tracker.x"}]}, []), {"device_tracker.x": None})

    def test_o_celular_pelo_aparelho_nao_pelo_rastreador(self):
        service_list = {"mobile_app_celular_da_ana", "mobile_app_relogio_da_ana", "mobile_app_meu_celular"}
        ap = phone_notice.devices(self.ENTITIES, self.DEVICES)
        self.assertEqual(phone_notice.phones(["device_tracker.meu_celular", "device_tracker.relogio"], service_list, ap),
                         ["mobile_app_celular_da_ana", "mobile_app_relogio_da_ana"], "o do aparelho, não o mobile_app_meu_celular antigo")
        self.assertEqual(phone_notice.phones(["device_tracker.roteador_beto"], service_list | {"mobile_app_roteador_beto"}, ap), [],
                         "o rastreador do roteador não é celular")
        self.assertEqual(phone_notice.phones(["device_tracker.celular_da_ana", "device_tracker.celular_da_ana"], {"mobile_app_celular_da_ana"}), ["mobile_app_celular_da_ana"],
                         "sem os registros, pelo id do rastreador")

    def test_pessoas_com_os_registros_e_sem_eles(self):
        def rest(method, full_path, body=None):
            if full_path == "/services":
                return [{"domain": "notify", "services": {"mobile_app_celular_da_ana": {}, "mobile_app_meu_celular": {}}}]
            return [{"entity_id": "person.ana", "attributes": {"friendly_name": "Ana", "user_id": "u1", "device_trackers": ["device_tracker.meu_celular"]}}]
        requests, logs = [], []

        def ws(cmd):
            requests.append(cmd["type"])
            return self.ENTITIES if cmd["type"] == "config/entity_registry/list_for_display" else self.DEVICES
        self.assertEqual(S.notices.Notices(rest, ws, lambda *a: None).people_list()[0]["celulares"], ["mobile_app_celular_da_ana"])
        self.assertEqual(requests, ["config/entity_registry/list_for_display", "config/device_registry/list"])

        def ws_down(cmd):
            raise OSError("fora do ar")
        av = S.notices.Notices(rest, ws_down, lambda *a: logs.append(" ".join(map(str, a))))
        self.assertEqual(av.people_list()[0]["celulares"], ["mobile_app_meu_celular"], "sem os registros, pelo id do rastreador")
        self.assertIn("sem os registros", logs[0])

    def test_o_servidor_pergunta_pela_api_websocket(self):
        with mock.patch.object(S.ws_ha, "ask", return_value={"ok": 1}) as p:
            self.assertEqual(S.NOTICES.ws({"type": "x"}), {"ok": 1})
        p.assert_called_once_with(S.HA_WS, S.TOKEN, {"type": "x"})


class TestTool(Base):
    def use(self, args, st_expected=200):
        self.ask_for("POST", "/api/ajustes", {"correria": True})
        st, r = self.ask_for("POST", "/api/integracao/ferramentas", {"nome": "novidades", "argumentos": args},
                           hdr={"Authorization": "Bearer " + S.CORRERIA.key()})
        self.assertEqual(st, st_expected, r)
        return r.get("texto") or r.get("erro")

    def test_le_o_que_foi_achado_e_as_opcoes(self):
        self.enable(nov_cada=3, nov_hora="08:30", nov_aviso=True, nov_para=["person.ana"])
        self.ask_for("POST", "/api/ajustes", {"correria": True})
        item_list = self.ask_for("GET", "/api/integracao/ferramentas", hdr={"Authorization": "Bearer " + S.CORRERIA.key()})[1]["ferramentas"]
        f = next(f for f in item_list if f["nome"] == "novidades")
        self.assertFalse(f["grava"], "só lê")
        self.assertTrue(S.features(S.read())["novidades"])
        t = self.use({})
        self.assertIn("conferir a cada 3 dias, às 08:30; aviso no celular para Ana (só as grandes).", t)
        self.assertIn(f"- Torre do Relógio ({self.tower}): ainda não conferido.", t)
        self.assertNotIn("Ilha dos Ventos", t, "o jogado não é acompanhado")
        # com jogo e buscar: procura agora (a IA), e o guardado há menos de 3 dias vale depois
        self.ia(json.dumps(response({"tipo": "expansao", "titulo": "Expansão do deserto", "data": "2026-11-18", "resumo": "Duas regiões novas."})))
        t = self.use({"jogo": "torre do relogio", "buscar": True})
        self.assertIn("conferido em 24/11/2026): 1 novidade(s), 1 nova(s)", t)
        self.assertIn("· [nova] Expansão, 18 nov. 2026: Expansão do deserto. Duas regiões novas. (fonte: https://exemplo.com/0)", t)
        self.use({"jogo": self.tower, "buscar": True})
        self.assertEqual(len(self.requests), 1, "o guardado: sem chamar a IA de novo")
        self.assertIn("Diga qual jogo", self.use({"buscar": True}, 400))
        self.assertIn("Nenhum título", self.use({"jogo": "Jogo que não existe"}, 400))
        # O número que a pessoa escreveu no Outro
        self.ask_for("POST", "/api/ajustes", {"nov_cada": 10})
        self.assertIn("conferir a cada 10 dias, às 08:30;", self.use({}))
        # sem ninguém para avisar e só pedindo
        self.ask_for("POST", "/api/ajustes", {"nov_cada": 0})
        self.assertIn("conferir só quando eu pedir; sem aviso no celular.", self.use({}))
        self.ask_for("POST", "/api/novidades", {"acao": "acompanhar", "id": self.tower, "sim": False})
        self.assertIn("Nenhum jogo acompanhado", self.use({}))
        # as opções pela conversa
        self.assertIn('"novidades_dos_jogos": true', self.use_tool_short("opcoes", {}))
        # Os dias das duas conferências, também os que não são uma das opções prontas
        t = self.use_tool_short("mudar_opcoes", {"novidades_a_cada": 45, "menor_preco_a_cada": 0})
        self.assertEqual(t, "Opções mudadas: conferir as novidades dos jogos a cada 45 dias; conferir os preços só quando pedir.")
        o = json.loads(self.use_tool_short("opcoes", {}))
        self.assertEqual((o["novidades_a_cada"], o["menor_preco_a_cada"]), (45, 0))
        self.assertIn("conferir a cada 45 dias", self.use({}))
        st, r = self.ask_for("POST", "/api/integracao/ferramentas", {"nome": "mudar_opcoes", "argumentos": {"novidades_a_cada": 366}}, hdr={"Authorization": "Bearer " + S.CORRERIA.key()})
        self.assertEqual((st, r["erro"]), (400, "novidades_a_cada vai de 0 a 365."))
        self.assertIn("novidades dos jogos desligado", self.use_tool_short("mudar_opcoes", {"novidades_dos_jogos": False}))
        self.assertNotIn("novidades", [f["nome"] for f in self.ask_for("GET", "/api/integracao/ferramentas", hdr={"Authorization": "Bearer " + S.CORRERIA.key()})[1]["ferramentas"]])

    def use_tool_short(self, name, args):
        return self.ask_for("POST", "/api/integracao/ferramentas", {"nome": name, "argumentos": args}, hdr={"Authorization": "Bearer " + S.CORRERIA.key()})[1]["texto"]

    def test_a_ia_simulada_conta_no_uso(self):
        self.enable()
        self.ask_for("POST", "/api/novidades", {"acao": "buscar", "id": self.tower})
        g = S.news_read_state()["jogos"][self.tower]
        self.assertEqual([n["tipo"] for n in g["novidades"]], ["evento", "temporada", "atualizacao"])
        self.assertEqual(g["novidades"][0]["data"], "2026-12-04", "as datas contadas de hoje")
        self.assertEqual(self.ask_for("GET", "/api/uso")[1]["hoje"]["tipos"], {"novidades": 1})

    def test_arquivo_estragado_e_falha_das_pessoas(self):
        self.enable(nov_aviso=True, nov_para=["person.ana"])
        with open(S.NEWS_ITEMS_FILE, "w", encoding="utf-8") as f:
            f.write("[1, 2")
        self.assertEqual(S.news_read_state(), {"jogos": {}, "acompanhar": {}})
        with open(S.NEWS_ITEMS_FILE, "w", encoding="utf-8") as f:
            f.write('["lista"]')
        self.assertEqual(S.news_read_state()["jogos"], {})
        with mock.patch.object(S.NOTICES, "people_list", side_effect=ValueError("sem o Home Assistant")):
            self.assertEqual(S.news_notify([("Torre do Relógio", [{"tipo": "temporada", "titulo": "T"}])]), 0)
        with mock.patch.object(S.NOTICES, "people_list", return_value=[{"id": "person.ana", "nome": "Ana", "user_id": "u-ana", "celulares": []}]):
            self.assertEqual(S.news_notify([("Torre do Relógio", [{"tipo": "temporada", "titulo": "T"}])]), 0, "sem celular")
        with mock.patch.object(S.NOTICES, "submit", return_value=0):
            _st, r = self.ask_for("POST", "/api/novidades", {"acao": "testar"})
        self.assertIn("não aceitou o aviso", r["erro"])
        # a conferência numa thread que cai diz o erro
        with mock.patch.object(S, "news_check", side_effect=RuntimeError("quebrou")):
            S.news_check_safe()
        self.assertEqual((S.NEWS_JOB["ativo"], S.NEWS_JOB["erro"]), (False, "quebrou"))
