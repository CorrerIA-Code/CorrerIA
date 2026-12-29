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

from tests.test_board import Base, S, pedir_url
from tests.test_screen_read_only_connections import Tela166
from tests.test_screen_last_backup import CasaEmDia
from integrations import alexa
from integrations import echo_devices as X
from integrations import apps

SALA = {"id": "S1", "nome": "Alexa da Sala", "tipo": "caixa", "online": True, "grupos": [], "membros": []}
QUARTO = {"id": "Q1", "nome": "Alexa do Quarto", "tipo": "caixa", "online": False, "grupos": [], "membros": []}
TODA = {"id": "G1", "nome": "Casa inteira de cima", "tipo": "grupo", "online": True, "grupos": [], "membros": ["S1"]}


class Conta:
    """O alexa.Alexa de mentira: guarda o que foi dito e tem as duas listas."""

    def __init__(self, ligada=True):
        self.lig, self.ditos, self.alarmes, self.n, self.nao = ligada, [], [], 0, None
        self.l = {"compras": {}, "tarefas": {}}
        self.busca = None  # o que a Amazon faz com o endereço do áudio

    def estado(self):
        return {"ligada": self.lig, "conta": "Ana" if self.lig else "", "pais": "br", "site": "amazon.com.br", "entrando": False, "erro": ""}

    def endereco_de_entrada(self):
        return "https://www.amazon.com/ap/signin?inventado=1"

    def entrar(self, colado):
        if "maplanding" not in colado:
            raise alexa.ErroAlexa(alexa.COLE)
        self.lig = True

    def sair(self):
        self.lig = False
        return {"na_amazon": True}

    def aparelhos(self):
        return [SALA, QUARTO, TODA]

    def _caixas(self):
        return {x["id"]: x for x in self.aparelhos()}

    def _manda(self, como, v, ids):
        self.ditos.append((como, v, ids))
        ids = ids or ["S1", "Q1"]
        return {"para": [i for i in ids if i != "Q1"], "fora": [i for i in ids if i == "Q1"]}

    def falar(self, t, ids=None):
        return self._manda("falar", t, ids)

    def anunciar(self, t, ids=None):
        return self._manda("anunciar", t, ids)

    def tocar(self, url, ids=None):
        if self.busca:
            self.busca(url)
        return self._manda("tocar", url, ids)

    def avisos(self):
        return list(self.alarmes)

    def criar_alarme(self, onde, q, dias):
        self.n += 1
        self.alarmes.append({"id": f"a{self.n}", "tipo": "alarme", "nome": "", "aparelho": onde, "quando": q.isoformat(), "hora": f"{q:%H:%M}", "repete": sorted(dias), "ligado": True, "restam": None})

    def apagar_aviso(self, i):
        self.alarmes = [a for a in self.alarmes if a["id"] != i]

    # as listas
    def itens(self, lista):
        if self.nao:
            raise alexa.ErroAlexa(self.nao)
        return [{"id": i, "texto": t, "feito": f} for i, (t, f) in self.l[lista].items()]

    def por(self, lista, t):
        self.n += 1
        self.l[lista][f"i{self.n}"] = (t.lower(), False)
        return {"id": f"i{self.n}", "texto": t.lower(), "feito": False}

    def marcar(self, lista, i, f):
        self.l[lista][i] = (self.l[lista][i][0], f)

    def renomear(self, lista, i, t):
        self.l[lista][i] = (t, self.l[lista][i][1])

    def apagar(self, lista, i):
        self.l[lista].pop(i)


class Apps:
    """O EconomIA e o ResolvIA de mentira, pelas ferramentas deles."""

    def __init__(self):
        self.compras, self.tarefas, self.pedidos, self.n, self.fora, self.nao = {}, {}, [], 0, False, ()

    def __call__(self, app, nome, a):
        if self.fora:
            raise apps.ErroApp("fora")
        if nome not in ("lista", "tarefas"):
            self.pedidos.append((nome, a))
        if nome in self.nao:
            raise apps.ErroFerramenta("não pode")
        k = X._k(a.get("produto") or "")
        if nome == "lista":
            return "\n".join(f"- {n}: sem preço na última busca{'; já comprado' if f else ''}" for n, f in self.compras.values()) or "A lista de compras está vazia."
        if nome == "por_na_lista":
            self.compras[k] = (self.compras.get(k, (a["produto"],))[0], False)
        elif nome == "comprei":
            self.compras[k] = (self.compras[k][0], not a.get("desfazer"))
        elif nome == "tirar_da_lista":
            self.compras.pop(k)
        elif nome == "tarefas":
            return json.dumps({"tarefas": [{"id": i, "texto": t, "situacao": "concluída" if f else "pendente"} for i, (t, f) in self.tarefas.items()]})
        elif nome == "criar_tarefa":
            self.n += 1
            self.tarefas[f"todo.casa:{self.n}"] = (a["texto"], False)
        elif nome == "concluir_tarefa":
            self.tarefas[a["id"]] = (self.tarefas[a["id"]][0], a["concluida"])
        elif nome == "editar_tarefa":
            self.tarefas[a["id"]] = (a["texto"], self.tarefas[a["id"]][1])
        elif nome == "apagar_tarefa":
            self.tarefas.pop(a["id"])
        return "Feito"


class AsListas(unittest.TestCase):
    def setUp(self):
        self.pasta, self.c, self.a, self.t, self.diz = tempfile.mkdtemp(), Conta(), Apps(), [1000.0], []
        self.addCleanup(shutil.rmtree, self.pasta, True)
        self.op = {"compras": True, "tarefas": "todo.casa"}
        self.casa = self.nova()

    def nova(self):
        return X.Casa(self.pasta, lambda: self.op, self.a, lambda: "https://casa.exemplo.com", S._alexa_compras, lambda *a: self.diz.append(" ".join(map(str, a))), self.c, relogio=lambda: self.t[0])

    def volta(self, n=1):
        for _ in range(n):
            self.t[0] += X.CADA
            self.casa.conferir()

    def lados(self, qual="compras"):
        app = self.a.compras if qual == "compras" else self.a.tarefas
        return sorted((X._k(t), f) for t, f in self.c.l[qual].values()), sorted((X._k(t), f) for t, f in app.values())

    def iguais(self, *itens):
        self.assertEqual(self.lados(), (sorted(itens), sorted(itens)))

    def test_compras(self):
        self.a.compras = {"arroz": ("Arroz", False), "cafe": ("Café", True)}
        self.c.l["compras"] = {"x": ("leite integral", False), "y": ("arroz", False), "z": ("sabão", True)}
        self.volta()
        self.assertEqual(self.lados(), ([("arroz", False), ("leite integral", False), ("sabao", True)], [("arroz", False), ("cafe", True), ("leite integral", False)]))
        self.assertEqual(self.a.compras["leite integral"][0], "Leite integral")
        n = len(self.a.pedidos)
        self.volta(3)
        self.assertEqual((len(self.a.pedidos), self.c.n), (n, 0), "igual dos dois lados, ninguém pede nada")
        self.c.l["compras"].pop("z")
        self.a.compras.pop("cafe")
        self.casa = self.nova()  # reiniciou: lembra do que já estava igual
        self.c.marcar("compras", "x", True)
        self.volta()
        self.iguais(("arroz", False), ("leite integral", True))
        self.a.compras["arroz"] = ("Arroz", True)
        self.a.compras["pao"] = ("Pão", False)
        self.t[0] += 60
        self.casa.conferir()  # a lista do app mudou: vai na hora, sem esperar os 5 minutos
        self.iguais(("arroz", True), ("leite integral", True), ("pao", False))
        self.c.marcar("compras", "x", False)
        self.volta()
        self.assertEqual(self.a.pedidos[-1], ("comprei", {"produto": "Leite integral", "desfazer": True}))
        self.a.nao = ("comprei",)
        self.a.compras["leite integral"] = ("Leite integral", True)
        self.volta()
        self.c.marcar("compras", "x", False)
        self.volta()
        self.assertEqual(self.a.pedidos[-1][0], "por_na_lista", "a compra de outro dia fica, e o item volta a faltar")
        self.iguais(("arroz", True), ("leite integral", False), ("pao", False))
        self.c.l["compras"].pop("x")
        pao = next(i for i, v in self.c.l["compras"].items() if v[0] == "pão")
        self.c.renomear("compras", pao, "pão francês")
        self.volta(2)
        self.iguais(("arroz", True), ("pao frances", False))
        self.a.compras.pop("pao frances")
        self.volta()
        self.iguais(("arroz", True)) if ("arroz", True) in self.lados()[1] else self.fail(self.lados())

    def test_quem_quer_de_novo_e_o_repetido(self):
        self.a.compras = {"cafe": ("Café", True)}
        self.c.l["compras"] = {"x": ("café", False), "w": ("café", False)}
        self.volta(2)
        self.assertEqual((self.a.compras, len(self.c.l["compras"])), ({"cafe": ("Café", False)}, 2))
        self.assertEqual([n for n, _ in self.a.pedidos], ["por_na_lista"])

    def test_tarefas(self):
        self.a.tarefas = {"todo.casa:9": ("Trocar o filtro", False)}
        self.c.l["tarefas"] = {"x": ("ligar para o Beto", False)}
        self.volta(2)
        ig = lambda *v: self.assertEqual(self.lados("tarefas"), (sorted(v), sorted(v)))
        ig(("ligar para o beto", False), ("trocar o filtro", False))
        self.assertEqual(self.a.pedidos, [("criar_tarefa", {"lista": "todo.casa", "texto": "Ligar para o Beto"})])
        self.c.marcar("tarefas", "x", True)
        self.a.tarefas["todo.casa:9"] = ("Trocar o filtro da água", False)
        self.volta()
        self.assertEqual(self.a.pedidos[-1], ("concluir_tarefa", {"id": "todo.casa:1", "quem": "ninguém", "concluida": True}))
        ig(("ligar para o beto", True), ("trocar o filtro da agua", False))
        f = next(i for i, v in self.c.l["tarefas"].items() if "filtro" in v[0])
        self.c.renomear("tarefas", f, "filtro novo")
        self.volta()
        ig(("ligar para o beto", True), ("filtro novo", False))
        self.a.tarefas.pop("todo.casa:9")
        self.a.tarefas.pop("todo.casa:1")
        self.volta(2)
        self.assertEqual(self.lados("tarefas"), ([("ligar para o beto", True)], []), "o feito sai de um lado e fica no outro")

    def test_o_que_da_errado(self):
        self.a.compras = {f"item {n}": (f"Item {n}", False) for n in range(6)}
        self.volta()
        self.assertEqual(len(self.c.l["compras"]), 6)
        guarda, self.c.l["compras"] = self.c.l["compras"], {}
        self.volta(2)
        self.assertEqual(len(self.a.compras), 6, "sumiu tudo de uma vez: pode ser uma resposta pela metade")
        self.c.l["compras"] = guarda
        self.volta()
        self.c.l["compras"] = {}
        self.volta(3)
        self.assertEqual(self.a.compras, {}, "na terceira volta, vale")
        self.a.fora = True
        self.volta(2)
        self.assertEqual(self.casa.resumo()["listas"], {"compras": "O EconomIA não respondeu.", "tarefas": "O ResolvIA não respondeu."})
        self.assertEqual(sum("EconomIA não respondeu" in d for d in self.diz), 1, "o mesmo erro uma vez só no registro")
        self.a.fora, self.c.nao = False, alexa.SEM_RESPOSTA
        self.t[0] += X.DEPOIS_DO_ERRO
        self.casa.conferir()
        self.assertEqual(self.casa.resumo()["listas"]["compras"], alexa.SEM_RESPOSTA)
        self.c.nao = None
        self.casa.conferir(True)
        self.assertEqual(self.casa.resumo()["listas"], {"compras": "", "tarefas": ""})
        self.a.nao = ("por_na_lista", "tirar_da_lista")
        self.c.l["compras"] = {"q": ("coisa", False)}
        n = len(self.a.pedidos)
        self.volta(3)
        self.assertEqual(len(self.a.pedidos), n + 1, "o que o app não aceitou não é pedido a cada volta")
        self.op["compras"] = False
        self.volta()
        self.assertNotIn("compras", self.casa.resumo()["listas"])
        with self.assertRaises(ValueError):
            S._alexa_compras("O EconomIA está abrindo.")

    def test_muitas_de_uma_vez(self):
        self.a.compras = {f"item {n}": (f"Item {n}", False) for n in range(X.POR_VOLTA + 5)}
        self.volta()
        self.assertEqual(len(self.c.l["compras"]), X.POR_VOLTA)
        self.volta()
        self.assertEqual(len(self.c.l["compras"]), X.POR_VOLTA + 5)

    def test_audio(self):
        casa, pcm = X.Casa(self.pasta, lambda: self.op, self.a, lambda: "https://casa.exemplo.com", None, print, self.c, converter=lambda p: b"ID3" + p[:4], relogio=lambda: self.t[0]), b"\0\1" * X.TAXA
        self.c.busca = lambda url: self.assertEqual(casa.audio(url.rsplit("/", 1)[1][:-4]), b"ID3\0\1\0\1")
        self.assertEqual(casa.gravado(pcm, ["S1", "Q1"]), "Enviado: Alexa da Sala. Sem internet: Alexa do Quarto.")
        url = self.c.ditos[-1][1]
        self.assertRegex(url, r"^https://casa\.exemplo\.com/alexa/[\w-]{16}\.mp3$")
        self.assertIsNone(casa.audio("outro"))
        self.t[0] += X.AUDIO_VALE
        self.assertIsNone(casa.audio(url.rsplit("/", 1)[1][:-4]), "venceu")
        self.c.busca = None
        with mock.patch.object(X, "ESPERA_BUSCAR", 0.05), self.assertRaisesRegex(ValueError, "não buscou"):
            casa.gravado(pcm, ["S1"])
        with self.assertRaisesRegex(ValueError, "Não ouvi nada"):
            casa.gravado(b"\0" * 100)
        casa.publico = lambda: ""
        with self.assertRaisesRegex(ValueError, "Endereço da casa na internet"):
            casa.gravado(pcm)
        with mock.patch.object(X.subprocess, "run", side_effect=FileNotFoundError), self.assertRaisesRegex(ValueError, "preparar o áudio"):
            X.em_mp3(pcm)
        with mock.patch.object(X.subprocess, "run") as r:
            r.return_value = mock.Mock(returncode=0, stdout=b"mp3")
            self.assertEqual((X.em_mp3(pcm), r.call_args.kwargs["input"][:4]), (b"mp3", b"RIFF"))
            r.return_value.returncode = 1
            self.assertRaises(ValueError, X.em_mp3, pcm)
        if shutil.which("lame"):
            self.assertGreater(len(X.em_mp3(pcm)), 3000)

    def test_nomes_e_horas(self):
        self.assertEqual([self.casa.por_nome(n) for n in (["sala"], "alexa do quarto", [], ["Todas"], ["casa inteira"])], [["S1"], ["Q1"], None, None, None])
        for n in ("cozinha", "alexa"):
            with self.assertRaisesRegex(ValueError, "Alexa da Sala, Alexa do Quarto"):
                self.casa.por_nome(n)
        self.assertEqual([X.hora_de(h) for h in ("7:30", "07h", "22h05")], [(7, 30), (7, 0), (22, 5)])
        for h in ("25:00", "", "sete", "7"):
            self.assertRaises(ValueError, X.hora_de, h)
        q = lambda dias, quando=None: X.quando({"hora": "07:00", "repete": dias, "quando": quando})
        self.assertEqual([q([]), q([], "2026-12-29T07:00:00"), q(None), q(list(range(7))), q([0, 1, 2, 3, 4]), q([5, 6]), q([0, 2, 4])],
                         ["07:00", "07:00 · 29/12", "07:00 · repete", "07:00 · todos os dias", "07:00 · dias úteis", "07:00 · fim de semana", "07:00 · segunda, quarta e sexta"])
        self.assertEqual(X.junta([]), "")


class NoServidor(Base):
    def setUp(self):
        super().setUp()
        self.c = Conta()
        for alvo, nome, v in ((S.ALEXA, "conta", self.c), (S.ALEXA, "converter", lambda p: b"ID3som"), (S.admin_only, "administra", mock.Mock(return_value=True))):
            p = mock.patch.object(alvo, nome, v)
            p.start()
            self.addCleanup(p.stop)

    def post(self, rota, corpo):
        st, r = pedir_url(self.url + "/api/alexa/" + rota, "POST", corpo, self.CAB)
        return st, json.loads(r)

    def test_as_rotas(self):
        self.c.lig = False
        self.assertIn("amazon.com", self.post("comecar", {})[1]["url"])
        self.assertEqual(self.post("entrar", {"endereco": "https://x"}), (400, {"erro": alexa.COLE}))
        self.assertTrue(self.post("entrar", {"endereco": "https://www.amazon.com/ap/maplanding?x"})[1]["alexa"]["ligada"])
        self.assertEqual(self.post("mandar", {"texto": "O jantar está pronto", "onde": ["S1"], "sino": True})[1], {"dito": "Enviado: Alexa da Sala"})
        self.assertEqual(self.c.ditos, [("anunciar", "O jantar está pronto", ["S1"])])
        self.assertEqual(self.post("mandar", {"texto": "x", "onde": "S1"})[0], 400)
        st, r = self.post("alarme", {"onde": ["S1"], "hora": "7:00", "dias": [0, 2]})
        self.assertEqual((st, r["dito"], r["avisos"][0]["quando_txt"], r["avisos"][0]["onde"]), (200, "Alarme às 07:00, segunda e quarta, em Alexa da Sala", "07:00 · segunda e quarta", "Alexa da Sala"))
        self.assertEqual([self.post("alarme", c)[0] for c in ({"onde": [], "hora": "7:00"}, {"onde": ["S1"], "hora": "x"}, {"onde": ["S1"], "hora": "7:00", "dias": [9]}, {"onde": ["S1"], "hora": "7:00", "dias": [True]})], [400] * 4)
        self.assertEqual(self.post("apagar-alarme", {"id": "a1"})[1]["avisos"], [])
        self.assertEqual(self.post("listas", {})[1], {"listas": []}, "sem o ResolvIA")
        with mock.patch.object(S, "_alexa_usar", return_value='{"listas": [{"id": "todo.casa", "nome": "Casa", "pendentes": 2}]}'):
            self.assertEqual(self.post("listas", {})[1], {"listas": [{"id": "todo.casa", "nome": "Casa"}]})
        self.assertEqual(self.post("audio", {"pcm": "???"})[0], 400)
        self.assertEqual(self.post("outra", {})[0], 404)
        cfg = lambda c: pedir_url(self.url + "/api/config", "POST", c, self.CAB)[0]
        self.assertEqual([cfg({"alexa_compras": True, "alexa_tarefas": "todo.casa"}), cfg({"alexa_tarefas": "x y"}), cfg({"alexa_compras": 1})], [200, 400, 400])
        e = json.loads(pedir_url(self.url + "/api/estado", cab=self.CAB)[1])["alexa"]
        self.assertEqual((e["ligada"], e["conta"], e["compras"], e["tarefas"]), (True, "Ana", True, "todo.casa"))
        self.assertEqual(self.post("sair", {})[1]["na_amazon"], True)
        self.assertEqual((S.ler_config()["alexa_compras"], S.ler_config()["alexa_tarefas"]), (False, ""))
        with mock.patch.object(self.c, "aparelhos", side_effect=alexa.PrecisaEntrar(alexa.ENTRAR_DE_NOVO)):
            st, r = pedir_url(self.url + "/api/alexa", cab=self.CAB)
            self.assertEqual((st, json.loads(r)["erro"]), (502, alexa.ENTRAR_DE_NOVO))
        with mock.patch.object(S.admin_only, "administra", return_value=False):
            self.assertEqual([self.post(r, {})[0] for r in ("comecar", "entrar", "sair", "listas")], [403] * 4)

    def test_a_porta_publica_e_o_endereco(self):
        S.salvar_config({"mcp": False, "endereco_mcp": "https://casa.exemplo.com"})
        self.assertEqual(S.endereco_publico(), "")
        S.salvar_config({"mcp": True})
        self.assertEqual(S.endereco_publico(), "https://casa.exemplo.com")
        hook = S.ThreadingHTTPServer(("127.0.0.1", 0), S.Webhook)
        threading.Thread(target=hook.serve_forever, daemon=True).start()
        self.addCleanup(hook.server_close)
        self.addCleanup(hook.shutdown)
        base, veio = f"http://127.0.0.1:{hook.server_address[1]}", []

        def amazon(url):
            with S.urllib.request.urlopen(base + url.removeprefix("https://casa.exemplo.com"), timeout=10) as r:
                veio.append((r.read(), r.headers["Content-Type"]))
        self.c.busca = amazon
        st, r = self.post("audio", {"pcm": base64.b64encode(b"\0\1" * X.TAXA).decode(), "onde": ["S1"]})
        self.assertEqual((st, r, veio), (200, {"dito": "Enviado: Alexa da Sala"}, [(b"ID3som", "audio/mpeg")]))
        self.assertEqual(pedir_url(base + "/alexa/naoexiste.mp3")[0], 404)

    def test_pela_conversa(self):
        # as ferramentas daqui só aparecem com algum app da casa ligado, e esta casa não tem nenhum
        p = mock.patch.object(S.APPS, "lista", lambda: [{"app": "economia", "nome": "EconomIA", "ferramentas": True, "assunto": "", "rota": ""}])
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(S.FERR, "_lidas", lambda: [])
        p.start()
        self.addCleanup(p.stop)
        f = lambda n: S.FERR.achar("correria_" + n)
        usa = lambda n, **a: S.FERR.usar(f(n), a, {"nome": "Ana"}, "CorrerIA")
        self.assertEqual((f("falar_na_alexa")["age"], f("alarme_na_alexa")["grava"]), (True, True))
        self.assertEqual(usa("falar_na_alexa", texto="Venham jantar", onde=["sala"])[0], "Enviado: Alexa da Sala")
        self.assertTrue(usa("falar_na_alexa", texto="x", onde=[])[1])
        with mock.patch.object(S, "datetime", wraps=datetime) as d:
            d.now.return_value = datetime(2026, 12, 28, 10, 0)
            self.assertEqual(usa("alarme_na_alexa", onde="sala", hora="7h")[0], "Alarme às 07:00, 29/12, em Alexa da Sala")
            self.assertEqual(usa("alarme_na_alexa", onde="sala", hora="06:30", repete=["sábado", "domingo"])[0], "Alarme às 06:30, fim de semana, em Alexa da Sala")
            self.assertEqual(usa("alarme_na_alexa", onde="sala", hora="06:30", dia="2026-12-31")[0], "Alarme às 06:30, 31/12, em Alexa da Sala")
        self.assertTrue(usa("alarme_na_alexa", onde="sala", hora="06:30", dia="amanhã")[1])
        t = usa("alexas")[0]
        self.assertIn("Alexa do Quarto (sem internet)", t)
        self.assertIn("- alarme: 06:30 · fim de semana, em Alexa da Sala (id a2)", t)
        self.assertEqual(usa("alarme_na_alexa", apagar="a2")[0], "Alarme apagado.")
        self.c.lig = False
        self.assertEqual([f(n) for n in ("alexas", "falar_na_alexa", "alarme_na_alexa")], [None] * 3)


class NaTela(Tela166):
    foto, cabe = CasaEmDia.foto, CasaEmDia.cabe

    def test_do_entrar_ao_alarme(self):
        c = Conta(False)
        for alvo, nome, v in ((S.ALEXA, "conta", c), (S.ALEXA, "converter", lambda p: b"ID3som"), (S, "endereco_publico", lambda: "https://casa.exemplo.com"), (S.ALEXA, "publico", lambda: "https://casa.exemplo.com")):
            p = mock.patch.object(alvo, nome, v)
            p.start()
            self.addCleanup(p.stop)
        real = S._alexa_usar
        p = mock.patch.object(S, "_alexa_usar", lambda a, n, g: '{"listas": [{"id": "todo.casa", "nome": "Casa"}, {"id": "todo.jardim", "nome": "Jardim"}]}' if a == "resolvia" else real(a, n, g))
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(S.APPS, "publicos", lambda: [{"app": a, "nome": n, "assunto": "", "versao": "9.9.9", "anexos": [], "conversa": True} for a, n in (("economia", "EconomIA"), ("resolvia", "ResolvIA"))])
        p.start()
        self.addCleanup(p.stop)
        self.abrir(largura=1440, altura=900)
        self.ir("opcoes")
        self.pg.click('[data-a="alexa-comecar"]')
        self.pg.click('[data-a="alexa-entrar"]')
        self.pg.wait_for_selector('#alexa-fim[aria-invalid="true"]')
        self.assertEqual(self.pg.get_attribute("#alexa .passos a", "rel"), "noopener noreferrer")
        self.pg.locator("#alexa").scroll_into_view_if_needed()
        self.foto("198-entrar-1440")
        self.pg.fill("#alexa-fim", "https://www.amazon.com/ap/maplanding?a=1&b=2")
        self.pg.click('[data-a="alexa-entrar"]')
        self.pg.wait_for_selector('[data-a="alexa-sair"]')
        self.pg.click('[data-a="alexa-tarefas"][data-v="todo.casa"]')
        self.pg.wait_for_selector('[data-a="alexa-tarefas"][data-v="todo.casa"][aria-checked="true"]')
        self.pg.click('[data-a="alexa-compras"]')
        self.pg.wait_for_selector('[data-a="alexa-compras"][aria-checked="true"]')
        self.assertEqual((S.ler_config()["alexa_tarefas"], S.ler_config()["alexa_compras"]), ("todo.casa", True))
        self.pg.evaluate("CORRERIA_TESTE.S.e.alexa.listas = { compras: 'O EconomIA não respondeu.' }; CORRERIA_TESTE.render()")
        self.pg.locator("#alexa").scroll_into_view_if_needed()
        self.foto("198-ligada-1440")
        self.ir("alexa")
        self.pg.wait_for_selector("#alexa-recado")
        self.pg.fill("#alexa-texto", "Ana & Beto, venham <jantar>")
        self.pg.click('[data-a="alexa-mandar"]')
        self.pg.wait_for_function("() => /Escolha uma Alexa/.test(document.querySelector('#toast').textContent)")
        self.pg.click('#alexa-onde [data-v="S1"]')
        self.assertEqual(self.pg.input_value("#alexa-texto"), "Ana & Beto, venham <jantar>")
        self.pg.click('[data-a="alexa-mandar"]')
        self.pg.wait_for_function("() => /Enviado: Alexa da Sala/.test(document.querySelector('#toast').textContent)")
        self.assertEqual((c.ditos, self.pg.input_value("#alexa-texto")), ([("falar", "Ana & Beto, venham <jantar>", ["S1"])], ""))
        self.pg.click('[data-a="alexa-novo"]')
        self.pg.click('#alexa-qual [data-v="S1"]')
        self.pg.click('[data-a="alexa-criar"]')
        self.pg.wait_for_selector('#alexa-hora[aria-invalid="true"]')
        self.pg.fill("#alexa-hora", "0700")
        self.pg.click('#alexa-dias [data-v="0"]')
        self.foto("198-alarme-1440")
        self.pg.click('[data-a="alexa-criar"]')
        self.pg.wait_for_selector("#alexa-alarmes li")
        self.assertIn("07:00 · segunda", self.pg.inner_text("#alexa-alarmes li"))
        for largura, tema in ((1440, "light"), (390, "light"), (320, "dark")):
            self.pg.set_viewport_size({"width": largura, "height": 900})
            self.pg.emulate_media(color_scheme=tema)
            self.pg.wait_for_timeout(150)
            self.cabe()
            self.foto(f"198-tela-{largura}")
        self.pg.click('[data-a="alexa-apagar"]')
        self.pg.wait_for_selector("#alexa-alarmes .vazio")
        self.pg.click("#toast button")
        self.pg.wait_for_selector("#alexa-alarmes li")
        # a gravação: um microfone de mentira, que devolve meio segundo
        c.busca = lambda url: S.ALEXA.audio(url.rsplit("/", 1)[1][:-4])
        self.pg.evaluate("""() => { const c = new AudioContext(), d = c.createMediaStreamDestination(), o = c.createOscillator(); o.connect(d); o.start();
          navigator.mediaDevices.getUserMedia = async () => d.stream; }""")
        self.pg.click('[data-a="alexa-gravar"]')
        self.pg.wait_for_selector('[data-a="alexa-parar"]')
        self.pg.wait_for_timeout(1200)
        self.foto("198-gravando-320")
        self.pg.click('[data-a="alexa-gravar"]')
        self.pg.wait_for_function("() => /Enviado: Alexa da Sala/.test(document.querySelector('#toast').textContent)")
        self.assertEqual(c.ditos[-1][0], "tocar")


del Base, Tela166, CasaEmDia
