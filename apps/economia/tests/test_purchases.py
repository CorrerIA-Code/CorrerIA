"""Compras no EconomIA: o InventarIA mostra, na ficha de um consumível, as compras dele daqui; Também o CronologIA, com um remédio. O arquivo
share/economia/integracao.json, o que o app sabe de um nome (lista, histórico, Reposição), o Pôr na lista e o Repor com as regras das ferramentas,
e a rota /api/integracao/compras (chave, desligado, 400, o X-App). Dados inventados."""
import json
import os
import stat
import unittest.mock
import urllib.error
import urllib.request

from support import Scenario
from test_api_flows import Server

TODAY = "2026-11-02"


def _read(file):
    with open(file, encoding="utf-8") as f:
        return f.read()


def home():
    return {"lista": [{"produto": "Sabão líquido 3 L", "compras": ["2026-09-01", "2026-10-05", "2026-10-28"]}, "Leite integral"],
            "historico": [{"produto": "Creme de mãos", "compras": ["2026-08-10"], "saiu": "2026-08-11"}],
            "reposicao": [{"id": "r1", "nome": "Sabão líquido 3 L", "cada": 1, "unidade": "mes", "desde": "2026-10-28"}],
            "repor": {"inventario": True}}


class Shopping(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY

    def test_o_arquivo_so_com_a_chave_ligada_e_sem_dados_da_casa(self):
        self.config(**home())
        self.S.publish_integration()
        file = self.S.INTEGRATION_FILE
        a = json.loads(_read(file))
        self.assertEqual(sorted(a), ["app", "chave", "compras", "compras_de", "gravado_em", "ip_url", "nome", "nota", "url", "versao"])
        self.assertEqual((a["app"], a["nome"], a["compras"], a["versao"], a["compras_de"]),
                         ("economia", "EconomIA", "/api/integracao/compras", self.S.VERSION, ["InventarIA"]))
        self.assertGreaterEqual(len(a["chave"]), 32)
        self.assertNotEqual(a["chave"], self.S.correria_key(), "uma chave só dela")
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(stat.S_IMODE(os.stat(file).st_mode), 0o600)
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(stat.S_IMODE(os.stat(self.S.INTEGRATION_KEY).st_mode), 0o600)
        self.assertNotIn("Sabão", _read(file), "nada da lista vai para a pasta share")
        self.S.publish_integration()
        self.assertEqual(json.loads(_read(file))["chave"], a["chave"], "a chave fica")
        self.config(**dict(home(), repor={"inventario": False}))
        self.S.publish_integration()
        self.assertFalse(os.path.exists(file), "desligado, o arquivo some")
        self.S.publish_integration()  # sem arquivo, nada quebra

    def test_quem_pode_pedir_vai_no_arquivo_e_muda_na_hora(self):
        """O `compras_de` diz quem está ligado. Ligar ou desligar uma das duas grava o arquivo na hora (antes, a chave ligada pela tela só valia
        quando o app reiniciava); outra mudança não mexe nele."""
        S = self.S
        src = lambda: json.loads(_read(S.INTEGRATION_FILE))["compras_de"] if os.path.exists(S.INTEGRATION_FILE) else None  # noqa: E731
        self.config()
        self.assertIsNone(src(), "nenhuma ligada: sem arquivo")
        self.config(repor={"cronologia": True})
        self.assertEqual(src(), ["CronologIA"])
        key = json.loads(_read(S.INTEGRATION_FILE))["chave"]
        self.config(repor={"cronologia": True, "inventario": True})
        self.assertEqual(src(), ["InventarIA", "CronologIA"])
        os.remove(S.INTEGRATION_FILE)
        self.config(repor={"cronologia": True, "inventario": True}, lista=[{"produto": "Leite"}])
        self.assertIsNone(src(), "a lista mudou, quem pede não: o arquivo não é gravado de novo")
        S.use_tool("mudar_opcoes", {"remedios_do_cronologia": False}, "CorrerIA")
        self.assertEqual((src(), json.loads(_read(S.INTEGRATION_FILE))["chave"]), (["InventarIA"], key), "pelo CorrerIA também, com a mesma chave")
        self.config(repor={})
        self.assertIsNone(src(), "as duas desligadas: o arquivo some")
        with unittest.mock.patch.object(S.os, "replace", side_effect=OSError("sem espaço")):
            S.check_integration({"repor": {"cronologia": True}})
        self.assertTrue(any("não consegui gravar" in m for m in self.log))
        S.check_integration({"repor": {"cronologia": True}})
        self.assertEqual(src(), ["CronologIA"], "o que não gravou é gravado na próxima mudança")
        S.DID_NOT_OPEN["visto"] = None
        S.check_integration({})
        self.assertEqual(src(), ["CronologIA"], "com o arquivo dos dados estragado, o de antes fica")

    def test_quem_pede_pelo_x_app(self):
        q = lambda v: self.S.purchases_who({"X-App": v} if v is not None else {})  # noqa: E731
        self.assertEqual([q(v) for v in (None, "", "InventarIA", "inventaria", "inventario", "CronologIA", "cronologia", "MemorIA", "x")],
                         ["InventarIA"] * 5 + ["CronologIA"] * 2 + ["MemorIA", None])

    def test_o_pedido_do_cronologia_leva_o_nome_dele(self):
        """No aviso da página, no registro e na origem da Reposição, que vai também no diário (a página aberta que gravava depois perdia a origem)."""
        S = self.S
        self.config(repor={"cronologia": True}, reposicao=[{"id": "r9", "nome": "Vitamina D", "cada": 1, "unidade": "mes", "desde": "2026-10-28"}])
        r = S.shopping_do({"nome": "Dipirona 500 mg", "acao": "lista"}, "CronologIA")
        self.assertTrue(r["na_lista"])
        self.assertEqual(S.load_config()["mudou_por"], "CronologIA")
        self.assertTrue(any(m.startswith("CronologIA: lista Dipirona") for m in self.log), self.log[-3:])
        S.shopping_do({"nome": "Dipirona 500 mg", "acao": "repor", "dias": 30}, "CronologIA")
        S.shopping_do({"nome": "Vitamina D", "acao": "repor", "dias": 60}, "CronologIA")
        self.assertEqual({x["nome"]: (x["cada"], x["origem"]) for x in S.load_config()["reposicao"]}, {"Dipirona 500 mg": (1, "cronologia"), "Vitamina D": (2, "cronologia")})
        self.assertEqual([d["item"]["origem"] for d in S.JOURNAL[-2:]], ["cronologia"] * 2, "a origem vai no diário")
        stale = {"reposicao": []}
        S.apply_daily(stale, S.JOURNAL[-1])
        self.assertEqual((stale["reposicao"][0]["nome"], stale["reposicao"][0]["origem"]), ("Vitamina D", "cronologia"), "a página aberta junta com a origem")
        self.assertIn("Tirei Dipirona", S.shopping_do({"nome": "Dipirona", "acao": "tirar_lista"}, "CronologIA")["texto"])
        self.assertIn("Tirado da Reposição", S.shopping_do({"nome": "Vitamina D", "acao": "tirar_repor"}, "CronologIA")["texto"])

    def test_o_que_o_app_sabe_de_um_nome(self):
        self.config(**home())
        c = self.S.purchases_of("sabao liquido 3 l")
        self.assertEqual((c["na_lista"], c["vezes"], c["ultima"], c["compras"]), (True, 3, "2026-10-28", ["2026-10-28", "2026-10-05", "2026-09-01"]))
        self.assertEqual(c["reposicao"], {"nome": "Sabão líquido 3 L", "cada": 1, "unidade": "mes", "texto": self.S._restock_every({"cada": 1, "unidade": "mes"}), "proxima": "2026-11-28", "na_hora": False})
        h = self.S.purchases_of("Creme de Mãos")
        self.assertEqual((h["na_lista"], h["vezes"], h["ultima"], h["reposicao"]), (False, 1, "2026-08-10", None), "fora da lista: as compras do histórico")
        s = self.S.purchases_of("Leite integral")
        self.assertEqual((s["na_lista"], s["vezes"], s["ultima"]), (True, 0, ""), "um item só com o nome")
        n = self.S.purchases_of("Pasta de polir")
        self.assertEqual((n["na_lista"], n["vezes"], n["compras"], n["reposicao"]), (False, 0, [], None))

    def test_o_nome_parecido_acha_o_item(self):
        """"Creme de Mãos" (o consumível) acha "Creme de mãos 50 g" (o item daqui); nunca outro tipo de coisa."""
        P = self.S.similar_name
        names = ["Creme de leite", "Creme de mãos Lume 50 g", "Sabão líquido 3 L", "Sabão em pó", "Leite integral"]
        self.assertEqual(P("Creme de Mãos", names), "Creme de mãos Lume 50 g")
        self.assertEqual(P("creme para a mão", names), "Creme de mãos Lume 50 g", "sem o plural e sem as palavras vazias")
        self.assertEqual(P("Sabão líquido", names), "Sabão líquido 3 L")
        self.assertEqual(P("Sabão", names), "Sabão líquido 3 L", "dois igualmente perto: o primeiro da lista")
        self.assertEqual(P("Sabão líquido de coco", names + ["Sabão líquido de coco Ypê 1 L"]), "Sabão líquido de coco Ypê 1 L", "entre vários, o de nome mais perto")
        self.assertEqual(P("sabao liquido 3 l", names), "Sabão líquido 3 L", "o igual vem antes do parecido")
        self.assertIsNone(P("Creme dental", names), "uma palavra a mais dos dois lados: outro produto")
        self.assertIsNone(P("Leite de coco", names))
        self.assertIsNone(P("Mãos", names), "o tipo (a primeira palavra) tem de ser o mesmo")
        self.assertIsNone(P("500 g", names), "só o tamanho não é um nome")
        self.assertIsNone(P("Pasta de polir", []))
        self.config(**dict(home(), lista=[{"produto": "Creme de mãos Lume 50 g", "compras": ["2026-10-30"]}], historico=[],
                           reposicao=[{"id": "r2", "nome": "Creme de mãos Lume 50 g", "cada": 2, "unidade": "mes", "desde": "2026-10-30"}]))
        c = self.S.purchases_of("Creme de Mãos")
        self.assertEqual((c["item"], c["na_lista"], c["ultima"], c["reposicao"]["nome"]), ("Creme de mãos Lume 50 g", True, "2026-10-30", "Creme de mãos Lume 50 g"))
        r = self.S.shopping_do({"nome": "Creme de Mãos", "acao": "lista"})
        self.assertIn("já está na lista", r["texto"])
        self.assertEqual(len(self.S.load_config()["lista"]), 1, "não entra outro com o nome do InventarIA")
        self.S.shopping_do({"nome": "Creme de Mãos", "acao": "repor", "dias": 180})
        reps = self.S.load_config()["reposicao"]
        self.assertEqual([(x["nome"], x["cada"]) for x in reps], [("Creme de mãos Lume 50 g", 6)], "muda a Reposição do item parecido")
        self.assertEqual(self.S.purchases_of("Pasta de polir")["item"], "")

    def test_com_varias_listas_prontas_usa_a_lista_padrao_quando_nao_diz_qual(self):
        self.config(**dict(home(), opcoes={"listas": True}, listas=[{"id": "l1", "nome": "Mercado"}, {"id": "l2", "nome": "Farmácia", "padrao": True}]))
        self.assertEqual(self.S.purchases_of("Pasta de polir")["listas"], ["Mercado", "Farmácia"])
        self.assertEqual(self.S.purchases_of("Pasta de polir")["lista_padrao"], "Farmácia")
        # sem informar lista, entra automaticamente na lista padrão
        r_pad = self.S.shopping_do({"nome": "Pasta de polir", "acao": "lista"})
        self.assertIn("Farmácia", r_pad["texto"])
        item = next(i for i in self.S.load_config()["lista"] if isinstance(i, dict) and i.get("produto") == "Pasta de polir")
        self.assertEqual(item["listas"], ["l2"])
        # informando outra lista explícita, entra também na escolhida
        r = self.S.shopping_do({"nome": "Pasta de polir", "acao": "lista", "lista": "mercado"})
        self.assertIn("Mercado", r["texto"])
        item = next(i for i in self.S.load_config()["lista"] if isinstance(i, dict) and i.get("produto") == "Pasta de polir")
        self.assertEqual(item["listas"], ["l2", "l1"])
        # sem nenhuma marcada como padrão no JSON, a primeira vira padrão automaticamente
        self.config(**dict(home(), opcoes={"listas": True}, listas=[{"id": "l1", "nome": "Mercado"}, {"id": "l2", "nome": "Farmácia"}]))
        self.assertEqual(self.S.purchases_of("Pasta de polir")["lista_padrao"], "Mercado")
        self.config(**dict(home(), opcoes={"listas": True}, listas=[{"id": "l1", "nome": "Mercado"}]))
        self.assertEqual(self.S.purchases_of("Pasta de polir")["listas"], [], "uma lista só: não há o que perguntar")
        self.config(**home())
        self.assertEqual(self.S.purchases_of("Pasta de polir")["listas"], [], "sem as listas prontas")

    def test_por_na_lista_traz_do_historico_e_repor_pela_duracao(self):
        self.config(**home())
        r = self.S.shopping_do({"nome": "Creme de mãos", "acao": "lista"})
        self.assertEqual((r["na_lista"], r["vezes"]), (True, 1))
        self.assertIn("Pus Creme de mãos na lista", r["texto"])
        cfg = self.S.load_config()
        self.assertEqual([x for x in cfg["historico"] if x["produto"] == "Creme de mãos"], [], "saiu do histórico")
        self.assertIn("já está na lista", self.S.shopping_do({"nome": "Creme de mãos", "acao": "lista"})["texto"])
        r = self.S.shopping_do({"nome": "Creme de mãos", "acao": "repor", "dias": 180})
        self.assertEqual((r["reposicao"]["cada"], r["reposicao"]["unidade"], r["reposicao"]["proxima"]), (6, "mes", "2027-05-02"))
        rep = next(x for x in self.S.load_config()["reposicao"] if x["nome"] == "Creme de mãos")
        self.assertEqual(rep["origem"], "inventario")
        self.assertEqual(self.S.JOURNAL[-1]["tipo"], "repor")
        self.assertEqual([self.S._days_in_each(d) for d in (7, 14, 15, 30, 365, 730, 3650, 3651, 0, -3, "x", True, None)],
                         [(1, "semanas"), (2, "semanas"), (15, "dias"), (1, "meses"), (365, "dias"), (24, "meses"), (122, "meses"), None, None, None, None, None, None])
        for bad, says in (({"nome": "Creme", "acao": "apagar"}, "acao vale lista, repor, tirar_lista ou tirar_repor"), ({"nome": "Creme", "acao": "repor"}, "mande dias"),
                          ({"nome": "", "acao": "lista"}, "")):
            with self.assertRaises(self.S.ToolError) as e:
                self.S.shopping_do(bad)
            self.assertIn(says, str(e.exception))
        # Tirar da lista e tirar da Reposição pela ficha do consumível
        r = self.S.shopping_do({"nome": "Creme de mãos", "acao": "tirar_lista"})
        self.assertFalse(r["na_lista"])
        self.assertIn("Tirei Creme de mãos da lista", r["texto"])
        self.assertIn("não está na lista", self.S.shopping_do({"nome": "Creme de mãos", "acao": "tirar_lista"})["texto"])
        r = self.S.shopping_do({"nome": "Creme de mãos", "acao": "tirar_repor"})
        self.assertIsNone(r["reposicao"])
        self.assertIn("Tirado da Reposição", r["texto"])
        self.assertIn("não está na Reposição", self.S.shopping_do({"nome": "Creme de mãos", "acao": "tirar_repor"})["texto"])


class InventariaFalso:
    """O InventarIA de mentira: /api/integracao/consumiveis e, 1.87.0 de lá, o POST.../comprado (guarda o que recebeu)."""

    def __init__(self, consumables):
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        owner = self
        self.requests, self.consumables, self.status = [], consumables, 200
        self.is_muted = False  # Fechado (a leitura e os pedidos)
        self.falls = False  # Recebe o pedido e não responde
        self.extra = {}  # O que mais vai na resposta (os gostos e os odiados)
        self.response = {"id": "con-001", "dura_ate": "2027-05-02"}  # a do comprado e a do desfazer

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, st, body):
                datum = json.dumps(body).encode()
                self.send_response(st)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(datum)))
                self.end_headers()
                self.wfile.write(datum)

            def do_GET(self):
                if owner.is_muted:
                    return self._send(503, {"error": "fechado"})
                self._send(200, dict({"versao": "1.87.0", "ligado": True, "consumiveis": owner.consumables}, **owner.extra))
                return None

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                if owner.is_muted:
                    return self._send(503, {"error": "fechado"})
                owner.requests.append({"caminho": self.path, "corpo": body, "chave": self.headers.get("Authorization")})
                if owner.falls:
                    return None
                if owner.status != 200:
                    return self._send(owner.status, {"error": "x"})
                self._send(200, owner.response)
                return None

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def turns_on(self, S):
        folder = os.path.join(S.SHARE_HOME, "inventario")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"url": f"http://127.0.0.1:{self.http.server_address[1]}", "chave": "chave-do-inventaria"}, f)

    def closes(self):
        self.http.shutdown()
        self.http.server_close()


class ComprouAvisaOInventaria(Scenario):
    """O Comprei hoje (da tela e do CorrerIA) recomeça a Reposição do item e avisa o InventarIA."""

    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY
        self.inv = InventariaFalso([{"id": "con-001", "nome": "Creme de mãos", "categoria": "Higiene", "duracao_dias": 180}])
        self.inv.turns_on(self.S)
        self.addCleanup(self.inv.closes)

    def test_o_aviso_ao_inventaria(self):
        self.config(**home())
        r = self.S.inventaria_comprado("Creme de mãos", 90)
        self.assertEqual(r, {"ok": True, "dura_ate": "2027-05-02", "aviso": ""})
        p = self.inv.requests[-1]
        self.assertEqual((p["caminho"], p["corpo"], p["chave"]), ("/api/integracao/consumiveis/comprado", {"nome": "Creme de mãos", "dias": 90}, "Bearer chave-do-inventaria"))
        self.S.inventaria_comprado("Creme de mãos")
        self.assertEqual(self.inv.requests[-1]["corpo"], {"nome": "Creme de mãos"}, "sem os dias: só recomeça a contar")
        self.inv.status = 404
        self.assertEqual(self.S.inventaria_comprado("Leite"), {"ok": False, "aviso": ""}, "não é um consumível de lá: nada a dizer")
        self.inv.status = 500
        self.assertEqual(self.S.inventaria_comprado("Creme de mãos")["aviso"], "O InventarIA não respondeu: a compra fica guardada e vai para lá depois.")
        n = len(self.inv.requests)
        self.config(**dict(home(), repor={"inventario": False}))
        self.assertEqual(self.S.inventaria_comprado("Creme de mãos"), {"ok": False, "aviso": ""})
        self.assertEqual(len(self.inv.requests), n, "com a chave desligada, nada é chamado")

    def test_a_compra_pela_correria_recomeca_a_reposicao_e_avisa(self):
        self.config(**dict(home(), lista=[{"produto": "Creme de mãos Lume 50 g", "compras": []}, {"produto": "Sabão líquido 3 L", "compras": []}], historico=[]))
        cfg = self.S.load_config()
        text, mud = self.S._tool_i_bought({"produto": "Creme de mãos Lume 50 g", "dura_dias": 90}, cfg, {})
        rep = next(x for x in cfg["reposicao"] if x["nome"] == "Creme de mãos")
        self.assertEqual((rep["cada"], rep["unidade"], rep["desde"], rep["origem"]), (3, "mes", TODAY, "inventario"), "entra na Reposição com o nome do consumível")
        self.assertIn("volta em 02/02/2027", text)
        self.assertIn("O InventarIA já sabe.", text)
        self.assertEqual(self.inv.requests[-1]["corpo"], {"nome": "Creme de mãos", "dias": 90})
        self.assertEqual(mud["repor"]["nome"], "Creme de mãos", "a Reposição vai no diário, para a página aberta juntar")
        stale = {"reposicao": []}
        self.S.apply_daily(stale, dict(mud, rev=9))
        self.assertEqual(stale["reposicao"][0]["nome"], "Creme de mãos")
        n = len(self.inv.requests)
        self.S._tool_i_bought({"produto": "Sabão líquido 3 L"}, cfg, {})
        sab = next(x for x in cfg["reposicao"] if x["nome"] == "Sabão líquido 3 L")
        self.assertEqual((sab["desde"], sab["cada"]), (TODAY, 1), "sem a duração: a mesma, contando da compra")
        self.assertEqual(len(self.inv.requests), n, "não é um consumível: o InventarIA não é chamado")
        with self.assertRaises(self.S.ToolError):
            self.S._tool_i_bought({"produto": "Sabão líquido 3 L", "data": "2026-11-01", "dura_dias": 0}, cfg, {})

    def test_o_inventaria_e_chamado_fora_da_trava_da_configuracao(self):
        """A revisão: o InventarIA responde em até 6 s por endereço; com o comprei segurando a cfg_lock, o Salvar da tela
        esperava esse tempo todo. E a compra recusada (dura_dias errado) não anota o preço pago."""
        S = self.S
        self.config(**dict(home(), lista=[{"produto": "Creme de mãos Lume 50 g", "compras": []}], historico=[]))
        locked = []
        cons, notifies = S.consumiveis_inventaria, S.inventaria_comprado
        S.consumiveis_inventaria = lambda: (locked.append(S.cfg_lock.locked()), cons())[1]
        S.inventaria_comprado = lambda *a: (locked.append(S.cfg_lock.locked()), notifies(*a))[1]
        with self.assertRaisesRegex(S.ToolError, "dura_dias"):
            S.use_tool("comprei", {"produto": "Creme de mãos Lume 50 g", "preco_pago": 32.9, "dura_dias": 0}, "CorrerIA")
        self.assertEqual(S.paid_for("Creme de mãos Lume 50 g"), [], "recusada: nada anotado")
        text = S.use_tool("comprei", {"produto": "Creme de mãos Lume 50 g", "preco_pago": 32.9, "dura_dias": 90}, "CorrerIA")
        self.assertEqual(locked[-2:], [False, False], "a lista dos consumíveis e o aviso, os dois sem a trava")
        self.assertTrue(text.startswith("Anotei a compra de Creme de mãos Lume 50 g em 02/11/2026. Pago: R$ 32,90. Na Reposição, Creme de mãos volta em"), text)
        self.assertTrue(text.endswith(" O InventarIA já sabe."), text)
        self.assertEqual(self.inv.requests[-1]["corpo"], {"nome": "Creme de mãos", "dias": 90})
        self.assertEqual(S.load_config()["reposicao"][-1]["origem"], "inventario")
        self.assertEqual(S.JOURNAL[-1]["repor"]["nome"], "Creme de mãos")


class SeveralAtOnce(Scenario):
    """Os ingredientes de uma folha do MemorIA."""
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY

    def several(self, action, *names):
        return self.S.shopping_do({"acao": action, "nomes": list(names)}, "MemorIA")

    def item_list(self):
        return [self.S.name_of_item(i) for i in self.S.load_config()["lista"]]

    def test_saber_so_le(self):
        self.config(**dict(home(), repor={"memoria": True}))
        rev = self.S.load_config()["rev"]
        r = {x["nome"]: x for x in self.several("saber_varios", "Leite", " Creme  de mãos ", "Canela", "leite", "x", "")["itens"]}
        self.assertEqual(list(r), ["Leite", "Creme de mãos", "Canela"], "um de cada nome, sem os vazios")
        self.assertEqual(r["Leite"], {"nome": "Leite", "item": "Leite integral", "na_lista": True, "ultima": r["Leite"]["ultima"]})
        self.assertEqual((r["Creme de mãos"]["na_lista"], r["Creme de mãos"]["ultima"]), (False, "2026-08-10"))
        self.assertEqual((r["Canela"]["na_lista"], r["Canela"]["ultima"] or ""), (False, ""))
        self.assertEqual(self.S.load_config()["rev"], rev, "nada foi gravado")

    def test_por_e_tirar_numa_gravacao_so(self):
        self.config(**dict(home(), repor={"memoria": True}))
        rev, before = self.S.load_config()["rev"], self.item_list()
        r = self.several("lista_varios", "Leite", "Creme de mãos", "Farinha", "Leite integral")
        self.assertEqual((r["postos"], r["novos"], r["lista"]), (["Leite", "Creme de mãos", "Farinha"],) * 2 + ("",), "o Leite escolhido é outro produto; o Leite integral já estava")
        self.assertEqual(self.item_list(), before + ["Leite", "Creme de mãos", "Farinha"])
        self.assertEqual(self.S.load_config()["rev"], rev + 1, "uma gravação só")
        cream = next(i for i in self.S.load_config()["lista"] if self.S.name_of_item(i) == "Creme de mãos")
        self.assertEqual(cream["compras"], ["2026-08-10"], "volta do histórico com as compras")
        self.assertEqual(self.several("lista_varios", "Farinha"), {"versao": self.S.VERSION, "postos": [], "novos": [], "lista": ""})
        self.assertEqual(self.several("tirar_varios", "Leite", "Creme de mãos", "Farinha", "Canela")["tirados"], ["Leite", "Creme de mãos", "Farinha"])
        self.assertEqual(self.item_list(), before)
        self.assertEqual(next(h for h in self.S.load_config()["historico"] if h["produto"] == "Creme de mãos")["compras"], ["2026-08-10"])

    def test_com_listas_prontas_vai_para_a_padrao(self):
        self.config(**dict(home(), lista=[{"produto": "Leite integral", "compras": [], "listas": ["men"]}], repor={"memoria": True}, opcoes={"listas": True},
                           listas=[{"id": "sem", "nome": "Semanal", "padrao": True}, {"id": "men", "nome": "Mensal"}]))
        r = self.several("lista_varios", "Farinha", "Leite integral")
        self.assertEqual((r["postos"], r["novos"], r["lista"]), (["Farinha", "Leite integral"], ["Farinha"], "Semanal"), "o que já existia entra na lista, e o Desfazer não o apaga")

    def test_os_nomes(self):
        self.config(**dict(home(), repor={"memoria": True}))
        for names in ([], None, "Leite", ["", "x"]):
            with self.assertRaisesRegex(self.S.ToolError, "Mande nomes"):
                self.S.shopping_do({"acao": "lista_varios", "nomes": names}, "MemorIA")

    def test_a_versao_anterior_que_nao_grava_nao_segura(self):
        self.config(**dict(home(), repor={"memoria": True}))
        with unittest.mock.patch.object(self.S, "store_version", side_effect=OSError("disco")), unittest.mock.patch.object(self.S, "sync_enabled", return_value=True), \
                unittest.mock.patch.object(self.S, "_sync_soon") as sync:
            self.assertEqual(self.several("lista_varios", "Farinha")["postos"], ["Farinha"])
        sync.assert_called_once()


class PurchasesViaAPI(Server):
    @classmethod
    def prepares(cls):
        cls.S.write_config(dict({"cep": "88000-000", "raio_km": 2, "categorias": ["mercados"]}, **home()))

    def ask_for(self, method="GET", full_path="/api/integracao/compras?nome=Creme%20de%20m%C3%A3os", body=None, key=None, app=None):
        key = self.S.integration_key() if key is None else key
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{full_path}", method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers=dict({"Authorization": f"Bearer {key}", "Content-Type": "application/json"}, **({"X-App": app} if app else {})))
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def test_a_rota_com_a_chave(self):
        self.assertEqual(self.ask_for(key="errada")[0], 401)
        self.assertEqual(self.ask_for(key=self.S.correria_key())[0], 401, "a chave do CorrerIA não vale aqui")
        st, c = self.ask_for()
        self.assertEqual((st, c["na_lista"], c["ultima"]), (200, False, "2026-08-10"))
        self.assertEqual(self.ask_for(full_path="/api/integracao/compras")[0], 400)
        st, r = self.ask_for("POST", "/api/integracao/compras", {"nome": "Creme de mãos", "acao": "lista"})
        self.assertEqual((st, r["na_lista"]), (200, True))
        self.assertEqual(self.ask_for("POST", "/api/integracao/compras", {"nome": "Creme de mãos", "acao": "x"})[0], 400)
        self.assertEqual(self.ask_for("POST", "/api/integracao/compras", ["x"])[0], 400)
        # A rota da página para o Comprei hoje (pelo ingress, sem chave): sem o InventarIA na casa, nada a fazer
        st, r = self.ask_for("POST", "/api/reposicao/comprado", {"nome": "Creme de mãos", "dias": 90}, key="")
        self.assertEqual((st, r["ok"]), (200, False))
        self.assertEqual(self.ask_for("POST", "/api/reposicao/comprado", {"nome": "Creme de mãos", "dias": 0}, key="")[0], 400)
        self.assertEqual(self.ask_for("POST", "/api/reposicao/comprado", {"nome": ""}, key="")[0], 400)
        # E o Desfazer dele
        st, r = self.ask_for("POST", "/api/reposicao/desfeito", {"nome": "Creme de mãos", "dura_ate": "2026-08-20"}, key="")
        self.assertEqual((st, r["ok"]), (200, False))
        self.assertEqual(self.ask_for("POST", "/api/reposicao/desfeito", {"nome": "Creme de mãos", "dura_ate": ""}, key="")[0], 200, "1.153.4: vazio, não tinha duração")
        for bad in ({"nome": "", "dura_ate": "2026-08-20"}, {"nome": "Creme de mãos"}, {"nome": "Creme de mãos", "dura_ate": None}, {"nome": "Creme de mãos", "dura_ate": 0}, {"nome": "Creme de mãos", "dura_ate": "20/08"}, ["x"]):
            self.assertEqual(self.ask_for("POST", "/api/reposicao/desfeito", bad, key="")[0], 400)
        self.assertTrue(os.path.exists(self.S.INTEGRATION_FILE), "o servidor grava o arquivo ao subir")

    def test_os_ingredientes_do_memoria(self):
        """O MemorIA, com a chave dele, pergunta, põe e tira vários nomes de uma vez."""
        cfg = self.asks("GET", "/api/estado")[1]["config"]
        self.addCleanup(lambda: self.asks("PUT", "/api/config", dict(self.asks("GET", "/api/estado")[1]["config"], repor={"inventario": True})))
        route = "/api/integracao/compras"
        self.assertEqual(self.ask_for("POST", route, {"acao": "saber_varios", "nomes": ["Farinha"]}, app="MemorIA")[0], 401)
        self.assertEqual(self.asks("PUT", "/api/config", dict(cfg, repor={"memoria": True}))[0], 200)
        self.assertEqual(json.loads(_read(self.S.INTEGRATION_FILE))["compras_de"], ["MemorIA"])
        st, r = self.ask_for("POST", route, {"acao": "saber_varios", "nomes": ["Farinha", "Leite"]}, app="MemorIA")
        self.assertEqual((st, [(x["nome"], x["na_lista"]) for x in r["itens"]]), (200, [("Farinha", False), ("Leite", True)]))
        st, r = self.ask_for("POST", route, {"acao": "lista_varios", "nomes": ["Farinha", "Ovos"]}, app="MemorIA")
        self.assertEqual((st, r["postos"], r["novos"]), (200, ["Farinha", "Ovos"], ["Farinha", "Ovos"]))
        self.assertEqual(self.asks("GET", "/api/estado")[1]["config"]["mudou_por"], "MemorIA")
        self.assertEqual(self.ask_for("POST", route, {"acao": "tirar_varios", "nomes": ["Farinha", "Ovos"]}, app="MemorIA")[1]["tirados"], ["Farinha", "Ovos"])
        self.assertEqual(self.ask_for("POST", route, {"acao": "lista_varios", "nomes": []}, app="MemorIA")[0], 400)

    def test_cada_app_com_a_chave_dele(self):
        """O CronologIA só com os Remédios e limpeza do CronologIA ligados, e o InventarIA só com os Consumíveis do InventarIA. A recusa diz qual opção ligar,
        e a tela ligando vale na hora."""
        def turns_on(**restock):
            cfg = self.asks("GET", "/api/estado")[1]["config"]
            self.assertEqual(self.asks("PUT", "/api/config", dict(cfg, repor=restock))[0], 200)
        no = lambda option: (401, {"erro": f"O EconomIA recusou. Lá, ligue Mais › Configurações › Opções › {option}."})  # noqa: E731
        route, body = "/api/integracao/compras", {"nome": "Dipirona", "acao": "lista"}
        self.addCleanup(turns_on, inventario=True)
        turns_on(inventario=True)
        self.assertEqual(self.ask_for("POST", route, body, app="CronologIA"), no("Reposição › Remédios e limpeza do CronologIA"))
        self.assertEqual(self.ask_for(app="InventarIA")[0], 200)
        turns_on(cronologia=True)
        self.assertEqual(json.loads(_read(self.S.INTEGRATION_FILE))["compras_de"], ["CronologIA"], "o arquivo muda na hora")
        st, r = self.ask_for("POST", route, body, app="CronologIA")
        self.assertEqual((st, r["na_lista"], r["item"]), (200, True, "Dipirona"))
        self.assertEqual(self.asks("GET", "/api/estado")[1]["config"]["mudou_por"], "CronologIA")
        self.assertEqual(self.ask_for(app="InventarIA"), no("Reposição › Consumíveis do InventarIA"))
        self.assertEqual(self.ask_for(), no("Reposição › Consumíveis do InventarIA"), "sem o X-App, quem pede é o InventarIA")
        self.assertEqual(self.ask_for(app="MemorIA"), no("Lista de compras › Receitas do MemorIA"))
        self.assertEqual(self.ask_for(app="CronologIA", key="errada"), no("Reposição › Remédios e limpeza do CronologIA"))
        turns_on()
        self.assertEqual(self.ask_for("POST", route, body, app="CronologIA"), no("Reposição › Remédios e limpeza do CronologIA"))
        self.assertFalse(os.path.exists(self.S.INTEGRATION_FILE))


class FiscalInvoice(Scenario):
    """A nota fiscal lida no InventarIA marca a lista daqui, com o preço pago."""

    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY

    def home(self, *names, **more):
        self.config(**{"lista": [{"produto": n, "compras": []} for n in names], "repor": {"inventario": True}, **more})

    def view(self, *rows, **more):
        r = self.S.shopping_do({"acao": "nota_ver", "data": TODAY, "itens": [x if isinstance(x, dict) else {"nome": x} for x in rows], **more})
        name = lambda n: rows[n]["nome"] if isinstance(rows[n], dict) else rows[n]  # noqa: E731
        return {c["produto"]: [name(n) for n in c["linhas"]] for c in r["certos"]}, {name(d["linha"]): d["opcoes"] for d in r["duvidas"]}

    def item(self, name):
        return next(i for i in self.S.load_config()["lista"] if self.S.name_of_item(i) == name)

    def test_o_que_casa_com_certeza(self):
        self.home("Leite", "Leite integral", "Arroz 5 kg", "Bananas", "Pão", "Queijo", "Açúcar", "Coxinha da asa ou asinha", "Creme de leite")
        correct, doubts = self.view("LEITE INTEGRAL AURORA 1L", "ARROZ LUME T1 5KG", {"nome": "BANANA PRATA", "un": "KG"}, "PAO FRANCES", "PAO DE QUEIJO LUME 400G",
                                   "Leite Condensado Lume 395g", "ACUCAR REFINADO LUME 1KG", "ACUCAR CRISTAL AURORA 1KG", "ASINHA FGO CONG 1KG", "SACOLA PLASTICA", "", "x")
        self.assertEqual(correct, {"Leite integral": ["LEITE INTEGRAL AURORA 1L"], "Arroz 5 kg": ["ARROZ LUME T1 5KG"], "Bananas": ["BANANA PRATA"], "Pão": ["PAO FRANCES"],
                                  "Açúcar": ["ACUCAR REFINADO LUME 1KG", "ACUCAR CRISTAL AURORA 1KG"], "Coxinha da asa ou asinha": ["ASINHA FGO CONG 1KG"]},
                         "o Leite integral, que diz mais que o Leite; o pão de queijo não é o Pão nem o Queijo")
        self.assertEqual(doubts, {})

    def test_o_que_a_pessoa_escolhe(self):
        self.home("Leite", "Sabão em pó", "Arroz 5 kg", "Creme de leite", "Café Lume tradicional", "Café Lume forte", "Detergente neutro", "Pão")
        correct, doubts = self.view("SAB PO LUME 800G", "LTE DESN AURORA 1L", "CR LEITE AURORA 200G", "ARROZ LUME 1KG", "CAFE LUME 500G", "PO DESCOLORANTE", "MACA GALA")
        self.assertEqual(correct, {})
        self.assertEqual(doubts, {"SAB PO LUME 800G": ["Sabão em pó"], "LTE DESN AURORA 1L": ["Leite"], "CR LEITE AURORA 200G": ["Creme de leite", "Leite"],
                                   "ARROZ LUME 1KG": ["Arroz 5 kg"], "CAFE LUME 500G": ["Café Lume forte", "Café Lume tradicional"]},
                         "abreviado, de outro tamanho ou com menos palavras: pergunta")
        self.home("Leite")
        self.assertEqual(self.view("LEITE AURORA 1L", "LTE DESN AURORA 1L"), ({"Leite": ["LEITE AURORA 1L"]}, {}), "o Leite já está certo: a abreviada não pergunta")
        self.home("Leite", "leite 1 L")
        self.assertEqual(self.view("LEITE AURORA 1L"), ({}, {"LEITE AURORA 1L": ["Leite", "leite 1 L"]}), "dois que dizem o mesmo: pergunta")

    def test_o_nome_da_nota_e_o_completo(self):
        self.home("Detergente neutro")
        self.assertEqual(self.view({"nome": "Detergente Neutro Lume 500 ml", "original": "DET NEUT LUME"})[0], {"Detergente neutro": ["Detergente Neutro Lume 500 ml"]})
        self.S.vocab()["marcas"].add("aurora")
        self.addCleanup(self.S.vocab()["marcas"].discard, "aurora")
        self.assertEqual(self.view("Aurora Detergente Neutro")[0], {"Detergente neutro": ["Aurora Detergente Neutro"]}, "a marca na frente")
        for items in (None, [], [{"nome": ""}, "x"], "Leite"):
            with self.assertRaisesRegex(self.S.ToolError, "Mande os itens da nota"):
                self.S.shopping_do({"acao": "nota_ver", "itens": items})

    def i_bought(self, *items, **more):
        return self.S.shopping_do({"acao": "nota_comprei", "data": TODAY, "loja": "SUPERMERCADO SOLARIS LTDA", "total": 60.5,
                                     "itens": [{"produto": p, "valor": v, "qtd": q} for p, v, q in items], **more})

    def test_marca_com_o_preco_e_desfaz(self):
        S = self.S
        self.home(lista=[{"produto": "Leite", "compras": ["2026-10-20"], "listas": ["sem", "men"]}, {"produto": "Café", "compras": [], "listas": ["sem"]}, "Pão"],
                  opcoes={"listas": True}, listas=[{"id": "sem", "nome": "Semanal", "padrao": True}, {"id": "men", "nome": "Mensal", "comprados": ["leite"]}],
                  reposicao=[{"id": "r1", "nome": "Café", "cada": 1, "unidade": "mes", "desde": "2026-10-01"}])
        before, rev = S.load_config(), S.load_config()["rev"]
        with unittest.mock.patch.object(S, "inventaria_comprado") as did_notify, unittest.mock.patch.object(S, "_sync_soon") as ha:
            r = self.i_bought(("Leite", 9.98, 2), ("Leite", 6.02, 1), ("Café", "21,90", 1), ("Pão", 5.32, 0.532), ("Arroz", 30, 1))
            self.assertEqual((r["marcados"], did_notify.called, ha.called), (["Leite", "Café", "Pão"], False, False), "o Arroz não está na lista; o InventarIA já sabe")
        cfg = S.load_config()
        self.assertEqual(cfg["rev"], rev + 1, "uma gravação só")
        self.assertEqual([self.item(n)["compras"] for n in ("Leite", "Café", "Pão")], [["2026-10-20", TODAY], [TODAY], [TODAY]])
        self.assertEqual([sorted(l.get("comprados") or []) for l in cfg["listas"]], [["cafe", "leite"], ["leite"]])
        self.assertEqual(cfg["reposicao"][0]["desde"], TODAY, "a Reposição recomeça")
        self.assertEqual([S.paid_for(n)[-1][:2] for n in ("Leite", "Café", "Pão")], [[TODAY, 5.33], [TODAY, 21.9], [TODAY, 10.0]], "o preço de um, e o do quilo")
        self.assertEqual([(e["fonte"], e["total"]) for e in S.expenses_read(TODAY)["dias"][TODAY]], [("nota", 60.5)], "o total da nota, uma vez")
        self.assertEqual(self.view("LEITE AURORA 1L", "CAFE LUME 500G"), ({}, {}), "a mesma nota de novo: nada a marcar")
        self.assertEqual(S.shopping_do({"acao": "nota_desfazer", "id": r["id"]})["ok"], True)
        cfg = S.load_config()
        self.assertEqual([self.item(n)["compras"] for n in ("Leite", "Café", "Pão")], [["2026-10-20"], [], []])
        self.assertEqual([sorted(l.get("comprados") or []) for l in cfg["listas"]], [[], ["leite"]], "o que a Mensal já tinha fica")
        self.assertEqual((cfg["reposicao"][0]["desde"], [S.paid_for(n) for n in ("Leite", "Café", "Pão")]), ("2026-10-01", [[], [], []]))
        self.assertFalse(S.expenses_read(TODAY)["dias"].get(TODAY))
        self.assertEqual(len(before["lista"]), len(cfg["lista"]))
        with self.assertRaisesRegex(S.ToolError, "não dá mais para desfazer"):
            S.shopping_do({"acao": "nota_desfazer", "id": r["id"]})

    def test_a_nota_de_outro_dia(self):
        S = self.S
        self.home(lista=[{"produto": "Leite", "compras": ["2026-10-30"], "listas": ["sem"]}, {"produto": "Café", "compras": [], "listas": ["sem"]}], opcoes={"listas": True},
                  listas=[{"id": "sem", "nome": "Semanal"}], reposicao=[{"id": "r1", "nome": "Leite", "cada": 1, "unidade": "semana", "desde": "2026-10-30"}],
                  sync={"ativo": True, "entidade": "todo.casa"})
        with unittest.mock.patch.object(S, "_sync_soon") as ha:
            r = self.i_bought(("Leite", 5, 1), ("Café", 0, 0), data="2026-10-25", total=None)
            self.assertTrue(ha.called)
        cfg = S.load_config()
        self.assertEqual((cfg["listas"][0]["comprados"], cfg["reposicao"][0]["desde"]), (["cafe"], "2026-10-30"), "o Leite foi comprado depois da nota: segue como está")
        self.assertEqual((self.item("Leite")["compras"], S.paid_for("Leite"), S.paid_for("Café")), (["2026-10-25", "2026-10-30"], [["2026-10-25", 5.0, "SUPERMERCADO SOLARIS LTDA"]], []))
        journal = S.JOURNAL[-2:]
        page = {"lista": [{"produto": "Leite", "compras": []}, {"produto": "Café", "compras": [], "listas": ["sem"]}], "opcoes": {"listas": True}, "listas": [{"id": "sem", "nome": "Semanal"}]}
        for d in journal:
            S.apply_daily(page, d)
        self.assertEqual((page["listas"][0]["comprados"], page["lista"][1]["compras"]), (["cafe"], ["2026-10-25"]), "a página aberta junta a compra de outro dia")
        S.shopping_do({"acao": "nota_desfazer", "id": r["id"]})
        S.apply_daily(page, S.JOURNAL[-1])
        self.assertEqual((page["listas"][0]["comprados"], page["lista"][1]["compras"]), ([], []))
        self.assertEqual(S._invoice_day({"data": "2026-12-25"}), TODAY, "um dia que não chegou é hoje")

    def test_a_loja_com_o_nome_das_ofertas(self):
        S, of = self.S, {"categorias": [{"id": "mercados", "redes": [{"id": "lume", "nome": "Lume"}, {"id": "lumec", "nome": "Lume Center"}]}]}
        self.assertEqual([S._invoice_store(n, {}, of) for n in ("SUPERMERCADO LUME LTDA", "LUME CENTER S/A", "Mercado  da Ana", None)], ["Lume", "Lume Center", "Mercado da Ana", ""])

    def test_o_que_nao_da(self):
        S = self.S
        self.home("Leite")
        with self.assertRaisesRegex(S.ToolError, "não estão mais na lista"):
            self.i_bought(("Arroz", 5, 1))
        with self.assertRaisesRegex(S.ToolError, "acao vale"):
            S.shopping_do({"acao": "nota_ver", "nome": "Leite", "itens": [{"nome": "Leite"}]}, "CronologIA")
        ids = []
        with unittest.mock.patch.object(S, "store_version", side_effect=OSError("cheio")):
            for _ in range(31):
                ids.append(self.i_bought(("Leite", 5, 1))["id"])
        with self.assertRaisesRegex(S.ToolError, "não dá mais"):
            S.shopping_do({"acao": "nota_desfazer", "id": ids[0]})
        S.PAID_DONE_LIST.clear()
        self.assertTrue(S.shopping_do({"acao": "nota_desfazer", "id": ids[-1]})["ok"], "sem o preço para desfazer, a compra volta")
