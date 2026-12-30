"""O que cada IA conectada leu pelo conector MCP nos últimos 7 dias (só o nome da ferramenta e quantas vezes) e o aviso da conexão do Claude usada de
fora dos endereços dele. A casa, as pessoas e os endereços são inventados (os de exemplo da RFC 5737)."""
import json
import os
import time
import unittest
import urllib.request
from datetime import datetime, timedelta
import unittest.mock as mock

from tests import test_server as TS
from tests.base import temp_folder
from tests.test_read_only import ViaDoor
from services import access_log as X
from services import notice_buttons as B
from ai import tools_correria as F
from ai import mcp as M

S = TS.S
CLAUDE, OUT_MARK, OUT_2, HOME, HA = "160.79.104.10", "203.0.113.9", "198.51.100.7", "192.168.0.50", "172.30.33.4"
ANA, BETO = {"id": "person.ana", "nome": "Ana", "usuario": "u-ana", "celulares": ["notify.mobile_app_ana"]}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto", "celulares": ["notify.mobile_app_tablet"]}
ACCOUNTS = {"id": "gerencia_contas", "nome": "contas", "titulo": "Contas a pagar", "app": {"app": "gerencia", "nome": "GerencIA"}}
CALENDAR = {"id": "cronologia_agenda", "nome": "agenda", "titulo": "Agenda", "app": {"app": "cronologia", "nome": "CronologIA"}}
BALANCE = {"id": "gerencia_saldo", "nome": "saldo", "titulo": "Saldo", "app": {"app": "gerencia", "nome": "GerencIA"}}


class FromWhere(unittest.TestCase):
    def test_o_endereco_so_vale_de_quem_a_casa_confia(self):
        src = lambda pair, hdr=None: str(X.from_where(pair, hdr, lambda: "192.168.0.2") or "")  # noqa: E731
        for pair, hdr, leaves, why in (
                (OUT_MARK, None, OUT_MARK, "direto na porta de fora"), ("::ffff:" + OUT_MARK, None, OUT_MARK, "o mesmo, escrito em IPv6"),
                (HOME, None, "", "a rede de casa: um proxy ou o próprio roteador"), ("100.64.0.9", None, "", "a operadora"), ("::1", None, "", "o próprio computador"),
                ("172.71.1.1", None, "", "a Cloudflare com a nuvem laranja, sem dizer quem está por trás"),
                (HA, OUT_MARK, OUT_MARK, "o Cloudflared, que é um app do Home Assistant"), ("192.168.0.2", OUT_MARK, OUT_MARK, "ele, no computador do Home Assistant"),
                (HOME, OUT_MARK, "", "alguém da rede de casa escreveu o cabeçalho"), (OUT_MARK, OUT_2, "", "de fora também não"),
                (HA, "", "", "sem o cabeçalho"), (HA, "garbage", "", "sem um endereço nele"), (HA, f"{OUT_MARK}, {OUT_2}", "", "dois"), (HA, "240.9.9.9", "", "o Pseudo IPv4"),
                (HA, "10.0.0.4", "", "um endereço de dentro"), (HA, "2804:14c::1", "2804:14c::1", "IPv6")):
            with self.subTest(why):
                self.assertEqual(src(pair, hdr), leaves)

    def test_as_faixas_do_claude(self):
        for ip, yes in ((CLAUDE, True), ("160.79.111.255", True), ("160.79.112.0", False), ("153.61.208.1", True), ("153.61.223.254", True), ("153.61.224.1", False), (OUT_MARK, False),
                        ("2607:6bc0::10", True), ("2804:14c::1", False)):
            self.assertIs(X.from_claude(X._ip(ip)), yes, ip)

    def test_o_mesmo_lugar(self):
        self.assertEqual([X.place(X._ip(i)) for i in (OUT_MARK, "2804:14c:1::5")], ["203.0.113.0/24", "2804:14c:1::/48"])


class InFile(unittest.TestCase):
    def setUp(self):
        self.file = os.path.join(temp_folder(self), "acessos.json")
        self.time, self.log = datetime(2026, 12, 25, 10).timestamp(), []
        self.a = self.new_item()

    def new_item(self):
        return X.AccessLog(self.file, lambda *a: self.log.append(" ".join(map(str, a))), lambda: self.time)

    def days(self, n):
        self.time = (datetime.fromtimestamp(self.time) + timedelta(days=n)).timestamp()

    def test_por_app_do_mais_lido_para_o_menos(self):
        for f in (CALENDAR, ACCOUNTS, ACCOUNTS, BALANCE):
            self.a.has_read("x-1", f)
        self.a.has_read("x-2", CALENDAR)
        self.assertEqual(self.a.public_item("x-1", "2026-12-01T08:00:00"), {"desde": "2026-12-25", "apps": [
            {"nome": "GerencIA", "itens": [["Contas a pagar", 2], ["Saldo", 1]]}, {"nome": "CronologIA", "itens": [["Agenda", 1]]}]})
        self.assertEqual(self.a.public_item("x-9")["apps"], [])

    def test_sao_7_dias_com_o_de_hoje(self):
        self.a.has_read("x-1", ACCOUNTS)
        self.days(6)
        self.a.has_read("x-1", CALENDAR)
        self.assertEqual([a["nome"] for a in self.a.public_item("x-1", "2026-12-01")["apps"]], ["CronologIA", "GerencIA"])
        self.assertEqual(self.a.public_item("x-1", "2026-12-01")["desde"], "", "já faz 7 dias que conta")
        self.assertEqual(self.a.public_item("x-1", "2026-12-30T09:00:00")["desde"], "2026-12-30", "a conexão é mais nova que isso")
        self.days(1)
        self.assertEqual([a["nome"] for a in self.a.public_item("x-1", "2026-12-01")["apps"]], ["CronologIA"])
        self.a.stash()
        with open(self.file, encoding="utf-8") as f:
            d = json.load(f)
        self.assertEqual((list(d["nomes"]), list(d["ias"]["x-1"]["dias"])), (["cronologia_agenda"], ["2026-12-31"]), "o que passou sai do arquivo")

    def test_guarda_e_le_de_novo(self):
        self.a.stash()
        self.assertFalse(os.path.exists(self.file), "nada mudou, nada gravado")
        self.a.has_read("x-1", ACCOUNTS)
        self.a.has_read("x-2", ACCOUNTS)
        self.assertTrue(self.a.strange("x-1", X._ip(OUT_MARK)))
        self.a.notified_items("x-1", ["notify.a"])
        self.a.stash({"x-1"})
        b = self.new_item()
        self.assertEqual((b.public_item("x-1")["apps"], b.public_item("x-2")["apps"]), ([{"nome": "GerencIA", "itens": [["Contas a pagar", 1]]}], []), "a conexão que não existe mais sai")
        self.assertFalse(b.strange("x-1", X._ip(OUT_MARK)), "o app reiniciou, e o aviso já foi")
        self.assertEqual(b.remove("x-1"), ["notify.a"])
        self.assertEqual((b.remove("x-1"), b.public_item("x-1")["apps"]), ([], []))
        b.stash()
        b.has_read("x-1", ACCOUNTS)
        b.forget()
        self.assertEqual(self.new_item().public_item("x-1")["apps"], [])

    def test_o_arquivo_estragado(self):
        for d in ([], {"comecou": 3, "nomes": [], "ias": {"x-1": 4}}, {"comecou": "ontem", "nomes": {"a": ["só um"], "b": ["GerencIA", "Saldo"]},
                  "ias": {"x-1": {"dias": {"lixo": {"b": 1}, "2026-12-25": {"a": 2, "b": 3, "c": True, "d": "x"}}, "avisos": 5, "celulares": "x"}}}):
            with open(self.file, "w", encoding="utf-8") as f:
                json.dump(d, f)
            a = self.new_item()
            self.assertEqual(a.public_item("x-1"), {"desde": "2026-12-25", "apps": [{"nome": "GerencIA", "itens": [["Saldo", 3]]}] if isinstance(d, dict) and d["nomes"] else []})
            self.assertEqual(a.remove("x-1"), [])

    def test_o_disco_cheio(self):
        self.a.has_read("x-1", ACCOUNTS)
        with mock.patch.object(X.notebook, "write_owner_only", side_effect=OSError("cheio")):
            self.a.stash()
        self.assertIn("cheio", self.log[0])
        self.a.stash()
        self.assertTrue(os.path.exists(self.file), "tenta de novo no minuto seguinte")

    def test_um_aviso_por_lugar(self):
        e = lambda ip, con="x-1": self.a.strange(con, X._ip(ip))  # noqa: E731
        self.assertFalse(self.a.strange("x-1", None), "sem saber de onde, calado")
        self.assertFalse(e(CLAUDE))
        self.assertTrue(e(OUT_MARK))
        self.assertFalse(e("203.0.113.200"), "a mesma rede")
        self.assertFalse(e(OUT_2), "outro lugar, mas nem uma hora depois")
        self.assertTrue(e(OUT_MARK, "x-2"), "outra conexão")
        self.time += X.PAUSE
        self.assertTrue(e(OUT_2))
        self.time += X.PAUSE
        self.assertFalse(e(OUT_MARK))
        self.time += X.REPEATS
        self.assertTrue(e(OUT_MARK), "7 dias depois, de novo")

    def test_o_que_nao_chegou_volta_em_10_minutos(self):
        ip = X._ip(OUT_MARK)
        self.assertTrue(self.a.strange("x-1", ip))
        self.a.did_not_go("x-1", ip)
        self.assertFalse(self.a.strange("x-1", ip))
        self.time += 601
        self.assertTrue(self.a.strange("x-1", ip))


class TheHook(unittest.TestCase):
    """O que o mcp.py conta como leitura."""

    def test_so_o_que_leu_de_verdade(self):
        read_items = []
        f = lambda name, **k: {"id": f"gerencia_{name}", "nome": name, "titulo": name, "descricao": "", "entrada": {"type": "object", "properties": {}}, "grava": False, "apaga": False,  # noqa: E731
                               "app": {"app": "gerencia", "nome": "GerencIA"}, **k}
        every_one = {x["id"]: x for x in (f("resumo"), f("lancar", grava=True), f("tocar", age=True), f(F.ASK, age=True), f("falha"))}

        class ToolDef:
            find = staticmethod(every_one.get)
            use = staticmethod(lambda f, *a: ("texto secreto", f["nome"] == "falha"))
        s = M.Server(ToolDef, "1", "Base.", on_read=lambda who, f: read_items.append((who["id"], f["nome"])))
        for view_only in (False, True):
            for name in every_one:
                s.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": {}}}, {"id": "x-1", "so_ver": view_only})
        self.assertEqual(read_items, [("x-1", "resumo"), ("x-1", F.ASK), ("x-1", "resumo")])


class ViaConnector(ViaDoor):
    """O caminho inteiro: o Claude conectado, o /mcp, a tela e o aviso no celular de quem administra (Ana)."""

    def setUp(self):
        super().setUp()
        S.ACCESSES.forget()
        self.addCleanup(S.ACCESSES.forget)
        buttons = B.Buttons(os.path.join(temp_folder(self), "botoes.json"), listen=self.listen, snooze=lambda s: time.sleep(0.02))
        buttons.make = S.BUTTONS.make
        self.addCleanup(buttons.forget)
        self.sent_items, self.bell, self.folks, self.src = [], [], [ANA], OUT_MARK
        send = lambda cel, body, what: (self.sent_items.append((cel, body)), True)[1]  # noqa: E731
        for target, name, value in ((S, "who_manages", lambda force=True: self.folks), (S, "send_for_approval", send), (S, "shortcut", lambda: "/app/x"),
                                  (S, "BUTTONS", buttons),
                                  (S.Webhook, "who", lambda s: self.src)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.tok = self.connect()
        self.con = S.AUT.connections()[0]["id"]

    @staticmethod
    def listen(is_ready, arrived, follows):
        is_ready()
        while follows():
            time.sleep(0.02)

    def read(self, tok=None):
        st, r = self.mcp(tok or self.tok, "tools/call", {"name": "gerencia_resumo", "arguments": {}})
        self.assertEqual((st, r["result"]["isError"]), (200, False), "nunca bloqueia")

    def wait(self, n, what=None):
        what = self.sent_items if what is None else what
        for _ in range(150):
            if len(what) >= n:
                break
            time.sleep(0.02)
        time.sleep(0.05)
        self.assertEqual(len(what), n, what)

    def test_o_que_leu_aparece_na_tela(self):
        self.read()
        self.read()
        self.mcp(self.tok, "tools/call", {"name": "gerencia_lancar", "arguments": {"descricao": "Feira", "valor": 12}})
        c = S.app_state()["mcp"]["conexoes"][0]
        self.assertEqual(c["leu"]["apps"], [{"nome": "GerencIA", "itens": [["Resumo", 2]]}], "a mudança fica nas Últimas mudanças")
        self.assertIs(c["claude"], True)
        S.ACCESSES.stash({self.con})
        with open(S.ACCESSES.file, encoding="utf-8") as f:
            self.assertEqual(set(json.load(f)["ias"][self.con]), {"dias", "avisos", "celulares"}, "nem o conteúdo nem o pedido")
        self.assertEqual(self.sent_items, [], "de início, desligado")

    def test_a_chave_e_de_quem_administra(self):
        self.assertIs(S.app_state()["mcp"]["avisa"], False)
        self.assertEqual(self.post("/api/mcp/avisar", {"on": True}, "u-beto"), (403, {"erro": "Só quem administra muda o aviso de acesso estranho."}))
        self.post("/api/config", {"acesso_aviso": True}, "u-beto")
        self.assertIs(S.load_config()["acesso_aviso"], False, "nem pelo outro caminho")
        self.assertEqual(self.post("/api/mcp/avisar", {"on": "sim"}), (400, {"erro": "Ligado ou desligado."}))
        st, e = self.post("/api/mcp/avisar", {"on": True})
        self.assertEqual((st, e["mcp"]["avisa"]), (200, True))
        self.assertIs(json.loads(S.options_text())["aviso_acesso_estranho"], True, "a IA vê")
        with self.assertRaises(ValueError):
            S.change_options({"aviso_acesso_estranho": False})  # e não muda: quem copiou o acesso desligaria o aviso dele
        self.assertEqual(S.who_receives_urgent(), {"urgente": ["Ana"]})
        S.save_config({"acesso_aviso": False})
        self.assertEqual(S.who_receives_urgent(), {})

    def test_o_aviso_com_o_desconectar(self):
        S.save_config({"acesso_aviso": True})
        self.src = CLAUDE
        self.read()
        self.src = HOME
        self.read()
        self.assertEqual(self.sent_items, [])
        self.src = OUT_MARK
        self.read()
        self.read()
        self.wait(1)
        cel, body = self.sent_items[0]
        self.assertEqual((cel, body["title"], body["data"]["clickAction"], [a["title"] for a in body["data"]["actions"]]),
                         ("notify.mobile_app_ana", "CorrerIA · 🔐 Acesso estranho", "/app/x/mcp", ["Desconectar"]))
        self.assertEqual(body["message"], f"A conexão do Claude de Ana foi usada de um endereço que não é do Claude: {OUT_MARK}. Na dúvida, desconecte: para voltar, é só conectar de novo.")
        tap = lambda login: S.BUTTONS.answer({"data": {"action": body["data"]["actions"][0]["action"]}, "context": {"user_id": login}})  # noqa: E731
        tap("u-beto")
        self.assertEqual(len(S.AUT.connections()), 1, "o toque de outro login não vale")
        tap("u-ana")
        self.wait(2)
        self.assertEqual((S.AUT.connections(), self.sent_items[1][1]["title"], self.sent_items[1][1]["message"], self.sent_items[1][1]["data"]["tag"]),
                         ([], "CorrerIA · 🔐 Claude desconectado", "Ana desconectou. Para voltar, conecte de novo.", body["data"]["tag"]))
        self.assertEqual(self.mcp(self.tok, "tools/list")[0], 401)

    def test_desconectado_na_tela_o_aviso_sai_do_celular(self):
        S.save_config({"acesso_aviso": True})
        self.read()
        self.wait(1)
        self.assertEqual(self.post("/api/mcp/desconectar", {"id": self.con})[0], 200)
        self.assertEqual((self.sent_items[1][1]["message"], S.BUTTONS.data()), ("clear_notification", {}))
        self.tok = self.connect()
        self.read()
        self.wait(3)
        self.assertEqual(self.post("/api/mcp/desconectar-todas", {})[0], 200)
        self.assertEqual((self.sent_items[3][1]["message"], S.AUT.connections()), ("clear_notification", []))

    def test_ja_desconectada(self):
        S.ACCESSES.notified_items(self.con, ["notify.mobile_app_ana"])
        S.AUT.disconnect(self.con)
        S.answer_access(self.con, "desconectar", {"id": "person.ana", "nome": "Ana"})
        self.assertEqual(self.sent_items[0][1]["title"], "CorrerIA · 🔐 Já não estava conectado")
        S.ACCESSES.notified_items(self.con, ["notify.mobile_app_ana"])
        with mock.patch.object(S.AUT, "disconnect", side_effect=S.backups.DataError("O disco está cheio.")):
            S.answer_access(self.con, "desconectar", {"id": "person.ana", "nome": "Ana"})
        self.assertEqual((self.sent_items[1][1]["title"], self.sent_items[1][1]["message"]), ("CorrerIA · 🔐 Não desconectei", "O disco está cheio."))

    def test_sem_celular_vai_ao_sino(self):
        S.save_config({"acesso_aviso": True})
        self.folks = []
        with mock.patch.object(S, "ha_post", lambda route, body, *a: self.bell.append((route, body["message"]))):
            self.read()
            self.wait(1, self.bell)
        self.assertEqual(self.bell[0][0], "/services/persistent_notification/create")
        self.assertTrue(self.bell[0][1].endswith("Abra o CorrerIA, em Configurações › MCP."))
        con = S.AUT.connection(self.tok["access_token"])
        with mock.patch.object(S, "ha_post", side_effect=OSError("fora do ar")), mock.patch.object(S, "who_manages", side_effect=OSError("fora do ar")):
            with self.assertRaises(OSError):
                S.notify_access(con, X._ip(OUT_2))
        self.assertIn("tentou", S.ACCESSES.data()["ias"][self.con]["avisos"], "daqui a pouco, tenta de novo")

    def test_so_a_do_claude_de_fora(self):
        """O Claude Code volta para o próprio computador, e o ChatGPT não é o Claude: nenhum dos dois avisa."""
        S.save_config({"acesso_aviso": True})
        for uris, yes in ((["https://claude.ai/api/mcp/auth_callback"], True), (["https://claude.com/api/mcp/auth_callback"], True), (["http://localhost/callback"], False), (["https://chatgpt.com/volta"], False),
                          (["https://claude.ai.exemplo.com/volta"], False), (["https://claude.ai/volta", "http://localhost/callback"], False)):
            cli = S.AUT.record({"client_name": "Claude", "redirect_uris": uris, "token_endpoint_auth_method": "none"})
            self.assertIs(S.AUT.from_claude({"cliente": cli["client_id"]}), yes, uris)
        self.assertIs(S.AUT.from_claude({"cliente": "sumiu"}), False)
        cli = S.AUT.record({"client_name": "Claude", "redirect_uris": ["https://claude.app/volta"], "token_endpoint_auth_method": "none"})
        self.assertIs(S.AUT.from_claude({"cliente": cli["client_id"]}), False)
        with mock.patch.object(S.tables, "claude_hosts", lambda: ["claude.app"]):
            self.assertIs(S.AUT.from_claude({"cliente": cli["client_id"]}), True, "o site novo chega pela tabela")

    def test_pelo_tunel(self):
        S.save_config({"acesso_aviso": True})
        pair = [HA]
        with mock.patch.object(S.Webhook, "who", lambda s: pair[0]):
            srv = S.WebhookServer(("127.0.0.1", 0), S.WebhookTunnel)
            TS.threading.Thread(target=srv.serve_forever, daemon=True).start()
            self.addCleanup(srv.server_close)
            self.addCleanup(srv.shutdown)

            def ask_for(hdr):
                body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}).encode()
                req = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}/mcp", body, {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                                             "Authorization": "Bearer " + self.tok["access_token"], "CF-Connecting-IP": hdr})
                with urllib.request.urlopen(req, timeout=10) as r:
                    self.assertEqual(r.status, 200)
            ask_for(CLAUDE)
            pair[0] = HOME
            ask_for(OUT_MARK)
            time.sleep(0.2)
            self.assertEqual(self.sent_items, [], "na rede de casa qualquer um escreve o cabeçalho")
            pair[0] = HA
            ask_for(OUT_MARK)
            self.wait(1)


for _n in [n for n in dir(ViaDoor) if n.startswith("test_") and n not in vars(ViaConnector)]:  # só o preparo dela; os testes rodam lá
    setattr(ViaConnector, _n, None)
del ViaDoor

if __name__ == "__main__":
    unittest.main()
