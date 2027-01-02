"""O Escolher a marca.

e, perguntado se dava para marcar ali mesmo, "Sim". O item sem marca (generic_item) abre a janela; a busca vai na fila e guarda os produtos de cada
loja com busca no site, um por linha, com o menor preço e o preço por litro; os amados do InventarIA vêm primeiro, os odiados por último; escolher
uma linha põe os preços dela com o nome do produto; o amar e o odiar gravam no InventarIA (POST /api/integracao/gostos, 1.179.3). Produtos e marcas
inventados (Vaca Feliz, Campo Verde, Serra Azul, Doce Lar); as lojas são as falsas (apoio.LojasFalsas)."""
import json
import os
import re
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from support import Scenario, prod, ean13
from test_api_flows import Server

EAN_COW = ean13("789100000001")
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 200

READY_ONE = """# Hortifrúti
Banana prata
Banana nanica
Feijão-verde
Tomate
# Padaria
Pão francês
Pão de forma
# Frios e laticínios
Leite integral
Queijo prato
# Limpeza
Sabão em pó
# Marcas · Laticínios
Leite Vaca Feliz
Pão de forma Nuvem Branca
# Marcas · Higiene
Banana Sol Praia
"""


def with_photo(p, url):
    p["items"][0]["images"] = [{"imageUrl": url}]
    return p


class InventariaGostos:
    """O InventarIA de mentira com os gostos: o GET /api/integracao/consumiveis e o POST /api/integracao/gostos (a chave,
    o tipo, o gosto; tirar e repetir), como o 1.179.3."""

    def __init__(self):
        owner = self
        self.loved, self.disliked, self.requests, self.status, self.is_enabled = [], [], [], 200, True

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, st, body):
                d = json.dumps(body).encode()
                self.send_response(st)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(d)))
                self.end_headers()
                self.wfile.write(d)

            def do_GET(self):
                self._send(200, {"versao": "1.179.3", "ligado": True, "consumiveis": [], "gostos": [],
                                  "odiados": owner.disliked, "amados": owner.loved})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                owner.requests.append({"caminho": self.path, "corpo": body, "chave": self.headers.get("Authorization")})
                if self.headers.get("Authorization") != "Bearer chave-do-inventaria":
                    return self._send(401, {"error": "Chave inválida."})
                if owner.status != 200:
                    return self._send(owner.status, {"error": "Ligue Usar consumíveis no InventarIA." if owner.status == 409 else "x"})
                same = lambda o: o["nome"].lower() == body["nome"].lower() and o["tipo"] == body["tipo"]  # noqa: E731
                before = next(({"gosto": g, **{k: o[k] for k in ("porque", "at", "by") if k in o}}
                              for g, item_list in (("amei", owner.loved), ("odiei", owner.disliked)) for o in item_list if same(o)), {"gosto": ""})
                owner.loved[:] = [o for o in owner.loved if not same(o)]
                owner.disliked[:] = [o for o in owner.disliked if not same(o)]
                if body["gosto"]:
                    (owner.loved if body["gosto"] == "amei" else owner.disliked).append(
                        {"tipo": body["tipo"], "nome": body["nome"], "by": "EconomIA", **({"porque": body["porque"]} if body.get("porque") else {})})
                self._send(200, {"nome": body["nome"], "tipo": body["tipo"], "gosto": body["gosto"], "antes": before,
                                  "mudou": before["gosto"] != body["gosto"], "versao": "1.179.3"})
                return None

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def turns_on(self, S, url=None, key="chave-do-inventaria"):
        folder = os.path.join(S.SHARE_HOME, "inventario")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"url": url or f"http://127.0.0.1:{self.http.server_address[1]}", "chave": key}, f)

    def closes(self):
        self.http.shutdown()
        self.http.server_close()


class Base(Scenario):
    def setUp(self):
        super().setUp()
        b = self.stores.base
        self.stores.catalog["giassi"] = [
            with_photo(prod("Leite Integral Vaca Feliz 1L", 4.79, "Laticínios/Leite", ean=EAN_COW, brand="Vaca Feliz"), b + "/giassi/arquivos/ids/5501/leite.jpg"),
            prod("Leite Desnatado Campo Verde 1L", 5.29, "Laticínios/Leite", brand="Campo Verde"),
            prod("Leite Integral Serra Azul 1L", 4.49, "Laticínios/Leite", brand="Serra Azul"),
            prod("Leite Integral Serra Azul 6x1L", 25.90, "Laticínios/Leite", brand="Serra Azul", link="/leite-serra-azul-6/p", unit="un"),
        ]
        self.stores.catalog["angeloni"] = [prod("Leite Integral Vaca Feliz 1L", 4.59, "Laticínios/Leite", ean=EAN_COW, brand="Vaca Feliz",
                                                link="/leite-vaca-feliz-ang/p")]
        self.stores.pages["/giassi/arquivos/ids/5501-120-120/leite.jpg"] = (200, JPEG, "image/jpeg")
        self.config(lista=[{"produto": "Leite"}], usar_ia=False, repor={"inventario": True})
        self.addCleanup(self.S.QUEUE.clear)
        self.inv = InventariaGostos()
        self.inv.turns_on(self.S)
        self.addCleanup(self.inv.closes)

    def search(self, name="Leite"):
        S = self.S
        r = S.request_brands(name)
        self.assertIn(r["estado"], ("buscando", "fila", "pronto"))
        return self.waits(lambda: (lambda m: m if m["estado"] == "pronto" else None)(S.item_brands(name)), 15)


class GenericItem(Scenario):
    def setUp(self):
        super().setUp()
        f = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
        f.write(READY_ONE)
        f.close()
        self.addCleanup(os.unlink, f.name)
        self.S.ITEMS_FILE = f.name

    def test_a_regra_do_item_sem_marca(self):
        S = self.S
        S.learn_names([], ["Campo Verde", "Serra", "Leite"])
        ok = {"Leite": True, "leite 1 L": True, "Feijão": True, "Sabão em pó": True, "Leite integral": True, "Pão de forma": True,
              "Leite Vaca Feliz": False,  # «vaca», «feliz»: palavras das linhas de marca da lista pronta
              "Leite Campo Verde": False,  # a marca de duas palavras que as lojas mostraram
              "Leite Serra": False,  # a marca de uma palavra (que não é de item comum)
              "Banana": False, "Tomate": False,  # a granel (Hortifrúti), mesmo com o protetor «Banana Sol Praia» nas marcas
              "Pão francês": False,  # da Padaria, sem linha de marca
              "Leite Integral Zero Lactose Extra": False, "1 kg": False}  # mais de 3 palavras; nenhuma
        self.assertEqual({n: S.generic_item(n) for n in ok}, ok)
        cfg = {"lista": [{"produto": "Leite", "ean": EAN_COW}]}
        self.assertFalse(S.generic_item("Leite", cfg), "posto pelo código de barras: é aquele produto")
        self.assertTrue(S.generic_item("Leite", {"lista": [{"produto": "Leite"}]}))

    def test_sem_a_lista_pronta(self):
        self.S.ITEMS_FILE = os.path.join(self.folder, "nao-existe.txt")
        self.assertTrue(self.S.generic_item("Leite"))


class Search(Base):
    def test_as_marcas_de_cada_loja_numa_linha_com_o_menor_preco(self):
        S = self.S
        m = self.search()
        self.assertEqual((m["item"], m["parecido"], sorted(m["lojas"]), m["gostos"]), ("Leite", False, ["Angeloni", "Giassi"], True))
        names = [l["nome"] for l in m["linhas"]]
        self.assertEqual(names, ["Leite Integral Serra Azul 6x1L", "Leite Integral Serra Azul 1L", "Leite Integral Vaca Feliz 1L", "Leite Desnatado Campo Verde 1L"],
                         "do mais barato por litro para o mais caro")
        cow = m["linhas"][2]
        self.assertEqual((cow["preco"], cow["loja"], cow["lojas"], cow["marca"], cow["unidade"], cow["por_unidade"]),
                         (4.59, "Angeloni", 2, "Vaca Feliz", "L", 4.59), "o mesmo produto (o código de barras) nas duas lojas: uma linha")
        self.assertNotIn("ean", cow)
        self.assertRegex(cow["foto"], r"^[0-9a-f]{16}$")
        self.assertNotIn("foto", m["linhas"][0], "sem foto na loja, sem foto")
        self.assertIn("marcas de Leite: 4 produto(s) em 2 loja(s)", self.log)
        package = m["linhas"][0]
        self.assertEqual((package["preco"], package["quantidade"], package["por_unidade"]), (25.9, 6, 4.32), "o pacote, pelo litro")
        self.assertEqual(S.search_state()["tipo"], "marcas")
        # fresca: abrir de novo não busca de novo; o Buscar de novo busca
        self.assertEqual(S.request_brands("Leite")["estado"], "pronto")
        self.assertFalse(S.QUEUE)
        S.request_brands("Leite", once_more=True)
        self.waits(lambda: S.item_brands("Leite")["estado"] == "pronto", 15)

    def test_a_foto_pela_rota_daqui_so_na_memoria(self):
        S = self.S
        m = self.search()
        fid = m["linhas"][2]["foto"]
        self.assertEqual(S.brand_photo(fid), (JPEG, "image/jpeg"))
        self.stores.pages.clear()
        self.assertEqual(S.brand_photo(fid), (JPEG, "image/jpeg"), "a segunda vez, da memória")
        self.assertIsNone(S.brand_photo("../../etc"), "só o id")
        self.assertIsNone(S.brand_photo("0" * 16), "só o endereço que a loja deu na busca guardada")
        self.assertFalse(any(n.endswith((".jpg", ".png", ".webp")) for _, _, fs in os.walk(self.folder) for n in fs), "nada no disco")
        # a loja manda outra coisa no lugar da foto, ou nem responde
        S.BRAND_PHOTOS.clear()
        self.stores.pages["/giassi/arquivos/ids/5501-120-120/leite.jpg"] = (200, b"<html>", "text/html")
        self.assertIsNone(S.brand_photo(fid))
        self.stores.pages.clear()
        self.assertIsNone(S.brand_photo(fid))
        S.BRAND_PHOTOS_MAX = 1
        S.BRAND_PHOTOS.update({"a" * 16: (b"x", "image/png")})
        self.stores.pages["/giassi/arquivos/ids/5501-120-120/leite.jpg"] = (200, JPEG, "image/jpeg")
        self.assertEqual(S.brand_photo(fid)[0], JPEG)
        self.assertEqual(list(S.BRAND_PHOTOS), [fid], "cheia, a mais velha sai")
        # CDN VTEX mandando WebP com Content-Type image/jpeg e fallback para a URL original quando -120-120/ falha
        S.BRAND_PHOTOS.clear()
        S.BRAND_PHOTOS_MAX = 120
        webp = b"RIFF\x10\x00\x00\x00WEBPVP8 "
        self.stores.pages.clear()
        self.stores.pages["/giassi/arquivos/ids/5501/leite.jpg"] = (200, webp, "image/jpeg")
        self.assertEqual(S.brand_photo(fid), (webp, "image/webp"), "aceita WebP mesmo com Content-Type image/jpeg e usa fallback original")
        self.stores.pages["/giassi/arquivos/ids/5501-600-600/leite.jpg"] = (200, JPEG, "image/jpeg")
        self.assertEqual(S.brand_photo(fid, big=True), (JPEG, "image/jpeg"), "grande=True pede versão 600x600")

    def test_escolher_poe_os_precos_com_o_nome_do_produto(self):
        S = self.S
        m = self.search()
        cow = next(l for l in m["linhas"] if "Vaca" in l["nome"])
        self.assertEqual(S.choose_brand("Leite", cow["chave"]), {"produto": "Leite Integral Vaca Feliz 1L", "ean": EAN_COW})
        l = {i["produto"]: i for i in S.read_json(S.OFFERS)["lista"]}["Leite Integral Vaca Feliz 1L"]
        self.assertEqual(sorted(S.total_value(v) for v in l["precos"].values()), [4.59, 4.79], "as duas lojas")
        self.assertEqual(S.matched()["leite integral vaca feliz 1l"]["eans"], [EAN_COW])
        no_ean = next(l for l in m["linhas"] if "Campo" in l["nome"])
        self.assertEqual(S.choose_brand("Leite", no_ean["chave"]), {"produto": "Leite Desnatado Campo Verde 1L"})
        with self.assertRaisesRegex(ValueError, "Buscar de novo"):
            S.choose_brand("Leite", "nao-tem")
        with self.assertRaisesRegex(ValueError, "Buscar de novo"):
            S.choose_brand("Café", cow["chave"])

    def test_nada_pelo_nome_e_parecido_e_nada_de_nada(self):
        S = self.S
        S.vocab()["marcas"].add("brilhex")
        self.stores.catalog["giassi"].append(prod("Detergente em Pó para Lava-Louças Brilhex 1kg", 39.90, "Limpeza/Lava-Louças", brand="Brilhex"))
        m = self.search("Sabão em pó para lava louças 1 kg")
        self.assertTrue(m["parecido"], "a loja escreve de outro jeito: parecido")
        self.assertEqual([l["nome"] for l in m["linhas"]], ["Detergente em Pó para Lava-Louças Brilhex 1kg"])
        m = self.search("Requeijão")
        self.assertEqual((m["linhas"], m["parecido"]), ([], False), "as lojas responderam e não têm: não achei")

    def test_os_erros_ficam_na_janela(self):
        S = self.S
        self.config(lista=[], categorias=["online"])
        S.request_search("marcas", "Leite")
        self.waits(lambda: S.item_brands("Leite")["estado"] == "erro", 15)
        self.assertIn("Ligue as lojas com busca no site", S.item_brands("Leite")["msg"])
        self.config(cep="")
        S.search_brands("Leite")
        self.assertEqual(S.item_brands("Leite")["msg"], "Salve o CEP em Configurações › Casa antes de buscar.")
        S.BRAND_ERRORS["leite"]["em"] -= S.ITEM_GUARD + 1
        self.assertEqual(S.item_brands("Leite")["estado"], "", "o erro velho some")
        # nenhuma loja respondeu: tente de novo (não é «não achei»)
        self.config()
        original = S.search_vtex
        S.search_vtex = lambda k, *a, **kw: 1 / 0
        S.search_brands("Leite")
        self.assertEqual(S.item_brands("Leite")["msg"], S.DID_NOT_REPLY)
        self.assertTrue(any("marcas Giassi 'Leite': division by zero" in x for x in self.log))
        # uma loja fora: as outras seguem
        S.search_vtex = lambda k, *a, **kw: 1 / 0 if k == "giassi" else original(k, *a, **kw)
        S.search_brands("Leite")
        self.assertEqual([l["loja"] for l in S.item_brands("Leite")["linhas"]], ["Angeloni"])
        # nenhuma loja atende o CEP
        S.direct_region = lambda k, cep: (None, None)
        S.search_brands("Leite")
        self.assertIn("Nenhuma loja com busca no site atende o seu CEP", S.item_brands("Leite")["msg"])
        S.direct_region = lambda k, cep: 1 / 0
        S.search_brands("Leite")
        self.assertIn("Nenhuma loja com busca no site atende o seu CEP", S.item_brands("Leite")["msg"])
        # o inesperado
        S.brands_in_stores = lambda *a: 1 / 0
        S.search_brands("Leite")
        self.assertEqual("A busca falhou. Tente de novo.", S.item_brands("Leite")["msg"])

    def test_a_fila_e_a_guarda(self):
        S = self.S
        release, original = threading.Event(), S.brands_in_stores

        def holds(*a):
            release.wait(10)
            return original(*a)
        S.brands_in_stores = holds
        self.assertEqual(S.request_brands("Leite")["estado"], "buscando")
        self.assertEqual(S.request_brands("Café")["estado"], "fila", "a outra espera na fila")
        self.assertEqual(S.request_brands("Café", once_more=True)["estado"], "fila", "na fila não entra de novo")
        self.assertEqual(sum(1 for j in S.QUEUE if j["tipo"] == "marcas"), 1)
        release.set()
        self.waits(lambda: S.item_brands("Café")["estado"] == "pronto", 15)
        # as de hoje ficam, também fora da lista (o nome que se está escrevendo); a velha não é fresca
        S.store_brands("Arroz", {"item": "Arroz", "em": S.now(), "linhas": []})
        self.assertIn("cafe", S._stored_brands())
        self.assertIn("arroz", S._stored_brands())
        S.store_brands("Arroz", {"item": "Arroz", "em": "2020-01-01T00:00:00+00:00", "linhas": []})
        self.assertFalse(S.fresh_brands("Arroz"))
        S.store_brands("Arroz", {"item": "Arroz", "linhas": []})
        self.assertFalse(S.fresh_brands("Arroz"))
        S.write_json(S.BRANDS, [])
        self.assertEqual(S.item_brands("Arroz")["estado"], "")


class Tastes(Base):
    def test_os_amados_primeiro_e_os_odiados_por_ultimo(self):
        S = self.S
        self.inv.loved[:] = [{"tipo": "produto", "nome": "Leite Integral Vaca Feliz 1 L", "porque": "O mais cremoso"},
                              {"tipo": "produto", "nome": "Leite"}]  # o nome do item: não marca todas
        self.inv.disliked[:] = [{"tipo": "marca", "nome": "Serra Azul"}]
        S.home_tastes(wait=True)
        m = self.search()
        self.assertEqual([(l["nome"], "amado" in l, "odiado" in l) for l in m["linhas"]],
                         [("Leite Integral Vaca Feliz 1L", True, False), ("Leite Desnatado Campo Verde 1L", False, False),
                          ("Leite Integral Serra Azul 6x1L", False, True), ("Leite Integral Serra Azul 1L", False, True)])
        self.assertEqual(m["linhas"][0]["amado"], {"nome": "Leite Integral Vaca Feliz 1 L", "tipo": "produto", "porque": "O mais cremoso"})
        self.assertEqual(m["linhas"][-1]["odiado"], {"nome": "Serra Azul", "tipo": "marca"})
        # a ferramenta do CorrerIA diz o mesmo
        t = S._tool_brands({"produto": "Leite"}, S.load_config(), None)
        self.assertIn("1. Leite Integral Vaca Feliz 1L: R$ 4,59 no Angeloni (em 2 lojas), R$ 4,59 por litro · Vocês amam (O mais cremoso)", t)
        self.assertIn("Leite Integral Serra Azul 1L: R$ 4,49 no Giassi, R$ 4,49 por litro · Vocês não gostam", t)

    def test_marcar_grava_no_inventaria_e_a_dica_usa_na_hora(self):
        S = self.S
        self.assertEqual(S.home_tastes(wait=True), {"amados": [], "odiados": []})
        st, r = S.mark_taste({"nome": "Leite Integral Vaca Feliz 1L", "tipo": "produto", "gosto": "amei", "extra": "não vai"})
        self.assertEqual((st, r["antes"], r["gostos"]["amados"]), (200, {"gosto": ""}, [{"nome": "Leite Integral Vaca Feliz 1L", "tipo": "produto"}]))
        p = self.inv.requests[-1]
        self.assertEqual((p["caminho"], p["chave"], p["corpo"]), ("/api/integracao/gostos", "Bearer chave-do-inventaria",
                                                                 {"nome": "Leite Integral Vaca Feliz 1L", "tipo": "produto", "gosto": "amei"}),
                         "só o nome, o tipo e a marcação")
        self.assertEqual(S.home_tastes()["amados"], [{"nome": "Leite Integral Vaca Feliz 1L", "tipo": "produto"}], "sem esperar os 60 segundos")
        # odiar o mesmo: sai dos amados; tirar: some; o Desfazer manda o de antes de volta
        st, r = S.mark_taste({"nome": "Leite Integral Vaca Feliz 1L", "tipo": "produto", "gosto": "odiei"})
        self.assertEqual((r["antes"]["gosto"], r["gostos"]["amados"], [o["nome"] for o in r["gostos"]["odiados"]]),
                         ("amei", [], ["Leite Integral Vaca Feliz 1L"]))
        # o nome vai até 200 letras: cortado com 80, a última palavra ficava pela metade, e o produto nunca era reconhecido
        long = "Sabão em Pó Vaca Feliz Lavagem Perfeita Roupas Brancas e Coloridas Primavera Concentrado 1,6 kg"
        r = S.mark_taste({"nome": long, "tipo": "produto", "gosto": "odiei"})[1]
        self.assertEqual((self.inv.requests[-1]["corpo"]["nome"], S.disliked_at(long, r["gostos"]["odiados"])["nome"]), (long, long))
        S.mark_taste({"nome": long, "tipo": "produto", "gosto": ""})
        st, r = S.mark_taste({"nome": "Leite Integral Vaca Feliz 1L", "tipo": "produto", "gosto": ""})
        self.assertEqual((st, r["gostos"]), (200, {"amados": [], "odiados": []}))
        S.mark_taste({"nome": "Leite Integral Vaca Feliz 1L", "tipo": "produto", "gosto": "odiei", "porque": "Azedou", "at": "2026-01-02", "by": "Ana"})
        self.assertEqual(self.inv.requests[-1]["corpo"]["porque"], "Azedou")
        self.assertEqual(S.read_json(S.CONFIG)["lista"], [{"produto": "Leite"}], "nada gravado no EconomIA")

    def test_marcar_sem_o_inventaria(self):
        S = self.S
        S.TASTES["dados"] = None
        bom = {"nome": "Leite Integral Vaca Feliz 1L", "tipo": "produto", "gosto": "amei"}
        self.assertEqual(S.mark_taste({"nome": "", "tipo": "produto", "gosto": "amei"})[0], 400)
        self.assertEqual(S.mark_taste({"nome": "x", "tipo": "loja", "gosto": "amei"})[0], 400)
        self.assertEqual(S.mark_taste({"nome": "x", "tipo": "produto", "gosto": "talvez"})[0], 400)
        self.assertEqual(S.mark_taste("x")[0], 400)
        self.inv.status = 409
        self.assertEqual(S.mark_taste(bom), (409, {"erro": "Ligue Usar consumíveis no InventarIA."}))
        self.inv.status = 500
        self.assertEqual(S.mark_taste(bom)[0], 502)
        self.inv.status = 404
        self.assertIn("Atualize o InventarIA", S.mark_taste(bom)[1]["erro"])
        self.inv.status = 200
        self.inv.turns_on(S, key="errada")
        self.assertEqual(S.mark_taste(bom)[0], 502)
        self.inv.turns_on(S, url="http://127.0.0.1:9")  # fora do ar
        self.assertEqual(S.mark_taste(bom), (502, {"erro": "O InventarIA não respondeu. Tente de novo."}))
        self.assertIsNone(S.TASTES["dados"], "nada mudou aqui")
        self.config(lista=[], repor={"inventario": False})
        self.assertEqual(S.mark_taste(bom)[0], 409)
        self.assertFalse(S.tastes_enabled(S.load_config()))
        # sem nada lido antes: lê do InventarIA depois de gravar
        self.config(lista=[], repor={"inventario": True})
        self.inv.turns_on(S)
        self.assertEqual(S.mark_taste(bom)[1]["gostos"]["amados"], [{"tipo": "produto", "nome": "Leite Integral Vaca Feliz 1L"}])


class Tool(Base):
    def test_a_ferramenta_comeca_a_busca_e_depois_responde(self):
        S = self.S
        self.assertIn("escolher_marca", S.TOOL_IMPL)
        self.assertFalse(next(f for f in S.CORRERIA_TOOLS if f["nome"] == "escolher_marca")["grava"])
        release, original = threading.Event(), S.brands_in_stores

        def holds(*a):
            release.wait(10)
            return original(*a)
        S.brands_in_stores = holds
        self.assertIn("Comecei a buscar as marcas de Leite", S._tool_brands({"produto": "Leite"}, S.load_config(), None))
        self.assertIn("Estou buscando as marcas de Leite", S._tool_brands({"produto": "Leite"}, S.load_config(), None))
        release.set()
        self.waits(lambda: S.item_brands("Leite")["estado"] == "pronto", 15)
        t = S._tool_brands({"produto": "Leite"}, S.load_config(), None)
        self.assertTrue(t.startswith("As marcas de Leite nas lojas:\n1. Leite Integral Serra Azul 6x1L: R$ 25,90 no Giassi, R$ 4,32 por litro\n"), t)
        self.assertIn("2. Leite Integral Serra Azul 1L: R$ 4,49 no Giassi, R$ 4,49 por litro\n", t + "\n")
        S.store_brands("Café", {"item": "Café", "em": S.now(), "linhas": [], "lojas": ["Giassi"], "parecido": False})
        self.assertIn("Não achei Café nas lojas com busca no site (Giassi)", S._tool_brands({"produto": "Café"}, S.load_config(), None))
        S.store_brands("Chá", {"item": "Chá", "em": S.now(), "linhas": [{"chave": "a", "nome": "Chá Mate 250 g", "marca": "Sol", "preco": 7.5,
                                                                            "loja": "Giassi", "lojas": [{}]}], "parecido": True})
        t = S._tool_brands({"produto": "Chá"}, S.load_config(), None)
        self.assertIn("(parecidos: as lojas não têm com esse nome)", t)
        self.assertIn("1. Chá Mate 250 g (Sol): R$ 7,50 no Giassi", t, "a marca que não está no nome")
        # mais de 12 marcas: todas vão, e o que não cabe numa resposta é dito, com o jeito de ver
        lines = [{"chave": f"c{i}", "nome": f"Café Marca {i} 500 g", "marca": "", "preco": 10 + i, "loja": "Giassi", "lojas": [{}]} for i in range(1, 301)]
        S.store_brands("Café", {"item": "Café", "em": S.now(), "linhas": lines[:20], "parecido": False})
        t = S._tool_brands({"produto": "Café"}, S.load_config(), None)
        self.assertIn("20. Café Marca 20 500 g: R$ 30,00 no Giassi", t)
        self.assertNotIn("E mais", t)
        S.store_brands("Café", {"item": "Café", "em": S.now(), "linhas": lines, "parecido": False})
        seen, first = [], 1
        for _ in range(9):
            t = S._tool_brands({"produto": "Café", **({"a_partir_de": first} if first > 1 else {})}, S.load_config(), None)
            self.assertLess(len(t), 8000, "cabe inteira no CorrerIA")
            seen += re.findall(r"^(\d+)\. Café Marca (\d+) ", t, re.M)
            left = re.search(r"\nE mais (\d+): para ver, chame de novo com a_partir_de (\d+)\.$", t)
            if not left:
                break
            first = int(left.group(2))
            self.assertEqual((int(left.group(1)), first), (300 - len(seen), len(seen) + 1))
        self.assertGreater(first, 1, "300 não cabem numa só")
        self.assertEqual(seen, [(str(i), str(i)) for i in range(1, 301)], "todas, sem pular nem repetir")
        self.assertIn("São 300 produtos de Café nas lojas", S._tool_brands({"produto": "Café", "a_partir_de": 301}, S.load_config(), None))
        with self.assertRaisesRegex(S.ToolError, "a_partir_de é o número da linha"):
            S._tool_brands({"produto": "Café", "a_partir_de": "muitos"}, S.load_config(), None)
        self.config(cep="")
        with self.assertRaisesRegex(S.ToolError, "Falta o CEP"):
            S._tool_brands({"produto": "Arroz"}, S.load_config(), None)


class BrandsViaAPI(Server):
    @classmethod
    def prepares(cls):
        cls.inv = InventariaGostos()
        cls.inv.loved.append({"tipo": "marca", "nome": "Vaca Feliz"})
        cls.inv.turns_on(cls.S)
        cls.S.write_config({"cep": "01001000", "raio_km": 2, "categorias": ["mercados"], "repor": {"inventario": True}, "usar_ia": False,
                             "lista": [{"produto": "Leite"}, {"produto": "Café Pilão Tradicional 500 g"}]})
        cls.S.write_json(cls.S.BRANDS, {"leite": {"item": "Leite", "em": cls.S.now(), "parecido": False, "lojas": ["Giassi"], "fotos": {},
                                               "linhas": [{"chave": "c1", "nome": "Leite Integral Vaca Feliz 1L", "marca": "Vaca Feliz", "preco": 4.79,
                                                           "loja": "Giassi", "quantidade": 1, "unidade": "L", "por_unidade": 4.79,
                                                           "lojas": [{"loja": "Giassi", "preco": 4.79, "link": "https://exemplo.com/leite/p", "cat": "mercados", "site": ""}]}]}})

    @classmethod
    def tearDownClass(cls):
        cls.inv.closes()
        super().tearDownClass()

    def test_as_rotas(self):
        st, r = self.asks("GET", "/api/marcas?item=Leite")
        self.assertEqual((st, r["estado"], r["gostos"], r["linhas"][0]["amado"]), (200, "pronto", True, {"nome": "Vaca Feliz", "tipo": "marca"}))
        self.assertEqual(self.asks("GET", "/api/marcas")[1], {"erro": "Mande o item."})
        st, r = self.asks("POST", "/api/marcas", {"item": "Café Pilão Tradicional 500 g", "so_generico": True})
        self.assertEqual((st, r), (200, {"item": "Café Pilão Tradicional 500 g", "generico": False}), "com marca: a busca de sempre")
        st, r = self.asks("POST", "/api/marcas", {"item": "Leite", "so_generico": True})
        self.assertEqual((st, r["generico"], r["estado"]), (202, True, "pronto"), "fresca: não busca de novo")
        self.assertEqual(self.asks("POST", "/api/marcas", {"item": ""})[0], 400)
        st, r = self.asks("POST", "/api/marcas/escolher", {"item": "Leite", "chave": "c1"})
        self.assertEqual((st, r), (200, {"produto": "Leite Integral Vaca Feliz 1L", "ok": True}))
        self.assertEqual(self.asks("POST", "/api/marcas/escolher", {"item": "Leite", "chave": "x"})[0], 400)
        self.assertEqual(self.asks("GET", "/api/marcas/foto?id=abc")[0], 404)
        st, r = self.asks("POST", "/api/gostos", {"nome": "Leite Integral Vaca Feliz 1L", "tipo": "produto", "gosto": "odiei"})
        self.assertEqual((st, r["ok"], r["antes"]), (200, True, {"gosto": ""}))
        st, g = self.asks("GET", "/api/gostos")
        self.assertEqual((g["ligados"], g["odiados"]), (True, [{"tipo": "produto", "nome": "Leite Integral Vaca Feliz 1L"}]))
        self.assertEqual(self.asks("POST", "/api/gostos", {"nome": "x", "tipo": "y", "gosto": "amei"})[0], 400)

    def test_sem_cep(self):
        cfg = self.S.read_json(self.S.CONFIG)
        self.S.write_json(self.S.CONFIG, dict(cfg, cep=""))
        try:
            st, r = self.asks("POST", "/api/marcas", {"item": "Arroz"})
            self.assertEqual((st, r["erro"]), (400, "Salve o CEP em Configurações › Casa antes de buscar."))
        finally:
            self.S.write_json(self.S.CONFIG, cfg)
