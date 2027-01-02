"""Os fluxos pela API HTTP, com o servidor de verdade num processo, o Home Assistant falso (fake_ha.py) e as lojas falsas: Buscar e o andamento
(/api/busca), buscar itens, ler lista e encarte (POST + GET pelo id), IAs e Testar a IA, listas do HA e sincronizar, versões, exportar, mapa e
teste das lojas, lojas diretas, folhetos, uso da IA, Falar, PUT /api/ofertas, limites de tamanho, integrações (chaves nunca voltam) e o main."""
import base64
import http.client
import io
import json
import os
import socket
import subprocess
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile

from support import APP, CEP, HOUSE_STORES, FakeStores, category, clean, free_port, prod, server
from fake_ha import Err, FakeHA, state

PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\0" * 64).decode()


class Server(unittest.TestCase):
    """Lojas falsas + HA falso + o servidor do add-on num processo, uma vez por classe."""

    @classmethod
    def prepares(cls):
        pass

    @classmethod
    def setUpClass(cls):
        cls.stores = FakeStores().__enter__()
        cls.ha = FakeHA().__enter__()
        cls.stores.catalog["giassi"] = [prod("Coxinha da Asa de Frango Resfriada Kg", 21.90, "Açougue/Aves", "kg", 1),
                                        prod("Café Pilão Tradicional 500g", 19.90, "Mercearia/Café")]
        S, cls.folder, _ = server()
        cls.S = S
        S.write_json(S.SITE_STORES, HOUSE_STORES)  # o servidor de verdade lê do banco
        cls.prepares()
        cls.port = free_port()
        env = dict(os.environ, OFERTAS_DATA=cls.folder, OFERTAS_PORT=str(cls.port), OFERTAS_MEDIA=os.path.join(cls.folder, "media"), OFERTAS_SHARE=os.path.join(cls.folder, "share"),
                   OFERTAS_ALLOW_ALL="1", OFERTAS_ESPERA_COTA="0", OFERTAS_SYNC_SEG="3600", **cls.stores.env_services(), **cls.ha.env())
        cls.exit_ = open(os.path.join(cls.folder, "servidor.log"), "w")
        cls.proc = subprocess.Popen([sys.executable, os.path.join(APP, "server.py")], env=env, stdout=cls.exit_, stderr=subprocess.STDOUT)
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", cls.port), 0.2).close()
                break
            except OSError:
                time.sleep(0.1)
        else:
            raise RuntimeError("o servidor não subiu")

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(10)
        cls.exit_.close()
        cls.ha.__exit__()
        cls.stores.__exit__()
        clean(cls.folder)

    def asks(self, method, full_path, body=None, raw=None, hdr=None):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        h = dict({"Content-Type": "application/json"} if data is not None else {}, **(hdr or {}))
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{full_path}", data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                kind, d = r.headers.get("Content-Type", ""), r.read()
                self.hdr = r.headers
                return r.status, (json.loads(d) if kind.startswith("application/json") else d)
        except urllib.error.HTTPError as e:
            self.hdr = e.headers
            t = e.read()
            try:
                return e.code, json.loads(t)
            except ValueError:
                return e.code, t

    def config(self, **kw):
        st, d = self.asks("GET", "/api/estado")
        rev = int((d["config"] or {}).get("rev") or 0)
        cfg = dict({"cep": CEP, "raio_km": 2, "categorias": ["mercados"], "lista": []}, **kw)
        st, d = self.asks("PUT", "/api/config", dict(cfg, rev=rev))
        self.assertEqual(st, 200)
        return d["config"]

    def waits(self, full_path, cond, seconds=20):
        end = time.time() + seconds
        while time.time() < end:
            _st, d = self.asks("GET", full_path)
            if cond(d):
                return d
            time.sleep(0.05)
        self.fail(f"{full_path} não chegou lá: {d}")
        return None

    def size_only(self, method, full_path, dimension):
        """Manda só o cabeçalho com o tamanho (sem o corpo): o servidor recusa antes de ler."""
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.putrequest(method, full_path)
        c.putheader("Content-Type", "application/json")
        c.putheader("Content-Length", str(dimension))
        c.endheaders()
        r = c.getresponse()
        d = json.loads(r.read() or b"{}")
        c.close()
        return r.status, d


class Fetch(Server):
    def test_buscar_e_o_andamento(self):
        ha = self.ha
        self.asks("PUT", "/api/config", {"rev": 0, "categorias": ["mercados"], "lista": []})
        st, d = self.asks("POST", "/api/buscar")
        self.assertEqual((st, d), (400, {"erro": "Salve o CEP em Configurações › Casa antes de buscar."}))
        self.config(lista=[{"produto": "Coxinha da asa"}, {"produto": "Abacaxi"}], opcoes={"itens_sem_preco": False})
        release = threading.Event()

        def slowly(body):
            release.wait(15)
            return {"lojas": [{"rede": "Mercado Mar", "distancia_km": 1.5}], "lista": [{"item": 2, "precos": [{"rede": "Mercado Mar", "preco": 8.9}]}]}
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), slowly)
        st, d = self.asks("POST", "/api/buscar")
        self.assertEqual((st, d), (202, {"ok": True, "fila": False}))
        b = self.waits("/api/busca", lambda b: b.get("etapa") == "mercados")
        self.assertEqual((b["rodando"], b["atual"], b["total"], b["erro"]), (True, 1, 1, None), "o andamento enquanto a IA pensa")
        st, d = self.asks("POST", "/api/buscar")
        self.assertEqual((st, d), (202, {"ok": True, "fila": True}), "1.109.0: uma busca de cada vez; a outra espera na fila")
        st, d = self.asks("POST", "/api/lojas-mapa/atualizar", {})
        self.assertEqual(d, {"ok": False, "msg": "Espere a busca terminar."})
        st, e = self.asks("GET", "/api/estado")
        self.assertTrue(e["busca"]["rodando"])
        release.set()
        b = self.waits("/api/busca", lambda b: not b["rodando"] and not b["fila"])  # a da fila roda depois da primeira
        self.assertEqual((b["erro"], b["etapa"], b["chamadas_ia"]), (None, None, 1))
        self.assertTrue(b["terminou_em"])
        st, e = self.asks("GET", "/api/estado")
        item_list = {i["produto"]: i for i in e["ofertas"]["lista"]}
        self.assertEqual(item_list["Abacaxi"]["precos"], {"merc-mercado-mar": 8.9})
        self.assertEqual(self.S.total_value(item_list["Coxinha da asa"]["precos"]["merc-giassi"]), 21.9)
        self.assertEqual(e["uso_ia"]["hoje"]["chamadas"], 2, "a primeira e a que esperou na fila")

    def test_buscar_itens(self):
        ha = self.ha
        self.config(lista=[{"produto": "Café Pilão 500 g"}, {"produto": "Leite"}])
        st, d = self.asks("POST", "/api/buscar-itens", {"itens": ["Não está na lista", 3]})
        self.assertEqual((st, d), (400, {"erro": "Esse item não está na lista."}))
        n = len(ha.ai_calls)
        ha.ai_answers("os itens sem preço", {"lista": [{"item": 1, "precos": [{"rede": "Mercado Mar", "categoria": "mercados", "preco": 18.5}]}]})
        st, d = self.asks("POST", "/api/buscar-itens", {"itens": ["café pilão 500 G", "Café Pilão 500 g"]})
        self.assertEqual(st, 202)
        b = self.waits("/api/busca", lambda b: not b["rodando"])
        self.assertIsNone(b["erro"])
        self.assertEqual(len(ha.ai_calls), n + 1)
        self.assertIn("1) Café Pilão 500 g", ha.ai_calls[-1]["instructions"], "o nome como está na lista, uma vez")
        self.assertNotIn("Leite", ha.ai_calls[-1]["instructions"])

    def test_ia_desligada_e_cota(self):
        self.config(lista=[{"produto": "Café Pilão 500 g"}], usar_ia=False)
        st, d = self.asks("POST", "/api/ler-lista", {"texto": "leite"})
        self.assertEqual((st, d["erro"]), (400, self.S.AI_DISABLED))
        st, d = self.asks("POST", "/api/ler-encarte", {"imagens": [PNG], "loja": "X"})
        self.assertEqual(st, 400)
        st, d = self.asks("POST", "/api/voz", raw=b"\0" * 32000)
        self.assertEqual((st, d["erro"]), (400, self.S.AI_DISABLED))
        self.config(lista=[{"produto": "Abacaxi"}], opcoes={"itens_sem_preco": False})
        self.ha.ai_rules.insert(0, {"quando": ("Pesquisar preços", "de supermercados, hipermercados"), "resp": Err(429, "quota"), "vezes": 2})
        self.asks("POST", "/api/buscar")
        b = self.waits("/api/busca", lambda b: not b["rodando"])
        self.assertIn("A IA chegou ao limite de uso por agora. Tente de novo mais tarde.", b["erro"])

    def test_limpar_preco_item(self):
        S = self.S
        S.write_json(S.OFFERS, {
            "categorias": [],
            "lista": [
                {"produto": "Sabão Azul 1 kg", "precos": {"merc-mercado-sol": 19.9}},
                {"produto": "Arroz 5 kg", "precos": {"merc-mercado-sol": 24.9}},
            ],
            "relatorio": {"sem_preco": ["Sabão Azul 1 kg"], "sugestoes": {"Sabão Azul 1 kg": "Sabão Azul"}},
        })
        S.write_json(S.SEARCHED_ONES, {"sabao azul 1 kg": {"em": "2026-12-17", "lojas": ["Mercado Sol"]}, "arroz 5 kg": {"em": "2026-12-17"}})
        S.write_json(S.SIMILAR, {"sabao azul 1 kg": ["Mercado Sol"]})
        st, d = self.asks("POST", "/api/limpar-preco", {"produto": "   "})
        self.assertEqual(st, 400)
        st, d = self.asks("POST", "/api/limpar-preco", {"produto": "Sabão Azul 1 kg"})
        self.assertEqual((st, d["ok"], d["produto"]), (200, True, "Sabão Azul 1 kg"))
        of = S.read_json(S.OFFERS)
        self.assertEqual([i["produto"] for i in of["lista"]], ["Arroz 5 kg"])
        self.assertEqual(of["relatorio"]["sem_preco"], [])
        self.assertEqual(of["relatorio"]["sugestoes"], {})
        self.assertNotIn("sabao azul 1 kg", S.read_json(S.SEARCHED_ONES))
        self.assertIn("arroz 5 kg", S.read_json(S.SEARCHED_ONES))
        self.assertNotIn("sabao azul 1 kg", S.read_json(S.SIMILAR))


class ReadWithAI(Server):
    def test_ler_lista_pelo_id(self):
        ha = self.ha
        self.config(lista=[{"produto": "Leite integral"}])
        st, d = self.asks("POST", "/api/ler-lista", {"texto": "   "})
        self.assertEqual((st, d), (400, {"erro": "Escolha uma foto ou cole o texto da mensagem."}))
        ha.ai_answers("foto ou mensagem", {"itens": [{"produto": "leite integral"}, {"produto": "Pão francês", "quantidade": "6"}]})
        st, d = self.asks("POST", "/api/ler-lista", {"texto": "leite integral e 6 pães", "imagens": [PNG]})
        self.assertEqual(st, 202)
        job = d["id"]
        r = self.waits("/api/ler-lista?id=" + job, lambda r: r["status"] != "lendo")
        self.assertEqual(r, {"status": "pronto", "itens": [{"produto": "Leite integral", "ja_na_lista": True},
                                                           {"produto": "Pão francês", "ja_na_lista": False, "quantidade": "6"}], "erro": None, "partes": [1, 1]})
        st, d = self.asks("GET", "/api/ler-lista?id=nao-existe")
        self.assertEqual((st, d), (404, {"erro": "Leitura não encontrada."}))
        self.assertEqual(os.listdir(os.path.join(self.folder, "media", "economia")), [], "a foto sai da pasta de mídia")

    def test_ler_encarte(self):
        ha = self.ha
        self.config(lista=[{"produto": "Café Pilão 500 g"}])
        st, d = self.asks("POST", "/api/ler-encarte", {"imagens": [PNG]})
        self.assertEqual((st, d), (400, {"erro": "Escolha as fotos do encarte e diga de qual loja é."}))
        ha.ai_answers(("Ler os encartes", "Mercado Solaris"), {"ofertas": [{"produto": "Café Pilão 500 g", "preco": 15.98}],
                                                  "lista": [{"item": 1, "precos": [{"preco": 15.98}]}]})
        st, d = self.asks("POST", "/api/ler-encarte", {"imagens": [PNG], "loja": "Mercado Solaris", "categoria": "mercados"})
        self.assertEqual(st, 202)
        r = self.waits("/api/ler-lista?id=" + d["id"], lambda r: r["status"] != "lendo")
        self.assertEqual((r["status"], r["loja"], r["ofertas"], r["precos"]), ("pronto", "Mercado Solaris", 1, ["Café Pilão 500 g"]))
        st, e = self.asks("GET", "/api/estado")
        coffee = next(i for i in e["ofertas"]["lista"] if i["produto"] == "Café Pilão 500 g")
        self.assertEqual(coffee["precos"]["merc-mercado-solaris"], 15.98)


class AisAndLists(Server):
    @classmethod
    def prepares(cls):
        cls.ha.task_ai("ai_task.claude", "Claude")
        cls.ha.agent("conversation.gemini", "Gemini")
        cls.ha.item_list("todo.compras", "Compras")
        cls.ha.item("todo.compras", "Pão francês")

    def test_ias_e_testar(self):
        ha = self.ha
        self.config()
        st, d = self.asks("GET", "/api/ias")
        self.assertEqual(d, {"tarefas": [{"id": "ai_task.claude", "nome": "Claude", "anexos": True}], "agentes": [{"id": "conversation.gemini", "nome": "Gemini"}]})
        ha.ai_answers("Testar a IA", {"busca": True, "exemplo": "Mercado Sol R$ 19,90", "fonte": "https://mercadosol.exemplo/cafe"})
        st, d = self.asks("POST", "/api/testar-ia", {"uso": "busca"})
        self.assertEqual(d, {"ok": True, "msg": "Pronta para buscar ofertas. Exemplo: Mercado Sol R$ 19,90"})
        self.config(ia={"fotos": "ai_task.claude"})
        st, d = self.asks("POST", "/api/testar-ia", {"uso": "fotos"})
        self.assertEqual(d, {"ok": True, "msg": "Pronta para ler fotos."})
        st, u = self.asks("GET", "/api/uso-ia")
        self.assertEqual((u["hoje"]["chamadas"], u["hoje"]["tipos"]), (1, {"teste": 1}))
        ha.token, before = "outra", ha.token
        try:
            st, d = self.asks("GET", "/api/ias")
            self.assertEqual((st, d), (502, {"erro": "O Home Assistant recusou o pedido. Tente de novo.", "tarefas": [], "agentes": []}))
            st, d = self.asks("GET", "/api/todos")
            self.assertEqual((st, d), (502, {"erro": "O Home Assistant recusou o pedido. Tente de novo."}))
            with open(os.path.join(self.folder, "servidor.log"), encoding="utf-8", errors="replace") as f:
                rows = [x.strip() for x in f if "erro 401" in x]
            self.assertEqual(len(rows), 1, f"1.144.0: o código fica no Registro, uma vez ({rows})")
            self.assertTrue(rows[0].endswith("Home Assistant: GET /states: erro 401"), rows)
        finally:
            ha.token = before

    def test_listas_e_sincronizar_com_a_revisao(self):
        st, d = self.asks("GET", "/api/todos")
        self.assertEqual(d, {"listas": [{"id": "todo.compras", "nome": "Compras"}]})
        cfg = self.config(lista=[{"produto": "Leite", "compras": []}], sync={"ativo": True, "entidade": "todo.compras"})
        rev_panel = cfg["rev"]
        st, d = self.asks("POST", "/api/sincronizar-lista")
        self.assertEqual(d["sync"]["chegaram"], 1)
        self.assertEqual(d["rev"], rev_panel + 1, "o pão do HA entrou e a revisão subiu")
        # o painel salva com a revisão antiga (sem o pão): recebe o que veio do HA, junta e manda de novo
        st, d = self.asks("PUT", "/api/config", {"rev": rev_panel, "cep": CEP, "lista": [{"produto": "Leite", "compras": []}, {"produto": "Ovos"}],
                                                 "sync": {"ativo": True, "entidade": "todo.compras"}})
        self.assertEqual((st, [i["produto"] for i in d["config"]["lista"]]), (409, ["Leite", "Pão francês"]))
        st, d = self.asks("PUT", "/api/config", dict(d["config"], lista=[*d["config"]["lista"], {"produto": "Ovos"}]))
        self.assertEqual((st, [i["produto"] for i in d["config"]["lista"]]), (200, ["Leite", "Pão francês", "Ovos"]))
        self.asks("POST", "/api/sincronizar-lista")
        self.assertIn("Ovos", [i["summary"] for i in self.ha.all_items["todo.compras"]], "o item novo do painel vai para o HA")
        self.ha.token, before = "outra", self.ha.token
        try:
            _st, d = self.asks("POST", "/api/sincronizar-lista")
            self.assertEqual(d["sync"]["erro"], "O Home Assistant recusou o pedido. Tente de novo.")
        finally:
            self.ha.token = before

    def test_usuario_do_ingress_nao_sai_do_add_on(self):
        st, e = self.asks("GET", "/api/estado", hdr={"X-Remote-User-Display-Name": "Davi", "X-Remote-User-Name": "davi.souza@exemplo.com.br"})
        self.assertEqual(e["usuario"], "Davi")
        _st, e = self.asks("GET", "/api/estado", hdr={"X-Remote-User-Name": "davi"})
        self.assertEqual(e["usuario"], "davi")
        # o Ingress manda em UTF-8, e o http.server lê como latin-1: «JosÃ©» no Olá e em quem ensinou a Memória da IA
        accented = {"X-Remote-User-Display-Name": "José".encode().decode("latin-1")}
        self.assertEqual(self.asks("GET", "/api/estado", hdr=accented)[1]["usuario"], "José")
        st, m = self.asks("POST", "/api/memoria-ia", {"acao": "nova", "texto": "O café é sempre o da marca azul"}, hdr=accented)
        self.assertEqual((st, m["lista"][-1]["quem"]), (200, "José"))
        self.asks("POST", "/api/sincronizar-lista", hdr={"X-Remote-User-Name": "davi.souza@exemplo.com.br"})
        self.assertNotIn("@exemplo.com.br", self.ha.all_that_arrived())


class Data(Server):
    def test_versoes(self):
        self.config(lista=[{"produto": "A"}, {"produto": "B"}])
        st, d = self.asks("POST", "/api/versoes/guardar", {"motivo": "importar"})
        name = d["nome"]
        self.assertRegex(name, r"^config-\d{8}-\d{6}-importar\.json$")
        self.config(lista=[])
        st, d = self.asks("GET", "/api/versoes")
        v = next(x for x in d["versoes"] if x["nome"] == name)
        self.assertEqual((v["motivo"], v["itens"], v["cep"]), ("antes de importar", 2, CEP))
        st, d = self.asks("POST", "/api/versoes/restaurar", {"nome": name})
        self.assertEqual([i["produto"] for i in d["config"]["lista"]], ["A", "B"])
        st, d = self.asks("POST", "/api/versoes/restaurar", {"nome": "../segredos.json"})
        self.assertEqual((st, d), (400, {"erro": "Versão não encontrada."}))
        st, d = self.asks("POST", "/api/versoes/restaurar", {"nome": "config-20200101-000000-auto.json"})
        self.assertEqual(st, 400)

    def test_exportar(self):
        self.config(lista=[{"produto": "Leite", "compras": ["2026-10-01", "2026-10-11"]}])
        self.asks("PUT", "/api/ofertas", {"gerado_em": "2026-11-01T10:00:00", "categorias": [category("mercados", [("merc-mercado-sol", "Mercado Sol", 1.0)])],
                                          "lista": [{"produto": "Leite", "precos": {"merc-mercado-sol": 4.89}}]})
        st, d = self.asks("GET", "/api/exportar/lista.json")
        self.assertRegex(self.hdr["Content-Disposition"], r'attachment; filename="economia-minha-lista-\d{4}-\d\d-\d\d\.json"')
        self.assertEqual((d["app"], d["ultima_busca"], d["lista"][0]["compra_a_cada_dias"]), ("EconomIA", "2026-11-01T10:00:00", 10))
        st, x = self.asks("GET", "/api/exportar/lista.xlsx")
        self.assertIn("spreadsheetml", self.hdr["Content-Type"])
        sheet = zipfile.ZipFile(io.BytesIO(x)).read("xl/worksheets/sheet1.xml").decode()
        self.assertIn("Leite", sheet)
        self.assertIn("11/10/2026", sheet)
        _st, o = self.asks("GET", "/api/exportar/ofertas.json")
        self.assertEqual(o["lista"][0]["precos"], {"merc-mercado-sol": 4.89})
        self.assertIn("economia-ofertas-", self.hdr["Content-Disposition"])

    def test_put_ofertas_e_limites(self):
        st, d = self.asks("PUT", "/api/ofertas", {"lista": []})
        self.assertEqual((st, d), (400, {"erro": "Faltou a lista de categorias."}))
        st, d = self.asks("PUT", "/api/nao-existe", {"x": 1})
        self.assertEqual(st, 404)
        st, d = self.asks("POST", "/api/nao-existe", {"x": 1})
        self.assertEqual(st, 404)
        self.assertEqual(self.size_only("PUT", "/api/config", 16 * 1024 * 1024 + 1), (413, {"erro": "O pedido é grande demais."}))
        self.assertEqual(self.size_only("POST", "/api/ler-lista", 64 * 1024 * 1024 + 1)[0], 413, "fotos: todas de uma vez, até 64 MB")
        self.assertEqual(self.size_only("POST", "/api/voz", self.S.voice_input.MAX_BYTES + 4097), (413, {"erro": "Fale até 5 minutos de cada vez."}))
        st, d = self.asks("PUT", "/api/config", raw=b"x" * 1000)
        self.assertEqual((st, d), (400, {"erro": "Conteúdo inválido."}))
        # a revisão de agora
        rev = int((self.asks("GET", "/api/estado")[1]["config"] or {}).get("rev") or 0)
        big = {"rev": rev, "cep": CEP, "lista": [], "nota": "x" * (3 * 1024 * 1024)}
        st, d = self.asks("PUT", "/api/config", big)
        self.assertEqual(st, 200, "uma casa de muitos anos passa dos 2 MB")


class MapAndSources(Server):
    @classmethod
    def prepares(cls):
        b = cls.stores.base
        cls.stores.route_list["/overpass"] = lambda p: {"elements": [
            {"type": "node", "lat": -23.5045, "lon": -46.65, "tags": {"name": "Farmácia Bem Estar", "amenity": "pharmacy", "website": b + "/lenta/"}},
            {"type": "node", "lat": -23.509, "lon": -46.65, "tags": {"name": "Mercado Solaris", "shop": "supermarket"}}]}
        cls.release = threading.Event()
        cls.stores.route_list["/lenta/robots.txt"] = lambda p: (cls.release.wait(20), (404, "", "text/plain"))[1]

    def test_encontrar_lojas_e_o_teste(self):
        self.config(categorias=["farmacias", "mercados"], usar_ia=False, lojas_em_dia=False)  # senão o app pode começar sozinho antes do botão
        st, d = self.asks("POST", "/api/lojas-mapa/atualizar", {"raio_km": 2})
        self.assertIn(d["msg"], ("Achei 1 farmácias e 1 mercados até 2 km (OpenStreetMap).", "Achei 1 mercados e 1 farmácia até 2 km (OpenStreetMap)."))
        self.assertEqual(d["lojas"], {"farmacias": 1, "mercados": 1})
        st, m = self.asks("GET", "/api/lojas-mapa")
        self.assertEqual(m["fontes"], ["OpenStreetMap"])
        self.assertEqual({c: [l["nome"] for l in v] for c, v in m["lojas"].items()}, {"farmacias": ["Farmácia Bem Estar"], "mercados": ["Mercado Solaris"]})
        self.waits("/api/lojas-mapa/teste", lambda t: t["rodando"])  # parado no site da Farmácia Bem Estar, que demora
        st, d = self.asks("POST", "/api/lojas-mapa/atualizar", {})
        self.assertEqual(d["msg"], "Estou testando as lojas. Espere terminar.")
        st, d = self.asks("POST", "/api/lojas-mapa/testar-loja", {"categoria": "mercados", "rede": "merc-mercado-solaris"})
        self.assertEqual((st, d), (409, {"ok": False, "msg": "Já tem um teste rodando. Espere ele terminar."}))
        self.release.set()
        t = self.waits("/api/lojas-mapa/teste", lambda t: not t["rodando"])
        self.assertEqual((t["total"], t["atual"]), (2, 2))
        self.assertTrue(t["resumo"].startswith("Testei 2 lojas"), t["resumo"])
        st, d = self.asks("POST", "/api/lojas-mapa/testar-loja", {"categoria": "brinquedos", "rede": "x"})
        self.assertEqual((st, d), (400, {"ok": False, "msg": "Loja inválida."}))
        st, d = self.asks("POST", "/api/lojas-mapa/testar-loja", {"categoria": "mercados", "rede": "merc-mercado-solaris"})
        self.assertEqual((st, d), (200, {"ok": True}))
        self.waits("/api/lojas-mapa/teste", lambda t: not t["rodando"] and (t["resumo"] or "").startswith("Mercado Solaris"))
        st, e = self.asks("GET", "/api/estado")
        solaris = next(l for c in e["ofertas"]["categorias"] for l in c["lojas"] if l["rede"] == "merc-mercado-solaris")
        self.assertEqual(solaris["preco_fonte"]["como"], "nenhum")

    def test_lojas_diretas_e_folhetos(self):
        self.config(lojas={"adicionar": [{"nome": "Mercado Solaris", "categoria": "mercados"}]})
        st, d = self.asks("GET", "/api/lojas-diretas")
        ids = {x["id"]: x for x in d["lojas"]}
        self.assertEqual((ids["giassi"]["atende"], ids["angeloni"]["atende"]), (True, True))
        _st, d = self.asks("GET", "/api/folhetos")
        self.assertEqual(d["lojas"][0], {"nome": "Mercado Solaris", "categoria": "mercados", "status": None}, "a cadastrada primeiro, ainda sem leitura")


class Integrations(Server):
    @classmethod
    def prepares(cls):
        cls.stores.route_list["/google/nearby"] = lambda p: {"places": [{"id": "1", "displayName": {"text": "Farmácia Bem Estar"}, "types": ["pharmacy"],
                                                                   "location": {"latitude": -23.5045, "longitude": -46.65}}]}
        cls.stores.route_list["/brave"] = lambda p: {"web": {"results": [{"url": "https://www.mercadosol.exemplo", "title": "Mercado Sol"}]}}
        cls.stores.route_list["/graph/me/accounts"] = lambda p: {"data": [{"instagram_business_account": {"id": "99", "username": "casa"}}]}
        cls.stores.route_list["/graph/99"] = lambda p: {"business_discovery": {"username": "instagram"}}
        cls.stores.route_list["/graph/debug_token"] = lambda p: {"data": {"expires_at": 0}}

    def test_chaves_testadas_e_nunca_devolvidas(self):
        for body in ({"google": {"key": " chave-google-secreta "}}, {"brave": {"key": "chave-brave-secreta"}},
                      {"instagram": {"token": "EAAG-token-secreto"}}):
            st, d = self.asks("PUT", "/api/integracoes", body)
            self.assertEqual(st, 200)
        st, d = self.asks("GET", "/api/integracoes")
        self.assertEqual((d["google"], d["brave"], d["instagram"]), ({"tem_chave": True, "lojas_gratis": 1000, "limites": self.S.google_quota.for_screen()}, {"tem_chave": True}, {"tem_chave": True, "usuario": None}))
        for serv, msg in (("google", "Pronta: 1 farmácia a até 1 km, a mais perto é Farmácia Bem Estar (0,5 km)."),
                          ("brave", "Pronta: o EconomIA procura o site das lojas que o mapa não traz."),
                          ("instagram", "Pronta: conta @casa. Consigo ler os posts das contas comerciais das lojas. A chave não vence.")):
            st, d = self.asks("POST", "/api/integracoes/testar", {"servico": serv})
            self.assertEqual((d["ok"], d["msg"]), (True, msg), serv)
            if serv in ("google", "brave"):
                self.assertIn("cota", d, serv)
        g = self.stores.requests_of("/google/nearby")[-1]
        self.assertEqual(g[2]["X-Goog-Api-Key"], "chave-google-secreta", "sem os espaços colados")
        st, d = self.asks("GET", "/api/integracoes")
        self.assertEqual(d["instagram"]["usuario"], "casa")
        st, e = self.asks("GET", "/api/estado")
        everything = json.dumps([d, e])
        for secret in ("chave-google-secreta", "chave-brave-secreta", "EAAG-token-secreto"):
            self.assertNotIn(secret, everything)
            self.assertNotIn(secret, self.ha.all_that_arrived(), "nem para o Home Assistant")
        st, d = self.asks("POST", "/api/integracoes/testar", raw=b"[]")
        self.assertEqual(d, {"ok": False, "msg": "Falta o App ID e a senha da Shopee em Mais › Configurações › Integrações › Mais fontes de preço."}, "sem serviço: a Shopee")
        for body in ({"google": None}, {"brave": None}, {"instagram": None}):
            self.asks("PUT", "/api/integracoes", body)
        st, d = self.asks("GET", "/api/integracoes")
        self.assertEqual((d["google"], d["brave"], d["instagram"]["tem_chave"]), ({"tem_chave": False, "lojas_gratis": 1000}, {"tem_chave": False}, False))


class Speak(Server):
    @classmethod
    def prepares(cls):
        cls.ha.states["stt.home_assistant_cloud"] = state("stt.home_assistant_cloud", "unknown", friendly_name="Home Assistant Cloud")
        cls.ha.pipelines = {"pipelines": [{"id": "p1", "name": "Casa", "stt_engine": "stt.home_assistant_cloud", "stt_language": "pt-BR"}],
                            "preferred_pipeline": "p1"}

    def test_status_e_audio(self):
        self.config()
        st, d = self.asks("GET", "/api/voz/status")
        self.assertEqual((d["pronta"], d["usando"], d["opcoes"]), (True, "stt.home_assistant_cloud", [{"id": "stt.home_assistant_cloud", "nome": "Home Assistant Cloud",
                                                                                                    "preferido": True}]))
        st, d = self.asks("POST", "/api/voz", raw=b"\0\1" * 16000, hdr={"Content-Type": "application/octet-stream"})
        self.assertEqual((st, d), (200, {"texto": "leite integral e café", "nome": "Home Assistant Cloud"}))
        st, d = self.asks("POST", "/api/voz", raw=b"\0" * 100)
        self.assertEqual((st, d), (400, {"erro": "Não ouvi nada. Toque no microfone e fale."}))
        st, d = self.asks("POST", "/api/voz", raw=b"")
        self.assertEqual(st, 413)


class Main(unittest.TestCase):
    def test_main_no_mesmo_processo(self):
        """main: cria a pasta de dados, liga a sincronização e serve o painel na porta de OFERTAS_PORT."""
        port = free_port()
        S, folder, msgs = server({"OFERTAS_PORT": str(port), "OFERTAS_SYNC_SEG": "3600"})
        try:
            S.DATA = os.path.join(folder, "nova")
            threading.Thread(target=S.main, daemon=True).start()
            for _ in range(100):
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/saude", timeout=2) as r:
                        self.assertEqual(json.loads(r.read()), {"ok": True})
                    break
                except OSError:
                    time.sleep(0.05)
            else:
                self.fail("o painel não subiu")
            self.assertTrue(os.path.isdir(S.DATA))
            self.assertIn("chave do Home Assistant: AUSENTE (a busca e a lista do HA não vão funcionar)", msgs)
            self.assertIn(f"painel no ar na porta {port}; dados em {S.DATA}", msgs)
        finally:
            clean(folder)


if __name__ == "__main__":
    unittest.main()
