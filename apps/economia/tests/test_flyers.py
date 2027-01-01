"""Folhetos dos sites de encartes (Kimbino, Seus Folhetos, Portafolhetos, Catálogos Ofertas) com páginas salvas feitas
aqui e o OFERTAS_FOLHETOS_TESTE apontando para as lojas falsas: links e validade na página da loja, páginas do folheto,
tamanho das imagens, robots.txt e Content-Signal (ai-input=no), verificação de robô (não contorna), redirecionamento,
a IA escolhendo pelas capas, a leitura guardada até vencer, os preços casados sem IA e as lojas procuradas."""
import struct
from datetime import datetime, timedelta, timezone
from unittest import mock

from support import Scenario, category, read_screen

JPG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"\0" * 9 + b"\xff\xc0\x00\x11\x08\x09\x60\x03\x20" + b"\0" * 40  # 800 × 2400


def webp_vp8x(w, h):
    return b"RIFF" + struct.pack("<I", 30) + b"WEBPVP8X" + struct.pack("<I", 10) + b"\0" * 4 + (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little")


def webp_vp8(w, h):
    return b"RIFF" + struct.pack("<I", 30) + b"WEBPVP8 " + struct.pack("<I", 10) + b"\0\0\0\x9d\x01\x2a" + struct.pack("<HH", w, h)


def webp_vp8l(w, h):
    return b"RIFF" + struct.pack("<I", 30) + b"WEBPVP8L" + struct.pack("<I", 10) + b"\x2f" + struct.pack("<I", (w - 1) | ((h - 1) << 14))


def png(w, h):
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", w, h) + b"\x08\x02\0\0\0"


class Base(Scenario):
    def setUp(self):
        super().setUp()
        h = datetime.strptime(self.S.today_br(), "%Y-%m-%d")
        self.br = lambda n: (h + timedelta(days=n)).strftime("%d/%m/%Y")  # noqa: E731
        self.iso = lambda n: (h + timedelta(days=n)).strftime("%Y-%m-%d")  # noqa: E731
        self.S.write_json(self.S.FLYERS, {"_cep": {"cep": "01001000", "cidade": "Exemplópolis", "uf": "ES"}})

    def kimbino(self, store, flyers):
        """Página da loja no Kimbino com [(id, desde, até)] e a página de cada folheto com 2 páginas."""
        b, lj = self.stores.base, self.stores
        parts = []
        for fid, src, until in flyers:
            parts.append(f'<div class="flyer"><a href="/kimbino/{store}/ofertas-{fid}/"><img src="/x.jpg"></a><p>Válido {self.br(src)} - {self.br(until)}</p></div>')
            lj.pages[f"/kimbino/{store}/ofertas-{fid}/"] = (200, f"""<html><body>
                <img src="{b}/kimbicdn.com/300x0/data/{fid}/9/1.jpg"><img src="{b}/kimbicdn.com/0x0/data/{fid}/9/1.jpg">
                <img src="{b}/kimbicdn.com/0x0/data/{fid}/9/2.jpg"><img src="{b}/kimbicdn.com/0x0/data/555/1/1.jpg"></body></html>""", "text/html")
            for n in (1, 2):
                lj.pages[f"/kimbicdn.com/0x0/data/{fid}/9/{n}.jpg"] = (200, JPG, "image/jpeg")
        lj.pages[f"/kimbino/{store}/"] = (200, "<html><body><h1>Folhetos</h1>" + "".join(parts) + "</body></html>", "text/html")


class SitePages(Base):
    def test_kimbino(self):
        S, b = self.S, self.stores.base
        a = S.AGGREGATORS[0]
        self.assertEqual(S.aggreg_base(a), b + "/kimbino")
        self.kimbino("solaris", [(1234567, -3, 4), (7654321, -10, -1)])
        url = b + "/kimbino/solaris/"
        fs = S.page_flyers(a, url, self.stores.pages["/kimbino/solaris/"][1])
        self.assertEqual(fs, [{"url": b + "/kimbino/solaris/ofertas-1234567/", "id": "kimbino:1234567", "de": self.iso(-3), "ate": self.iso(4)},
                              {"url": b + "/kimbino/solaris/ofertas-7654321/", "id": "kimbino:7654321", "de": self.iso(-10), "ate": self.iso(-1)}])
        pg = S.flyer_pages(a, dict(fs[0]))
        self.assertEqual(pg, [b + "/kimbicdn.com/0x0/data/1234567/9/1.jpg", b + "/kimbicdn.com/0x0/data/1234567/9/2.jpg"],
                         "a pasta que mais aparece, na versão /0x0/; a capa sugerida de outro folheto fica de fora")

    def test_seus_folhetos_e_data_no_endereco(self):
        S, b = self.S, self.stores.base
        a = S.AGGREGATORS[1]
        html = ('<a href="/seusfolhetos/solaris-ofertas/folheto-especial">Especial</a>'
                f'<a href="/seusfolhetos/solaris-ofertas/folheto-555-0">Folheto</a> <span>{self.br(-1)[:5]} a {self.br(5)}</span>')
        fs = S.page_flyers(a, b + "/seusfolhetos/solaris-ofertas", html)
        self.assertEqual([(f["id"], f["de"], f["ate"]) for f in fs], [("seusfolhetos:seusfolhetos-solaris-ofertas-folheto-especial", None, None),
                                                                     ("seusfolhetos:555", self.iso(-1), self.iso(5))],
                         "\"dd/mm a dd/mm/aaaa\": o ano vem da data final")
        self.stores.pages["/seusfolhetos/solaris-ofertas/folheto-555-0"] = (200, (
            '<meta property="og:description" content="Ofertas válidas de 01/11/2026 até 09/11/2026">'
            '<img src="/public/gimg/7/8/1-800-2400.jpg"><img src="/public/gimg/7/8/2-800-2400.webp"><img src="/public/gimg/7/8/1-300-400.jpg">'
            '<img src="/public/gimg/9/1-1200-630.jpg">'), "text/html")
        f = {"url": b + "/seusfolhetos/solaris-ofertas/folheto-555-0", "id": "seusfolhetos:555", "de": None, "ate": None}
        self.assertEqual(S.flyer_pages(a, f), [b + "/public/gimg/7/8/1-800-2400.jpg", b + "/public/gimg/7/8/2-800-2400.webp"],
                         "as páginas compridas; capa e imagem de compartilhar ficam de fora")
        self.assertEqual((f["de"], f["ate"]), ("2026-11-01", "2026-11-09"), "a validade da descrição da página")
        self.assertIs(S.flyer_pages(a, f), f["paginas"], "lido uma vez só")
        kim = {"url": b + "/kimbino/loja/x-30-10-2026-1234567/", "id": "k:1"}
        fs = S.page_flyers(S.AGGREGATORS[0], b + "/kimbino/loja/", f'<a href="{kim["url"]}">x</a>')
        self.assertEqual(fs[0]["de"], "2026-10-30", "a data do começo pelo endereço do folheto")
        html = (f'<p>Válido de {self.br(-2)} a {self.br(3)}</p><a href="/seusfolhetos/solaris-ofertas/folheto-111-0">Semana</a>'
                f'<a href="/seusfolhetos/solaris-ofertas/folheto-222-0">Hortifrúti</a> <span>{self.br(0)} a {self.br(6)}</span>'
                '<a href="/seusfolhetos/solaris-ofertas/folheto-aniversario">Aniversário</a> <span>Confira!</span>')
        fs = S.page_flyers(S.AGGREGATORS[1], b + "/seusfolhetos/solaris-ofertas", html)
        self.assertEqual([(f["id"], f["de"], f["ate"]) for f in fs],
                         [("seusfolhetos:111", self.iso(-2), self.iso(3)), ("seusfolhetos:222", self.iso(0), self.iso(6)),
                          ("seusfolhetos:seusfolhetos-solaris-ofertas-folheto-aniversario", None, None)],
                         "a data antes do primeiro link vale para ele; o folheto sem data não pega a do vizinho")

    def test_catalogos_ofertas_e_tamanho_das_paginas(self):
        S, b, lj = self.S, self.stores.base, self.stores
        a = S.AGGREGATORS[3]
        months = "jan fev mar abr mai jun jul ago set out nov dez".split()
        h0, h1 = datetime.strptime(self.iso(-2), "%Y-%m-%d"), datetime.strptime(self.iso(6), "%Y-%m-%d")
        date_range = f"{h0.day} {months[h0.month - 1]}. até {h1.day} {months[h1.month - 1]}."
        html = (f'<a href="/catalogosofertas/vista/ofertas/solaris-semana-123456"><p>{date_range}</p></a>'
                '<h2>Encartes parecidos</h2><a href="/catalogosofertas/vista/ofertas/outra-loja-999999">x</a>')
        fs = S.page_flyers(a, b + "/catalogosofertas/lojas/solaris/ofertas-catalogos", html)
        self.assertEqual([(f["id"], f["de"], f["ate"]) for f in fs], [("catalogosofertas:123456", self.iso(-2), self.iso(6))],
                         "só os folhetos da loja, com a validade \"30 out. até 10 nov.\"")
        mini = "/assets/uploads/flyers/123456/260x270WebP/solaris-semana-{}-1-abc123.webp"
        lj.pages["/catalogosofertas/vista/ofertas/solaris-semana-123456"] = (200, (
            f'<meta name="description" content="Válido de 30-10-2026 até 10-11-2026"><img src="{mini.format(1)}"><img src="{mini.format(2)}">'
            '<img src="/assets/uploads/flyers/123456/260x270WebP/solaris-semana-1-1-abc123.jpg">'), "text/html")
        lj.pages["/assets/uploads/flyers/123456/780x810WebP/solaris-semana-1-1-abc123.webp"] = (200, webp_vp8(780, 810), "image/webp")
        lj.pages["/assets/uploads/flyers/123456/1300x1350WebP/solaris-semana-1-1-abc123.webp"] = (200, webp_vp8x(1300, 1350), "image/webp")
        f = dict(fs[0])
        f["ate"] = None
        pg = S.flyer_pages(a, f)
        self.assertEqual(pg, [b + "/assets/uploads/flyers/123456/1300x1350WebP/solaris-semana-1-1-abc123.webp",
                              b + "/assets/uploads/flyers/123456/1300x1350WebP/solaris-semana-2-1-abc123.webp"],
                         "a maior pasta que o servidor de imagens tiver (a página só mostra miniaturas)")
        self.assertEqual((f["de"], f["ate"]), ("2026-10-30", "2026-11-10"))
        self.assertEqual(S.read_json(S.CO_FILE_SIZE)["pasta"], "1300x1350WebP")
        n = len(lj.requests)
        self.assertEqual(S.large_pages(S.AGGREGATORS[3], [b + mini.format(3)]), [b + "/assets/uploads/flyers/123456/1300x1350WebP/solaris-semana-3-1-abc123.webp"])
        self.assertEqual(len(lj.requests), n, "o tamanho fica guardado")
        S.write_json(S.CO_FILE_SIZE, {})
        lj.pages = {k: v for k, v in lj.pages.items() if "WebP/" not in k or "260x270" in k}
        f2 = dict(fs[0], paginas=None)
        self.assertEqual(S.flyer_pages(a, f2), [])
        self.assertTrue(f2["pequeno"], "só miniaturas: pequeno demais para a IA")
        self.assertTrue(S.read_json(S.CO_FILE_SIZE)["nenhum"])

    def test_tamanho_das_imagens(self):
        S = self.S
        for datum, wh in ((webp_vp8x(1040, 1080), (1040, 1080)), (webp_vp8(780, 810), (780, 810)), (webp_vp8l(520, 540), (520, 540)),
                         (png(1200, 3000), (1200, 3000)), (JPG, (800, 2400))):
            self.assertEqual(S.image_size(datum), wh)
        self.assertIsNone(S.image_size(b"GIF89a"))
        self.assertIsNone(S.image_size(b"\xff\xd8\xff"))


class RobotsAndBots(Base):
    def test_robots_e_sinal_de_conteudo(self):
        S, b, lj = self.S, self.stores.base, self.stores
        lj.pages["/kimbino/robots.txt"] = (200, "User-agent: *\nDisallow: /busca\n", "text/plain")
        self.assertTrue(S.aggreg_allows(b + "/kimbino/solaris/"))
        self.assertFalse(S.aggreg_allows(b + "/kimbino/busca?q=x"))
        lj.pages["/seusfolhetos/robots.txt"] = (200, "User-agent: *\nContent-Signal: search=yes, ai-input=no\nAllow: /\n", "text/plain")
        self.assertFalse(S.aggreg_allows(b + "/seusfolhetos/solaris-ofertas"))
        self.assertEqual(S._robots_agreg["_ultimo"], "o site não deixa mandar o conteúdo para IA (ai-input=no)")
        lj.pages["/portafolhetos/robots.txt"] = (200, "User-agent: *\nContent-Signal: ai-train=no, search=yes\nAllow: /\n", "text/plain")
        self.assertTrue(S.aggreg_allows(b + "/portafolhetos/solaris/"), "ai-train=no não muda nada: o app não treina IA")
        lj.pages["/catalogosofertas/robots.txt"] = (403, "Forbidden", "text/plain")
        self.assertFalse(S.aggreg_allows(b + "/catalogosofertas/lojas/x/ofertas-catalogos"))
        self.assertEqual(S._robots_agreg["_ultimo"], "o site recusou o acesso de programas (erro 403)")
        n = len(lj.requests_of("/kimbino/robots.txt"))
        S.aggreg_allows(b + "/kimbino/outra/")
        self.assertEqual(len(lj.requests_of("/kimbino/robots.txt")), n, "o robots.txt é lido uma vez por dia")

    def test_verificacao_de_robo(self):
        S = self.S
        self.assertTrue(S.asks_robot("<html>ok</html>", {"cf-mitigated": "challenge"}))
        self.assertTrue(S.asks_robot("<html>ok</html>", {"x-amzn-waf-action": "captcha"}))
        self.assertTrue(S.asks_robot("<title>Just a moment...</title>" + "x" * 50000))
        self.assertTrue(S.asks_robot("<script>window._cf_chl_opt={}</script>"))
        self.assertTrue(S.asks_robot('<script src="/cdn-cgi/challenge-platform/h/b"></script>'))
        self.assertFalse(S.asks_robot('<script src="/cdn-cgi/challenge-platform/h/b"></script>' + "<p>produto</p>" * 3000),
                         "página normal atrás do Cloudflare também carrega o challenge-platform")
        self.assertFalse(S.asks_robot("<html><h1>Folhetos</h1></html>"))
        self.assertEqual(S.redirects_to('<meta http-equiv="refresh" content="0; url=/kimbino/solaris-sc/">', "https://k.com/kimbino/solaris/"),
                         "https://k.com/kimbino/solaris-sc/")
        self.assertEqual(S.redirects_to("<script>window.location.href = '/a/b';</script>", "https://k.com/x"), "https://k.com/a/b")
        self.assertEqual(S.redirects_to("<script>location.replace(\"https://k.com/c\")</script>", "https://k.com/x"), "https://k.com/c")
        self.assertIsNone(S.redirects_to("<p>nada</p>", "https://k.com/x"))
        self.assertEqual(S.empty_summary("", 202, {"Server": "CloudFront"}), "código 202, 0 bytes, servidor CloudFront")

    def test_achar_folhetos(self):
        S, b, lj = self.S, self.stores.base, self.stores
        self.kimbino("solaris", [(1234567, -3, 4), (7654321, -10, -1)])
        cache = S.read_json(S.FLYERS)
        self.assertEqual(S.store_bases("Supermercado Solaris Exemplópolis", cache), ["solaris"], "sem palavras genéricas nem a cidade")
        self.assertEqual(S.store_bases("Riomar Vale Atacadista", cache), ["riomar", "riomar-vale"])
        a, url, fs = S.find_flyers({"nome": "Supermercado Solaris"}, cache)
        self.assertEqual((a["id"], url, [f["id"] for f in fs]), ("kimbino", b + "/kimbino/solaris/", ["kimbino:1234567"]), "só o válido hoje")
        self.assertEqual(cache["_lojas"]["kimbino:supermercado-solaris"]["url"], b + "/kimbino/solaris/")
        # verificação de robô no Kimbino, ai-input=no no Seus Folhetos, redirecionamento para o início no Portafolhetos
        lj.pages["/kimbino/bloqueado/"] = (200, "<html><title>Just a moment...</title></html>", "text/html")
        lj.pages["/seusfolhetos/robots.txt"] = (200, "User-agent: *\nContent-Signal: ai-input=no\n", "text/plain")
        lj.pages["/portafolhetos/bloqueado/"] = (302, "", "text/html", {"Location": "/portafolhetos/"})
        lj.pages["/portafolhetos/"] = (200, "<html>" + "início " * 500 + "</html>", "text/html")
        store = {"nome": "Mercado Bloqueado"}
        self.assertEqual(S.find_flyers(store, cache), (None, None, []))
        self.assertEqual(store["_diag"], {"Kimbino": "o site pediu verificação de robô",
                                         "Seus Folhetos": "o site não deixa mandar o conteúdo para IA (ai-input=no)"})
        self.assertFalse([p for p in lj.requests_of("/seusfolhetos/") if "robots" not in p[1]], "nenhuma página do site que proibiu")
        self.assertEqual(len(lj.requests_of("/kimbino/bloqueado")), 1, "não tenta passar pela verificação")
        n = len(lj.requests)
        S.find_flyers({"nome": "Mercado Bloqueado"}, cache)
        self.assertEqual(len(lj.requests), n, "\"não tem\" fica guardado por uma semana")

    def test_pagina_quase_vazia_que_redireciona(self):
        S, b, lj = self.S, self.stores.base, self.stores
        self.kimbino("solaris-sc", [(1111111, 0, 3)])
        lj.pages["/kimbino/solaris/"] = (200, '<meta http-equiv="refresh" content="0;url=/kimbino/solaris-sc/">', "text/html")
        _a, url, fs = S.find_flyers({"nome": "Solaris"}, {})
        self.assertEqual((url, [f["id"] for f in fs]), (b + "/kimbino/solaris-sc/", ["kimbino:1111111"]))


class ReadFlyers(Base):
    def response(self, body):
        return {"validade": self.iso(4), "ofertas": [{"produto": "Café Pilão Tradicional 500 g", "preco": 15.98, "tamanho": {"quantidade": 500, "unidade": "g"}},
                                                     {"produto": "Leite Integral Tirol 1 L", "preco": 4.79}],
                "lista": [{"item": 1, "produto": "Café Pilão 500 g", "base": {"quantidade": 500, "unidade": "g"}, "precos": [{"preco": 15.98}]}]}

    def test_le_uma_vez_e_guarda_ate_vencer(self):
        S, ha = self.S, self.ha
        self.kimbino("solaris", [(1234567, -3, 4)])
        cfg = self.config(lista=[{"produto": "Café Pilão 500 g"}, {"produto": "Leite integral"}])
        ha.ai_answers(("Ler os encartes", "Supermercado Solaris", "Extraia as ofertas"), self.response)
        store = {"nome": "Supermercado Solaris", "categoria": "mercados"}
        res, st = S.search_flyers(cfg, [store])
        self.assertEqual(len(ha.ai_calls), 1)
        attachments = ha.ai_calls[0]["attachments"]
        self.assertEqual(len(attachments), 2)
        self.assertTrue(all(x["media_content_id"].startswith("media-source://media_source/local/economia/folheto-") for x in attachments))
        self.assertIn('do site da loja "Supermercado Solaris"', ha.ai_calls[0]["instructions"])
        cat, partial = res[0]
        self.assertEqual(partial["Café Pilão 500 g"]["precos"], {"merc-supermercado-solaris": 15.98})
        self.assertEqual(partial["Leite integral"]["precos"], {"merc-supermercado-solaris": {"preco": 4.79, "obs": "Leite Integral Tirol 1 L"}},
                         "casado pelo nome com a oferta, sem IA")
        lj = cat["lojas"][0]
        self.assertEqual((lj["fontes"], lj["folheto"], lj["folheto_ate"]), (["Encarte"], self.stores.base + "/kimbino/solaris/ofertas-1234567/", self.iso(4)))
        s = st["supermercado solaris"]
        self.assertEqual((s["fonte"], s["folhetos"], s["lidos"], s["guardados"], s["ofertas"], s["ate"], s["erro"]), ("Kimbino", 1, 1, 0, 2, self.iso(4), None))
        g = S.read_json(S.FLYERS)["itens"]["kimbino:1234567"]
        self.assertEqual((g["loja"], g["paginas"], g["ate"]), ("Supermercado Solaris", 2, self.iso(4)))
        # na busca seguinte: o guardado, sem IA; flyers_panel mostra como foi
        res, st = S.search_flyers(cfg, [store])
        self.assertEqual(len(ha.ai_calls), 1)
        self.assertEqual(st["supermercado solaris"]["guardados"], 1)
        res, st = S.search_flyers(cfg, [store], only_stored=True)
        self.assertEqual((len(res), st), (1, {}))
        self.config(lista=cfg["lista"], lojas={"adicionar": [{"nome": "Supermercado Solaris", "categoria": "mercados"}]})
        dashboard = S.flyers_panel(S.load_config())
        self.assertEqual(dashboard[0]["nome"], "Supermercado Solaris")
        self.assertEqual(dashboard[0]["status"]["fonte"], "Kimbino")
        # vencido: sai do guardado
        c = S.read_json(S.FLYERS)
        c["itens"]["kimbino:1234567"]["ate"] = self.iso(-1)
        S.write_json(S.FLYERS, c)
        S.search_flyers(cfg, [store], only_stored=True)
        self.assertNotIn("kimbino:1234567", S.read_json(S.FLYERS)["itens"])

    def long_flyer(self, pages):
        """Um folheto do Kimbino com muitas páginas, cada uma com uma oferta; devolve as páginas que a IA recebeu em cada pedido."""
        b, asked, fid = self.stores.base, [], 1234567
        self.kimbino("solaris", [(fid, -3, 4)])
        self.stores.pages[f"/kimbino/solaris/ofertas-{fid}/"] = (200, "<html><body>" + "".join(f'<img src="{b}/kimbicdn.com/0x0/data/{fid}/9/{n}.jpg">' for n in range(1, pages + 1)) + "</body></html>", "text/html")
        for n in range(1, pages + 1):
            self.stores.pages[f"/kimbicdn.com/0x0/data/{fid}/9/{n}.jpg"] = (200, JPG, "image/jpeg")

        def read(body):
            asked.append(len(body["attachments"]))
            return {"validade": None, "ofertas": [{"produto": f"Produto Lume {len(asked)}", "preco": 10 + len(asked)}], "lista": []}
        self.ha.ai_answers(("Ler os encartes", "Supermercado Solaris", "Extraia as ofertas"), read)
        return asked

    def test_as_paginas_de_um_folheto_grande(self):
        """As primeiras 12, como sempre; com o limite maior, a IA lê só as que faltavam, e a loja diz quantas foram lidas."""
        S, asked = self.S, self.long_flyer(30)
        shop = [{"nome": "Supermercado Solaris", "categoria": "mercados"}]
        cfg = self.config(lista=[{"produto": "Café"}])
        res, _st = S.search_flyers(cfg, shop)
        self.assertEqual((asked, res[0][0]["lojas"][0]["folheto_lidas"]), ([8, 4], [12, 30]))
        res, _st = S.search_flyers(cfg, shop)
        self.assertEqual((asked, res[0][0]["lojas"][0]["folheto_lidas"]), ([8, 4], [12, 30]), "o que já foi lido não é lido de novo")
        cfg = self.config(lista=[{"produto": "Café"}], opcoes={"folheto_paginas": 0})
        res, _st = S.search_flyers(cfg, shop)
        self.assertEqual((asked, "folheto_lidas" in res[0][0]["lojas"][0], len(res[0][0]["ofertas"])), ([8, 4, 8, 8, 2], False, 5), "Sem limite: só as 18 que faltavam, e as ofertas de todas")
        self.assertEqual((S.read_json(S.FLYERS)["itens"]["kimbino:1234567"]["paginas"], S.read_json(S.FLYERS)["itens"]["kimbino:1234567"]["total"]), (30, 30))

    def test_a_leitura_que_para_no_meio_continua_de_onde_parou(self):
        S, asked = self.S, self.long_flyer(20)
        shop = [{"nome": "Supermercado Solaris", "categoria": "mercados"}]
        cfg = self.config(lista=[{"produto": "Café"}], opcoes={"folheto_paginas": 20})
        real, n = S.read_pages, []

        def fails(*a):
            n.append(1)
            if len(n) == 2:
                raise S.SearchError("A IA não respondeu.")
            return real(*a)
        with mock.patch.object(S, "read_pages", fails):
            res, st = S.search_flyers(cfg, shop)
        self.assertEqual((asked, st["supermercado solaris"]["erro"], res[0][0]["lojas"][0]["folheto_lidas"]), ([8], "A IA não respondeu.", [8, 20]), "a parte lida vale, e a tela diz")
        S.search_flyers(cfg, shop)
        self.assertEqual(asked, [8, 8, 4])

    def test_a_page_that_did_not_download_is_read_in_the_next_search(self):
        """Contava como lida, e as ofertas dela nunca chegavam."""
        S, asked, shop = self.S, self.long_flyer(12), [{"nome": "Supermercado Solaris", "categoria": "mercados"}]
        cfg = self.config(lista=[{"produto": "Café"}])
        page = "/kimbicdn.com/0x0/data/1234567/9/3.jpg"
        was = self.stores.pages.pop(page)
        res, _st = S.search_flyers(cfg, shop)
        self.assertEqual((asked, res[0][0]["lojas"][0]["folheto_lidas"]), ([7, 4], [11, 12]), "a tela diz que falta uma")
        res, st = S.search_flyers(cfg, shop)
        self.assertEqual((asked, res[0][0]["lojas"][0]["folheto_lidas"]), ([7, 4], [11, 12]), "o site ainda fora do ar: nada vai à IA, e o que já foi lido fica")
        self.assertEqual(len(res[0][0]["ofertas"]), 2)
        self.assertEqual((st["supermercado solaris"]["lidos"], st["supermercado solaris"]["guardados"]), (0, 1))
        self.stores.pages[page] = was
        res, _st = S.search_flyers(cfg, shop)
        self.assertEqual((asked, "folheto_lidas" in res[0][0]["lojas"][0], len(res[0][0]["ofertas"])), ([7, 4, 1], False, 3), "só a que faltava")
        self.assertNotIn("perdidas", S.read_json(S.FLYERS)["itens"]["kimbino:1234567"])
        S.search_flyers(cfg, shop)
        self.assertEqual(asked, [7, 4, 1])

    def test_an_expired_flyer_still_on_the_site_is_read_once(self):
        """Sem data no site, a IA lia a validade já passada, e o folheto saía do guardado e voltava a cada busca."""
        S, shop, asked = self.S, [{"nome": "Supermercado Solaris", "categoria": "mercados"}], []
        self.kimbino("solaris", [(1234567, -3, 4)])
        self.ha.ai_answers(("Ler os encartes", "Supermercado Solaris", "Extraia as ofertas"), lambda body: asked.append(1) or {"validade": self.iso(-1), "ofertas": [], "lista": []})
        cfg, found = self.config(lista=[{"produto": "Café"}]), S.find_flyers

        def no_date(store, cache):
            a, where, cands = found(store, cache)
            return a, where, [dict(f, de=None, ate=None) for f in cands]
        with mock.patch.object(S, "find_flyers", no_date):
            for _ in range(3):
                S.search_flyers(cfg, shop)
        self.assertEqual(len(asked), 1)
        self.assertEqual(S.read_json(S.FLYERS)["itens"], {})

    def test_a_new_flyer_at_the_usual_address_is_read(self):
        """O endereço sem número («folheto-semanal») é o mesmo toda semana: o da semana passada, já lido e vencido, escondia o novo por até 60 dias."""
        S, b, pages, asked = self.S, self.stores.base, self.stores.pages, []
        shop, cfg, link = [{"nome": "Supermercado Solaris", "categoria": "mercados"}], self.config(lista=[{"produto": "Café"}]), "/seusfolhetos/solaris-ofertas"
        self.ha.ai_answers(("Ler os encartes", "Supermercado Solaris", "Extraia as ofertas"), lambda body: asked.append(1) or {"validade": None, "ofertas": [{"produto": "Café Lume 500 g", "preco": 9.9}], "lista": []})
        pages["/p1.jpg"] = (200, JPG, "image/jpeg")
        real = S.flyer_pages

        def site(in_the_list, in_the_flyer):
            pages[link] = (200, f'<html><body><h1>Folhetos</h1><a href="{link}/folheto-semanal">Folheto semanal</a> <span>{in_the_list}</span></body></html>', "text/html")
            pages[link + "/folheto-semanal"] = (200, f"<html><body><p>{in_the_flyer}</p></body></html>", "text/html")

        def week(a, z):
            return f"{self.br(a)} a {self.br(z)}"

        def passes():
            c = S.read_json(S.FLYERS)
            for v in c["itens"].values():
                v["ate"] = self.iso(-1)
            S.write_json(S.FLYERS, c)
        with mock.patch.object(S, "flyer_pages", lambda a, f: real(a, f) or [b + "/p1.jpg"]):
            site(week(-3, 4), "")
            S.search_flyers(cfg, shop)
            self.assertEqual((len(asked), list(S.read_json(S.FLYERS)["itens"])), (1, ["seusfolhetos:seusfolhetos-solaris-ofertas-folheto-semanal"]))
            passes()
            site("", "")
            for _ in range(2):
                S.search_flyers(cfg, shop)
            self.assertEqual(len(asked), 1, "o vencido, ainda no site e sem data, não é lido de novo")
            site(week(0, 6), "")
            for _ in range(2):
                res, _st = S.search_flyers(cfg, shop)
            self.assertEqual(len(asked), 2, "o novo, uma vez só")
            self.assertEqual(res[0][0]["ofertas"][0]["produto"], "Café Lume 500 g")
            self.assertEqual(S.read_json(S.FLYERS)["_vencidos"], {})
            passes()
            site("", week(0, 5))
            for _ in range(2):
                S.search_flyers(cfg, shop)
            self.assertEqual(len(asked), 3, "a data só na página do folheto vale também")

    def test_quantas_lojas_e_encartes_por_busca(self):
        S = self.S
        self.assertEqual([S.read_limit(k, {}) for k in S.READ_LIMITS], [12, 3, 2], "o de sempre, para quem não mexer")
        for wrong in (None, "5", True, -1, 201, 1.5):
            self.assertEqual(S.read_limit("folhetos_busca", {"opcoes": {"folhetos_busca": wrong}}), 3)
        self.assertEqual((S.at_most("folhetos_busca", {"opcoes": {"folhetos_busca": 0}}), S.at_most("folhetos_busca", {"opcoes": {"folhetos_busca": 7}})), (float("inf"), 7))
        names = ["Solaris", "Lunaris", "Estelar", "Cometa", "Galaxia"]
        for i, name in enumerate(names):
            self.kimbino(name.lower(), [(1234560 + i, -3, 4)])
        self.ha.ai_answers(("Ler os encartes", "Extraia as ofertas"), {"ofertas": [{"produto": "Café Lume 500 g", "preco": 9.9}], "lista": []})
        shops = [{"nome": name, "categoria": "mercados"} for name in names]
        _res, st = S.search_flyers(self.config(lista=[{"produto": "Café"}]), shops)
        self.assertEqual(sum(x["lidos"] for x in st.values()), 3, st)
        _res, st = S.search_flyers(self.config(lista=[{"produto": "Café"}], opcoes={"folhetos_busca": 0}), shops)
        self.assertEqual(sum(x["lidos"] for x in st.values()), 2, "Sem limite: as outras duas")

    def test_a_ferramenta_e_a_tela_dizem_o_mesmo(self):
        S = self.S
        cfg = self.config(lista=[])
        self.assertIn('"paginas_por_folheto": 12, "folhetos_por_busca": 3, "encartes_por_busca": 2', S._tool_options({}, cfg, {}))
        said, _again = S._tool_change_options({"paginas_por_folheto": 0, "folhetos_por_busca": 6, "encartes_por_busca": 2}, cfg, {})
        self.assertIn("paginas por folheto: sem limite; folhetos por busca: 6; encartes por busca: 2", said)
        self.assertEqual(cfg["opcoes"], {"folheto_paginas": 0, "folhetos_busca": 6})
        self.assertIn('"paginas_por_folheto": "sem limite"', S._tool_options({}, cfg, {}))
        for wrong in (-1, 999, "todas", True):
            with self.assertRaisesRegex(S.ToolError, "ou 0 para sem limite"):
                S._tool_change_options({"paginas_por_folheto": wrong}, cfg, {})
        page = read_screen()
        self.assertIn(f"Cada {S.PAGES_A_REQUEST} páginas gastam um pedido à IA.", page)
        self.assertIn("READ_LIMITS = {" + ", ".join(f"{k}:{v}" for k, v in S.READ_LIMITS.items()) + "}", page)

    def test_two_weeks_without_a_flyer(self):
        S = self.S
        cfg = self.config(lista=[{"produto": "Café"}])
        self.offers({"categorias": [category("mercados", [("merc-solaris", "Solaris", 1.0)])]})
        shop = [{"nome": "Solaris", "categoria": "mercados"}]
        day = lambda n: (datetime.now(timezone.utc) + timedelta(days=n)).isoformat(timespec="seconds")  # noqa: E731
        S.search_flyers(cfg, shop)
        self.assertEqual(S.none_since(cfg), "", "a conta começa agora")
        cache = S.read_json(S.FLYERS)
        S.write_json(S.FLYERS, {**cache, S.ARRIVED: day(-13)})
        self.assertEqual(S.none_since(cfg), "")
        S.write_json(S.FLYERS, {**cache, S.ARRIVED: day(-15)})
        self.assertEqual(S.none_since(cfg), S.dates.day_of(day(-15)))
        self.assertIn(f'"nenhum_folheto_desde": "{S.dates.day_of(day(-15))}"', S._tool_options({}, cfg, {}), "a IA também diz")
        for other in ({"usar_ia": False}, {"opcoes": {"folhetos": False}}, {"lojas": {"ignorar": ["merc-solaris"]}}):
            with self.subTest(other):
                self.assertEqual(S.none_since({**cfg, **other}), "", "ninguém procura")
        S.write_json(S.FLYERS, {**cache, S.ARRIVED: day(-15), "_status": {"solaris": {"em": day(-14)}}})
        self.assertEqual(S.none_since(cfg), "", "a última busca foi há duas semanas: não é o site que parou")
        self.kimbino("solaris", [(1234567, -3, 4)])
        S.write_json(S.FLYERS, {S.ARRIVED: day(-15), "itens": {"kimbino:1234567": {"loja": "Solaris", "url": "u", "ate": self.iso(4), "lido_em": day(-1), "r": {"ofertas": [], "lista": []}}}})
        S.search_flyers(cfg, shop)
        self.assertEqual(S.none_since(cfg), "", "o folheto que vale conta como chegado")

    def test_the_page_the_person_gave_does_not_need_the_sites(self):
        """Com a tabela sem nenhum site que o módulo entenda, o encarte do Adicionar site continua sendo lido."""
        S = self.S
        S.flyer_sites.use_table({"sites": [{**S.TABLES.data("flyer-sites")["sites"][0], "leitor": "outro"}]})
        self.assertEqual((S.AGGREGATORS, S.find_flyers({"nome": "Solaris"}, {})), ([], (None, None, [])))
        self.stores.pages["/solaris/ofertas"] = (200, '<html><body><img src="/solaris/encarte-1.jpg"></body></html>', "text/html")
        self.stores.pages["/solaris/encarte-1.jpg"] = (200, JPG + b"\0" * 50_000, "image/jpeg")
        asked = []
        S.call_ai_task = lambda task, text, **k: asked.append("encarte" in text) or {"ofertas": [{"produto": "Café Solar 500 g", "preco": 14.9}], "lista": []}
        S.read_flyer({"nome": "Solaris", "site": self.stores.base + "/solaris/ofertas", "categoria": "mercados"}, self.config())
        self.assertEqual(asked, [True])

    def test_sem_ia_e_desligado(self):
        S, ha = self.S, self.ha
        self.kimbino("solaris", [(1234567, -3, 4)])
        cfg = self.config(usar_ia=False, lista=[{"produto": "Café"}])
        res, st = S.search_flyers(cfg, [{"nome": "Supermercado Solaris", "categoria": "mercados"}])
        self.assertEqual((res, ha.ai_calls), ([], []), "sem IA: acha o folheto, mas não lê")
        self.assertEqual(st["supermercado solaris"]["fonte"], "Kimbino")
        cfg = self.config(opcoes={"folhetos": False})
        self.assertEqual(S.search_flyers(cfg, [{"nome": "X", "categoria": "mercados"}]), ([], {}))
        res, st = S.search_flyers(self.config(), [{"nome": "Loja Sem Folheto", "categoria": "mercados"}])
        self.assertEqual((st["loja sem folheto"]["erro"], st["loja sem folheto"]["sem_folheto"]), (None, True), "não estar nos sites é o normal")

    def test_mais_de_dois_folhetos_a_ia_olha_as_capas(self):
        S, ha = self.S, self.ha
        self.kimbino("rede", [(3000001, -1, 5), (3000002, -2, 5), (3000003, -3, 5)])
        cfg = self.config(lista=[{"produto": "Café"}])
        ha.ai_answers(("Ler os encartes", "primeira página de", "Rede Grande"), {"encartes": [{"n": 1, "vale": "nao", "onde": "Curitiba"}, {"n": 2, "vale": "sim"}, {"n": 3, "vale": "talvez"}]})
        ha.ai_answers(("Ler os encartes", "Rede Grande", "Extraia as ofertas"), {"ofertas": [{"produto": "Café Pilão 500 g", "preco": 15.98}]})
        _res, st = S.search_flyers(cfg, [{"nome": "Rede Grande", "categoria": "mercados"}])
        covers = ha.ai_calls[0]
        self.assertEqual(covers["task_name"], "EconomIA: Ler os encartes das lojas")
        self.assertEqual(len(covers["attachments"]), 3)
        self.assertIn("O morador mora em Exemplópolis (ES)", covers["instructions"])
        self.assertEqual([c["task_name"] for c in ha.ai_calls[1:]], ["EconomIA: Ler os encartes das lojas"], "só o que vale para a cidade")
        self.assertEqual(st["rede grande"]["folhetos"], 3)
        is_valid = S.read_json(S.FLYERS)["_vale"]
        self.assertEqual({k: v["v"] for k, v in is_valid.items()}, {"kimbino:3000001": "nao", "kimbino:3000002": "sim", "kimbino:3000003": "nao_sei"})
        self.assertIn("kimbino:3000002", S.read_json(S.FLYERS)["itens"])

    def test_precos_por_oferta_e_resultado(self):
        S = self.S
        cfg = self.config(lista=[{"produto": "Picanha"}, {"produto": "Café Pilão 500 g"}, {"produto": "Feijão"}])
        ofs = [{"produto": "Picanha Bovina Resfriada", "preco": 59.9, "unidade": "kg"}, {"produto": "Café Pilão 500 g", "preco": "15,98"},
               {"produto": "Feijão Carioca 1 kg"}]
        item_list = S.prices_by_offer(ofs, ["Picanha", "Café Pilão 500 g", "Feijão"], {"Café Pilão 500 g"})
        self.assertEqual(item_list, [{"produto": "Picanha", "base": {"quantidade": 1.0, "unidade": "kg"}, "precos": [{"preco": 59.9, "obs": "Picanha Bovina Resfriada", "fonte": None}],
                                  "tamanhos": []}], "preço por quilo; sem preço não casa; o que a IA já leu fica")
        cat, partial = S.flyer_result({"nome": "Açougue Boi", "categoria": "mercados"}, {"url": "https://f/1", "ate": "2099-01-01"},
                                           {"ofertas": ofs, "lista": []}, cfg)
        self.assertEqual(cat["lojas"][0]["folheto_ate"], "2099-01-01")
        self.assertEqual(sorted(partial), ["Café Pilão 500 g", "Picanha"])

    def test_lojas_procuradas(self):
        S = self.S
        cfg = {"raio_km": 2, "lojas": {"ignorar": ["merc-ignorada"], "manter": ["merc-mantida"], "folhetos": [{"nome": "Velha", "categoria": "farmacias"}],
                                       "adicionar": [{"nome": "Mercado Cadastrado, Centro", "categoria": "mercados"},
                                                     {"nome": "Mercado Com Site", "categoria": "mercados", "site": "https://x.com.br"}]}}
        cats = [category("mercados", [("merc-perto", "Mercado Perto", 1.0), ("merc-longe", "Mercado Longe", 9.0), ("merc-mantida", "Mercado Mantido", 9.0),
                                       ("merc-ignorada", "Mercado Ignorado", 0.5), ("merc-mercado-sol", "Mercado Sol", 1.0)]),
                category("online", [("onli-amazon", "Amazon", None)])]
        names = [(l["nome"], l["categoria"]) for l in S.flyer_stores(cfg, categories=cats, already={"mercados": ["Mercado Sol"]})]
        self.assertEqual(names, [("Velha", "farmacias"), ("Mercado Cadastrado", "mercados"), ("Mercado Perto", "mercados"), ("Mercado Mantido", "mercados")],
                         "sem a longe, a ignorada, a que tem site e a que já tem preço pelo site")
        self.assertEqual([l["nome"] for l in S.flyer_stores(cfg, ["farmacias"], categories=cats)], ["Velha"])
        # Desmarcada em Mais › Lojas, a cadastrada e a da lista antiga também ficam de fora (pelo nome)
        cfg["lojas"]["ignorar"] += [S.slug(S.direct_name("Mercado Cadastrado"), 30).join(["merc-", ""]), "farm-" + S.slug("Velha", 30)]
        names = [l["nome"] for l in S.flyer_stores(cfg, categories=cats, already={"mercados": ["Mercado Sol"]})]
        self.assertEqual(names, ["Mercado Perto", "Mercado Mantido"])
        self.assertFalse(S.ignored_store("", "mercados", {"merc-"}))
        self.assertFalse(S.ignored_store("Mercado Perto", None, {"merc-mercado-perto"}))
        rel = {"folhetos": [{"loja": "A", "ofertas": 1}]}
        S.merge_flyer_status(rel, {"b": {"loja": "B"}, "a": {"loja": "A", "ofertas": 3}})
        self.assertEqual(rel["folhetos"], [{"loja": "A", "ofertas": 3}, {"loja": "B"}])


class Edges(Base):
    """O que dá errado no caminho: o site de encartes que recusa, quebra, fecha a conexão ou manda página vazia, o
    folheto que não abre ou cujas imagens o robots.txt proíbe, as capas que não baixam e a IA que falha nelas, as
    páginas que não baixam, lojas demais numa busca e o erro inesperado."""

    def test_site_de_encartes_que_recusa_ou_quebra(self):
        S, lj = self.S, self.stores
        from support import CLOSES
        lj.pages["/kimbino/zeta/"] = (403, "Forbidden", "text/html")
        lj.pages["/seusfolhetos/zeta-ofertas"] = (500, "erro", "text/html")
        lj.pages["/portafolhetos/zeta/"] = CLOSES
        store = {"nome": "Zeta"}
        self.assertEqual(S.find_flyers(store, {}), (None, None, []))
        self.assertEqual(store["_diag"]["Kimbino"], "o site recusou o acesso de programas (erro 403)")
        self.assertEqual(len(lj.requests_of("/kimbino/zeta")), 1, "recusou: não tenta as outras variantes")
        self.assertEqual(store["_diag"]["Seus Folhetos"], "o site respondeu com erro 500")
        self.assertEqual(store["_diag"]["Portafolhetos"], "o site não respondeu", "1.144.0: o porquê, em inglês, só no Registro")
        self.assertTrue(any(str(m).startswith("o site não respondeu (http") for m in self.log), self.log)
        self.assertTrue(any("folheto de Zeta no Kimbino: o site recusou" in str(m) for m in self.log))

    def test_pagina_da_loja_vazia_ou_sem_folheto(self):
        S, lj = self.S, self.stores
        lj.pages["/kimbino/zeta/"] = (200, "<html></html>", "text/html")
        lj.pages["/seusfolhetos/zeta-ofertas"] = (200, "<html>" + "<p>Bem-vindo à Zeta</p>" * 200 + "</html>", "text/html")
        store = {"nome": "Zeta"}
        S.find_flyers(store, {})
        self.assertTrue(store["_diag"]["Kimbino"].startswith("a página da loja veio vazia (código 200, 13 bytes, servidor "), store["_diag"])
        self.assertEqual(store["_diag"]["Seus Folhetos"], "abri a página da loja (4 KB), mas não achei folheto nela")

    def test_so_folheto_vencido(self):
        S = self.S
        self.kimbino("zeta", [(7654321, -10, -1)])
        store = {"nome": "Zeta"}
        self.assertEqual(S.find_flyers(store, {}), (None, None, []))
        self.assertEqual(store["_diag"]["Kimbino"], "só tem folheto vencido")

    def test_folheto_que_nao_abre_ou_proibido(self):
        S, b, lj = self.S, self.stores.base, self.stores
        a = S.AGGREGATORS[0]
        lj.pages["/kimbino/robots.txt"] = (200, "User-agent: *\nDisallow: /zeta/ofertas-2\n", "text/plain")
        f = {"url": b + "/kimbino/zeta/ofertas-1/", "id": "kimbino:1"}
        self.assertEqual(S.flyer_pages(a, f), [])
        self.assertTrue(any(f"folheto {b}/kimbino/zeta/ofertas-1/:" in str(m) for m in self.log))
        self.assertEqual(S.flyer_pages(a, f), [], "guardado: não abre de novo")
        self.assertEqual(len(lj.requests_of("/kimbino/zeta/ofertas-1/")), 1)
        self.assertEqual(S.flyer_pages(a, {"url": b + "/kimbino/zeta/ofertas-2/", "id": "kimbino:2"}), [])
        self.assertFalse(lj.requests_of("/kimbino/zeta/ofertas-2/"), "o robots.txt não deixa: nem abre")

    def test_imagens_proibidas_no_servidor_de_imagens(self):
        S, b, lj = self.S, self.stores.base, self.stores
        self.kimbino("zeta", [(1234567, -3, 4)])
        lj.pages["/kimbicdn.com/robots.txt"] = (200, "User-agent: *\nDisallow: /\n", "text/plain")
        f = {"url": b + "/kimbino/zeta/ofertas-1234567/", "id": "kimbino:1234567", "ate": self.iso(4)}
        self.assertEqual(S.flyer_pages(S.AGGREGATORS[0], f), [])

    def test_tamanhos_guardados(self):
        S, b = self.S, self.stores.base
        self.assertEqual(S.large_pages(S.AGGREGATORS[3], []), [])
        S.write_json(S.CO_FILE_SIZE, {"nenhum": True, "em": S.now()})
        n = len(self.stores.requests)
        self.assertEqual(S.large_pages(S.AGGREGATORS[3], [b + "/assets/uploads/flyers/1/260x270WebP/a-1-1-abc.webp"]), [], "nenhum maior, guardado por uma semana")
        self.assertEqual(len(self.stores.requests), n)

    def test_capas_que_nao_baixam_e_ia_que_falha(self):
        S, ha, lj = self.S, self.ha, self.stores
        self.kimbino("rede", [(3000001, -1, 5), (3000002, -2, 5), (3000003, -3, 5)])
        lj.pages.pop("/kimbicdn.com/0x0/data/3000001/9/1.jpg")
        lj.pages["/kimbino/rede/ofertas-3000003/"] = (404, "", "text/html")
        ha.ai_answers(("Ler os encartes", "primeira página de", "Rede"), __import__("fake_ha").Err(500, "falhou"))
        cfg = self.config(lista=[{"produto": "Café"}])
        cache = S.read_json(S.FLYERS)
        cache["itens"] = {}
        a, _, cands = S.find_flyers({"nome": "Rede"}, cache)
        self.assertEqual(S.choose_flyers({"nome": "Rede"}, a, cands, cache, cfg), [], "ninguém sabe se vale: nenhum")
        self.assertEqual(len(ha.ai_calls), 1)
        self.assertEqual(len(ha.ai_calls[0]["attachments"]), 1, "só a capa que baixou")
        self.assertTrue(any("capas de Rede: A IA recusou o pedido. Resposta dela: «falhou»." in str(m) for m in self.log))

    def test_paginas_que_nao_baixam(self):
        S = self.S
        with self.assertRaisesRegex(S.SearchError, "não consegui baixar as páginas do folheto"):
            S.read_pages({"nome": "Zeta"}, {"ate": None}, [self.stores.base + "/nada.jpg"], self.config())

    def test_folheto_sem_paginas_e_erro_inesperado(self):
        S, lj = self.S, self.stores
        self.kimbino("zeta", [(1234567, -3, 4)])
        lj.pages["/kimbino/zeta/ofertas-1234567/"] = (200, "<html>sem imagens</html>", "text/html")
        cfg = self.config(lista=[{"produto": "Café"}])
        res, st = S.search_flyers(cfg, [{"nome": "Zeta", "categoria": "mercados"}])
        self.assertEqual((res, st["zeta"]["erro"], st["zeta"]["fonte"]), ([], "Achei o folheto, mas não as páginas dele.", "Kimbino"))
        S.find_flyers = lambda store, cache: (_ for _ in ()).throw(KeyError("url"))
        res, st = S.search_flyers(cfg, [{"nome": "Zeta", "categoria": "mercados"}])
        self.assertEqual(st["zeta"]["erro"], None, "sem fonte nem ofertas: fica como sem folheto")
        self.assertTrue(any("folheto de Zeta: 'url'" in str(m) for m in self.log))

    def test_capas_dizem_que_nenhum_vale(self):
        S, ha = self.S, self.ha
        self.kimbino("rede", [(3000001, -1, 5), (3000002, -2, 5), (3000003, -3, 5)])
        ha.ai_answers(("Ler os encartes", "primeira página de", "Rede"), {"encartes": [{"n": 1, "vale": "nao"}, {"n": 2, "vale": "nao"}, {"n": 3, "vale": "nao"}]})
        _res, st = S.search_flyers(self.config(lista=[{"produto": "Café"}]), [{"nome": "Rede", "categoria": "mercados"}])
        self.assertEqual(st["rede"]["erro"], "Os folhetos desta semana não valem para a sua cidade.")

    def test_lojas_novas_demais_numa_busca(self):
        S = self.S
        stores = [{"nome": f"Loja Nova {i}", "categoria": "mercados"} for i in range(10)]
        _res, st = S.search_flyers(self.config(), stores)
        self.assertEqual(len(st), 8, "até 8 lojas novas nos sites de encartes por busca")
        self.assertNotIn("loja nova 9", st)

    def test_lojas_com_raio_invalido_e_dados_estranhos(self):
        S = self.S
        cats = ["x", {"id": "mercados", "redes": [{"id": "m-a", "nome": "Perto"}, "y"], "lojas": ["z", {"rede": "m-a", "distancia_km": 1.5}]}]
        self.assertEqual(S.flyer_stores({"raio_km": "dois"}, categories=cats), [{"nome": "Perto", "categoria": "mercados"}])

    def test_site_de_encartes_fora_do_ar(self):
        S = self.S
        self.assertFalse(S.aggreg_allows("http://127.0.0.1:9/zeta/"), "sem resposta do robots.txt: não abre nada")
        self.assertEqual(S._robots_agreg["_ultimo"], "o site não respondeu")

    def test_link_repetido_validade_por_mes_e_nome_generico(self):
        S, b, lj = self.S, self.stores.base, self.stores
        html = '<a href="/kimbino/zeta/ofertas-1234567/">capa</a><a href="/kimbino/zeta/ofertas-1234567/">ver</a>'
        self.assertEqual(len(S.page_flyers(S.AGGREGATORS[0], b + "/kimbino/zeta/", html)), 1, "o mesmo folheto uma vez")
        lj.pages["/catalogosofertas/vista/ofertas/zeta-semana-1"] = (200, "<p>Ofertas válidas de 30 out. até 10 nov.</p>", "text/html")
        f = {"url": b + "/catalogosofertas/vista/ofertas/zeta-semana-1", "id": "catalogosofertas:1", "de": None, "ate": None}
        with mock.patch.object(S, "today_br", lambda: "2026-11-02"):
            S.flyer_pages(S.AGGREGATORS[3], f)
        self.assertEqual((f["de"], f["ate"]), ("2026-10-30", "2026-11-10"), "sem dd-mm-aaaa: o período escrito por mês")
        self.assertEqual(S.store_bases("Supermercado Exemplópolis", S.read_json(S.FLYERS)), ["supermercado"], "só palavras genéricas: a primeira")

    def test_capa_vencida_sai_e_limite_de_folhetos_novos(self):
        S, lj = self.S, self.stores
        S.write_json(S.FLYERS, dict(S.read_json(S.FLYERS), _vale={"kimbino:1": {"v": "sim", "ate": "2020-01-01"}, "kimbino:2": {"v": "sim", "ate": "2099-01-01"}}))
        _res, st = S.search_flyers(self.config(), [{"nome": "Zeta", "categoria": "mercados"}], max_novas=0)
        self.assertEqual(st, {}, "sem folheto guardado e no limite de folhetos novos: fica para a próxima busca")
        self.assertFalse(lj.requests_of("/kimbino/zeta"))
        self.assertEqual(list(S.read_json(S.FLYERS)["_vale"]), ["kimbino:2"], "a escolha da capa vencida sai")

    def test_paginas_que_nao_baixam_viram_erro_da_loja(self):
        S, lj = self.S, self.stores
        self.kimbino("zeta", [(1234567, -3, 4)])
        for n in (1, 2):
            lj.pages.pop(f"/kimbicdn.com/0x0/data/1234567/9/{n}.jpg")
        res, st = S.search_flyers(self.config(lista=[{"produto": "Café"}]), [{"nome": "Zeta", "categoria": "mercados"}])
        self.assertEqual((res, st["zeta"]["erro"], st["zeta"]["fonte"]), ([], "não consegui baixar as páginas do folheto", "Kimbino"))
        self.assertEqual(self.ha.ai_calls, [])

    def test_tamanho_que_o_robots_nao_deixa(self):
        S, b, lj = self.S, self.stores.base, self.stores
        lj.pages["/assets/robots.txt"] = (200, "User-agent: *\nDisallow: /uploads/flyers/123456/1040x1080WebP\n", "text/plain")
        lj.pages["/assets/uploads/flyers/123456/1040x1080WebP/z-1-1-abc.webp"] = (200, webp_vp8x(1040, 1080), "image/webp")
        lj.pages["/assets/uploads/flyers/123456/780x810WebP/z-1-1-abc.webp"] = (200, webp_vp8(780, 810), "image/webp")
        mini = b + "/assets/uploads/flyers/123456/260x270WebP/z-1-1-abc.webp"
        self.assertEqual(S.large_pages(S.AGGREGATORS[3], [mini]), [b + "/assets/uploads/flyers/123456/780x810WebP/z-1-1-abc.webp"],
                         "a maior que o robots.txt deixa abrir")
        self.assertFalse(lj.requests_of("/1040x1080WebP/"), "a proibida nem é pedida")
