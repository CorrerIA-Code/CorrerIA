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
from tests.base import pasta_temp
from tests.test_read_only import PelaPorta
from services import access_log as X
from services import notice_buttons as B
from ai import tools_correria as F
from ai import mcp as M

S = TS.S
CLAUDE, FORA, FORA_2, CASA, HA = "160.79.104.10", "203.0.113.9", "198.51.100.7", "192.168.0.50", "172.30.33.4"
ANA, BETO = {"id": "person.ana", "nome": "Ana", "usuario": "u-ana", "celulares": ["notify.mobile_app_ana"]}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto", "celulares": ["notify.mobile_app_tablet"]}
CONTAS = {"id": "gerencia_contas", "nome": "contas", "titulo": "Contas a pagar", "app": {"app": "gerencia", "nome": "GerencIA"}}
AGENDA = {"id": "cronologia_agenda", "nome": "agenda", "titulo": "Agenda", "app": {"app": "cronologia", "nome": "CronologIA"}}
SALDO = {"id": "gerencia_saldo", "nome": "saldo", "titulo": "Saldo", "app": {"app": "gerencia", "nome": "GerencIA"}}


class DeOnde(unittest.TestCase):
    def test_o_endereco_so_vale_de_quem_a_casa_confia(self):
        de = lambda par, cab=None: str(X.de_onde(par, cab, lambda: "192.168.0.2") or "")  # noqa: E731
        for par, cab, sai, porque in (
                (FORA, None, FORA, "direto na porta de fora"), ("::ffff:" + FORA, None, FORA, "o mesmo, escrito em IPv6"),
                (CASA, None, "", "a rede de casa: um proxy ou o próprio roteador"), ("100.64.0.9", None, "", "a operadora"), ("::1", None, "", "o próprio computador"),
                ("172.71.1.1", None, "", "a Cloudflare com a nuvem laranja, sem dizer quem está por trás"),
                (HA, FORA, FORA, "o Cloudflared, que é um app do Home Assistant"), ("192.168.0.2", FORA, FORA, "ele, no computador do Home Assistant"),
                (CASA, FORA, "", "alguém da rede de casa escreveu o cabeçalho"), (FORA, FORA_2, "", "de fora também não"),
                (HA, "", "", "sem o cabeçalho"), (HA, "lixo", "", "sem um endereço nele"), (HA, f"{FORA}, {FORA_2}", "", "dois"), (HA, "240.9.9.9", "", "o Pseudo IPv4"),
                (HA, "10.0.0.4", "", "um endereço de dentro"), (HA, "2804:14c::1", "2804:14c::1", "IPv6")):
            with self.subTest(porque):
                self.assertEqual(de(par, cab), sai)

    def test_as_faixas_do_claude(self):
        for ip, sim in ((CLAUDE, True), ("160.79.111.255", True), ("160.79.112.0", False), ("153.61.208.1", True), ("153.61.223.254", True), ("153.61.224.1", False), (FORA, False),
                        ("2607:6bc0::10", True), ("2804:14c::1", False)):
            self.assertIs(X.do_claude(X._ip(ip)), sim, ip)

    def test_o_mesmo_lugar(self):
        self.assertEqual([X.lugar(X._ip(i)) for i in (FORA, "2804:14c:1::5")], ["203.0.113.0/24", "2804:14c:1::/48"])


class NoArquivo(unittest.TestCase):
    def setUp(self):
        self.arq = os.path.join(pasta_temp(self), "acessos.json")
        self.hora, self.registro = datetime(2026, 12, 25, 10).timestamp(), []
        self.a = self.novo()

    def novo(self):
        return X.Acessos(self.arq, lambda *a: self.registro.append(" ".join(map(str, a))), lambda: self.hora)

    def dias(self, n):
        self.hora = (datetime.fromtimestamp(self.hora) + timedelta(days=n)).timestamp()

    def test_por_app_do_mais_lido_para_o_menos(self):
        for f in (AGENDA, CONTAS, CONTAS, SALDO):
            self.a.leu("x-1", f)
        self.a.leu("x-2", AGENDA)
        self.assertEqual(self.a.publico("x-1", "2026-12-01T08:00:00"), {"desde": "2026-12-25", "apps": [
            {"nome": "GerencIA", "itens": [["Contas a pagar", 2], ["Saldo", 1]]}, {"nome": "CronologIA", "itens": [["Agenda", 1]]}]})
        self.assertEqual(self.a.publico("x-9")["apps"], [])

    def test_sao_7_dias_com_o_de_hoje(self):
        self.a.leu("x-1", CONTAS)
        self.dias(6)
        self.a.leu("x-1", AGENDA)
        self.assertEqual([a["nome"] for a in self.a.publico("x-1", "2026-12-01")["apps"]], ["CronologIA", "GerencIA"])
        self.assertEqual(self.a.publico("x-1", "2026-12-01")["desde"], "", "já faz 7 dias que conta")
        self.assertEqual(self.a.publico("x-1", "2026-12-30T09:00:00")["desde"], "2026-12-30", "a conexão é mais nova que isso")
        self.dias(1)
        self.assertEqual([a["nome"] for a in self.a.publico("x-1", "2026-12-01")["apps"]], ["CronologIA"])
        self.a.guardar()
        with open(self.arq, encoding="utf-8") as f:
            d = json.load(f)
        self.assertEqual((list(d["nomes"]), list(d["ias"]["x-1"]["dias"])), (["cronologia_agenda"], ["2026-12-31"]), "o que passou sai do arquivo")

    def test_guarda_e_le_de_novo(self):
        self.a.guardar()
        self.assertFalse(os.path.exists(self.arq), "nada mudou, nada gravado")
        self.a.leu("x-1", CONTAS)
        self.a.leu("x-2", CONTAS)
        self.assertTrue(self.a.estranho("x-1", X._ip(FORA)))
        self.a.avisados("x-1", ["notify.a"])
        self.a.guardar({"x-1"})
        b = self.novo()
        self.assertEqual((b.publico("x-1")["apps"], b.publico("x-2")["apps"]), ([{"nome": "GerencIA", "itens": [["Contas a pagar", 1]]}], []), "a conexão que não existe mais sai")
        self.assertFalse(b.estranho("x-1", X._ip(FORA)), "o app reiniciou, e o aviso já foi")
        self.assertEqual(b.tirar("x-1"), ["notify.a"])
        self.assertEqual((b.tirar("x-1"), b.publico("x-1")["apps"]), ([], []))
        b.guardar()
        b.leu("x-1", CONTAS)
        b.esquecer()
        self.assertEqual(self.novo().publico("x-1")["apps"], [])

    def test_o_arquivo_estragado(self):
        for d in ([], {"comecou": 3, "nomes": [], "ias": {"x-1": 4}}, {"comecou": "ontem", "nomes": {"a": ["só um"], "b": ["GerencIA", "Saldo"]},
                  "ias": {"x-1": {"dias": {"lixo": {"b": 1}, "2026-12-25": {"a": 2, "b": 3, "c": True, "d": "x"}}, "avisos": 5, "celulares": "x"}}}):
            with open(self.arq, "w", encoding="utf-8") as f:
                json.dump(d, f)
            a = self.novo()
            self.assertEqual(a.publico("x-1"), {"desde": "2026-12-25", "apps": [{"nome": "GerencIA", "itens": [["Saldo", 3]]}] if isinstance(d, dict) and d["nomes"] else []})
            self.assertEqual(a.tirar("x-1"), [])

    def test_o_disco_cheio(self):
        self.a.leu("x-1", CONTAS)
        with mock.patch.object(X.notebook, "gravar_so_dono", side_effect=OSError("cheio")):
            self.a.guardar()
        self.assertIn("cheio", self.registro[0])
        self.a.guardar()
        self.assertTrue(os.path.exists(self.arq), "tenta de novo no minuto seguinte")

    def test_um_aviso_por_lugar(self):
        e = lambda ip, con="x-1": self.a.estranho(con, X._ip(ip))  # noqa: E731
        self.assertFalse(self.a.estranho("x-1", None), "sem saber de onde, calado")
        self.assertFalse(e(CLAUDE))
        self.assertTrue(e(FORA))
        self.assertFalse(e("203.0.113.200"), "a mesma rede")
        self.assertFalse(e(FORA_2), "outro lugar, mas nem uma hora depois")
        self.assertTrue(e(FORA, "x-2"), "outra conexão")
        self.hora += X.PAUSA
        self.assertTrue(e(FORA_2))
        self.hora += X.PAUSA
        self.assertFalse(e(FORA))
        self.hora += X.REPETE
        self.assertTrue(e(FORA), "7 dias depois, de novo")

    def test_o_que_nao_chegou_volta_em_10_minutos(self):
        ip = X._ip(FORA)
        self.assertTrue(self.a.estranho("x-1", ip))
        self.a.nao_foi("x-1", ip)
        self.assertFalse(self.a.estranho("x-1", ip))
        self.hora += 601
        self.assertTrue(self.a.estranho("x-1", ip))


class OGancho(unittest.TestCase):
    """O que o mcp.py conta como leitura."""

    def test_so_o_que_leu_de_verdade(self):
        lidas = []
        f = lambda nome, **k: {"id": f"gerencia_{nome}", "nome": nome, "titulo": nome, "descricao": "", "entrada": {"type": "object", "properties": {}}, "grava": False, "apaga": False,  # noqa: E731
                               "app": {"app": "gerencia", "nome": "GerencIA"}, **k}
        todas = {x["id"]: x for x in (f("resumo"), f("lancar", grava=True), f("tocar", age=True), f(F.PERGUNTAR, age=True), f("falha"))}

        class Ferr:
            achar = staticmethod(todas.get)
            usar = staticmethod(lambda f, *a: ("texto secreto", f["nome"] == "falha"))
        s = M.Servidor(Ferr, "1", "Base.", ao_ler=lambda quem, f: lidas.append((quem["id"], f["nome"])))
        for so_ver in (False, True):
            for nome in todas:
                s.tratar({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": nome, "arguments": {}}}, {"id": "x-1", "so_ver": so_ver})
        self.assertEqual(lidas, [("x-1", "resumo"), ("x-1", F.PERGUNTAR), ("x-1", "resumo")])


class PeloConector(PelaPorta):
    """O caminho inteiro: o Claude conectado, o /mcp, a tela e o aviso no celular de quem administra (Ana)."""

    def setUp(self):
        super().setUp()
        S.ACESSOS.esquecer()
        self.addCleanup(S.ACESSOS.esquecer)
        botoes = B.Botoes(os.path.join(pasta_temp(self), "botoes.json"), ouvir=self.ouvir, dormir=lambda s: time.sleep(0.02))
        botoes.fazer = S.BOTOES.fazer
        self.addCleanup(botoes.esquecer)
        self.mandados, self.sino, self.gente, self.de = [], [], [ANA], FORA
        manda = lambda cel, corpo, oque: (self.mandados.append((cel, corpo)), True)[1]  # noqa: E731
        for alvo, nome, valor in ((S, "quem_administra", lambda forcar=True: self.gente), (S, "mandar_aprovar", manda), (S, "atalho", lambda: "/app/x"),
                                  (S, "BOTOES", botoes),
                                  (S.Webhook, "quem", lambda s: self.de)):
            p = mock.patch.object(alvo, nome, valor)
            p.start()
            self.addCleanup(p.stop)
        self.tok = self.conectar()
        self.con = S.AUT.conexoes()[0]["id"]

    @staticmethod
    def ouvir(pronto, chegou, segue):
        pronto()
        while segue():
            time.sleep(0.02)

    def ler(self, tok=None):
        st, r = self.mcp(tok or self.tok, "tools/call", {"name": "gerencia_resumo", "arguments": {}})
        self.assertEqual((st, r["result"]["isError"]), (200, False), "nunca bloqueia")

    def esperar(self, n, oque=None):
        oque = self.mandados if oque is None else oque
        for _ in range(150):
            if len(oque) >= n:
                break
            time.sleep(0.02)
        time.sleep(0.05)
        self.assertEqual(len(oque), n, oque)

    def test_o_que_leu_aparece_na_tela(self):
        self.ler()
        self.ler()
        self.mcp(self.tok, "tools/call", {"name": "gerencia_lancar", "arguments": {"descricao": "Feira", "valor": 12}})
        c = S.estado()["mcp"]["conexoes"][0]
        self.assertEqual(c["leu"]["apps"], [{"nome": "GerencIA", "itens": [["Resumo", 2]]}], "a mudança fica nas Últimas mudanças")
        self.assertIs(c["claude"], True)
        S.ACESSOS.guardar({self.con})
        with open(S.ACESSOS.arq, encoding="utf-8") as f:
            self.assertEqual(set(json.load(f)["ias"][self.con]), {"dias", "avisos", "celulares"}, "nem o conteúdo nem o pedido")
        self.assertEqual(self.mandados, [], "de início, desligado")

    def test_a_chave_e_de_quem_administra(self):
        self.assertIs(S.estado()["mcp"]["avisa"], False)
        self.assertEqual(self.post("/api/mcp/avisar", {"on": True}, "u-beto"), (403, {"erro": "Só quem administra muda o aviso de acesso estranho."}))
        self.post("/api/config", {"acesso_aviso": True}, "u-beto")
        self.assertIs(S.ler_config()["acesso_aviso"], False, "nem pelo outro caminho")
        self.assertEqual(self.post("/api/mcp/avisar", {"on": "sim"}), (400, {"erro": "Ligado ou desligado."}))
        st, e = self.post("/api/mcp/avisar", {"on": True})
        self.assertEqual((st, e["mcp"]["avisa"]), (200, True))
        self.assertIs(json.loads(S.texto_opcoes())["aviso_acesso_estranho"], True, "a IA vê")
        with self.assertRaises(ValueError):
            S.mudar_opcoes({"aviso_acesso_estranho": False})  # e não muda: quem copiou o acesso desligaria o aviso dele
        self.assertEqual(S.quem_recebe_urgente(), {"urgente": ["Ana"]})
        S.salvar_config({"acesso_aviso": False})
        self.assertEqual(S.quem_recebe_urgente(), {})

    def test_o_aviso_com_o_desconectar(self):
        S.salvar_config({"acesso_aviso": True})
        self.de = CLAUDE
        self.ler()
        self.de = CASA
        self.ler()
        self.assertEqual(self.mandados, [])
        self.de = FORA
        self.ler()
        self.ler()
        self.esperar(1)
        cel, corpo = self.mandados[0]
        self.assertEqual((cel, corpo["title"], corpo["data"]["clickAction"], [a["title"] for a in corpo["data"]["actions"]]),
                         ("notify.mobile_app_ana", "CorrerIA · 🔐 Acesso estranho", "/app/x/mcp", ["Desconectar"]))
        self.assertEqual(corpo["message"], f"A conexão do Claude de Ana foi usada de um endereço que não é do Claude: {FORA}. Na dúvida, desconecte: para voltar, é só conectar de novo.")
        toque = lambda login: S.BOTOES.responder({"data": {"action": corpo["data"]["actions"][0]["action"]}, "context": {"user_id": login}})  # noqa: E731
        toque("u-beto")
        self.assertEqual(len(S.AUT.conexoes()), 1, "o toque de outro login não vale")
        toque("u-ana")
        self.esperar(2)
        self.assertEqual((S.AUT.conexoes(), self.mandados[1][1]["title"], self.mandados[1][1]["message"], self.mandados[1][1]["data"]["tag"]),
                         ([], "CorrerIA · 🔐 Claude desconectado", "Ana desconectou. Para voltar, conecte de novo.", corpo["data"]["tag"]))
        self.assertEqual(self.mcp(self.tok, "tools/list")[0], 401)

    def test_desconectado_na_tela_o_aviso_sai_do_celular(self):
        S.salvar_config({"acesso_aviso": True})
        self.ler()
        self.esperar(1)
        self.assertEqual(self.post("/api/mcp/desconectar", {"id": self.con})[0], 200)
        self.assertEqual((self.mandados[1][1]["message"], S.BOTOES.dados()), ("clear_notification", {}))
        self.tok = self.conectar()
        self.ler()
        self.esperar(3)
        self.assertEqual(self.post("/api/mcp/desconectar-todas", {})[0], 200)
        self.assertEqual((self.mandados[3][1]["message"], S.AUT.conexoes()), ("clear_notification", []))

    def test_ja_desconectada(self):
        S.ACESSOS.avisados(self.con, ["notify.mobile_app_ana"])
        S.AUT.desconectar(self.con)
        S.responder_acesso(self.con, "desconectar", {"id": "person.ana", "nome": "Ana"})
        self.assertEqual(self.mandados[0][1]["title"], "CorrerIA · 🔐 Já não estava conectado")
        S.ACESSOS.avisados(self.con, ["notify.mobile_app_ana"])
        with mock.patch.object(S.AUT, "desconectar", side_effect=S.copias.ErroDados("O disco está cheio.")):
            S.responder_acesso(self.con, "desconectar", {"id": "person.ana", "nome": "Ana"})
        self.assertEqual((self.mandados[1][1]["title"], self.mandados[1][1]["message"]), ("CorrerIA · 🔐 Não desconectei", "O disco está cheio."))

    def test_sem_celular_vai_ao_sino(self):
        S.salvar_config({"acesso_aviso": True})
        self.gente = []
        with mock.patch.object(S, "ha_post", lambda rota, corpo, *a: self.sino.append((rota, corpo["message"]))):
            self.ler()
            self.esperar(1, self.sino)
        self.assertEqual(self.sino[0][0], "/services/persistent_notification/create")
        self.assertTrue(self.sino[0][1].endswith("Abra o CorrerIA, em Configurações › MCP."))
        con = S.AUT.conexao(self.tok["access_token"])
        with mock.patch.object(S, "ha_post", side_effect=OSError("fora do ar")), mock.patch.object(S, "quem_administra", side_effect=OSError("fora do ar")):
            with self.assertRaises(OSError):
                S.avisar_acesso(con, X._ip(FORA_2))
        self.assertIn("tentou", S.ACESSOS.dados()["ias"][self.con]["avisos"], "daqui a pouco, tenta de novo")

    def test_so_a_do_claude_de_fora(self):
        """O Claude Code volta para o próprio computador, e o ChatGPT não é o Claude: nenhum dos dois avisa."""
        S.salvar_config({"acesso_aviso": True})
        for uris, sim in ((["https://claude.ai/api/mcp/auth_callback"], True), (["https://claude.com/api/mcp/auth_callback"], True), (["http://localhost/callback"], False), (["https://chatgpt.com/volta"], False),
                          (["https://claude.ai.exemplo.com/volta"], False), (["https://claude.ai/volta", "http://localhost/callback"], False)):
            cli = S.AUT.registrar({"client_name": "Claude", "redirect_uris": uris, "token_endpoint_auth_method": "none"})
            self.assertIs(S.AUT.do_claude({"cliente": cli["client_id"]}), sim, uris)
        self.assertIs(S.AUT.do_claude({"cliente": "sumiu"}), False)
        cli = S.AUT.registrar({"client_name": "Claude", "redirect_uris": ["https://claude.app/volta"], "token_endpoint_auth_method": "none"})
        self.assertIs(S.AUT.do_claude({"cliente": cli["client_id"]}), False)
        with mock.patch.object(S.tables, "claude_hosts", lambda: ["claude.app"]):
            self.assertIs(S.AUT.do_claude({"cliente": cli["client_id"]}), True, "o site novo chega pela tabela")

    def test_pelo_tunel(self):
        S.salvar_config({"acesso_aviso": True})
        par = [HA]
        with mock.patch.object(S.Webhook, "quem", lambda s: par[0]):
            srv = S.ServidorWebhook(("127.0.0.1", 0), S.WebhookTunel)
            TS.threading.Thread(target=srv.serve_forever, daemon=True).start()
            self.addCleanup(srv.server_close)
            self.addCleanup(srv.shutdown)

            def pedir(cab):
                corpo = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}).encode()
                req = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}/mcp", corpo, {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                                             "Authorization": "Bearer " + self.tok["access_token"], "CF-Connecting-IP": cab})
                with urllib.request.urlopen(req, timeout=10) as r:
                    self.assertEqual(r.status, 200)
            pedir(CLAUDE)
            par[0] = CASA
            pedir(FORA)
            time.sleep(0.2)
            self.assertEqual(self.mandados, [], "na rede de casa qualquer um escreve o cabeçalho")
            par[0] = HA
            pedir(FORA)
            self.esperar(1)


for _n in [n for n in dir(PelaPorta) if n.startswith("test_") and n not in vars(PeloConector)]:  # só o preparo dela; os testes rodam lá
    setattr(PeloConector, _n, None)
del PelaPorta

if __name__ == "__main__":
    unittest.main()
