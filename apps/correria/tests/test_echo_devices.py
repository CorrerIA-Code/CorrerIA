"""CorrerIA 1.198.0: as Alexas da casa (echo_devices.py), sem o Home Assistant. A conta, os apps e as listas são de mentira;
CORRERIA_PRINTS=<pasta> guarda as fotos da tela."""
import base64
import json
import shutil
import tempfile
import threading
import unittest
from datetime import datetime
import unittest.mock as mock

from tests.test_board import Base, S, request_url
from tests.test_screen_read_only_connections import Screen166
from tests.test_screen_last_backup import HomeUpToDate
from integrations import alexa
from integrations import echo_devices as X
from integrations import apps

LIVING_ROOM = {"id": "S1", "nome": "Alexa da Sala", "tipo": "caixa", "online": True, "grupos": [], "membros": []}
BEDROOM = {"id": "Q1", "nome": "Alexa do Quarto", "tipo": "caixa", "online": False, "grupos": [], "membros": []}
WHOLE = {"id": "G1", "nome": "Casa inteira de cima", "tipo": "grupo", "online": True, "grupos": [], "membros": ["S1"]}


class Account:
    """O alexa.Alexa de mentira: guarda o que foi dito e tem as duas listas."""

    def __init__(self, is_enabled=True):
        self.lig, self.spoken_list, self.alarms, self.n, self.no = is_enabled, [], [], 0, None
        self.l = {"compras": {}, "tarefas": {}}
        self.search = None  # o que a Amazon faz com o endereço do áudio

    def state(self):
        return {"ligada": self.lig, "conta": "Ana" if self.lig else "", "pais": "br", "site": "amazon.com.br", "entrando": False, "erro": ""}

    def inbound_address(self):
        return "https://www.amazon.com/ap/signin?inventado=1"

    def enter(self, pasted):
        if "maplanding" not in pasted:
            raise alexa.AlexaError(alexa.PASTE_IT)
        self.lig = True

    def leave(self):
        self.lig = False
        return {"na_amazon": True}

    def devices(self):
        return [LIVING_ROOM, BEDROOM, WHOLE]

    def _speakers(self):
        return {x["id"]: x for x in self.devices()}

    def _send(self, how, v, ids):
        self.spoken_list.append((how, v, ids))
        ids = ids or ["S1", "Q1"]
        return {"para": [i for i in ids if i != "Q1"], "fora": [i for i in ids if i == "Q1"]}

    def speak(self, t, ids=None):
        return self._send("falar", t, ids)

    def announce(self, t, ids=None):
        return self._send("anunciar", t, ids)

    def play(self, url, ids=None):
        if self.search:
            self.search(url)
        return self._send("tocar", url, ids)

    def notices(self):
        return list(self.alarms)

    def create_alarm(self, where, q, days):
        self.n += 1
        self.alarms.append({"id": f"a{self.n}", "tipo": "alarme", "nome": "", "aparelho": where, "quando": q.isoformat(), "hora": f"{q:%H:%M}", "repete": sorted(days), "ligado": True, "restam": None})

    def delete_notice(self, i):
        self.alarms = [a for a in self.alarms if a["id"] != i]

    # as listas
    def items(self, item_list):
        if self.no:
            raise alexa.AlexaError(self.no)
        return [{"id": i, "texto": t, "feito": f} for i, (t, f) in self.l[item_list].items()]

    def by(self, item_list, t):
        self.n += 1
        self.l[item_list][f"i{self.n}"] = (t.lower(), False)
        return {"id": f"i{self.n}", "texto": t.lower(), "feito": False}

    def mark(self, item_list, i, f):
        self.l[item_list][i] = (self.l[item_list][i][0], f)

    def rename(self, item_list, i, t):
        self.l[item_list][i] = (t, self.l[item_list][i][1])

    def delete(self, item_list, i):
        self.l[item_list].pop(i)


class Apps:
    """O EconomIA e o ResolvIA de mentira, pelas ferramentas deles."""

    def __init__(self):
        self.purchases, self.tasks, self.requests, self.n, self.outside, self.no, self.muted = {}, {}, [], 0, False, (), False

    def __call__(self, app, name, a):
        if self.outside:
            raise apps.AppError("fora")
        if name not in ("lista", "tarefas"):
            self.requests.append((name, a))
        if name in self.no:
            raise apps.ToolError("não pode")
        k = X._k(a.get("produto") or "")
        if name == "lista":
            return "\n".join(f"- {n}: sem preço na última busca{'; já comprado' if f else ''}" for n, f in self.purchases.values()) or "A lista de compras está vazia."
        if name == "por_na_lista":
            self.purchases[k] = (self.purchases.get(k, (a["produto"],))[0], False)
        elif name == "comprei":
            self.purchases[k] = (self.purchases[k][0], not a.get("desfazer"))
        elif name == "tirar_da_lista":
            self.purchases.pop(k)
        elif name == "tarefas":
            if self.muted:
                return json.dumps({"encontradas": 0, "listas_sem_resposta": ["Casa"], "tarefas": []})
            return json.dumps({"tarefas": [{"id": i, "texto": t, "situacao": "concluída" if f else "pendente"} for i, (t, f) in self.tasks.items()]})
        elif name == "criar_tarefa":
            self.n += 1
            self.tasks[f"todo.casa:{self.n}"] = (a["texto"], False)
        elif name == "concluir_tarefa":
            self.tasks[a["id"]] = (self.tasks[a["id"]][0], a["concluida"])
        elif name == "editar_tarefa":
            self.tasks[a["id"]] = (a["texto"], self.tasks[a["id"]][1])
        elif name == "apagar_tarefa":
            self.tasks.pop(a["id"])
        return "Feito"


class TheLists(unittest.TestCase):
    def setUp(self):
        self.folder, self.c, self.a, self.t, self.says = tempfile.mkdtemp(), Account(), Apps(), [1000.0], []
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.op = {"compras": True, "tarefas": "todo.casa"}
        self.home = self.new_one()

    def new_one(self):
        return X.Home(self.folder, lambda: self.op, self.a, lambda: "https://casa.exemplo.com", S._alexa_shopping, lambda *a: self.says.append(" ".join(map(str, a))), self.c, clock=lambda: self.t[0])

    def back(self, n=1):
        for _ in range(n):
            self.t[0] += X.EACH
            self.home.check()

    def sides(self, which="compras"):
        app = self.a.purchases if which == "compras" else self.a.tasks
        return sorted((X._k(t), f) for t, f in self.c.l[which].values()), sorted((X._k(t), f) for t, f in app.values())

    def equal(self, *items):
        self.assertEqual(self.sides(), (sorted(items), sorted(items)))

    def test_compras(self):
        self.a.purchases = {"arroz": ("Arroz", False), "cafe": ("Café", True)}
        self.c.l["compras"] = {"x": ("leite integral", False), "y": ("arroz", False), "z": ("sabão", True)}
        self.back()
        self.assertEqual(self.sides(), ([("arroz", False), ("leite integral", False), ("sabao", True)], [("arroz", False), ("cafe", True), ("leite integral", False)]))
        self.assertEqual(self.a.purchases["leite integral"][0], "Leite integral")
        n = len(self.a.requests)
        self.back(3)
        self.assertEqual((len(self.a.requests), self.c.n), (n, 0), "igual dos dois lados, ninguém pede nada")
        self.c.l["compras"].pop("z")
        self.a.purchases.pop("cafe")
        self.home = self.new_one()  # reiniciou: lembra do que já estava igual
        self.c.mark("compras", "x", True)
        self.back()
        self.equal(("arroz", False), ("leite integral", True))
        self.a.purchases["arroz"] = ("Arroz", True)
        self.a.purchases["pao"] = ("Pão", False)
        self.t[0] += 60
        self.home.check()  # a lista do app mudou: vai na hora, sem esperar os 5 minutos
        self.equal(("arroz", True), ("leite integral", True), ("pao", False))
        self.c.mark("compras", "x", False)
        self.back()
        self.assertEqual(self.a.requests[-1], ("comprei", {"produto": "Leite integral", "desfazer": True}))
        self.a.no = ("comprei",)
        self.a.purchases["leite integral"] = ("Leite integral", True)
        self.back()
        self.c.mark("compras", "x", False)
        self.back()
        self.assertEqual(self.a.requests[-1][0], "por_na_lista", "a compra de outro dia fica, e o item volta a faltar")
        self.equal(("arroz", True), ("leite integral", False), ("pao", False))
        self.c.l["compras"].pop("x")
        bread = next(i for i, v in self.c.l["compras"].items() if v[0] == "pão")
        self.c.rename("compras", bread, "pão francês")
        self.back(2)
        self.equal(("arroz", True), ("pao frances", False))
        self.a.purchases.pop("pao frances")
        self.back()
        self.equal(("arroz", True)) if ("arroz", True) in self.sides()[1] else self.fail(self.sides())

    def test_quem_quer_de_novo_e_o_repetido(self):
        self.a.purchases = {"cafe": ("Café", True)}
        self.c.l["compras"] = {"x": ("café", False), "w": ("café", False)}
        self.back(2)
        self.assertEqual((self.a.purchases, len(self.c.l["compras"])), ({"cafe": ("Café", False)}, 2))
        self.assertEqual([n for n, _ in self.a.requests], ["por_na_lista"])

    def test_tarefas(self):
        self.a.tasks = {"todo.casa:9": ("Trocar o filtro", False)}
        self.c.l["tarefas"] = {"x": ("ligar para o Beto", False)}
        self.back(2)
        ig = lambda *v: self.assertEqual(self.sides("tarefas"), (sorted(v), sorted(v)))
        ig(("ligar para o beto", False), ("trocar o filtro", False))
        self.assertEqual(self.a.requests, [("criar_tarefa", {"lista": "todo.casa", "texto": "Ligar para o Beto"})])
        self.c.mark("tarefas", "x", True)
        self.a.tasks["todo.casa:9"] = ("Trocar o filtro da água", False)
        self.back()
        self.assertEqual(self.a.requests[-1], ("concluir_tarefa", {"id": "todo.casa:1", "quem": "ninguém", "concluida": True}))
        ig(("ligar para o beto", True), ("trocar o filtro da agua", False))
        f = next(i for i, v in self.c.l["tarefas"].items() if "filtro" in v[0])
        self.c.rename("tarefas", f, "filtro novo")
        self.back()
        ig(("ligar para o beto", True), ("filtro novo", False))
        self.a.tasks.pop("todo.casa:9")
        self.a.tasks.pop("todo.casa:1")
        self.back(2)
        self.assertEqual(self.sides("tarefas"), ([("ligar para o beto", True)], []), "o feito sai de um lado e fica no outro")

    def test_a_lista_de_tarefas_que_nao_respondeu(self):
        """Com o Home Assistant reiniciando, a lista vem vazia: as tarefas saíam da Alexa como se alguém as tivesse apagado."""
        self.op["compras"] = False
        self.a.tasks = {"todo.casa:a": ("Trocar o filtro", False), "todo.casa:b": ("Regar as plantas", False)}
        self.back()
        self.assertEqual(len(self.c.l["tarefas"]), 2)
        self.a.muted = True
        self.back(4)
        self.assertEqual((len(self.c.l["tarefas"]), self.home.summary()["listas"]), (2, {"tarefas": "O ResolvIA não respondeu."}))
        self.a.muted = False
        self.t[0] += X.AFTER_ERROR
        self.home.check()
        self.assertEqual((self.sides("tarefas")[0], self.home.summary()["listas"]), (self.sides("tarefas")[1], {"tarefas": ""}))

    def test_o_que_da_errado(self):
        self.a.purchases = {f"item {n}": (f"Item {n}", False) for n in range(6)}
        self.back()
        self.assertEqual(len(self.c.l["compras"]), 6)
        stashes, self.c.l["compras"] = self.c.l["compras"], {}
        self.back(2)
        self.assertEqual(len(self.a.purchases), 6, "sumiu tudo de uma vez: pode ser uma resposta pela metade")
        self.c.l["compras"] = stashes
        self.back()
        self.c.l["compras"] = {}
        self.back(3)
        self.assertEqual(self.a.purchases, {}, "na terceira volta, vale")
        self.a.outside = True
        self.back(2)
        self.assertEqual(self.home.summary()["listas"], {"compras": "O EconomIA não respondeu.", "tarefas": "O ResolvIA não respondeu."})
        self.assertEqual(sum("EconomIA não respondeu" in d for d in self.says), 1, "o mesmo erro uma vez só no registro")
        self.a.outside, self.c.no = False, alexa.NO_ANSWER
        self.t[0] += X.AFTER_ERROR
        self.home.check()
        self.assertEqual(self.home.summary()["listas"]["compras"], alexa.NO_ANSWER)
        self.c.no = None
        self.home.check(True)
        self.assertEqual(self.home.summary()["listas"], {"compras": "", "tarefas": ""})
        self.a.no = ("por_na_lista", "tirar_da_lista")
        self.c.l["compras"] = {"q": ("coisa", False)}
        n = len(self.a.requests)
        self.back(3)
        self.assertEqual(len(self.a.requests), n + 1, "o que o app não aceitou não é pedido a cada volta")
        self.op["compras"] = False
        self.back()
        self.assertNotIn("compras", self.home.summary()["listas"])
        with self.assertRaises(ValueError):
            S._alexa_shopping("O EconomIA está abrindo.")

    def test_muitas_de_uma_vez(self):
        self.a.purchases = {f"item {n}": (f"Item {n}", False) for n in range(X.AROUND + 5)}
        self.back()
        self.assertEqual(len(self.c.l["compras"]), X.AROUND)
        self.back()
        self.assertEqual(len(self.c.l["compras"]), X.AROUND + 5)

    def test_audio(self):
        home, pcm = X.Home(self.folder, lambda: self.op, self.a, lambda: "https://casa.exemplo.com", None, print, self.c, converter=lambda p: b"ID3" + p[:4], clock=lambda: self.t[0]), b"\0\1" * X.RATE
        self.c.search = lambda url: self.assertEqual(home.audio(url.rsplit("/", 1)[1][:-4]), b"ID3\0\1\0\1")
        self.assertEqual(home.written(pcm, ["S1", "Q1"]), "Enviado: Alexa da Sala. Sem internet: Alexa do Quarto.")
        url = self.c.spoken_list[-1][1]
        self.assertRegex(url, r"^https://casa\.exemplo\.com/alexa/[\w-]{16}\.mp3$")
        self.assertIsNone(home.audio("outro"))
        self.t[0] += X.AUDIO_VALID
        self.assertIsNone(home.audio(url.rsplit("/", 1)[1][:-4]), "venceu")
        self.c.search = None
        with mock.patch.object(X, "WAIT_FETCH", 0.05), self.assertRaisesRegex(ValueError, "não buscou"):
            home.written(pcm, ["S1"])
        with self.assertRaisesRegex(ValueError, "Não ouvi nada"):
            home.written(b"\0" * 100)
        home.public_item = lambda: ""
        with self.assertRaisesRegex(ValueError, "Endereço da casa na internet"):
            home.written(pcm)
        with mock.patch.object(X.subprocess, "run", side_effect=FileNotFoundError), self.assertRaisesRegex(ValueError, "preparar o áudio"):
            X.as_mp3(pcm)
        with mock.patch.object(X.subprocess, "run") as r:
            r.return_value = mock.Mock(returncode=0, stdout=b"mp3")
            self.assertEqual((X.as_mp3(pcm), r.call_args.kwargs["input"][:4]), (b"mp3", b"RIFF"))
            r.return_value.returncode = 1
            self.assertRaises(ValueError, X.as_mp3, pcm)
        if shutil.which("lame"):
            self.assertGreater(len(X.as_mp3(pcm)), 3000)

    def test_nomes_e_horas(self):
        self.assertEqual([self.home.per_name(n) for n in (["sala"], "alexa do quarto", [], ["Todas"], ["casa inteira"])], [["S1"], ["Q1"], None, None, None])
        for n in ("cozinha", "alexa"):
            with self.assertRaisesRegex(ValueError, "Alexa da Sala, Alexa do Quarto"):
                self.home.per_name(n)
        self.assertEqual([X.time_of(h) for h in ("7:30", "07h", "22h05")], [(7, 30), (7, 0), (22, 5)])
        for h in ("25:00", "", "sete", "7"):
            self.assertRaises(ValueError, X.time_of, h)
        q = lambda days, when=None: X.when({"hora": "07:00", "repete": days, "quando": when})
        self.assertEqual([q([]), q([], "2026-12-29T07:00:00"), q(None), q(list(range(7))), q([0, 1, 2, 3, 4]), q([5, 6]), q([0, 2, 4])],
                         ["07:00", "07:00 · 29/12", "07:00 · repete", "07:00 · todos os dias", "07:00 · dias úteis", "07:00 · fim de semana", "07:00 · segunda, quarta e sexta"])
        self.assertEqual(X.merge([]), "")


class InServer(Base):
    def setUp(self):
        super().setUp()
        self.c = Account()
        for target, name, v in ((S.ALEXA, "account", self.c), (S.ALEXA, "converter", lambda p: b"ID3som"), (S.admin_only, "manages", mock.Mock(return_value=True))):
            p = mock.patch.object(target, name, v)
            p.start()
            self.addCleanup(p.stop)

    def post(self, route, body):
        st, r = request_url(self.url + "/api/alexa/" + route, "POST", body, self.HDR)
        return st, json.loads(r)

    def test_as_rotas(self):
        self.c.lig = False
        self.assertIn("amazon.com", self.post("comecar", {})[1]["url"])
        self.assertEqual(self.post("entrar", {"endereco": "https://x"}), (400, {"erro": alexa.PASTE_IT}))
        self.assertTrue(self.post("entrar", {"endereco": "https://www.amazon.com/ap/maplanding?x"})[1]["alexa"]["ligada"])
        self.assertEqual(self.post("mandar", {"texto": "O jantar está pronto", "onde": ["S1"], "sino": True})[1], {"dito": "Enviado: Alexa da Sala"})
        self.assertEqual(self.c.spoken_list, [("anunciar", "O jantar está pronto", ["S1"])])
        self.assertEqual(self.post("mandar", {"texto": "x", "onde": "S1"})[0], 400)
        st, r = self.post("alarme", {"onde": ["S1"], "hora": "7:00", "dias": [0, 2]})
        self.assertEqual((st, r["dito"], r["avisos"][0]["quando_txt"], r["avisos"][0]["onde"]), (200, "Alarme às 07:00, segunda e quarta, em Alexa da Sala", "07:00 · segunda e quarta", "Alexa da Sala"))
        self.assertEqual([self.post("alarme", c)[0] for c in ({"onde": [], "hora": "7:00"}, {"onde": ["S1"], "hora": "x"}, {"onde": ["S1"], "hora": "7:00", "dias": [9]}, {"onde": ["S1"], "hora": "7:00", "dias": [True]})], [400] * 4)
        self.assertEqual(self.post("apagar-alarme", {"id": "a1"})[1]["avisos"], [])
        self.assertEqual(self.post("listas", {})[1], {"listas": []}, "sem o ResolvIA")
        with mock.patch.object(S, "_alexa_use", return_value='{"listas": [{"id": "todo.casa", "nome": "Casa", "pendentes": 2}]}'):
            self.assertEqual(self.post("listas", {})[1], {"listas": [{"id": "todo.casa", "nome": "Casa"}]})
        self.assertEqual(self.post("audio", {"pcm": "???"})[0], 400)
        self.assertEqual(self.post("outra", {})[0], 404)
        cfg = lambda c: request_url(self.url + "/api/config", "POST", c, self.HDR)[0]
        self.assertEqual([cfg({"alexa_compras": True, "alexa_tarefas": "todo.casa"}), cfg({"alexa_tarefas": "x y"}), cfg({"alexa_compras": 1})], [200, 400, 400])
        e = json.loads(request_url(self.url + "/api/estado", hdr=self.HDR)[1])["alexa"]
        self.assertEqual((e["ligada"], e["conta"], e["compras"], e["tarefas"]), (True, "Ana", True, "todo.casa"))
        self.assertEqual(self.post("sair", {})[1]["na_amazon"], True)
        self.assertEqual((S.load_config()["alexa_compras"], S.load_config()["alexa_tarefas"]), (False, ""))
        with mock.patch.object(self.c, "devices", side_effect=alexa.NeedsSignIn(alexa.ENTER_AGAIN)):
            st, r = request_url(self.url + "/api/alexa", hdr=self.HDR)
            self.assertEqual((st, json.loads(r)["erro"]), (502, alexa.ENTER_AGAIN))
        with mock.patch.object(S.admin_only, "manages", return_value=False):
            self.assertEqual([self.post(r, {})[0] for r in ("comecar", "entrar", "sair", "listas")], [403] * 4)

    def test_a_porta_publica_e_o_endereco(self):
        S.save_config({"mcp": False, "endereco_mcp": "https://casa.exemplo.com"})
        self.assertEqual(S.public_address(), "")
        S.save_config({"mcp": True})
        self.assertEqual(S.public_address(), "https://casa.exemplo.com")
        hook = S.ThreadingHTTPServer(("127.0.0.1", 0), S.Webhook)
        threading.Thread(target=hook.serve_forever, daemon=True).start()
        self.addCleanup(hook.server_close)
        self.addCleanup(hook.shutdown)
        base, came = f"http://127.0.0.1:{hook.server_address[1]}", []

        def amazon(url):
            with S.urllib.request.urlopen(base + url.removeprefix("https://casa.exemplo.com"), timeout=10) as r:
                came.append((r.read(), r.headers["Content-Type"]))
        self.c.search = amazon
        st, r = self.post("audio", {"pcm": base64.b64encode(b"\0\1" * X.RATE).decode(), "onde": ["S1"]})
        self.assertEqual((st, r, came), (200, {"dito": "Enviado: Alexa da Sala"}, [(b"ID3som", "audio/mpeg")]))
        self.assertEqual(request_url(base + "/alexa/naoexiste.mp3")[0], 404)

    def test_pela_conversa(self):
        # as ferramentas daqui só aparecem com algum app da casa ligado, e esta casa não tem nenhum
        p = mock.patch.object(S.APPS, "item_list", lambda: [{"app": "economia", "nome": "EconomIA", "ferramentas": True, "assunto": "", "rota": ""}])
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(S.TOOL_DEF, "_read_items", lambda: [])
        p.start()
        self.addCleanup(p.stop)
        f = lambda n: S.TOOL_DEF.find("correria_" + n)
        uses = lambda n, **a: S.TOOL_DEF.use(f(n), a, {"nome": "Ana"}, "CorrerIA")
        self.assertEqual((f("falar_na_alexa")["age"], f("alarme_na_alexa")["grava"]), (True, True))
        self.assertEqual(uses("falar_na_alexa", texto="Venham jantar", onde=["sala"])[0], "Enviado: Alexa da Sala")
        self.assertTrue(uses("falar_na_alexa", texto="x", onde=[])[1])
        with mock.patch.object(S, "datetime", wraps=datetime) as d:
            d.now.return_value = datetime(2026, 12, 28, 10, 0)
            self.assertEqual(uses("alarme_na_alexa", onde="sala", hora="7h")[0], "Alarme às 07:00, 29/12, em Alexa da Sala")
            self.assertEqual(uses("alarme_na_alexa", onde="sala", hora="06:30", repete=["sábado", "domingo"])[0], "Alarme às 06:30, fim de semana, em Alexa da Sala")
            self.assertEqual(uses("alarme_na_alexa", onde="sala", hora="06:30", dia="2026-12-31")[0], "Alarme às 06:30, 31/12, em Alexa da Sala")
        self.assertTrue(uses("alarme_na_alexa", onde="sala", hora="06:30", dia="amanhã")[1])
        t = uses("alexas")[0]
        self.assertIn("Alexa do Quarto (sem internet)", t)
        self.assertIn("- alarme: 06:30 · fim de semana, em Alexa da Sala (id a2)", t)
        self.assertEqual(uses("alarme_na_alexa", apagar="a2")[0], "Alarme apagado.")
        self.c.lig = False
        self.assertEqual([f(n) for n in ("alexas", "falar_na_alexa", "alarme_na_alexa")], [None] * 3)


class OnScreen(Screen166):
    photo, fits = HomeUpToDate.photo, HomeUpToDate.fits

    def test_do_entrar_ao_alarme(self):
        c = Account(False)
        for target, name, v in ((S.ALEXA, "account", c), (S.ALEXA, "converter", lambda p: b"ID3som"), (S, "public_address", lambda: "https://casa.exemplo.com"), (S.ALEXA, "public_item", lambda: "https://casa.exemplo.com")):
            p = mock.patch.object(target, name, v)
            p.start()
            self.addCleanup(p.stop)
        real = S._alexa_use
        p = mock.patch.object(S, "_alexa_use", lambda a, n, g: '{"listas": [{"id": "todo.casa", "nome": "Casa"}, {"id": "todo.jardim", "nome": "Jardim"}]}' if a == "resolvia" else real(a, n, g))
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(S.APPS, "public_items", lambda: [{"app": a, "nome": n, "assunto": "", "versao": "9.9.9", "anexos": [], "conversa": True} for a, n in (("economia", "EconomIA"), ("resolvia", "ResolvIA"))])
        p.start()
        self.addCleanup(p.stop)
        self.open_(width=1440, height=900)
        self.go_to("opcoes")
        self.pg.click('[data-a="alexa-comecar"]')
        self.pg.click('[data-a="alexa-entrar"]')
        self.pg.wait_for_selector('#alexa-end[aria-invalid="true"]')
        self.assertEqual(self.pg.get_attribute("#alexa .instructions a", "rel"), "noopener noreferrer")
        self.pg.locator("#alexa").scroll_into_view_if_needed()
        self.photo("198-entrar-1440")
        self.pg.fill("#alexa-end", "https://x")
        self.pg.click('[data-a="alexa-entrar"]')
        self.pg.wait_for_function("document.querySelector('#toast .toast-t').textContent.length > 0")
        self.pg.wait_for_selector('[data-a="alexa-entrar"]:not([disabled])')
        self.assertEqual(self.pg.input_value("#alexa-end"), "https://x", "o que não entrou continua no campo, para consertar")
        self.pg.fill("#alexa-end", "https://www.amazon.com/ap/maplanding?a=1&b=2")
        self.pg.click('[data-a="alexa-entrar"]')
        self.pg.wait_for_selector('[data-a="alexa-sair"]')
        self.pg.click('[data-a="alexa-tarefas"][data-v="todo.casa"]')
        self.pg.wait_for_selector('[data-a="alexa-tarefas"][data-v="todo.casa"][aria-checked="true"]')
        self.pg.click('[data-a="alexa-compras"]')
        self.pg.wait_for_selector('[data-a="alexa-compras"][aria-checked="true"]')
        self.assertEqual((S.load_config()["alexa_tarefas"], S.load_config()["alexa_compras"]), ("todo.casa", True))
        self.pg.evaluate("CORRERIA_TESTE.S.e.alexa.listas = { compras: 'O EconomIA não respondeu.' }; CORRERIA_TESTE.render()")
        self.pg.locator("#alexa").scroll_into_view_if_needed()
        self.photo("198-ligada-1440")
        self.go_to("alexa")
        self.pg.wait_for_selector("#alexa-recado")
        self.pg.fill("#alexa-texto", "Ana & Beto, venham <jantar>")
        self.pg.click('[data-a="alexa-mandar"]')
        self.pg.wait_for_function("() => /Escolha uma Alexa/.test(document.querySelector('#toast').textContent)")
        self.pg.click('#alexa-where [data-v="S1"]')
        self.go_to("agora")  # foi ver outra coisa e voltou: o recado escrito continua ali
        self.go_to("alexa")
        self.assertEqual(self.pg.input_value("#alexa-texto"), "Ana & Beto, venham <jantar>")
        self.pg.click('[data-a="alexa-mandar"]')
        self.pg.wait_for_function("() => /Enviado: Alexa da Sala/.test(document.querySelector('#toast').textContent)")
        self.assertEqual((c.spoken_list, self.pg.input_value("#alexa-texto")), ([("falar", "Ana & Beto, venham <jantar>", ["S1"])], ""))
        self.pg.click('[data-a="alexa-novo"]')
        self.pg.click('#alexa-which [data-v="S1"]')
        self.pg.click('[data-a="alexa-criar"]')
        self.pg.wait_for_selector('#alexa-time[aria-invalid="true"]')
        self.pg.fill("#alexa-time", "0700")
        self.pg.click('#alexa-days [data-v="0"]')
        self.photo("198-alarme-1440")
        self.pg.click('[data-a="alexa-criar"]')
        self.pg.wait_for_selector("#alexa-alarmes li")
        self.assertIn("07:00 · segunda", self.pg.inner_text("#alexa-alarmes li"))
        for width, theme_name in ((1440, "light"), (390, "light"), (320, "dark")):
            self.pg.set_viewport_size({"width": width, "height": 900})
            self.pg.emulate_media(color_scheme=theme_name)
            self.pg.wait_for_timeout(150)
            self.fits()
            self.photo(f"198-tela-{width}")
        self.pg.click('[data-a="alexa-apagar"]')
        self.pg.wait_for_selector("#alexa-alarmes .empty-text")
        self.pg.click("#toast button")
        self.pg.wait_for_selector("#alexa-alarmes li")
        # a gravação: um microfone de mentira, que devolve meio segundo
        c.search = lambda url: S.ALEXA.audio(url.rsplit("/", 1)[1][:-4])
        self.pg.evaluate("""() => { const c = new AudioContext(), d = c.createMediaStreamDestination(), o = c.createOscillator(); o.connect(d); o.start();
          navigator.mediaDevices.getUserMedia = async () => d.stream; }""")
        self.pg.click('[data-a="alexa-gravar"]')
        self.pg.wait_for_selector('[data-a="alexa-parar"]')
        self.pg.wait_for_timeout(1200)
        self.photo("198-gravando-320")
        self.pg.click('[data-a="alexa-gravar"]')
        self.pg.wait_for_function("() => /Enviado: Alexa da Sala/.test(document.querySelector('#toast').textContent)")
        self.assertEqual(c.spoken_list[-1][0], "tocar")


del Base, Screen166, HomeUpToDate
