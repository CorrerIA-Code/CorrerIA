"""CorrerIA 1.169.0: a Conta do Google no servidor, contra o Google de mentira e os apps da casa inventada: o cartão pela tela, os
documentos com o Resumo do mês, as ferramentas da Conversa e do MCP (e o Só ver), o backup sem o login, o Começar do zero e o laço."""
import io
import json
import os
import unittest
import urllib.error
import urllib.request
import zipfile
from datetime import datetime
import unittest.mock as mock

from tests import fake_google
from tests.fake_google import CID, EMAIL, SECRET, InServer, sample_home
from tests.test_rounds import Base as RBase, S
from services import data_panel as backups  # noqa: E402
from ai import mcp  # noqa: E402
from integrations import notebook  # noqa: E402

ALL_LISTS = ["lancamentos", "investimentos", "itens", "compras", "tarefas", "agenda"]


class Base(InServer, RBase):
    def setUp(self):
        super().setUp()
        self.connect_google(S)

    def enter(self):
        self.assertEqual(self.j("/api/config", {"planilhas_on": True})[0], 200)
        self.assertEqual(self.j("/api/google/cliente", {"client_id": CID, "client_secret": SECRET})[0], 200)
        st, r = self.j("/api/google/login", {})
        self.assertEqual(st, 200)
        st, e = self.j("/api/google/concluir", {"endereco": self.g.consent(r["url"])})
        self.assertEqual(st, 200, e)
        return e["google"]


class TestViaScreen(Base):
    def outside(self, ap):
        raise S.apps.NoResponse(f"O {ap['nome']} não respondeu.")

    def test_do_desligado_a_planilha_pronta(self):
        self.the_apps(S)
        g = self.j("/api/estado")[1]["google"]
        self.assertEqual((g["ligado"], g["conta"]["conectado"], g["conta"]["cliente"], [x["id"] for x in g["listas"]], g["memoria"]), (False, False, "", ALL_LISTS, True))
        for route, body in (("escolher", {"chave": "tarefas", "on": True}), ("quando", {}), ("atualizar", {})):
            self.assertEqual(self.j("/api/google/" + route, body), (400, {"erro": "As Listas em planilhas estão desligadas."}))
        for route in ("cliente", "login", "concluir"):  # O login serve também aos e-mails do governo
            self.assertEqual(self.j("/api/google/" + route, {}), (400, {"erro": "Ligue antes as Listas em planilhas ou os E-mails do governo."}))
        self.assertEqual(self.j("/api/google/blocos")[0], 400)
        g = self.enter()
        self.assertEqual((g["conta"]["conectado"], g["conta"]["email"], g["conta"]["do_notebook"]), (True, "a…@exemplo.com", False))
        e = self.j("/api/google/escolher", {"chave": "lancamentos", "on": True})[1]
        u = e["google"]["listas"][0]
        self.assertEqual((u["on"], u["erro"], u["espera"]), (True, "", False))
        self.assertIn("/spreadsheets/d/arquivo-inventado-1/edit#gid=", u["abrir"])
        self.assertIn("Casa — Lançamentos", [a["name"] for a in self.g.files.values()])
        for secret in (SECRET, CID, EMAIL, self.g.refresh, self.g.access):
            self.assertNotIn(secret, json.dumps(e))
        # os blocos do MemorIA, sem o arquivado
        self.assertEqual([b["nome"] for b in self.j("/api/google/blocos")[1]["blocos"]], ["Mercado", "Receitas da Carla <3"])
        g = self.j("/api/google/escolher", {"chave": "bloco:b1", "on": True, "nome": "Mercado"})[1]["google"]
        self.assertEqual((g["blocos"][0]["nome"], g["blocos"][0]["erro"]), ("Mercado", ""))
        g = self.j("/api/google/quando", {"cada": 10, "hora": "21:30"})[1]["google"]
        self.assertEqual((g["cada"], g["hora"], g["proxima"][11:]), (10, "21:30", "21:30"))
        n = len(self.g.requests_to(":batchUpdate"))
        self.j("/api/google/atualizar", {"chave": "lancamentos"})
        self.assertEqual(len(self.g.requests_to(":batchUpdate")), n + 1)
        self.j("/api/google/atualizar", {})
        self.assertEqual(len(self.g.requests_to(":batchUpdate")), n + 2)
        for route, body, excerpt in (("escolher", {"chave": "tarefas", "on": "sim"}, "Ligado ou desligado"), ("escolher", {"chave": "x", "on": True}, "Lista desconhecida"),
                                    ("quando", {"cada": 0.5}, "Escolha de 1 a 365"), ("concluir", {"endereco": "x"}, "Cole o endereço inteiro"), ("nada", {}, "Não achei")):
            st, r = self.j("/api/google/" + route, body)
            self.assertEqual(st, 400)
            self.assertIn(excerpt, r["erro"])
        self.assertEqual(self.j("/api/google/nada")[0], 400)
        g = self.j("/api/google/sair", {})[1]["google"]
        self.assertEqual((g["conta"]["conectado"], g["conta"]["email"], g["listas"][0]["on"]), (False, "", True))  # as escolhas ficam
        self.assertEqual(self.j("/api/google/esquecer", {})[1]["google"]["conta"]["cliente"], "")

    def test_o_nome_de_um_bloco_com_a_metade_de_um_emoji(self):
        """O MemorIA corta um nome comprido, às vezes no meio de um emoji: os blocos aparecem e o documento sai."""
        self.the_apps(S)
        name = "Festa da Ana \ud83c"
        self.home["memoria"]["resumo"] = {"blocos": [{"id": "b1", "nome": name, "folhas": 1}]}
        read = self.home["memoria"]["ler_bloco"]
        self.home["memoria"]["ler_bloco"] = lambda a: dict(read(a), nome=name)
        self.enter()
        st, r = self.j("/api/google/blocos")
        self.assertEqual((st, [b["nome"].strip() for b in r["blocos"]]), (200, ["Festa da Ana"]))
        st, r = self.j("/api/google/escolher", {"chave": "bloco:b1", "on": True, "nome": "Festa"})  # o nome que ficou guardado muda para o de agora
        self.assertEqual((st, r["google"]["blocos"][0]["nome"].strip(), r["google"]["blocos"][0]["erro"]), (200, "Festa da Ana", ""))
        self.assertIsNotNone(self.g.find("Casa — Festa da Ana"))

    def test_sair_da_conta_com_a_chave_desligada(self):
        self.enter()
        self.j("/api/config", {"planilhas_on": False})
        self.assertFalse(self.j("/api/google/sair", {})[1]["google"]["conta"]["conectado"])

    def test_o_id_do_gemini_notebook(self):
        with mock.patch.object(S.NB, "read", return_value={"client_id": CID, "client_secret": SECRET}):
            self.j("/api/config", {"planilhas_on": True})
            g = self.j("/api/estado")[1]["google"]["conta"]
            self.assertEqual((g["do_notebook"], g["tem_notebook"], g["cliente"]), (True, True, "••••tado"))
            g = self.j("/api/google/outro", {"on": True})[1]["google"]["conta"]
            self.assertEqual((g["do_notebook"], g["tem_notebook"], g["cliente"]), (False, True, ""))
            self.assertTrue(self.j("/api/google/outro", {"on": False})[1]["google"]["conta"]["do_notebook"])

    def test_o_resumo_do_mes_num_documento(self):
        self.the_apps(S)
        self.enter()
        self.j("/api/google/escolher", {"chave": "resumo", "on": True})
        d = next(a for a in self.g.files.values() if a["name"].startswith("Casa — Resumo de "))
        self.assertRegex(d["html"], r"<h1>Casa — \w+ de \d{4}</h1><p>O resumo da casa pelo CorrerIA \(feito em \d\d/\d\d/\d{4}\)\.</p>")
        self.assertIn("<h2>GerencIA</h2>", d["html"])
        self.assertNotIn("Gemini Notebook todo dia 1", d["html"])
        self.assertNotIn("Sem resposta", d["html"])
        # o app que não respondeu é dito no documento (antes, só sumia dele)
        self.home["gerencia"]["indicadores"] = (400, "Fazendo o backup.")
        S.APPS._tool_def.clear()
        self.addCleanup(S.APPS._failures.clear)
        read = S.APPS._read_tools
        with mock.patch.object(S.APPS, "_read_tools", side_effect=lambda ap: read(ap) if ap["app"] != "memoria" else self.outside(ap)):
            self.assertEqual(self.j("/api/google/atualizar", {"chave": "resumo"})[0], 200)
        self.assertIn("<li>Sem resposta: GerencIA, MemorIA</li>", d["html"])
        self.assertNotIn("<h2>GerencIA</h2>", d["html"])


    def test_o_mes_que_passou_vem_primeiro(self):
        """O indicadores diz como a casa está agora, com os meses à parte: o do resumo vem com o nome dele, e o mês pela metade não vem."""
        today = datetime.fromtimestamp(self.plan.now())  # o dia da casa inventada, não o do computador
        a, m = notebook.last_month(today)
        month, before, now = f"{a}-{m:02d}", f"{a - 1}-{m:02d}", today.strftime("%Y-%m")
        home = sample_home()
        home["gerencia"]["indicadores"] = {"app": "gerencia", "em": "2026-12-25", "itens": [
            {"id": "saldo_previsto_mes", "titulo": "Fim do mês", "valor": 77.5, "unidade": "R$", "sinal": "bom", "detalhe": "ligar para (11) 98888-7777"}],
            "mensal": [{"mes": before, "gasto_total": 900.0}, {"mes": month, "gasto_total": 1020.0, "feito_esperado": None}, {"mes": now, "gasto_total": 5.0}]}
        with mock.patch.object(fake_google, "sample_home", lambda gas_stations: home):
            self.the_apps(S)
        self.enter()
        self.j("/api/google/escolher", {"chave": "resumo", "on": True})
        html = next(x for x in self.g.files.values() if x["name"].startswith("Casa — Resumo de "))["html"].split("<h2>GerencIA</h2>")[1].split("<h2>")[0]
        of_month, rest = html.split(f"<h3>No dia {today:%d/%m/%Y}</h3>")
        # Em frases, com o nome e a unidade de cada número (antes, «gasto_total: 1020.0» e «feito_esperado: None»)
        self.assertEqual(of_month, f"<h3>Em {notebook.MONTHS[m - 1]}</h3><ul><li>Gasto total: R$ 1.020</li></ul>")
        today, of_months = rest.split("<h3>Nos meses de antes</h3>")
        self.assertEqual(today, "<ul><li>Fim do mês: R$ 77,50<ul><li>ligar para •••</li></ul></li></ul>")
        self.assertEqual(of_months, f"<ul><li>{notebook.MONTHS[m - 1].capitalize()} de {a - 1} · Gasto total: R$ 900</li></ul>")
        self.assertNotRegex(html, r"R\$ 5\b")


class TestViaAI(Base):
    def tool(self, name):
        return next((f for f in S.TOOL_DEF.every_one() if f["id"] == name), None)

    def test_as_ferramentas_e_o_so_ver(self):
        self.the_apps(S)
        self.assertIsNone(self.tool("correria_planilhas"))
        self.j("/api/config", {"planilhas_on": True})
        self.assertIsNotNone(self.tool("correria_planilhas"))
        self.assertIsNone(self.tool("correria_atualizar_planilha"))
        self.assertIn('"conectado": false', S.TOOL_DEF.use(self.tool("correria_planilhas"), {}, {"nome": "Ana"}, "tela")[0])
        self.enter()
        self.j("/api/google/escolher", {"chave": "tarefas", "on": True})
        view, refresh = self.tool("correria_planilhas"), self.tool("correria_atualizar_planilha")
        self.assertEqual((mcp.change(view), mcp.change(refresh)), (False, True))
        text, failed = S.TOOL_DEF.use(view, {}, {"nome": "Ana"}, "tela")
        self.assertFalse(failed)
        link = json.loads(text)["arquivos"][0]["link"]
        text, failed = S.TOOL_DEF.use(refresh, {"lista": "Tarefas"}, {"nome": "Ana"}, "tela")
        self.assertEqual((text, failed), (f"Tarefas: em dia, com 3 linhas. {link}", False))
        text, failed = S.TOOL_DEF.use(refresh, {"lista": "Agenda"}, {"nome": "Ana"}, "tela")
        self.assertTrue(failed)
        self.assertIn("As escolhidas: Tarefas.", text)
        self.account.leave()
        self.assertIsNone(self.tool("correria_atualizar_planilha"))
        op = json.loads(S.options_text())
        self.assertEqual((op["listas_em_planilhas"], "a Conta do Google" in op["so_na_tela"]), (True, True))


class TestFromOtherSite(Base):
    def test_a_pagina_de_outro_site_nao_muda_nada(self):
        """O Chrome virtual alcança o painel pelo 127.0.0.1: o pedido que partiu de um site aberto nele é recusado."""
        def do_send(**hdr):
            r = urllib.request.Request(self.url + "/api/config", json.dumps({"planilhas_on": True}).encode(), {"Content-Type": "text/plain", **hdr})
            try:
                with urllib.request.urlopen(r, timeout=20) as x:
                    return x.status
            except urllib.error.HTTPError as e:
                self.assertEqual(json.load(e)["erro"], "Use o CorrerIA pelo painel do Home Assistant.")
                return e.code
        for src in ("cross-site", "same-site", "Cross-Site"):
            self.assertEqual(do_send(**{"Sec-Fetch-Site": src}), 403, src)
            self.assertFalse(S.load_config()["planilhas_on"], src)
        for hdr in ({"Sec-Fetch-Site": "same-origin"}, {}):  # a tela do app, e o navegador que não diz (sem https)
            S.save_config({"planilhas_on": False})
            self.assertEqual((do_send(**hdr), S.load_config()["planilhas_on"]), (200, True), hdr)


class TestData(Base):
    def test_o_backup_leva_as_escolhas_e_nunca_o_login(self):
        self.the_apps(S)
        self.enter()
        self.j("/api/google/escolher", {"chave": "tarefas", "on": True})
        body = backups.build_zip(S.DATA_DIR, "9.9.9", "2026-12-25T15:00:00-03:00")
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            names = z.namelist()
            everything = b"".join(z.read(n) for n in names).decode("utf-8", "replace")
        self.assertIn("planilhas.json", names)
        self.assertFalse({"google.json", "planilhas_estado.json"} & set(names))
        for secret in (SECRET, CID, EMAIL, self.g.refresh, self.g.access, "arquivo-inventado-1"):
            self.assertNotIn(secret, everything)
        self.assertIn('"listas": ["tarefas"]', everything)

    def test_as_listas_marcadas_no_backup_vao_na_hora(self):
        """Importar com a conta ligada: as listas que vieram marcadas vão agora, e não só no próximo horário (ou nunca, no «só quando eu pedir»)."""
        self.the_apps(S)
        self.enter()
        self.j("/api/google/escolher", {"chave": "tarefas", "on": True})
        self.j("/api/google/quando", {"cada": 0})
        body = backups.build_zip(S.DATA_DIR, "9.9.9", "2026-12-25T15:00:00-03:00")
        self.j("/api/google/escolher", {"chave": "tarefas", "on": False})
        self.j("/api/google/escolher", {"chave": "agenda", "on": True})
        self.g.files.clear()
        S.replace_data(body, "importar")
        g = self.j("/api/estado")[1]["google"]
        self.assertEqual(([x["id"] for x in g["listas"] if x["on"]], [a["name"] for a in self.g.files.values()]), (["tarefas"], ["Casa — Tarefas"]))

    def test_o_comecar_do_zero_esquece_tudo_daqui(self):
        self.the_apps(S)
        self.enter()
        self.j("/api/google/escolher", {"chave": "tarefas", "on": True})
        S.start_from_scratch()
        g = self.j("/api/estado")[1]["google"]
        self.assertEqual((g["ligado"], g["conta"]["conectado"], g["conta"]["cliente"], [x["on"] for x in g["listas"]]), (False, False, "", [False] * 6))
        self.assertEqual(os.listdir(self.dir), [])
        self.assertEqual(len(self.g.files), 1)  # no Drive, a planilha fica

    def test_as_escolhas_que_nao_abrem_recomecam(self):
        self.assertIn("planilhas.json", S.BILLS_ONLY)
        self.assertEqual(S.OF_WHAT["planilhas.json"], "das planilhas do Google")


class TestLoop(Base):
    def test_de_minuto_em_minuto(self):
        laps = []
        with mock.patch.object(self.plan, "iteration", side_effect=[None, RuntimeError("caiu")]) as r, \
                mock.patch.object(S.time, "sleep", side_effect=lambda s: laps.append(s) if len(laps) < 1 else (_ for _ in ()).throw(StopIteration)):
            with self.assertRaises(StopIteration):
                S.spreadsheets_loop()
        self.assertEqual((laps, r.call_count), ([60], 2))


if __name__ == "__main__":
    unittest.main()
