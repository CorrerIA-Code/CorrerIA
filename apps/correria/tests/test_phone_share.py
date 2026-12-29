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

from tests.test_board import Base, S, pedir_url
from tests.base import AppFalso, no_site, pasta_temp
from tests.test_who_can_open import fecha_app
import tests.test_screen_states as TE
import tests.test_screen_last_backup as T172
from integrations import apps as A
from integrations import phone_share as C

ANA = {"id": "person.ana", "nome": "Ana", "usuario": "u-ana", "celulares": ["mobile_app_ana"]}
BETO = {"id": "person.beto", "nome": "Beto", "usuario": "u-beto", "celulares": ["mobile_app_beto", "mobile_app_tablet"]}
PRODUTO = '<html><head><title>x</title><meta property="og:title" content="Ração Lume Gatos 7,5 kg | Loja Sol"><meta property="og:site_name" content="Loja Sol"></head>'
RECEITA = '<title>Receita de Pavê de Chocolate - Cozalume</title><script type="application/ld+json">{"@context":"https://schema.org","@type":"Recipe","name":"Pavê"}</script>'


def veio(texto="", url="", login="u-ana", **mais):
    return {"event_type": C.EVENTO, "data": {"text": texto, **({"url": url} if url else {}), **mais}, "context": {"user_id": login}}


def pagina(html, tipo="text/html; charset=utf-8"):
    def abre(req, timeout=0):
        r = io.BytesIO(html.encode("utf-8"))
        r.headers = Message()
        r.headers["Content-Type"] = tipo
        return r
    return abre


class AsRegras(unittest.TestCase):
    def test_o_evento(self):
        e = C.ler(veio("Olha só isso https://loja.exemplo/racao-lume?x=1.", subject="Ração Lume\nGatos"))
        self.assertEqual(e, {"login": "u-ana", "url": "https://loja.exemplo/racao-lume?x=1", "texto": "Olha só isso .", "titulo": "Ração Lume Gatos"})
        self.assertEqual(C.ler(veio("nota", "https://loja.exemplo/a", entered="para sábado"))["texto"], "para sábado\nnota", "no iPhone, o que se escreveu ao mandar")
        for ruim in (veio(), veio("x", login=""), {}, {"data": [], "context": {}}, veio("  \u200b ")):
            self.assertIsNone(C.ler(ruim))

    def test_so_um_endereco_da_internet_e_link(self):
        for ruim in ("javascript:alert(1)", "file:///etc/passwd", "http://roteador/", "https://ana:senha@loja.exemplo/", "https://loja.exemplo/" + "a" * 2000, "http://[x", "", None):
            self.assertEqual(C.link(ruim), "", ruim)
        self.assertEqual(C.link(" https://loja.exemplo/a "), "https://loja.exemplo/a")

    def test_o_nome_sem_o_site_nem_a_propaganda(self):
        for titulo, url, site, certo in (
                ("Ração Lume Gatos 7,5 kg | Loja Sol", "https://www.lojasol.exemplo/r", "Loja Sol", "Ração Lume Gatos 7,5 kg"),
                ("Lojasol.com.br: Fone Lume Bluetooth, Preto", "https://www.lojasol.com.br/r", "", "Fone Lume Bluetooth, Preto"),
                ("Receita de pavê de chocolate - Cozalume", "https://cozalume.exemplo/p", "", "Pavê de chocolate"),
                ("Assistir A Ilha Azul - filme completo online", "https://lumevideo.exemplo/x", "Lume Vídeo", "A Ilha Azul"),
                ("Loja Sol", "https://lojasol.exemplo", "Loja Sol", "Loja Sol"),
                ("Caf&eacute; Lume &amp; Leite", "https://a.exemplo", "", "Café Lume & Leite")):
            self.assertEqual(C.enxuga(titulo, url, site), certo)

    def test_de_onde_vem_o_nome(self):
        it = {"url": "https://loja.exemplo/racao-lume-gatos/p", "texto": "Comprar Lençol Aurora", "titulo": "Ração Lume"}
        self.assertEqual(C.nome(it, {"titulo": "Ração Lume Gatos", "site": ""}), "Ração Lume Gatos")
        self.assertEqual(C.nome(it, {"titulo": "Access Denied"}), "Ração Lume", "a página que barra o programa não dá o nome")
        self.assertEqual(C.nome({**it, "titulo": ""}), "Lençol Aurora")
        self.assertEqual(C.nome({**it, "titulo": "", "texto": ""}), "Racao lume gatos")
        self.assertEqual(C.nome({**it, "url": "https://www.loja.exemplo/", "titulo": "", "texto": ""}), "loja.exemplo")
        self.assertEqual(C.nome({"url": "", "titulo": "", "texto": "!!"}), "O que veio do celular")
        self.assertEqual((C.site("http://[x"), C.do_endereco("http://[x")), ("", ""))

    def test_a_pagina(self):
        self.assertEqual(C.abrir("https://a.exemplo", pagina(PRODUTO)), {"titulo": "Ração Lume Gatos 7,5 kg | Loja Sol", "site": "Loja Sol", "receita": False})
        self.assertTrue(C.abrir("https://a.exemplo", pagina(RECEITA))["receita"])
        self.assertEqual(C.abrir("https://a.exemplo", pagina("%PDF", "application/pdf")), {})
        self.assertEqual(C.abrir("https://a.exemplo", pagina("<title>Oi casa</title>", "text/html; charset=nada"))["titulo"], "Oi casa")
        self.assertEqual(C.abrir("https://a.exemplo", mock.Mock(side_effect=urllib.error.URLError("fora do ar"))), {})
        with mock.patch.object(C.internet.socket, "getaddrinfo", side_effect=AssertionError("nem procura")):
            self.assertEqual(C.abrir("http://127.0.0.1/config"), {}, "a rede da casa não abre")

    def test_o_ano_e_a_folha(self):
        for t, certo in (("Mar Alto: Parte Dois (2024)", ("Mar Alto: Parte Dois", 2024)), ("A Ilha Azul (série de TV, 2019–)", ("A Ilha Azul", 2019)), ("1917", ("1917", None)), ("(2024)", ("(2024)", 2024))):
            self.assertEqual(C.titulo_e_ano(t), certo)
        self.assertEqual(C.folha({"nome": "Pavê", "url": "https://a.exemplo", "texto": "pavê!"}), "Pavê\nhttps://a.exemplo")
        self.assertEqual(C.folha({"nome": "Recado", "url": "", "texto": "duas\nlinhas"}), "Recado\nduas\nlinhas")


class OsMandados(unittest.TestCase):
    def setUp(self):
        self.hora, self.guardado = 1000.0, None
        self.m = C.Mandados(lambda: self.guardado, lambda L: setattr(self, "guardado", json.loads(json.dumps(L))), lambda: self.hora)

    def por(self, texto="oi", login="u-ana"):
        return self.m.por({"login": login, "url": "", "texto": texto, "nome": texto})

    def test_cada_um_ve_o_seu_e_o_velho_sai(self):
        a = self.por()
        self.assertIsNone(self.por(), "o mesmo, duas vezes seguidas")
        self.por(login="u-beto")
        self.assertEqual([x["login"] for x in self.m.esperando("u-ana")], ["u-ana"])
        self.assertIsNone(self.m.item(a["id"], "u-beto"))
        self.m.mudar(a["id"], feito={"onde": "compras", "em": self.hora})
        self.assertEqual(self.m.esperando("u-ana"), [])
        self.assertTrue(self.m.item(a["id"], "u-ana"), "por um dia, para o Desfazer")
        self.hora += C.DESFAZ_ATE + 1
        self.assertIsNone(self.m.item(a["id"], "u-ana"))
        self.assertIsNone(self.m.mudar(a["id"], feito=None))
        self.hora += C.GUARDA_DIAS * 86400
        self.assertEqual(self.m.esperando("u-beto"), [])

    def test_um_celular_com_defeito_nao_enche_a_lista(self):
        feitos = [self.por(f"t{i}") for i in range(C.POR_HORA + 3)]
        self.assertEqual(sum(1 for x in feitos if x), C.POR_HORA)
        self.guardado = [{"id": 3}, "x", None]
        self.assertEqual(self.m.esperando("u-ana"), [], "um arquivo torto não derruba")

    def test_so_um_guarda(self):
        with self.m.so_um("a1"):
            with self.assertRaisesRegex(ValueError, "Já estou guardando"), self.m.so_um("a1"):
                pass
        with self.m.so_um("a1"):
            pass


F = {"economia": ("por_na_lista", "tirar_da_lista", "resumo"), "memoria": ("nova_folha", "receita_do_link", "novo_bloco", "apagar_folha", "resumo"), "odisseia": ("adicionar", "apagar"), "cronologia": ("agenda",)}
NOMES = {k: n for k, n, _ in A.FAMILIA}


class Casa:
    """A casa inventada com os três apps e os celulares da Ana e do Beto."""

    def setUp(self):
        super().setUp()
        self.idos, self.feitos, self.blocos = [], [], [{"id": "b1", "nome": "Receitas"}]
        self.recusa, self.pag = {}, {}
        novo = C.Mandados(lambda: S.ler_json(self.arq).get("itens"), lambda L: S.gravar_arquivo(self.arq, json.dumps({"itens": L})))
        self.arq = os.path.join(pasta_temp(self), "do_celular.json")
        for p in (mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "MANDADOS", novo), mock.patch.object(S, "CELULAR_ARQ", self.arq), mock.patch.object(S, "ouvir_celular", lambda: None),
                  mock.patch.object(S, "pessoas_com_celular", lambda forcar=False: [ANA, BETO]), mock.patch.object(S, "pessoas_ha", lambda: [ANA, BETO]), mock.patch.object(S, "atalho", lambda: "/app/abc"),
                  mock.patch.object(S, "ha_post", lambda c, corpo, timeout=0: self.idos.append((c.rsplit("_", 1)[1], corpo)) or {}), mock.patch.object(S.phone_share, "abrir", lambda url: self.pag),
                  mock.patch.object(S.BOTOES, "_ouvindo", lambda *a: None), mock.patch.object(S, "ha_get", lambda *a, **k: []), mock.patch.object(S, "ha_texto", lambda *a, **k: "")):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(S.BOTOES.esquecer)
        for app in ("economia", "memoria", "odisseia"):
            self.liga(app, {"receita": True} if app == "memoria" else None)
        p = mock.patch.object(S.APPS, "usar", self.usar)
        p.start()
        self.addCleanup(p.stop)
        S.salvar_config({"mandar_on": True})
        self.addCleanup(S.salvar_config, {"mandar_on": False, "mandar_bloco": ""})

    def liga(self, app, recursos=None):
        a = AppFalso(NOMES[app], [{"nome": n, "titulo": n, "descricao": n, "entrada": {"type": "object"}, "grava": True, "apaga": False} for n in F[app]])
        self.addCleanup(a.fechar)
        a.publicar(S.SHARE_DIR, app, recursos=recursos)
        self.addCleanup(lambda: os.path.exists(os.path.join(S.SHARE_DIR, app, "correria.json")) and os.remove(os.path.join(S.SHARE_DIR, app, "correria.json")))
        S.APPS._quando = 0

    def usar(self, app, nome, args, pessoa, cliente, *a, **k):
        self.feitos.append((app["app"], nome, args, pessoa.get("nome")))
        if nome in self.recusa:
            raise self.recusa[nome]
        if "bloco" in args and args["bloco"] not in [x for b in self.blocos for x in b.values()]:
            raise A.ErroFerramenta(f"Bloco não encontrado: {args['bloco']}.")
        if nome == "novo_bloco":
            self.blocos.append({"id": "b9", "nome": args["nome"]})
        return {"por_na_lista": "Pus Ração Lume na lista Semanal.", "nova_folha": "Folha criada: folha 1 de Do celular (“Pavê”). id: f77", "receita_do_link": "Folha criada com a receita de Cozalume: folha 2. id: f78",
                "adicionar": "Adicionado: - t12 | A Ilha Azul (2019) · filme · Quero ver", "resumo": json.dumps({"blocos": [*self.blocos, {"nome": "sem id"}, 3]})}.get(nome, "Feito.")

    def chega(self, texto="", url="", **mais):
        return S.chegou_do_celular(veio(texto, url, **mais))

    def toca(self, titulo, cel="ana", login="u-ana"):
        """O toque num botão do último aviso daquele celular."""
        corpo = next(c for q, c in reversed(self.idos) if q == cel and c["data"].get("actions"))
        acao = next(x["action"] for x in corpo["data"]["actions"] if x["title"] == titulo)
        antes = len(self.idos)
        foi = S.BOTOES.responder({"data": {"action": acao}, "context": {"user_id": login}})
        fim = time.monotonic() + 5
        while foi and len(self.idos) == antes and time.monotonic() < fim:
            time.sleep(0.01)
        return self.ultimo(cel) if foi else None

    def ultimo(self, cel="ana"):
        c = next(c for q, c in reversed(self.idos) if q == cel)
        return c["title"].replace("CorrerIA · ", ""), c["message"], [x["title"] for x in c["data"].get("actions", [])]


class NoServidor(Casa, Base):
    def test_a_pergunta_no_celular(self):
        self.pag = C.da_pagina(PRODUTO)
        x = self.chega("Olha", "https://loja.exemplo/r")
        self.assertEqual(self.ultimo(), ("📥 Onde guardar?", "Ração Lume Gatos 7,5 kg", ["Lista de compras", "MemorIA", "Quero ver"]))
        d = self.idos[0][1]["data"]
        self.assertEqual((d["url"], d["tag"], d["channel"], len(self.idos)), (f"/app/abc/celular/{x['id']}", f"correria-celular-{x['id']}", "Mandar do celular", 1))
        self.assertEqual(self.toca("Lista de compras"), ("📥 Foi para a lista de compras", "Ração Lume Gatos 7,5 kg", ["Desfazer"]))
        self.assertEqual(self.feitos, [("economia", "por_na_lista", {"produto": "Ração Lume Gatos 7,5 kg"}, "Ana")])
        self.assertEqual(S.MANDADOS.esperando("u-ana"), [])
        self.assertEqual(self.toca("Desfazer")[0], "📥 Desfeito. Onde guardar?")
        self.assertEqual(self.feitos[-1][:3], ("economia", "tirar_da_lista", {"produto": "Ração Lume Gatos 7,5 kg"}))
        self.assertEqual(len(S.MANDADOS.esperando("u-ana")), 1)
        self.assertEqual(self.toca("Quero ver"), ("📥 Foi para o Quero ver", "A Ilha Azul (2019)", ["Desfazer"]))

    def test_os_dois_celulares_do_beto(self):
        self.chega("Lâmpada Lume", login="u-beto")
        self.assertEqual([q for q, _ in self.idos], ["beto", "tablet"])
        self.assertIsNone(self.toca("MemorIA", "beto", "u-ana"), "o toque de outro login não vale")
        self.assertTrue(self.toca("Lista de compras", "tablet", "u-beto"))

    def test_o_que_nao_entra(self):
        self.assertIsNone(self.chega())
        self.assertIsNone(self.chega("oi", login="u-tablet"), "um login que não é de uma pessoa")
        self.assertTrue(self.chega("oi casa"))
        self.assertIsNone(self.chega("oi casa"), "o mesmo, de novo")
        S.salvar_config({"mandar_on": False})
        self.assertIsNone(self.chega("outra coisa"))
        self.assertEqual(len(self.idos), 1)

    def test_o_que_ja_estava_la(self):
        for onde, frase, dito in (("compras", "Ração Lume já está na lista Semanal.", "Já estava na lista de compras"), ("quero", "Já está na lista: - t12 | A Ilha Azul · filme · visto", "Já estava no OdisseIA")):
            x = self.chega(f"coisa {onde}")
            with mock.patch.object(S.APPS, "usar", lambda *a, **k: frase):
                f = S.guardar_do_celular(x["id"], "u-ana", onde)["feito"]
            self.assertEqual((f["dito"], f.get("desfaz")), (dito, None), "o que já estava lá não sai pelo Desfazer")
        with self.assertRaisesRegex(ValueError, "Não dá mais"):
            S.voltar_do_celular(x["id"], "u-ana")

    def test_no_memoria(self):
        x = self.chega("Senha nova\ndo portão")
        f = S.guardar_do_celular(x["id"], "u-ana", "memoria")["feito"]
        self.assertEqual([n for _, n, *_ in self.feitos], ["nova_folha", "novo_bloco", "nova_folha"], "o bloco nasce na primeira vez")
        self.assertEqual(self.feitos[-1][2], {"bloco": "Do celular", "texto": "Senha nova\nSenha nova\ndo portão"})
        self.assertEqual((f["dito"], f["desfaz"]), ("Foi para o MemorIA", ["memoria", "apagar_folha", {"folha": "f77"}]))
        S.salvar_config({"mandar_bloco": "b1"})
        self.pag, self.feitos[:] = C.da_pagina(RECEITA), []
        f = S.guardar_do_celular(self.chega("", "https://cozalume.exemplo/p")["id"], "u-ana", "memoria", "Pavê da Ana")["feito"]
        self.assertEqual(self.feitos, [("memoria", "receita_do_link", {"url": "https://cozalume.exemplo/p", "bloco": "b1"}, "Ana")])
        self.assertEqual((f["dito"], f["desfaz"][2]), ("A receita foi para o MemorIA", {"folha": "f78"}))
        # o site não deixa ler: a folha com o nome e o link; o bloco escolhido saiu: o «Do celular»
        self.recusa["receita_do_link"], self.blocos[:] = A.ErroFerramenta("O site não deixou ler."), [{"id": "b9", "nome": "Do celular"}]
        self.feitos.clear()
        S.guardar_do_celular(self.chega("", "https://cozalume.exemplo/q")["id"], "u-ana", "memoria")
        self.assertEqual(self.feitos[-1][1:3], ("nova_folha", {"bloco": "Do celular", "texto": "Pavê de Chocolate\nhttps://cozalume.exemplo/q"}))
        self.recusa = {"nova_folha": A.ErroFerramenta("O bloco está arquivado.")}
        with self.assertRaisesRegex(ValueError, "arquivado"):
            S.guardar_do_celular(self.chega("mais uma")["id"], "u-ana", "memoria")

    def test_o_app_que_nao_guarda(self):
        self.recusa["adicionar"] = A.ErroFerramenta("Não achei «Ração» no TMDB.")
        x = self.chega("Ração")
        self.assertEqual(self.toca("Quero ver"), ("📥 Não guardei", "Ração\nOdisseIA: Não achei «Ração» no TMDB.", ["Lista de compras", "MemorIA", "Quero ver"]))
        self.recusa["por_na_lista"] = A.SemResposta("nada")
        self.assertEqual(self.toca("Lista de compras")[1], "Ração\nO EconomIA não respondeu. Tente de novo.")
        for onde in ("nada", None, "x"):
            with self.assertRaisesRegex(ValueError, "não está ligado"):
                S.guardar_do_celular(x["id"], "u-ana", onde)
        with self.assertRaisesRegex(ValueError, "já foi guardado ou saiu"):
            S.guardar_do_celular(x["id"], "u-beto", "compras")
        self.recusa.clear()
        S.guardar_do_celular(x["id"], "u-ana", "compras")
        for erro, diz in ((A.SemResposta("nada"), "não respondeu"), (A.ErroFerramenta("Não está na lista."), "Não está na lista")):
            self.recusa["tirar_da_lista"] = erro
            with self.assertRaisesRegex(ValueError, diz):
                S.voltar_do_celular(x["id"], "u-ana")
        S.desfazer_do_celular(x["id"], "desfazer", ANA)
        self.assertEqual(self.ultimo()[:2], ("📥 Não desfiz", "Ração\nNão está na lista."))
        antes = len(self.idos)
        S.responder_do_celular("nao-existe", "compras", ANA)
        S.desfazer_do_celular("nao-existe", "desfazer", ANA)
        self.assertEqual(len(self.idos), antes)

    def test_so_nos_apps_que_a_pessoa_abre(self):
        fecha_app("memoria", ("u-beto",))
        self.addCleanup(os.remove, os.path.join(S.SHARE_DIR, "memoria", "acesso.json"))
        x = self.chega("Lâmpada")
        self.assertEqual(self.ultimo()[2], ["Lista de compras", "Quero ver"])
        S.responder_do_celular(x["id"], "memoria", ANA)
        self.assertEqual(self.ultimo()[1], "Lâmpada\nEsse módulo não está ligado ao CorrerIA.")
        self.assertEqual(A.fora(), frozenset(), "o que é de um pedido não fica para o outro")


class AsRotas(Casa, Base):
    def j(self, caminho, corpo=None, login="u-ana"):
        st, r = pedir_url(self.url + "/api/" + caminho, "POST" if corpo is not None else "GET", corpo, cab={**self.CAB, "X-Remote-User-Id": login})
        return st, json.loads(r)

    def test_a_lista_de_cada_um(self):
        x = self.chega("Lâmpada Lume", "https://www.loja.exemplo/l")
        self.chega("Do Beto", login="u-beto")
        st, r = self.j("celular")
        self.assertEqual((st, [(i["nome"], i["site"], i["texto"]) for i in r["itens"]], [o["nome"] for o in r["onde"]], r["janelas"]), (200, [("Lâmpada Lume", "loja.exemplo", "Lâmpada Lume")], ["Lista de compras", "MemorIA", "Quero ver"], []))
        st, r = self.j("celular/guardar", {"id": x["id"], "onde": "compras", "nome": " Lâmpada\nLume 9 W "})
        self.assertEqual((st, r["itens"], r["dito"], r["desfaz"]), (200, [], "Foi para a lista de compras", True))
        self.assertEqual(self.feitos[-1][2], {"produto": "Lâmpada Lume 9 W"})
        self.assertEqual(self.idos[-1][1], S.approvals.tirar(f"correria-celular-{x['id']}"), "a pergunta sai do celular")
        self.assertEqual(len(self.j("celular/voltar", {"id": x["id"]})[1]["itens"]), 1)
        self.assertEqual(self.j("celular/tirar", {"id": x["id"]}, "u-beto")[1]["itens"][0]["nome"], "Do Beto")
        self.assertEqual(len(self.j("celular")[1]["itens"]), 1, "ninguém tira o do outro")
        self.assertEqual(self.j("celular/tirar", {"id": x["id"]})[1]["itens"], [])
        self.assertEqual(self.j("celular/voltar", {"id": x["id"]})[1]["itens"][0]["nome"], "Lâmpada Lume")
        self.assertEqual(self.j("celular/guardar", {"id": "x", "onde": "compras"}), (400, {"erro": "Isso já foi guardado ou saiu da lista."}))
        self.assertEqual(self.j("celular/nada", {})[0], 404)

    def test_os_blocos_e_as_opcoes(self):
        self.assertEqual(self.j("celular/blocos"), (200, {"blocos": [{"id": "b1", "nome": "Receitas"}]}))
        self.recusa["resumo"] = A.SemResposta("nada")
        self.assertEqual(self.j("celular/blocos")[0], 502)
        os.remove(os.path.join(S.SHARE_DIR, "memoria", "correria.json"))
        S.APPS._quando = 0
        self.assertEqual(self.j("celular/blocos"), (200, {"blocos": []}))
        st, e = self.j("config", {"mandar_bloco": " b1 "})
        self.assertEqual((st, e["celular"]["bloco"], e["celular"]["on"]), (200, "b1", True))
        self.assertEqual(self.j("config", {"mandar_bloco": 3})[0], 400)
        self.assertEqual(S.mudar_opcoes({"mandar_do_celular": False}), "Opções mudadas: o Mandar do celular desligado.")
        self.assertIs(json.loads(S.texto_opcoes())["mandar_do_celular"], False)
        S.gravar_config(dict(S.ler_config(), mandar_on="sim", mandar_bloco=3))
        self.assertEqual((S.ler_config()["mandar_on"], S.ler_config()["mandar_bloco"]), (False, ""))

    def test_as_janelas_que_recebem_o_nome(self):
        self.liga("cronologia")
        menu = [{"app": "cronologia", "nome": "CronologIA", "ligado": True, "tela": "/api/x", "painel": "/app/c", "novos": [{"tipo": "evento", "nome": "Compromisso"}, {"tipo": "remedio", "nome": "Remédio"}]},
                {"app": "memoria", "nome": "MemorIA", "ligado": True, "tela": "/api/y", "painel": "/app/m", "novos": [{"tipo": "folha", "nome": "Folha"}]}]
        arq = os.path.join(S.SHARE_DIR, "cronologia", "integracao.json")
        with mock.patch.object(S, "adicionar_com_tela", lambda: menu):
            self.assertEqual(S.janelas_do_celular(), [], "um CronologIA de antes não recebe o nome")
            with open(arq, "w", encoding="utf-8") as f:
                json.dump({"janela_com": ["nome", "data", "hora"]}, f)
            self.addCleanup(os.remove, arq)
            self.assertEqual(S.janelas_do_celular(), [{"v": "cronologia:evento", "app": "cronologia", "nome": "Compromisso"}])


class NaTela(Casa, TE.Base):
    altura, cabe, foto = T172.CasaEmDia.altura, T172.CasaEmDia.cabe, T172.CasaEmDia.foto
    LOGIN = {"X-Remote-User-Id": "u-ana"}

    def ir(self, larg=390, alt=844, tema="dark", **k):
        self.abrir(largura=larg, altura=alt, **({} if larg >= 1000 else {"has_touch": True, "is_mobile": True}), **k)
        self.pg.set_extra_http_headers(self.LOGIN)
        self.pg.emulate_media(color_scheme=tema)
        self.pg.wait_for_function("CORRERIA_TESTE.S.e && CORRERIA_TESTE.S.ch.msgs !== null")  # a tela parou de se desenhar

    def mais(self):
        self.pg.locator('#lado [data-a="lado-ir"][data-v="mais"], .cab-bts [data-a="mais"]').locator("visible=true").first.click()

    def config(self):
        self.mais()
        self.pg.click('[data-a="opcoes"]')
        self.pg.wait_for_selector("#celular .sw")

    def test_as_opcoes(self):
        S.salvar_config({"mandar_on": False})
        for larg, alt, tema in T172.TELAS:
            with self.subTest(largura=larg):
                self.ir(larg, alt, tema)
                self.config()
                self.assertEqual(self.pg.locator("#celular .sub-op").count(), 0)
                self.pg.click('#celular [data-a="celular-ligar"]')
                self.pg.wait_for_selector("#celular-blocos .chip")
                self.assertEqual(self.pg.locator("#celular-blocos .chip").all_inner_texts(), ["Do celular", "Receitas"])
                self.pg.click('#celular-blocos .chip:has-text("Receitas")')
                self.pg.wait_for_selector('#celular-blocos .chip.on:has-text("Receitas")')
                self.assertEqual(S.ler_config()["mandar_bloco"], "b1")
                self.cabe()
                self.pg.locator("#celular").evaluate("e => e.scrollIntoView({ block: 'start' })")
                self.foto(f"188-opcoes-{larg}")
                self.pg.click('#celular-blocos .chip:has-text("Do celular")')
                self.pg.wait_for_selector('#celular-blocos .chip.on:has-text("Do celular")')
                self.pg.click('#celular [data-a="celular-ligar"]')
                self.pg.wait_for_selector("#celular .sub-op", state="detached")

    def test_no_site_se_compartilha_com_o_aplicativo(self):
        """Sem o Home Assistant, o cartão aparece e diz CorrerIA; com ele também, os dois; dentro dele, só ele."""
        S.salvar_config({"mandar_on": True})
        self.ir(320, 700)
        self.config()
        passo = lambda: self.pg.locator("#celular ol li").nth(1).inner_text()  # noqa: E731
        self.pg.wait_for_selector("#celular ol li")
        self.assertEqual(passo(), "Escolha Home Assistant.")
        for base, diz in (("ha", "Escolha Home Assistant ou CorrerIA."), ("site", "Escolha CorrerIA, no celular com o aplicativo CorrerIA.")):
            no_site(self.pg, base=base)
            self.pg.wait_for_selector("#celular ol li")
            self.assertEqual(passo(), diz)
            self.cabe()
        self.assertNotIn("Home Assistant", self.pg.inner_text("#celular"))
        self.assertNotIn("iPhone", self.pg.inner_text("#celular"), "o aplicativo do site é só do Android")
        self.pg.evaluate("CORRERIA_TESTE.S.tela = 'mais'; CORRERIA_TESTE.render()")
        self.pg.click('[data-a="tela-celular"]')
        self.pg.wait_for_selector("#cel-lista .vazio")
        self.assertEqual(self.pg.inner_text("#cel-lista .vazio"), "Nada para guardar. No celular, toque em Compartilhar e escolha CorrerIA.")

    def test_guardar_pela_tela(self):
        for larg, alt, tema in T172.TELAS:
            with self.subTest(largura=larg):
                self.ir(larg, alt, tema)
                self.pag = {}
                self.chega("Capinha Lume azul", f"https://www.loja.exemplo/capinha-{larg}")
                x = self.chega("A Ilha Azul (2019), o filme de que a Carla falou no almoço de domingo", f"https://lumevideo.exemplo/titulo/a-ilha-azul?w={larg}")
                self.mais()
                self.pg.click('[data-a="tela-celular"]')
                self.pg.wait_for_selector("#cel-lista li")
                self.assertEqual(self.pg.locator("#cel-lista li").count(), 2)
                self.cabe()
                self.foto(f"188-lista-{larg}")
                self.pg.click(f'[data-cel="{x["id"]}"] [data-a="cel-abrir"]')
                self.pg.wait_for_selector("#janela #cel-onde .btn")
                self.assertEqual(self.pg.locator("#cel-onde .btn").all_inner_texts(), ["Lista de compras", "MemorIA", "Quero ver"])
                self.assertEqual(self.pg.locator("#janela a").get_attribute("href"), x["url"])
                self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#cel-onde .btn')].filter(b => b.scrollWidth > b.clientWidth + 1).length"), 0)
                m = self.pg.evaluate("""() => { const r = s => document.querySelector(s).getBoundingClientRect(), b = [...document.querySelectorAll('#cel-onde .btn')].map(x => x.getBoundingClientRect());
                    return { linhas: new Set(b.map(x => Math.round(x.top))).size, fim: Math.round(r('#cel-onde').right - Math.max(...b.map(x => x.right))), ultimo: Math.round(r('#cel-onde').right - b.at(-1).right),
                        icone: Math.abs(r('#janela .cel-texto svg').top - r('#janela .cel-texto a').top) < 8, dobra: document.querySelectorAll('#janela .dobra-campo').length }; }""")
                self.assertEqual(m, {"linhas": {390: 2, 320: 3, 1280: 1}[larg], "fim": 0, "ultimo": 0, "icone": True, "dobra": 0}, "os lugares sem buraco, e o nome não fecha")
                self.foto(f"188-janela-{larg}")
                self.pg.click("#f-cel-nome")  # no celular, o campo só recebe o foco pelo toque
                self.pg.fill("#f-cel-nome", "")
                self.pg.click('#cel-onde [data-v="quero"]')
                self.aviso("Escreva o nome.")
                self.pg.fill("#f-cel-nome", "A Ilha Azul (2019)")
                self.pg.click('#cel-onde [data-v="quero"]')
                self.aviso("Foi para o Quero ver")
                self.assertEqual(self.feitos[-1][1:], ("adicionar", {"nome": "A Ilha Azul", "situacao": "quero", "ano": 2019}, "Ana"))
                self.pg.wait_for_function("document.querySelectorAll('#cel-lista li').length === 1 && !document.querySelector('#janela .janela')")
                self.pg.click('.toast button, #toast button')
                self.pg.wait_for_function("document.querySelectorAll('#cel-lista li').length === 2")
                for _ in range(2):
                    self.pg.locator('#cel-lista [data-a="cel-tirar"]').first.click()
                    self.pg.wait_for_timeout(400)
                self.pg.wait_for_selector("#cel-lista .vazio")
                self.foto(f"188-vazio-{larg}")

    def test_o_toque_no_aviso(self):
        x = self.chega("Lâmpada Lume")
        self.ir()
        self.pg.evaluate("id => { CORRERIA_TESTE.S.celQuer = id; }", x["id"])
        self.mais()
        self.pg.click('[data-a="tela-celular"]')
        self.pg.wait_for_selector("#janela #f-cel-nome")
        self.assertEqual(self.pg.input_value("#f-cel-nome"), "Lâmpada Lume")
        self.pg.evaluate("CORRERIA_TESTE.S.celQuer = 'outro'; CORRERIA_TESTE.S.cel = null; CORRERIA_TESTE.S.janela = ''; CORRERIA_TESTE.render()")
        self.aviso("Isso já foi guardado ou saiu da lista.")

    def test_a_janela_do_outro_app(self):
        self.chega("Consulta do Davi")
        menu = [{"app": "cronologia", "nome": "CronologIA", "ligado": True, "tela": self.url + "/nada", "painel": "/app/c", "novos": [{"tipo": "evento", "nome": "Compromisso"}]}]
        with mock.patch.object(S, "adicionar_com_tela", lambda: menu), mock.patch.object(S, "janelas_do_celular", lambda: [{"v": "cronologia:evento", "app": "cronologia", "nome": "Compromisso"}]):
            self.ir()
            self.mais()
            self.pg.click('[data-a="tela-celular"]')
            self.pg.click('[data-a="cel-abrir"]')
            self.pg.fill("#f-cel-nome", "Consulta do Davi & Ana")
            self.pg.click('#cel-onde [data-v="cronologia:evento"]')
            self.assertEqual(self.pg.evaluate("CORRERIA_TESTE.S.novo.src.split('/?')[1]"), "novo=evento&janela=1&nome=Consulta%20do%20Davi%20%26%20Ana")
            self.pg.evaluate("CORRERIA_TESTE.S.novo.salvou()")
            self.aviso("Salvo no CronologIA")
        self.assertEqual(S.MANDADOS.esperando("u-ana"), [])


class AEscuta(unittest.TestCase):
    def test_liga_de_novo_quando_cai_e_para_com_a_chave(self):
        vezes, chegou, dormiu, on = [], [], [], [True]

        def ouvir(url, token, tipo, pronto, recebe, segue):
            vezes.append(tipo)
            pronto()
            if len(vezes) < 3:
                raise OSError("caiu")
            recebe(veio("oi"))
            on[0] = False
        with mock.patch.object(S.ws_ha, "ouvir", ouvir), mock.patch.object(S, "ler_config", lambda: {"mandar_on": on[0]}), mock.patch.object(S, "chegou_do_celular", chegou.append), \
                mock.patch.object(S, "TOKEN", "t"), mock.patch.dict(S._ouve_celular, linha=None):
            S.ouvir_celular()
            linha = S._ouve_celular["linha"]
            S.ouvir_celular()
            with mock.patch.object(S, "log"):
                S._laco_celular(dormiu.append)
            linha.join(12)
            fim = time.monotonic() + 3
            while not chegou and time.monotonic() < fim:
                time.sleep(0.01)
            S.ouvir_celular()
        self.assertEqual(set(vezes), {"mobile_app.share"})
        self.assertTrue(dormiu)
        self.assertEqual(chegou[0]["data"]["text"], "oi")
        self.assertFalse(linha.is_alive())


if __name__ == "__main__":
    unittest.main()
