"""CorrerIA: o que cada tela mostra, quem recebe as telas pelo conector, a página dentro de uma conversa de mentira e a chave das Configurações. Os
apps são de mentira; casa inventada (Ana, Beto). CORRERIA_PRINTS=<pasta> guarda as fotos."""
import datetime
import json
import os
import re
import shutil
import unittest
import unittest.mock as mock

from tests.base import FakeApp, says_who_manages, temp_folder
from tests.test_access_log import ViaConnector
from tests.test_screen_last_backup import SCREEN_LIST
from tests.test_screen_access_log import FromScreen
from tests.test_screen_states import Base, S
from integrations import apps as A
from ai import tools_correria as F
from ai import mcp as M
from ai import chat_apps as T

TODAY = datetime.date(2026, 11, 2)  # uma segunda
TXT, YES = {"type": "string"}, {"type": "boolean"}
CLAUDE = {"id": "c1", "pessoa": {"nome": "Ana"}, "cliente": "Claude", "claude": True}
CODE = {"id": "c2", "pessoa": {"nome": "Ana"}, "cliente": "Claude Code", "claude": False}
UI = {"capabilities": {"extensions": {T.EXTENSION: {"mimeTypes": [T.KIND]}}}}


def f(name, fields=None, writes=False):
    return {"nome": name, "titulo": name, "descricao": name + ".", "grava": writes, "apaga": False,
            "entrada": {"type": "object", "properties": fields or {}, "required": [], "additionalProperties": False}}


TOOL_DEF = {"economia": ("EconomIA", [f("lista"), f("comprei", {"produto": TXT, "desfazer": YES}, True)]),
        "cronologia": ("CronologIA", [f("resumo"), f("marcar_feito", {"id": TXT, "feito": YES}, True)]),
        "resolvia": ("ResolvIA", [f("resumo"), f("concluir_tarefa", {"id": TXT, "concluida": YES}, True)]),
        "gerencia": ("GerencIA", [f("contas_a_pagar", {"de": TXT, "ate": TXT}), f("marcar_pago", {"id": TXT, "pago": YES}, True)])}
CRON = {"agora": "2026-11-02 08:10 (segunda)",
        "compromissos": {"hoje": [{"id": "a|1", "titulo": "Dentista", "inicio": "15:00", "fim": "16:00", "de": "Ana", "local": "Rua das Flores, 10"},
                                  {"id": "a|2", "titulo": "Feriado", "dia_todo": True, "de": "casa"}], "amanha": []},
        "remedios_hoje": [{"id": "m1", "nome": "Vitamina D", "hora": "08:00", "dose": "2 gotas", "quem": "Davi", "situacao": "atrasado (10 min)"},
                          {"id": "m2", "nome": "Colírio", "hora": "20:00", "situacao": "mais tarde"}, {"id": "m3", "nome": "Xarope", "hora": "07:00", "situacao": "pulado"}],
        "rotinas_hoje": [{"id": "r1", "nome": "Arrumar a cama", "quando": "manhã", "vez_de": "Beto", "situacao": "feita"},
                         {"id": "r2", "nome": "Levar o lixo", "quando": "dia todo", "situacao": "atrasada 2 dias"}],
        "contas": [{"id": "b1", "nome": "Escola", "valor": 800, "vence": "2026-11-05", "situacao": "a pagar", "origem": "calendário"},
                   {"id": "gerencia|v:1", "nome": "Luz", "valor": 210.5, "vence": "2026-10-30", "situacao": "atrasada", "origem": "GerencIA"}]}
RESO = {"atrasadas": [{"id": "todo.casa:t1", "texto": "Trocar a lâmpada", "lista": "Casa", "prazo": "2026-10-31", "atrasada": True}],
        "vencem_hoje": [{"id": "todo.casa:t2", "texto": "Ligar para o síndico", "lista": "Casa", "prazo": "2026-11-02 14:30"},
                        {"id": "todo.casa:t3", "texto": "Levar o lixo", "lista": "Casa", "prazo": "2026-11-02", "cronologia": "rotina (vem do CronologIA)"}]}
GER = {"hoje": "2026-11-02", "contas": [{"id": "v:1", "tipo": "conta", "descricao": "Luz", "valor": 210.5, "vencimento": "2026-10-30", "situacao": "atrasada"},
                                        {"id": "f:lua", "tipo": "fatura", "descricao": "Fatura Banco Lua", "valor": 1500, "vencimento": "2026-11-02", "situacao": "a pagar", "conta": "Banco Lua"},
                                        {"id": "v:2", "tipo": "conta", "descricao": "Internet", "valor": 99.9, "vencimento": "2026-11-01", "situacao": "paga"},
                                        {"id": "v:3", "tipo": "conta", "descricao": "Condomínio", "valor": 650, "vencimento": "2026-11-20", "situacao": "a pagar"}]}


class Home(unittest.TestCase):
    """Os quatro apps ligados, com a casa de verdade deles: marcar muda o que a leitura seguinte devolve."""
    WITHOUT = ()

    def setUp(self):
        self.share = temp_folder(self)
        self.done, self.read_set, self.written, self.on, self.refusal = [], [], [], True, ""
        self.item_list = {"Arroz 5 kg": (2, "mais barato no Mercado Sol, R$ 27,90, visto em 01/11", False), "Leite: integral": (1, "sem preço na última busca", False),
                      "Café": (1, "mais barato no Mercado Lua, R$ 18,50", True)}
        self.c, self.r, self.g = (json.loads(json.dumps(x)) for x in (CRON, RESO, GER))
        for app, (name, item_list) in TOOL_DEF.items():
            if app in self.WITHOUT:
                continue
            a = FakeApp(name, item_list)
            self.addCleanup(a.close)
            answers = a.route_list["/api/integracao/ferramentas"]
            a.route_list["/api/integracao/ferramentas"] = lambda h, c, r=answers, n=app: r(h, c) if h.command == "GET" else self.does(n, c["nome"], c["argumentos"])
            a.publish(self.share, app)
        tool_def = F.Tools(A.Apps(self.share, lambda *a: None, cache=0), lambda *a: None)
        self.t = T.Screens(tool_def, lambda: self.on, M.change, on_read=lambda q, x: self.read_set.append(x["id"]), today=lambda: TODAY)
        self.s = M.Server(tool_def, "1.183.0", "Base.", on_write=lambda *a: self.written.append((a[1]["id"], a[2])), screen_list=self.t)

    def does(self, app, name, a):
        if name in ("lista", "resumo", "contas_a_pagar"):
            if app == self.refusal:
                return 400, {"erro": "O calendário não respondeu."}
            if name == "lista":
                rows = [f"- {f'{n} × ' if n > 1 else ''}{p}: {says}" + ("; comprado 1 vez, a última em 02/11/2026; já comprado; deve acabar em 9 dia(s)" if ok else "") for p, (n, says, ok) in self.item_list.items()]
                return 200, {"texto": "\n".join(["Lista de compras (3 itens).", *rows]) if rows else "A lista de compras está vazia."}
            return 200, {"texto": json.dumps({"cronologia": self.c, "resolvia": self.r, "gerencia": self.g}[app])}
        if self.refusal == "marcar":
            return 400, {"erro": "Diga quem fez em quem."}
        self.done.append((f"{app}_{name}", a))
        if name == "comprei":
            n, says, _ = self.item_list[a["produto"]]
            self.item_list[a["produto"]] = (n, says, not a.get("desfazer"))
        return 200, {"texto": "Feito."}

    def asks(self, method, params=None, who=CLAUDE):
        r = self.s.handle({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}, who)
        return r.get("result", r)

    def opens(self, name, who=CLAUDE, **args):
        r = self.asks("tools/call", {"name": "correria_ver_" + name, "arguments": args}, who)
        return r["structuredContent"], r["content"][0]["text"]

    def names(self, t):
        return {g["titulo"]: [(i["nome"], i["detalhe"], i["feito"]) for i in g["itens"]] for g in t["grupos"]}


class TheData(Home):
    def test_as_compras(self):
        t, text = self.opens("compras")
        self.assertEqual(self.names(t), {"Para comprar": [("2 × Arroz 5 kg", "R$ 27,90 cada · Mercado Sol", False), ("Leite: integral", "", False)],
                                         "Já comprado": [("Café", "R$ 18,50 · Mercado Lua", True)]})
        rice = t["grupos"][0]["itens"][0]
        self.assertEqual((rice["liga"], rice["desliga"]), ({"nome": "economia_comprei", "args": {"produto": "Arroz 5 kg"}},
                                                             {"nome": "economia_comprei", "args": {"produto": "Arroz 5 kg", "desfazer": True}}))
        self.assertEqual((t["titulo"], t["refaz"], t["avisos"]), ("Lista de compras", {"nome": "correria_ver_compras", "args": {}}, []))
        self.assertIn("- Para comprar: 2 × Arroz 5 kg · R$ 27,90 cada · Mercado Sol\n", text)
        self.assertIn("- Já comprado: Café · R$ 18,50 · Mercado Lua (feito)", text)
        self.assertEqual(self.read_set, ["economia_lista"], "o que a IA leu conta")
        self.assertEqual(self.written, [])
        self.item_list = {}
        t, text = self.opens("compras")
        self.assertEqual((t["grupos"], t["vazio"]), ([], "A lista está vazia."))
        self.assertIn("A lista está vazia.", text)

    def test_as_compras_com_o_economia_de_antes(self):
        """Sem o desfazer: vale a data da última compra, e o marcado não volta."""
        before = "- Arroz: mais barato no Mercado Sol, R$ 5,49; comprado 1 vez, a última em 02/11/2026\n- Café: sem preço na última busca; comprado 1 vez, a última em 01/11/2026"
        t = T.purchases(before, TODAY, lambda n, field=None: not field)
        self.assertEqual(self.names(t), {"Para comprar": [("Café", "", False)], "Já comprado": [("Arroz", "R$ 5,49 · Mercado Sol", True)]})
        self.assertIsNone(t["grupos"][0]["itens"][0]["desliga"])
        self.assertNotIn("liga", t["grupos"][1]["itens"][0])

    def test_o_dia(self):
        t, _ = self.opens("dia")
        self.assertEqual(t["titulo"], "Hoje, segunda 02/11")
        self.assertEqual(self.names(t), {
            "Compromissos": [("Dentista", "15:00 · Ana · Rua das Flores, 10", False), ("Feriado", "dia todo", False)],
            "Remédios": [("Vitamina D", "08:00 · 2 gotas · Davi · atrasado (10 min)", False), ("Colírio", "20:00", False), ("Xarope", "07:00 · pulado", False)],
            "Rotinas": [("Arrumar a cama", "manhã · Beto", True), ("Levar o lixo", "atrasada 2 dias", False)],
            "Tarefas": [("Trocar a lâmpada", "venceu 31/10 · Casa", False), ("Ligar para o síndico", "14:30 · Casa", False)]}, "a rotina espelhada no ResolvIA aparece uma vez")
        g = {x["titulo"]: x["itens"] for x in t["grupos"]}
        self.assertTrue(all(i["info"] and "liga" not in i for i in g["Compromissos"]))
        self.assertEqual([i.get("tom") for i in g["Remédios"]], ["atrasado", None, None])
        self.assertTrue(g["Remédios"][2]["info"] and "liga" not in g["Remédios"][2], "o pulado não conta como tomado, nem como o que falta")
        self.assertEqual(g["Rotinas"][0]["desliga"], {"nome": "cronologia_marcar_feito", "args": {"id": "r1", "feito": False}})
        self.assertEqual(g["Tarefas"][0]["liga"], {"nome": "resolvia_concluir_tarefa", "args": {"id": "todo.casa:t1"}})
        self.assertEqual(self.read_set, ["cronologia_resumo", "resolvia_resumo"])

    def test_as_contas(self):
        t, text = self.opens("contas")
        self.assertEqual(self.names(t), {"Atrasadas": [("Luz", "venceu 30/10", False)], "Até 09/11": [("Fatura Banco Lua", "vence hoje · Banco Lua", False), ("Escola", "vence qui 05/11", False)],
                                         "Pagas": [("Internet", "01/11", True)]})
        self.assertEqual([i["valor"] for x in t["grupos"] for i in x["itens"]], [210.5, 1500, 800, 99.9])
        self.assertEqual([x["itens"][0]["liga"]["nome"] for x in t["grupos"]], ["gerencia_marcar_pago"] * 3)
        self.assertEqual(t["grupos"][1]["itens"][1]["liga"], {"nome": "cronologia_marcar_feito", "args": {"id": "b1"}})
        self.assertIn("- Atrasadas: Luz · R$ 210,50 · venceu 30/10", text)
        t, _ = self.opens("contas", dias=30)
        self.assertEqual([n for n, _, _ in self.names(t)["Até 02/12"]], ["Fatura Banco Lua", "Escola", "Condomínio"])
        self.assertEqual(t["refaz"]["args"], {"dias": 30})
        for bad in (0, 900, "sete", True):
            self.assertIn(self.opens("contas", dias=bad)[0]["refaz"]["args"].get("dias", 7), (1, 7, 60))

    def test_duas_contas_com_o_mesmo_nome_no_mesmo_dia(self):
        """A mensalidade dos dois filhos: a segunda sumia da tela, e com uma paga ela dizia que estava tudo pago."""
        two = [{"id": f"v:{i}", "descricao": "Escola", "valor": v, "vencimento": "2026-11-05", "situacao": "a pagar"} for i, v in ((8, 800), (9, 650))]
        calendar = {"contas": [{"id": "b1", "nome": "Escola", "valor": 800, "vence": "2026-11-05", "situacao": "a pagar", "origem": "calendário"}]}
        shown = lambda *a: [i["valor"] for g in T.accounts(*a, TODAY, 7, lambda *_: True)["grupos"] for i in g["itens"]]  # noqa: E731
        self.assertEqual(shown({"contas": two}, calendar), [800, 650], "as duas do GerencIA; a do calendário é a mesma conta")
        self.assertEqual(shown(None, calendar), [800])

    def test_so_ver_nao_tem_o_que_marcar(self):
        for screen in ("compras", "dia", "contas"):
            t, _ = self.opens(screen, dict(CLAUDE, so_ver=True))
            self.assertFalse([i for g in t["grupos"] for i in g["itens"] if i.get("liga") or i.get("desliga")], screen)

    def test_o_app_que_nao_respondeu(self):
        self.refusal = "cronologia"
        t, text = self.opens("dia")
        self.assertEqual((list(self.names(t)), t["avisos"]), (["Tarefas"], ["O calendário não respondeu."]))
        self.assertEqual(len(self.names(t)["Tarefas"]), 3, "sem as Rotinas, a espelhada aparece")
        self.assertIn("O calendário não respondeu.", text)
        self.refusal = "economia"
        t, text = self.opens("compras")
        self.assertEqual((t["grupos"], t["vazio"], t["avisos"]), ([], "", ["O calendário não respondeu."]), "não diz que está vazia")

    def test_o_texto_da_ia_tem_teto(self):
        self.item_list = {f"Item {i}": (1, "sem preço na última busca", False) for i in range(100)}
        t, text = self.opens("compras")
        self.assertEqual((len(t["grupos"][0]["itens"]), text.count("\n- "), text.splitlines()[-1]), (100, 80, "E mais 20 na tela."))


class CronologiaOnly(Home):
    WITHOUT = ("economia", "resolvia", "gerencia")

    def test_so_as_telas_que_ha(self):
        self.assertEqual([x["name"] for x in self.t.item_list()], ["correria_ver_dia", "correria_ver_contas"])
        self.assertEqual([n for v in self.names(self.opens("contas")[0]).values() for n, _, _ in v], ["Luz", "Escola"], "as do GerencIA que o CronologIA mostra também")
        self.assertEqual(self.opens("dia")[0]["avisos"], [], "o app que não há não é erro")


class TheConnector(Home):
    def screen_list(self, who):
        return [x["name"] for x in self.asks("tools/list", who=who)["tools"] if x["name"] in T.SCREEN_LIST]

    def test_quem_recebe(self):
        three_items = ["correria_ver_compras", "correria_ver_dia", "correria_ver_contas"]
        self.assertEqual((self.screen_list(CLAUDE), self.screen_list(CODE)), (three_items, []))
        self.assertEqual(self.asks("initialize", who=CODE)["capabilities"], {"tools": {"listChanged": False}})
        self.assertEqual(self.asks("initialize", UI, CODE)["capabilities"], {"tools": {"listChanged": False}, "resources": {}})
        self.assertEqual(self.screen_list(CODE), three_items, "a IA que disse que mostra telas também")
        self.assertEqual(self.screen_list(dict(CODE, id="c3")), [])
        for crooked in ({"capabilities": []}, {"capabilities": {"extensions": {T.EXTENSION: {"mimeTypes": ["text/plain"]}}}}, {"capabilities": {"extensions": []}}):
            self.assertIn("serverInfo", self.asks("initialize", crooked, dict(CODE, id="c4")))
        self.assertEqual(self.screen_list(dict(CODE, id="c4")), [])
        self.assertEqual(self.screen_list(dict(CLAUDE, so_ver=True)), three_items, "só mostram")
        x = next(x for x in self.asks("tools/list")["tools"] if x["name"] == "correria_ver_contas")
        self.assertEqual((x["_meta"]["ui"], x["annotations"]["readOnlyHint"], list(x["inputSchema"]["properties"])), ({"resourceUri": T.ADDRESS}, True, ["dias"]))

    def test_a_pagina(self):
        self.assertEqual(self.asks("resources/list"), {"resources": [{"uri": T.ADDRESS, "name": "Telas do CorrerIA", "mimeType": T.KIND}]})
        c = self.asks("resources/read", {"uri": T.ADDRESS})["contents"][0]
        self.assertEqual((c["uri"], c["mimeType"], c["_meta"]), (T.ADDRESS, T.KIND, {"ui": {"prefersBorder": True}}))
        self.assertTrue(c["text"].startswith("<!doctype html>"))
        self.assertEqual(re.findall(r"""(?:src|href)=|url\(|@import|fetch\(|innerHTML|https?://(?!www\.w3\.org/2000/svg)""", c["text"]), [], "nada de fora, e nada dos apps vira HTML")
        self.assertEqual(self.asks("resources/read", {"uri": "ui://outra"})["error"]["code"], -32002)
        self.assertEqual(self.asks("resources/read", {"uri": T.ADDRESS}, CODE)["error"]["code"], -32002)
        self.assertEqual(self.asks("resources/list", who=CODE), {"resources": []})

    def test_desligada(self):
        self.on = False
        self.assertEqual((self.screen_list(CLAUDE), self.asks("resources/list"), self.asks("initialize", UI)["capabilities"]), ([], {"resources": []}, {"tools": {"listChanged": False}}))
        r = self.asks("tools/call", {"name": "correria_ver_dia"})
        self.assertEqual((r["isError"], r["content"][0]["text"]), (True, T.DISABLED_LIST), "a lista de antes, que a IA guardou")
        self.assertEqual(self.read_set, [])


# a conversa de mentira: abre a página como o Claude abre, num quadro sem a origem dele e sem internet, e leva os pedidos ao conector
CONVERSATION = """<!doctype html><meta name="color-scheme" content="light dark"><style>body { margin: 0; background: light-dark(#fff, #262624); }
  iframe { display: block; border: 0; width: 100%; height: 40px; }</style><iframe sandbox="allow-scripts"></iframe><script>
  const q = document.querySelector('iframe'); window.recados = []; window.contexto = []; window.jeito = {};
  const manda = m => q.contentWindow.postMessage({ jsonrpc: '2.0', ...m }, '*');
  window.manda = manda;
  addEventListener('message', async ({ data: m, source }) => {
    if (source !== q.contentWindow) return;
    recados.push(m);
    if (m.method === 'ui/initialize') manda({ id: m.id, result: { protocolVersion: '2026-01-26', hostInfo: { name: 'conversa', version: '1' },
      hostCapabilities: { serverTools: {}, updateModelContext: { text: {} } }, hostContext: { theme: jeito.tema, styles: { variables: { '--color-text-primary': jeito.cor || '' } } } } });
    else if (m.method === 'ui/notifications/initialized') manda({ method: 'ui/notifications/tool-result', params: jeito.resultado });
    else if (m.method === 'ui/notifications/size-changed') q.style.height = m.params.height + 'px';
    else if (m.method === 'ui/update-model-context') { contexto.push(m.params.content[0].text); manda({ id: m.id, result: {} }); }
    else if (m.method === 'tools/call') { const r = await pedir(m.params); manda(r.error ? { id: m.id, error: r.error } : { id: m.id, result: r.result }); }
  });
</script>"""


class InConversation(Base, Home):
    def setUp(self):
        Base.setUp(self)
        Home.setUp(self)

    def conversation(self, screen, width=390, theme_name="light", who=CLAUDE, stale=0, **args):
        """Abre a tela numa conversa; velho: há quantos segundos ela foi pedida."""
        pg = self.nav.new_page()
        self.addCleanup(pg.close)
        self.ai_errors = []
        pg.on("pageerror", lambda e: self.ai_errors.append(str(e)))
        pg.on("console", lambda m: self.ai_errors.append(m.text) if m.type == "error" else None)
        pg.set_viewport_size({"width": width, "height": 900})
        pg.emulate_media(color_scheme=theme_name)
        pg.expose_function("pedir", lambda p: self.s.handle({"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": p}, who))
        r = self.asks("tools/call", {"name": "correria_ver_" + screen, "arguments": args}, who)
        if r.get("structuredContent"):
            r["structuredContent"]["em"] = pg.evaluate("Date.now()") - stale * 1000
        pg.set_content(CONVERSATION)
        html = self.asks("resources/read", {"uri": T.ADDRESS}, who)["contents"][0]["text"]
        rule_def = "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:\">"
        pg.evaluate("([html, r, tema]) => { jeito.tema = tema; jeito.resultado = r; document.querySelector('iframe').srcdoc = html; }", [html.replace("<head>", "<head>" + rule_def, 1), r, theme_name])
        self.ia, self.q = pg, pg.frame_locator("iframe")
        self.q.locator("h1, .notice:not(:text('Abrindo'))").first.wait_for()
        return self.q

    def saw(self, js, duration=3000):
        self.ia.wait_for_function(js, timeout=duration)

    def test_marca_e_desmarca(self):
        q = self.conversation("compras")
        self.assertEqual((q.locator("h1").inner_text(), q.locator("#missing").inner_text(), q.locator("h2").all_inner_texts()), ("Lista de compras", "Falta comprar 2", ["Para comprar", "Já comprado"]))
        rice = q.get_by_role("checkbox", name=re.compile("Arroz"))
        rice.click()
        self.saw("contexto.length === 1")
        self.assertEqual((rice.get_attribute("aria-checked"), q.locator("#missing").inner_text()), ("true", "Falta comprar 1"))
        self.assertEqual((self.done, self.written), ([("economia_comprei", {"produto": "Arroz 5 kg"})], [("economia_comprei", {"produto": "Arroz 5 kg"})]))
        q.get_by_role("checkbox", name=re.compile("Café")).click()
        self.saw("contexto.length === 2")
        self.assertEqual(self.ia.evaluate("contexto[1]"), "Na tela Lista de compras, a pessoa mudou. Marcou: 2 × Arroz 5 kg. Desmarcou: Café.")
        self.assertEqual(self.done[-1], ("economia_comprei", {"produto": "Café", "desfazer": True}))
        q.get_by_role("checkbox", name=re.compile("Leite")).click()
        rice.click()
        self.saw("contexto.length === 4")
        rice.click()
        q.get_by_role("checkbox", name=re.compile("Café")).click()
        self.saw("contexto.length === 6")
        self.assertEqual(q.locator("#missing").inner_text(), "Tudo comprado")
        q.get_by_role("button", name="Atualizar").click()
        q.locator("h2").nth(0).filter(has_text="Já comprado").wait_for()
        self.assertEqual(q.locator(".item.completed").count(), 3)
        self.assertEqual(self.ai_errors, [])

    def test_o_app_recusou(self):
        q = self.conversation("dia")
        self.refusal = "marcar"
        q.get_by_role("checkbox", name=re.compile("Vitamina D")).click()
        q.get_by_role("alert").wait_for()
        self.assertEqual(q.get_by_role("alert").inner_text(), "Diga quem fez em quem.")
        self.assertEqual(q.get_by_role("checkbox", name=re.compile("Vitamina D")).get_attribute("aria-checked"), "false", "volta como estava")
        self.assertEqual((self.done, self.ia.evaluate("contexto")), ([], []))
        self.assertEqual(q.locator("#missing").inner_text(), "Falta fazer 5")

    def test_so_ver(self):
        q = self.conversation("compras", who=dict(CLAUDE, so_ver=True))
        self.assertEqual((q.get_by_role("checkbox").count(), q.locator(".ball").count(), q.locator("#missing").inner_text()), (0, 0, "Falta comprar 2"))

    def test_a_conversa_reaberta_pede_de_novo(self):
        self.item_list["Café"] = (1, "sem preço na última busca", True)
        self.conversation("compras", stale=30)
        self.ia.wait_for_timeout(200)
        self.assertEqual(self.read_set, ["economia_lista"], "a de agora não pede outra vez")
        q = self.conversation("compras", stale=4000)
        self.saw("recados.some(m => m.method === 'tools/call')")
        self.assertEqual(self.ia.evaluate("recados.find(m => m.method === 'tools/call').params"), {"name": "correria_ver_compras", "arguments": {}})
        self.ia.wait_for_timeout(300)
        self.assertEqual((self.ia.evaluate("recados.filter(m => m.method === 'tools/call').length"), q.locator("#from-new.going").count()), (1, 0), "uma vez só")

    def test_muitos_itens_e_o_teclado(self):
        self.item_list = {f"Item {i:02d}": (1, "sem preço na última busca", False) for i in range(40)}
        q = self.conversation("compras")
        self.assertEqual(q.locator(".item").count(), 15)
        q.get_by_role("button", name="Mostrar os outros 25").click()
        self.assertEqual((q.locator(".item").count(), q.locator(".more-screen").count()), (40, 0))
        q.locator(".item").nth(2).focus()
        self.ia.keyboard.press("Space")
        self.saw("contexto.length === 1")
        self.assertEqual(q.locator(".item:focus").inner_text().strip(), "Item 02", "o foco fica na linha")

    def test_o_que_nao_e_dado_da_tela(self):
        self.on = False
        with mock.patch.object(self.t, "is_valid", lambda who: True):
            q = self.conversation("compras")
        self.assertEqual(q.locator(".notice").inner_text(), T.DISABLED_LIST)
        self.ia.evaluate("manda({ id: 77, method: 'ui/resource-teardown', params: {} }); manda({ id: 78, method: 'ui/outra', params: {} })")
        self.saw("recados.some(m => m.id === 78)")
        self.assertEqual(self.ia.evaluate("recados.filter(m => m.id > 70).map(m => m.result ? 'ok' : m.error.code)"), ["ok", -32601])

    def test_as_tres_nos_tamanhos(self):
        for wid, _, theme_name in SCREEN_LIST:
            for screen in ("compras", "dia", "contas"):
                with self.subTest(largura=wid, tela=screen):
                    q = self.conversation(screen, min(wid, 720), theme_name)
                    self.ia.wait_for_timeout(150)
                    body = q.locator("body")
                    self.assertEqual(body.evaluate("() => document.documentElement.scrollWidth - innerWidth"), 0, "sem rolar para o lado")
                    self.assertLessEqual(abs(body.evaluate("() => document.getElementById('screen').getBoundingClientRect().height - innerHeight")), 1, "o quadro tem a altura da tela")
                    self.assertEqual(body.evaluate("() => [...document.querySelectorAll('button')].filter(b => b.offsetHeight < 44).length"), 0)
                    if screen != "contas":
                        self.assertEqual(body.evaluate("() => new Set([...document.querySelectorAll('ul')].map(u => [...u.querySelectorAll('.ball')].map(b => b.getBoundingClientRect().left)).flat()).size"), 1)
                    self.assertEqual(self.ai_errors, [])
                    if os.environ.get("CORRERIA_PRINTS"):
                        self.ia.set_viewport_size({"width": min(wid, 720), "height": int(body.evaluate("() => innerHeight"))})
                        self.ia.screenshot(path=os.path.join(os.environ["CORRERIA_PRINTS"], f"183-{screen}-{wid}.png"))


class TheKey(FromScreen):
    def test_liga_e_desliga(self):
        says_who_manages(self, S)
        S.save_config({"mcp_telas": False})
        self.addCleanup(S.save_config, {"mcp_telas": False})
        self.connect("Outra IA")
        self.in_tab(390, 844, "dark")
        self.assertEqual(self.pg.locator("#mcp-screens").count(), 0, "só serve com o Claude conectado")
        p = mock.patch.object(S.AUT, "from_claude", lambda *a: True)
        p.start()
        self.addCleanup(p.stop)
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                self.in_tab(wid, alt, theme_name)
                self.pg.click("#mcp-screens .sw")
                self.notice("Telas dentro do Claude ligadas")
                self.assertIs(S.load_config()["mcp_telas"], True)
                self.pg.wait_for_function("() => { const e = document.querySelector('#mcp-screens .sw.on'); if (e) e.scrollIntoView({block: 'center'}); return !!e; }")
                self.pg.wait_for_timeout(350)
                self.fits()
                self.photo(f"183-chave-{wid}")
                self.pg.click("#mcp-screens .sw")
                self.notice("Telas dentro do Claude desligadas")
                self.assertIs(S.load_config()["mcp_telas"], False)


class InServer(ViaConnector):
    """O caminho inteiro: o Claude conectado, o /mcp e a chave, que é de quem administra (Ana)."""

    def test_a_chave_e_o_claude(self):
        self.assertEqual((S.load_config()["mcp_telas"], S.app_state()["mcp"]["telas"]), (False, False), "vem desligada")
        a = FakeApp("EconomIA", TOOL_DEF["economia"][1])
        self.addCleanup(a.close)
        self.addCleanup(shutil.rmtree, os.path.join(S.SHARE_DIR, "economia"), True)
        a.publish(S.SHARE_DIR, "economia")
        view = lambda: [x["name"] for x in self.mcp(self.tok, "tools/list")[1]["result"]["tools"] if x["name"] in T.SCREEN_LIST]  # noqa: E731
        self.assertEqual(view(), [])
        self.assertEqual(self.post("/api/mcp/telas", {"on": True}, "u-beto"), (403, {"erro": "Só quem administra liga as telas dentro do Claude."}))
        self.post("/api/config", {"mcp_telas": True}, "u-beto")
        self.assertIs(S.load_config()["mcp_telas"], False, "nem pelo outro caminho")
        self.addCleanup(S.save_config, {"mcp_telas": False})
        st, e = self.post("/api/mcp/telas", {"on": True})
        self.assertEqual((st, e["mcp"]["telas"]), (200, True))
        self.assertIs(json.loads(S.options_text())["telas_dentro_do_claude"], True, "a IA vê")
        self.assertEqual(view(), ["correria_ver_compras"], "só o EconomIA tem o que mostrar")
        r = self.mcp(self.tok, "tools/call", {"name": "correria_ver_compras", "arguments": {}})[1]["result"]
        self.assertEqual((r["isError"], r["structuredContent"]["titulo"], len(r["structuredContent"]["avisos"])), (False, "Lista de compras", 1), "o app de mentira não tem a lista: a tela diz")
        self.assertIn("<!doctype html>", self.mcp(self.tok, "resources/read", {"uri": T.ADDRESS})[1]["result"]["contents"][0]["text"])
        with mock.patch.object(S.AUT, "from_claude", lambda *a: False):
            self.assertEqual(view(), [], "a IA que não mostra telas")
        self.assertEqual([x["name"] for x in S.VOICE_MCP.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, {"id": "voz", "claude": True})["result"]["tools"]
                          if x["name"] in T.SCREEN_LIST], [], "por voz não há tela")


for _c, _b in ((InConversation, Base), (InServer, ViaConnector)):  # só o preparo delas; os testes rodam lá
    for _n in [n for n in dir(_b) if n.startswith("test_")]:
        setattr(_c, _n, None)
del ViaConnector, FromScreen, _b, _c, _n

if __name__ == "__main__":
    unittest.main()
