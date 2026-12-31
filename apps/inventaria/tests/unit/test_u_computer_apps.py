"""Apps do computador: a lista (o Novo app e o Encontrar com IA), o Renomear e o Apagar, a conferência de um, de todos e dos escolhidos, o Só apps
com os dois tipos e o Limpar. Apps inventados."""
import base64
import json
import threading
import time
from unittest import mock

from _boot import UnitBase, spoil, server

PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\0" * 32).decode()


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings["news_pc"] = True
        for p in (mock.patch.object(server, "AI_MOCK", True), mock.patch.object(server.time, "sleep", lambda s: None)):
            p.start()
            self.addCleanup(p.stop)

    def new_item(self, name):
        return server.pc_new({"nome": name})

    def waits(self, jid):
        t0, ev = time.time(), threading.Event()
        while server.WEB_JOBS[jid]["stage"] == "busy":
            if time.time() - t0 > 60:
                self.fail("a conferência não terminou")
            ev.wait(0.05)
        return server.WEB_JOBS[jid]


class ItemList(Base):
    def test_desligada_de_inicio_e_sem_a_ia(self):
        self.store.settings.pop("news_pc")
        self.assertFalse(server.pc_enabled())
        self.assertIsNone(server.news_overview()["pc"])
        self.assertApiError(409, self.new_item, "Editor Fácil", msg_part="Os apps do computador estão desligados")
        self.store.settings["news_pc"] = True
        self.store.settings["ai"] = False
        self.assertFalse(server.pc_enabled(), "sem o Usar IA, nada")

    def test_novo_app(self):
        r = self.new_item("  Editor   Fácil ")
        self.assertEqual((r["id"], r["nome"]), ("pc.editor_facil", "Editor Fácil"), "sem os espaços sobrando; o id sem acento")
        item_list = r["pc"]["lista"]
        self.assertEqual([(a["pacote"], a["nome"], a["pc"], a["conferir"], a["res"]) for a in item_list],
                         [("pc.editor_facil", "Editor Fácil", True, True, None)])
        self.assertNotIn("ia", item_list[0], "escrito pela pessoa")
        self.assertApiError(409, self.new_item, "EDITOR facil", msg_part="já está na lista")
        self.assertApiError(400, self.new_item, "   ", msg_part="Escreva o nome")
        self.assertApiError(400, server.pc_new, {"nome": 5}, msg_part="Escreva o nome")
        self.assertApiError(400, self.new_item, "x" * 201, msg_part="mais curto")
        kept = server.DATABASE.read("apps_pc")["apps"]["pc.editor_facil"]
        self.assertEqual((kept["origem"], kept["nome"]), ("manual", "Editor Fácil"))

    def test_o_mesmo_comeco_ganha_um_numero(self):
        self.new_item("Editor Fácil")
        self.assertEqual(self.new_item("Editor: fácil!")["id"], "pc.editor_facil_2", "outro nome que vira o mesmo id")
        self.assertEqual(self.new_item("Editor fácil?")["id"], "pc.editor_facil_3")
        self.assertEqual(server._pc_id("!!!", ()), "pc.app", "sem letras, app")

    def test_quantos_a_casa_tiver(self):
        server._pc_add([f"Programa {n}" for n in range(450)], "ia")
        self.assertEqual(len(server.pc_read()["apps"]), 450)

    def test_muitos_prints_e_um_texto_comprido_em_partes(self):
        """Cada pedido leva 6 prints; o que falhar é dito, e o que foi lido fica."""
        ha, seen = self.fake_ha(), []

        def reply(kind, payload):
            seen.append(payload)
            return "sem JSON" if len(seen) == 2 else json.dumps({"apps": [{"nome": f"Programa {len(seen)}"}]})
        with mock.patch.object(server, "AI_MOCK", False):
            ha.ai_reply = reply
            r = server.read_pc({"fotos": [PNG] * 14, "texto": "\n".join(f"Linha {n} do texto" for n in range(1000))})
        self.assertEqual([len(p.get("attachments") or []) for p in seen], [6, 6, 2, 0])
        self.assertEqual(([x["nome"] for x in r["apps"]], r["faltou"], r["partes"]), (["Programa 1", "Programa 3", "Programa 4"], 1, 4))
        texts = "".join(p["instructions"] for p in seen)
        self.assertTrue(all(f"Linha {n} do texto" in texts for n in (0, 500, 999)), "o texto inteiro vai")

    def test_le_so_o_que_vale(self):
        server.DATABASE.write("apps_pc", {"apps": {"pc.bom": {"nome": "Bom"}, "pc.vazio": {"nome": " "}, "com.celular": {"nome": "Do celular"},
                                                 "pc.lista": [], "pc.x y": {"nome": "Espaço"}}})
        self.assertEqual(list(server.pc_read()["apps"]), ["pc.bom"])
        spoil("apps_pc")
        self.assertEqual(server.pc_read(), {"apps": {}}, "o que não abre vira a lista vazia")

    def test_renomear_e_apagar(self):
        self.new_item("Editor Fácil")
        self.new_item("Planilha Lua")
        ov = server.app_rename({"pacote": "pc.editor_facil", "nome": "Editor Rápido"})
        self.assertEqual([a["nome"] for a in ov["pc"]["lista"]], ["Editor Rápido", "Planilha Lua"])
        self.assertApiError(409, server.app_rename, {"pacote": "pc.editor_facil", "nome": "planilha lua"}, msg_part="já está na lista")
        self.assertApiError(404, server.app_rename, {"pacote": "pc.nao_tem", "nome": "X"})
        self.assertApiError(400, server.app_rename, {"pacote": "pc.editor_facil", "nome": ""})
        with server.NEWS_LOCK:
            d = server.news_read()
            d["apps"]["pc.editor_facil"] = {"at": server.now_iso(), "news": {"novidades": []}}
            d["apps_apagadas"]["pc.editor_facil"] = ["x"]
            server.write_json_atomic(server.NEWS_FILE, d)
        ov = server.app_remove("pc.editor_facil")
        self.assertEqual([a["nome"] for a in ov["pc"]["lista"]], ["Planilha Lua"])
        d = server.news_read()
        self.assertNotIn("pc.editor_facil", d["apps"], "as novidades saem junto")
        self.assertNotIn("pc.editor_facil", d["apps_apagadas"])
        self.assertApiError(404, server.app_remove, "pc.editor_facil")
        self.assertApiError(400, server.app_choice, {"pacote": "pc.planilha_lua", "acompanhar": False}, msg_part="apague ele")
        self.store.settings["news_pc"] = False
        self.assertApiError(409, server.app_remove, "pc.planilha_lua")
        self.assertApiError(409, server.app_rename, {"pacote": "pc.planilha_lua", "nome": "Y"})


class Locate(Base):
    def test_simulada_marca_o_que_ja_esta(self):
        self.new_item("Editor Fácil")
        got = server.read_pc({"texto": "Planilha Lua"})["apps"]
        self.assertEqual([(x["nome"], x["id"], x["ja"], x["sistema"]) for x in got], [
            ("Editor Fácil", "pc.editor_facil", True, False), ("Planilha Lua", "pc.planilha_lua", False, False),
            ("Navegador Exemplo", "pc.navegador_exemplo", False, False), ("Atualizador do sistema", "pc.atualizador_do_sistema", False, True)])

    def test_adicionar(self):
        self.new_item("Editor Fácil")
        r = server.pc_add({"apps": [{"nome": "Planilha Lua"}, {"nome": "editor fácil"}, {"nome": ""}, "lixo", {"nome": "Planilha  lua"}]})
        self.assertEqual(r["adicionados"], 1, "o que já estava e o repetido ficam de fora")
        moon_icon = next(a for a in r["pc"]["lista"] if a["pacote"] == "pc.planilha_lua")
        self.assertIs(moon_icon["ia"], True, "pela IA")
        self.assertApiError(400, server.pc_add, {"apps": []}, msg_part="Escolha os apps")
        self.assertApiError(400, server.pc_add, {"apps": "Planilha"}, msg_part="Escolha os apps")

    def test_validacoes(self):
        self.assertApiError(400, server.read_pc, {}, msg_part="Escolha os prints")
        self.store.settings["news_pc"] = False
        self.assertApiError(409, server.read_pc, {"texto": "x"})
        self.assertApiError(409, server.pc_add, {"apps": [{"nome": "x"}]})

    def test_com_o_home_assistant(self):
        ha = self.fake_ha()
        with mock.patch.object(server, "AI_MOCK", False):
            ha.ai_reply = lambda kind, payload: json.dumps({"apps": [
                {"nome": "Editor  Fácil", "sistema": False}, {"nome": "editor fácil"}, {"nome": ""}, "lixo",
                {"nome": "Driver de vídeo", "sistema": True}, {"nome": "x" * 80}]})
            got = server.read_pc({"fotos": [PNG], "texto": "e o Editor Fácil"})["apps"]
            self.assertEqual([(x["nome"], x["sistema"]) for x in got], [("Editor Fácil", False), ("Driver de vídeo", True), ("x" * 80, False)],
                             "sem repetir, sem nome vazio")
            b = ha.calls("POST", "/core/api/services/ai_task")[-1]["body"]
            self.assertEqual(b["task_name"], "InventarIA: encontrar apps do computador")
            self.assertIn("e o Editor Fácil", b["instructions"])
            self.assertIn("prints da lista de programas instalados", b["instructions"])
            ha.ai_reply = lambda kind, payload: json.dumps([{"nome": "Planilha Lua"}])
            self.assertEqual([x["nome"] for x in server.read_pc({"texto": "Planilha Lua"})["apps"]], ["Planilha Lua"], "uma lista solta também vale")
        self.assertIn("No texto abaixo", server.pc_find_prompt("Planilha", 0))
        self.assertNotIn("Texto:", server.pc_find_prompt("", 1))

    def test_o_prompt_das_novidades(self):
        p = server.app_news_prompt("Editor Fácil", "pc.editor_facil")
        self.assertIn("Programa: Editor Fácil (no computador", p)
        self.assertNotIn("Google Play", p)


class Check(Base):
    def test_um_app(self):
        self.new_item("Editor Fácil")
        jid = server.app_news_job_start({"pacote": "pc.editor_facil"})["id"]
        self.waits(jid)
        a = server.news_overview()["pc"]["lista"][0]
        self.assertTrue(a["res"] and a["res"]["news"], "conferido, com as novidades")
        self.assertApiError(404, server.app_news_job_start, {"pacote": "pc.nao_tem"})
        self.store.settings["news_pc"] = False
        self.assertApiError(409, server.app_news_job_start, {"pacote": "pc.editor_facil"})

    def test_todos_e_os_escolhidos(self):
        for n in ("Editor Fácil", "Planilha Lua", "Navegador Exemplo"):
            self.new_item(n)
        job = self.waits(server.news_batch_start(so="pc")["id"])
        self.assertEqual(job["summary"]["conferidos"], 3, "só os do computador")
        d = server.news_read()
        self.assertEqual(sorted(d["apps"]), ["pc.editor_facil", "pc.navegador_exemplo", "pc.planilha_lua"])
        self.assertEqual(d["itens"], {}, "nenhum equipamento")
        job = self.waits(server.news_batch_start(so="pc")["id"])
        self.assertEqual(job["summary"]["conferidos"], 0, "conferidos há pouco: em dia")
        job = self.waits(server.news_batch_start(so="pc", items=["pc.planilha_lua", "pc.planilha_lua", "pc.nao_tem"])["id"])
        self.assertEqual(job["summary"]["conferidos"], 1, "os escolhidos, também os conferidos há pouco")
        self.assertApiError(400, server.news_batch_start, so="pc", items=["pc.nao_tem"], msg_part="pelo menos um app")
        self.assertApiError(400, server.news_batch_start, so="pc", items="pc.planilha_lua", msg_part="Mande os ids dos apps")
        self.assertApiError(400, server.news_batch_start, so="apps", items=["pc.planilha_lua"], msg_part="Escolher quais vale só")
        self.store.settings["news_pc"] = False
        self.assertApiError(409, server.news_batch_start, so="pc", msg_part="Ligue Apps do computador")
        self.assertApiError(409, server.news_batch_start, so="apps", msg_part="Ligue Apps do celular ou Apps do computador")

    def test_so_apps_e_todas_com_os_do_computador(self):
        self.new_item("Editor Fácil")
        job = self.waits(server.news_batch_start(so="apps")["id"])
        self.assertEqual(job["summary"]["conferidos"], 1, "o Só apps com só os do computador ligados")
        self.assertIn("pc.editor_facil", server.news_read()["apps"])
        server.news_clear(so="apps")
        self.assertEqual(server.news_read()["apps"], {}, "o Limpar só apps limpa os do computador")
        self.assertIsNone(server.news_overview()["pc"]["lista"][0]["res"])
        self.waits(server.news_batch_start()["id"])
        self.assertIn("pc.editor_facil", server.news_read()["apps"], "o Todas de uma vez também")

    def test_limpar_cancela_a_conferencia_dos_do_computador(self):
        self.new_item("Editor Fácil")
        with server.WEB_LOCK:
            server.WEB_JOBS["x"] = {"kind": "lote", "so": "pc", "stage": "busy", "at": time.time()}
        server.news_clear(so="apps")
        self.assertNotIn("x", server.WEB_JOBS)

    def test_fora_do_adicionar_do_correria(self):
        # O Novo app não aparece no Adicionar do CorrerIA
        self.assertNotIn("app_pc", [n[0] for n in server.NEW_ONES])
        self.assertNotIn("app_pc", [n["tipo"] for n in server.correria_new()])
