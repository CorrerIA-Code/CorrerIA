"""Programar (coding_queue.py), do código baixado ao Sim, com o ajudante de verdade e os programas de mentira."""
import json
import shutil
import tempfile
import threading
import time
import unittest
import urllib.error
import unittest.mock as mock

from tests.test_helper import Oficina
from tests.test_board import Base, S, pedir_url
from tests.test_screen_read_only_connections import Tela166
from tests.test_screen_last_backup import CasaEmDia
from integrations import coding_helper as A
from services import coding_queue as P

ANA = {"nome": "Ana", "login": "u-ana"}
PRONTO = {"tem": True, "versao": "1", "logado": True}


class AFila(unittest.TestCase):
    """O coding_queue.py sozinho: o ajudante aqui é só quem assina."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.op, self.avisos, self.hora = {"ia": "auto", "fora": []}, [], [1_800_000_000.0]
        self.p = self.novo()
        self.m = self.p.entrar(json.dumps({"codigo": self.codigo(), "nome": "PC do escritório"}).encode())
        self.n = 0

    def novo(self):
        return P.Programar(self.tmp, lambda: self.op, lambda *a: None, lambda p, t, x: self.avisos.append((t, x)), lambda: self.hora[0])

    def codigo(self):
        t = self.p.baixar("http://192.168.0.10:8443/")
        self.assertIn('\nENDERECO = "http://192.168.0.10:8443"', t)
        return t.split('\nCODIGO = "', 1)[1].split('"', 1)[0]

    def vez(self, eventos=(), tenho=(), espera=0, p=None, **k):
        self.n += 1
        n, chave = int(self.hora[0] * 1000) + self.n, bytes.fromhex(self.m["chave"])
        corpo = json.dumps(dict({"v": A.VERSAO, "espera": espera, "tenho": list(tenho), "eventos": list(eventos), "projetos": [{"id": "b" * 12, "nome": "Loja"}, {"id": "c" * 12, "nome": "Loja nova"}],
                                 "programas": {"claude": dict(PRONTO, limites={"5h": {"resta": 40, "volta": 1}, "semana": {"resta": 20}}), "agy": dict(PRONTO, limites={"5h": {"resta": 90}, "semana": {"resta": 62}}), "codex": {"tem": False}}}, **k)).encode()
        st, r, ass = (p or self.p).vez(f"{self.m['id']}.{n}.{A.assinar(chave, 'pedido', 'vez', n, corpo)}", corpo)
        if st == 200:
            self.assertEqual(ass, A.assinar(chave, "resposta", "vez", n, r))
        return json.loads(r) if st == 200 else st

    def ev(self, pid, n, t, **d):
        return dict(d, id=pid, n=n, t=t)

    def fim(self, pid, n, **d):
        return self.ev(pid, n, "fim", **dict({"texto": "Pronto.", "erro": "", "parou": False, "mudou": [{"nome": "a.js", "mais": 1, "menos": 0}], "dif": "+a", "enviar": []}, **d))

    def erro(self, f, *a):
        with self.assertRaises(P.ErroProgramar) as e:
            f(*a)
        return str(e.exception)

    def ped(self, i=0):
        return self.p.tela()["pedidos"][i]

    def test_o_codigo_vale_uma_vez(self):
        self.assertEqual(self.erro(self.p.baixar, "192.168.0.1"), "O endereço começa com http:// ou https://, sem nada depois da porta.")
        self.erro(self.p.baixar, 'http://a"b')
        c = self.codigo()
        self.hora[0] += P.VALE_CODIGO
        manda = lambda c: self.p.entrar(json.dumps({"codigo": c}).encode())
        self.assertIsNone(manda(c), "passou de 15 minutos")
        self.assertEqual((self.p.entrar(b"x"), manda("nada")), (None, None))
        for _ in range(25):
            manda("chute")
        c = self.codigo()
        self.assertTrue(manda(c), "os códigos errados de um estranho não deixam a pessoa para fora")
        self.assertIsNone(manda(c))
        self.assertEqual(len(self.p.maquinas), 2)
        self.p.entrar(json.dumps({"codigo": self.codigo(), "nome": "PC do escritório"}).encode())
        self.assertEqual(len(self.p.maquinas), 2, "o mesmo computador, de novo")
        for i in range(3):
            self.p.entrar(json.dumps({"codigo": self.codigo(), "nome": f"PC {i}"}).encode())
        self.assertIn("Já são 5", self.erro(self.p.baixar, "http://a.b"))

    def test_so_quem_assina(self):
        self.assertEqual((self.p.vez("", b"{}")[0], self.p.vez(None, b"{}")[0], self.p.vez(f"{self.m['id']}.{int(self.hora[0] * 1000)}.{'0' * 64}", b"{}")[0]), (401, 401, 401))
        self.assertEqual(self.vez(), {})
        self.n -= 1
        self.assertEqual(self.vez(), 409, "o mesmo pedido de novo")
        self.hora[0] += 0
        chave, n = bytes.fromhex(self.m["chave"]), 1_700_000_000_000
        st, r, _ = self.p.vez(f"{self.m['id']}.{n}.{A.assinar(chave, 'pedido', 'vez', n, b'{}')}", b"{}")
        self.assertEqual((st, json.loads(r)["agora"] >= self.hora[0] * 1000), (409, True))
        self.n += 5
        self.assertEqual(self.vez(eventos=[{"id": 1}], projetos=[{}]), 400)

    def test_do_pedido_ao_envio(self):
        self.assertEqual(self.erro(self.p.pedir, "x", "b" * 12, "auto", ANA), P.SEM_PC)
        self.vez()
        self.assertEqual([self.erro(self.p.pedir, *a, ANA) for a in ((" ", "b" * 12, "auto"), ("x", "z", "auto"), ("x", "b" * 12, "codex"), ("x" * 9000, "b" * 12, "auto"))],
                         ["Escreva o que fazer.", "Escolha um projeto.", "O Codex não está instalado nesse computador.", "O pedido passou de 8000 letras."])
        pid = self.p.pedir("Corrige o total", "b" * 12, "auto", ANA)
        self.assertEqual((self.ped()["programa"], self.ped()["estado"], self.p.resumo()), ("agy", "fila", {"tem": True, "ligado": True, "andando": 1}))
        self.assertIn("Já tem um pedido", self.erro(self.p.pedir, "x", "b" * 12, "auto", ANA))
        f = {"id": pid, "programa": "agy", "projeto": "b" * 12, "texto": "Corrige o total", "conversa": pid, "continua": False, "enviar": False}
        self.assertEqual((self.vez(), self.vez()), ({"fazer": [f]}, {"fazer": [f]}), "até o ajudante dizer que pegou")
        self.assertEqual(self.vez([self.ev(pid, 1, "passo", texto="Leu a.js"), self.ev(pid, 2, "fala", texto="Achei.")], [pid]), {})
        self.assertEqual((self.ped()["estado"], [x["texto"] for x in self.ped()["passos"]]), ("fazendo", ["Leu a.js", "Achei."]))
        self.vez([self.ev(pid, 2, "fala", texto="Achei.")], [pid])
        self.assertEqual(len(self.ped()["passos"]), 2, "o que chegou duas vezes conta uma")
        self.vez([self.ev(pid, 3, "pede", k="k1", motivo="apagar", comando="rm x")], [pid])
        self.assertEqual((self.ped()["estado"], self.ped()["pede"]["comando"]), ("pede", "rm x"))
        self.assertEqual(self.erro(self.p.responder, pid, True, ANA, "outra"), "Essa pergunta já foi respondida.")
        self.p.responder(pid, True, ANA, "k1")
        self.erro(self.p.responder, pid, False, ANA, "k1")
        self.assertEqual((self.vez((), [pid]), self.vez((), [pid])), ({"dizer": [{"id": pid, "k": "k1", "sim": True}]}, {}))
        self.hora[0] += 6
        self.assertEqual(self.vez((), [pid]), {"dizer": [{"id": pid, "k": "k1", "sim": True}]}, "vai de novo até o ajudante confirmar")
        self.vez([self.ev(pid, 4, "respondida", k="k1", sim=True)], [pid])
        self.assertEqual(self.ped()["estado"], "fazendo")
        self.vez([self.fim(pid, 5, enviar=[{"repo": "Loja", "n": 2}])], [pid])
        self.assertEqual((self.ped()["estado"], self.ped()["enviar"], self.ped()["tem_dif"], self.p.diferenca(pid)), ("pronto", [{"repo": "Loja", "n": 2}], True, "+a"))
        self.espera(lambda: len(self.avisos) == 2)
        self.assertEqual({t for t, _ in self.avisos}, {"Loja: posso apagar?", "Loja: pronto, posso enviar para o GitHub?"})
        novo = self.p.responder(pid, True, ANA)
        self.assertEqual((self.vez()["fazer"][0]["enviar"], self.vez()["fazer"][0]["conversa"], self.vez()["fazer"][0]["continua"], self.ped(1)["enviar"]), (True, pid, True, []))
        self.vez([self.fim(novo, 6, dif="", mudou=[])], [novo])
        self.assertEqual((self.p.diferenca(novo), self.novo().tela()["pedidos"][0]["texto"]), ("", "Pronto."), "guardado para depois de reiniciar")
        self.p.apagar(novo)
        self.assertEqual(self.erro(self.p.apagar, novo), P.SUMIU)

    def espera(self, f):
        fim = time.monotonic() + 10
        while not f():
            self.assertLess(time.monotonic(), fim)
            time.sleep(0.01)

    def test_nao_parar_e_sumir(self):
        self.vez()
        a = self.p.pedir("x", "b" * 12, "claude", ANA)
        self.vez([self.fim(a, 1, enviar=[{"repo": "Loja", "n": 1}])], [a])
        self.p.responder(a, False, ANA)
        self.assertEqual((self.ped()["enviar"], self.erro(self.p.responder, a, True, ANA)), ([], "Essa pergunta já foi respondida."))
        b = self.p.continuar(a, "e agora", ANA)
        self.erro(self.p.continuar, a, " ", ANA)
        self.assertIn("Pare o pedido", self.erro(self.p.apagar, b))
        self.p.parar(b)
        self.assertEqual(self.ped()["estado"], "parado", "na fila, para na hora")
        self.p.parar(b)
        c = self.p.pedir("x", "b" * 12, "claude", ANA)
        self.vez((), [c])
        self.p.parar(c)
        self.assertEqual((self.ped()["parando"], self.vez((), [c]), self.vez((), [c])), (True, {"parar": [c]}, {}))
        self.vez([self.fim(c, 2, parou=True, texto="")], [c])
        self.assertEqual(self.ped()["estado"], "parado")
        d = self.p.pedir("x", "b" * 12, "claude", ANA)
        self.vez((), [d])
        self.vez()
        self.assertEqual((self.ped()["estado"], self.ped()["erro"]), ("erro", P.FECHOU))
        self.p.pedir("x", "c" * 12, "claude", ANA)
        self.hora[0] += P.SEM_SINAL
        self.assertEqual(self.erro(self.p.continuar, d, "x", ANA), P.SEM_PC)
        self.p.tirar(self.m["id"])
        self.assertEqual((self.ped()["erro"], self.p.tem()), ("O computador saiu do CorrerIA.", False))
        self.erro(self.p.tirar, self.m["id"])
        self.assertEqual(self.vez(), 401)

    def test_os_liberados_e_a_ia_de_inicio(self):
        self.vez()
        self.assertEqual((self.p.por_nome("loja"), self.p.por_nome("nova")), ("b" * 12, "c" * 12))
        self.assertIn("Os liberados: Loja, Loja nova", self.erro(self.p.por_nome, "padaria"))
        self.assertIn("Mais de um", self.erro(self.p.por_nome, "loj"))
        self.op["ia"] = "claude"
        self.assertEqual(self.p.escolher(self.m["id"]), "claude")
        self.p.parar(self.p.pedir("x", "c" * 12, "limite", ANA))
        self.assertEqual((self.ped()["programa"], self.p.pedidos.clear()), ("agy", None))
        self.op["ia"] = "codex"
        self.assertEqual(self.p.escolher(self.m["id"]), "agy", "a escolhida não está pronta")
        a = self.p.pedir("x", "b" * 12, "auto", ANA)
        self.vez([self.fim(a, 1, erro="Sem conta", texto="")], [a])
        t = self.p.para_ia()
        for x in ("PC do escritório: ligado", "- Claude Code: 5 horas: resta 40%, semana: resta 20%", "- Codex: não instalado", "liberados: Loja, Loja nova", "não deu: «x». Sem conta"):
            self.assertIn(x, t)
        self.op["fora"] = ["b" * 12, "c" * 12]
        self.assertEqual(self.erro(self.p.continuar, a, "x", ANA), "Esse projeto não está mais liberado.")
        self.assertIn("Nenhum projeto liberado", self.erro(self.p.pedir, "x", "b" * 12, "auto", ANA))
        self.assertEqual(self.erro(self.p.por_nome, "loja"), P.SEM_PC)
        self.op["fora"] = []
        self.p.ler_limites()
        self.assertEqual((self.vez(), self.vez()), ({"limites": True}, {}))
        self.vez(programas={"claude": dict(PRONTO, limites={}, unread=True), "agy": dict(PRONTO, limites={})})
        self.assertIn("Claude Code: não consegui ler o limite\n- Antigravity: limite desconhecido", self.p.para_ia())
        self.vez(programas={"claude": dict(PRONTO, logado=False)})
        self.assertIn("claude auth login", self.erro(self.p.pedir, "x", "b" * 12, "claude", ANA))
        self.assertIn("Nenhum programa pronto", self.erro(self.p.pedir, "x", "b" * 12, "auto", ANA))

    def test_a_espera_acorda_e_a_guarda(self):
        self.vez()
        veio = []
        t = threading.Thread(target=lambda: veio.append(self.vez(espera=20)))
        t.start()
        time.sleep(0.1)
        self.p.pedir("x", "b" * 12, "auto", ANA)
        t.join(5)
        self.assertEqual(len(veio[0]["fazer"]), 1)
        self.p.parar(self.ped()["id"])
        with mock.patch.object(P, "GUARDA", 3):
            for i in range(5):
                self.p.parar(self.p.pedir(f"x{i}", "b" * 12, "auto", ANA))
        self.assertEqual([p["pedido"] for p in self.p.tela()["pedidos"]], ["x4", "x3", "x2"])
        with mock.patch.object(A, "gravar", side_effect=OSError):
            self.p.parar(self.p.pedir("y", "b" * 12, "auto", ANA))


class ComOAjudante(Oficina):
    """O pedido inteiro pela porta de fora do CorrerIA, com o Sim no fim."""

    def test_de_ponta_a_ponta(self):
        prog = P.Programar(self.tmp, lambda: {"ia": "auto", "fora": []}, lambda *a: None)
        self.troca(S, "PROG", prog)
        self.troca(A, "PARADO", 1)
        self.troca(A, "TRABALHANDO", 1)
        hook = S.ThreadingHTTPServer(("127.0.0.1", 0), S.Webhook)
        threading.Thread(target=hook.serve_forever, daemon=True).start()
        self.addCleanup(hook.server_close)
        self.addCleanup(hook.shutdown)
        base = f"http://127.0.0.1:{hook.server_address[1]}"
        codigo = prog.baixar(base).split('\nCODIGO = "', 1)[1].split('"', 1)[0]
        conf = dict(A.ligar(base, codigo), pastas=[self.raiz])
        with self.assertRaises(urllib.error.HTTPError) as e:
            A.ligar(base, codigo)
        self.assertEqual(e.exception.code, 403)
        e.exception.close()
        self.troca(A, "achar", lambda p: "faz: " + p)
        aj = A.Ajudante(conf, exe=lambda p: "faz: " + p)
        aj.acerto = -3600_000  # o relógio do computador está uma hora atrasado
        t = threading.Thread(target=aj.laco, args=(lambda s: time.sleep(0.05),), daemon=True)
        t.start()
        self.addCleanup(t.join, 10)
        self.addCleanup(setattr, aj, "fim", True)
        self.espera(lambda: (prog.tela()["maquinas"][0]["programas"].get("codex") or {}).get("limites"))
        self.assertLess(abs(aj.acerto), 60_000)
        loja = prog.por_nome("Loja")
        pid = prog.pedir("Corrige o total", loja, "claude", ANA)
        ped = lambda: prog.tela()["pedidos"][0]
        self.espera(lambda: ped()["estado"] == "pronto")
        self.assertEqual((ped()["texto"], ped()["enviar"]), ("Pronto, os testes passaram.", [{"repo": "Loja", "n": 1}]))
        self.assertIn("+total = soma", prog.diferenca(pid))
        prog.continuar(pid, "Envia", ANA)
        self.espera(lambda: ped()["estado"] == "pede")
        prog.responder(ped()["id"], False, ANA, ped()["pede"]["k"])
        self.espera(lambda: ped()["estado"] == "pronto")
        self.assertEqual(ped()["texto"], "Retomei s-1 deny")
        prog.pedir("demora", loja, "claude", ANA)
        self.espera(lambda: ped()["passos"])
        prog.parar(ped()["id"])
        self.espera(lambda: ped()["estado"] == "parado")
        self.assertEqual([pedir_url(base + r, "POST", {"a": 1})[0] for r in ("/ajudante/vez", "/ajudante/entrar", "/ajudante/outra")], [401, 403, 404])
        with mock.patch.object(P, "MAX_CORPO", 3):
            self.assertEqual(pedir_url(base + "/ajudante/vez", "POST", {"a": 1})[0], 413)

    def espera(self, f, seg=40):
        fim = time.monotonic() + seg
        while not f():
            self.assertLess(time.monotonic(), fim, json.dumps(S.PROG.tela(), ensure_ascii=False)[:1500])
            time.sleep(0.05)


def casa(t, relogio=time.time):
    """O PROG numa pasta de mentira, com um computador ligado e dois projetos."""
    tmp = tempfile.mkdtemp()
    t.addCleanup(shutil.rmtree, tmp, True)
    p = P.Programar(tmp, S.PROG.opcoes, lambda *a: None, relogio=relogio)
    for alvo, nome, v in ((S, "PROG", p), (S.admin_only, "administra", mock.Mock(return_value=True))):
        m = mock.patch.object(alvo, nome, v)
        m.start()
        t.addCleanup(m.stop)
    return p


def ligar_pc(p, **programas):
    m = p.entrar(json.dumps({"codigo": p.baixar("http://a.b").split('\nCODIGO = "', 1)[1].split('"', 1)[0], "nome": "PC do escritório"}).encode())["id"]
    p.vivo[m] = {"n": 0, "visto": time.time() + 9e5, "velho": False, "foi": {}, "programas": programas, "projetos": [{"id": "b" * 12, "nome": "Loja"}, {"id": "c" * 12, "nome": "Site da padaria"}]}
    return m


class NoServidor(Base):
    def post(self, rota, corpo):
        st, r = pedir_url(self.url + "/api/programar/" + rota, "POST", corpo, self.CAB)
        return st, json.loads(r)

    def test_as_rotas(self):
        p = casa(self)
        st, r = self.post("baixar", {"endereco": "http://192.168.0.10:8443"})
        self.assertEqual((st, 'ENDERECO = "http://192.168.0.10:8443"' in r["arquivo"]), (200, True))
        self.assertEqual(self.post("baixar", {"endereco": "x"})[0], 400)
        m = ligar_pc(p, claude=dict(PRONTO, limites={}))
        st, r = self.post("pedir", {"texto": "Corrige", "projeto": "b" * 12, "programa": "auto"})
        self.assertEqual((st, r["pedidos"][0]["estado"], r["porta"]), (200, "fila", S.PORTA_WEBHOOK))
        pid = r["pedidos"][0]["id"]
        self.assertNotIn("chave", json.dumps(r))
        self.assertEqual(self.post("diferenca", {"id": pid})[1], {"texto": ""})
        self.assertEqual(self.post("responder", {"id": pid, "sim": True})[0], 400)
        self.assertEqual(self.post("parar", {"id": pid})[1]["pedidos"][0]["estado"], "parado")
        self.assertEqual(self.post("continuar", {"id": pid, "texto": "mais"})[1]["pedidos"][0]["estado"], "fila")
        self.assertEqual(self.post("limites", {})[0], 200)
        st, r = self.post("opcoes", {"ia": "claude", "fora": ["c" * 12]})
        self.assertEqual((st, r["ia"], r["fora"]), (200, "claude", ["c" * 12]))
        self.assertEqual([self.post("opcoes", c)[0] for c in ({"ia": "x"}, {"fora": "x"}, {"fora": ["x"]})], [400] * 3)
        self.assertEqual(self.post("outra", {})[0], 404)
        self.assertEqual(json.loads(pedir_url(self.url + "/api/estado", cab=self.CAB)[1])["prog"], {"tem": True, "ligado": True, "andando": 1})
        self.assertEqual(self.post("tirar", {"id": m})[1]["maquinas"], [])
        self.assertEqual(self.post("apagar", {"id": pid})[0], 200)
        self.assertEqual(json.loads(pedir_url(self.url + "/api/programar", cab=self.CAB)[1])["maquinas"], [])
        with mock.patch.object(S.admin_only, "administra", return_value=False):
            self.assertEqual([pedir_url(self.url + "/api/programar", cab=self.CAB)[0]] + [self.post(r, {})[0] for r in ("pedir", "baixar", "responder", "diferenca")], [403] * 5)

    def test_o_aviso_no_celular(self):
        with mock.patch.object(S, "_meu_celular", return_value={"celulares": ["c1"]}) as eu, mock.patch.object(S, "mandar_aviso") as m:
            S.avisar_programar({"id": "p1", "pessoa": ANA}, "Loja: pronto", "Texto")
            self.assertEqual((eu.call_args[0], m.call_args[0][:3], m.call_args[1]["abrir"]), (("u-ana",), (["c1"], "Loja: pronto", "Texto"), "/programar"))
            eu.side_effect = ValueError
            S.avisar_programar({"id": "p1", "pessoa": None}, "x", "y")
            self.assertEqual(m.call_count, 1)

    def test_pela_conversa(self):
        p = casa(self)
        for alvo, nome, v in ((S.APPS, "lista", lambda: [{"app": "economia", "nome": "EconomIA", "ferramentas": True, "assunto": "", "rota": ""}]), (S.FERR, "_lidas", lambda: []), (S, "pedido_de_admin", mock.Mock(return_value=True))):
            m = mock.patch.object(alvo, nome, v)
            m.start()
            self.addCleanup(m.stop)
        f = lambda n: S.FERR.achar("correria_" + n)
        self.assertIsNone(f("programar"), "sem computador, não aparece")
        ligar_pc(p, claude=dict(PRONTO, limites={}))
        self.assertTrue(f("programar")["grava"])
        self.assertEqual(S.FERR.usar(f("programar"), {"pedido": "Corrige o total", "projeto": "loja"}, {"nome": "Ana"}, "CorrerIA")[0], "Pedido enviado: Claude Code, projeto Loja.")
        self.assertIn("na fila", S.FERR.usar(f("andamento_da_programacao"), {}, {"nome": "Ana"}, "CorrerIA")[0])
        self.assertTrue(S.FERR.usar(f("programar"), {"pedido": "x", "projeto": "loja"}, {"nome": "Ana"}, "CorrerIA")[1], "já tem um andando")
        S.pedido_de_admin.return_value = False
        self.assertIsNone(f("programar"))


class NaTela(Tela166):
    foto, cabe = CasaEmDia.foto, CasaEmDia.cabe

    def test_de_ligar_a_enviar(self):
        p = casa(self)
        self.abrir(largura=1440, altura=900)
        self.assertEqual(self.pg.locator('[data-a="tela-programar"]').count(), 0)
        self.ir("opcoes")
        self.pg.wait_for_selector('[data-a="prog-baixar"]')
        self.pg.fill("#prog-end", "")
        self.pg.click('[data-a="prog-baixar"]')
        self.pg.wait_for_selector('#prog-end[aria-invalid="true"]')
        self.pg.fill("#prog-end", "http://192.168.0.10:8443")
        with self.pg.expect_download() as d:
            self.pg.click('[data-a="prog-baixar"]')
        self.assertEqual(d.value.suggested_filename, "correria-ajudante.py")
        self.pg.locator("#programar").scroll_into_view_if_needed()
        self.foto("199-ligar-1440")
        volta = time.time() + 3600
        ligar_pc(p, claude=dict(PRONTO, limites={"5h": {"resta": 62, "volta": int(volta)}, "semana": {"resta": 24, "volta": int(volta + 3 * 86400)}}),
                 agy=dict(PRONTO, limites={"5h": {"resta": 98, "volta": 0}, "semana": {"resta": 8, "volta": int(volta + 86400)}}), codex={"tem": False, "versao": "", "logado": True, "limites": {}})
        self.pg.wait_for_selector("#prog-liberados", timeout=15000)
        self.pg.click('[data-a="prog-fora"]:has-text("Site da padaria")')
        self.pg.wait_for_selector('[data-a="prog-fora"]:has-text("Site da padaria")[aria-pressed="false"]')
        self.pg.click('[data-a="prog-ia"][data-v="claude"]')
        self.pg.wait_for_selector('[data-a="prog-ia"][data-v="claude"][aria-checked="true"]')
        self.pg.locator("#programar").scroll_into_view_if_needed()
        self.foto("199-config-1440")
        self.ir("programar")
        self.pg.wait_for_selector("#prog-novo")
        self.assertEqual(self.pg.locator('[data-a="prog-projeto"]').count(), 1)
        self.assertIn("Não instalado", self.pg.inner_text(".prog-ias"))
        self.assertEqual(self.pg.get_attribute('[data-a="prog-programa"][data-v="claude"]', "aria-checked"), "true", "a de início já vem marcada")
        self.pg.click('[data-a="prog-enviar"]')
        self.pg.wait_for_selector('#prog-texto[aria-invalid="true"]')
        self.pg.fill("#prog-texto", "Corrige o <total> do carrinho & roda os testes")
        self.pg.click('[data-a="prog-programa"][data-v="agy"]')
        self.pg.click('[data-a="prog-programa"][data-v="claude"]')
        self.pg.click('[data-a="prog-enviar"]')
        self.pg.wait_for_selector(".prog-pedido")
        self.assertEqual((self.pg.input_value("#prog-texto"), p.pedidos[0]["programa"]), ("", "claude"))
        x = p.pedidos[0]
        with p.muda:
            x["estado"] = "fazendo"
            for t, texto in (("passo", "Leu carrinho.js"), ("fala", "Achei o erro: a soma não conta o frete."), ("passo", "Mudou carrinho.js"), ("passo", "Rodou: npm test")):
                p._evento(x, {"t": t, "texto": texto})
            p._evento(x, {"t": "pede", "k": "k1", "motivo": "apagar", "comando": "rm -rf dist/antigo"})
        self.pg.wait_for_selector(".prog-sim", timeout=15000)
        self.pg.locator(".prog-pedido").scroll_into_view_if_needed()
        self.fotos("199-pede")
        self.pg.click('[data-a="prog-sim"]')
        self.pg.wait_for_function("() => !document.querySelector('[data-a=\"prog-sim\"]')")
        self.assertIs(x["pede"]["sim"], True)
        with p.muda:
            p._evento(x, {"t": "respondida", "k": "k1"})
            p._evento(x, {"t": "fim", "texto": "*Feito.* O total agora soma o frete.\n\n- <b>12</b> testes passaram\n- 1 arquivo de teste novo", "mudou": [{"nome": "src/carrinho.js", "mais": 2, "menos": 1}, {"nome": "tests/carrinho.test.js", "mais": 9, "menos": 0}],
                          "dif": "diff --git a/src/carrinho.js b/src/carrinho.js\n--- a/src/carrinho.js\n+++ b/src/carrinho.js\n@@ -1,2 +1,3 @@\n-total = itens\n+total = itens + frete\n+// <b>\n fim", "enviar": [{"repo": "Loja", "n": 1}]})
        self.pg.set_viewport_size({"width": 1440, "height": 900})
        self.pg.click('#lado .side-link[data-a="lado-ir"][data-v=""]')
        self.pg.wait_for_selector(".prog-conversa .prog-sim", timeout=15000)
        self.fotos("199-conversa")
        self.pg.click('.prog-conversa [data-a="prog-dif"]')
        self.pg.wait_for_selector("#janela .prog-dif .m")
        self.assertEqual((self.pg.locator("#janela .prog-dif .m").count(), self.pg.locator("#janela .prog-dif .n").count(), self.pg.locator("#janela .prog-dif b").count()), (2, 1, 0))
        self.fotos("199-dif")
        self.pg.keyboard.press("Escape")
        self.pg.click('.prog-conversa [data-a="prog-sim"]')
        self.pg.wait_for_function("() => document.querySelectorAll('.prog-conversa .prog-pedido').length === 2")
        self.assertEqual((p.pedidos[1]["liberado"], p.pedidos[1]["continua"]), (True, True))
        self.pg.set_viewport_size({"width": 1440, "height": 900})
        self.ir("programar")
        self.pg.click('[data-a="prog-parar"]')
        self.pg.wait_for_function("() => /Parado/.test(document.querySelector('.prog-pedido').textContent)")
        self.pg.click('[data-a="prog-mais"] >> nth=0')
        self.pg.fill("#prog-mais", "Agora no celular")
        self.foto("199-continuar-1440")
        self.pg.click('[data-a="prog-mais-enviar"]')
        self.pg.wait_for_function("() => document.querySelectorAll('.prog-pedido').length === 3 && !document.querySelector('#prog-mais')")
        self.pg.click('[data-a="prog-apagar"] >> nth=-1')
        self.pg.wait_for_function("() => document.querySelectorAll('.prog-pedido').length === 2")
        self.fotos("199-tela")

    def fotos(self, nome):
        for largura, tema in ((390, "light"), (320, "dark"), (1440, "dark")):
            self.pg.set_viewport_size({"width": largura, "height": 900})
            self.pg.emulate_media(color_scheme=tema)
            self.pg.wait_for_timeout(150)
            self.cabe()
            self.foto(f"{nome}-{largura}")


del Base, Tela166, CasaEmDia, Oficina
