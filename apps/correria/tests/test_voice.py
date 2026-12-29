"""CorrerIA: o que a voz do Home Assistant vê e muda, o aviso ao Supervisor, a porta com a chave e o cartão. Os apps, o Supervisor e o Home Assistant
são de mentira; casa inventada (Ana, Beto). CORRERIA_PRINTS=<pasta> guarda as fotos."""
import json
import os
import shutil
import unittest
import unittest.mock as mock

from tests.base import AppFalso, ServidorFalso, diz_quem_administra, pasta_temp
from tests.test_board import Base, S, pedir_url
from tests.test_screen_last_backup import TELAS, CasaEmDia
from integrations import apps as A
from ai import tools_correria as F
from ai import house_voice as V


def f(nome, titulo, descricao, campos=None, grava=False, apaga=False, falta=(), **mais):
    return {"nome": nome, "titulo": titulo, "descricao": descricao, "grava": grava, "apaga": apaga,
            "entrada": {"type": "object", "properties": campos or {}, "required": list(falta), "additionalProperties": False}, **mais}


TXT = {"type": "string"}
CRONOLOGIA = [f("agora", "O que falta hoje", "O que falta hoje na casa."), f("agenda", "Agenda", "Os compromissos.", {"de": TXT}),
              f("vacinas", "Vacinas", "As vacinas da família e as que faltam.", {"pessoa": TXT}), f("medidas", "Medidas", "Peso e pressão."),
              f("dar_pontos", "Dar pontos", "Dá pontos do placar a uma pessoa.", {"pessoa": TXT, "pontos": {"type": "integer"}}, grava=True, falta=["pessoa"]),
              f("mudar_opcoes", "Mudar opções", "Muda as opções.", grava=True), f("marcar_feito", "Marcar feito", "Marca como feito.", {"id": TXT}, grava=True),
              f("apagar_compromisso", "Apagar compromisso", "Apaga.", {"id": TXT}, grava=True, apaga=True)]
ECONOMIA = [f("lista", "Lista de compras", "O que falta comprar. " + "Uma frase comprida demais para a voz. " * 20),
            f("por_na_lista", "Pôr na lista", "Põe itens na lista.", {"itens": {"type": "array", "items": {"type": ["string", "null"], "maxLength": 80}},
                                                                    "quando": {"type": "string", "enum": ["hoje", None], "description": "o dia"}}, grava=True, falta=["itens"])]


class Casa(unittest.TestCase):
    """Três apps ligados: CronologIA, EconomIA e GerencIA."""

    def setUp(self):
        self.share = pasta_temp(self)
        self.apps = {}
        for app, nome, lista in (("cronologia", "CronologIA", CRONOLOGIA), ("economia", "EconomIA", ECONOMIA), ("gerencia", "GerencIA", None)):
            a = AppFalso(nome, lista)
            self.addCleanup(a.fechar)
            self.apps[app] = a
            responde = a.rotas["/api/integracao/ferramentas"]
            a.rotas["/api/integracao/ferramentas"] = lambda h, c, r=responde, n=nome: r(h, c) if h.command == "GET" or c["nome"] in ("resumo", "lancar", "apagar") else self.feito(n, c)
            a.publicar(self.share, app)
        self.feitos, self.anotados, self.lidos = [], [], []
        self.c = {"voz_muda": False, "voz_fora": ["gerencia"]}
        self.v = V.Ferramentas(F.Ferramentas(A.Apps(self.share, lambda *a: None, cache=0), lambda *a: None), lambda: self.c,
                               anotar=lambda *a: self.anotados.append(a), leu=lambda *a: self.lidos.append(a))

    def feito(self, app, c):
        self.feitos.append((app, c["nome"], c["argumentos"], c.get("pessoa")))
        return 200, {"texto": f"{app}: {c['nome']}." + ("\nlinha comprida da resposta" * 400 if c["nome"] == "vacinas" and c["argumentos"].get("pessoa") == "todos" else "")}

    def nomes(self):
        return [x["id"] for x in self.v.todas()]


class OQueAVozVe(Casa):
    def test_de_inicio_so_le_e_sem_o_dinheiro(self):
        self.assertEqual(self.nomes(), ["cronologia_agora", "cronologia_agenda", "economia_lista", "correria_procurar_ferramenta", "correria_usar_ferramenta"])
        t = {x["id"]: x for x in self.v.todas()}
        self.assertTrue(t["economia_lista"]["descricao"].endswith("para a voz." + V.OUVIR), "a descrição para no fim de uma frase")
        self.assertLessEqual(len(t["economia_lista"]["descricao"]), V.DESCRICAO_MAX + len(V.OUVIR) + 1)
        self.assertIn("nome de um remédio", t["cronologia_agora"]["descricao"])
        self.assertIn("nos módulos (CronologIA)", t["correria_procurar_ferramenta"]["descricao"])
        self.c["voz_fora"] = []
        self.assertIn("gerencia_resumo", self.nomes())
        self.c["voz_fora"] = list(V.APPS)
        self.assertEqual(self.nomes(), [], "sem app nenhum, nem a busca")

    def test_ver_e_mudar_nunca_apaga(self):
        self.c = {"voz_muda": True, "voz_fora": []}
        self.assertEqual(self.nomes()[3:], ["gerencia_resumo", "economia_por_na_lista", "cronologia_marcar_feito", "gerencia_lancar", "correria_procurar_ferramenta", "correria_usar_ferramenta"])
        for fid in ("cronologia_apagar_compromisso", "cronologia_mudar_opcoes", "cronologia_medidas", "gerencia_apagar"):
            self.assertIsNone(self.v.achar(fid), fid)
            texto, erro = self.v._usar_outra(fid, {}, {}, V.CLIENTE)
            self.assertEqual((texto[:26], erro), ("Não conheço essa ferramenta"[:26], True))
        usa = next(x for x in self.v.todas() if x["nome"] == "usar_ferramenta")
        self.assertEqual((usa["age"], usa["grava"]), (True, False), "avisa o Home Assistant de que muda, e quem anota é a de dentro")
        self.assertEqual(self.v.mudo("gerencia_x"), "")
        self.assertIn("GerencIA", self.v.instrucoes())

    def test_a_entrada_no_que_o_home_assistant_le(self):
        self.c["voz_muda"] = True
        e = next(x for x in self.v.todas() if x["id"] == "economia_por_na_lista")["entrada"]
        self.assertEqual(e, {"type": "object", "properties": {"itens": {"type": "array", "items": {"type": "string"}},
                                                             "quando": {"type": "string", "description": "o dia", "enum": ["hoje"]}}, "required": ["itens"]})
        self.assertEqual((V.esquema(None), V.esquema({"properties": {}}), V.esquema({"type": ["null"]})), ({"type": "string"}, {"type": "object", "properties": {}}, {"type": "string"}))
        self.assertEqual(V.curta("palavra " * 80), ("palavra " * 40).strip() + ".")

    def test_procura_e_usa_outra(self):
        usar = lambda nome, args: self.v.usar(self.v.achar(f"correria_{nome}"), args, {"id": "person.ana", "nome": "Ana"}, V.CLIENTE)
        texto, erro = usar("procurar_ferramenta", {"assunto": "que vacina falta para o Davi?"})
        self.assertFalse(erro)
        self.assertTrue(texto.startswith("- cronologia_vacinas: As vacinas da família e as que faltam. Argumentos: {"), texto)
        self.assertNotIn("dar_pontos", texto, "em Só ver, a que muda nem aparece")
        self.assertEqual(usar("procurar_ferramenta", {"assunto": "a é o"}), ("Diga o assunto em poucas palavras.", True))
        self.assertEqual(usar("procurar_ferramenta", {"assunto": "foguete"})[0], "Nenhuma ferramenta serve para isso. Diga que não dá para responder pela voz.")
        self.assertEqual(usar("usar_ferramenta", {"ferramenta": "cronologia_vacinas", "argumentos": '{"pessoa": "Davi"}'}), ("CronologIA: vacinas.", False))
        self.assertEqual(self.feitos[-1], ("CronologIA", "vacinas", {"pessoa": "Davi"}, {"id": "person.ana", "nome": "Ana"}))
        self.assertEqual([(q["id"], x["id"]) for q, x in self.lidos], [("voz", "cronologia_vacinas")])
        texto, _ = usar("usar_ferramenta", {"ferramenta": "cronologia_vacinas", "argumentos": '{"pessoa": "todos"}'})
        self.assertTrue(len(texto) < V.RESPOSTA_MAX + 80 and texto.endswith("no módulo)"), "a resposta comprida para no fim de uma linha")
        self.assertEqual(usar("usar_ferramenta", {"ferramenta": "cronologia_vacinas", "argumentos": "pessoa: Davi"}), ("Não li os argumentos: mande um objeto em JSON.", True))
        self.assertTrue(usar("usar_ferramenta", {"ferramenta": "cronologia_dar_pontos", "argumentos": "{}"})[1], "em Só ver, não")
        self.c["voz_muda"] = True
        self.assertEqual(usar("usar_ferramenta", {"ferramenta": "cronologia_dar_pontos", "argumentos": '{"pessoa": "Davi", "pontos": {"a": 1}}'})[1], True)
        self.assertEqual(self.anotados, [], "o que nem chegou ao app não vai para as Últimas mudanças")
        self.assertEqual(usar("usar_ferramenta", {"ferramenta": "cronologia_dar_pontos", "argumentos": '{"pessoa": "Davi", "pontos": 5}'}), ("CronologIA: dar_pontos.", False))
        self.assertEqual([(q["cliente"], x["id"], e) for q, x, _, _, e in self.anotados], [(V.CLIENTE, "cronologia_dar_pontos", False)])

    def test_as_do_dia_a_dia_existem_nos_apps(self):
        """Um nome trocado num app sumiria da voz sem ninguém ver: a lista contra o CONTRATO dos nomes (app_nome) e os apps da voz."""
        for i in V.LE + V.MUDA:
            self.assertIn(i.split("_", 1)[0], V.APPS)
            self.assertNotIn(i.split("_", 1)[1], V.NUNCA)
        self.assertEqual(len(set(V.LE + V.MUDA)), len(V.LE + V.MUDA))

    def test_o_pedido_e_a_versao(self):
        c = {"method": "tools/call", "params": {"_meta": {V.USUARIO: "u-ana"}}}
        self.assertEqual([V.pedido(x) for x in (json.dumps(c).encode(), b'{"method": "tools/list"}', b"[1]", b"x")], [(True, "u-ana"), (False, ""), (False, ""), (False, "")])
        self.assertEqual([V.versao_serve(x) for x in ("2026.12.0", "2027.1.2b0", "2026.11.3", "", None)], [True, True, False, True, True])


class OAviso(unittest.TestCase):
    def setUp(self):
        self.status = 200
        self.sup = ServidorFalso({"/discovery": lambda h, c: (self.status, {"result": "ok", "data": {"uuid": "ab12"}} if self.status == 200 else {"message": "não"}),
                                  "/discovery/ab12": (200, {"result": "ok"})})
        self.addCleanup(self.sup.fechar)
        self.arq, self.t, self.logs = os.path.join(pasta_temp(self), "voz.json"), 1_800_000_000.0, []
        self.l = self.nova()

    def nova(self, token="t"):
        return V.Ligacao(self.arq, self.sup.url, token, 8099, lambda *a: self.logs.append(a), agora=lambda: self.t, host=lambda: "a1b2c3d4-correria")

    def test_avisa_confere_e_tira(self):
        self.assertFalse(self.l.confere("Bearer "), "sem chave, ninguém entra")
        self.l.retirar()
        self.assertEqual(self.sup.pedidos, [], "nunca ligou: nada a tirar")
        self.assertTrue(self.l.anunciar())
        metodo, caminho, cab, corpo = self.sup.pedidos[-1]
        chave = corpo["config"]["token"]
        self.assertEqual((metodo, caminho, cab["Authorization"], corpo["service"], corpo["config"]["url"]), ("POST", "/discovery", "Bearer t", "mcp", "http://a1b2c3d4-correria:8099/voz/mcp"))
        self.assertGreater(len(chave), 40)
        self.assertEqual([self.l.confere(x) for x in (f"Bearer {chave}", chave, "Bearer x", "Bearer ção", None)], [True, False, False, False, False])
        # o app abre de novo: a mesma chave, sem confirmar outra vez
        outra = self.nova()
        self.assertFalse(outra.avisado)
        outra.anunciar()
        self.assertEqual(self.sup.pedidos[-1][3]["config"]["token"], chave)
        self.assertTrue(outra.avisado)
        outra.retirar()
        self.assertEqual(self.sup.pedidos[-1][:2], ("DELETE", "/discovery/ab12"))
        self.assertEqual((outra.confere(f"Bearer {chave}"), outra.avisado), (False, False))
        outra.anunciar()
        self.assertNotEqual(self.sup.pedidos[-1][3]["config"]["token"], chave, "ligar de novo troca a chave")

    def test_o_supervisor_recusa(self):
        self.status = 400
        self.assertFalse(self.l.anunciar())
        self.assertIn("Tento de novo", self.l.publico()["erro"])
        self.status = 200
        self.assertTrue(self.l.anunciar())
        self.assertEqual(self.l.publico()["erro"], "")
        self.sup.rotas["/discovery"] = (200, {"data": None})
        self.assertFalse(self.nova().anunciar(), "sem o número do aviso não dá para tirar depois")
        self.sup.rotas.pop("/discovery/ab12")
        self.l.retirar()
        self.assertIn("não consegui tirar", self.logs[-1][0])
        self.assertFalse(self.nova("").anunciar(), "fora do Home Assistant")

    def test_quando_perguntou(self):
        self.l.anunciar()
        self.assertEqual({k: self.l.publico()[k] for k in ("ligada", "caiu", "pergunta")}, {"ligada": False, "caiu": False, "pergunta": ""})
        self.l.viu()
        self.l.viu(True)
        p = self.nova().publico()
        self.assertEqual((p["ligada"], p["caiu"], p["pergunta"][:4]), (True, False, "2027"), "fica guardado")
        self.t += 4 * 3600
        self.assertTrue(self.l.publico()["caiu"], "o Home Assistant relê a lista a cada 30 minutos")

    def test_o_arquivo_que_nao_grava(self):
        with mock.patch.object(V.notebook, "gravar_so_dono", side_effect=OSError("cheio")):
            self.assertTrue(self.l.anunciar())
        self.assertIn("não consegui guardar", self.logs[-1][0])


class NoServidor(Base):
    def setUp(self):
        super().setUp()
        self.app = AppFalso("CronologIA", CRONOLOGIA)
        self.addCleanup(self.app.fechar)
        le = self.app.rotas["/api/integracao/ferramentas"]
        self.app.rotas["/api/integracao/ferramentas"] = lambda h, c: le(h, c) if h.command == "GET" else (200, {"texto": "Pronto."})
        self.app.publicar(S.SHARE_DIR, "cronologia")
        self.sup = ServidorFalso({"/discovery": (200, {"data": {"uuid": "ab12"}}), "/discovery/ab12": (200, {})})
        self.addCleanup(self.sup.fechar)
        l = V.Ligacao(os.path.join(S.DATA_DIR, "voz.json"), self.sup.url, "t", 8099, lambda *a: None)
        for nome, v in (("VOZ", l), ("versao_ha", lambda forcar=False: self.versao)):
            p = mock.patch.object(S, nome, v)
            p.start()
            self.addCleanup(p.stop)
        self.versao = "2026.12.3"
        S.ACESSOS.esquecer()
        diz_quem_administra(self, S)

    def mudar(self, **c):
        st, corpo = pedir_url(self.url + "/api/voz/mudar", "POST", c, cab=self.CAB)
        return st, json.loads(corpo)

    def chama(self, metodo, params=None, chave=None, status=200):
        st, corpo = pedir_url(self.url + V.CAMINHO, "POST", {"jsonrpc": "2.0", "id": 1, "method": metodo, "params": params or {}},
                          cab={"Authorization": f"Bearer {S.VOZ.dados().get('chave') if chave is None else chave}"})
        self.assertEqual(st, status, corpo)
        return json.loads(corpo) if corpo else None

    def test_ligar_perguntar_e_desligar(self):
        self.assertEqual((S.estado()["voz"]["ligado"], S.cuidar_da_voz()), (False, None))
        self.chama("tools/list", chave="x", status=404)
        S.VOZ_ACORDA.clear()
        self.assertEqual(self.mudar(on=True)[0], 200)
        self.assertTrue(S.VOZ_ACORDA.is_set(), "avisa o Home Assistant na hora")
        self.assertIsNone(S.cuidar_da_voz())
        self.assertIsNone(S.cuidar_da_voz())
        self.assertEqual([p[:2] for p in self.sup.pedidos], [("POST", "/discovery")], "uma vez só")
        self.chama("tools/list", chave="errada", status=401)
        r = self.chama("initialize", {"protocolVersion": "2025-11-25"})["result"]
        self.assertEqual((r["serverInfo"]["title"], "tools" in r["capabilities"]), ("CorrerIA", True))
        self.assertEqual([t["name"] for t in self.chama("tools/list")["result"]["tools"]], ["cronologia_agora", "cronologia_agenda", "correria_procurar_ferramenta", "correria_usar_ferramenta"])
        self.assertEqual((S.estado()["voz"]["ligada"], S.estado()["voz"]["pergunta"]), (True, ""))
        with mock.patch.object(S, "pessoas_ha", lambda: [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana"}]):
            self.chama("tools/call", {"name": "correria_procurar_ferramenta", "arguments": {"assunto": "vacina"}, "_meta": {V.USUARIO: "u-ana"}})
            self.assertEqual((S.pessoa_da_voz("u-ana"), S.pessoa_da_voz("")), ({"id": "person.ana", "nome": "Ana"}, {}))
        self.chama("tools/call", {"name": "cronologia_agora", "arguments": {}})
        e = S.estado()["voz"]
        self.assertEqual((e["leu"]["apps"], bool(e["pergunta"])), ([{"nome": "CronologIA", "itens": [["O que falta hoje", 1]]}], True), "a busca de ferramenta não conta")
        S.ACESSOS.guardar({V.CON})
        self.assertEqual(self.chama("tools/call", {"name": "cronologia_marcar_feito", "arguments": {"id": "x"}})["error"]["code"], -32602, "em Só ver, ela nem existe")
        self.mudar(muda=True, fora=[])
        self.chama("tools/call", {"name": "cronologia_marcar_feito", "arguments": {"id": "x"}})
        r = S.estado()["registro_mcp"][0]
        self.assertEqual((r["quem"], r["app"]), ("Voz do Home Assistant", "CronologIA"))
        self.mudar(on=False)
        S.cuidar_da_voz()
        self.assertEqual(self.sup.pedidos[-1][:2], ("DELETE", "/discovery/ab12"))
        self.chama("tools/list", chave="x", status=404)

    def test_o_que_recusa(self):
        self.assertEqual(self.mudar(fora=["correria"])[0], 400)
        self.assertEqual(self.mudar(on="sim")[0], 400)
        pedir_url(self.url + "/api/config", "POST", {"voz_on": True, "voz_muda": True}, cab=self.CAB)
        self.assertEqual((S.ler_config()["voz_on"], S.ler_config()["voz_muda"]), (False, False), "só pelo caminho que confere quem administra")
        st, corpo = pedir_url(self.url + "/api/voz/mudar", "POST", {"on": True}, cab={"X-Remote-User-Id": "u-beto"})
        self.assertEqual((st, json.loads(corpo)["erro"][-22:]), (403, "muda a pergunta por voz."[-22:]))
        self.mudar(on=True)
        S.cuidar_da_voz()
        self.assertEqual(pedir_url(self.url + V.CAMINHO, cab=self.CAB)[0], 405)
        cab = {"Authorization": f"Bearer {S.VOZ.dados()['chave']}"}
        with mock.patch.object(S, "MAX_MCP", 10):
            self.assertEqual(pedir_url(self.url + V.CAMINHO, "POST", {"jsonrpc": "2.0"}, cab=cab)[0], 413)
        self.assertEqual(pedir_url(self.url + V.CAMINHO, "POST", {"jsonrpc": "2.0", "method": "notifications/initialized"}, cab=cab), (202, b""))

    def test_o_home_assistant_velho_ou_reiniciando(self):
        self.mudar(on=True)
        self.versao = ""
        self.assertEqual(S.cuidar_da_voz(), 60)
        self.versao = "2026.11.2"
        self.assertEqual(S.cuidar_da_voz(), 600)
        with mock.patch.dict(S._versao_ha, v="2026.11.2"):
            self.assertEqual(S.estado()["voz"]["versao_velha"], "2026.11.2")
        self.assertEqual(self.sup.pedidos, [])
        self.versao = "2027.1.0"
        self.sup.rotas["/discovery"] = (500, {})
        self.assertEqual(S.cuidar_da_voz(), 60)

    def test_o_laco_nao_para(self):
        voltas = []

        class Para(Exception):
            pass

        def uma():
            voltas.append(1)
            if len(voltas) == 1:
                raise ValueError("x")
            return None
        with mock.patch.object(S, "cuidar_da_voz", uma), mock.patch.object(S.VOZ_ACORDA, "wait", side_effect=[None, Para]) as w, self.assertRaises(Para):
            S.laco_voz()
        self.assertEqual([c.args for c in w.call_args_list], [(60,), (None,)])

    def test_com_visita_o_dinheiro_fica_de_fora(self):
        self.mudar(fora=[])
        self.assertEqual(S.config_voz(), {"voz_muda": False, "voz_fora": []})
        S.salvar_config({"visita_on": True})
        S.salvar_config({"visita": True})
        self.assertEqual(S.config_voz()["voz_fora"], ["gerencia"])


class NaTela(CasaEmDia):
    CARD = "#voz"

    def setUp(self):
        super().setUp()
        S.salvar_config({"voz_on": False, "voz_muda": False, "voz_fora": ["gerencia"]})
        self.addCleanup(lambda: S.salvar_config({"voz_on": False}))
        self.agora = {"ligada": False, "caiu": False, "pergunta": "", "erro": ""}
        for app, nome in (("gerencia", "GerencIA"), ("economia", "EconomIA"), ("cronologia", "CronologIA"), ("resolvia", "ResolvIA")):
            a = AppFalso(nome)
            self.addCleanup(a.fechar)
            self.addCleanup(shutil.rmtree, os.path.join(S.SHARE_DIR, app), True)
            a.publicar(S.SHARE_DIR, app)
        for onde, nome, v in ((S.VOZ, "publico", lambda: dict(self.agora)), (S.VOZ, "retirar", lambda: None), (S.VOZ, "anunciar", lambda: True)):
            p = mock.patch.object(onde, nome, v)
            p.start()
            self.addCleanup(p.stop)

    def integracoes(self):
        self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'integracoes'; C.render(); }")

    def espera(self, **quer):
        for _ in range(200):
            c = S.ler_config()
            if all(c[k] == v for k, v in quer.items()):
                return
            self.pg.wait_for_timeout(20)
        self.assertEqual({k: S.ler_config()[k] for k in quer}, quer)

    def atualiza(self):
        self.pg.evaluate("async () => { const C = CORRERIA_TESTE; C.S.e = await (await fetch('api/estado')).json(); C.render(); }")

    def ate(self, sel):
        """Rola até o elemento que está na tela agora (ela se redesenha quando o estado chega) e espera a animação dela acabar."""
        self.pg.wait_for_function("(s) => { const e = document.querySelector(s); if (e) e.scrollIntoView({block: 'center'}); return !!e; }", arg=sel)
        self.pg.wait_for_timeout(350)

    def test_as_escolhas(self):
        for larg, alt, tema in TELAS:
            with self.subTest(largura=larg):
                S.salvar_config({"voz_on": False, "voz_muda": False, "voz_fora": ["gerencia"]})
                self.agora.update(ligada=False, caiu=False, pergunta="", erro="")
                self.abrir(largura=larg, altura=alt)
                self.pg.emulate_media(color_scheme=tema)
                self.integracoes()
                sw = f'{self.CARD} [data-a="voz"]'
                self.assertEqual((self.pg.get_attribute(sw, "aria-checked"), self.pg.locator(f"{self.CARD} .sub-box").count()), ("false", 0), "de início, desligada")
                ids = self.pg.evaluate("() => [...document.querySelectorAll('.cfg-grade .card')].map(x => x.id)")
                self.assertEqual(ids[ids.index("caixas"):][:3], ["caixas", "radio", "voz"])
                self.pg.click(sw)
                self.viu("Perguntar por voz ligado")
                self.pg.wait_for_selector(f"{self.CARD} .passos")
                self.assertEqual((self.pg.inner_text(f"{self.CARD} .status"), self.pg.locator(f"{self.CARD} .passos li").count()), ("Falta confirmar no Home Assistant", 4))
                self.assertEqual(self.pg.locator(f'{self.CARD} [data-a="voz-app"]').evaluate_all("b => b.map(x => [x.innerText.trim(), x.getAttribute('aria-pressed')])"), [["CronologIA", "true"], ["ResolvIA", "true"], ["EconomIA", "true"], ["GerencIA", "false"]])
                self.pg.wait_for_timeout(300)
                self.cabe()
                self.ate(self.CARD)
                self.foto(f"182-voz-{larg}")
                self.pg.click(f'{self.CARD} [data-a="voz-app"][data-v="gerencia"]')
                self.espera(voz_fora=[])
                self.viu("GerencIA responde por voz")
                self.pg.click(f'{self.CARD} [data-pode=""]')
                self.espera(voz_muda=True)
                self.viu("Por voz, agora vê e muda os módulos")
                self.assertIn("Por voz, nada é apagado.", self.pg.inner_text(self.CARD))
                self.agora.update(ligada=True)
                self.atualiza()
                self.assertEqual((self.pg.inner_text(f"{self.CARD} .status"), self.pg.locator(f"{self.CARD} .passos li").count()), ("Falta escolher na IA da voz", 3))
                self.agora.update(pergunta=S.agora_iso())
                S.registrar("mcp", V.CLIENTE + " · Ana", "Na lista: café.", "EconomIA", canal="mcp")
                self.atualiza()
                self.assertRegex(self.pg.inner_text(f"{self.CARD} .status"), r"^Ligado · Última pergunta hoje às \d\d:\d\d\.$")
                self.assertEqual(self.pg.locator(f"{self.CARD} .passos").count(), 0)
                self.pg.click(f'{self.CARD} details[data-v="voz-mudou"] summary')
                self.pg.wait_for_timeout(300)
                self.assertIn("Na lista: café. · EconomIA", self.pg.inner_text(self.CARD))
                self.cabe()
                self.ate(f"{self.CARD} .mcp-pode")
                self.foto(f"182-voz-ligada-{larg}")
                self.pg.click(f'{self.CARD} [data-pode="ver"]')
                self.espera(voz_muda=False)
                self.pg.click(sw)
                self.espera(voz_on=False)

    def test_o_que_falta(self):
        S.salvar_config({"voz_on": True})
        self.abrir(largura=320, altura=700)
        self.integracoes()
        for muda, frase in (({"caiu": True, "ligada": True}, "Sem ligação · Confira se o CorrerIA continua em Configurações › Dispositivos e serviços, no Home Assistant."),
                            ({"erro": "Não consegui avisar o Home Assistant. Tento de novo em 1 minuto."}, "Tento de novo em 1 minuto.")):
            self.agora.update(muda)
            self.atualiza()
            self.assertIn(frase, self.pg.inner_text(self.CARD))
            self.pg.wait_for_timeout(300)
            self.cabe()
        with mock.patch.dict(S._versao_ha, v="2026.11.2"):
            self.atualiza()
        self.assertIn("Precisa do Home Assistant 2026.12 ou mais novo. O seu é o 2026.11.2.", self.pg.inner_text(self.CARD))


if __name__ == "__main__":
    unittest.main()
