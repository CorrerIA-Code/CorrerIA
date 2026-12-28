"""CorrerIA: o que cada tela mostra, quem recebe as telas pelo conector, a página dentro de uma conversa de mentira e a chave das Configurações. Os
apps são de mentira; casa inventada (Ana, Beto). CORRERIA_PRINTS=<pasta> guarda as fotos."""
import datetime
import json
import os
import re
import shutil
import unittest
from unittest import mock

from tests.base import AppFalso, diz_quem_administra, pasta_temp
from tests.test_acessos import PeloConector
from tests.test_tela_172 import TELAS, CasaEmDia
from tests.test_tela_177 import DaTela
from tests.test_tela_estados import Base, S
from integrations import apps as A
from ai import ferramentas as F
from ai import mcp as M
from ai import telas_ia as T

HOJE = datetime.date(2026, 11, 2)  # uma segunda
TXT, SIM = {"type": "string"}, {"type": "boolean"}
CLAUDE = {"id": "c1", "pessoa": {"nome": "Ana"}, "cliente": "Claude", "claude": True}
CODIGO = {"id": "c2", "pessoa": {"nome": "Ana"}, "cliente": "Claude Code", "claude": False}
UI = {"capabilities": {"extensions": {T.EXTENSAO: {"mimeTypes": [T.TIPO]}}}}


def f(nome, campos=None, grava=False):
    return {"nome": nome, "titulo": nome, "descricao": nome + ".", "grava": grava, "apaga": False,
            "entrada": {"type": "object", "properties": campos or {}, "required": [], "additionalProperties": False}}


FERR = {"economia": ("EconomIA", [f("lista"), f("comprei", {"produto": TXT, "desfazer": SIM}, True)]),
        "cronologia": ("CronologIA", [f("resumo"), f("marcar_feito", {"id": TXT, "feito": SIM}, True)]),
        "resolvia": ("ResolvIA", [f("resumo"), f("concluir_tarefa", {"id": TXT, "concluida": SIM}, True)]),
        "gerencia": ("GerencIA", [f("contas_a_pagar", {"de": TXT, "ate": TXT}), f("marcar_pago", {"id": TXT, "pago": SIM}, True)])}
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


class Casa(unittest.TestCase):
    """Os quatro apps ligados, com a casa de verdade deles: marcar muda o que a leitura seguinte devolve."""
    SEM = ()

    def setUp(self):
        self.share = pasta_temp(self)
        self.feitos, self.lidos, self.gravados, self.on, self.recusa = [], [], [], True, ""
        self.lista = {"Arroz 5 kg": (2, "mais barato no Mercado Sol, R$ 27,90, visto em 01/11", False), "Leite: integral": (1, "sem preço na última busca", False),
                      "Café": (1, "mais barato no Mercado Lua, R$ 18,50", True)}
        self.c, self.r, self.g = (json.loads(json.dumps(x)) for x in (CRON, RESO, GER))
        for app, (nome, lista) in FERR.items():
            if app in self.SEM:
                continue
            a = AppFalso(nome, lista)
            self.addCleanup(a.fechar)
            responde = a.rotas["/api/integracao/ferramentas"]
            a.rotas["/api/integracao/ferramentas"] = lambda h, c, r=responde, n=app: r(h, c) if h.command == "GET" else self.faz(n, c["nome"], c["argumentos"])
            a.publicar(self.share, app)
        ferr = F.Ferramentas(A.Apps(self.share, lambda *a: None, cache=0), lambda *a: None)
        self.t = T.Telas(ferr, lambda: self.on, M.muda, ao_ler=lambda q, x: self.lidos.append(x["id"]), hoje=lambda: HOJE)
        self.s = M.Servidor(ferr, "1.183.0", "Base.", ao_gravar=lambda *a: self.gravados.append((a[1]["id"], a[2])), telas=self.t)

    def faz(self, app, nome, a):
        if nome in ("lista", "resumo", "contas_a_pagar"):
            if app == self.recusa:
                return 400, {"erro": "O calendário não respondeu."}
            if nome == "lista":
                linhas = [f"- {f'{n} × ' if n > 1 else ''}{p}: {diz}" + ("; comprado 1 vez, a última em 02/11/2026; já comprado; deve acabar em 9 dia(s)" if ok else "") for p, (n, diz, ok) in self.lista.items()]
                return 200, {"texto": "\n".join(["Lista de compras (3 itens).", *linhas]) if linhas else "A lista de compras está vazia."}
            return 200, {"texto": json.dumps({"cronologia": self.c, "resolvia": self.r, "gerencia": self.g}[app])}
        if self.recusa == "marcar":
            return 400, {"erro": "Diga quem fez em quem."}
        self.feitos.append((f"{app}_{nome}", a))
        if nome == "comprei":
            n, diz, _ = self.lista[a["produto"]]
            self.lista[a["produto"]] = (n, diz, not a.get("desfazer"))
        return 200, {"texto": "Feito."}

    def pede(self, metodo, params=None, quem=CLAUDE):
        r = self.s.tratar({"jsonrpc": "2.0", "id": 1, "method": metodo, "params": params or {}}, quem)
        return r.get("result", r)

    def abre(self, nome, quem=CLAUDE, **args):
        r = self.pede("tools/call", {"name": "correria_ver_" + nome, "arguments": args}, quem)
        return r["structuredContent"], r["content"][0]["text"]

    def nomes(self, t):
        return {g["titulo"]: [(i["nome"], i["detalhe"], i["feito"]) for i in g["itens"]] for g in t["grupos"]}


class OsDados(Casa):
    def test_as_compras(self):
        t, texto = self.abre("compras")
        self.assertEqual(self.nomes(t), {"Para comprar": [("2 × Arroz 5 kg", "R$ 27,90 · Mercado Sol", False), ("Leite: integral", "", False)],
                                         "Já comprado": [("Café", "R$ 18,50 · Mercado Lua", True)]})
        arroz = t["grupos"][0]["itens"][0]
        self.assertEqual((arroz["liga"], arroz["desliga"]), ({"nome": "economia_comprei", "args": {"produto": "Arroz 5 kg"}},
                                                             {"nome": "economia_comprei", "args": {"produto": "Arroz 5 kg", "desfazer": True}}))
        self.assertEqual((t["titulo"], t["refaz"], t["avisos"]), ("Lista de compras", {"nome": "correria_ver_compras", "args": {}}, []))
        self.assertIn("- Para comprar: 2 × Arroz 5 kg · R$ 27,90 · Mercado Sol\n", texto)
        self.assertIn("- Já comprado: Café · R$ 18,50 · Mercado Lua (feito)", texto)
        self.assertEqual(self.lidos, ["economia_lista"], "o que a IA leu conta")
        self.assertEqual(self.gravados, [])
        self.lista = {}
        t, texto = self.abre("compras")
        self.assertEqual((t["grupos"], t["vazio"]), ([], "A lista está vazia."))
        self.assertIn("A lista está vazia.", texto)

    def test_as_compras_com_o_economia_de_antes(self):
        """Sem o desfazer: vale a data da última compra, e o marcado não volta."""
        antes = "- Arroz: mais barato no Mercado Sol, R$ 5,49; comprado 1 vez, a última em 02/11/2026\n- Café: sem preço na última busca; comprado 1 vez, a última em 01/11/2026"
        t = T.compras(antes, HOJE, lambda n, campo=None: not campo)
        self.assertEqual(self.nomes(t), {"Para comprar": [("Café", "", False)], "Já comprado": [("Arroz", "R$ 5,49 · Mercado Sol", True)]})
        self.assertIsNone(t["grupos"][0]["itens"][0]["desliga"])
        self.assertNotIn("liga", t["grupos"][1]["itens"][0])

    def test_o_dia(self):
        t, _ = self.abre("dia")
        self.assertEqual(t["titulo"], "Hoje, segunda 02/11")
        self.assertEqual(self.nomes(t), {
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
        self.assertEqual(self.lidos, ["cronologia_resumo", "resolvia_resumo"])

    def test_as_contas(self):
        t, texto = self.abre("contas")
        self.assertEqual(self.nomes(t), {"Atrasadas": [("Luz", "venceu 30/10", False)], "Até 09/11": [("Fatura Banco Lua", "vence hoje · Banco Lua", False), ("Escola", "vence qui 05/11", False)],
                                         "Pagas": [("Internet", "01/11", True)]})
        self.assertEqual([i["valor"] for x in t["grupos"] for i in x["itens"]], [210.5, 1500, 800, 99.9])
        self.assertEqual([x["itens"][0]["liga"]["nome"] for x in t["grupos"]], ["gerencia_marcar_pago"] * 3)
        self.assertEqual(t["grupos"][1]["itens"][1]["liga"], {"nome": "cronologia_marcar_feito", "args": {"id": "b1"}})
        self.assertIn("- Atrasadas: Luz · R$ 210,50 · venceu 30/10", texto)
        t, _ = self.abre("contas", dias=30)
        self.assertEqual([n for n, _, _ in self.nomes(t)["Até 02/12"]], ["Fatura Banco Lua", "Escola", "Condomínio"])
        self.assertEqual(t["refaz"]["args"], {"dias": 30})
        for ruim in (0, 900, "sete", True):
            self.assertIn(self.abre("contas", dias=ruim)[0]["refaz"]["args"].get("dias", 7), (1, 7, 60))

    def test_so_ver_nao_tem_o_que_marcar(self):
        for tela in ("compras", "dia", "contas"):
            t, _ = self.abre(tela, dict(CLAUDE, so_ver=True))
            self.assertFalse([i for g in t["grupos"] for i in g["itens"] if i.get("liga") or i.get("desliga")], tela)

    def test_o_app_que_nao_respondeu(self):
        self.recusa = "cronologia"
        t, texto = self.abre("dia")
        self.assertEqual((list(self.nomes(t)), t["avisos"]), (["Tarefas"], ["O calendário não respondeu."]))
        self.assertEqual(len(self.nomes(t)["Tarefas"]), 3, "sem as Rotinas, a espelhada aparece")
        self.assertIn("O calendário não respondeu.", texto)
        self.recusa = "economia"
        t, texto = self.abre("compras")
        self.assertEqual((t["grupos"], t["vazio"], t["avisos"]), ([], "", ["O calendário não respondeu."]), "não diz que está vazia")

    def test_o_texto_da_ia_tem_teto(self):
        self.lista = {f"Item {i}": (1, "sem preço na última busca", False) for i in range(100)}
        t, texto = self.abre("compras")
        self.assertEqual((len(t["grupos"][0]["itens"]), texto.count("\n- "), texto.splitlines()[-1]), (100, 80, "E mais 20 na tela."))


class SoOCronologia(Casa):
    SEM = ("economia", "resolvia", "gerencia")

    def test_so_as_telas_que_ha(self):
        self.assertEqual([x["name"] for x in self.t.lista()], ["correria_ver_dia", "correria_ver_contas"])
        self.assertEqual([n for v in self.nomes(self.abre("contas")[0]).values() for n, _, _ in v], ["Luz", "Escola"], "as do GerencIA que o CronologIA mostra também")
        self.assertEqual(self.abre("dia")[0]["avisos"], [], "o app que não há não é erro")


class OConector(Casa):
    def telas(self, quem):
        return [x["name"] for x in self.pede("tools/list", quem=quem)["tools"] if x["name"] in T.TELAS]

    def test_quem_recebe(self):
        tres = ["correria_ver_compras", "correria_ver_dia", "correria_ver_contas"]
        self.assertEqual((self.telas(CLAUDE), self.telas(CODIGO)), (tres, []))
        self.assertEqual(self.pede("initialize", quem=CODIGO)["capabilities"], {"tools": {"listChanged": False}})
        self.assertEqual(self.pede("initialize", UI, CODIGO)["capabilities"], {"tools": {"listChanged": False}, "resources": {}})
        self.assertEqual(self.telas(CODIGO), tres, "a IA que disse que mostra telas também")
        self.assertEqual(self.telas(dict(CODIGO, id="c3")), [])
        for torto in ({"capabilities": []}, {"capabilities": {"extensions": {T.EXTENSAO: {"mimeTypes": ["text/plain"]}}}}, {"capabilities": {"extensions": []}}):
            self.assertIn("serverInfo", self.pede("initialize", torto, dict(CODIGO, id="c4")))
        self.assertEqual(self.telas(dict(CODIGO, id="c4")), [])
        self.assertEqual(self.telas(dict(CLAUDE, so_ver=True)), tres, "só mostram")
        x = next(x for x in self.pede("tools/list")["tools"] if x["name"] == "correria_ver_contas")
        self.assertEqual((x["_meta"]["ui"], x["annotations"]["readOnlyHint"], list(x["inputSchema"]["properties"])), ({"resourceUri": T.ENDERECO}, True, ["dias"]))

    def test_a_pagina(self):
        self.assertEqual(self.pede("resources/list"), {"resources": [{"uri": T.ENDERECO, "name": "Telas do CorrerIA", "mimeType": T.TIPO}]})
        c = self.pede("resources/read", {"uri": T.ENDERECO})["contents"][0]
        self.assertEqual((c["uri"], c["mimeType"], c["_meta"]), (T.ENDERECO, T.TIPO, {"ui": {"prefersBorder": True}}))
        self.assertTrue(c["text"].startswith("<!doctype html>"))
        self.assertEqual(re.findall(r"""(?:src|href)=|url\(|@import|fetch\(|innerHTML|https?://(?!www\.w3\.org/2000/svg)""", c["text"]), [], "nada de fora, e nada dos apps vira HTML")
        self.assertEqual(self.pede("resources/read", {"uri": "ui://outra"})["error"]["code"], -32002)
        self.assertEqual(self.pede("resources/read", {"uri": T.ENDERECO}, CODIGO)["error"]["code"], -32002)
        self.assertEqual(self.pede("resources/list", quem=CODIGO), {"resources": []})

    def test_desligada(self):
        self.on = False
        self.assertEqual((self.telas(CLAUDE), self.pede("resources/list"), self.pede("initialize", UI)["capabilities"]), ([], {"resources": []}, {"tools": {"listChanged": False}}))
        r = self.pede("tools/call", {"name": "correria_ver_dia"})
        self.assertEqual((r["isError"], r["content"][0]["text"]), (True, T.DESLIGADAS), "a lista de antes, que a IA guardou")
        self.assertEqual(self.lidos, [])


# a conversa de mentira: abre a página como o Claude abre, num quadro sem a origem dele e sem internet, e leva os pedidos ao conector
CONVERSA = """<!doctype html><meta name="color-scheme" content="light dark"><style>body { margin: 0; background: light-dark(#fff, #262624); }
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


class NaConversa(Base, Casa):
    def setUp(self):
        Base.setUp(self)
        Casa.setUp(self)

    def conversa(self, tela, largura=390, tema="light", quem=CLAUDE, velho=0, **args):
        """Abre a tela numa conversa; velho: há quantos segundos ela foi pedida."""
        pg = self.nav.new_page()
        self.addCleanup(pg.close)
        self.erros_ia = []
        pg.on("pageerror", lambda e: self.erros_ia.append(str(e)))
        pg.on("console", lambda m: self.erros_ia.append(m.text) if m.type == "error" else None)
        pg.set_viewport_size({"width": largura, "height": 900})
        pg.emulate_media(color_scheme=tema)
        pg.expose_function("pedir", lambda p: self.s.tratar({"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": p}, quem))
        r = self.pede("tools/call", {"name": "correria_ver_" + tela, "arguments": args}, quem)
        if r.get("structuredContent"):
            r["structuredContent"]["em"] = pg.evaluate("Date.now()") - velho * 1000
        pg.set_content(CONVERSA)
        html = self.pede("resources/read", {"uri": T.ENDERECO}, quem)["contents"][0]["text"]
        regra = "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:\">"
        pg.evaluate("([html, r, tema]) => { jeito.tema = tema; jeito.resultado = r; document.querySelector('iframe').srcdoc = html; }", [html.replace("<head>", "<head>" + regra, 1), r, tema])
        self.ia, self.q = pg, pg.frame_locator("iframe")
        self.q.locator("h1, .aviso:not(:text('Abrindo'))").first.wait_for()
        return self.q

    def viu(self, js, tempo=3000):
        self.ia.wait_for_function(js, timeout=tempo)

    def test_marca_e_desmarca(self):
        q = self.conversa("compras")
        self.assertEqual((q.locator("h1").inner_text(), q.locator("#falta").inner_text(), q.locator("h2").all_inner_texts()), ("Lista de compras", "Falta comprar 2", ["Para comprar", "Já comprado"]))
        arroz = q.get_by_role("checkbox", name=re.compile("Arroz"))
        arroz.click()
        self.viu("contexto.length === 1")
        self.assertEqual((arroz.get_attribute("aria-checked"), q.locator("#falta").inner_text()), ("true", "Falta comprar 1"))
        self.assertEqual((self.feitos, self.gravados), ([("economia_comprei", {"produto": "Arroz 5 kg"})], [("economia_comprei", {"produto": "Arroz 5 kg"})]))
        q.get_by_role("checkbox", name=re.compile("Café")).click()
        self.viu("contexto.length === 2")
        self.assertEqual(self.ia.evaluate("contexto[1]"), "Na tela Lista de compras, a pessoa mudou. Marcou: 2 × Arroz 5 kg. Desmarcou: Café.")
        self.assertEqual(self.feitos[-1], ("economia_comprei", {"produto": "Café", "desfazer": True}))
        q.get_by_role("checkbox", name=re.compile("Leite")).click()
        arroz.click()
        self.viu("contexto.length === 4")
        arroz.click()
        q.get_by_role("checkbox", name=re.compile("Café")).click()
        self.viu("contexto.length === 6")
        self.assertEqual(q.locator("#falta").inner_text(), "Tudo comprado")
        q.get_by_role("button", name="Atualizar").click()
        q.locator("h2").nth(0).filter(has_text="Já comprado").wait_for()
        self.assertEqual(q.locator(".item.feito").count(), 3)
        self.assertEqual(self.erros_ia, [])

    def test_o_app_recusou(self):
        q = self.conversa("dia")
        self.recusa = "marcar"
        q.get_by_role("checkbox", name=re.compile("Vitamina D")).click()
        q.get_by_role("alert").wait_for()
        self.assertEqual(q.get_by_role("alert").inner_text(), "Diga quem fez em quem.")
        self.assertEqual(q.get_by_role("checkbox", name=re.compile("Vitamina D")).get_attribute("aria-checked"), "false", "volta como estava")
        self.assertEqual((self.feitos, self.ia.evaluate("contexto")), ([], []))
        self.assertEqual(q.locator("#falta").inner_text(), "Falta fazer 5")

    def test_so_ver(self):
        q = self.conversa("compras", quem=dict(CLAUDE, so_ver=True))
        self.assertEqual((q.get_by_role("checkbox").count(), q.locator(".bola").count(), q.locator("#falta").inner_text()), (0, 0, "Falta comprar 2"))

    def test_a_conversa_reaberta_pede_de_novo(self):
        self.lista["Café"] = (1, "sem preço na última busca", True)
        q = self.conversa("compras", velho=30)
        self.ia.wait_for_timeout(200)
        self.assertEqual(self.lidos, ["economia_lista"], "a de agora não pede outra vez")
        q = self.conversa("compras", velho=4000)
        self.viu("recados.some(m => m.method === 'tools/call')")
        self.assertEqual(self.ia.evaluate("recados.find(m => m.method === 'tools/call').params"), {"name": "correria_ver_compras", "arguments": {}})
        self.ia.wait_for_timeout(300)
        self.assertEqual((self.ia.evaluate("recados.filter(m => m.method === 'tools/call').length"), q.locator("#de-novo.indo").count()), (1, 0), "uma vez só")

    def test_muitos_itens_e_o_teclado(self):
        self.lista = {f"Item {i:02d}": (1, "sem preço na última busca", False) for i in range(40)}
        q = self.conversa("compras")
        self.assertEqual(q.locator(".item").count(), 15)
        q.get_by_role("button", name="Mostrar os outros 25").click()
        self.assertEqual((q.locator(".item").count(), q.locator(".mais").count()), (40, 0))
        q.locator(".item").nth(2).focus()
        self.ia.keyboard.press("Space")
        self.viu("contexto.length === 1")
        self.assertEqual(q.locator(".item:focus").inner_text().strip(), "Item 02", "o foco fica na linha")

    def test_o_que_nao_e_dado_da_tela(self):
        self.on = False
        q = mock.Mock()
        with mock.patch.object(self.t, "vale", lambda quem: True):
            q = self.conversa("compras")
        self.assertEqual(q.locator(".aviso").inner_text(), T.DESLIGADAS)
        self.ia.evaluate("manda({ id: 77, method: 'ui/resource-teardown', params: {} }); manda({ id: 78, method: 'ui/outra', params: {} })")
        self.viu("recados.some(m => m.id === 78)")
        self.assertEqual(self.ia.evaluate("recados.filter(m => m.id > 70).map(m => m.result ? 'ok' : m.error.code)"), ["ok", -32601])

    def test_as_tres_nos_tamanhos(self):
        for larg, _, tema in TELAS:
            for tela in ("compras", "dia", "contas"):
                with self.subTest(largura=larg, tela=tela):
                    q = self.conversa(tela, min(larg, 720), tema)
                    self.ia.wait_for_timeout(150)
                    corpo = q.locator("body")
                    self.assertEqual(corpo.evaluate("() => document.documentElement.scrollWidth - innerWidth"), 0, "sem rolar para o lado")
                    self.assertLessEqual(abs(corpo.evaluate("() => document.getElementById('tela').getBoundingClientRect().height - innerHeight")), 1, "o quadro tem a altura da tela")
                    self.assertEqual(corpo.evaluate("() => [...document.querySelectorAll('button')].filter(b => b.offsetHeight < 44).length"), 0)
                    if tela != "contas":
                        self.assertEqual(corpo.evaluate("() => new Set([...document.querySelectorAll('ul')].map(u => [...u.querySelectorAll('.bola')].map(b => b.getBoundingClientRect().left)).flat()).size"), 1)
                    self.assertEqual(self.erros_ia, [])
                    if os.environ.get("CORRERIA_PRINTS"):
                        self.ia.set_viewport_size({"width": min(larg, 720), "height": int(corpo.evaluate("() => innerHeight"))})
                        self.ia.screenshot(path=os.path.join(os.environ["CORRERIA_PRINTS"], f"183-{tela}-{larg}.png"))


class AChave(DaTela):
    def test_liga_e_desliga(self):
        diz_quem_administra(self, S)
        S.salvar_config({"mcp_telas": False})
        self.addCleanup(S.salvar_config, {"mcp_telas": False})
        self.conectar("Outra IA")
        self.na_aba(390, 844, "dark")
        self.assertEqual(self.pg.locator("#mcp-telas").count(), 0, "só serve com o Claude conectado")
        p = mock.patch.object(S.AUT, "do_claude", lambda *a: True)
        p.start()
        self.addCleanup(p.stop)
        for larg, alt, tema in TELAS:
            with self.subTest(largura=larg):
                self.na_aba(larg, alt, tema)
                self.pg.click("#mcp-telas .sw")
                self.aviso("Telas dentro do Claude ligadas")
                self.assertIs(S.ler_config()["mcp_telas"], True)
                self.pg.wait_for_function("() => { const e = document.querySelector('#mcp-telas .sw.on'); if (e) e.scrollIntoView({block: 'center'}); return !!e; }")
                self.pg.wait_for_timeout(350)
                self.cabe()
                self.foto(f"183-chave-{larg}")
                self.pg.click("#mcp-telas .sw")
                self.aviso("Telas dentro do Claude desligadas")
                self.assertIs(S.ler_config()["mcp_telas"], False)


class NoServidor(PeloConector):
    """O caminho inteiro: o Claude conectado, o /mcp e a chave, que é de quem administra (Ana)."""

    def test_a_chave_e_o_claude(self):
        self.assertEqual((S.ler_config()["mcp_telas"], S.estado()["mcp"]["telas"]), (False, False), "vem desligada")
        a = AppFalso("EconomIA", FERR["economia"][1])
        self.addCleanup(a.fechar)
        self.addCleanup(shutil.rmtree, os.path.join(S.SHARE_DIR, "economia"), True)
        a.publicar(S.SHARE_DIR, "economia")
        ver = lambda: [x["name"] for x in self.mcp(self.tok, "tools/list")[1]["result"]["tools"] if x["name"] in T.TELAS]  # noqa: E731
        self.assertEqual(ver(), [])
        self.assertEqual(self.post("/api/mcp/telas", {"on": True}, "u-beto"), (403, {"erro": "Só quem administra liga as telas dentro do Claude."}))
        self.post("/api/config", {"mcp_telas": True}, "u-beto")
        self.assertIs(S.ler_config()["mcp_telas"], False, "nem pelo outro caminho")
        self.addCleanup(S.salvar_config, {"mcp_telas": False})
        st, e = self.post("/api/mcp/telas", {"on": True})
        self.assertEqual((st, e["mcp"]["telas"]), (200, True))
        self.assertIs(json.loads(S.texto_opcoes())["telas_dentro_do_claude"], True, "a IA vê")
        self.assertEqual(ver(), ["correria_ver_compras"], "só o EconomIA tem o que mostrar")
        r = self.mcp(self.tok, "tools/call", {"name": "correria_ver_compras", "arguments": {}})[1]["result"]
        self.assertEqual((r["isError"], r["structuredContent"]["titulo"], len(r["structuredContent"]["avisos"])), (False, "Lista de compras", 1), "o app de mentira não tem a lista: a tela diz")
        self.assertIn("<!doctype html>", self.mcp(self.tok, "resources/read", {"uri": T.ENDERECO})[1]["result"]["contents"][0]["text"])
        with mock.patch.object(S.AUT, "do_claude", lambda *a: False):
            self.assertEqual(ver(), [], "a IA que não mostra telas")
        self.assertEqual([x["name"] for x in S.VOZ_MCP.tratar({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, {"id": "voz", "claude": True})["result"]["tools"]
                          if x["name"] in T.TELAS], [], "por voz não há tela")


for _c, _b in ((NaConversa, Base), (NoServidor, PeloConector)):  # só o preparo delas; os testes rodam lá
    for _n in [n for n in dir(_b) if n.startswith("test_")]:
        setattr(_c, _n, None)
del PeloConector, CasaEmDia, DaTela, _b, _c, _n

if __name__ == "__main__":
    unittest.main()
