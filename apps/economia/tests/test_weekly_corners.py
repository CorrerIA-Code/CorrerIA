"""O folheto da semana, no limite: quais valem para a cidade, onde se procurou, o que já se leu, e quantas lojas por busca. Lojas inventadas (Mercado Sol, Mercado Lua)."""
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone

from support import CEP, OneServer

TODAY, NOON = "2026-06-20", datetime(2026, 6, 20, 15, 0, tzinfo=timezone.utc)


class Now(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOON


def ago(days):
    return (NOON - timedelta(days=days)).isoformat(timespec="seconds")


class Base(OneServer):
    def setUp(self):
        self.W = self.S.weekly
        self.swap(self.W.dates, today_br=lambda: TODAY)
        self.swap(self.W, datetime=Now)


class Choosing(Base):
    STORE = {"nome": "Mercado Sol", "categoria": "mercados"}

    def choose(self, n, known=(), ai=True, answer=None):
        self.asked = []
        def ask(task, prompt, pages):
            self.asked.append(len(pages))
            return answer or {"encartes": [{"n": i, "vale": "sim"} for i in range(1, len(pages) + 1)]}
        self.swap(self.W.aggregators, flyer_pages=lambda a, f: ["capa"])
        self.swap(self.W.web, download=lambda u, n: (b"x", "image/png"))
        self.swap(self.W.requests, ai_with_files=ask)
        self.swap(self.W.usage, task_ai=lambda k: "ai_task.x")
        self.swap(self.W.postal_code, cep_city=lambda cep, cache: ("Exemplópolis", "SP"))
        cands = [{"id": f"f{i}", "de": f"2026-06-{i:02d}"} for i in range(1, n + 1)]
        self.cache = {"itens": {}, "_vale": {k: {"v": "sim"} for k in known}}
        return [f["id"] for f in self.W.choose_flyers(self.STORE, {}, cands, self.cache, {"cep": CEP, "usar_ia": ai})]

    def test_the_newest_two(self):
        """Com até dois, os dois, sem perguntar nada; com mais, os dois mais novos dos que valem aqui."""
        self.assertEqual((self.choose(2), self.asked), (["f2", "f1"], []))
        self.assertEqual((self.choose(3), self.asked), (["f3", "f2"], [3]))
        self.assertEqual((self.choose(9), self.asked), (["f9", "f8"], [8, 1]))

    def test_the_cover_is_asked_once(self):
        """A capa que a IA já olhou não vai de novo; e, sem IA, nenhuma vai."""
        self.assertEqual((self.choose(4, known=("f1", "f2", "f3")), self.asked), (["f4", "f3"], [1]))
        self.assertEqual((self.choose(3, ai=False), self.asked), ([], []))

    def test_a_crooked_answer(self):
        """Uma linha sem número na resposta não derruba as outras."""
        self.assertEqual(self.choose(3, answer={"encartes": ["torta", {"n": None, "vale": "sim"}, {"n": 1, "vale": "sim"}, {"n": 2, "vale": "nao"}, {"n": 3, "vale": "nao"}]}), ["f3"])


class Looking(Base):
    SITE = {"id": "ag", "nome": "Encartes Mar", "base": "https://mar.exemplo.com", "loja": "/{}", "variantes": ["{}"]}

    def setUp(self):
        super().setUp()
        W, self.pages, self.opened, self.flyers, self.to, self.robot = self.W, {}, [], [], None, False
        self.swap(W.flyer_sites, AGGREGATORS=[self.SITE])
        self.swap(W.aggregators, aggreg_base=lambda a: a["base"], aggreg_allows=lambda u: True, page_flyers=lambda a, u, html: self.flyers)
        self.swap(W.web, answer_page=self.answer, redirects_to=lambda html, u: self.to, asks_robot=lambda html, hdr: self.robot, empty_summary=lambda *a: "vazia")

    def answer(self, u):
        self.opened.append(u.split("exemplo.com/")[1])
        html = self.pages.get(self.opened[-1], "x" * 5000)
        if isinstance(html, int):
            raise urllib.error.HTTPError(u, html, "x", {}, None)
        return html, 200, u, {}

    def look(self, memo=None):
        self.opened.clear()
        self.store = {"nome": "Mercado Sol Lua"}
        self.cache = {"_lojas": {"ag:mercado-sol-lua": memo} if memo else {}}
        return self.W.find_flyers(self.store, self.cache)[2]

    def test_when_it_looks_again(self):
        """O site que não tinha a loja é visto de novo depois de uma semana; até lá, a tela diz o motivo."""
        self.look({"url": None, "em": ago(3), "motivo": "o site recusou o acesso de programas (erro 403)"})
        self.assertEqual((self.opened, self.store["_diag"]), ([], {"Encartes Mar": "o site recusou o acesso de programas (erro 403)"}))
        self.look({"url": None, "em": ago(3), "motivo": None})
        self.assertEqual((self.opened, self.store["_diag"]), ([], {}))
        self.look({"url": None, "em": ago(10), "motivo": "o site recusou o acesso de programas (erro 403)"})
        self.assertEqual(self.opened, ["sol-lua", "sol"])

    def test_who_did_not_reply_is_asked_in_the_next_search(self):
        """Só o «não tem» que o site disse fica guardado. A queda de um minuto deixava a loja sete dias sem folheto, e a guardada por uma versão antiga também não conta."""
        for fell in ("o site não respondeu", "o site respondeu com erro 503", "o site recusou o acesso de programas (erro 429)"):
            self.look({"url": None, "em": ago(1), "motivo": fell})
            self.assertEqual(self.opened, ["sol-lua", "sol"], fell)
        self.pages = {"sol-lua": 503, "sol": 503}
        self.look()
        self.assertEqual((self.cache["_lojas"], self.store["_sem_resposta"]), ({}, ["Encartes Mar"]))
        known = {"url": "https://mar.exemplo.com/sol", "em": ago(3)}
        self.look(known)
        self.assertEqual(self.cache["_lojas"]["ag:mercado-sol-lua"], known, "a página que já se conhecia continua")
        self.pages = {"sol-lua": 404, "sol": 404}
        self.look()
        self.assertEqual((self.cache["_lojas"]["ag:mercado-sol-lua"]["url"], self.store["_sem_resposta"]), (None, []), "o «não tem» fica")

    def test_the_known_page(self):
        """A página que já se achou é a única aberta."""
        self.flyers = [{"id": "f", "ate": TODAY, "de": TODAY}]
        self.assertEqual(len(self.look({"url": "https://mar.exemplo.com/sol", "em": ago(3), "motivo": "antigo"})), 1)
        self.assertEqual((self.opened, self.store["_diag"]), (["sol"], {}))

    def test_valid_today(self):
        """Vale do dia em que começa ao dia em que acaba, os dois inclusive."""
        for start, end, n in ((TODAY, TODAY, 1), (None, None, 1), ("2026-06-21", "2026-06-30", 0), ("2026-06-01", "2026-06-19", 0)):
            self.flyers = [{"id": "f", "de": start, "ate": end}]
            self.assertEqual(len(self.look()), n, (start, end))

    def test_where_it_is_sent(self):
        """Segue o site quando ele manda para outra página dele; para outro endereço ou diante da verificação de robô, não."""
        self.pages = {"sol-lua": "curta", "sol": "curta"}
        for to, robot, want in (("https://mar.exemplo.com/loja/sol-lua", False, ["sol-lua", "loja/sol-lua"]), ("https://outro.exemplo.com/sol-lua", False, ["sol-lua", "sol"]), ("https://mar.exemplo.com/loja/sol-lua", True, ["sol-lua"])):
            self.to, self.robot = to, robot
            self.look()
            self.assertEqual(self.opened[:2 if not robot else 3], want, to)

    def test_the_reason_of_the_right_page(self):
        """O motivo é o da página do nome inteiro, não o da outra que se tentou depois."""
        self.pages = {"sol-lua": 500}
        self.look()
        self.assertEqual(self.store["_diag"], {"Encartes Mar": "o site respondeu com erro 500"})
        self.pages = {"sol-lua": 404}
        self.look()
        self.assertEqual(self.store["_diag"], {})
        self.pages = {}
        self.look()
        self.assertEqual(self.store["_diag"], {"Encartes Mar": "abri a página da loja (4 KB), mas não achei folheto nela"})


class Rules(Base):
    def test_the_sizes_of_an_offer(self):
        """O preço do folheto entra no item com o tamanho, sem repetir o nome da loja."""
        out = self.W.prices_by_offer([{"produto": "Arroz Sol 5 kg", "preco": 20.0}, {"produto": "Arroz Sol 1 kg", "preco": 5.0}], ["Arroz"], set())
        self.assertEqual(out[0]["produto"], "Arroz")
        self.assertTrue(out[0]["precos"] and out[0]["tamanhos"])
        for row in out[0]["precos"] + out[0]["tamanhos"]:
            self.assertNotIn("rede", row)
            self.assertIn("preco", row)

    def test_whose_flyer_is_looked_for(self):
        """A farmácia cadastrada entra como farmácia; a loja na distância exata entra; uma linha sem nome não atrapalha."""
        cfg = {"raio_km": 2, "lojas": {"adicionar": ["torta", {"categoria": "mercados"}, {"nome": "Farmácia Luz", "categoria": "farmacias"}, {"nome": "Empório"}]}}
        cats = [{"id": "mercados", "redes": [{"id": "s", "nome": "Mercado Sol"}, {"id": "l", "nome": "Mercado Lua"}], "lojas": [{"rede": "s", "distancia_km": 2}, {"rede": "l", "distancia_km": 2.1}]}]
        self.assertEqual([(s["nome"], s["categoria"]) for s in self.W.flyer_stores(cfg, categories=cats)], [("Farmácia Luz", "farmacias"), ("Empório", "mercados"), ("Mercado Sol", "mercados")])

    def test_the_two_halves(self):
        """As primeiras páginas com as outras: nada se perde, e a validade é a que se leu primeiro."""
        half = lambda end, n: {"validade": end, "ofertas": [n], "lista": [n]}
        self.assertEqual(self.W.store_site.joined([half("2026-06-25", 1), half("2026-06-30", 2)]), {"validade": "2026-06-25", "ofertas": [1, 2], "lista": [1, 2]})
        self.assertEqual(self.W.store_site.joined([half(None, 1), None, half("2026-06-30", 2)])["validade"], "2026-06-30")

    def test_is_there_more_to_read(self):
        for kept, want in (({"paginas": 5, "total": 5}, False), ({"paginas": 4, "total": 5}, True), ({"paginas": 12, "total": 20}, False), ({"paginas": 5, "total": 5, "perdidas": [1]}, True)):
            self.assertEqual(self.W._pages_left(kept, 12), want, kept)

    def test_another_flyer_at_the_same_address(self):
        for start, end, want in ((TODAY, TODAY, True), ("2026-06-21", "2026-06-30", False), ("2026-06-01", "2026-06-19", False), (None, "2026-06-30", True)):
            self.assertEqual(self.W._has_changed({}, {"de": start, "ate": end}, TODAY), want, (start, end))


class Searching(Base):
    def setUp(self):
        super().setUp()
        self.looked, self.parts, self.found, self.images = [], [], {}, {}
        self.swap(self.W, find_flyers=self.find, choose_flyers=lambda store, a, cands, cache, cfg: cands, read_pages=self.read,
                  flyer_result=lambda store, f, r, cfg: ((store["nome"], f.get("id")) and {"ofertas": r["ofertas"], "id": f.get("id")}, {}))
        self.swap(self.W.aggregators, flyer_pages=lambda a, f: [f"{f['id']}-{i}" for i in range(self.images.get(f["id"], 1))])

    def find(self, store, cache):
        self.looked.append(store["nome"])
        return {"nome": "Encartes Mar"}, "u", [{"id": i, "url": "u"} for i in self.found.get(store["nome"], [])]

    def read(self, store, f, pages, cfg, part=0):
        self.parts.append((f["id"], len(pages), part))
        return {"validade": None, "ofertas": [f["id"]], "lista": []}

    def kept(self, store, **kw):
        return {"loja": store, "url": "u", "ate": None, "lido_em": ago(1), "paginas": 1, "total": 1, "r": {"ofertas": ["antes"], "lista": [], "validade": None}, **kw}

    def search(self, names, items=None, **kw):
        S = self.S
        S.write_json(S.FLYERS, {"itens": items or {}, "_lojas": kw.pop("searched", {})})
        self.looked.clear()
        self.parts.clear()
        cfg = {"cep": CEP, "usar_ia": kw.pop("ai", True), "opcoes": {"folhetos": True}}
        out, self.status = self.W.search_flyers(cfg, [{"nome": n, "categoria": "mercados"} for n in names], **kw)
        self.saved = S.read_json(S.FLYERS)
        return [c["id"] for c, _ in out]

    def test_what_is_still_good(self):
        """O folheto guardado sai no dia seguinte ao fim dele; o que não diz a data, uma semana depois de lido, e nenhum dos dois é lido de novo. E cada loja só vê os dela."""
        items = {"hoje": self.kept("Mercado Sol", ate=TODAY, lido_em=ago(20)), "ontem": self.kept("Mercado Sol", ate="2026-06-19"), "sem-data": self.kept("Mercado Sol"),
                 "sem-data-velho": self.kept("Mercado Sol", lido_em=ago(20)), "da-lua": self.kept("Mercado Lua"), "nao-lido": self.kept("Mercado Sol", r=None)}
        self.assertEqual(self.search(["Mercado Sol"], items, only_stored=True), ["hoje", "sem-data"])
        self.assertEqual((self.looked, sorted(self.saved["_vencidos"])), ([], ["ontem", "sem-data-velho"]))

    def test_eight_new_stores_at_a_time(self):
        """A loja nunca procurada espera a vez depois de oito; a já conhecida e o que já está guardado, não."""
        names = [f"Mercado {c * 3}" for c in "abcdefghi"]
        self.search(names)
        self.assertEqual(len(self.looked), 8)
        self.search(names, searched={"ag:" + self.S.slug(n, 40): {} for n in names})
        self.assertEqual(len(self.looked), 9)
        self.assertEqual(len(self.search(names, {n: self.kept(n) for n in names}, only_stored=True)), 9)

    def test_how_many_new_ones(self):
        """O limite é de lojas, não de folhetos. Passou dele, a loja que já tem folheto guardado mostra o que tem, sem abrir o site."""
        self.found = {"Mercado Sol": ["s1", "s2"], "Mercado Lua": ["l1"], "Mercado Mar": ["m1"], "Mercado Céu": ["c1"]}
        out = self.search(["Mercado Sol", "Mercado Lua", "Mercado Mar", "Mercado Céu"], {"c0": self.kept("Mercado Céu")}, max_novas=2)
        self.assertEqual((out, self.looked), (["s1", "s2", "l1", "c0"], ["Mercado Sol", "Mercado Lua"]))

    def test_what_was_read_is_not_paid_again(self):
        """Sem IA, o folheto pela metade ainda vale; com IA, só se leem as páginas que faltam, e o completo não é lido de novo."""
        self.found, self.images = {"Mercado Sol": ["s1"]}, {"s1": 4}
        half, whole = self.kept("Mercado Sol", paginas=2, total=4), self.kept("Mercado Sol", paginas=4, total=4)
        self.assertEqual((self.search(["Mercado Sol"], {"s1": half}, ai=False), self.parts), (["s1"], []))
        self.assertEqual((self.search(["Mercado Sol"], {"s1": whole}), self.parts), (["s1"], []))
        self.assertEqual((self.search(["Mercado Sol"], {"s1": half}), self.parts), (["s1"], [("s1", 2, 0)]))
        self.assertEqual(self.saved["itens"]["s1"]["r"]["ofertas"], ["antes", "s1"])

    def test_the_lost_page_that_is_gone(self):
        """A página que não baixou e não existe mais (o folheto encolheu) não derruba a leitura das outras."""
        self.found, self.images = {"Mercado Sol": ["s1"]}, {"s1": 3}
        self.search(["Mercado Sol"], {"s1": self.kept("Mercado Sol", paginas=3, total=4, perdidas=[1, 3])})
        self.assertEqual((self.parts, self.status["mercado sol"]["erro"]), ([("s1", 1, 0)], None))

    def test_the_part_on_the_screen(self):
        """Com até 8 páginas é um pedido só, sem «parte»; com mais, a tela conta 1ª e 2ª."""
        self.found = {"Mercado Sol": ["s1"]}
        for pages, want in ((8, [("s1", 8, 0)]), (10, [("s1", 8, 1), ("s1", 2, 2)])):
            self.images = {"s1": pages}
            self.search(["Mercado Sol"])
            self.assertEqual(self.parts, want)

    def test_until_when_and_since_when(self):
        """A tela diz até quando vale o mais longo, e desde quando nenhum folheto chega."""
        self.found = {"Mercado Sol": ["s1", "s2"]}
        self.search(["Mercado Sol"], {"s1": self.kept("Mercado Sol", ate="2026-06-25"), "s2": self.kept("Mercado Sol", ate="2026-06-22")})
        self.assertEqual(self.status["mercado sol"]["ate"], "2026-06-25")
        first, last = ago(5), ago(2)
        self.search(["Mercado Mar"], {"a": self.kept("Mercado Lua", lido_em=last), "b": self.kept("Mercado Lua", lido_em=first)})
        self.assertEqual(self.saved[self.W.ARRIVED], last)


if __name__ == "__main__":
    unittest.main()
