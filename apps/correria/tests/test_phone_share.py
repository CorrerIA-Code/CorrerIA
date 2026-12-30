"""Mandar do celular para a casa: o evento do Home Assistant, o nome do que chegou, a pergunta «Onde guardar?» no celular de quem mandou, o que cada
app recebe, o Desfazer e a tela Do celular. Os apps e as páginas são inventados."""
import io
import json
import os
import time
import unittest
import urllib.error
from email.message import Message
import unittest.mock as mock

from tests.test_board import Base, S, request_url
from tests.base import FakeApp, no_site, temp_folder
from tests.test_who_can_open import close_app
import tests.test_screen_states as TE
import tests.test_screen_last_backup as T172
from integrations import apps as A
from integrations import phone_share as C

ANA = {"id": "person.ana", "nome": "Ana", "usuario": "u-ana", "celulares": ["mobile_app_ana"]}
BETO = {"id": "person.beto", "nome": "Beto", "usuario": "u-beto", "celulares": ["mobile_app_beto", "mobile_app_tablet"]}
PRODUCT = '<html><head><title>x</title><meta property="og:title" content="Ração Lume Gatos 7,5 kg | Loja Sol"><meta property="og:site_name" content="Loja Sol"></head>'
RECIPE = '<title>Receita de Pavê de Chocolate - Cozalume</title><script type="application/ld+json">{"@context":"https://schema.org","@type":"Recipe","name":"Pavê"}</script>'


def came(text="", url="", login="u-ana", **more):
    return {"event_type": C.EVENT, "data": {"text": text, **({"url": url} if url else {}), **more}, "context": {"user_id": login}}


def page(html, kind="text/html; charset=utf-8"):
    def opens(req, timeout=0):
        r = io.BytesIO(html.encode("utf-8"))
        r.headers = Message()
        r.headers["Content-Type"] = kind
        return r
    return opens


class TheRules(unittest.TestCase):
    def test_o_evento(self):
        e = C.read(came("Olha só isso https://loja.exemplo/racao-lume?x=1.", subject="Ração Lume\nGatos"))
        self.assertEqual(e, {"login": "u-ana", "url": "https://loja.exemplo/racao-lume?x=1", "texto": "Olha só isso .", "titulo": "Ração Lume Gatos"})
        self.assertEqual(C.read(came("nota", "https://loja.exemplo/a", entered="para sábado"))["texto"], "para sábado\nnota", "no iPhone, o que se escreveu ao mandar")
        for bad in (came(), came("x", login=""), {}, {"data": [], "context": {}}, came("  \u200b ")):
            self.assertIsNone(C.read(bad))

    def test_so_um_endereco_da_internet_e_link(self):
        for bad in ("javascript:alert(1)", "file:///etc/passwd", "http://roteador/", "https://ana:senha@loja.exemplo/", "https://loja.exemplo/" + "a" * 2000, "http://[x", "", None):
            self.assertEqual(C.link(bad), "", bad)
        self.assertEqual(C.link(" https://loja.exemplo/a "), "https://loja.exemplo/a")

    def test_o_nome_sem_o_site_nem_a_propaganda(self):
        for title, url, site, correct in (
                ("Ração Lume Gatos 7,5 kg | Loja Sol", "https://www.lojasol.exemplo/r", "Loja Sol", "Ração Lume Gatos 7,5 kg"),
                ("Lojasol.com.br: Fone Lume Bluetooth, Preto", "https://www.lojasol.com.br/r", "", "Fone Lume Bluetooth, Preto"),
                ("Receita de pavê de chocolate - Cozalume", "https://cozalume.exemplo/p", "", "Pavê de chocolate"),
                ("Assistir A Ilha Azul - filme completo online", "https://lumevideo.exemplo/x", "Lume Vídeo", "A Ilha Azul"),
                ("Loja Sol", "https://lojasol.exemplo", "Loja Sol", "Loja Sol"),
                ("Caf&eacute; Lume &amp; Leite", "https://a.exemplo", "", "Café Lume & Leite")):
            self.assertEqual(C.condense(title, url, site), correct)

    def test_de_onde_vem_o_nome(self):
        it = {"url": "https://loja.exemplo/racao-lume-gatos/p", "texto": "Comprar Lençol Aurora", "titulo": "Ração Lume"}
        self.assertEqual(C.name(it, {"titulo": "Ração Lume Gatos", "site": ""}), "Ração Lume Gatos")
        self.assertEqual(C.name(it, {"titulo": "Access Denied"}), "Ração Lume", "a página que barra o programa não dá o nome")
        self.assertEqual(C.name({**it, "titulo": ""}), "Lençol Aurora")
        self.assertEqual(C.name({**it, "titulo": "", "texto": ""}), "Racao lume gatos")
        self.assertEqual(C.name({**it, "url": "https://www.loja.exemplo/", "titulo": "", "texto": ""}), "loja.exemplo")
        self.assertEqual(C.name({"url": "", "titulo": "", "texto": "!!"}), "O que veio do celular")
        self.assertEqual((C.site("http://[x"), C.from_address("http://[x")), ("", ""))

    def test_a_pagina(self):
        self.assertEqual(C.open_("https://a.exemplo", page(PRODUCT)), {"titulo": "Ração Lume Gatos 7,5 kg | Loja Sol", "site": "Loja Sol", "receita": False})
        self.assertTrue(C.open_("https://a.exemplo", page(RECIPE))["receita"])
        self.assertEqual(C.open_("https://a.exemplo", page("%PDF", "application/pdf")), {})
        self.assertEqual(C.open_("https://a.exemplo", page("<title>Oi casa</title>", "text/html; charset=nada"))["titulo"], "Oi casa")
        self.assertEqual(C.open_("https://a.exemplo", mock.Mock(side_effect=urllib.error.URLError("fora do ar"))), {})
        with mock.patch.object(C.internet.socket, "getaddrinfo", side_effect=AssertionError("nem procura")):
            self.assertEqual(C.open_("http://127.0.0.1/config"), {}, "a rede da casa não abre")

    def test_o_ano_e_a_folha(self):
        for t, correct in (("Mar Alto: Parte Dois (2024)", ("Mar Alto: Parte Dois", 2024)), ("A Ilha Azul (série de TV, 2019–)", ("A Ilha Azul", 2019)), ("1917", ("1917", None)), ("(2024)", ("(2024)", 2024))):
            self.assertEqual(C.title_and_year(t), correct)
        self.assertEqual(C.sheet({"nome": "Pavê", "url": "https://a.exemplo", "texto": "pavê!"}), "Pavê\nhttps://a.exemplo")
        self.assertEqual(C.sheet({"nome": "Recado", "url": "", "texto": "duas\nlinhas"}), "Recado\nduas\nlinhas")


class TheSentOnes(unittest.TestCase):
    def setUp(self):
        self.time, self.kept = 1000.0, None
        self.m = C.SentItems(lambda: self.kept, lambda L: setattr(self, "kept", json.loads(json.dumps(L))), lambda: self.time)

    def by(self, text="oi", login="u-ana"):
        return self.m.by({"login": login, "url": "", "texto": text, "nome": text})

    def test_cada_um_ve_o_seu_e_o_velho_sai(self):
        a = self.by()
        self.assertIsNone(self.by(), "o mesmo, duas vezes seguidas")
        self.by(login="u-beto")
        self.assertEqual([x["login"] for x in self.m.is_waiting("u-ana")], ["u-ana"])
        self.assertIsNone(self.m.item(a["id"], "u-beto"))
        self.m.do_change(a["id"], feito={"onde": "compras", "em": self.time})
        self.assertEqual(self.m.is_waiting("u-ana"), [])
        self.assertTrue(self.m.item(a["id"], "u-ana"), "por um dia, para o Desfazer")
        self.time += C.UNDO_UNTIL + 1
        self.assertIsNone(self.m.item(a["id"], "u-ana"))
        self.assertIsNone(self.m.do_change(a["id"], feito=None))
        self.time += C.STORE_DAYS * 86400
        self.assertEqual(self.m.is_waiting("u-beto"), [])

    def test_um_celular_com_defeito_nao_enche_a_lista(self):
        done = [self.by(f"t{i}") for i in range(C.PER_HOUR + 3)]
        self.assertEqual(sum(1 for x in done if x), C.PER_HOUR)
        self.kept = [{"id": 3}, "x", None]
        self.assertEqual(self.m.is_waiting("u-ana"), [], "um arquivo torto não derruba")

    def test_so_um_guarda(self):
        with self.m.only_one("a1"):
            with self.assertRaisesRegex(ValueError, "Já estou guardando"), self.m.only_one("a1"):
                pass
        with self.m.only_one("a1"):
            pass


F = {"economia": ("por_na_lista", "tirar_da_lista", "resumo"), "memoria": ("nova_folha", "receita_do_link", "novo_bloco", "apagar_folha", "resumo"), "odisseia": ("adicionar", "apagar"), "cronologia": ("agenda",)}
NAMES = {k: n for k, n, _ in A.FAMILY}


class Home:
    """A casa inventada com os três apps e os celulares da Ana e do Beto."""

    def setUp(self):
        super().setUp()
        self.sent_posts, self.done, self.blocks = [], [], [{"id": "b1", "nome": "Receitas"}]
        self.refusal, self.page_no = {}, {}
        new_item = C.SentItems(lambda: S.read_json(self.file).get("itens"), lambda L: S.write_file(self.file, json.dumps({"itens": L})))
        self.file = os.path.join(temp_folder(self), "do_celular.json")
        for p in (mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "SENT_ITEMS", new_item), mock.patch.object(S, "PHONE_FILE", self.file), mock.patch.object(S, "listen_phone", lambda: None),
                  mock.patch.object(S, "people_with_phone", lambda force=False: [ANA, BETO]), mock.patch.object(S, "ha_people", lambda: [ANA, BETO]), mock.patch.object(S, "shortcut", lambda: "/app/abc"),
                  mock.patch.object(S, "ha_post", lambda c, body, timeout=0: self.sent_posts.append((c.rsplit("_", 1)[1], body)) or {}), mock.patch.object(S.phone_share, "open_", lambda url: self.page_no),
                  mock.patch.object(S.BUTTONS, "_listening", lambda *a: None), mock.patch.object(S, "ha_get", lambda *a, **k: []), mock.patch.object(S, "ha_text", lambda *a, **k: "")):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(S.BUTTONS.forget)
        for app in ("economia", "memoria", "odisseia"):
            self.turns_on(app, {"receita": True} if app == "memoria" else None)
        p = mock.patch.object(S.APPS, "use", self.use)
        p.start()
        self.addCleanup(p.stop)
        S.save_config({"mandar_on": True})
        self.addCleanup(S.save_config, {"mandar_on": False, "mandar_bloco": ""})

    def turns_on(self, app, features=None):
        a = FakeApp(NAMES[app], [{"nome": n, "titulo": n, "descricao": n, "entrada": {"type": "object"}, "grava": True, "apaga": False} for n in F[app]])
        self.addCleanup(a.close)
        a.publish(S.SHARE_DIR, app, features=features)
        self.addCleanup(lambda: os.path.exists(os.path.join(S.SHARE_DIR, app, "correria.json")) and os.remove(os.path.join(S.SHARE_DIR, app, "correria.json")))
        S.APPS._when = 0

    def use(self, app, name, args, person, client, *a, **k):
        self.done.append((app["app"], name, args, person.get("nome")))
        if name in self.refusal:
            raise self.refusal[name]
        if "bloco" in args and args["bloco"] not in [x for b in self.blocks for x in b.values()]:
            raise A.ToolError(f"Bloco não encontrado: {args['bloco']}.")
        if name == "novo_bloco":
            self.blocks.append({"id": "b9", "nome": args["nome"]})
        return {"por_na_lista": "Pus Ração Lume na lista Semanal.", "nova_folha": "Folha criada: folha 1 de Do celular (“Pavê”). id: f77", "receita_do_link": "Folha criada com a receita de Cozalume: folha 2. id: f78",
                "adicionar": "Adicionado: - t12 | A Ilha Azul (2019) · filme · Quero ver", "resumo": json.dumps({"blocos": [*self.blocks, {"nome": "sem id"}, 3]})}.get(name, "Feito.")

    def arrives(self, text="", url="", **more):
        return S.arrived_from_phone(came(text, url, **more))

    def plays(self, title, cel="ana", login="u-ana"):
        """O toque num botão do último aviso daquele celular."""
        body = next(c for q, c in reversed(self.sent_posts) if q == cel and c["data"].get("actions"))
        action = next(x["action"] for x in body["data"]["actions"] if x["title"] == title)
        before = len(self.sent_posts)
        was_done = S.BUTTONS.answer({"data": {"action": action}, "context": {"user_id": login}})
        end = time.monotonic() + 5
        while was_done and len(self.sent_posts) == before and time.monotonic() < end:
            time.sleep(0.01)
        return self.last(cel) if was_done else None

    def last(self, cel="ana"):
        c = next(c for q, c in reversed(self.sent_posts) if q == cel)
        return c["title"].replace("CorrerIA · ", ""), c["message"], [x["title"] for x in c["data"].get("actions", [])]


class InServer(Home, Base):
    def test_a_pergunta_no_celular(self):
        self.page_no = C.of_page(PRODUCT)
        x = self.arrives("Olha", "https://loja.exemplo/r")
        self.assertEqual(self.last(), ("📥 Onde guardar?", "Ração Lume Gatos 7,5 kg", ["Lista de compras", "MemorIA", "Quero ver"]))
        d = self.sent_posts[0][1]["data"]
        self.assertEqual((d["url"], d["tag"], d["channel"], len(self.sent_posts)), (f"/app/abc/celular/{x['id']}", f"correria-celular-{x['id']}", "Mandar do celular", 1))
        self.assertEqual(self.plays("Lista de compras"), ("📥 Foi para a lista de compras", "Ração Lume Gatos 7,5 kg", ["Desfazer"]))
        self.assertEqual(self.done, [("economia", "por_na_lista", {"produto": "Ração Lume Gatos 7,5 kg"}, "Ana")])
        self.assertEqual(S.SENT_ITEMS.is_waiting("u-ana"), [])
        self.assertEqual(self.plays("Desfazer")[0], "📥 Desfeito. Onde guardar?")
        self.assertEqual(self.done[-1][:3], ("economia", "tirar_da_lista", {"produto": "Ração Lume Gatos 7,5 kg"}))
        self.assertEqual(len(S.SENT_ITEMS.is_waiting("u-ana")), 1)
        self.assertEqual(self.plays("Quero ver"), ("📥 Foi para o Quero ver", "A Ilha Azul (2019)", ["Desfazer"]))

    def test_os_dois_celulares_do_beto(self):
        self.arrives("Lâmpada Lume", login="u-beto")
        self.assertEqual([q for q, _ in self.sent_posts], ["beto", "tablet"])
        self.assertIsNone(self.plays("MemorIA", "beto", "u-ana"), "o toque de outro login não vale")
        self.assertTrue(self.plays("Lista de compras", "tablet", "u-beto"))

    def test_o_que_nao_entra(self):
        self.assertIsNone(self.arrives())
        self.assertIsNone(self.arrives("oi", login="u-tablet"), "um login que não é de uma pessoa")
        self.assertTrue(self.arrives("oi casa"))
        self.assertIsNone(self.arrives("oi casa"), "o mesmo, de novo")
        S.save_config({"mandar_on": False})
        self.assertIsNone(self.arrives("outra coisa"))
        self.assertEqual(len(self.sent_posts), 1)

    def test_o_que_ja_estava_la(self):
        for where, sentence, spoken in (("compras", "Ração Lume já está na lista Semanal.", "Já estava na lista de compras"), ("quero", "Já está na lista: - t12 | A Ilha Azul · filme · visto", "Já estava no OdisseIA")):
            x = self.arrives(f"coisa {where}")
            with mock.patch.object(S.APPS, "use", lambda *a, **k: sentence):
                f = S.store_from_phone(x["id"], "u-ana", where)["feito"]
            self.assertEqual((f["dito"], f.get("desfaz")), (spoken, None), "o que já estava lá não sai pelo Desfazer")
        with self.assertRaisesRegex(ValueError, "Não dá mais"):
            S.back_from_phone(x["id"], "u-ana")

    def test_no_memoria(self):
        x = self.arrives("Senha nova\ndo portão")
        f = S.store_from_phone(x["id"], "u-ana", "memoria")["feito"]
        self.assertEqual([n for _, n, *_ in self.done], ["nova_folha", "novo_bloco", "nova_folha"], "o bloco nasce na primeira vez")
        self.assertEqual(self.done[-1][2], {"bloco": "Do celular", "texto": "Senha nova\nSenha nova\ndo portão"})
        self.assertEqual((f["dito"], f["desfaz"]), ("Foi para o MemorIA", ["memoria", "apagar_folha", {"folha": "f77"}]))
        S.save_config({"mandar_bloco": "b1"})
        self.page_no, self.done[:] = C.of_page(RECIPE), []
        f = S.store_from_phone(self.arrives("", "https://cozalume.exemplo/p")["id"], "u-ana", "memoria", "Pavê da Ana")["feito"]
        self.assertEqual(self.done, [("memoria", "receita_do_link", {"url": "https://cozalume.exemplo/p", "bloco": "b1"}, "Ana")])
        self.assertEqual((f["dito"], f["desfaz"][2]), ("A receita foi para o MemorIA", {"folha": "f78"}))
        # o site não deixa ler: a folha com o nome e o link; o bloco escolhido saiu: o «Do celular»
        self.refusal["receita_do_link"], self.blocks[:] = A.ToolError("O site não deixou ler."), [{"id": "b9", "nome": "Do celular"}]
        self.done.clear()
        S.store_from_phone(self.arrives("", "https://cozalume.exemplo/q")["id"], "u-ana", "memoria")
        self.assertEqual(self.done[-1][1:3], ("nova_folha", {"bloco": "Do celular", "texto": "Pavê de Chocolate\nhttps://cozalume.exemplo/q"}))
        self.refusal = {"nova_folha": A.ToolError("O bloco está arquivado.")}
        with self.assertRaisesRegex(ValueError, "arquivado"):
            S.store_from_phone(self.arrives("mais uma")["id"], "u-ana", "memoria")

    def test_o_app_que_nao_guarda(self):
        self.refusal["adicionar"] = A.ToolError("Não achei «Ração» no TMDB.")
        x = self.arrives("Ração")
        self.assertEqual(self.plays("Quero ver"), ("📥 Não guardei", "Ração\nOdisseIA: Não achei «Ração» no TMDB.", ["Lista de compras", "MemorIA", "Quero ver"]))
        self.refusal["por_na_lista"] = A.NoResponse("nada")
        self.assertEqual(self.plays("Lista de compras")[1], "Ração\nO EconomIA não respondeu. Tente de novo.")
        for where in ("nada", None, "x"):
            with self.assertRaisesRegex(ValueError, "não está ligado"):
                S.store_from_phone(x["id"], "u-ana", where)
        with self.assertRaisesRegex(ValueError, "já foi guardado ou saiu"):
            S.store_from_phone(x["id"], "u-beto", "compras")
        self.refusal.clear()
        S.store_from_phone(x["id"], "u-ana", "compras")
        for error, says in ((A.NoResponse("nada"), "não respondeu"), (A.ToolError("Não está na lista."), "Não está na lista")):
            self.refusal["tirar_da_lista"] = error
            with self.assertRaisesRegex(ValueError, says):
                S.back_from_phone(x["id"], "u-ana")
        S.undo_from_phone(x["id"], "desfazer", ANA)
        self.assertEqual(self.last()[:2], ("📥 Não desfiz", "Ração\nNão está na lista."))
        before = len(self.sent_posts)
        S.answer_from_phone("nao-existe", "compras", ANA)
        S.undo_from_phone("nao-existe", "desfazer", ANA)
        self.assertEqual(len(self.sent_posts), before)

    def test_so_nos_apps_que_a_pessoa_abre(self):
        close_app("memoria", ("u-beto",))
        self.addCleanup(os.remove, os.path.join(S.SHARE_DIR, "memoria", "acesso.json"))
        x = self.arrives("Lâmpada")
        self.assertEqual(self.last()[2], ["Lista de compras", "Quero ver"])
        S.answer_from_phone(x["id"], "memoria", ANA)
        self.assertEqual(self.last()[1], "Lâmpada\nEsse módulo não está ligado ao CorrerIA.")
        self.assertEqual(A.outside(), frozenset(), "o que é de um pedido não fica para o outro")


class TheRoutes(Home, Base):
    def j(self, full_path, body=None, login="u-ana"):
        st, r = request_url(self.url + "/api/" + full_path, "POST" if body is not None else "GET", body, hdr={**self.HDR, "X-Remote-User-Id": login})
        return st, json.loads(r)

    def test_a_lista_de_cada_um(self):
        x = self.arrives("Lâmpada Lume", "https://www.loja.exemplo/l")
        self.arrives("Do Beto", login="u-beto")
        st, r = self.j("celular")
        self.assertEqual((st, [(i["nome"], i["site"], i["texto"]) for i in r["itens"]], [o["nome"] for o in r["onde"]], r["janelas"]), (200, [("Lâmpada Lume", "loja.exemplo", "Lâmpada Lume")], ["Lista de compras", "MemorIA", "Quero ver"], []))
        st, r = self.j("celular/guardar", {"id": x["id"], "onde": "compras", "nome": " Lâmpada\nLume 9 W "})
        self.assertEqual((st, r["itens"], r["dito"], r["desfaz"]), (200, [], "Foi para a lista de compras", True))
        self.assertEqual(self.done[-1][2], {"produto": "Lâmpada Lume 9 W"})
        self.assertEqual(self.sent_posts[-1][1], S.approvals.remove(f"correria-celular-{x['id']}"), "a pergunta sai do celular")
        self.assertEqual(len(self.j("celular/voltar", {"id": x["id"]})[1]["itens"]), 1)
        self.assertEqual(self.j("celular/tirar", {"id": x["id"]}, "u-beto")[1]["itens"][0]["nome"], "Do Beto")
        self.assertEqual(len(self.j("celular")[1]["itens"]), 1, "ninguém tira o do outro")
        self.assertEqual(self.j("celular/tirar", {"id": x["id"]})[1]["itens"], [])
        self.assertEqual(self.j("celular/voltar", {"id": x["id"]})[1]["itens"][0]["nome"], "Lâmpada Lume")
        self.assertEqual(self.j("celular/guardar", {"id": "x", "onde": "compras"}), (400, {"erro": "Isso já foi guardado ou saiu da lista."}))
        self.assertEqual(self.j("celular/nada", {})[0], 404)

    def test_os_blocos_e_as_opcoes(self):
        self.assertEqual(self.j("celular/blocos"), (200, {"blocos": [{"id": "b1", "nome": "Receitas"}]}))
        self.refusal["resumo"] = A.NoResponse("nada")
        self.assertEqual(self.j("celular/blocos")[0], 502)
        os.remove(os.path.join(S.SHARE_DIR, "memoria", "correria.json"))
        S.APPS._when = 0
        self.assertEqual(self.j("celular/blocos"), (200, {"blocos": []}))
        st, e = self.j("config", {"mandar_bloco": " b1 "})
        self.assertEqual((st, e["celular"]["bloco"], e["celular"]["on"]), (200, "b1", True))
        self.assertEqual(self.j("config", {"mandar_bloco": 3})[0], 400)
        self.assertEqual(S.change_options({"mandar_do_celular": False}), "Opções mudadas: o Mandar do celular desligado.")
        self.assertIs(json.loads(S.options_text())["mandar_do_celular"], False)
        S.write_config(dict(S.load_config(), mandar_on="sim", mandar_bloco=3))
        self.assertEqual((S.load_config()["mandar_on"], S.load_config()["mandar_bloco"]), (False, ""))

    def test_as_janelas_que_recebem_o_nome(self):
        self.turns_on("cronologia")
        menu = [{"app": "cronologia", "nome": "CronologIA", "ligado": True, "tela": "/api/x", "painel": "/app/c", "novos": [{"tipo": "evento", "nome": "Compromisso"}, {"tipo": "remedio", "nome": "Remédio"}]},
                {"app": "memoria", "nome": "MemorIA", "ligado": True, "tela": "/api/y", "painel": "/app/m", "novos": [{"tipo": "folha", "nome": "Folha"}]}]
        file = os.path.join(S.SHARE_DIR, "cronologia", "integracao.json")
        with mock.patch.object(S, "add_with_screen", lambda: menu):
            self.assertEqual(S.phone_dialogs(), [], "um CronologIA de antes não recebe o nome")
            with open(file, "w", encoding="utf-8") as f:
                json.dump({"janela_com": ["nome", "data", "hora"]}, f)
            self.addCleanup(os.remove, file)
            self.assertEqual(S.phone_dialogs(), [{"v": "cronologia:evento", "app": "cronologia", "nome": "Compromisso"}])


class OnScreen(Home, TE.Base):
    height, fits, photo = T172.HomeUpToDate.height, T172.HomeUpToDate.fits, T172.HomeUpToDate.photo
    LOGIN = {"X-Remote-User-Id": "u-ana"}

    def go_to(self, wid=390, alt=844, theme_name="dark", **k):
        self.open_(width=wid, height=alt, **({} if wid >= 1000 else {"has_touch": True, "is_mobile": True}), **k)
        self.pg.set_extra_http_headers(self.LOGIN)
        self.pg.emulate_media(color_scheme=theme_name)
        self.pg.wait_for_function("CORRERIA_TESTE.S.e && CORRERIA_TESTE.S.ch.msgs !== null")  # a tela parou de se desenhar

    def more(self):
        self.pg.locator('#sidebar [data-a="lado-ir"][data-v="mais"], .header-bts [data-a="mais"]').locator("visible=true").first.click()

    def config(self):
        self.more()
        self.pg.click('[data-a="opcoes"]')
        self.pg.wait_for_selector("#celular .sw")

    def test_as_opcoes(self):
        S.save_config({"mandar_on": False})
        for wid, alt, theme_name in T172.SCREEN_LIST:
            with self.subTest(largura=wid):
                self.go_to(wid, alt, theme_name)
                self.config()
                self.assertEqual(self.pg.locator("#celular .sub-op").count(), 0)
                self.pg.click('#celular [data-a="celular-ligar"]')
                self.pg.wait_for_selector("#phone-blocks .chip")
                self.assertEqual(self.pg.locator("#phone-blocks .chip").all_inner_texts(), ["Do celular", "Receitas"])
                self.pg.click('#phone-blocks .chip:has-text("Receitas")')
                self.pg.wait_for_selector('#phone-blocks .chip.on:has-text("Receitas")')
                self.assertEqual(S.load_config()["mandar_bloco"], "b1")
                self.fits()
                self.pg.locator("#celular").evaluate("e => e.scrollIntoView({ block: 'start' })")
                self.photo(f"188-opcoes-{wid}")
                self.pg.click('#phone-blocks .chip:has-text("Do celular")')
                self.pg.wait_for_selector('#phone-blocks .chip.on:has-text("Do celular")')
                self.pg.click('#celular [data-a="celular-ligar"]')
                self.pg.wait_for_selector("#celular .sub-op", state="detached")

    def test_no_site_se_compartilha_com_o_aplicativo(self):
        """Sem o Home Assistant, o cartão aparece e diz CorrerIA; com ele também, os dois; dentro dele, só ele."""
        S.save_config({"mandar_on": True})
        self.go_to(320, 700)
        self.config()
        step = lambda: self.pg.locator("#celular ol li").nth(1).inner_text()  # noqa: E731
        self.pg.wait_for_selector("#celular ol li")
        self.assertEqual(step(), "Escolha Home Assistant.")
        for base, says in (("ha", "Escolha Home Assistant ou CorrerIA."), ("site", "Escolha CorrerIA, no celular com o aplicativo CorrerIA.")):
            no_site(self.pg, base=base)
            self.pg.wait_for_selector("#celular ol li")
            self.assertEqual(step(), says)
            self.fits()
        self.assertNotIn("Home Assistant", self.pg.inner_text("#celular"))
        self.assertNotIn("iPhone", self.pg.inner_text("#celular"), "o aplicativo do site é só do Android")
        self.pg.evaluate("CORRERIA_TESTE.S.tela = 'mais'; CORRERIA_TESTE.render()")
        self.pg.click('[data-a="tela-celular"]')
        self.pg.wait_for_selector("#cel-lista .empty-text")
        self.assertEqual(self.pg.inner_text("#cel-lista .empty-text"), "Nada para guardar. No celular, toque em Compartilhar e escolha CorrerIA.")

    def test_guardar_pela_tela(self):
        for wid, alt, theme_name in T172.SCREEN_LIST:
            with self.subTest(largura=wid):
                self.go_to(wid, alt, theme_name)
                self.page_no = {}
                self.arrives("Capinha Lume azul", f"https://www.loja.exemplo/capinha-{wid}")
                x = self.arrives("A Ilha Azul (2019), o filme de que a Carla falou no almoço de domingo", f"https://lumevideo.exemplo/titulo/a-ilha-azul?w={wid}")
                self.more()
                self.pg.click('[data-a="tela-celular"]')
                self.pg.wait_for_selector("#cel-lista li")
                self.assertEqual(self.pg.locator("#cel-lista li").count(), 2)
                self.fits()
                self.photo(f"188-lista-{wid}")
                self.pg.click(f'[data-cel="{x["id"]}"] [data-a="cel-abrir"]')
                self.pg.wait_for_selector("#window #phone-where .btn")
                self.assertEqual(self.pg.locator("#phone-where .btn").all_inner_texts(), ["Lista de compras", "MemorIA", "Quero ver"])
                self.assertEqual(self.pg.locator("#window a").get_attribute("href"), x["url"])
                self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#phone-where .btn')].filter(b => b.scrollWidth > b.clientWidth + 1).length"), 0)
                m = self.pg.evaluate("""() => { const r = s => document.querySelector(s).getBoundingClientRect(), b = [...document.querySelectorAll('#phone-where .btn')].map(x => x.getBoundingClientRect());
                    return { linhas: new Set(b.map(x => Math.round(x.top))).size, fim: Math.round(r('#phone-where').right - Math.max(...b.map(x => x.right))), ultimo: Math.round(r('#phone-where').right - b.at(-1).right),
                        icone: Math.abs(r('#window .phone-text svg').top - r('#window .phone-text a').top) < 8, dobra: document.querySelectorAll('#window .fold-field').length }; }""")
                self.assertEqual(m, {"linhas": {390: 2, 320: 3, 1280: 1}[wid], "fim": 0, "ultimo": 0, "icone": True, "dobra": 0}, "os lugares sem buraco, e o nome não fecha")
                self.photo(f"188-janela-{wid}")
                self.pg.click("#f-phone-name")  # no celular, o campo só recebe o foco pelo toque
                self.pg.fill("#f-phone-name", "")
                self.pg.click('#phone-where [data-v="quero"]')
                self.notice("Escreva o nome.")
                self.pg.fill("#f-phone-name", "A Ilha Azul (2019)")
                self.pg.click('#phone-where [data-v="quero"]')
                self.notice("Foi para o Quero ver")
                self.assertEqual(self.done[-1][1:], ("adicionar", {"nome": "A Ilha Azul", "situacao": "quero", "ano": 2019}, "Ana"))
                self.pg.wait_for_function("document.querySelectorAll('#cel-lista li').length === 1 && !document.querySelector('#window .window')")
                self.pg.click('.toast button, #toast button')
                self.pg.wait_for_function("document.querySelectorAll('#cel-lista li').length === 2")
                for _ in range(2):
                    self.pg.locator('#cel-lista [data-a="cel-tirar"]').first.click()
                    self.pg.wait_for_timeout(400)
                self.pg.wait_for_selector("#cel-lista .empty-text")
                self.photo(f"188-vazio-{wid}")

    def test_o_toque_no_aviso(self):
        x = self.arrives("Lâmpada Lume")
        self.go_to()
        self.pg.evaluate("id => { CORRERIA_TESTE.S.celQuer = id; }", x["id"])
        self.more()
        self.pg.click('[data-a="tela-celular"]')
        self.pg.wait_for_selector("#window #f-phone-name")
        self.assertEqual(self.pg.input_value("#f-phone-name"), "Lâmpada Lume")
        self.pg.evaluate("CORRERIA_TESTE.S.celQuer = 'outro'; CORRERIA_TESTE.S.cel = null; CORRERIA_TESTE.S.janela = ''; CORRERIA_TESTE.render()")
        self.notice("Isso já foi guardado ou saiu da lista.")

    def test_a_janela_do_outro_app(self):
        self.arrives("Consulta do Davi")
        menu = [{"app": "cronologia", "nome": "CronologIA", "ligado": True, "tela": self.url + "/nada", "painel": "/app/c", "novos": [{"tipo": "evento", "nome": "Compromisso"}]}]
        with mock.patch.object(S, "add_with_screen", lambda: menu), mock.patch.object(S, "phone_dialogs", lambda: [{"v": "cronologia:evento", "app": "cronologia", "nome": "Compromisso"}]):
            self.go_to()
            self.more()
            self.pg.click('[data-a="tela-celular"]')
            self.pg.click('[data-a="cel-abrir"]')
            self.pg.fill("#f-phone-name", "Consulta do Davi & Ana")
            self.pg.click('#phone-where [data-v="cronologia:evento"]')
            self.assertEqual(self.pg.evaluate("CORRERIA_TESTE.S.novo.src.split('/?')[1]"), "novo=evento&janela=1&nome=Consulta%20do%20Davi%20%26%20Ana")
            self.pg.evaluate("CORRERIA_TESTE.S.novo.salvou()")
            self.notice("Salvo no CronologIA")
        self.assertEqual(S.SENT_ITEMS.is_waiting("u-ana"), [])


class TheListening(unittest.TestCase):
    def test_liga_de_novo_quando_cai_e_para_com_a_chave(self):
        times, arrived, slept, on = [], [], [], [True]

        def listen(url, token, kind, is_ready, receives, follows):
            times.append(kind)
            is_ready()
            if len(times) < 3:
                raise OSError("caiu")
            receives(came("oi"))
            on[0] = False
        with mock.patch.object(S.ws_ha, "listen", listen), mock.patch.object(S, "load_config", lambda: {"mandar_on": on[0]}), mock.patch.object(S, "arrived_from_phone", arrived.append), \
                mock.patch.object(S, "TOKEN", "t"), mock.patch.dict(S._listen_phone, linha=None):
            S.listen_phone()
            row = S._listen_phone["linha"]
            S.listen_phone()
            with mock.patch.object(S, "log"):
                S._phone_loop(slept.append)
            row.join(12)
            end = time.monotonic() + 3
            while not arrived and time.monotonic() < end:
                time.sleep(0.01)
            S.listen_phone()
        self.assertEqual(set(times), {"mobile_app.share"})
        self.assertTrue(slept)
        self.assertEqual(arrived[0]["data"]["text"], "oi")
        self.assertFalse(row.is_alive())


if __name__ == "__main__":
    unittest.main()
