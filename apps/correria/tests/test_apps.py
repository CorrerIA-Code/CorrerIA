"""apps.py: achar os apps da família (share/<app>/correria.json), escolher o app da pergunta e perguntar."""
import json
import os
import unittest
import unittest.mock as mock

from tests.base import FakeApp, FakeServer, temp_folder, free_port
from integrations import apps as A


def publish(share, app, url, name=None, subject="", ip_url=None, key="chave-de-teste-" + "x" * 20, attachments=None):
    os.makedirs(os.path.join(share, app), exist_ok=True)
    with open(os.path.join(share, app, "correria.json"), "w", encoding="utf-8") as f:
        json.dump({"app": app, "nome": name or app.title(), "assunto": subject, "rota": "/api/integracao/conversa",
                   "url": url, "ip_url": ip_url, "chave": key, "versao": "1.37.0", **({"anexos": attachments} if attachments is not None else {})}, f)


class TestList(unittest.TestCase):
    def setUp(self):
        self.share, self.reg = temp_folder(self), []
        self.a = A.Apps(self.share, lambda *x: self.reg.append(x), cache=0)

    def test_acha_os_arquivos(self):
        publish(self.share, "gerencia", "http://gerencia:8099/", "GerencIA", "finanças da casa", "http://172.30.33.5:8099")
        os.makedirs(os.path.join(self.share, "estragado"))
        with open(os.path.join(self.share, "estragado", "correria.json"), "w") as f:
            f.write("{não é json")
        os.makedirs(os.path.join(self.share, "incompleto"))
        with open(os.path.join(self.share, "incompleto", "correria.json"), "w") as f:
            json.dump({"url": "http://x"}, f)  # sem chave
        os.makedirs(os.path.join(self.share, "outro"))  # sem arquivo
        # a revisão: o id é o da pasta, e os nomes daqui (a casa, o correria, a internet) não são de um app
        for folder, app in (("aaa", "gerencia"), ("casa", "casa"), ("correria", "correria"), ("x", "casa")):
            os.makedirs(os.path.join(self.share, folder), exist_ok=True)
            with open(os.path.join(self.share, folder, "correria.json"), "w", encoding="utf-8") as f:
                json.dump({"app": app, "url": "http://x", "chave": "c" * 30}, f)
        item_list = self.a.item_list()
        self.assertEqual([(x["app"], x["nome"], x["url"], x["ip_url"]) for x in item_list], [("gerencia", "GerencIA", "http://gerencia:8099", "http://172.30.33.5:8099")])
        self.assertEqual(sum(1 for r in self.reg if r[0] == "Módulo com o nome de outro em"), 4)
        self.assertEqual(len(self.reg), 5, "o estragado e os que usam o nome de outro vão para o registro")
        self.assertEqual(self.a.public_items(), [{"app": "gerencia", "nome": "GerencIA", "assunto": "finanças da casa", "versao": "1.37.0", "anexos": [],
                                              "conversa": True}], "sem a chave")

    def test_guarda_por_um_tempo(self):
        a = A.Apps(self.share, print, cache=60)
        self.assertEqual(a.item_list(), [])
        publish(self.share, "gerencia", "http://g")
        self.assertEqual(a.item_list(), [], "ainda o de antes")
        self.assertEqual(len(a.item_list(force=True)), 1)

    def test_escolher(self):
        self.assertIsNone(self.a.choose("oi"))
        publish(self.share, "gerencia", "http://g", "GerencIA", "finanças da casa")
        self.assertEqual(self.a.choose("qualquer coisa")["app"], "gerencia", "um app só: ele")
        publish(self.share, "cronologia", "http://c", "CronologIA", "agenda da família")
        self.assertEqual(self.a.choose("Quanto gastei no mercado?")["app"], "gerencia")
        self.assertEqual(self.a.choose("Qual o próximo remédio na agenda?")["app"], "cronologia")
        self.assertEqual(self.a.choose("e amanhã?", last="cronologia")["app"], "cronologia", "sem pista: o da última pergunta")
        self.assertEqual(self.a.choose("oi")["app"], "cronologia", "sem pista nem última: o primeiro (em ordem)")

    def test_1_123_o_pdf_para_o_inventaria_a_cronologia_e_o_resolvia(self):
        """O InventarIA, a CronologIA e o ResolvIA ganham os Anexos (o PDF e as fotos pela rota, o ler_arquivo deles): o PDF vai para o app da
        pergunta, entre os que leem PDF; o que não lê PDF fica de fora."""
        pdf = "application/pdf"
        publish(self.share, "gerencia", "http://g", "GerencIA", "finanças da casa", attachments=["image/jpeg"])
        publish(self.share, "inventario", "http://i", "InventarIA", "itens e garantias da casa", attachments=[pdf, "image/jpeg"])
        publish(self.share, "cronologia", "http://c", "CronologIA", "agenda da família", attachments=[pdf])
        publish(self.share, "resolvia", "http://r", "ResolvIA", "tarefas da casa", attachments=[pdf])
        self.assertEqual(self.a.choose("A nota fiscal da geladeira, guarde no InventarIA", kind=pdf)["app"], "inventario")
        self.assertEqual(self.a.choose("Põe isto na agenda", kind=pdf)["app"], "cronologia")
        self.assertEqual(self.a.choose("Cria uma tarefa no ResolvIA com isto", kind=pdf)["app"], "resolvia")
        self.assertNotEqual(self.a.choose("Quanto gastei nas finanças?", kind=pdf)["app"], "gerencia", "aqui o GerencIA não lê PDF")
        self.assertEqual(self.a.choose("Quanto gastei nas finanças?", kind="image/jpeg")["app"], "gerencia")


class TestAdd(unittest.TestCase):
    """O `tela` e os `novos` que cada app publica no correria.json, limpos, e o menu do Adicionar com os 7 apps da família."""

    def setUp(self):
        self.share = temp_folder(self)
        self.a = A.Apps(self.share, print, cache=0)

    def write(self, app, **fields):
        os.makedirs(os.path.join(self.share, app), exist_ok=True)
        with open(os.path.join(self.share, app, "correria.json"), "w", encoding="utf-8") as f:
            json.dump({"app": app, "nome": app.title(), "url": f"http://a1b2c3d4-{app}:8099", "chave": "k" * 30, **fields}, f)

    def test_o_endereco_da_tela_so_do_ingress(self):
        cases = {
            "/api/hassio_ingress/Ab9_-xY": "/api/hassio_ingress/Ab9_-xY",
            "/api/hassio_ingress/tok123/": "/api/hassio_ingress/tok123",  # a barra do fim sai
            "/api/hassio_ingress/": "",
            "/api/hassio_ingress/a/b": "",
            "/api/hassio_ingress/../x": "",
            "/api/hassio_ingress/abc\n": "",
            "http://evil.example/api/hassio_ingress/abc": "",
            "//evil.example/api/hassio_ingress/abc": "",
            "/api/hassio_ingress/abc?x=1": "",
            "javascript:alert(1)": "",
            "": "",
        }
        for screen, awaited in cases.items():
            with self.subTest(tela=screen):
                self.assertEqual(A.screen_of({"tela": screen}), awaited)
        for bad in (None, 123, ["/api/hassio_ingress/abc"], {"x": 1}):
            self.assertEqual(A.screen_of({"tela": bad}), "", bad)
        self.assertEqual(A.screen_of({}), "", "o app que nunca foi aberto ainda não sabe: sem a chave")

    def test_os_novos_limpos(self):
        new_ones = [
            {"tipo": "item", "nome": "Tarefa", "ic": "list-checks"},
            {"tipo": "consumivel", "nome": "  Consumível \n de casa ", "ic": "package"},  # as quebras viram um espaço
            {"tipo": "item", "nome": "Repetido", "ic": "x"},  # o tipo repetido fica de fora
            {"tipo": "Bem", "nome": "Bem", "ic": "car"},  # maiúscula
            {"tipo": "bem2", "nome": "Bem", "ic": "car"},  # número
            {"tipo": "a" * 21, "nome": "Comprido", "ic": "car"},  # mais de 20
            {"tipo": "sem_nome", "ic": "car"},
            {"tipo": "nome_vazio", "nome": "   ", "ic": "car"},
            {"tipo": "nome_numero", "nome": 3, "ic": "car"},
            {"nome": "Sem tipo", "ic": "car"},
            {"tipo": ["bem"], "nome": "Tipo lista"},
            "bem",
            None,
            {"tipo": "bem", "nome": "Bem com um nome que passa de trinta letras", "ic": "Car Grande"},  # ícone inválido: ""
            {"tipo": "rotina", "nome": "Rotina", "ic": "c" * 31},
            {"tipo": "remedio", "nome": "Remédio"},
        ]
        self.assertEqual(A.new_of({"novos": new_ones}), [
            {"tipo": "item", "nome": "Tarefa", "ic": "list-checks"},
            {"tipo": "consumivel", "nome": "Consumível de casa", "ic": "package"},
            {"tipo": "bem", "nome": "Bem com um nome que passa de t", "ic": ""},
            {"tipo": "rotina", "nome": "Rotina", "ic": ""},
            {"tipo": "remedio", "nome": "Remédio", "ic": ""},
        ])
        self.assertEqual(len(A.new_of({"novos": [{"tipo": "t" + "abcdefghijklmnopq"[i], "nome": f"N{i}", "ic": "plus"} for i in range(15)]})),
                         A.MAX_NEW, "até 12")
        for bad in (None, "item", {"tipo": "item", "nome": "Item"}, 5):
            self.assertEqual(A.new_of({"novos": bad}), [], bad)
        self.assertEqual(A.new_of({}), [], "um app de antes, sem os novos")

    def test_o_menu_com_os_sete_apps_da_familia(self):
        self.write("inventario", tela="/api/hassio_ingress/inv_TOKEN/", painel="/app/a1b2c3d4_inventario",
                    novos=[{"tipo": "item", "nome": "Item", "ic": "package"}, {"tipo": "bem", "nome": "Bem", "ic": "car"}])
        self.write("resolvia", novos=[{"tipo": "tarefa", "nome": "Tarefa", "ic": "list-checks"}])  # sem a tela ainda
        self.write("memoria", tela="http://fora/api/hassio_ingress/x")  # um app de antes: sem os novos, a tela inválida
        menu = self.a.add()
        self.assertEqual([m["app"] for m in menu], [k for k, _, _ in A.FAMILY], "os 7, na ordem do FAMILIA")
        self.assertNotIn("correria", [m["app"] for m in menu], "o CorrerIA não está no próprio menu")
        by = {m["app"]: m for m in menu}
        self.assertEqual(by["inventario"], {"app": "inventario", "nome": "InventarIA", "ligado": True, "tela": "/api/hassio_ingress/inv_TOKEN",
                                             "painel": "/app/a1b2c3d4_inventario",
                                             "novos": [{"tipo": "item", "nome": "Item", "ic": "package"}, {"tipo": "bem", "nome": "Bem", "ic": "car"}]})
        self.assertEqual(by["resolvia"], {"app": "resolvia", "nome": "ResolvIA", "ligado": True, "tela": "", "painel": "/app/a1b2c3d4_resolvia",
                                           "novos": [{"tipo": "tarefa", "nome": "Tarefa", "ic": "list-checks"}]},
                         "sem a tela: o painel (pelo nome da máquina) para ir ao app")
        self.assertEqual((by["memoria"]["ligado"], by["memoria"]["tela"], by["memoria"]["novos"]), (True, "", []))
        self.assertEqual(by["gerencia"], {"app": "gerencia", "nome": "GerencIA", "ligado": False, "tela": "", "painel": None, "novos": []},
                         "desligado: só o nome")
        self.assertNotIn("chave", json.dumps(menu), "a chave nunca vai para a tela")
        self.assertNotIn("k" * 30, json.dumps(menu))


class TestPoints(unittest.TestCase):
    """O «para» do assunto do GerencIA contava."""

    GER = {"app": "gerencia", "nome": "GerencIA", "assunto": "finanças da casa: caixa, gastos, contas a pagar, as faturas que chegam por e-mail para conferir"}
    INV = {"app": "inventario", "nome": "InventarIA", "assunto": "inventário da casa: cômodos, itens com valor, categorias e os bens"}

    def test_as_palavras_comuns_nao_contam_e_o_nome_do_app_conta(self):
        caption = "Comprei um desses para a sala. Adicionar no inventaria"
        # «inventaria» também é o começo de uma palavra dele (inventari*): o nome e a palavra
        self.assertEqual((A.Apps.point_list(self.GER, caption), A.Apps.point_list(self.INV, caption)), (0, 1 + A.VALID_NAME))
        self.assertEqual(A.Apps.point_list(self.GER, "uma coisa para a casa"), 0, "para e casa não dizem de que app é")
        self.assertEqual(A.Apps.point_list(self.GER, "quanto deu essa fatura?"), 1)
        self.assertEqual(A.Apps.point_list(self.INV, "põe no Inventário"), 1 + A.VALID_NAME, "a palavra do assunto e o nome")
        self.assertEqual(A.Apps.point_list(self.GER, "lança no gerencia"), 1 + A.VALID_NAME, "1.126.0: lançar é do GerencIA")
        self.assertEqual(A.Apps.point_list(self.INV, "invento"), 0, "parecido não é o nome")


class TestAttachments(unittest.TestCase):
    def test_so_os_apps_que_leem_o_tipo(self):
        share = temp_folder(self)
        a = A.Apps(share, print, cache=0)
        publish(share, "gerencia", "http://g", "GerencIA", "finanças", attachments=["image/jpeg", "application/pdf", 3])
        publish(share, "cronologia", "http://c", "CronologIA", "agenda")
        self.assertEqual(a.item_list()[1]["anexos"], ["image/jpeg", "application/pdf"], "só textos")
        self.assertEqual(a.choose("", kind="image/jpeg")["app"], "gerencia")
        self.assertEqual(a.choose("a agenda de amanhã", kind="application/pdf")["app"], "gerencia", "a agenda não lê PDF")
        self.assertIsNone(a.choose("", kind="video/mp4"))
        self.assertEqual(a.choose("a agenda de amanhã")["app"], "cronologia", "sem anexo, como antes")


class TestAsk(unittest.TestCase):
    def setUp(self):
        self.share = temp_folder(self)
        self.a = A.Apps(self.share, print, cache=0)
        self.app = FakeServer({"/api/integracao/conversa": (200, {"resposta": "Você gastou R$ 123,45."})})
        self.addCleanup(self.app.close)

    def test_pergunta_com_a_chave(self):
        publish(self.share, "gerencia", self.app.url, "GerencIA")
        app = self.a.item_list()[0]
        r = self.a.ask(app, "Quanto gastei?", [{"papel": "eu", "texto": "oi"}], {"id": "person.ana", "nome": "Ana"})
        self.assertEqual(r, "Você gastou R$ 123,45.")
        m, p, h, c = self.app.requests[0]
        self.assertEqual((m, p, h["Authorization"], h["X-App"]), ("POST", "/api/integracao/conversa", "Bearer " + app["chave"], "CorrerIA"))
        self.assertEqual(c, {"texto": "Quanto gastei?", "historico": [{"papel": "eu", "texto": "oi"}], "pessoa": {"id": "person.ana", "nome": "Ana"}, "canal": "whatsapp"})

    def test_com_anexo(self):
        publish(self.share, "gerencia", self.app.url, "GerencIA")
        attachment = {"tipo": "image/jpeg", "nome": "", "b64": "data:image/jpeg;base64,/9j/"}
        self.a.ask(self.a.item_list()[0], "quanto deu?", [], {"nome": "Ana"}, attachment=attachment)
        self.assertEqual(self.app.requests[0][3]["anexo"], attachment)
        self.a.ask(self.a.item_list()[0], "oi", [], {})
        self.assertNotIn("anexo", self.app.requests[1][3], "sem anexo, nem o campo")

    def test_1_101_todos_os_arquivos_para_quem_le_varios(self):
        """O app que diz anexos_max (o GerencIA 1.133.0, 6) recebe todos os arquivos da mensagem pela rota; o que não diz, só o anexo."""
        photo = {"tipo": "image/jpeg", "nome": "", "b64": "data:image/jpeg;base64,/9j/"}
        publish(self.share, "gerencia", self.app.url, "GerencIA")
        app = self.a.item_list()[0]
        self.assertEqual(app["anexos_max"], 1, "sem anexos_max, um só")
        self.a.ask(app, "oi", [], {}, attachment=photo, attachments=[photo, photo])
        self.assertNotIn("anexos", self.app.requests[-1][3])
        file = os.path.join(self.share, "gerencia", "correria.json")
        with open(file, encoding="utf-8") as f:
            j = json.load(f)
        for value, awaited in ((6, 6), (40, 40), (0, 1), (True, 1), ("6", 1)):
            j.update(rota="/api/integracao/conversa", anexos_max=value)
            with open(file, "w", encoding="utf-8") as f:
                json.dump(j, f)
            self.assertEqual(self.a.item_list()[0]["anexos_max"], awaited, value)
        j.update(anexos_max=2)
        with open(file, "w", encoding="utf-8") as f:
            json.dump(j, f)
        app = self.a.item_list()[0]
        self.a.ask(app, "oi", [], {}, attachment=photo, attachments=[photo, dict(photo, nome="b"), dict(photo, nome="c")])
        self.assertEqual([x["nome"] for x in self.app.requests[-1][3]["anexos"]], ["", "b"], "até quantos ele lê")
        self.a.ask(app, "oi", [], {}, attachment=photo, attachments=[photo])
        self.assertNotIn("anexos", self.app.requests[-1][3], "um só: só o anexo")

    def test_tenta_o_ip_quando_o_nome_nao_responde(self):
        publish(self.share, "gerencia", f"http://127.0.0.1:{free_port()}", "GerencIA", ip_url=self.app.url)
        self.assertEqual(self.a.ask(self.a.item_list()[0], "oi", [], {}, timeout=3), "Você gastou R$ 123,45.")

    def test_o_post_que_chegou_nao_vai_de_novo_pelo_ip(self):
        """A revisão: o POST que chegou ao app e demorou (a IA dele passou do prazo) não é repetido no ip_url: o app gravaria
        duas vezes. O GET e o POST que nem chegou (o nome não existe) continuam indo pelo IP."""
        import socket
        import threading
        slow = socket.socket()
        slow.bind(("127.0.0.1", 0))
        slow.listen(1)
        self.addCleanup(slow.close)
        accepted = []
        threading.Thread(target=lambda: accepted.append(slow.accept()), daemon=True).start()  # aceita e nunca responde
        publish(self.share, "gerencia", f"http://127.0.0.1:{slow.getsockname()[1]}", "GerencIA", ip_url=self.app.url)
        app = self.a.item_list()[0]
        with self.assertRaisesRegex(A.AppError, "^O GerencIA não respondeu a tempo. Confira no módulo se foi feito antes de pedir de novo.$"):
            self.a.ask(app, "lança 20 de padaria", [], {}, timeout=1)
        self.assertEqual(self.app.requests, [], "o IP não recebeu o mesmo pedido")
        self.assertEqual(self.a.ask(dict(app, url=f"http://127.0.0.1:{free_port()}"), "oi", [], {}, timeout=3),
                         "Você gastou R$ 123,45.", "a conexão recusada: vai pelo IP")
        for c, _ in accepted:
            c.close()

    def test_erros(self):
        publish(self.share, "gerencia", self.app.url, "GerencIA")
        app = self.a.item_list()[0]
        self.app.route_list["/api/integracao/conversa"] = (401, {"erro": "Chave inválida"})
        with self.assertRaisesRegex(A.AppError, "O GerencIA recusou a chave"):
            self.a.ask(app, "oi", [], {})
        self.app.route_list["/api/integracao/conversa"] = (400, {"erro": "A IA está desligada."})
        with self.assertRaisesRegex(A.AppError, "^A IA está desligada.$"):
            self.a.ask(app, "oi", [], {})
        self.app.route_list["/api/integracao/conversa"] = (500, "pane")
        with self.assertRaisesRegex(A.AppError, "^O GerencIA não respondeu agora.$"):  # O código fica no registro
            self.a.ask(app, "oi", [], {})
        self.app.route_list["/api/integracao/conversa"] = (200, {"resposta": "  "})
        self.assertEqual(self.a.ask(app, "oi", [], {}), "Não entendi. Pode dizer de outro jeito?")
        with self.assertRaisesRegex(A.AppError, "^O GerencIA não respondeu agora.$"):
            self.a.ask(dict(app, url=f"http://127.0.0.1:{free_port()}", ip_url=""), "oi", [], {}, timeout=2)


class TestTools(unittest.TestCase):
    def setUp(self):
        self.share = temp_folder(self)
        self.a = A.Apps(self.share, print, cache=0)
        self.app = FakeApp("CronologIA")
        self.addCleanup(self.app.close)
        self.app.publish(self.share, "cronologia")

    def test_um_modulo_com_mais_de_100_ferramentas(self):
        """O GerencIA já tem mais de 80: passando de 100, nenhuma some para a IA."""
        many = [{"nome": f"f{n}", "titulo": f"F {n}", "entrada": {"type": "object", "properties": {}}, "grava": False, "apaga": False} for n in range(A.MAX_TOOLS + 1)]
        said, app = [], {"app": "gerencia", "nome": "GerencIA", "chave": "x", "ferramentas": "/f", "url": "http://127.0.0.1:9"}
        apps = A.Apps(temp_folder(), said.append)
        with mock.patch.object(apps, "_ask_for", return_value={"ferramentas": many[:180]}):
            self.assertEqual((len(apps._read_tools(app)["ferramentas"]), said), (180, []))
        with mock.patch.object(apps, "_ask_for", return_value={"ferramentas": many}):
            apps._read_tools(app)
        self.assertIn("só as 300 primeiras entraram", said[-1])

    def test_so_ferramentas_nao_responde_perguntas(self):
        app = self.a.item_list()[0]
        self.assertEqual((app["rota"], app["ferramentas"], app["anexos"]), ("", "/api/integracao/ferramentas", []))
        self.assertIsNone(self.a.choose("a agenda de amanhã"), "sem rota, não entra no caminho antigo")
        self.assertEqual(self.a.public_items()[0]["conversa"], False)
        with self.assertRaisesRegex(A.AppError, "não responde perguntas"):
            self.a.ask(app, "oi", [], {})

    def test_lista_so_as_bem_formadas_e_guarda(self):
        bad = [{"nome": "Com Espaço", "entrada": {"type": "object"}}, {"nome": "ok_1", "entrada": "x", "grava": "sim"}, {"nome": "ok_1"}, "x"]
        self.app.route_list["/api/integracao/ferramentas"] = lambda h, c: (200, {"instrucoes": "i" * 3000, "ferramentas": bad})
        r = self.a.tools(self.a.item_list()[0])
        self.assertEqual([f["nome"] for f in r["ferramentas"]], ["ok_1"], "nome inválido e repetido ficam de fora")
        self.assertEqual((r["ferramentas"][0]["entrada"], r["ferramentas"][0]["grava"]), ({"type": "object", "properties": {}}, False))
        self.assertEqual(len(r["instrucoes"]), 1500)
        n = len(self.app.requests)
        self.a.tools(self.a.item_list()[0])
        self.assertEqual(len(self.app.requests), n, "guardada por um tempo")
        self.assertEqual(len(self.a.tools(self.a.item_list()[0], cache=0)), 2)
        self.assertEqual(len(self.app.requests), n + 1)

    def test_usar(self):
        app = self.a.item_list()[0]
        t = self.a.use(app, "lancar", {"descricao": "Feira", "valor": 10}, {"id": "person.ana", "nome": "Ana"}, "Claude")
        self.assertTrue(t.startswith("Lançado: Feira"))
        m, _p, h, c = self.app.requests[-1]
        self.assertEqual((m, h["X-App"], c), ("POST", "CorrerIA", {"nome": "lancar", "argumentos": {"descricao": "Feira", "valor": 10},
                                                                  "pessoa": {"id": "person.ana", "nome": "Ana"}, "cliente": "Claude"}))
        with self.assertRaisesRegex(A.ToolError, "^Falta o valor.$"):
            self.a.use(app, "lancar", {"descricao": "Feira"}, {}, "Claude")
        with self.assertRaisesRegex(A.ToolError, "desconhecida"):
            self.a.use(app, "sacar", {}, {}, "Claude")
        self.app.key = "outra"
        with self.assertRaisesRegex(A.AppError, "recusou a chave"):
            self.a.use(app, "resumo", {}, {}, "Claude")

    def test_1_101_varias_fotos_esperam_mais(self):
        """Com várias fotos, o app lê cada uma: a ferramenta espera até 150 s."""
        import unittest.mock as mock
        app = self.a.item_list()[0]
        photo = {"tipo": "image/jpeg", "nome": "f", "b64": "x"}
        with mock.patch.object(self.a, "_ask_for", return_value={"texto": "ok"}) as ask_for:
            self.a.use(app, "resumo", {}, {}, "CorrerIA", attachment=photo, attachments=[photo, photo])
            self.assertEqual(ask_for.call_args.kwargs["timeout"], 150)
            self.a.use(app, "resumo", {}, {}, "CorrerIA", attachment=photo, attachments=[photo])
            self.assertEqual(ask_for.call_args.kwargs["timeout"], 60, "uma foto só: o de sempre")

    def test_nome_do_app_invalido(self):
        publish(self.share, "Outro App", "http://x")
        self.assertEqual([a["app"] for a in self.a.item_list()], ["cronologia"])


if __name__ == "__main__":
    unittest.main()
