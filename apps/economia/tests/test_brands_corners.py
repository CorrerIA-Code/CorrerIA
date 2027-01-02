"""O Escolher a marca nos cantos: que item é sem marca, qual preço fica de cada loja, a ordem pelo litro, o gosto da casa e a foto. Marcas e lojas
inventadas."""
import importlib
import io
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from support import clean, server

LIST = "# Mercearia\nCafé\nDetergente\n# Marcas · Limpeza\nRex sabão\nLumix detergente\n# Hortifrúti\nTomate cereja\nTomate italiano\n"


def found(name, price, ean="", size=None, **more):
    return {"nome": name, "busca_em": name, "preco": price, "ean": ean, "tam": size, "link": "https://sol.example/" + name, **more}


class Brands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, cls.folder, cls.log = server()
        cls.addClassCleanup(clean, cls.folder)
        cls.B, cls.V = importlib.import_module("search.brands"), importlib.import_module("matching.vocabulary")

    def setUp(self):
        self.V._vocab.update(nomes=[], set=set(), marcas=set(), formas={}, mudou=False, assoc={}, stats=None)
        self.S.write_json(self.B.BRANDS, {})

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def test_what_has_no_brand(self):
        """Uma marca de três letras também é marca, e quatro palavras já dizem qual é."""
        file = os.path.join(self.folder, "itens.txt")
        with open(file, "w", encoding="utf-8") as f:
            f.write(LIST)
        self.swap(self.B.suggestions, "ITEMS_FILE", file)
        self.swap(self.B, "_ready", {"arq": None})
        for name, yes in (("Detergente", True), ("Detergente neutro", True), ("Pano multiuso grande", True), ("Pano multiuso grande branco", False), ("Esponja Rex", False), ("Esponja Lumix", False), ("Tomate", False)):
            self.assertEqual(self.B.generic_item(name), yes, name)

    def look(self, stores, cats=("mercados",), name="Café"):
        """`stores`: {nome: (o que se sabe da loja, o que a busca dela traz)}."""
        self.swap(self.B.stores_direct, "all_direct", lambda: {n.lower(): {"nome": n, **info} for n, (info, _) in stores.items()})
        self.swap(self.B.stores_direct, "direct_region", lambda k, cep: ("r1", ""))
        self.swap(self.B.stores_direct, "search_vtex", lambda k, a, reg, n: [dict(c) for who, (_, cands) in stores.items() if who.lower() == k for c in cands])
        self.swap(self.B.search_prompts, "store_category", lambda name, near: "mercados")
        self.swap(self.B.match, "home_list", lambda name, texts, **k: [True] * len(texts))
        self.swap(self.B.sections, "filter_section", lambda name, k, cand, seen: (cand, None))
        return self.B.brands_in_stores({"cep": "01001-000", "categorias": ["mercados"]}, name, list(cats))

    def test_which_stores_are_asked(self):
        """A farmácia da casa não responde por mercado; a achada no mapa vale pelo que o mapa diz que ela é."""
        stores = {"Sol": ({"da_casa": True, "categoria": "mercados"}, [found("Café Sol", 10)]), "Drogamil": ({"da_casa": True, "categoria": "farmacias"}, [found("Café Mil", 1)]),
                  "Lua": ({"categoria": "farmacias"}, [found("Café Lua", 12)])}
        rows, similar, names, _, tried = self.look(stores)
        self.assertEqual((names, tried, similar, [r["nome"] for r in rows]), (["Sol", "Lua"], 2, False, ["Café Sol", "Café Lua"]))
        self.assertEqual([(r["nome"], r["lojas"][0]["cat"]) for r in self.look(stores, ["farmacias"])[0]], [("Café Mil", "farmacias")])

    def test_the_store_that_did_not_reply(self):
        """A janela diz quem respondeu e quem não: sem isso, «não achei» parecia valer para todas."""
        self.S.silent_stores.reset_query()
        self.swap(self.B, "_zip_direct", lambda *a: [(k, {"nome": k}, "mercados", {}, None) for k in ("Sol", "Lua")])
        self.swap(self.B.stores_direct, "search_vtex", lambda k, *a: [] if k == "Sol" else (_ for _ in ()).throw(OSError("caiu")))
        self.swap(self.B.loose, "relax_vtex", lambda *a: [])
        self.assertEqual(self.B.brands_in_stores({}, "Café", ["mercados"])[2], ["Sol"])
        self.assertEqual(self.S.silent_stores.SILENT_STORES, ["Lua"])
        self.B.store_brands("Café", {"item": "Café", "linhas": [], "lojas": ["Sol"], "sem_resposta": ["Lua"]})
        self.assertEqual(self.B.item_brands("Café", {"lista": []})["sem_resposta"], ["Lua"])

    def test_the_lowest_price_of_each_store(self):
        site = {"categoria": "mercados", "site": "https://sol.example"}
        stores = {"Sol": (site, [found("Café Rex", 10, "1", link="a"), found("Café Rex", 9, "1", link="b")]), "Lua": ({}, [found("Café Rex", 11, "1", link="c"), found("Café Rex", 12, "1", link="d")]), "Mar": ({}, [found("Café Rex", 8, "1", link="")])}
        row, = self.look(stores)[0]
        self.assertEqual([(p["loja"], p["preco"], p["link"], p["site"]) for p in row["lojas"]], [("Mar", 8, "", ""), ("Sol", 9, "b", "https://sol.example"), ("Lua", 11, "c", "")])
        self.assertEqual((row["preco"], row["loja"]), (8, "Mar"))

    def test_in_the_order_of_the_litre(self):
        """O litro é a medida da maioria: o quilo vem depois dele, e sem tamanho, no fim."""
        cands = [found("Leite Rex 1 L", 5, size=(1, "L")), found("Leite em pó 1 kg", 2, size=(1, "kg")), found("Leite Lumix 5 L", 20, size=(5, "L")), found("Leite", 1), found("Leite Sol 500 ml", 3, size=(.5, "L"))]
        rows = self.look({"Sol": ({}, cands)})[0]
        self.assertEqual([(r["nome"], r.get("por_unidade")) for r in rows], [("Leite Lumix 5 L", 4), ("Leite Rex 1 L", 5), ("Leite Sol 500 ml", 6), ("Leite", None), ("Leite em pó 1 kg", 2)])

    def test_waiting_for_another_kind_of_search(self):
        self.swap(self.B.queue, "QUEUE", [{"tipo": "comparar", "arg": "Café"}, {"tipo": "marcas", "arg": "Chá"}])
        self.assertEqual([self.B._brands_state(n)[0] for n in ("Café", "Chá")], ["", "fila"])

    def test_what_the_house_likes(self):
        rows = [{"nome": "Sabão 1 L", "marca": "Rex", "preco": 4, "quantidade": 2, "unidade": "L", "por_unidade": 2, "lojas": [{}]}, {"nome": "Sabão Lumix 1 L", "preco": 6, "unidade": "L", "por_unidade": 6, "lojas": [{}, {}]}]
        self.B.store_brands("Sabão", {"linhas": rows, "em": "x"})
        got = self.B.item_brands("Sabão", {}, {"amados": [{"nome": "Lumix", "tipo": "marca"}], "odiados": [{"nome": "Rex", "tipo": "marca"}]})["linhas"]
        self.assertEqual([(r["nome"], r.get("amado"), r.get("odiado"), r["contra"], r["lojas"]) for r in got],
                         [("Sabão Lumix 1 L", {"nome": "Lumix", "tipo": "marca"}, None, 200, 2), ("Sabão 1 L", None, {"nome": "Rex", "tipo": "marca"}, 0, 1)])

    def test_six_hours(self):
        for hours, fresh in ((5.9, True), (6.5, False)):
            self.B.store_brands("Café", {"em": (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()})
            self.assertEqual(self.B.fresh_brands("Café"), fresh)

    def test_the_chosen_one(self):
        """A linha escolhida leva o link, o código de barras, o site e o tipo de cada loja."""
        shop = {"loja": "Sol", "preco": 9, "link": "https://sol.example/cafe", "cat": "farmacias", "site": "https://sol.example"}
        self.B.store_brands("Café", {"linhas": [{"chave": "k", "nome": "Café Rex 500 g", "ean": "7891000100103", "quantidade": .5, "unidade": "kg", "lojas": [shop]}]})
        kept, blended = [], []
        real = self.B.search_direct.build_item
        self.swap(self.B.search_direct, "build_item", lambda name, cands: kept.append(cands) or real(name, cands))
        self.swap(self.B.merge, "blend_result", lambda result, cfg: blended.extend(result))
        self.assertEqual(self.B.choose_brand("Café", "k", {})["produto"], "Café Rex 500 g")
        cand, = kept[0]["Sol"]
        self.assertEqual((cand["link"], cand["ean"]), ("https://sol.example/cafe", "7891000100103"))
        (cat, _), = blended
        self.assertEqual((cat["id"], cat["lojas"][0]["site"]), ("farmacias", "https://sol.example"))

    def test_what_is_kept(self):
        """O arquivo só crescia, e era lido inteiro a cada foto: 14 MB com 150 itens. Agora sai o que passou de um mês e o que a casa não tem mais."""
        ago = lambda days: (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()  # noqa: E731
        row = lambda fid: {"linhas": [{"foto": fid}], "fotos": {fid: f"https://sol.example/{fid}.jpg"}}  # noqa: E731
        self.S.write_json(self.B.BRANDS, {"leite": {"em": ago(29), **row("a")}, "arroz": {"em": ago(31), **row("b")}, "feijao": {"em": ago(2), **row("c")}, "sal": {"em": ago(0.5), **row("d")},
                                          "cha": {"em": ago(20), **row("e")}, "cafe": {"em": ago(20), **row("f")}, "torta": 3})
        cfg = {"lista": [{"produto": "Leite"}, {"produto": "Arroz"}, {"produto": "Café"}], "historico": [{"produto": "Chá"}]}
        self.B.store_brands("Café", {"item": "Café", "em": ago(0), **row("g")}, cfg)
        kept = self.S.read_json(self.B.BRANDS)
        self.assertEqual((list(kept), [v for v in kept.values() if "fotos" in v]), (["leite", "sal", "cha", "cafe"], []))
        self.assertEqual(sorted(self.S.read_json(self.B.PHOTO_URLS)), ["a", "d", "e", "g"])
        self.B.store_brands("Café", {"item": "Café", "em": ago(0), "linhas": []}, cfg)
        self.assertEqual(sorted(self.S.read_json(self.B.PHOTO_URLS)), ["a", "d", "e"], "a foto sai com a linha")

    def test_the_photo_an_older_version_kept(self):
        fid = "a" * 16
        self.S.write_json(self.B.PHOTO_URLS, {})
        self.S.write_json(self.B.BRANDS, {"cafe": {"fotos": {fid: "https://sol.example/foto.jpg"}}})
        self.swap(self.B.web, "_data_opener", mock.Mock(open=lambda req, timeout: io.BytesIO(b"GIF89a")))
        self.assertEqual(self.B.brand_photo(fid), (b"GIF89a", "image/gif"))

    def test_the_photo(self):
        webp = b"RIFF\x00\x00\x00\x00WEBP"
        self.assertEqual([self.B._photo_bytes_type(d) for d in (webp, b"<html><body>erro", b"RIFF", b"\xff\xd8\xff", b"GIF89a")], ["image/webp", None, None, "image/jpeg", "image/gif"])
        self.swap(self.B, "BRAND_PHOTO_BYTES", 12)
        for i, (body, ok) in enumerate(((webp, True), (webp + b"x", False))):
            fid = f"{i:016x}"
            self.B.store_brands("Café", {"fotos": {fid: "https://sol.example/foto.jpg"}})
            self.swap(self.B.web, "_data_opener", mock.Mock(open=lambda req, timeout, body=body: io.BytesIO(body)))
            self.assertEqual(self.B.brand_photo(fid), (body, "image/webp") if ok else None)


if __name__ == "__main__":
    unittest.main()
