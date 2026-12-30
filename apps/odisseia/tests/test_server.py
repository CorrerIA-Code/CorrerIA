"""O servidor de verdade (HTTP) com o TMDB de mentira: a chave, a busca, adicionar, mudar, as capas, os Dados e o CorrerIA."""
import base64
import io
import json
import os
import struct
import sys
import threading
import time
import unittest
import zipfile
from pathlib import Path
from datetime import date
import unittest.mock as mock

from tests import support
from tests.support import S, ask_for


class TestServer(unittest.TestCase):
    def setUp(self):
        support.clear()
        self.base = support.Server.do_upload()

    def get(self, route, **k):
        return ask_for(self.base, "GET", route, **k)

    def post(self, route, body=None, **k):
        return ask_for(self.base, "POST", route, body if body is not None else {}, **k)

    def key(self):
        st, r = self.post("/api/tmdb", {"chave": support.KEY})
        self.assertEqual(st, 200, r)
        return r

    def add(self, kind, n, situation="quero"):
        st, r = self.post("/api/titulo", {"acao": "adicionar", "tipo": kind, "tmdb": n, "situacao": situation})
        self.assertEqual(st, 200, r)
        return r["titulo"]

    def test_estado_e_a_chave(self):
        st, e = self.get("/api/estado")
        self.assertEqual((st, e["versao"], e["tmdb"], e["titulos"], e["eu"]), (200, S.VERSION, {"chave": False, "fim": "", "erro": ""}, [], "person.ana"))
        self.assertEqual([p["nome"] for p in e["pessoas"]], ["Ana", "Beto"])
        st, r = self.get("/api/busca?q=mar")
        self.assertEqual((st, r["erro"]), (502, "Falta a chave do TMDB. Cole a chave em Mais › Configurações › Integrações."))
        st, r = self.post("/api/tmdb", {"chave": "b" * 32})
        self.assertEqual(st, 502)
        self.assertIn("não aceitou", r["erro"])
        self.assertFalse(os.path.exists(S.SECRETS_PATH), "a chave que não vale não fica")
        st, r = self.post("/api/tmdb", {"chave": "isto <não> é chave"})
        self.assertEqual(st, 400)
        r = self.key()
        self.assertEqual(r["tmdb"], {"chave": True, "fim": "••••aaaa", "erro": ""})
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(oct(os.stat(S.SECRETS_PATH).st_mode & 0o777), "0o600")
        _, e = self.get("/api/estado")
        self.assertNotIn(support.KEY, json.dumps(e), "a chave nunca volta para a tela")
        self.assertEqual(self.post("/api/tmdb", {"chave": ""})[1]["tmdb"]["chave"], False)

    def test_buscar_adicionar_e_mudar(self):
        self.key()
        st, r = self.get("/api/busca?q=mar")
        self.assertEqual([(x["nome"], x["ja"]) for x in r["resultados"]], [("Mar de Estrelas", None)])
        t = self.add("serie", 202, "quero")
        self.assertEqual((t["nome"], t["quem"], t["situacao"]), ("Mar de Estrelas", ["person.ana"], "quero"), "quem adiciona vê")
        st, capa = self.get("/api/capa/" + t["capa"])
        self.assertTrue(capa.startswith(b"\xff\xd8\xff"))
        self.assertEqual(self.get("/api/busca?q=mar")[1]["resultados"][0]["ja"], t["id"])
        st, r = self.post("/api/titulo", {"acao": "adicionar", "tipo": "serie", "tmdb": 202})
        self.assertEqual((r["novo"], r["titulo"]["id"]), (False, t["id"]))
        st, r = self.post("/api/titulo", {"acao": "proximo", "id": t["id"]})
        self.assertEqual((r["titulo"]["temp"], r["titulo"]["ep"]), (1, 1))
        st, r = self.post("/api/categorias", {"acao": "nova", "tipo": "serie", "nome": "Para ver a dois"})
        cat = r["categorias"]["serie"][0]["id"]
        st, r = self.post("/api/titulo", {"acao": "mudar", "id": t["id"], "campos": {"categoria": cat, "quem": ["person.beto"]}})
        self.assertEqual((st, r["titulo"]["categoria"], r["titulo"]["quem"]), (200, cat, ["person.beto"]))
        self.assertEqual(self.post("/api/titulo", {"acao": "mudar", "id": t["id"], "campos": {"categoria": "c000000"}})[0], 400)
        self.assertEqual(self.post("/api/categorias", {"acao": "nova", "tipo": "serie", "nome": "para ver a dois"})[0], 400)
        self.assertEqual(self.get("/api/estado")[1]["categorias"]["serie"][0]["nome"], "Para ver a dois")
        st, r = self.post("/api/titulo", {"acao": "mudar", "id": t["id"], "campos": {"quem": ["person.zeca"]}})
        self.assertEqual(st, 400)
        self.assertEqual(self.get("/api/rev")[1]["rev"], S.read()["rev"])
        for body in ({"acao": "voar", "id": t["id"]}, {"acao": "mudar", "id": "t00000000", "campos": {}}, {"acao": "adicionar", "tipo": "filme", "tmdb": "x"},
                      {"acao": "adicionar", "tipo": "filme", "tmdb": 101, "situacao": "talvez"}):
            self.assertEqual(self.post("/api/titulo", body)[0], 400, body)
        st, r = self.post("/api/titulo", {"acao": "adicionar", "tipo": "filme", "tmdb": 999})
        self.assertEqual(st, 502)
        self.assertEqual(self.get("/api/estado")[1]["tmdb"]["erro"], "O TMDB não achou esse título.")

    def test_capas_da_busca(self):
        self.key()
        before = len(support.TMDB.requests)  # os testes da tela, antes deste na mesma rodada, já pediram a mesma capa
        st, img = self.get("/api/img/w185/estrelas.jpg")
        st2, _img2 = self.get("/api/img/w185/estrelas.jpg")
        self.assertEqual((st, st2), (200, 200))
        self.assertTrue(img.startswith(b"\xff\xd8\xff"))
        self.assertEqual(len([p for p in support.TMDB.requests[before:] if p[0] == "/t/p/w185/estrelas.jpg"]), 1, "a segunda vem da memória")
        self.assertEqual(self.get("/api/img/w185/nada.jpg")[0], 404)
        self.assertEqual(self.get("/api/img/w500/estrelas.jpg")[0], 404, "só os tamanhos pequenos")
        self.assertEqual(self.get("/api/img/w92/../x.jpg")[0], 404)
        S.IMGS.clear()
        S.IMGS.update({str(i): b"" for i in range(300)})
        self.assertEqual(self.get("/api/img/w92/farol.jpg")[0], 200)
        self.assertEqual(len(S.IMGS), 300, "até 300 na memória")

    def test_atualizar_e_apagar(self):
        self.key()
        t = self.add("serie", 202)
        os.remove(S.cover_path(t["capa"]))
        st, r = self.post("/api/titulo", {"acao": "atualizar", "id": t["id"]})
        self.assertEqual(st, 200)
        self.assertTrue(os.path.exists(S.cover_path(r["titulo"]["capa"])), "a capa que sumiu volta")
        st, r = self.post("/api/titulo", {"acao": "apagar", "id": t["id"]})
        self.assertEqual((st, r["titulo"]), (200, None))
        self.assertFalse(os.path.exists(S.cover_path(t["capa"])), "a capa sai junto")
        self.assertEqual(self.get("/api/capa/" + t["capa"])[0], 404)
        self.assertEqual(self.post("/api/titulo", {"acao": "atualizar", "id": t["id"]})[0], 400)

    def test_dados(self):
        self.key()
        t = self.add("filme", 101)
        st, z = self.get("/api/dados/exportar")
        with zipfile.ZipFile(io.BytesIO(z)) as file:
            self.assertEqual(sorted(file.namelist()), sorted(["odisseia.json", "manifesto.json", "capas/" + t["capa"]]))
            self.assertNotIn(support.KEY.encode(), file.read("odisseia.json"), "a chave não vai no arquivo")
        st, r = self.post("/api/dados/backup")
        self.assertEqual((st, len(r["backups"])), (200, 1))
        self.add("serie", 204)
        st, r = self.post("/api/dados/importar", {"arquivo": base64.b64encode(z).decode()})
        self.assertEqual(st, 200)
        e = self.get("/api/estado")[1]
        self.assertEqual([x["nome"] for x in e["titulos"]], ["A Grande Viagem"])
        versions = self.get("/api/dados")[1]["versoes"]
        self.assertIn("antes de importar", [v["motivo"] for v in versions])
        v = next(v for v in versions if v["motivo"] == "antes de importar")
        st, r = self.post("/api/dados/restaurar", {"origem": "versao", "nome": v["nome"]})
        self.assertEqual(st, 200)
        self.assertEqual(sorted(x["nome"] for x in self.get("/api/estado")[1]["titulos"]), ["A Grande Viagem", "Casa no Morro"])
        self.post("/api/dados/restaurar", {"origem": "backup", "nome": self.get("/api/dados")[1]["backups"][0]["nome"]})
        self.assertEqual([x["nome"] for x in self.get("/api/estado")[1]["titulos"]], ["A Grande Viagem"])
        self.assertTrue(os.path.exists(S.cover_path(t["capa"])))
        st, r = self.post("/api/dados/importar", {"arquivo": base64.b64encode(json.dumps(S.read()).encode()).decode()})
        self.assertEqual(st, 200, "também só o odisseia.json")
        # Os erros do Importar iguais nos 8 apps
        is_not = "Este arquivo não é um backup do OdisseIA. Escolha o arquivo de um Exportar ou de um backup."
        for body, error in (({"arquivo": "@@"}, "Não consegui ler o arquivo."),
                            ({"arquivo": base64.b64encode(b"PK\x03\x04lixo").decode()}, "O arquivo está incompleto ou não é um backup. Baixe de novo e tente outra vez."),
                            ({"arquivo": base64.b64encode(b"[1]").decode()}, is_not), ({"arquivo": base64.b64encode(b"\xff").decode()}, is_not)):
            st, r = self.post("/api/dados/importar", body)
            self.assertEqual((st, r["erro"]), (400, error))
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as file:
            file.writestr("outro.json", "{}")
        self.assertEqual(self.post("/api/dados/importar", {"arquivo": base64.b64encode(buf.getvalue()).decode()})[1]["erro"], is_not)
        self.assertEqual(self.post("/api/dados/restaurar", {"origem": "backup", "nome": "../x"})[0], 400)
        self.assertEqual(self.post("/api/dados/restaurar", {"origem": "backup", "nome": "odisseia-2000-01-01-000000.zip"})[0], 400)
        self.assertEqual(self.post("/api/dados/zerar", {})[0], 400)
        S.write_conversation({"mensagens": [{"papel": "eu", "texto": "Oi"}], "pendente": None})
        st, r = self.post("/api/dados/zerar", {"confirmar": True})
        self.assertEqual((st, self.get("/api/estado")[1]["titulos"]), (200, []))
        self.assertFalse(os.path.exists(S.cover_path(t["capa"])))
        self.assertTrue(self.get("/api/estado")[1]["tmdb"]["chave"], "a chave fica")
        # A Conversa sai junto
        self.assertEqual(S.read_conversation()["mensagens"], [], "a Conversa sai junto")
        self.assertIn("antes de começar do zero", [v["motivo"] for v in S.versions()])
        names = iter(f"odisseia-2026-11-{i:02d}-120000.zip" for i in range(1, 13))
        with mock.patch.object(S, "zip_name", lambda: next(names)):
            for _ in range(12):
                S.make_backup()
        self.assertEqual(len(S.backups()), 10)
        for v in S.versions():
            os.remove(os.path.join(S.VERSIONS, v["nome"]))
        # As 3 automáticas e, à parte, as 3 de antes; uma automática não tira a de antes
        with mock.patch.object(S, "datetime", wraps=S.datetime) as dt:
            for i, reason in enumerate(["antes de importar"] * 4 + ["automatica"] * 5):
                dt.now.return_value = S.datetime(2030, 1, 1, 12, 0, i)
                S.store_version(reason)
        self.assertEqual([v["em"][-2:] for v in S.versions()], ["08", "07", "06", "03", "02", "01"])

    def test_versao_automatica_a_cada_10_minutos(self):
        """Uma cópia a cada 10 minutos de uso (antes, uma por dia)."""
        S._auto_version["em"] = 1e12
        S.save_titles(S.read())  # o arquivo existe
        now = [10_000.0]
        with mock.patch.object(S.time, "time", lambda: now[0]):
            S._auto_version["em"] = 0.0
            S.save_titles(S.read())
            n = len(S.versions())
            self.assertEqual(S.versions()[0]["motivo"], "automática")
            now[0] += 300
            S.save_titles(S.read())
            self.assertEqual(len(S.versions()), n, "antes de 10 minutos, nenhuma nova")
            now[0] += 301
            with mock.patch.object(S, "datetime", wraps=S.datetime) as dt:
                dt.now.return_value = S.datetime(2030, 1, 1, 12, 0, 0)
                S.save_titles(S.read())
            self.assertEqual(len(S.versions()), min(n + 1, 3), "depois de 10 minutos, outra")

    def test_ajustes(self):
        _st, r = self.post("/api/ajustes", {"cor": "azul"})
        self.assertEqual((r["ajustes"]["cor"], r["ajustes"]["cor_dia"]), ("azul", False))
        self.assertEqual(self.post("/api/ajustes", {"cor": "Azul!"})[0], 400)
        self.assertEqual(self.post("/api/ajustes", {"quem": "sim"})[0], 400)
        self.assertFalse(self.post("/api/ajustes", {"quem": False})[1]["ajustes"]["quem"])

    def test_rotas_e_arquivos(self):
        st, html = self.get("/")
        self.assertIn(b"OdisseIA", html)
        self.assertEqual(self.get("/buscar")[1], html, "um caminho sem arquivo abre a tela")
        self.assertEqual(self.get("/../server.py")[0], 404)
        self.assertEqual(self.get("/nada.js")[0], 404)
        self.assertEqual(self.get("/api/nada")[0], 404)
        self.assertEqual(self.post("/api/nada")[0], 404)
        self.assertEqual(self.post("/api/titulo", [1])[0], 400)
        st, _css = self.get("/styles.css")
        self.assertEqual(st, 200)
        self.assertEqual(ask_for(self.base, "HEAD", "/")[0], 200)
        import gzip as _gzip, http.client, urllib.parse
        u = urllib.parse.urlparse(self.base)
        c = http.client.HTTPConnection(u.hostname, u.port, timeout=5)
        c.request("GET", "/", headers={"Accept-Encoding": "gzip"})
        r = c.getresponse()
        raw = r.read()
        self.assertEqual((r.status, r.getheader("Content-Encoding"), r.getheader("Vary")), (200, "gzip", "Accept-Encoding"))
        self.assertEqual(r.getheader("X-Content-Type-Options"), "nosniff")
        self.assertEqual(r.getheader("Referrer-Policy"), "same-origin")
        self.assertEqual(r.getheader("Cross-Origin-Resource-Policy"), "same-origin")
        self.assertIn("frame-ancestors 'self'", r.getheader("Content-Security-Policy") or "")
        self.assertIn("geolocation=()", r.getheader("Permissions-Policy") or "")
        self.assertIn(b"OdisseIA", _gzip.decompress(raw))
        c.request("GET", "/", headers={"If-None-Match": r.getheader("ETag")})
        r304 = c.getresponse()
        r304.read()
        self.assertEqual(r304.status, 304)
        # o 304 leva a mesma CSP: o navegador troca a guardada pela do 304, e sem os hashes os scripts da página não rodavam
        self.assertEqual(r304.getheader("Content-Security-Policy"), r.getheader("Content-Security-Policy"))
        c.close()

    def test_fora_do_ingress(self):
        with mock.patch.object(S, "DEV", False), mock.patch.object(S, "ALLOWED", set()):
            self.assertEqual(self.get("/api/estado")[0], 403)

    def test_pessoas_do_home_assistant(self):
        states = [{"entity_id": "person.ana", "state": "home", "attributes": {"friendly_name": "Ana Lima", "user_id": "u1"}}, {"entity_id": "light.sala"},
                   {"entity_id": "person.beto", "attributes": {}}]
        with mock.patch.object(S, "TOKEN", "x"), mock.patch.object(S, "ha_get", return_value=states):
            S._people.update(v=None, t=0)
            self.assertEqual(S.people_list(), [{"id": "person.ana", "nome": "Ana Lima", "usuario": "u1", "em_casa": True}, {"id": "person.beto", "nome": "beto", "usuario": "", "em_casa": False}])
            self.assertEqual(S.me("u1"), "person.ana")
        with mock.patch.object(S, "TOKEN", "x"), mock.patch.object(S, "ha_get", side_effect=OSError("fora")):
            S._people.update(v=None, t=0)
            self.assertEqual(S.people_list(), [])
        S._people.update(v=None, t=0)

    def test_laco_escolhe_quem_atualizar(self):
        from datetime import datetime
        now = datetime(2026, 11, 24, 10)
        base = {"tmdb": 1, "tipo": "serie", "situacao": "quero", "tmdb_em": "2026-11-23T20:00:00"}
        self.assertFalse(S.needs_refresh(base, now))
        self.assertTrue(S.needs_refresh(dict(base, tmdb_em="2026-11-23T09:00:00"), now))
        self.assertFalse(S.needs_refresh(dict(base, tipo="filme", data="2020-01-01", tmdb_em="2026-11-20T09:00:00"), now))
        self.assertTrue(S.needs_refresh(dict(base, tipo="filme", data="2020-01-01", tmdb_em="2026-11-10T09:00:00"), now))
        self.assertFalse(S.needs_refresh(dict(base, situacao="visto", tmdb_em="2026-11-20T09:00:00"), now), "a série vista: de semana em semana")
        self.assertTrue(S.needs_refresh(dict(base, tmdb_em="ontem"), now))
        self.assertFalse(S.needs_refresh(dict(base, tmdb=None), now))


class TestCorrerIA(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()

    def tool_def(self, method, body=None, key=None):
        hdr = {"Authorization": "Bearer " + (key or S.CORRERIA.key()), "X-App": "CorrerIA"}
        return ask_for(self.base, method, "/api/integracao/ferramentas", body, hdr=hdr)

    def use(self, name, arguments=None, person=None):
        return self.tool_def("POST", {"nome": name, "argumentos": arguments or {}, "pessoa": person or {"id": "person.beto", "nome": "Beto"}, "cliente": "WhatsApp"})

    def test_ligar_e_usar(self):
        self.assertEqual(self.tool_def("GET")[0], 401, "desligado")
        ask_for(self.base, "POST", "/api/ajustes", {"correria": True})
        file = os.path.join(S.SHARE_DIR, "correria.json")
        c = json.loads(Path(file).read_text(encoding="utf-8"))
        self.assertEqual((c["app"], c["nome"], c["url"], c["ferramentas"], c["chave"]), ("odisseia", "OdisseIA", "http://odisseia-teste:8099", "/api/integracao/ferramentas", S.CORRERIA.key()))
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(oct(os.stat(file).st_mode & 0o777), "0o600")
        self.assertEqual(self.tool_def("GET", key="errada")[0], 401)
        st, r = self.tool_def("GET")
        self.assertEqual([f["nome"] for f in r["ferramentas"]], ["resumo", "agora", "buscar", "ver", "lista_pronta", "adicionar", "adicionar_colecao", "sugerir", "marcar", "marcar_varios", "proximo_episodio", "categoria", "apagar_varios", "apagar", "opcoes", "mudar_opcoes", "graficos", "indicadores", "cotas", "atualizar_titulo", "desfazer_apagar", "fazer_backup", "como_usar"])
        self.assertEqual(self.use("resumo")[1]["texto"], "A lista da casa está vazia.")
        self.assertEqual(json.loads(self.use("agora")[1]["texto"]), {"linhas": [], "total": 0})
        self.assertEqual(S.CORRERIA.last["nome"], "resumo", "0.19.0: o agora não conta como uso")
        self.assertIn("Falta a chave do TMDB", self.use("adicionar", {"nome": "Mar de Estrelas"})[1]["erro"])
        ask_for(self.base, "POST", "/api/tmdb", {"chave": support.KEY})
        st, r = self.use("adicionar", {"nome": "mar de estrelas", "situacao": "quero"})
        self.assertEqual(st, 200, r)
        self.assertRegex(r["texto"], r"^Adicionado: t[0-9a-f]{8} \| Mar de Estrelas \(2023\) · série · quero ver · Beto$")
        t = S.read()["titulos"][0]
        self.assertTrue(t["capa"] and os.path.exists(S.cover_path(t["capa"])))
        self.assertIn("Já está na lista", self.use("adicionar", {"nome": "Mar de Estrelas"})[1]["texto"])
        self.assertIn("Não achei", self.use("adicionar", {"nome": "Nada Assim", "tipo": "filme"})[1]["erro"])
        r = self.use("adicionar", {"nome": "The Long Trip", "ano": 2020, "quem": ["ana", "Beto"]})[1]
        self.assertIn("A Grande Viagem (2019) · filme · quero ver · Ana, Beto", r["texto"])
        self.assertIn("parou em T1 E1", self.use("proximo_episodio", {"titulo": "mar"})[1]["texto"] + self.use("buscar", {"tipo": "serie"})[1]["texto"])
        ask_for(self.base, "POST", "/api/categorias", {"acao": "nova", "tipo": "serie", "nome": "Para ver a dois"})
        r = self.use("marcar", {"titulo": "Mar de Estrelas", "temporada": 2, "episodio": 2, "categoria": "para ver a dois"})[1]
        self.assertIn("parou em T2 E2 · Para ver a dois", r["texto"])
        self.assertEqual(self.use("buscar", {"categoria": "Para ver a dois"})[1]["texto"].count("\n- "), 1)
        self.assertIn("Ana, Beto", self.use("marcar", {"titulo": "mar", "quem": ["todos"]})[1]["texto"], "«todos» é a casa toda")
        self.assertIn("todos os episódios que saíram", self.use("proximo_episodio", {"titulo": "mar"})[1]["erro"])
        r = self.use("resumo")[1]["texto"]
        self.assertIn("2 títulos (filmes: 1 quero ver, 0 visto; séries: 1 quero ver, 0 visto).", r)
        self.assertIn("Séries em andamento:\n- ", r)
        self.assertIn("Categorias da casa: séries: Para ver a dois.", r)
        self.assertIn("27/11/2026: Mar de Estrelas T2 E3", r)
        v = self.use("ver", {"titulo": "grande viagem"})[1]["texto"]
        self.assertIn("Onde assistir no Brasil (JustWatch): assinatura: Cine Lumen; alugar: Loja Pipoca.", v)
        self.assertIn("Duração: 132 min.", v)
        # Onde (o serviço) e por_servico (quantos de cada assinatura)
        r = self.use("buscar", {"onde": "lumen", "tipo": "filme"})[1]["texto"]
        self.assertIn("A Grande Viagem", r)
        self.assertIn("Onde assistir no Brasil (JustWatch): assinatura: Cine Lumen", r)
        self.assertEqual(self.use("buscar", {"onde": "pipoca"})[1]["texto"], "Nenhum título com esses filtros.", "alugar não conta")
        r = self.use("buscar", {"situacao": "quero", "por_servico": True})[1]["texto"]
        self.assertIn(", por assinatura (pelo que a JustWatch sabe):", r)
        self.assertIn("- Cine Lumen: ", r)
        self.assertEqual(self.use("buscar", {"texto": "zzz", "por_servico": True})[1]["texto"], "Nenhum título com esses filtros.")
        v = self.use("ver", {"titulo": "mar"})[1]["texto"]
        self.assertIn("Temporadas: T1 (3 ep.), T2 (4 ep.).", v)
        self.assertIn("Próximo: T2 E3 em 27/11/2026.", v)
        self.assertEqual(self.use("buscar", {"pessoa": "ana"})[1]["texto"].count("\n- "), 2, "a série é de todos agora")
        self.assertEqual(self.use("buscar", {"texto": "zzz"})[1]["texto"], "Nenhum título com esses filtros.")
        self.assertIn("Apagado: A Grande Viagem.", self.use("apagar", {"titulo": "A Grande Viagem"})[1]["texto"])
        self.assertEqual(len(S.read()["titulos"]), 1)
        self.assertEqual(S.CORRERIA.last["app"], "WhatsApp")
        for args, error in (({"titulo": "mar", "cor": "x"}, "Argumento desconhecido: cor"), ({}, "Falta: titulo"), ({"titulo": 3}, "texto"),
                           ({"titulo": "mar", "temporada": "2"}, "inteiro"), ({"titulo": "mar", "temporada": -1}, "temporada é 0 ou mais"),
                           ({"titulo": "mar", "categoria": "Terror"}, "não é uma categoria"), ({"titulo": "mar", "nota": 4}, "Argumento desconhecido: nota"),
                           ({"titulo": "mar", "situacao": "x"}, "situacao vale"), ({"titulo": "mar", "quem": "ana"}, "lista de nomes"),
                           ({"titulo": "mar", "quem": ["Zeca"]}, "não é uma pessoa"), ({"titulo": "mar"}, "Diga o que mudar"), ({"titulo": "nada"}, "Nenhum título"),
                           # a revisão: outra temporada sem o episódio ficava com o episódio da de antes
                           ({"titulo": "mar", "temporada": 1}, "Diga também o episódio da temporada 1")):
            st, r = self.use("marcar", args)
            self.assertEqual(st, 400, args)
            self.assertIn(error, r["erro"], args)
        self.assertEqual(self.use("voar")[0], 404)
        ask_for(self.base, "POST", "/api/ajustes", {"correria": False})
        self.assertFalse(os.path.exists(file))
        self.assertEqual(self.tool_def("GET")[0], 401)


if __name__ == "__main__":
    unittest.main()


class TestBorders(unittest.TestCase):
    def setUp(self):
        support.clear()
        self.base = support.Server.do_upload()

    def test_laco_atualiza_e_para_sem_internet(self):
        S.store_key(support.KEY)
        S.add({"tipo": "serie", "tmdb": 202, "situacao": "quero"})
        d = S.read()
        d["titulos"][0]["tmdb_em"] = "2000-01-01T00:00:00"
        d["titulos"][0]["proximo"] = None
        S.save_titles(d)
        laps = []

        def snooze(s):
            laps.append(s)
            if len(laps) > 3:
                raise SystemExit
        with mock.patch.object(S.time, "sleep", snooze), mock.patch.object(S, "wait", snooze), self.assertRaises(SystemExit):
            S.loop()
        self.assertEqual(S.read()["titulos"][0]["proximo"]["ep"], 3, "o laço buscou o próximo episódio")
        d = S.read()
        d["titulos"][0]["tmdb_em"] = "2000-01-01T00:00:00"
        S.save_titles(d)
        laps.clear()
        with mock.patch.object(S.time, "sleep", snooze), mock.patch.object(S, "wait", snooze), \
                mock.patch.object(S, "TMDB_API", "http://127.0.0.1:9/3"), self.assertRaises(SystemExit):
            S.loop()
        laps.clear()
        with mock.patch.object(S.time, "sleep", snooze), mock.patch.object(S, "wait", snooze), \
                mock.patch.object(S, "read", side_effect=RuntimeError("quebrou")), self.assertRaises(SystemExit):
            S.loop()

    def test_conexao_e_pessoa_pelo_nome(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ODISSEIA_URL_INTERNA")
            url, _ = S.CORRERIA.own_address()
        self.assertTrue(url.startswith("http://") and url.endswith(":8099"))
        S.CORRERIA.key()
        another = S.Connection()
        self.assertEqual(another.key(), S.CORRERIA.key(), "a chave fica no /data")
        with mock.patch.object(S.safe_files, "write", side_effect=OSError("cheio")):
            S.CORRERIA.publish(True)
        S.store_key(support.KEY)
        r = S.use_tool({"nome": "adicionar", "argumentos": {"nome": "Farol"}, "pessoa": {"nome": "ana"}})
        self.assertIn("· Ana", r["texto"])
        S.use_tool({"nome": "marcar", "argumentos": {"titulo": "farol", "notas": "Vimos no feriado."}})
        self.assertIn("Notas da casa: Vimos no feriado.", S.use_tool({"nome": "ver", "argumentos": {"titulo": "farol"}})["texto"])
        self.assertIn("1 títulos", S.use_tool({"nome": "buscar", "argumentos": {"situacao": "quero"}})["texto"])
        with mock.patch.object(S, "TMDB_API", "http://127.0.0.1:9/3"), self.assertRaisesRegex(S.tool_list.ToolError, "internet"):
            S.use_tool({"nome": "adicionar", "argumentos": {"nome": "Mar"}})

    def test_o_que_sobra(self):
        os.remove(S.DATABASE.file)  # sem dados ainda
        os.makedirs(S.VERSIONS, exist_ok=True)
        open(os.path.join(S.VERSIONS, "lixo.txt"), "w").close()
        self.assertEqual(S.versions(), [])
        S.store_version("sem arquivo")
        self.assertEqual(S.versions(), [], "sem dados ainda, nenhuma versão")
        with open(S.SECRETS_PATH, "w") as f:
            f.write("{quebrado")
        self.assertEqual(S.secrets(), {})
        with open(S.SECRETS_PATH, "w") as f:
            f.write("[1]")
        self.assertEqual(S.secrets(), {})
        d = S.read()
        d["titulos"].append(S.R.clean_title({"id": "t0000000a", "tipo": "filme", "nome": "Feito à mão"}))
        S.save_titles(d)
        self.assertEqual(ask_for(self.base, "POST", "/api/titulo", {"acao": "atualizar", "id": "t0000000a"})[1]["erro"], "Esse título não veio do TMDB.")
        self.assertEqual(ask_for(self.base, "POST", "/api/titulo", {"acao": "x"} | {"pad": "a" * (S.MAX_BODY + 10)})[0], 400)
        with mock.patch.object(S, "TOKEN", support.TOKEN), mock.patch.object(S, "HA_API", f"http://127.0.0.1:{support.TMDB.port}/3"):
            self.assertEqual(S.ha_get("/authentication"), {"success": True})
        t = {"id": "t0000000b", "capa": "t0000000b.png"}
        S.write_cover(t, b"\xff\xd8\xff\xe0x")
        self.assertEqual(t["capa"], "t0000000b.jpg", "a capa que muda de formato troca o arquivo")
        S.delete_cover("t0000000b.jpg")
        S.delete_cover("t0000000b.jpg")
        self.assertIsNone(S.write_cover(t, None))
        with open(S.cover_path("t0000000c.png"), "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\nx")
        st, b = ask_for(self.base, "GET", "/api/capa/t0000000c.png")
        self.assertEqual((st, b[:4]), (200, b"\x89PNG"))

    def test_main(self):
        srv = mock.MagicMock()
        # o _Servidor, não o ThreadingHTTPServer: com o de antes, o main subia o servidor de verdade na 8099 e o serve_forever parava a bateria ali
        with mock.patch.object(S, "Server", return_value=srv) as cls, mock.patch.object(S.threading, "Thread") as th:
            S.main()
        cls.assert_called_once()
        self.assertEqual(th.return_value.start.call_count, 8, "o laço de quem abre o app, o dos títulos, o dos sensores, o das Novidades dos jogos, o das lojas, o dos streamings, o das tabelas e o do backup sozinho")
        srv.serve_forever.assert_called_once()


class TestNews020(unittest.TestCase):
    """Já vi (a série inteira), as coleções, as listas prontas e O que controlar."""

    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()
        S.store_key(support.KEY)

    def get(self, route):
        return ask_for(self.base, "GET", route)

    def post(self, route, body):
        return ask_for(self.base, "POST", route, body)

    def test_serie_inteira_como_vista(self):
        _st, r = self.post("/api/titulo", {"acao": "adicionar", "tipo": "serie", "tmdb": 202, "situacao": "visto"})
        t = r["titulo"]
        self.assertEqual((t["situacao"], t["temp"], t["ep"], t["visto_em"]), ("visto", 2, 2, "2026-11-24"))

    def test_listas_prontas(self):
        st, r = self.get("/api/lista?nome=populares")
        self.assertEqual((st, [x["tipo"] for x in r["resultados"]], r["mais"]), (200, ["filme", "serie", "filme", "serie"], True))
        self.post("/api/titulo", {"acao": "adicionar", "tipo": "filme", "tmdb": 101, "situacao": "visto"})
        r = self.get("/api/lista?nome=populares&tipo=filme&pagina=1")[1]
        self.assertEqual((r["resultados"][0]["situacao"], r["resultados"][1]["ja"]), ("visto", None))
        self.assertFalse(self.get("/api/lista?nome=populares&tipo=filme&pagina=2")[1]["mais"])
        self.assertEqual(self.get("/api/lista?nome=nada")[0], 400)
        self.assertEqual(len(self.get("/api/lista?nome=alta&pagina=x")[1]["resultados"]), 2, "a página que não é número é a primeira")

    def test_colecao(self):
        self.post("/api/titulo", {"acao": "adicionar", "tipo": "filme", "tmdb": 101, "situacao": "quero"})
        st, r = self.get("/api/colecao?id=301")
        c = r["colecao"]
        self.assertEqual([(f["nome"], f["saiu"], f["situacao"]) for f in c["itens"]],
                         [("A Grande Viagem", True, "quero"), ("A Grande Viagem 2", True, None), ("A Grande Viagem 3", False, None)])
        self.assertEqual(self.get("/api/colecao?id=x")[0], 400)
        st, r = self.post("/api/titulo", {"acao": "adicionar_colecao", "colecao": 301, "situacao": "visto"})
        self.assertEqual((r["novos"], r["marcados"], r["ja"], r["fora"]), (1, 1, 0, 1))
        ts = {t["nome"]: t for t in S.read()["titulos"]}
        self.assertEqual(sorted(ts), ["A Grande Viagem", "A Grande Viagem 2"], "o que ainda não saiu fica de fora")
        self.assertTrue(all(t["situacao"] == "visto" for t in ts.values()))
        self.assertEqual(ts["A Grande Viagem"]["colecao"], {"id": 301, "nome": "Coleção A Grande Viagem", "capa": "/viagem.jpg"})
        st, r = self.post("/api/titulo", {"acao": "adicionar_colecao", "colecao": 301, "situacao": "quero"})
        self.assertEqual((r["novos"], r["ja"]), (1, 2), "Quero ver não mexe no que já estava")
        self.assertEqual(S.read()["titulos"][0]["nome"], "A Grande Viagem 3")
        rev = S.read()["rev"]
        _st, r = self.post("/api/titulo", {"acao": "adicionar_colecao", "colecao": 301, "situacao": "quero"})
        self.assertEqual((r["novos"], S.read()["rev"]), (0, rev), "nada a mudar, nada gravado")
        for body in ({"acao": "adicionar_colecao", "colecao": "x"}, {"acao": "adicionar_colecao", "colecao": 301, "situacao": "abandonado"}):
            self.assertEqual(self.post("/api/titulo", body)[0], 400)

    def test_o_que_controlar(self):
        self.post("/api/titulo", {"acao": "adicionar", "tipo": "filme", "tmdb": 101})
        self.post("/api/titulo", {"acao": "adicionar", "tipo": "serie", "tmdb": 202})
        st, r = self.post("/api/ajustes", {"tipos": {"filme": False, "jogo": False}})
        self.assertEqual(r["ajustes"]["tipos"], {"filme": False, "serie": True, "jogo": False, "livro": False})
        self.assertEqual([t["tipo"] for t in self.get("/api/estado")[1]["titulos"]], ["serie"])
        self.assertEqual(len(S.read()["titulos"]), 2, "desligar não apaga")
        self.assertEqual(self.post("/api/ajustes", {"tipos": {"serie": False}})[1]["erro"], "Deixe pelo menos um ligado.")
        self.assertEqual(self.post("/api/ajustes", {"tipos": {"musica": True}})[0], 400)
        st, r = self.post("/api/titulo", {"acao": "adicionar", "tipo": "filme", "tmdb": 103})
        self.assertEqual((st, r["erro"]), (400, "Filmes estão desligados em Opções › O que controlar."))
        self.assertEqual(self.post("/api/titulo", {"acao": "adicionar_colecao", "colecao": 301})[0], 400)
        self.assertEqual({x["tipo"] for x in self.get("/api/busca?q=grande")[1]["resultados"]}, set(), "sem filmes nem coleções")
        self.assertEqual({x["tipo"] for x in self.get("/api/lista?nome=populares")[1]["resultados"]}, {"serie"})
        r = S.use_tool({"nome": "buscar", "argumentos": {}})["texto"]
        self.assertNotIn("Grande Viagem", r)
        S.use_tool({"nome": "apagar", "argumentos": {"titulo": "mar"}})
        self.assertEqual([t["nome"] for t in S.read()["titulos"]], ["A Grande Viagem"], "o filme escondido continua guardado")
        with self.assertRaisesRegex(S.tool_list.ToolError, "desligados"):
            S.use_tool({"nome": "adicionar", "argumentos": {"nome": "Farol", "tipo": "filme"}})
        r = S.use_tool({"nome": "adicionar", "argumentos": {"nome": "casa no morro"}})["texto"]
        self.assertIn("Casa no Morro", r, "com um tipo só, ele vale")

    def test_ferramentas_novas(self):
        r = S.use_tool({"nome": "lista_pronta", "argumentos": {"lista": "avaliados", "tipo": "serie"}})["texto"]
        self.assertEqual(r, "Mais bem avaliados (TMDB):\n- Mar de Estrelas (2023) · série\n- Casa no Morro (2018) · série")
        r = S.use_tool({"nome": "adicionar_colecao", "argumentos": {"nome": "grande viagem", "situacao": "visto"}})["texto"]
        self.assertEqual(r, "Coleção A Grande Viagem: 2 filmes postos na lista como Visto, 1 ainda não saiu.")
        r = S.use_tool({"nome": "adicionar_colecao", "argumentos": {"nome": "grande viagem"}})["texto"]
        self.assertEqual(r, "Coleção A Grande Viagem: 1 filme posto na lista como Quero ver, 2 já estavam na lista.")
        r = S.use_tool({"nome": "lista_pronta", "argumentos": {"lista": "populares", "tipo": "filme"}})["texto"]
        self.assertIn("A Grande Viagem (2019) · filme · na lista: visto", r)
        with self.assertRaisesRegex(S.tool_list.ToolError, "Não achei a coleção"):
            S.use_tool({"nome": "adicionar_colecao", "argumentos": {"nome": "zzz"}})
        with mock.patch.object(S, "TMDB_API", "http://127.0.0.1:9/3"):
            for name, args in (("lista_pronta", {"lista": "alta"}), ("adicionar_colecao", {"nome": "x"})):
                with self.assertRaisesRegex(S.tool_list.ToolError, "internet"):
                    S.use_tool({"nome": name, "argumentos": args})
        self.assertEqual(S.tool_list.list_text("alta", []), "Em alta: nada agora.")
        self.assertEqual(S.tool_list.collection_text({"nome": "X", "novos": 0, "marcados": 1, "ja": 1, "fora": 2}, "visto"),
                         "X: 1 marcado como Visto, 1 já estava na lista, 2 ainda não saíram.")
        self.assertEqual(S.tool_list.collection_text({"nome": "X", "novos": 0, "marcados": 0, "ja": 0, "fora": 0}, "quero"), "X: nada a mudar.")


class TestNews030(unittest.TestCase):
    """A coleção de cada filme nas listas, a lista pronta Coleções e as categorias."""

    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()
        S.store_key(support.KEY)

    def test_colecao_de_cada_filme(self):
        r = ask_for(self.base, "GET", "/api/lista?nome=populares&tipo=filme&pagina=2")[1]
        self.assertEqual([(x["nome"], (x.get("colecao") or {}).get("id")) for x in r["resultados"]], [("A Grande Viagem 3", 301), ("Farol Distante", None)])
        ask_for(self.base, "GET", "/api/lista?nome=populares&tipo=filme")
        n = len([p for p in support.TMDB.requests if p[0] == "/3/movie/101"])
        ask_for(self.base, "GET", "/api/busca?q=grande")
        self.assertEqual(len([p for p in support.TMDB.requests if p[0] == "/3/movie/101"]), n, "os detalhes ficam guardados")
        self.assertNotIn("colecao", ask_for(self.base, "GET", "/api/lista?nome=populares&tipo=serie")[1]["resultados"][0])
        with mock.patch.object(S, "details", side_effect=S.T.TmdbError("x")):
            self.assertIsNone(S.with_collection([{"tipo": "filme", "tmdb": 1}])[0]["colecao"])
        S.DETAILS.update({(str(i), i): (0, {}) for i in range(3001)})
        S.DETAILS.pop(("filme", 103), None)
        S.details("filme", 103)
        self.assertEqual(len(S.DETAILS), 1, "passou de 3000: começa de novo")

    def test_lista_de_colecoes(self):
        r = ask_for(self.base, "GET", "/api/lista?nome=colecoes")[1]
        self.assertEqual([(x["tipo"], x["nome"], x["capa"]) for x in r["resultados"]], [("colecao", "Coleção A Grande Viagem", "/viagem.jpg")], "uma vez só")
        self.assertTrue(r["mais"])
        self.assertFalse(ask_for(self.base, "GET", "/api/lista?nome=colecoes&pagina=9")[1]["mais"])
        self.assertTrue(ask_for(self.base, "GET", "/api/lista?nome=colecoes&pagina=x")[1]["mais"])
        ask_for(self.base, "POST", "/api/ajustes", {"tipos": {"filme": False}})
        self.assertEqual(ask_for(self.base, "GET", "/api/lista?nome=colecoes")[1], {"resultados": [], "mais": False})

    def test_categorias(self):
        st, r = ask_for(self.base, "POST", "/api/categorias", {"acao": "nova", "tipo": "filme", "nome": "Clássicos"})
        c = r["categorias"]["filme"][0]
        self.assertEqual((st, c["nome"]), (200, "Clássicos"))
        S.add({"tipo": "filme", "tmdb": 101})
        t = S.read()["titulos"][0]
        ask_for(self.base, "POST", "/api/titulo", {"acao": "mudar", "id": t["id"], "campos": {"categoria": c["id"]}})
        st, r = ask_for(self.base, "POST", "/api/categorias", {"acao": "renomear", "id": c["id"], "nome": "Os clássicos"})
        self.assertEqual(r["categorias"]["filme"][0]["nome"], "Os clássicos")
        st, r = ask_for(self.base, "POST", "/api/categorias", {"acao": "apagar", "id": c["id"]})
        self.assertEqual((r["categorias"]["filme"], S.read()["titulos"][0]["categoria"]), ([], ""))
        self.assertEqual(ask_for(self.base, "POST", "/api/categorias", {"acao": "voar"})[0], 400)
        ask_for(self.base, "POST", "/api/categorias", {"acao": "nova", "tipo": "filme", "nome": "Suspense"})
        r = S.use_tool({"nome": "adicionar", "argumentos": {"nome": "farol", "categoria": "suspense"}})["texto"]
        self.assertIn("Farol Distante (2021) · filme · quero ver · Suspense", r)
        with self.assertRaisesRegex(S.tool_list.ToolError, "não é uma categoria"):
            S.use_tool({"nome": "adicionar", "argumentos": {"nome": "grande viagem 2", "categoria": "Terror"}})


class TestNews040(unittest.TestCase):
    """Os jogos (o IGDB), o Alterar de vários títulos e a cor das categorias."""

    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()
        S.store_key(support.KEY)
        S.store_igdb(support.IGDB_ID, support.IGDB_SECRET)

    def get(self, route):
        return ask_for(self.base, "GET", route)

    def post(self, route, body):
        return ask_for(self.base, "POST", route, body)

    def test_conta_do_igdb(self):
        S.store_igdb("", "")
        self.assertEqual(self.get("/api/estado")[1]["igdb"], {"chave": False, "fim": "", "erro": ""})
        self.assertEqual(self.post("/api/igdb", {"cliente": "curto", "segredo": "x"})[0], 400)
        st, r = self.post("/api/igdb", {"cliente": support.IGDB_ID, "segredo": "segredoerrado0000"})
        self.assertEqual((st, "Twitch não aceitou" in r["erro"]), (502, True))
        self.assertEqual(S.igdb_account(), ("", ""), "uma conta que não vale não fica guardada")
        st, r = self.post("/api/igdb", {"cliente": support.IGDB_ID, "segredo": support.IGDB_SECRET})
        self.assertEqual(r["igdb"], {"chave": True, "fim": "••••abcd", "erro": ""})
        self.assertNotIn(support.IGDB_SECRET, json.dumps(self.get("/api/estado")[1]), "o segredo nunca volta para a tela")
        self.assertEqual(self.post("/api/igdb", {})[1]["igdb"]["chave"], False)
        st, r = self.get("/api/busca?q=torre&tipo=jogo")
        self.assertEqual((st, "Falta a conta do IGDB" in r["erro"]), (502, True))
        self.assertIn("Falta a conta", self.get("/api/estado")[1]["igdb"]["erro"] or "Falta a conta", "sem conta, sem erro guardado")

    def test_busca_e_listas_com_os_jogos(self):
        st, r = self.get("/api/busca?q=torre&tipo=jogo")
        self.assertEqual([x["tipo"] for x in r["resultados"]][:2], ["colecao_jogos", "jogo"])
        st, r = self.get("/api/busca?q=grande")
        self.assertEqual({x["tipo"] for x in r["resultados"]}, {"colecao", "filme"}, "Tudo: os filmes e as séries do TMDB com os jogos do IGDB")
        st, r = self.get("/api/busca?q=i")
        self.assertEqual(r["resultados"], [])
        st, r = self.get("/api/lista?nome=alta")
        kinds = [x["tipo"] for x in r["resultados"]]
        self.assertEqual(kinds[:2], ["filme", "jogo"], "um de cada fonte por vez")
        self.assertIn("serie", kinds)
        st, r = self.get("/api/lista?nome=populares&tipo=jogo")
        self.assertEqual([x["nome"] for x in r["resultados"]], ["Torre do Relógio"])
        st, r = self.get("/api/lista?nome=colecoes&tipo=jogo")
        self.assertEqual([(x["tipo"], x["nome"]) for x in r["resultados"]], [("colecao_jogos", "Saga da Torre")])
        st, r = self.get("/api/lista?nome=colecoes")
        self.assertEqual([x["tipo"] for x in r["resultados"]], ["colecao", "colecao_jogos"])
        support.TMDB.igdb_failure = 500
        st, r = self.get("/api/lista?nome=alta")
        self.assertEqual((st, {x["tipo"] for x in r["resultados"]}), (200, {"filme", "serie"}), "o IGDB fora do ar: fica o TMDB")
        st, r = self.get("/api/lista?nome=alta&tipo=jogo")
        self.assertEqual(st, 502)
        support.TMDB.igdb_failure = 0
        S.store_key("")
        st, r = self.get("/api/lista?nome=alta")
        self.assertEqual({x["tipo"] for x in r["resultados"]}, {"jogo"}, "sem a chave do TMDB, Tudo traz só os jogos")
        S.store_igdb("", "")
        st, r = self.get("/api/lista?nome=alta")
        self.assertEqual((st, "chave do TMDB" in r["erro"]), (502, True), "sem nenhuma conta, diz o que falta")
        self.post("/api/ajustes", {"tipos": {"filme": False, "serie": False}})
        st, r = self.get("/api/lista?nome=alta")
        self.assertIn("conta do IGDB", r["erro"], "só os jogos ligados: a conta do IGDB")
        self.assertEqual(self.get("/api/lista?nome=colecoes")[1]["erro"], "Falta a conta do IGDB. Ponha a conta em Mais › Configurações › Integrações.")

    def test_adicionar_jogos_e_colecao(self):
        st, r = self.post("/api/titulo", {"acao": "adicionar", "tipo": "jogo", "igdb": 701, "situacao": "visto"})
        t = r["titulo"]
        self.assertEqual((t["nome"], t["situacao"], t["plataformas"], t["colecao"]["nome"], t["visto_em"]), ("Torre do Relógio", "visto", ["PC", "PlayStation 5"], "Saga da Torre", "2026-11-24"))
        self.assertTrue(t["capa"] and os.path.exists(S.cover_path(t["capa"])))
        self.assertNotIn("onde", t)
        self.assertFalse(self.post("/api/titulo", {"acao": "adicionar", "tipo": "jogo", "igdb": 701})[1]["novo"])
        self.assertEqual(self.post("/api/titulo", {"acao": "adicionar", "tipo": "jogo", "tmdb": 701})[0], 400)
        st, r = self.get("/api/colecao?id=501&tipo=jogo")
        self.assertEqual([(x["nome"], x["situacao"], x["saiu"]) for x in r["colecao"]["itens"]],
                         [("Torre do Relógio", "visto", True), ("Torre do Relógio 2", None, True), ("Torre do Relógio 3", None, False)])
        st, r = self.post("/api/titulo", {"acao": "adicionar_colecao", "colecao": 501, "tipo": "jogo", "situacao": "visto"})
        self.assertEqual((r["novos"], r["ja"], r["fora"], r["tipo"]), (1, 1, 1, "jogo"))
        st, r = self.post("/api/titulo", {"acao": "adicionar_colecao", "colecao": 501, "tipo": "jogo", "situacao": "quero"})
        self.assertEqual(r["novos"], 1)
        self.assertEqual(sorted((x["nome"], x["situacao"]) for x in S.read()["titulos"]),
                         [("Torre do Relógio", "visto"), ("Torre do Relógio 2", "visto"), ("Torre do Relógio 3", "quero")])
        self.assertEqual(self.post("/api/titulo", {"acao": "adicionar_colecao", "colecao": 501, "tipo": "musica"})[0], 400)
        game = next(x for x in S.read()["titulos"] if x["igdb"] == 701)
        d = S.read()
        next(x for x in d["titulos"] if x["igdb"] == 701)["capa_igdb"] = "co9velha"
        S.save_titles(d)
        st, r = self.post("/api/titulo", {"acao": "atualizar", "id": game["id"]})
        self.assertEqual((r["titulo"]["capa_igdb"], r["titulo"]["igdb_em"]), ("co1torre", support.TODAY))
        d = S.read()
        d["titulos"][0]["igdb"] = None
        S.save_titles(d)
        self.assertEqual(self.post("/api/titulo", {"acao": "atualizar", "id": d["titulos"][0]["id"]})[1]["erro"], "Esse título não veio do IGDB.")
        st, datum = self.get("/api/img/t_cover_big/co1torre.jpg")
        self.assertEqual((st, datum[:3]), (200, b"\xff\xd8\xff"))
        self.assertEqual(self.get("/api/img/t_cover_big/nada.jpg")[0], 404)

    def test_laco_com_os_jogos(self):
        from datetime import datetime
        S.add({"tipo": "jogo", "igdb": 703, "situacao": "quero"})
        S.add({"tipo": "jogo", "igdb": 702, "situacao": "visto"})
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "visto"})
        now = datetime(2026, 11, 25, 10)
        ts = {t["nome"]: t for t in S.read()["titulos"]}
        self.assertTrue(S.needs_refresh(ts["Torre do Relógio 3"], now), "o jogo que vai sair: de dia em dia")
        self.assertFalse(S.needs_refresh(ts["Torre do Relógio 2"], now), "o que já saiu: de semana em semana")
        d = S.read()
        for t in d["titulos"]:
            t["igdb_em" if t["tipo"] == "jogo" else "tmdb_em"] = "2000-01-01T00:00:00"
        d["titulos"][0]["igdb_em"] = "quebrado"
        S.save_titles(d)
        self.assertTrue(S.needs_refresh(S.read()["titulos"][0], now))
        S.store_key("")
        with mock.patch.object(S.time, "sleep"):
            S.one_lap(now)
        ts = {t["nome"]: t for t in S.read()["titulos"]}
        self.assertEqual((ts["Torre do Relógio 2"]["igdb_em"], ts["A Grande Viagem"]["tmdb_em"]), (support.TODAY, "2000-01-01T00:00:00"), "sem a chave do TMDB, só os jogos")
        d = S.read()
        for t in d["titulos"]:
            t["igdb_em"] = "2000-01-01T00:00:00"
        S.save_titles(d)
        support.TMDB.igdb_failure = 401
        with mock.patch.object(S.time, "sleep"), mock.patch.object(S, "refresh_titles", wraps=S.refresh_titles) as a:
            S.one_lap(now)
        self.assertEqual(a.call_count, 1, "o IGDB não aceitou o acesso: para nos jogos")

    def test_alterar_varios(self):
        for n in (101, 103):
            S.add({"tipo": "filme", "tmdb": n, "situacao": "visto"}, "person.ana")
        S.add({"tipo": "serie", "tmdb": 202})
        d = S.read()
        c = S.R.change_categories(d, {"acao": "nova", "tipo": "filme", "nome": "Clássicos"})
        S.save_titles(d)
        ids = [t["id"] for t in S.read()["titulos"] if t["tipo"] == "filme"]
        st, r = self.post("/api/titulo", {"acao": "lote", "itens": [{"id": i, "campos": {"categoria": c["id"], "quem": ["person.beto"], "notas": "não muda"}} for i in ids]})
        self.assertEqual([(t["categoria"], t["quem"], t["notas"]) for t in r["titulos"]], [(c["id"], ["person.beto"], "")] * 2)
        self.assertEqual(r["rev"], S.read()["rev"])
        series = next(t for t in S.read()["titulos"] if t["tipo"] == "serie")
        st, r = self.post("/api/titulo", {"acao": "lote", "itens": [{"id": ids[0], "campos": {"categoria": ""}}, {"id": series["id"], "campos": {"categoria": c["id"]}}]})
        self.assertEqual(st, 400, "a categoria é a do tipo de cada título")
        self.assertEqual(next(t for t in S.read()["titulos"] if t["id"] == ids[0])["categoria"], c["id"], "tudo ou nada")
        for items in ([], "x", [{"id": "t00000000"}], ["x"]):
            self.assertEqual(self.post("/api/titulo", {"acao": "lote", "itens": items})[0], 400, items)
        self.assertEqual(self.post("/api/titulo", {"acao": "lote", "itens": [{"id": ids[0], "campos": {"quem": ["person.zeca"]}}]})[0], 400)

    def test_apagar_varios_e_desfazer(self):
        """O Apagar do Selecionar, com o Desfazer: os títulos voltam inteiros, com as capas."""
        for n in (101, 103, 105):
            S.add({"tipo": "filme", "tmdb": n, "situacao": "visto"}, "person.ana")
        ts = S.read()["titulos"]
        ids = [t["id"] for t in ts[:2]]
        capa = ts[0]["capa"]
        self.assertTrue(capa and os.path.exists(S.cover_path(capa)))
        st, r = self.post("/api/titulo", {"acao": "apagar_varios", "ids": ids})
        self.assertEqual((st, sorted(t["id"] for t in r["apagados"]), len(S.read()["titulos"])), (200, sorted(ids), 1))
        self.assertFalse(os.path.exists(S.cover_path(capa)), "a capa vai para a pasta lixo")
        self.assertTrue(os.path.exists(os.path.join(S.COVERS, "lixo", capa)))
        st, v = self.post("/api/titulo", {"acao": "restaurar", "titulos": r["apagados"]})
        self.assertEqual((st, len(v["titulos"]), len(S.read()["titulos"])), (200, 2, 3))
        self.assertTrue(os.path.exists(S.cover_path(capa)), "o Desfazer traz a capa de volta")
        self.assertEqual(self.post("/api/titulo", {"acao": "restaurar", "titulos": r["apagados"]})[1]["titulos"], [], "o que já está na lista não entra duas vezes")
        # sem a capa no lixo, o título volta sem ela (o laço baixa de novo); um que não está na lista é erro, e nada sai
        st, r = self.post("/api/titulo", {"acao": "apagar_varios", "ids": ids[:1]})
        os.remove(os.path.join(S.COVERS, "lixo", capa))
        self.assertEqual(self.post("/api/titulo", {"acao": "restaurar", "titulos": r["apagados"]})[1]["titulos"][0]["capa"], "")
        self.assertEqual(self.post("/api/titulo", {"acao": "apagar_varios", "ids": [ids[0], "t00000000"]})[0], 400)
        self.assertEqual(len(S.read()["titulos"]), 3)
        for bad in ({"acao": "apagar_varios", "ids": []}, {"acao": "apagar_varios"}, {"acao": "restaurar", "titulos": "x"}):
            self.assertEqual(self.post("/api/titulo", bad)[0], 400, bad)
        # as capas no lixo há mais de um dia saem de vez no próximo Apagar
        stale = os.path.join(S.COVERS, "lixo", "t0000000a.jpg")
        with open(stale, "wb") as f:
            f.write(b"x")
        os.utime(stale, (time.time() - 3 * 86400,) * 2)
        self.post("/api/titulo", {"acao": "apagar_varios", "ids": ids[1:2]})
        self.assertFalse(os.path.exists(stale))

    def test_cor_das_categorias(self):
        st, r = self.post("/api/categorias", {"acao": "nova", "tipo": "jogo", "nome": "Para jogar junto"})
        self.assertEqual(r["categorias"]["jogo"][0]["cor"], "vermelho", "a primeira cor livre")
        st, r = self.post("/api/categorias", {"acao": "nova", "tipo": "jogo", "nome": "Difíceis", "cor": "azul"})
        c = r["categorias"]["jogo"][1]
        self.assertEqual(c["cor"], "azul")
        st, r = self.post("/api/categorias", {"acao": "editar", "id": c["id"], "cor": "verde"})
        self.assertEqual((r["categorias"]["jogo"][1]["nome"], r["categorias"]["jogo"][1]["cor"]), ("Difíceis", "verde"), "editar só a cor")
        _st, r = self.post("/api/categorias", {"acao": "editar", "id": c["id"], "nome": "Muito difíceis"})
        self.assertEqual(r["categorias"]["jogo"][1]["nome"], "Muito difíceis")
        self.assertEqual(self.post("/api/categorias", {"acao": "editar", "id": c["id"], "cor": "pink"})[1]["erro"], "Cor desconhecida.")
        self.assertEqual(self.post("/api/categorias", {"acao": "editar", "id": c["id"], "nome": ""})[0], 400)
        item_list = [{"cor": x} for x in S.R.COLORS[:-1]]
        self.assertEqual(S.R.free_color(item_list), S.R.COLORS[0], "todas usadas: de novo do começo")

    def test_ferramentas_com_os_jogos(self):
        f = S.use_tool
        r = f({"nome": "adicionar", "argumentos": {"nome": "Torre do Relógio", "tipo": "jogo", "situacao": "visto"}})["texto"]
        self.assertIn("Torre do Relógio (2021) · jogo · jogado", r)
        self.assertTrue(S.read()["titulos"][0]["capa"])
        r = f({"nome": "adicionar", "argumentos": {"nome": "ilha dos ventos"}})["texto"]
        self.assertIn("Ilha dos Ventos (2025) · jogo · quero jogar", r, "sem tipo, procura nos dois")
        self.assertIn("Já está na lista", f({"nome": "adicionar", "argumentos": {"nome": "ilha dos ventos", "tipo": "jogo"}})["texto"])
        with self.assertRaisesRegex(S.tool_list.ToolError, "no IGDB"):
            f({"nome": "adicionar", "argumentos": {"nome": "zzzz", "tipo": "jogo"}})
        with self.assertRaisesRegex(S.tool_list.ToolError, "no TMDB nem no IGDB"):
            f({"nome": "adicionar", "argumentos": {"nome": "zzzz"}})
        r = f({"nome": "ver", "argumentos": {"titulo": "Torre do Relógio"}})["texto"]
        self.assertIn("Plataformas: PC, PlayStation 5.", r)
        self.assertIn("Saiu em 15/06/2021.", r)
        self.assertIn("Coleção: Saga da Torre.", r)
        self.assertNotIn("Onde assistir", r)
        r = f({"nome": "lista_pronta", "argumentos": {"lista": "populares", "tipo": "jogo"}})["texto"]
        self.assertEqual(r, "Mais jogados (IGDB):\n- Torre do Relógio (2021) · jogo · na lista: jogado")
        r = f({"nome": "lista_pronta", "argumentos": {"lista": "colecoes"}})["texto"]
        self.assertIn("(TMDB e IGDB)", r)
        self.assertIn("Saga da Torre · coleção de jogos", r)
        self.assertEqual(f({"nome": "lista_pronta", "argumentos": {"lista": "estreias", "tipo": "serie"}})["texto"].split("\n")[0], "Estreias (TMDB):")
        r = f({"nome": "adicionar_colecao", "argumentos": {"nome": "saga da torre", "tipo": "jogo", "situacao": "visto"}})["texto"]
        self.assertEqual(r, "Saga da Torre: 1 jogo posto na lista como Jogado, 1 já estava na lista, 1 ainda não saiu.")
        with self.assertRaisesRegex(S.tool_list.ToolError, "coleção «nada» no IGDB"):
            f({"nome": "adicionar_colecao", "argumentos": {"nome": "nada", "tipo": "jogo"}})
        r = f({"nome": "resumo", "argumentos": {}})["texto"]
        self.assertIn("jogos: 1 quero jogar, 2 jogado", r)
        d = S.read()
        S.R.change_categories(d, {"acao": "nova", "tipo": "jogo", "nome": "Favoritos"})
        S.save_titles(d)
        r = f({"nome": "marcar_varios", "argumentos": {"titulos": ["Torre do Relógio", "Torre do Relógio 2", "Torre do Relógio"], "categoria": "favoritos", "quem": ["todos"]}})["texto"]
        self.assertTrue(r.startswith("Feito em 2 títulos:"))
        self.assertEqual({t["categoria"] for t in S.read()["titulos"] if t["nome"].startswith("Torre do Relógio") and t["nome"] != "Torre do Relógio 3"}, {S.read()["categorias"]["jogo"][0]["id"]})
        with self.assertRaisesRegex(S.tool_list.ToolError, "Diga o que mudar"):
            f({"nome": "marcar_varios", "argumentos": {"titulos": ["Ilha dos Ventos"]}})
        with self.assertRaisesRegex(S.tool_list.ToolError, "Diga quais"):
            f({"nome": "marcar_varios", "argumentos": {"titulos": [], "situacao": "visto"}})
        r = f({"nome": "marcar_varios", "argumentos": {"titulos": ["Ilha dos Ventos"], "situacao": "visto"}})["texto"]
        self.assertIn("jogado", r)
        # O Apagar do Selecionar pelo CorrerIA (tudo ou nada)
        before = len(S.read()["titulos"])
        with self.assertRaises(S.tool_list.ToolError):
            f({"nome": "apagar_varios", "argumentos": {"titulos": ["Torre do Relógio", "Não existe esse"]}})
        with self.assertRaisesRegex(S.tool_list.ToolError, "Diga quais"):
            f({"nome": "apagar_varios", "argumentos": {"titulos": []}})
        self.assertEqual(len(S.read()["titulos"]), before)
        r = f({"nome": "apagar_varios", "argumentos": {"titulos": ["Torre do Relógio", "Torre do Relógio 2", "Torre do Relógio"]}})["texto"]
        self.assertEqual(r, "Apagados 2 títulos:\n- Torre do Relógio\n- Torre do Relógio 2")
        self.assertEqual(len(S.read()["titulos"]), before - 2)
        deletes = {x["nome"]: x["apaga"] for x in S.tool_list.TOOLS}
        self.assertTrue(deletes["apagar_varios"])
        S.R.batch(S.read(), [{"id": S.read()["titulos"][0]["id"], "campos": "x"}], None)


class TestNews050(unittest.TestCase):
    """A categoria de todos numa coleção."""

    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()
        S.store_key(support.KEY)

    def test_categoria_de_todos_na_colecao(self):
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "visto"})
        d = S.read()
        c = S.R.change_categories(d, {"acao": "nova", "tipo": "filme", "nome": "Sagas"})
        S.save_titles(d)
        st, r = ask_for(self.base, "POST", "/api/titulo", {"acao": "adicionar_colecao", "colecao": 301, "situacao": "visto", "categoria": c["id"]})
        self.assertEqual((st, r["categoria"], r["novos"], r["ja"]), (200, "Sagas", 1, 1))
        self.assertEqual({t["categoria"] for t in S.read()["titulos"]}, {c["id"]})
        rev = S.read()["rev"]
        st, r = ask_for(self.base, "POST", "/api/titulo", {"acao": "adicionar_colecao", "colecao": 301, "situacao": "visto", "categoria": c["id"]})
        self.assertEqual(S.read()["rev"], rev, "nada a mudar, nada gravado")
        for cat in ("c999999", 3):
            self.assertEqual(ask_for(self.base, "POST", "/api/titulo", {"acao": "adicionar_colecao", "colecao": 301, "categoria": cat})[1]["erro"], "Categoria desconhecida.")
        r = S.use_tool({"nome": "adicionar_colecao", "argumentos": {"nome": "grande viagem", "categoria": ""}})["texto"]
        self.assertTrue(r.endswith("Categoria de todos: nenhuma."), r)
        self.assertEqual({t["categoria"] for t in S.read()["titulos"]}, {""})
        with self.assertRaisesRegex(S.tool_list.ToolError, "não é uma categoria"):
            S.use_tool({"nome": "adicionar_colecao", "argumentos": {"nome": "grande viagem", "categoria": "Nada"}})


class TestNews060(unittest.TestCase):
    """As categorias pelo CorrerIA (criar, renomear e apagar)."""

    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()
        S.store_key(support.KEY)

    def use(self, **a):
        return S.use_tool({"nome": "categoria", "argumentos": a})["texto"]

    def test_criar_renomear_e_apagar(self):
        self.assertEqual(self.use(acao="nova", tipo="filme", nome="Para a família"), "Categoria criada nos filmes: Para a família.")
        c = S.read()["categorias"]["filme"][0]
        self.assertIn(c["cor"], S.R.COLORS)
        with self.assertRaisesRegex(S.tool_list.ToolError, "já existe"):
            self.use(acao="nova", tipo="filme", nome="para a familia")
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "visto"})
        d = S.read()
        d["titulos"][0]["categoria"] = c["id"]
        S.save_titles(d)
        self.assertEqual(self.use(acao="renomear", tipo="filme", nome="para a família", novo_nome="Família"), "Categoria renomeada: Para a família → Família.")
        with self.assertRaisesRegex(S.tool_list.ToolError, "novo_nome"):
            self.use(acao="renomear", tipo="filme", nome="Família")
        with self.assertRaisesRegex(S.tool_list.ToolError, "não é uma categoria de séries"):
            self.use(acao="apagar", tipo="serie", nome="Família")
        self.assertEqual(self.use(acao="apagar", tipo="filme", nome="Família"), "Categoria apagada: Família. 1 título ficou sem categoria.")
        self.assertEqual(S.read()["titulos"][0]["categoria"], "")
        d = S.read()
        d["ajustes"]["tipos"] = {"filme": True, "serie": True, "jogo": False}
        S.save_titles(d)
        with self.assertRaisesRegex(S.tool_list.ToolError, "jogos estão desligados"):
            self.use(acao="nova", tipo="jogo", nome="Corrida")


class TestUniqueCategories(unittest.TestCase):
    """A opção Categorias únicas pela tela (os ajustes) e pelas ferramentas."""

    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()

    def test_ligar_usar_e_desligar(self):
        use = lambda name, a=None: S.use_tool({"nome": name, "argumentos": a or {}, "pessoa": {"nome": "ana"}})["texto"]  # noqa: E731
        ask_for(self.base, "POST", "/api/categorias", {"acao": "nova", "tipo": "filme", "nome": "Favoritos"})
        ask_for(self.base, "POST", "/api/categorias", {"acao": "nova", "tipo": "serie", "nome": "Favoritos"})
        with self.assertRaisesRegex(S.tool_list.ToolError, "Falta: tipo"):
            use("categoria", {"acao": "nova", "nome": "Sem tipo"})
        self.assertEqual(ask_for(self.base, "POST", "/api/ajustes", {"cat_unicas": "sim"})[0], 400)
        st, r = ask_for(self.base, "POST", "/api/ajustes", {"cat_unicas": True})
        self.assertEqual((st, r["ajustes"]["cat_unicas"]), (200, True))
        e = ask_for(self.base, "GET", "/api/estado")[1]
        self.assertEqual([c["nome"] for c in e["categorias"]["jogo"]], ["Favoritos"], "as duas viraram uma, para todos os tipos")
        self.assertEqual(e["categorias"]["filme"], e["categorias"]["serie"])
        self.assertEqual(use("categoria", {"acao": "nova", "nome": "Clássicos"}), "Categoria criada: Clássicos.")
        st, r = ask_for(self.base, "POST", "/api/categorias", {"acao": "nova", "nome": "A dois"})
        self.assertEqual((st, [c["nome"] for c in r["categorias"]["livro"]]), (200, ["Favoritos", "Clássicos", "A dois"]))
        self.assertIn("Categorias da casa: de todos os tipos: Favoritos, Clássicos, A dois.", use("resumo") if S.read()["titulos"] else "Categorias da casa: de todos os tipos: Favoritos, Clássicos, A dois.")
        self.assertIn("renomeada: A dois → Para dois", use("categoria", {"acao": "renomear", "nome": "a dois", "novo_nome": "Para dois"}))
        self.assertEqual([c["nome"] for c in S.read()["categorias"]["filme"]], [c["nome"] for c in S.read()["categorias"]["jogo"]])
        st, r = ask_for(self.base, "POST", "/api/ajustes", {"cat_unicas": False})
        self.assertFalse(r["ajustes"]["cat_unicas"])
        d = S.read()
        self.assertEqual(len({c["id"] for k in d["categorias"] for c in d["categorias"][k]}), 3 * len(d["categorias"]))
        self.assertIn("Categoria criada nos jogos: Só jogos.", use("categoria", {"acao": "nova", "tipo": "jogo", "nome": "Só jogos"}))
        self.assertNotIn("Só jogos", [c["nome"] for c in S.read()["categorias"]["filme"]])


class TestNews090(unittest.TestCase):
    """A fala para texto: escolhido, os sensores no Home Assistant e os jogos que vão sair no resumo."""

    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()

    def home(self):
        d = S.read()
        d["titulos"] = [S.R.clean_title(t) for t in (
            {"id": "t00000001", "tipo": "serie", "nome": "Mar de Estrelas", "situacao": "quero", "temp": 1, "ep": 3,
             "temporadas": [{"n": 1, "episodios": 8}], "proximo": {"data": "2026-12-02", "temp": 1, "ep": 5, "nome": "O farol"}},
            {"id": "t00000002", "tipo": "jogo", "nome": "Corrida no Vale", "situacao": "quero", "data": "2026-12-10", "plataformas": ["PC", "Console"]},
            {"id": "t00000003", "tipo": "jogo", "nome": "Ilha Antiga", "situacao": "quero", "data": "2027-03-01"},
            {"id": "t00000004", "tipo": "filme", "nome": "Farol Distante", "situacao": "visto", "visto_em": "2026-11-20"},
            {"id": "t00000005", "tipo": "filme", "nome": "Casa no Morro", "situacao": "quero"})]
        S.save_titles(d)
        return S.read()

    def test_fala_e_sensores_nos_ajustes(self):
        st, r = ask_for(self.base, "POST", "/api/ajustes", {"fala": "stt.faster_whisper"})
        self.assertEqual((st, r["ajustes"]["fala"], r["ajustes"]["sensores"]), (200, "stt.faster_whisper", False))
        self.assertEqual(ask_for(self.base, "POST", "/api/ajustes", {"fala": "light.sala"})[0], 400)
        self.assertEqual(ask_for(self.base, "POST", "/api/ajustes", {"sensores": "sim"})[0], 400)
        st, ia = ask_for(self.base, "GET", "/api/ia")
        self.assertEqual((ia["fala_escolha"], ia["fala"]["escolha_sumiu"], ia["fala"]["automatico"]), ("stt.faster_whisper", True, "Fala simulada (teste)"))
        ask_for(self.base, "POST", "/api/ajustes", {"fala": "stt.outra_simulada"})
        self.assertEqual(ask_for(self.base, "GET", "/api/ia")[1]["fala"]["nome"], "Outra fala simulada")
        self.assertEqual(S.R.clear_data({"ajustes": {"fala": "x", "sensores": 1}})["ajustes"]["fala"], "", "o que não é stt.… fica vazio")

    def test_os_sensores(self):
        d = self.home()
        e = S.sensor_states(d, date(2026, 11, 24))
        self.assertEqual(e["sensor.odisseia_quero_ver"]["state"], 4)
        self.assertEqual({k: e["sensor.odisseia_quero_ver"]["attributes"][k] for k in ("filmes", "séries", "jogos")}, {"filmes": 1, "séries": 1, "jogos": 2})
        self.assertEqual((e["sensor.odisseia_em_andamento"]["state"], e["sensor.odisseia_em_andamento"]["attributes"]["series"]),
                         (1, [{"nome": "Mar de Estrelas", "parou": "T1 E3"}]))
        ep = e["sensor.odisseia_proximo_episodio"]
        self.assertEqual((ep["state"], ep["attributes"]["serie"], ep["attributes"]["episodio"], ep["attributes"]["device_class"]),
                         ("2026-12-02", "Mar de Estrelas", "T1 E5", "date"))
        jg = e["sensor.odisseia_proximo_jogo"]
        self.assertEqual((jg["state"], jg["attributes"]["jogo"], len(jg["attributes"]["proximos"])), ("2026-12-10", "Corrida no Vale", 2))
        # A série em Visto com episódio novo entra, como nos Novos episódios do Agora
        d2 = json.loads(json.dumps(d))
        d2["titulos"].append(S.R.clean_title({"id": "t00000006", "tipo": "serie", "nome": "Vale Quieto", "situacao": "visto", "temp": 1, "ep": 6,
                                                  "temporadas": [{"n": 1, "episodios": 6}], "proximo": {"data": "2026-11-30", "temp": 2, "ep": 1}}))
        ep = S.sensor_states(d2, date(2026, 11, 24))["sensor.odisseia_proximo_episodio"]
        self.assertEqual((ep["state"], ep["attributes"]["serie"], [x["serie"] for x in ep["attributes"]["proximos"]]),
                         ("2026-11-30", "Vale Quieto", ["Vale Quieto", "Mar de Estrelas"]))
        self.assertEqual((e["sensor.odisseia_concluidos_no_mes"]["state"], e["sensor.odisseia_concluidos_no_mes"]["attributes"]["titulos"]), (1, ["Farol Distante"]))
        d["ajustes"]["tipos"]["jogo"] = False
        e = S.sensor_states(d, date(2026, 11, 24))
        self.assertEqual(e["sensor.odisseia_quero_ver"]["state"], 2, "um tipo desligado sai das contas")
        self.assertNotIn("sensor.odisseia_proximo_jogo", e, "0.51.0: e o sensor dele sai (antes ficava «unknown»)")
        # publicar: desligado, nada; ligado, os seis (com o sai hoje; o da promoção só com o Menor preço); o mesmo de novo, nada; forçado, de novo
        sent = []
        with mock.patch.object(S, "TOKEN", "x"), mock.patch.object(S, "ha_post", lambda c, body, timeout=0: sent.append(c)), \
                mock.patch.object(S, "sensors_after", lambda d: None):
            self.assertEqual(S.publish_app_sensors(), 0)
            d = S.read()
            d["ajustes"]["sensores"] = True
            S.save_titles(d)
            S._sensors.update(sig=None)
            self.assertEqual(S.publish_app_sensors(), 6)
            self.assertEqual(sent[-6:], ["/states/" + x for x in S.ALL_SENSORS[:6]])
            self.assertEqual(S.publish_app_sensors(), 0, "nada mudou")
            self.assertEqual(S.publish_app_sensors(force=True), 6)
        with mock.patch.object(S, "TOKEN", "x"), mock.patch.object(S, "ha_post", side_effect=S.IA.AiError("fora")):
            self.assertEqual(S.publish_app_sensors(force=True), 0)
        self.assertEqual(S.publish_app_sensors(), 0, "fora do Home Assistant")
        deleted = []
        with mock.patch.object(S, "TOKEN", "x"), mock.patch.object(S.urllib.request, "urlopen", lambda req, timeout=0: deleted.append(req.get_method()) or io.BytesIO(b"")):
            S.remove_app_sensors()
        self.assertEqual(deleted, ["DELETE"] * 7)
        S.remove_app_sensors()  # sem o token, nada
        run_list = []
        with mock.patch.object(S, "TOKEN", "x"), mock.patch.object(S.threading, "Thread", lambda target, **k: mock.Mock(start=lambda: run_list.append(target))):
            S.sensors_after({"ajustes": {"sensores": True}})
            S.sensors_after({"ajustes": {"sensores": False}})
        self.assertEqual(run_list, [S.publish_app_sensors])
        # ligar e desligar na tela: publica já, ou tira do Home Assistant
        run_list = []
        with mock.patch.object(S.threading, "Thread", lambda target, **k: mock.Mock(start=lambda: run_list.append(target))):
            S.change_settings({"sensores": False})
            S.change_settings({"sensores": True})
        self.assertEqual(run_list, [S.remove_app_sensors, S.publish_app_sensors])

    def test_o_resumo_com_os_jogos_que_vao_sair(self):
        d = self.home()
        t = S.tool_list.summary(d, [], date(2026, 11, 24))
        self.assertIn("Jogos que saem nos próximos 30 dias:\n- 10/12/2026: Corrida no Vale (PC, Console)", t)
        self.assertNotIn("Ilha Antiga", t, "só os próximos 30 dias")


class TestByService(unittest.TestCase):
    """O por_servico do buscar (a etapa Assinaturas em uso das rondas do CorrerIA 1.39.0)."""

    def test_conta_cada_assinatura_e_os_de_fora(self):
        from ai import tools_odisseia as F
        ts = [{"nome": f"T{i}", "onde": {"assinatura": ["Cine Lumen"] + (["Tela Azul"] if i < 2 else [])}} for i in range(6)]
        ts.append({"nome": "Sem", "onde": {"alugar": ["Loja Pipoca"]}})
        r = F.services_text(ts, {"tipo": "filme", "situacao": "quero"})
        self.assertEqual(r.splitlines(), ["7 títulos (quero ver), por assinatura (pelo que a JustWatch sabe):",
                                          "- Cine Lumen: 6 títulos (T0, T1, T2, T3, …)", "- Tela Azul: 2 títulos (T0, T1)",
                                          "- Em nenhuma assinatura: 1"])
        self.assertEqual(F.services_text([], {}), "Nenhum título com esses filtros.")


class TestNewHome(unittest.TestCase):
    def setUp(self):
        support.clear()

    def test_casa_nova(self):
        """Numa casa nova, o Marcar quem vê começa desligado; numa casa que já usava, sem a chave gravada, continua ligado."""
        os.remove(S.DATABASE.file)
        self.assertFalse(S.read()["ajustes"]["quem"])
        S.DATABASE.write("dados", {"titulos": []})
        self.assertTrue(S.read()["ajustes"]["quem"])


class TestNews018(unittest.TestCase):
    """A auditoria da tela contra as ferramentas: as opções, o Atualizar, o desfazer o apagar e o backup."""
    setUp, post, key, add = TestServer.setUp, TestServer.post, TestServer.key, TestServer.add

    def uses(self, name, a=None):
        return S.use_tool({"nome": name, "argumentos": a or {}, "pessoa": {"nome": "Ana"}, "cliente": "Claude"})["texto"]

    def test_opcoes_e_mudar_opcoes(self):
        o = json.loads(self.uses("opcoes"))
        self.assertEqual((o["filmes"], o["livros"], o["categorias_unicas"], o["marcar_quem_ve"], o["tmdb"]), (True, False, False, True, False))
        t = self.uses("mudar_opcoes", {"livros": True, "jogos": False, "categorias_unicas": True, "marcar_quem_ve": False})
        self.assertEqual(t, "Opções mudadas: jogos desligados; livros ligados; categorias únicas ligado; marcar quem vê desligado.")
        o = json.loads(self.uses("opcoes"))
        self.assertEqual((o["jogos"], o["livros"], o["categorias_unicas"], o["marcar_quem_ve"]), (False, True, True, False))
        self.assertEqual(S.CORRERIA.last["nome"], "opcoes")
        with self.assertRaisesRegex(S.tool_list.ToolError, "Nada a mudar"):
            self.uses("mudar_opcoes")
        with self.assertRaisesRegex(S.tool_list.ToolError, "pelo menos um"):
            self.uses("mudar_opcoes", {"filmes": False, "series": False, "livros": False})

    def test_atualizar_desfazer_apagar_e_backup(self):
        S.DELETED_ONES.update(em=0.0, titulos=[])  # o de outro teste não conta
        self.key()
        t = self.add("serie", 202)
        self.assertRegex(self.uses("atualizar_titulo", {"titulo": t["nome"]}), rf"^Atualizado: {t['nome']}\. Próximo episódio: T\d+E\d+ em 27/11/2026\.$")
        with self.assertRaisesRegex(S.tool_list.ToolError, "Nenhum título com «Nada assim»"):
            self.uses("atualizar_titulo", {"titulo": "Nada assim"})
        self.uses("marcar", {"titulo": t["id"], "temporada": 1, "episodio": 2})
        with self.assertRaisesRegex(S.tool_list.ToolError, "Não há títulos apagados"):
            self.uses("desfazer_apagar")
        self.assertIn("Apagado", self.uses("apagar", {"titulo": t["id"]}))
        self.assertEqual(S.read()["titulos"], [])
        self.assertEqual(self.uses("desfazer_apagar"), f"Voltou 1:\n- {t['nome']}")
        back = S.read()["titulos"][0]
        self.assertEqual((back["id"], back["temp"], back["ep"]), (t["id"], 1, 2), "como estava")
        with self.assertRaisesRegex(S.tool_list.ToolError, "Não há títulos apagados"):
            self.uses("desfazer_apagar")
        self.uses("apagar", {"titulo": t["id"]})
        S.DELETED_ONES["em"] -= S.DELETED_SEC + 1
        with self.assertRaisesRegex(S.tool_list.ToolError, "Não há títulos apagados"):
            self.uses("desfazer_apagar")
        self.assertRegex(self.uses("fazer_backup"), r"^Backup salvo em share/odisseia/backups/odisseia-[\d-]+\.zip\.$")
        # A pasta share que não grava diz o que houve e o que fazer, na ferramenta e na tela
        no_share = ("O OdisseIA não consegue gravar na pasta do Home Assistant onde ficam os backups. Confira se há espaço livre e "
                     "reinicie o OdisseIA em Configurações › Aplicativos do Home Assistant.")
        with mock.patch.object(S.safe_files, "write", side_effect=OSError("disco cheio")):
            with self.assertRaises(S.tool_list.ToolError) as e:
                self.uses("fazer_backup")
            self.assertEqual(str(e.exception), no_share)
            self.assertEqual(self.post("/api/dados/backup", {}), (400, {"erro": no_share}))


class TestNow019(unittest.TestCase):
    """O agora, para o Agora do CorrerIA."""

    def test_o_que_sai_hoje_o_que_ver_e_os_proximos(self):
        from ai import tools_odisseia as F

        def t(i, name, kind="serie", status="quero", **k):
            return dict({"id": f"t{i:08d}", "nome": name, "original": name, "ano": 2020, "tipo": kind, "situacao": status, "quem": [], "temp": 0, "ep": 0,
                         "temporadas": [{"n": 1, "episodios": 8}, {"n": 2, "episodios": 8}], "generos": [], "onde": {}}, **k)
        d = {"titulos": [
            t(1, "Sai Hoje", temp=2, ep=3, ultimo={"data": "2026-11-20", "temp": 2, "ep": 3, "nome": ""}, proximo={"data": "2026-11-27", "temp": 2, "ep": 4, "nome": ""}),
            t(2, "Andando", temp=1, ep=6, ultimo={"data": "2026-01-01", "temp": 1, "ep": 8, "nome": ""}),
            t(3, "Uma Só", temp=1, ep=7, ultimo={"data": "2026-01-01", "temp": 1, "ep": 8, "nome": ""}),
            t(4, "Semana Que Vem", proximo={"data": "2026-12-01", "temp": 1, "ep": 1, "nome": ""}),
            t(5, "Longe", proximo={"data": "2027-01-01", "temp": 1, "ep": 1, "nome": ""}),
            t(6, "Jogo de Hoje", kind="jogo", data="2026-11-27"), t(7, "Jogo Jogado", kind="jogo", status="visto", data="2026-11-27"),
            t(8, "Em Dia", temp=1, ep=8, ultimo={"data": "2026-01-01", "temp": 1, "ep": 8, "nome": ""})]}
        r = json.loads(F.call_fn("agora", {}, d, [], None, None, "2026-11-27T20:00:00")[0])
        self.assertEqual(r["linhas"], [
            {"texto": "Sai Hoje", "detalhe": "sai hoje: T2 E4", "tom": "hoje", "tipo": "serie"}, {"texto": "Jogo de Hoje", "detalhe": "sai hoje", "tom": "hoje", "tipo": "jogo"},
            {"texto": "Andando", "detalhe": "2 episódios para ver", "tipo": "serie"}, {"texto": "Uma Só", "detalhe": "1 episódio para ver", "tipo": "serie"},
            {"texto": "Semana Que Vem", "detalhe": "sai 01/12: T1 E1", "tipo": "serie"}])
        self.assertEqual(r["total"], 5)
        self.assertFalse(F.BY_NAME_MAP["agora"]["grava"])
        # As Novidades para ler (o que o servidor conta), depois do que a casa está vendo e antes dos próximos dias
        r = json.loads(F.call_fn("agora", {}, d, [], None, None, "2026-11-27T20:00:00", {"t00000006": 1, "t00000007": 3})[0])
        self.assertEqual([x["texto"] + ": " + x["detalhe"] for x in r["linhas"][3:]],
                         ["Uma Só: 1 episódio para ver", "Jogo de Hoje: 1 novidade para ler", "Jogo Jogado: 3 novidades para ler", "Semana Que Vem: sai 01/12: T1 E1"])
        self.assertEqual((r["total"], r["linhas"][4]["tipo"]), (7, "jogo"))


class TestSuggest(unittest.TestCase):
    """O que ver hoje, da lista da casa (sem pesquisar nada)."""

    def test_em_andamento_depois_o_que_esta_numa_assinatura_e_combina(self):
        from ai import tools_odisseia as F
        def t(i, name, kind="filme", status="quero", **k):
            return dict({"id": f"t{i:08d}", "nome": name, "original": name, "ano": 2020, "tipo": kind, "situacao": status, "quem": [], "temp": 0, "ep": 0,
                         "temporadas": [], "generos": [], "onde": {}}, **k)
        d = {"titulos": [
            t(1, "Visto Um", status="visto", generos=["Drama"]), t(2, "Visto Dois", status="visto", generos=["Drama", "Comédia"]),
            t(3, "Sem Serviço", generos=["Drama"]),
            t(4, "Na Assinatura", generos=["Terror"], onde={"assinatura": ["Cine Lumen"]}),
            t(5, "Combina", generos=["Drama"], onde={"gratis": ["Tela Azul"]}, quem=["person.beto"]),
            t(6, "Série Andando", kind="serie", temp=1, ep=2, temporadas=[{"n": 1, "episodios": 8}], ultimo={"data": "2026-01-01", "temp": 1, "ep": 8, "nome": ""}),
            t(7, "Jogo Que Vai Sair", kind="jogo", data="2027-01-01"), t(8, "Jogo Lançado", kind="jogo", data="2024-01-01")]}
        ps = [{"id": "person.ana", "nome": "Ana"}, {"id": "person.beto", "nome": "Beto"}]
        r = F.suggestions_text(d, {}, ps, "2026-11-27T20:00:00").splitlines()
        self.assertEqual(r[0], "5 de 5 títulos para hoje:")
        self.assertTrue(r[1].startswith("- t00000006 | Série Andando (2020) · série: em andamento, parou em "), r[1])
        self.assertEqual(r[2], "- t00000005 | Combina (2020) · filme: em Tela Azul; a casa já viu bastante drama")
        self.assertEqual([x.split(" | ")[1].split(" (")[0] for x in r[3:]], ["Jogo Lançado", "Na Assinatura", "Sem Serviço"])
        self.assertIn("em nenhuma assinatura", r[5])
        self.assertEqual(F.suggestions_text(d, {"servico": "lumen", "quantos": 3}, ps, "2026-11-27T20:00:00").splitlines(),
                         ["1 de 1 título para hoje:", "- t00000004 | Na Assinatura (2020) · filme: em Cine Lumen"])
        self.assertEqual(len(F.suggestions_text(d, {"tipo": "filme", "quem": ["ana"]}, ps, "2026-11-27T20:00:00").splitlines()), 3, "os de todos, sem o que é só do Beto")
        self.assertEqual(F.suggestions_text(d, {"tipo": "jogo", "servico": "x"}, ps, "2026-11-27"), "Nada na lista para sugerir com esses filtros.")
        self.assertEqual(F.call_fn("sugerir", {"quantos": 1}, d, ps, None, None, "2026-11-27T20:00:00")[1], False)


class TestFullReview(unittest.TestCase):
    """A revisão completa de 10/12: o arquivo que não abre, a conexão que caía sem resposta, o desfazer que duplicava, o .zip
    que abre grande demais, as capas da busca ao mesmo tempo, a Conversa fora da trava e o dia que virou."""
    setUp, get, post, key, add = TestServer.setUp, TestServer.get, TestServer.post, TestServer.key, TestServer.add

    def bad(self):
        return sorted(f for f in os.listdir(S.DATA_DIR) if f.startswith("odisseia.db.ruim-"))

    def break_text(self, content):
        with open(S.DATABASE.file, "w", encoding="utf-8") as f:
            f.write(content)

    def test_arquivo_que_nao_abre_nao_e_apagado(self):
        """O banco que existe e não abre (o arquivo cortado, um erro do cartão) dava a casa vazia, e a gravação
        seguinte punha a lista vazia por cima de tudo. Agora a cópia fica ao lado e nada grava por cima; o Restaurar, o
        Importar e o Começar do zero continuam valendo."""
        S._auto_version["em"] = time.time()  # sem nenhuma versão anterior (com uma, o app volta a ela), também com o teste sozinho
        self.key()
        self.add("filme", 101)
        backup = self.post("/api/dados/backup")[1]["nome"]
        z = self.get("/api/dados/exportar")[1]
        for content in ('{"titulos": [{"id": "t0000000a", "tipo": "filme", "nome": "Corta', "[1, 2]"):
            with self.subTest(conteudo=content):
                self.break_text(content)
                self.assertEqual(self.get("/api/estado")[1]["titulos"], [])
                st, r = self.post("/api/ajustes", {"quem": False})
                self.assertEqual(st, 400)
                self.assertIn("nada foi gravado", r["erro"])
                self.assertEqual(self.post("/api/categorias", {"acao": "nova", "tipo": "filme", "nome": "Ação"})[0], 400)
                with open(S.DATABASE.file, encoding="utf-8") as f:
                    self.assertEqual(f.read(), content, "o arquivo fica como estava")
                self.assertEqual(len(self.bad()), 1, "uma cópia só do mesmo arquivo ruim")
                with open(os.path.join(S.DATA_DIR, self.bad()[0]), encoding="utf-8") as f:
                    self.assertEqual(f.read(), content, "a cópia ao lado")
                os.remove(os.path.join(S.DATA_DIR, self.bad()[0]))
        st, r = self.post("/api/dados/restaurar", {"origem": "backup", "nome": backup})
        self.assertEqual(st, 200, r)
        self.assertEqual([t["nome"] for t in S.read()["titulos"]], ["A Grande Viagem"], "o Restaurar grava por cima")
        self.assertEqual(self.post("/api/ajustes", {"quem": False})[0], 200, "abriu de novo: grava como sempre")
        self.break_text("{")
        self.assertEqual(self.post("/api/dados/importar", {"arquivo": base64.b64encode(z).decode()})[0], 200, "o Importar também")
        self.assertEqual(len(S.read()["titulos"]), 1)
        self.break_text("{")
        self.assertEqual(self.post("/api/dados/zerar", {"confirmar": True})[0], 200, "e o Começar do zero")
        self.assertEqual(S.read()["titulos"], [])
        self.assertEqual(self.post("/api/ajustes", {"quem": True})[0], 200)
        self.break_text("{")
        with mock.patch.object(S.shutil, "copy2", side_effect=OSError("cheio")):
            self.assertEqual(S.read()["titulos"], [], "sem a cópia, a casa vazia na tela")
        os.remove(S.DATABASE.file)
        self.assertEqual(len(S.save_titles(S.read())["titulos"]), 0, "sem o arquivo, grava (a casa nova)")

    def test_erro_inesperado_responde(self):
        """Um erro fora dos esperados (um TypeError de um pedido torto) derrubava a conexão sem resposta; agora é 400 onde o
        pedido é que está errado e 500, com o aviso, no resto. No laço, um título com erro não para os outros."""
        self.key()
        t = self.add("filme", 101)
        st, r = self.post("/api/titulo", {"acao": "adicionar", "tipo": [], "tmdb": 101})
        self.assertEqual((st, r["erro"]), (400, "Escolha um filme, uma série, um jogo ou um livro da busca."))
        self.assertEqual(self.post("/api/titulo", {"acao": "adicionar", "tipo": "filme", "tmdb": 101, "situacao": ["visto"]})[0], 400)
        st, r = self.post("/api/titulo", {"acao": "mudar", "id": t["id"], "campos": {"situacao": []}})
        self.assertEqual((st, r["erro"]), (400, "A situação vale quero ou visto."))
        with mock.patch.object(S, "options_state", side_effect=TypeError("x")):
            self.assertEqual(self.get("/api/estado"), (500, {"erro": S.INTERNAL_ERROR}))
        with mock.patch.object(S, "change_settings", side_effect=KeyError("x")):
            self.assertEqual(self.post("/api/ajustes", {"quem": False}), (500, {"erro": S.INTERNAL_ERROR}))
        h = mock.MagicMock()
        self.assertIsNone(S.Handler.internal_error(h, "/api/estado", BrokenPipeError()))
        self.assertTrue(h.close_connection)
        h.submit.assert_not_called()
        # o laço: o primeiro título dá um erro inesperado, e o segundo é atualizado do mesmo jeito
        d = S.read()
        d["titulos"].append(S.R.clean_title(dict(d["titulos"][0], id="t0000000b", tmdb=103)))
        for x in d["titulos"]:
            x["tmdb_em"] = "2000-01-01T00:00:00"
        S.save_titles(d)
        seen_items = []

        def refresh(tid):
            seen_items.append(tid)
            if len(seen_items) == 1:
                raise TypeError("quebrou")
        with mock.patch.object(S, "refresh_titles", side_effect=refresh), mock.patch.object(S.time, "sleep"):
            S.one_lap()
        self.assertEqual(seen_items, [t["id"], "t0000000b"])

    def test_desfazer_nao_duplica(self):
        """O Desfazer (e o desfazer_apagar da conversa) conferia só o id: o título apagado e adicionado de novo (outro id,
        o mesmo número do TMDB) voltava duas vezes. E o Importar e o Restaurar esquecem os apagados pela conversa."""
        self.key()
        t = self.add("filme", 101)
        r = self.post("/api/titulo", {"acao": "apagar_varios", "ids": [t["id"]]})[1]
        once_more = self.add("filme", 101)
        self.assertNotEqual(once_more["id"], t["id"])
        st, v = self.post("/api/titulo", {"acao": "restaurar", "titulos": r["apagados"] * 2})
        self.assertEqual((st, v["titulos"]), (200, []))
        self.assertEqual([x["id"] for x in S.read()["titulos"]], [once_more["id"]])
        no_source = S.R.clean_title({"id": "t0000000c", "tipo": "filme", "nome": "Feito à Mão"})
        other = dict(no_source, id="t0000000d")
        self.assertEqual(len(self.post("/api/titulo", {"acao": "restaurar", "titulos": [no_source, other, no_source]})[1]["titulos"]), 2,
                         "sem o número da fonte, só o id conta")
        S.DELETED_ONES.update(em=time.time(), titulos=[dict(t)])
        z = self.get("/api/dados/exportar")[1]
        self.assertEqual(self.post("/api/dados/importar", {"arquivo": base64.b64encode(z).decode()})[0], 200)
        self.assertEqual(S.DELETED_ONES["titulos"], [])

    def zip_(self, files):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as file:
            for name, datum in files.items():
                file.writestr(name, datum)
        return buf.getvalue()

    def test_zip_que_abre_grande_demais(self):
        """Um .zip pequeno que abre em gigas derrubava o app. O do Exportar, por maior que seja, entra inteiro."""
        data = json.dumps({"titulos": [], "notas": "x" * 200000})
        with mock.patch.object(S, "MAX_OPEN", 4000):
            with self.assertRaisesRegex(ValueError, "^O arquivo está danificado"):
                S.read_package(self.zip_({"odisseia.json": data}))
            covers = {f"capas/t0000000{i}.jpg": b"\xff\xd8" + os.urandom(3000) for i in range(1, 6)}
            _, read_items = S.read_package(self.zip_(dict(covers, **{"odisseia.json": '{"titulos": []}'})))
        self.assertEqual(sorted(read_items), [f"t0000000{i}.jpg" for i in range(1, 6)], "nenhuma capa fica de fora")
        self.assertEqual(read_items["t00000005.jpg"], covers["capas/t00000005.jpg"])
        with mock.patch.object(S.backup.shutil, "disk_usage", return_value=mock.Mock(free=10)), self.assertRaisesRegex(ValueError, "Falta espaço livre"):
            S.read_package(self.zip_(dict(covers, **{"odisseia.json": '{"titulos": []}'})))
        # o .zip que diz um tamanho e abre maior: o zipfile para no tamanho dito e o CRC não bate
        z = bytearray(self.zip_({"odisseia.json": data}))
        struct.pack_into("<I", z, z.find(b"PK\x03\x04") + 22, 10)
        struct.pack_into("<I", z, z.find(b"PK\x01\x02") + 24, 10)
        damaged = "O arquivo está danificado. Exporte de novo e tente outra vez."
        with self.assertRaises(ValueError) as e:
            S.read_package(bytes(z))
        self.assertEqual(str(e.exception), damaged)

    def test_os_erros_do_importar(self):
        """Cada .zip que não dá para ler diz o que houve e o próximo passo,
        com os textos iguais nos 8 apps."""
        def kept(files):  # sem compressão: os bytes do odisseia.json ficam à vista no .zip
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as file:
                for name, datum in files.items():
                    file.writestr(name, datum)
            return bytearray(buf.getvalue())

        def error(datum):
            with self.assertRaises(ValueError) as e:
                S.read_package(bytes(datum))
            return str(e.exception)

        damaged = "O arquivo está danificado. Exporte de novo e tente outra vez."
        self.assertEqual(error(kept({"odisseia.json": "{nothingVal"})), damaged, "o odisseia.json que não é JSON")
        z = bytearray(self.zip_({"odisseia.json": json.dumps({"titulos": [], "notas": "x" * 5000})}))
        ini = z.find(b"PK\x03\x04") + 30 + len("odisseia.json")
        z[ini:ini + 8] = b"\xff" * 8  # o deflate estragado
        self.assertEqual(error(z), damaged)
        # o .zip com senha: o bit 0 das marcas no diretório central
        z = kept({"odisseia.json": '{"titulos": []}'})
        c = z.find(b"PK\x01\x02")
        struct.pack_into("<H", z, c + 8, struct.unpack_from("<H", z, c + 8)[0] | 1)
        self.assertEqual(error(z), "O .zip tem senha. Use um backup sem senha.")
        # uma compressão que o zipfile não lê (o «shrink», método 1)
        z = kept({"odisseia.json": '{"titulos": []}'})
        struct.pack_into("<H", z, z.find(b"PK\x01\x02") + 10, 1)
        struct.pack_into("<H", z, z.find(b"PK\x03\x04") + 8, 1)  # nos dois lugares, como num .zip de verdade: o Python 3.15 confere se batem
        self.assertEqual(error(z), "O arquivo foi compactado de um jeito que o OdisseIA não lê. Use o arquivo do Exportar como veio.")
        # o .zip cortado no meio (sem o fim, o diretório central)
        z = kept({"odisseia.json": '{"titulos": []}'})
        self.assertEqual(error(z[:len(z) // 2]), "O arquivo está incompleto ou não é um backup. Baixe de novo e tente outra vez.")
        # o odisseia.json que abre e não tem os títulos
        self.assertEqual(error(kept({"odisseia.json": "[]"})), "Este arquivo não é um backup do OdisseIA. Escolha o arquivo de um Exportar ou de um backup.")

    def test_capas_da_busca_ao_mesmo_tempo(self):
        """As capas da busca na memória (até 300): a tela pede várias ao mesmo tempo, e tirar a mais velha sem a trava dava
        KeyError (a capa não vinha)."""
        failures, ready = [], []

        class Source:
            def image(self, full_path, dimension):
                return full_path.encode()

        def request_several(k):
            try:
                for i in range(150):
                    c = f"/c{k}-{i % 60}.jpg"
                    if S.search_cover("w92", c) != c.encode():
                        failures.append(c)
                ready.append(k)
            except Exception as e:  # noqa: BLE001
                failures.append(repr(e))
        before = sys.getswitchinterval()
        sys.setswitchinterval(1e-6)
        self.addCleanup(sys.setswitchinterval, before)
        with mock.patch.object(S, "client", return_value=Source()):
            ths = [threading.Thread(target=request_several, args=(k,)) for k in range(8)]
            for th in ths:
                th.start()
            for th in ths:
                th.join(30)
        self.assertEqual((failures, len(ready)), ([], 8))
        self.assertLessEqual(len(S.IMGS), 300)

    def test_a_conversa_nao_trava_enquanto_a_ia_pensa(self):
        """A Conversa segurava a trava enquanto a IA pensava (minutos): a Nova conversa, o Sim e o Não e o Apagar tudo
        esperavam. Agora a IA responde fora da trava; depois de uma Nova conversa, a resposta fica de fora."""
        thinking, release, res = threading.Event(), threading.Event(), []

        class SlowReply:
            def answer(self, history_log, person, now, photos):
                thinking.set()
                release.wait(10)
                return {"resposta": f"Sobre «{history_log[-1]['texto']}».", "pendente": []}

        def speak(text):
            th = threading.Thread(target=lambda: res.append(S.talk({"texto": text}, "")))
            th.start()
            self.assertTrue(thinking.wait(10))
            return th
        S.write_conversation({"mensagens": [{"papel": "ia", "texto": "Vou pôr na lista. Toque em Sim.", "sim": True}],
                           "pendente": [{"ferramenta": "lembrar", "argumentos": {"fato": "x"}, "resumo": "Lembrar"}]})
        with mock.patch.object(S, "agent", return_value=SlowReply()):
            th = speak("Oi")
            start = time.time()
            c = S.confirm(False, "")
            self.assertLess(time.time() - start, 2, "o Não não espera a IA")
            self.assertEqual(c["mensagens"][-1]["texto"], "Tudo bem, não mudei nada.")
            release.set()
            th.join(10)
            self.assertEqual([m["texto"] for m in res[-1]["mensagens"]][-2:], ["Oi", "Sobre «Oi»."], "a resposta vai para o fim")
            thinking.clear()
            release.clear()
            th = speak("Ainda aí?")
            self.assertEqual(S.new_conversation(), {"mensagens": [], "pendente": None})
            release.set()
            th.join(10)
        self.assertEqual(res[-1], {"mensagens": [], "pendente": None}, "depois da Nova conversa, a resposta fica de fora")
        self.assertEqual(S.read_conversation()["mensagens"], [])

    def test_a_revisao_leva_o_hoje(self):
        """A tela aberta de um dia para o outro: o /api/rev leva o hoje, e a tela lê de novo quando o dia vira."""
        with mock.patch.object(S, "now_iso", return_value="2026-11-24T23:59:59"):
            self.assertEqual(self.get("/api/rev")[1]["hoje"], "2026-11-24")
        with mock.patch.object(S, "now_iso", return_value="2026-11-25T00:00:01"):
            self.assertEqual(self.get("/api/rev")[1]["hoje"], "2026-11-25")
