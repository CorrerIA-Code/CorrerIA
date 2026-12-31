"""A tela do GerencIA nas partes de sistema: a conversa com o servidor, o microfone, o toque, o tema, as opções e casos de canto.

Roda o app.js de verdade num Chromium (base em tests/screen_base.py: relógio parado em 02/11/2026 10:00, 390 px), com
microfone falso do próprio Chromium (--use-fake-device-for-media-stream: um bipe) e permissão de microfone.
Dois jeitos de abrir a página:
  - a prévia (window.GERENCIA_DEMO): os dados ficam na memória (apiDemo), como nos outros testes da tela;
  - "com servidor" (sem GERENCIA_DEMO): o app usa api_server, e um window.fetch falso faz o papel do server.py
    (window.__srv: guarda cada pedido com método, rota, corpo e cabeçalhos; responde como o servidor, ou o que o teste
    mandar em __srv.resp; com __srv.segurar a resposta só vem quando o teste soltar). O relógio de 20 s que confere se
    outro app mudou algo fica guardado em __srv.aCada20s, para o teste chamar na hora certa.

Um teste marcado com @unittest.expectedFailure e "BUG:" descreve o comportamento certo que o app ainda não tem.
Dados sempre inventados (Ana, Beto, Carla, Banco Azul, Banco Verde).
"""
import json
import os
import unittest

from tests.base import import_server, start_playwright
from tests.screen_base import Screen, base, BANKS, INDEX, sync_playwright
import_server()
from services import house_goods as bens_py  # noqa: E402

READY = "window.GERENCIA_TESTE && window.GERENCIA_TESTE.S && window.GERENCIA_TESTE.S.d"

# o servidor de mentira (só nas páginas "com servidor"): as mesmas rotas do server.py, com as respostas de costume
SERVER = r"""
(() => {
  const clone = x => JSON.parse(JSON.stringify(x));
  const srv = window.__srv = { pedidos: [], resp: Object.assign({}, window.__srvInicio || {}), segurar: {}, presos: [], ultimo: null, aCada20s: null };
  srv.d = { rev: 1, ajustes: {}, bancos: [], investimentos: [], lancamentos: [], recorrencias: [], historico: [],
    indices: { cdi: 13.65, selic: 13.75, ipca: 4.58, tr: 0.17, auto: true, fonte: 'padrao', atualizado_em: null, datas: {}, erro: null } };
  const estado = () => Object.assign(clone(srv.d), { usuario: 'Ana', integracao_ultimo: srv.ultimo });
  const dicas = () => [200, { dicas: [], assinaturas: [], conferindo: false, catalogo: ['Spotify'], dolar: null }];
  const bens = () => [200, { ok: false, motivo: 'O InventarIA não está instalado.' }];
  const padrao = {
    'GET api/state': () => [200, estado()],
    'PUT api/state': c => {
      const guardados = srv.d.pedidos || [];
      if (c.pedido && guardados.includes(c.pedido)) return [200, estado()];
      if (c.rev !== srv.d.rev) return [409, estado()];
      for (const k of ['bancos', 'investimentos', 'ajustes', 'exemplo', 'lancamentos', 'recorrencias', 'categorias', 'beneficios', 'metas', 'horas']) if (k in c) srv.d[k] = c[k];
      if (c.substituir_historico) srv.d.historico = c.historico || [];
      if (c.pedido) srv.d.pedidos = [...guardados, c.pedido].slice(-20);
      srv.d.rev++;
      return [200, estado()];
    },
    'PUT api/indices': c => {
      for (const k of ['cdi', 'selic', 'ipca', 'tr']) if (k in c) Object.assign(srv.d.indices, { [k]: c[k], fonte: 'manual' });
      if ('auto' in c) srv.d.indices.auto = !!c.auto;
      return [200, estado()];
    },
    'POST api/indices/atualizar': () => { Object.assign(srv.d.indices, { cdi: 14.15, fonte: 'bcb', atualizado_em: '2026-11-02T09:30:00-03:00', erro: null }); return [200, estado()]; },
    'POST api/backup': () => [200, { arquivo: 'gerencia-2026-11-02-1000.zip', pasta: 'share/gerencia' }],
    'POST api/importar': () => [200, estado()],
    'POST api/importar/comecar': () => [200, { id: 'a1b2', parte: 4 << 20 }],
    'POST api/importar/parte': c => [200, { recebido: +new URLSearchParams(srv.pedidos.at(-1).busca).get('de') + (c.tamanho || 0) }],
    'POST api/importar/fim': () => [200, estado()],
    'POST api/importar/desistir': () => [200, { ok: true }],
    'GET api/versoes': () => [200, []],
    'GET api/novidades': () => [200, { versoes: [] }],
    'POST api/versoes/restaurar': () => [200, estado()],
    'POST api/fotos': () => [200, { arquivo: 'foto-1.jpg' }],
    'GET api/ia/status': () => [200, { pronta: true, entidades: [{ id: 'ai_task.ia_da_casa', nome: 'IA da Casa', imagens: true }], selecionada: '' }],
    'POST api/ia/ler': () => [200, { lancamentos: [], investimentos: [], entidade: 'ai_task.ia_da_casa' }],
    'GET api/dicas': dicas, 'POST api/dicas/conferir': dicas,
    'GET api/bens': bens, 'POST api/bens/atualizar': bens,
    'GET api/ia/uso': () => [200, { today: null, days: [] }],
    'GET api/voz/status': () => [200, { pronta: true, nome: 'Fala da Casa', selecionada: '',
      opcoes: [{ id: 'stt.fala_da_casa', nome: 'Fala da Casa', idioma: 'pt-BR', preferido: true }] }],
    'POST api/voz': () => [200, { texto: 'gastei 45 no mercado', nome: 'Fala da Casa' }],
    'GET api/backups': () => [200, { disponivel: true, backups: [] }],
    'POST api/backups/restaurar': () => [200, estado()],
    'GET api/chat': () => [200, { mensagens: [] }],
    'POST api/chat': c => [200, { mensagens: [{ id: 'm1', papel: 'eu', texto: c.texto, fala: !!c.fala }, { id: 'm2', papel: 'ia', texto: 'Anotado.' }] }],
    'POST api/chat/acao': () => [200, { mensagens: [] }],
    'POST api/chat/limpar': () => [200, { mensagens: [] }],
    'POST api/dados/entendi': () => { srv.d.dados = {}; return [200, { ok: true, dados: {} }]; },
    'GET api/rev': () => [200, { rev: srv.d.rev, dados: srv.d.dados || {}, integracao_ultimo: srv.ultimo }],
  };
  const corpoDe = b => {
    if (b == null) return null;
    if (typeof b === 'string') { try { return JSON.parse(b); } catch (e) { return b; } }
    if (b instanceof File) return { arquivo: b.name, tamanho: b.size, tipo: b.type };
    if (b instanceof Blob) return { tamanho: b.size };
    if (ArrayBuffer.isView(b)) return { bytes: b.byteLength, amostras: b.length };
    return String(b);
  };
  window.fetch = async (url, op = {}) => {
    const metodo = (op.method || 'GET').toUpperCase(), rota = String(url).split('?')[0], chave = metodo + ' ' + rota;
    const corpo = corpoDe(op.body);
    srv.pedidos.push({ metodo, rota, corpo, busca: String(url).split('?')[1] || '', cabecalhos: op.headers || {}, cache: op.cache || '' });
    const responder = () => {
      const r = srv.resp[chave] || srv.resp['*'];
      if (r && r.cai) throw new TypeError('Failed to fetch');  // sem rede, o erro do navegador
      const [status, json] = r ? [r.status || 200, r.corpo] : padrao[chave] ? padrao[chave](corpo) : [404, { erro: 'Rota não existe: ' + chave }];
      if (srv.perder === chave) { srv.perder = ''; throw new TypeError('Failed to fetch'); }  // o pedido chegou e valeu; a resposta é que se perdeu
      const txt = json === undefined ? '' : typeof json === 'string' ? json : JSON.stringify(json);
      return new Response(txt, { status, headers: { 'Content-Type': typeof json === 'string' ? 'text/html' : 'application/json' } });
    };
    if (srv.segurar[chave]) return new Promise(ok => srv.presos.push({ chave, ir: () => ok(responder()) }));
    return responder();
  };
  srv.soltar = chave => {
    delete srv.segurar[chave];
    const p = srv.presos.filter(x => x.chave === chave);
    srv.presos = srv.presos.filter(x => x.chave !== chave);
    p.forEach(x => x.ir());
    return p.length;
  };
  // o app confere a cada 20 s se outro app mudou algo: aqui o teste chama quando quiser
  const si = window.setInterval;
  window.setInterval = (fn, ms, ...a) => { if (ms === 20000) { srv.aCada20s = fn; return 0; } return si(fn, ms, ...a); };
})();
"""

# um pequeno PDF inventado (o conteúdo não importa: a IA é falsa nestes testes)
PDF = b"%PDF-1.4\n% recibo inventado\n%%EOF\n"

CDB = {"id": "cdb-azul", "nome": "CDB Azul", "banco": "b-azul", "tipo": "cdb", "valor": 10000, "data_valor": "2026-05-04", "indexador": "cdi_pct",
       "taxa": 100, "liquidez": "vencimento", "vencimento": "2028-01-10", "titular": "meu"}
RESERVE = {"id": "res-verde", "nome": "Reserva Verde", "banco": "b-verde", "tipo": "caixinha", "valor": 2000, "data_valor": "2026-11-02",
           "indexador": "parado", "taxa": 0, "liquidez": "diaria", "titular": "meu"}
CDB_BETO = {"id": "cdb-beto", "nome": "CDB do Beto", "banco": "b-azul", "tipo": "cdb", "valor": 700, "data_valor": "2026-11-02",
            "indexador": "parado", "taxa": 0, "liquidez": "vencimento", "titular": "terceiros", "terceiro": "Beto"}

# o dia a dia (restaurante): agosto 450, setembro 500 e outubro 900 (média dos 3 meses: 616,67)
RESTAURANTS = [{"id": f"rest{m}", "tipo": "despesa", "descricao": "Restaurante", "valor": v, "data": f"2026-{m:02d}-15", "pago": True,
                 "categoria": "c-restaurantes"} for m, v in ((7, 400), (8, 450), (9, 500), (10, 900))]

# bens do InventarIA como o servidor entrega (/api/bens), inventados
ASSETS = {"ok": True, "hoje": 30000, "registrado": 36000, "perde_ano": 4200, "n": 12, "versao": "1.18.0",
        "categorias": [{"id": "eletronicos", "nome": "Eletrônicos", "taxa": 20, "registrado": 16000, "hoje": 12000, "n": 5},
                       {"id": "moveis", "nome": "Móveis", "taxa": 10, "registrado": 20000, "hoje": 18000, "n": 7}],
        "comodos": [{"id": "sala", "nome": "Sala", "hoje": 20000, "n": 8}, {"id": "quarto", "nome": "Quarto", "hoje": 10000, "n": 4}]}
NEW_ASSETS = dict(ASSETS, hoje=31500, n=13)
# bens cadastrados aqui (tipo Bens): o carro da Carla (veículos) e os móveis da casa de praia, separados em duas categorias
CAR = {"id": "carro-carla", "nome": "Carro da Carla", "banco": "", "tipo": "bens", "valor": 40000, "data_valor": "2026-11-02", "indexador": "deprecia",
         "taxa": 15, "categoria_bem": "veiculos", "liquidez": "diaria", "titular": "terceiros", "terceiro": "Carla"}
BEACH = {"id": "moveis-praia", "nome": "Casa de praia", "banco": "", "tipo": "bens", "valor": 10000, "data_valor": "2026-11-02", "indexador": "deprecia",
         "taxa": 12, "categoria_bem": "varias", "liquidez": "diaria", "titular": "meu",
         "partes": [{"categoria": "moveis", "valor": 8000, "taxa": 10}, {"categoria": "eletronicos", "valor": 2000, "taxa": 20}]}

# o salário fixo da Ana (dia 5, 5.000 brutos, INSS de 11% na fonte) e o plano de saúde descontado dele (250 por mês)
SALARY = {"id": "r-sal", "tipo": "receita", "descricao": "Salário", "valor": 5000, "dia": 5, "inicio": "2026-01", "conta": "k-verde", "categoria": "c-salario",
           "descontos": [{"id": "d-inss", "descricao": "INSS", "modo": "pct", "valor": 11, "base": "", "categoria": "c-impostos"}]}
PLAN_DATA = {"id": "r-plano", "tipo": "despesa", "descricao": "Plano de saúde", "valor": 250, "dia": 5, "inicio": "2026-01", "categoria": "c-saude", "vinculo": "r-sal"}
# o recibo de novembro: bruto 5.000, INSS 550 (11%), IR 300 (6%) e o plano agora de 300 (líquido 3.850)
PAYSLIP = {"data": "2026-11-05", "creditos": [{"descricao": "Salário base", "valor": 5000}],
            "debitos": [{"descricao": "INSS", "valor": 550, "tipo": "imposto"}, {"descricao": "Imposto de renda", "valor": 300, "tipo": "imposto"},
                        {"descricao": "Plano de saúde", "valor": 300, "tipo": "saude"}],
            "total_creditos": 5000, "total_debitos": 1150, "liquido": 3850}

CONTRIBUTION = {"id": "r-apo", "tipo": "despesa", "descricao": "Aporte mensal", "valor": 800, "dia": 10, "inicio": "2026-01", "aporte": True,
          "categoria": "c-investimentos", "conta": "k-verde"}


def _cleaned(t):
    return " ".join(str(t or "").replace("\xa0", " ").split())


# Um Chromium só para o arquivo todo, com o microfone falso (cada classe abre a sua página num contexto novo)
_NAV = {}


def setUpModule():
    if sync_playwright:
        _NAV["pw"] = start_playwright()
        _NAV["b"] = _NAV["pw"].chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
                                                      "--autoplay-policy=no-user-gesture-required"])


def tearDownModule():
    if _NAV:
        _NAV.pop("b").close()
        _NAV.pop("pw").stop()


def starting_rates():
    """Os índices de partida, da tabela que o robô mantém em dia: {mes, cdi, selic, ipca, tr}."""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "tables", "starting-rates.json"), encoding="utf-8") as f:
        return json.load(f)["data"]


def starting_month():
    """O mês dos índices de partida, por extenso."""
    year, month = starting_rates()["mes"].split("-")
    return f"{'janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro'.split()[int(month) - 1]} de {year}"


class SystemScreen(Screen):
    """A página da prévia (DEMO = True) ou com o servidor de mentira (DEMO = False), sem animação de janelas (reduzir movimento)."""
    DEMO = True
    MOVEMENT = "reduce"
    TAP = False

    @classmethod
    def setUpClass(cls):
        cls.pw, cls.b = _NAV["pw"], _NAV["b"]
        cls.ctx = cls.b.new_context(timezone_id="America/Sao_Paulo", locale="pt-BR", viewport={"width": cls.WIDTH, "height": cls.HEIGHT},
                                    reduced_motion=cls.MOVEMENT, has_touch=cls.TAP, permissions=["microphone"])
        cls.errors = []
        cls.pg = cls.add_new_page(cls.errors)
        cls.pg.wait_for_function(READY)
        cls.pg.evaluate("window.__UI0 = JSON.stringify(window.GERENCIA_TESTE.S.ui)")

    @classmethod
    def add_new_page(cls, errors, before=""):
        """Uma página nova deste contexto, com o app aberto (antes: um script que roda antes de tudo)."""
        pg = cls.ctx.new_page()
        pg.set_default_timeout(5000)
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.clock.set_fixed_time("2026-11-02T10:00:00-03:00")
        pg.add_init_script(before + ("window.GERENCIA_DEMO = true;" if cls.DEMO else SERVER) + "window.GERENCIA_TESTE = true;")
        pg.goto(INDEX)
        return pg

    @classmethod
    def tearDownClass(cls):
        cls.ctx.close()

    def open_(self, d=None, ui=None, assets=None):
        # um pedido de dicas agendado por um teste anterior não entra no meio deste
        self.js("(clearTimeout(T.tipsSchedule), clearTimeout(T.tipsTimer), true)")
        super().open_(d, ui, assets)
        # a janela do teste anterior some na hora (o fundo escuro dela seguraria o primeiro toque)
        self.js("(T.TOP_SHEET || (document.getElementById('sheets').innerHTML = ''), true)")

    def wait_for_notice(self, part, ms=4000):
        """Espera o aviso (embaixo) com este texto e devolve o texto inteiro."""
        self.pg.wait_for_function("t => { const e = document.getElementById('toast'); return e.classList.contains('on') && e.textContent.includes(t); }",
                                  arg=part, timeout=ms)
        return self.notice()

    def replace_api(self, name, js_body):
        """Troca uma função da api por uma falsa (JavaScript) até o fim do teste."""
        self.js("(window.__api0 = window.__api0 || {}, (a[0] in window.__api0) || (window.__api0[a[0]] = T.api[a[0]]), "
                "T.api[a[0]] = new Function('return (' + a[1] + ')')(), true)", [name, js_body])
        self.addCleanup(lambda: self.js("(T.api[a] = window.__api0[a], delete window.__api0[a], true)", name))

    def hold_api(self, name):
        """A resposta desta função da api só chega no release_api: o que a tela mostra enquanto espera não depende do relógio."""
        self.replace_api(name, "((api, antes) => { const solta = new Promise(r => { window.__soltar = r; }); "
                              "return async (...a) => { await solta; return antes.apply(api, a); }; })(window.GERENCIA_TESTE.api, window.GERENCIA_TESTE.api.%s)" % name)

    def release_api(self):
        self.js("(window.__soltar(), true)")

    def row(self, sel, contains):
        """O texto (espaços juntados) do primeiro elemento com este texto, ou None."""
        return self.js("(e => e ? e.innerText.replace(/\\s+/g, ' ').trim() : null)([...document.querySelectorAll(a[0])].find(e => e.innerText.includes(a[1])))",
                       [sel, contains])

    def cleaned(self, sel):
        return _cleaned(self.text(sel))

    def gallery(self, sel):
        """Toca num botão que abre a escolha de arquivo; devolve a escolha aberta."""
        with self.pg.expect_file_chooser() as fc:
            self.pg.locator(sel).first.click()
        return fc.value


class ServerScreen(SystemScreen):
    """O app como no Home Assistant (api_server), com o servidor de mentira."""
    DEMO = False

    def setUp(self):
        self.js("(Object.assign(window.__srv, { resp: {}, segurar: {}, ultimo: null, perder: '' }), true)")

    def open_(self, d=None, ui=None, assets=None):
        super().open_(d, ui, assets)
        self.clear_requests()

    def clear_requests(self):
        self.js("(window.__srv.pedidos = [], true)")

    def requests(self, route=None):
        """Os pedidos que a tela fez ao servidor ([metodo, rota]), em ordem; com rota, só os dela."""
        p = self.js("window.__srv.pedidos.map(p => [p.metodo, p.rota])")
        return [x for x in p if route is None or x[1] == route]

    def answer(self, key, status=200, body=None):
        self.js("(window.__srv.resp[a[0]] = { status: a[1], corpo: a[2] === null ? undefined : a[2] }, true)", [key, status, body])

    def hold(self, key):
        self.js("(window.__srv.segurar[a] = true)", key)

    def drop(self, key):
        n = self.js("window.__srv.soltar(a)", key)
        self.wait()
        return n


# ---------------------------------------------------------------------------------------------------------------
class TestServerApi(ServerScreen):
    """api_server e jsonOk: a rota, o método, o corpo e os cabeçalhos de cada pedido, e como os erros do servidor chegam."""

    CALLS = [
        ("T.api.state()", "GET", "api/state", None),
        ("T.api.indices({ cdi: 14.15 })", "PUT", "api/indices", {"cdi": 14.15}),
        ("T.api.refreshIndices()", "POST", "api/indices/atualizar", None),
        ("T.api.backup()", "POST", "api/backup", None),
        ("T.api.versoes()", "GET", "api/versoes", None),
        ("T.api.restaurar('v-2026-11-01')", "POST", "api/versoes/restaurar", {"nome": "v-2026-11-01"}),
        ("T.api.foto('data:image/jpeg;base64,AAAA')", "POST", "api/fotos", {"jpg": "data:image/jpeg;base64,AAAA"}),
        ("T.api.iaStatus()", "GET", "api/ia/status", None),
        ("T.api.aiRead({ modo: 'auto', texto: 'gastei 45 no mercado' })", "POST", "api/ia/ler", {"modo": "auto", "texto": "gastei 45 no mercado"}),
        ("T.api.dicas()", "GET", "api/dicas", None),
        ("T.api.checkTips()", "POST", "api/dicas/conferir", None),
        ("T.api.bens()", "GET", "api/bens", None),
        ("T.api.assetsRefresh()", "POST", "api/bens/atualizar", None),
        ("T.api.aiUsage()", "GET", "api/ia/uso", None),
        ("T.api.spokenStatus()", "GET", "api/voz/status", None),
        ("T.api.backups()", "GET", "api/backups", None),
        ("T.api.restoreBackup('gerencia-2026-10-26-2105.zip')", "POST", "api/backups/restaurar", {"nome": "gerencia-2026-10-26-2105.zip"}),
        ("T.api.chat()", "GET", "api/chat", None),
        ("T.api.chatSend({ texto: 'oi', aba: 'inicio', fala: false })", "POST", "api/chat", {"texto": "oi", "aba": "inicio", "fala": False}),
        ("T.api.chatDoAction('m2', 'lancamentos', 'feito')", "POST", "api/chat/acao", {"id": "m2", "grupo": "lancamentos", "estado": "feito"}),
        ("T.api.chatClear()", "POST", "api/chat/limpar", None),
    ]

    def last(self):
        return self.js("window.__srv.pedidos[window.__srv.pedidos.length - 1]")

    def error_of(self, call):
        """A mensagem do erro que a chamada dá (ou None, se não deu erro)."""
        return self.js(f"{call}.then(() => null, e => e.message)")

    def test_com_servidor_o_app_usa_a_api_do_servidor(self):
        self.open_(base())
        self.assertTrue(self.js("T.api === T.apiServer && !T.DEMO"))

    def test_cada_metodo_vai_na_rota_certa_com_o_corpo_certo(self):
        self.open_(base())
        for call, method, route, body in self.CALLS:
            with self.subTest(call):
                self.clear_requests()
                self.js(call)
                self.assertEqual(self.js("window.__srv.pedidos.length"), 1, "um pedido só")
                p = self.last()
                self.assertEqual((p["metodo"], p["rota"], p["corpo"]), (method, route, body))
                if body is not None:
                    self.assertEqual(p["cabecalhos"], {"Content-Type": "application/json"})
                if method == "GET":
                    self.assertEqual(p["cache"], "no-store", "o que o servidor guarda nunca vem do cache")

    def test_cada_metodo_devolve_o_que_o_servidor_respondeu(self):
        self.open_(base())
        self.assertEqual(self.js("T.api.backup()"), {"arquivo": "gerencia-2026-11-02-1000.zip", "pasta": "share/gerencia"})
        self.assertEqual(self.js("T.api.iaStatus().then(s => s.entidades[0].nome)"), "IA da Casa")
        self.assertEqual(self.js("T.api.state().then(s => [s.usuario, s.rev])"), ["Ana", self.js("window.__srv.d.rev")])

    def test_salvar_manda_os_dados_e_devolve_o_novo_estado(self):
        self.open_(base())
        rev = self.js("T.S.d.rev")
        r = self.js("T.api.save({ rev: a, bancos: [{ id: 'b-azul', nome: 'Banco Azul', cor: '#56AEFF', contas: [] }] })", rev)
        p = self.last()
        self.assertEqual((p["metodo"], p["rota"], p["cabecalhos"]), ("PUT", "api/state", {"Content-Type": "application/json"}))
        self.assertEqual(p["corpo"], {"rev": rev, "bancos": [{"id": "b-azul", "nome": "Banco Azul", "cor": "#56AEFF", "contas": []}]})
        self.assertEqual((r["rev"], r["bancos"][0]["nome"]), (rev + 1, "Banco Azul"))

    def test_salvar_com_revisao_velha_da_conflito_com_os_dados_de_agora(self):
        self.open_(base(bancos=BANKS))
        rev = self.js("T.S.d.rev")
        e = self.js("T.api.save({ rev: a - 1, bancos: [] }).then(() => null, e => ({ m: e.message, c: e.conflito, rev: e.d.rev, b: e.d.bancos.map(b => b.nome) }))", rev)
        self.assertEqual(e, {"m": "conflito", "c": True, "rev": rev, "b": ["Banco Azul", "Banco Verde"]}, "o erro traz o que está salvo agora")
        self.assertEqual(self.js("window.__srv.d.bancos.length"), 2, "nada mudou no servidor")

    def test_erro_do_servidor_chega_com_a_mensagem_dele(self):
        self.open_(base())
        self.answer("GET api/state", 500, {"erro": "Disco cheio"})
        self.answer("PUT api/state", 500, {"erro": "Disco cheio"})
        self.answer("POST api/ia/ler", 429, {"erro": "A IA do Home Assistant passou da cota de hoje."})
        self.assertEqual(self.error_of("T.api.state()"), "Disco cheio")
        self.assertEqual(self.error_of("T.api.save({ rev: T.S.d.rev })"), "Disco cheio", "no salvar, um erro que não é conflito também")
        self.assertEqual(self.error_of("T.api.aiRead({ texto: 'x' })"), "A IA do Home Assistant passou da cota de hoje.")

    def test_erro_sem_mensagem_vira_erro_com_o_numero(self):
        self.open_(base())
        self.answer("GET api/dicas", 502)  # sem corpo
        self.answer("GET api/bens", 404, {})
        self.answer("GET api/backups", 500, {"detalhe": "sem a chave erro"})
        self.assertEqual(self.error_of("T.api.dicas()"), "Erro 502")
        self.assertEqual(self.error_of("T.api.bens()"), "Erro 404")
        self.assertEqual(self.error_of("T.api.backups()"), "Erro 500")

    def test_ler_com_ia_e_conversar_zeram_o_relogio_do_uso_mesmo_com_erro(self):
        self.open_(base())
        self.js("(T.S.usoEm = 12345, true)")
        self.js("T.api.aiRead({ texto: 'x' })")
        self.assertEqual(self.js("T.S.usoEm"), 0, "o uso da IA é buscado de novo na próxima vez")
        self.answer("POST api/chat", 500, {"erro": "A IA não respondeu."})
        self.js("(T.S.usoEm = 12345, true)")
        self.assertEqual(self.error_of("T.api.chatSend({ texto: 'oi' })"), "A IA não respondeu.")
        self.assertEqual(self.js("T.S.usoEm"), 0)

    def test_importar_manda_o_arquivo_com_o_nome_no_cabecalho(self):
        self.open_(base())
        self.js("T.api.importar(new File(['{\"bancos\": []}'], 'gerência de março.json', { type: 'application/json' }))")
        p = self.last()
        self.assertEqual((p["metodo"], p["rota"]), ("POST", "api/importar"))
        self.assertEqual(p["cabecalhos"], {"X-Nome-Arquivo": "ger%C3%AAncia%20de%20mar%C3%A7o.json"}, "o nome com acento vai codificado")
        self.assertEqual(p["corpo"], {"arquivo": "gerência de março.json", "tamanho": 14, "tipo": "application/json"}, "o arquivo vai inteiro")

    def test_importar_um_arquivo_grande_vai_em_partes(self):
        self.open_(base())
        sent = lambda: self.js("__srv.pedidos.filter(p => p.rota.startsWith('api/importar')).map(p => [p.rota.split('/').pop(), new URLSearchParams(p.busca).get('de'), p.corpo && p.corpo.tamanho])")  # noqa: E731
        self.js("(__srv.pedidos.length = 0, __srv.perder = 'POST api/importar/parte', window.__seen = [], T.api.importar(new File([new Uint8Array(10 * 1048576)], 'casa.zip'), (a, b) => __seen.push(a / b)))")
        big, part = 10 << 20, 4 << 20
        self.assertEqual(sent(), [["comecar", None, big], ["parte", "0", part], ["parte", "0", part], ["parte", str(part), part], ["parte", str(2 * part), big - 2 * part], ["fim", None, big]],
                         "a parte sem resposta vai de novo, e o fim diz o tamanho")
        self.assertEqual(self.js("[__seen[0], __seen.at(-1)]"), [0, 1], "a tela mostra quanto já foi")

    # as outras rotas (a conta de luz, as cotações, os benefícios, as milhas, a Memória da IA, as oportunidades, as
    # promoções, os avisos, as senhas dos PDFs e as faturas por e-mail): a chamada, o método, a rota e o corpo
    OTHER_ONES = [
        ("T.api.novidades()", "GET", "api/novidades", None),
        ("T.api.previsao()", "GET", "api/previsao", None),
        ("T.api.cambio()", "GET", "api/cambio", None),
        ("T.api.changeEnergy({ ligado: true, extra: 20 })", "POST", "api/energia", {"ligado": True, "extra": 20}),
        ("T.api.changeQuotes({ token: 'chave-de-teste-123' })", "POST", "api/cotacoes", {"token": "chave-de-teste-123"}),
        ("T.api.benefitsExplain({ nome: 'Sala VIP' })", "POST", "api/beneficios/explicar", {"nome": "Sala VIP"}),
        ("T.api.benefitsBatchStart({ grupo: 'cartoes' })", "POST", "api/beneficios/lote", {"grupo": "cartoes"}),
        ("T.api.benefitsBatchStop()", "POST", "api/beneficios/lote/parar", None),
        ("T.api.benefitsRemoveFind('conta:k-ana')", "POST", "api/beneficios/achados/tirar", {"origem": "conta:k-ana"}),
        ("T.api.benefitsRead({ texto: '2 acessos por ano', origem: 'conta:k-ana' })", "POST", "api/beneficios/ler",
         {"texto": "2 acessos por ano", "origem": "conta:k-ana"}),
        ("T.api.readMiles({ texto: 'Saldo: 12.000 milhas' })", "POST", "api/milhas/ler", {"texto": "Saldo: 12.000 milhas"}),
        ("T.api.memoryChange({ acao: 'nova', texto: 'O mercado é sempre Alimentação' })", "POST", "api/memoria-ia",
         {"acao": "nova", "texto": "O mercado é sempre Alimentação"}),
        ("T.api.oportCheck()", "POST", "api/oportunidades/conferir", {"forcar": True}),
        ("T.api.oportCheck(false)", "POST", "api/oportunidades/conferir", {"forcar": False}),
        ("T.api.oportTest()", "POST", "api/oportunidades/testar", None),
        ("T.api.promocoes()", "GET", "api/promocoes", None),
        ("T.api.promosCheck()", "POST", "api/promocoes/conferir", None),
        ("T.api.avisoPessoas()", "GET", "api/avisos/pessoas", None),
        ("T.api.testNotice()", "POST", "api/avisos/testar", {}),
        ("T.api.testNotice('oportunidades')", "POST", "api/avisos/testar", {"tipo": "oportunidades"}),
        ("T.api.passwordNew('Cartão Azul', '1234')", "POST", "api/senhas", {"nome": "Cartão Azul", "senha": "1234"}),
        ("T.api.passwordDelete('s-1')", "POST", "api/senhas/apagar", {"id": "s-1"}),
        ("T.api.emails()", "GET", "api/emails", None),
        ("T.api.emailPdf('e 1')", "GET", "api/emails/pdf", None),
        ("T.api.emailAction('ignorar', 'e-1')", "POST", "api/emails/ignorar", {"id": "e-1"}),
        ("T.api.emailRest('e-1', { lancamentos: [0], investimentos: [] })", "POST", "api/emails/resto",
         {"id": "e-1", "lancamentos": [0], "investimentos": []}),
        ("T.api.emailSearch()", "POST", "api/emails/procurar", {}),
    ]

    def test_as_outras_rotas_vao_certas_e_devolvem_o_que_o_servidor_respondeu(self):
        self.open_(base())
        for call, method, route, body in self.OTHER_ONES:
            with self.subTest(call):
                self.clear_requests()
                self.answer(f"{method} {route}", 200, {"ok": route})
                self.assertEqual(self.js(call), {"ok": route}, "a tela recebe o que o servidor mandou")
                self.assertEqual(self.js("window.__srv.pedidos.length"), 1, "um pedido só")
                p = self.last()
                self.assertEqual((p["metodo"], p["rota"], p["corpo"]), (method, route, body))
                if body is not None:
                    self.assertEqual(p["cabecalhos"], {"Content-Type": "application/json"})
                if method == "GET":
                    self.assertEqual(p["cache"], "no-store", "o que o servidor guarda nunca vem do cache")

    def test_o_endereco_leva_o_que_vai_na_rota(self):
        """O forcar das faturas por e-mail e o id do PDF vão no endereço (o id codificado)."""
        self.open_(base())
        urls = self.js("""(async () => {
          const vistos = [], f = window.fetch;
          window.fetch = (u, op) => { vistos.push(String(u)); return f(u, op); };
          try { await T.api.emails(true).catch(() => 0); await T.api.emails().catch(() => 0); await T.api.emailPdf('fatura de março').catch(() => 0); }
          finally { window.fetch = f; }
          return vistos;
        })()""")
        self.assertEqual(urls, ["api/emails?forcar=1", "api/emails", "api/emails/pdf?id=fatura%20de%20mar%C3%A7o"])

    def test_beneficios_e_milhas_zeram_o_relogio_do_uso_mesmo_com_erro(self):
        self.open_(base())
        for call, key in (("T.api.benefitsRead({ texto: 'x' })", "POST api/beneficios/ler"),
                               ("T.api.benefitsExplain({ nome: 'x' })", "POST api/beneficios/explicar"),
                               ("T.api.readMiles({ texto: 'x' })", "POST api/milhas/ler")):
            with self.subTest(call):
                self.answer(key, 500, {"erro": "A IA não respondeu."})
                self.js("(T.S.usoEm = 12345, true)")
                self.assertEqual(self.error_of(call), "A IA não respondeu.")
                self.assertEqual(self.js("T.S.usoEm"), 0, "o uso da IA é buscado de novo na próxima vez")

    def test_fala_manda_o_audio_cru(self):
        self.open_(base())
        r = self.js("T.api.spokenText(new Int16Array(16000))")
        p = self.last()
        self.assertEqual((p["metodo"], p["rota"], p["cabecalhos"]), ("POST", "api/voz", {"Content-Type": "application/octet-stream"}))
        self.assertEqual(p["corpo"], {"bytes": 32000, "amostras": 16000}, "1 s em 16 kHz, 16 bits")
        self.assertEqual(r, {"texto": "gastei 45 no mercado", "nome": "Fala da Casa"})


# ---------------------------------------------------------------------------------------------------------------
class TestOpenWithServer(ServerScreen):
    """Abrir o app quando o servidor não entrega os dados (iniciar)."""

    def error_page(self, status, body):
        """Uma página nova em que o primeiro GET api/state dá erro (o recarregar, não: window.name continua de uma carga para a outra)."""
        errors = []
        failure = json.dumps({"GET api/state": {"status": status, "corpo": body}})
        pg = self.add_new_page(errors, f"if (window.name !== 'falhou') {{ window.name = 'falhou'; window.__srvInicio = {failure}; }}")
        self.addCleanup(pg.close)
        pg.wait_for_function("document.querySelector('#app .empty-text')")
        return pg, errors

    def test_sem_os_dados_explica_e_tentar_de_novo_recarrega(self):
        pg, errors = self.error_page(500, {"erro": "Disco cheio"})
        self.assertEqual(pg.inner_text("#app .empty-text").split("\n")[:2], ["Não consegui abrir os dados.", "Disco cheio"])
        self.assertEqual(pg.inner_text("#app .empty-text button"), "Tentar de novo")
        self.assertFalse(pg.evaluate("!!window.GERENCIA_TESTE.S.d"), "sem dados, nada mais é desenhado")
        with pg.expect_navigation():
            pg.click("#app .empty-text button")
        pg.wait_for_function(READY)
        self.assertEqual(pg.evaluate("window.GERENCIA_TESTE.S.usuario"), "Ana", "na segunda vez abriu")
        self.assertEqual(pg.locator("#app .empty-text").count(), 0)
        self.assertEqual(errors, [])

    def test_erro_sem_mensagem_mostra_o_numero(self):
        pg, errors = self.error_page(502, None)
        self.assertEqual(pg.inner_text("#app .empty-text").split("\n")[:2], ["Não consegui abrir os dados.", "Erro 502"])
        self.assertEqual(errors, [])


# ---------------------------------------------------------------------------------------------------------------
class TestScreenWithServer(ServerScreen):
    """O que só aparece com o servidor: a situação da IA, exportar e backups, importar, outro app mudando os dados."""

    def test_ia_aparece_verificando_e_depois_pronta(self):
        self.hold("GET api/ia/status")
        self.hold("GET api/voz/status")
        self.open_(base(), ui={"tab": "mais", "maisTela": "bancos"})
        self.js("(T.S.voz = null, true)")  # como na primeira vez, antes de o assistente de voz responder
        self.go_to_more("config", "integracoes")
        st = self.texts("#ia .status, #falar .status")
        self.assertEqual(st, ["Verificando a IA do Home Assistant…", "Verificando…"])
        self.assertEqual(self.js("[...document.querySelectorAll('#ia .status, #falar .status')].map(e => e.className)"), ["status manual", "status manual"])
        # O Falar num cartão só dele, depois do IA, com os mesmos textos dos outros apps da família
        self.assertEqual(self.js("[...document.querySelectorAll('#ia, #falar, #uso-ia')].map(e => e.id)"), ["ia", "falar", "uso-ia"])
        self.assertEqual(self.text("#falar h2"), "Falar")
        self.assertEqual(self.text("#falar .panel-intro"), "Quem transforma a sua fala em texto, na Conversa.")
        self.click('#ia [data-a="ia-verificar"]')  # Verificar de novo, ainda esperando
        self.assertEqual(self.requests("api/voz/status"), [["GET", "api/voz/status"]], "Verificar de novo pergunta também pela fala")
        self.assertEqual(self.drop("GET api/voz/status"), 1)
        self.assertEqual(self.drop("GET api/ia/status"), 1, "o Verificar de novo espera a resposta do pedido que já foi")
        self.assertEqual(self.wait_for_notice("IA"), "IA pronta")
        st = [_cleaned(t) for t in self.texts("#ia .status, #falar .status")]
        self.assertEqual(st[0], "Pronta. Usando a IA padrão do Home Assistant.")
        self.assertEqual(st[1], "Pronto para ouvir · Transcreve com Fala da Casa.", "1.82.0: como nos outros apps")
        self.assertEqual(self.account("#falar .instructions-box"), 0, "pronto: sem o Como configurar")
        self.assertEqual(self.js("[...document.querySelectorAll('#ai-incoming option')].map(o => o.textContent)"), ["Padrão do Home Assistant", "IA da Casa"])

    def test_mais_pede_a_situacao_da_ia_uma_vez_so(self):
        """Enquanto o Home Assistant não responde, redesenhar Mais não pede de novo (até a 1.24.3 pedia a cada vez)."""
        self.hold("GET api/ia/status")
        self.open_(base(), ui={"tab": "mais", "maisTela": "bancos"})
        self.js("(T.S.ia = null, T.S.iaPedido = false, true)")
        self.clear_requests()
        for _ in range(3):
            self.js("(T.render(), true)")
        self.assertEqual(self.requests("api/ia/status"), [["GET", "api/ia/status"]])
        self.drop("GET api/ia/status")
        self.assertIsNotNone(self.js("T.S.ia"), "a resposta chega e fica guardada")

    def test_ia_escolhida_aparece_pelo_nome(self):
        self.open_(base(ajustes={"corrigir": True, "ia_entidade": "ai_task.ia_da_casa"}), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.answer("GET api/ia/status", 200, {"pronta": True, "entidades": [{"id": "ai_task.ia_da_casa", "nome": "IA da Casa", "imagens": False}],
                                                  "selecionada": "ai_task.ia_da_casa"})
        self.click('#ia [data-a="ia-verificar"]')
        self.wait_for_notice("IA pronta")
        self.assertEqual(self.cleaned("#ia .status"), "Pronta. Usando IA da Casa.")
        self.assertEqual(self.js("document.querySelector('#ai-incoming').selectedOptions[0].textContent"), "IA da Casa", "1.76.0: para conversar, a de texto serve")

    def test_1_197_0_falar_pelo_gemini(self):
        """O Gemini do CorrerIA na fala para texto: escolhido, a tela diz para onde o áudio vai; o que saiu do CorrerIA, não."""
        gemini = {"id": "correria.gemini", "nome": "Gemini (pelo CorrerIA)", "aviso": "O áudio vai para o Google, na frase da tabela."}
        options = [{"id": "stt.casa", "nome": "Fala da Casa"}, gemini]
        self.open_(base(ajustes={"corrigir": True, "voz_motor": "correria.gemini"}), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.answer("GET api/voz/status", 200, {"pronta": True, "nome": gemini["nome"], "selecionada": gemini["id"], "escolha_sumiu": False, "opcoes": options})
        self.click('#falar [data-a="voz-verificar"]')
        self.wait_for_notice("fala")
        self.assertEqual(self.js("[...document.querySelectorAll('#speech-engine option')].map(o => o.textContent)"), ["Automático", "Fala da Casa", "Gemini (pelo CorrerIA)"])
        self.assertEqual(self.cleaned("#falar .status"), "Pronto para ouvir · Transcreve com Gemini (pelo CorrerIA).")
        self.assertEqual(self.cleaned("#falar .form-field .help-text"), "O áudio vai para o Google, na frase da tabela.")
        chatgpt = {"id": "correria.chatgpt", "nome": "ChatGPT (pelo CorrerIA)", "aviso": "O áudio vai para a OpenAI."}
        self.js("(T.S.d.ajustes.voz_motor = 'correria.chatgpt', true)")
        self.answer("GET api/voz/status", 200, {"pronta": True, "nome": chatgpt["nome"], "selecionada": chatgpt["id"], "escolha_sumiu": False, "opcoes": [*options, chatgpt]})
        self.click('#falar [data-a="voz-verificar"]')
        self.pg.wait_for_function("() => document.querySelector('#falar .form-field .help-text')?.textContent === 'O áudio vai para a OpenAI.'")
        self.assertEqual(self.cleaned("#falar .status"), "Pronto para ouvir · Transcreve com ChatGPT (pelo CorrerIA).")
        self.js("(T.S.d.ajustes.voz_motor = 'correria.gemini', true)")
        self.answer("GET api/voz/status", 200, {"pronta": True, "nome": "Fala da Casa", "selecionada": "", "escolha_sumiu": True, "opcoes": options[:1]})
        self.click('#falar [data-a="voz-verificar"]')
        self.pg.wait_for_function("() => !document.querySelector('#falar .form-field .help-text')")
        self.assertIn("O escolhido não foi encontrado: usando o automático.", self.cleaned("#falar .status"))

    def test_ia_nao_pronta_mostra_o_motivo(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.answer("GET api/ia/status", 200, {"pronta": False, "motivo": "Nenhuma IA configurada no Home Assistant.", "entidades": []})
        self.answer("GET api/voz/status", 200, {"pronta": False, "motivo": "nenhum assistente com fala para texto."})
        self.click('#ia [data-a="ia-verificar"]')
        self.assertEqual(self.wait_for_notice("Nenhuma"), "Nenhuma IA configurada no Home Assistant.")
        self.assertEqual(self.js("[...document.querySelectorAll('#ia .status, #falar .status')].map(e => [e.className, e.textContent])"),
                         [["status error", "Nenhuma IA configurada no Home Assistant."], ["status error", "Sem fala para texto · nenhum assistente com fala para texto."]])
        self.assertEqual(self.account("#ia .instructions-box"), 0, "sem o sem_ia do servidor, nenhum Como configurar")
        # Sem nenhuma IA no Home Assistant, o Como configurar dos outros apps
        self.answer("GET api/ia/status", 200, {"pronta": False, "motivo": "Nenhuma IA configurada no Home Assistant.", "entidades": [], "sem_ia": True})
        self.click('#ia [data-a="ia-verificar"]')
        self.wait_for_notice("Nenhuma")
        self.assertEqual(self.text("#ia .instructions-box b"), "Como configurar")
        self.assertEqual(self.js("[...document.querySelectorAll('#ia .instructions li')].map(e => e.textContent)"),
                         ["No Home Assistant, abra Configurações › Dispositivos e serviços › Adicionar integração.",
                          "Escolha a IA: Anthropic para o Claude, OpenAI, Google Gemini ou Ollama, que roda em casa e é de graça. Cole a chave quando o Home Assistant pedir.",
                          "Na integração, adicione uma tarefa de IA. Para ler fotos, escolha um modelo que entenda imagens.",
                          "Volte aqui, toque em Verificar de novo e escolha essa IA na lista."])
        self.assertEqual(self.account('#app .header-top [data-a="falar"]'), 0, "sem a IA pronta, o microfone do alto some")
        # sem fala para texto: o Como configurar dos outros apps, e o Verificar de novo do próprio cartão
        self.assertEqual(self.text("#falar .instructions-box b"), "Como configurar")
        self.assertEqual(self.js("[...document.querySelectorAll('#falar .instructions li')].map(e => e.textContent)"),
                         ["Com o Home Assistant Cloud, a fala para texto já vem pronta.",
                          "Sem ele, instale o app Whisper e aceite a integração que o Home Assistant oferecer. Ele é de graça e roda em casa.",
                          "Volte aqui, toque em Verificar de novo e escolha o motor na lista."])
        # O Home Assistant Cloud abre o site num toque
        self.assertEqual(self.js("[...document.querySelectorAll('#falar .instructions a')].map(a => [a.textContent, a.getAttribute('href'), a.target, a.rel])"),
                         [["Home Assistant Cloud", "https://www.nabucasa.com/", "_blank", "noopener noreferrer"]])
        self.answer("GET api/voz/status", 200, {"pronta": True, "nome": "Fala da Casa", "opcoes": [{"id": "stt.casa", "nome": "Fala da Casa"}]})
        self.click('#falar [data-a="voz-verificar"]')
        self.assertEqual(self.wait_for_notice("fala"), "Passar a fala para texto: atualizado")
        self.assertEqual(self.js("[...document.querySelectorAll('#speech-engine option')].map(o => o.textContent)"), ["Automático: Fala da Casa", "Fala da Casa"])
        self.answer("GET api/voz/status", 500, {"erro": "fora do ar"})
        self.click('#falar [data-a="voz-verificar"]')
        self.pg.wait_for_selector("#falar .status.error")
        self.assertEqual(self.account("#falar .instructions-box"), 0, "sem a resposta, o Como configurar não ajuda")
        self.assertEqual(self.js("window.__srv.pedidos.filter(p => p.rota === 'api/voz/status').pop().busca"), "novo=1",
                         "o Verificar de novo do Falar lê os motores de novo, sem esperar o minuto")
        # O Home Assistant reiniciando não é um Home Assistant sem fala para texto
        self.answer("GET api/voz/status", 200, {"pronta": False, "fora": True, "opcoes": [],
                                                   "motivo": "O Home Assistant não respondeu. Espere um pouco e tente de novo."})
        self.click('#falar [data-a="voz-verificar"]')
        self.assertEqual(self.wait_for_notice("O Home Assistant"), "O Home Assistant não respondeu. Espere um pouco e tente de novo.")
        self.assertEqual(self.cleaned("#falar .status"), "Sem fala para texto · O Home Assistant não respondeu. Espere um pouco e tente de novo.")
        self.assertEqual(self.account("#falar .instructions-box"), 0)

    # (era bug: a fala para texto pronta e a IA não, a linha dizia "Falar: pronto… O microfone fica no alto de cada tela", sem microfone)
    def test_falar_nao_diz_pronto_sem_a_ia_pronta(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.answer("GET api/ia/status", 200, {"pronta": False, "motivo": "Nenhuma IA configurada no Home Assistant.", "entidades": []})
        self.click('#ia [data-a="ia-verificar"]')
        self.wait_for_notice("Nenhuma")
        self.assertEqual(self.js("T.S.voz.pronta"), True, "a fala para texto está pronta")
        self.assertEqual(self.js("[...document.querySelectorAll('#ia .status, #falar .status')].map(e => [e.className, e.textContent])"),
                         [["status error", "Nenhuma IA configurada no Home Assistant."], ["status manual", "Sem fala para texto · Só com a IA pronta."]])
        self.assertEqual(self.account('#app [data-a="falar"]'), 0, "e o microfone não aparece")

    def test_verificar_de_novo_com_o_servidor_fora_avisa(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.answer("GET api/ia/status", 502)
        self.click('#ia [data-a="ia-verificar"]')
        self.assertEqual(self.wait_for_notice("Erro"), "Erro 502")

    def test_exportar_baixa_do_servidor_e_backups_carregam(self):
        self.hold("GET api/backups")
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        links = self.js("[...document.querySelectorAll('#exportar a.btn')].map(a => [a.getAttribute('href'), a.hasAttribute('download'), a.textContent.trim()])")
        self.assertEqual(links, [["api/export/lancamentos", True, "Baixar CSV"], ["api/export/csv", True, "Baixar CSV"],
                                 ["api/export/json", True, "Baixar JSON"], ["api/export/zip", True, "Baixar ZIP"], ["api/export/banco", True, "Baixar banco de dados"]])
        self.click('#backup [data-a="ver-backups"]')
        self.assertIn("Carregando…", self.sheet_text())
        self.answer("GET api/backups", 200, {"disponivel": True, "backups": [{"nome": "gerencia-2026-11-01-2105.zip", "tamanho": 182000, "quando": "2026-11-01T21:05:00-03:00"},
                                                {"nome": "gerencia-2026-10-25-2105.zip", "tamanho": 2621440, "quando": "2026-10-25T21:05:00-03:00"}]})
        self.drop("GET api/backups")
        self.pg.wait_for_selector("#sheets .bk-row")
        self.assertEqual([_cleaned(t) for t in self.texts("#sheets .bk-row > div")],
                         ["01/11/2026 às 21:05 178 KB · gerencia-2026-11-01-2105.zip", "25/10/2026 às 21:05 2,5 MB · gerencia-2026-10-25-2105.zip"])

    def test_ver_backups_mostra_todos(self):
        """Quem escolheu guardar mais de 10 só via os 10 mais novos."""
        kept = [{"nome": f"gerencia-2026-10-{n:02d}-2105.zip", "tamanho": 182000, "quando": f"2026-10-{n:02d}T21:05:00-03:00"} for n in range(12, 0, -1)]
        self.hold("GET api/backups")
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.click('#backup [data-a="ver-backups"]')
        self.answer("GET api/backups", 200, {"disponivel": True, "backups": kept})
        self.drop("GET api/backups")
        self.pg.wait_for_selector("#sheets .bk-row")
        self.assertEqual(self.js("[...document.querySelectorAll('#sheets .bk-row [data-v]')].map(b => b.dataset.v)"), [b["nome"] for b in kept])

    def test_restaurar_backup_troca_os_dados(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.js("(T.S.backups = { disponivel: true, backups: [{ nome: 'gerencia-2026-11-01-2105.zip', tamanho: 182000, quando: '2026-11-01T21:05:00-03:00' }] }, T.render(), true)")
        restored = dict(base(), rev=40, bancos=[BANKS[1]], usuario="Ana")
        self.answer("POST api/backups/restaurar", 200, restored)
        self.click('#backup [data-a="ver-backups"]')
        self.click('#sheets [data-a="bk-restaurar"]')
        self.assertEqual(self.sheet(), "Restaurar backup?")
        self.assertIn("gerencia-2026-11-01-2105.zip", self.sheet_text())
        self.click('#sheets [data-a="confirmar"]')
        self.assertEqual(self.wait_for_notice("restaurado"), "Backup restaurado")
        self.assertEqual(self.js("window.__srv.pedidos.filter(p => p.rota === 'api/backups/restaurar').map(p => p.corpo)"), [{"nome": "gerencia-2026-11-01-2105.zip"}])
        self.assertEqual(([b["nome"] for b in self.data()["bancos"]], self.data()["rev"]), (["Banco Verde"], 40))

    def test_restaurar_backup_com_erro_avisa_e_nao_muda_nada(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.js("(T.S.backups = { disponivel: true, backups: [{ nome: 'gerencia-2026-11-01-2105.zip', tamanho: 182000, quando: '2026-11-01T21:05:00-03:00' }] }, T.render(), true)")
        self.answer("POST api/backups/restaurar", 400, {"erro": "Esse backup está corrompido."})
        self.click('#backup [data-a="ver-backups"]')
        self.click('#sheets [data-a="bk-restaurar"]')
        self.click('#sheets [data-a="confirmar"]')
        self.assertEqual(self.wait_for_notice("restaurar"), "Não consegui restaurar. Esse backup está corrompido.")
        self.assertEqual(len(self.data()["bancos"]), 2)

    def test_importar_troca_os_dados_e_volta_para_o_inicio(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.answer("POST api/importar", 200, dict(base(), rev=7, bancos=BANKS, usuario="Ana"))
        self.gallery('#importar [data-a="importar"]').set_files({"name": "gerência 2026.zip", "mimeType": "application/zip", "buffer": b"PK\x03\x04 inventado"})
        self.wait()
        self.assertEqual(self.sheet(), "Importar arquivo?")
        self.assertIn("gerência 2026.zip", self.sheet_text())
        self.assertEqual(self.requests("api/importar"), [], "só importa depois de confirmar")
        self.click('#sheets [data-a="confirmar"]')
        self.assertEqual(self.wait_for_notice("importados"), "Dados importados")
        p = self.js("window.__srv.pedidos.find(p => p.rota === 'api/importar')")
        self.assertEqual((p["cabecalhos"], p["corpo"]["tamanho"]), ({"X-Nome-Arquivo": "ger%C3%AAncia%202026.zip"}, 14))
        self.assertEqual((self.js("T.S.ui.tab"), [b["nome"] for b in self.data()["bancos"]]), ("inicio", ["Banco Azul", "Banco Verde"]))
        self.assertEqual(self.js("document.getElementById('file').value"), "", "o mesmo arquivo pode ser escolhido de novo")

    def test_importar_com_erro_avisa(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.answer("POST api/importar", 400, {"erro": "Esse arquivo não é um backup do GerencIA."})
        self.gallery('#importar [data-a="importar"]').set_files({"name": "fotos.zip", "mimeType": "application/zip", "buffer": b"PK"})
        self.wait()
        self.click('#sheets [data-a="confirmar"]')
        self.assertEqual(self.wait_for_notice("importar"), "Não consegui importar. Esse arquivo não é um backup do GerencIA.")
        self.assertEqual((self.js("T.S.ui.tab"), len(self.data()["bancos"])), ("mais", 2))

    def test_desistir_de_escolher_o_arquivo_nao_abre_nada(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.js("(document.getElementById('file').dispatchEvent(new Event('change')), true)")
        self.wait()
        self.assertIsNone(self.sheet())

    def other_app_paid_power(self):
        """O CronologIA dá baixa na luz (Paguei): o servidor muda e a revisão sobe."""
        self.js("""(() => { const s = window.__srv; s.d.lancamentos = s.d.lancamentos.map(l => l.id === 'l-luz' ? Object.assign({}, l, { pago: true }) : l);
            s.d.rev++; s.ultimo = { app: 'CronologIA', em: '2026-11-02T09:15:00-03:00' }; return true; })()""")

    def test_conta_paga_em_outro_app_aparece_sozinha(self):
        light_power = {"id": "l-luz", "tipo": "despesa", "descricao": "Luz", "valor": 180, "data": "2026-11-01", "pago": False, "categoria": "c-contas"}
        self.open_(base(lancamentos=[light_power]), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.assertEqual(self.cleaned("#outros-apps .status"), "Nenhum módulo conectou.")
        self.other_app_paid_power()
        self.js("(window.__srv.aCada20s(), true)")
        self.pg.wait_for_function("window.GERENCIA_TESTE.S.d.lancamentos[0].pago === true")
        self.wait()
        self.assertEqual(self.requests(), [["GET", "api/rev"], ["GET", "api/state"]])
        self.assertEqual(self.cleaned("#outros-apps .status"), "CronologIA usou hoje às 09:15.")
        self.assertEqual(self.js("T.S.d.rev"), self.js("window.__srv.d.rev"))

    def test_sem_mudanca_so_confere_a_revisao(self):
        self.open_(base())
        self.js("(window.__srv.aCada20s(), true)")
        self.wait()
        self.assertEqual(self.requests(), [["GET", "api/rev"]], "a mesma revisão: não busca os dados de novo")

    def test_com_janela_aberta_ou_tela_escondida_nao_confere(self):
        self.open_(base())
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.sheet(), "Adicionar")
        self.js("(window.__srv.aCada20s(), true)")
        self.wait()
        self.assertEqual(self.requests(), [], "não troca os dados com uma janela aberta")
        self.go_back()
        self.js("(Object.defineProperty(document, 'hidden', { value: true, configurable: true }), window.__srv.aCada20s(), true)")
        self.addCleanup(lambda: self.js("(delete document.hidden, true)"))
        self.wait()
        self.assertEqual(self.requests(), [], "nem com o app escondido (outra aba, tela apagada)")

    def test_voltar_para_o_app_busca_os_dados_de_novo(self):
        light_power = {"id": "l-luz", "tipo": "despesa", "descricao": "Luz", "valor": 180, "data": "2026-11-01", "pago": False, "categoria": "c-contas"}
        self.open_(base(lancamentos=[light_power]))
        self.other_app_paid_power()
        self.js("(document.dispatchEvent(new Event('visibilitychange')), true)")
        self.pg.wait_for_function("window.GERENCIA_TESTE.S.d.lancamentos[0].pago === true")
        self.wait()
        # Com a revisão nova, o Fim do mês do Agora pede a previsão de novo; E os bens do InventarIA
        self.assertEqual(self.requests(), [["GET", "api/state"], ["GET", "api/previsao"], ["GET", "api/bens"]])

    def test_voltar_para_o_app_busca_os_bens_de_agora(self):
        """O InventarIA que estava fechado voltou: os bens entram no Patrimônio sem recarregar a página."""
        self.open_(base(bancos=BANKS, investimentos=[CDB]), assets={"ok": False, "motivo": "O InventarIA não respondeu."})
        self.assertEqual(self.account('.hl-row[data-a="bens"]'), 0)
        self.answer("GET api/bens", 200, NEW_ASSETS)
        self.js("(document.dispatchEvent(new Event('visibilitychange')), true)")
        self.pg.wait_for_selector('.hl-row[data-a="bens"]')
        self.assertIn("13 itens no InventarIA", self.text('.hl-row[data-a="bens"]'))

    def test_sem_os_bens_a_tela_diz_e_se_corrige_sozinha(self):
        """O InventarIA fechado e nenhuma leitura guardada: o Patrimônio vinha sem os bens, sem dizer, e ficava assim depois de ele voltar. Agora a
        frase é a das ferramentas, e a tela à vista pergunta a cada minuto até ele responder."""
        self.js("(window.__st0 = window.setTimeout, window.__min = [], window.setTimeout = (f, ms, ...r) => ms === 60000 ? (window.__min.push(f), 0) : window.__st0.call(window, f, ms, ...r), true)")
        self.addCleanup(lambda: self.js("(window.setTimeout = window.__st0, delete document.hidden, T.S.bens = null, T.assetsAgain(), true)"))
        minute = lambda: (self.js("(f => f ? (f(), true) : false)(window.__min.splice(0).pop())"), self.wait())[0]  # noqa: E731
        outside = {"ok": False, "motivo": "O InventarIA não respondeu.", "fora": True}
        sentence = bens_py.notice_sentence(outside)
        self.answer("GET api/bens", 200, outside)
        self.open_(base(bancos=BANKS, investimentos=[CDB]))
        self.js("(T.loadAssets(), true)")
        self.pg.wait_for_selector(".scoreboard .status")
        self.assertEqual((self.texts("#app .status"), sentence), ([sentence], "Sem os bens da casa: o InventarIA não respondeu."))
        self.assertEqual(_cleaned(self.pg.get_attribute(".scoreboard-num", "aria-label")), "Patrimônio de R$ 10.661")
        self.go_to_more("graficos")
        self.assertEqual(self.texts("#g-resumo .status"), [sentence])
        self.js("(T.S.ui.maisTela = '', T.S.ui.tab = 'investimentos', T.render(), true)")
        self.assertEqual(self.texts("#inv-carteira .status"), [sentence])
        self.js("(T.S.ui.filtro = 'terc', T.render(), true)")
        self.assertEqual(self.account("#app .status"), 0, "o de terceiros não leva os bens")
        self.js("(T.S.ui.filtro = 'todos', T.S.ui.tab = 'inicio', T.render(), true)")
        self.clear_requests()
        self.assertTrue(minute())
        self.assertEqual((self.requests("api/bens"), self.texts("#app .status")), ([["GET", "api/bens"]], [sentence]), "ele segue fechado: pergunta e espera outro minuto")
        # escondida, ou com uma janela aberta: nenhum pedido, e a espera continua
        self.js("(Object.defineProperty(document, 'hidden', { value: true, configurable: true }), true)")
        self.assertEqual((minute(), minute()), (True, True))
        self.js("(delete document.hidden, true)")
        self.click('#nav [data-a="novo"]')
        self.assertTrue(minute())
        self.assertEqual(len(self.requests("api/bens")), 1)
        # a janela aberta enquanto a resposta vinha: a tela atrás dela não fica com o aviso para sempre
        self.answer("GET api/bens", 200, NEW_ASSETS)
        self.js("(T.loadAssets(), true)")
        self.wait()
        self.go_back()
        self.assertEqual(self.texts("#app .status"), [sentence])
        self.assertTrue(minute())
        self.pg.wait_for_selector('.hl-row[data-a="bens"]')
        self.assertEqual((self.account("#app .status"), _cleaned(self.pg.get_attribute(".scoreboard-num", "aria-label"))), (0, "Patrimônio de R$ 42.161"), "com os 31.500")
        self.assertFalse(minute(), "respondeu: não pergunta mais")

    def test_sem_os_bens_nada_a_dizer(self):
        """O InventarIA que não está instalado, e o Somar os bens desligado."""
        for response, settings in (({"ok": False, "motivo": "O InventarIA não foi encontrado."}, {}), ({"ok": False, "motivo": "x", "fora": True}, {"bens": False})):
            self.open_(base(bancos=BANKS, investimentos=[CDB], ajustes=settings), assets=response)
            self.assertEqual((self.account("#app .status"), self.js("(T.assetsAgain(), T.S.bens.fora === true)")), (0, "fora" in response))
        self.js("(T.S.bens = null, T.assetsAgain(), true)")

    def test_a_janela_aberta_antes_de_os_dados_chegarem_nao_apaga_o_do_outro(self):
        """Voltou ao app e abriu a conta antes de os dados de agora chegarem: o Salvar punha a conta como estava ao abrir, por cima do que o outro aparelho
        tinha mudado nela, sem dizer. O mesmo quando era a tela que percebia a mudança sozinha."""
        light_power = {"id": "l-luz", "tipo": "despesa", "descricao": "Luz", "valor": 180, "data": "2026-11-01", "pago": False, "categoria": "c-contas"}
        for asks in ("document.dispatchEvent(new Event('visibilitychange'))", "window.__srv.aCada20s()"):
            with self.subTest(asks):
                self.open_(base(lancamentos=[light_power]))
                self.js("(window.__srv.d.lancamentos[0].pago = true, window.__srv.d.rev++, true)")
                self.hold("GET api/state")
                self.js(f"({asks}, true)")
                self.pg.wait_for_function("() => window.__srv.presos.length === 1")
                self.js("(T.openEntry('l-luz'), true)")
                self.wait()
                self.drop("GET api/state")
                self.fill_in("#lf-desc", "Luz de casa")
                self.click('.page-sheet [data-a="lf-salvar"]:not([data-mais])')
                self.assertIsNone(self.sheet())
                self.assertEqual(self.js("window.__srv.d.lancamentos.map(l => [l.descricao, l.pago])"), [["Luz de casa", True]])

    def test_voltar_para_o_app_com_janela_aberta_nao_troca_os_dados(self):
        self.open_(base())
        self.click('#nav [data-a="novo"]')
        self.js("(document.dispatchEvent(new Event('visibilitychange')), true)")
        self.wait()
        self.assertEqual(self.requests(), [])

    def test_indices_de_partida_e_digitados_a_mao(self):
        d = base()
        del d["indices"]  # sem mexer nos índices do servidor
        self.js("(Object.assign(window.__srv.d.indices, { fonte: 'padrao', atualizado_em: null, erro: null }), true)")
        self.open_(d, ui={"tab": "mais", "maisTela": "invest"})
        self.assertEqual(self.cleaned("#indices .status"), f"Valores de {starting_month()}. Toque em Atualizar agora.")
        self.click('#indices [data-a="indice"][data-v="cdi"]')
        self.fill_in("#i-v", "14,4")
        self.click('#sheets [data-a="i-salvar"]')
        self.assertEqual(self.wait_for_notice("Índice"), "Índice atualizado")
        self.assertEqual(self.js("window.__srv.pedidos.filter(p => p.rota === 'api/indices').map(p => p.corpo)"), [{"cdi": 14.4}])
        self.assertEqual(self.cleaned("#indices .status"), "Valores digitados à mão.")
        self.assertEqual(self.cleaned('#indices [data-v="cdi"] .vl'), "14,4%")

    # (era bug: com Atualizar sozinho desligado, o alto dizia "Esperando os índices do Banco Central", que não vinham)
    def test_sem_atualizar_sozinho_o_alto_nao_espera_o_banco_central(self):
        d = base()
        del d["indices"]  # sem mexer nos índices do servidor
        self.js("(Object.assign(window.__srv.d.indices, { auto: true, fonte: 'padrao', atualizado_em: null, erro: null }), true)")
        self.addCleanup(lambda: self.js("(window.__srv.d.indices.auto = true)"))
        self.open_(d, ui={"tab": "mais", "maisTela": "config", "maisAba": "opcoes"})  # A chave fica nas Opções
        # A linha embaixo do título só aparece sem conexão com o Banco Central; esperando (ou sem o Atualizar sozinho), nenhuma linha
        self.assertEqual(self.account("#app .sync"), 0)
        self.click('#op-invest [data-a="indices-auto"]')
        self.assertEqual(self.js("T.S.d.indices.auto"), False)
        self.assertEqual(self.account("#app .sync"), 0)
        self.js("(T.S.ui.maisTela = 'invest', T.render(), true)")
        self.assertEqual(self.cleaned("#indices .status"), f"Valores de {starting_month()}. Toque em Atualizar agora.")
        self.go_to("inicio")
        self.assertEqual(self.account("#app .sync"), 0, "nas outras telas também")

    def test_indices_do_banco_central_fora_do_ar(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "invest"})
        outside = dict(base(), rev=self.js("T.S.d.rev"), usuario="Ana")
        outside["indices"] = dict(outside["indices"], fonte="bcb", atualizado_em="2026-11-01T21:00:00-03:00", erro="O Banco Central não respondeu")
        self.answer("POST api/indices/atualizar", 200, outside)
        self.click('#indices [data-a="indices-atualizar"]')
        self.assertEqual(self.wait_for_notice("Banco Central"), "Banco Central não respondeu. Mantive os valores.")
        self.assertEqual(self.js("(e => [e.className, e.textContent])(document.querySelector('#indices .status'))"),
                         ["status error", "O Banco Central não respondeu. Usando os últimos valores."])


# ---------------------------------------------------------------------------------------------------------------
class TestHomeAssistantTheme(ServerScreen):
    """Tema Sistema dentro do Home Assistant: segue o tema do HA (darkMode); fora dele, o do aparelho."""

    def inside_ha(self, dark_mode):
        """Finge que o app está num iframe do Home Assistant com este darkMode (o parent tem o <home-assistant>)."""
        self.js("(window.parent = { document: { querySelector: s => s === 'home-assistant' ? { hass: { themes: { darkMode: a } } } : null } }, true)", dark_mode)
        self.addCleanup(lambda: self.js("(window.parent = window, true)"))

    def automatic(self):
        self.click('#tema [data-a="tema"][data-v="auto"]')
        return self.js("document.documentElement.dataset.theme")

    def test_os_temas_sistema_claro_e_escuro(self):
        """Sistema no lugar de Automático (que não cabia ao lado do ícone), igual em todos os apps da família."""
        self.open_(base(ajustes={"corrigir": True}), ui={"tab": "mais", "maisTela": "config", "maisAba": "aparencia"})
        self.assertEqual(self.pg.locator('#tema [data-a="tema"]').all_inner_texts(), ["Sistema", "Claro", "Escuro"])
        self.assertEqual(self.pg.locator('#tema [aria-checked="true"]').inner_text(), "Sistema", "começa em Sistema")
        self.assertIn("Cada aparelho guarda a sua escolha.", self.pg.locator("#tema").inner_text(), "1.82.0: o mesmo texto dos outros apps")

    def test_segue_o_modo_escuro_e_o_claro_do_home_assistant(self):
        self.open_(base(ajustes={"corrigir": True, "tema": "claro"}), ui={"tab": "mais", "maisTela": "config", "maisAba": "aparencia"})
        self.pg.emulate_media(color_scheme="light")
        self.addCleanup(lambda: self.pg.emulate_media(color_scheme="no-preference"))
        self.inside_ha(True)
        self.assertEqual(self.automatic(), "dark", "o HA escuro manda, mesmo com o aparelho claro")
        self.assertEqual(self.js("localStorage.getItem('gerencia.tema')"), '"auto"', "o tema fica neste aparelho")
        self.inside_ha(False)
        self.assertEqual(self.js("(T.applyTheme(), document.documentElement.dataset.theme)"), "light")

    def test_sem_o_home_assistant_segue_o_aparelho(self):
        self.open_(base(ajustes={"corrigir": True, "tema": "escuro"}), ui={"tab": "mais", "maisTela": "config", "maisAba": "aparencia"})
        self.pg.emulate_media(color_scheme="light")
        self.addCleanup(lambda: self.pg.emulate_media(color_scheme="no-preference"))
        self.assertEqual(self.automatic(), "light", "fora de um iframe: o tema do aparelho")
        self.pg.emulate_media(color_scheme="dark")
        self.pg.wait_for_function("document.documentElement.dataset.theme === 'dark'", timeout=3000)  # o aparelho mudou para escuro: o app acompanha

    def test_home_assistant_sem_dark_mode_ou_bloqueado_segue_o_aparelho(self):
        self.open_(base(ajustes={"corrigir": True, "tema": "escuro"}), ui={"tab": "mais", "maisTela": "config", "maisAba": "aparencia"})
        self.pg.emulate_media(color_scheme="light")
        self.addCleanup(lambda: self.pg.emulate_media(color_scheme="no-preference"))
        self.inside_ha(None)  # o HA ainda não carregou o tema
        self.assertEqual(self.automatic(), "light")
        # outro endereço (o navegador não deixa ler a página de fora): também segue o aparelho, sem erro
        self.js("(window.parent = { get document() { throw new DOMException('Blocked a frame', 'SecurityError'); } }, true)")
        self.pg.emulate_media(color_scheme="dark")
        self.assertEqual(self.js("(T.applyTheme(), document.documentElement.dataset.theme)"), "dark")

    def test_claro_e_escuro_escolhidos_nao_seguem_o_home_assistant(self):
        self.open_(base(ajustes={"corrigir": True, "tema": "auto"}), ui={"tab": "mais", "maisTela": "config", "maisAba": "aparencia"})
        self.inside_ha(True)
        self.click('#tema [data-a="tema"][data-v="claro"]')
        self.assertEqual(self.js("document.documentElement.dataset.theme"), "light")
        self.inside_ha(False)
        self.click('#tema [data-a="tema"][data-v="escuro"]')
        self.assertEqual(self.js("document.documentElement.dataset.theme"), "dark")


# ---------------------------------------------------------------------------------------------------------------
class TestDayColorWithAppOpen(SystemScreen):
    """Com o app aberto, a Cor do dia confere a cada minuto se o dia virou (o relógio de 1 min fica em __aCadaMinuto)."""

    MINUTE = "(() => { const si = window.setInterval; window.setInterval = (fn, ms, ...a) => { if (ms === 60000) { window.__aCadaMinuto = fn; return 0; } return si(fn, ms, ...a); }; })();"

    def test_o_relogio_de_um_minuto_troca_a_cor_quando_o_dia_vira(self):
        errors = []
        pg = self.add_new_page(errors, self.MINUTE)
        self.addCleanup(pg.close)
        pg.wait_for_function(READY)
        accent_mark = lambda: pg.evaluate("document.documentElement.style.getPropertyValue('--accent')")
        self.assertEqual(accent_mark(), "#FFA23E", "02/11/2026: Laranja")
        pg.evaluate("window.__aCadaMinuto()")
        self.assertEqual(accent_mark(), "#FFA23E", "o mesmo dia: a mesma cor")
        pg.clock.set_fixed_time("2026-11-03T00:00:20-03:00")
        pg.evaluate("window.__aCadaMinuto()")
        self.assertEqual(accent_mark(), "#F2C14E", "virou o dia: Ouro, sem recarregar")
        self.assertEqual(errors, [])


# ---------------------------------------------------------------------------------------------------------------
class TestPreviewApi(SystemScreen):
    """A prévia (apiDemo) responde como o servidor: as mesmas recusas, com as mesmas mensagens, e o que ela simula."""

    def error_of(self, call):
        return self.js(f"{call}.then(() => null, e => e.message)")

    def test_conta_de_luz_recusa_como_o_servidor_e_calcula_ligada(self):
        self.open_(base(bancos=BANKS, recorrencias=[{"id": "r-luz", "tipo": "despesa", "descricao": "Luz", "valor": 150, "dia": 10, "inicio": "2026-01"}]))
        self.assertEqual(self.error_of("T.api.changeEnergy({ buscar_preco: true, onde: 'ES' })"), "Diga a cidade (ou a distribuidora), como Campinas, SP.")
        e = self.js("T.api.changeEnergy({ buscar_preco: true, onde: 'Campinas, SP' })")
        self.assertEqual((e["onde"], e["preco"], e["tarifa"]["distribuidora"]), ("Campinas, SP", 0.98, "Distribuidora Exemplo"))
        self.assertEqual(self.error_of("T.api.changeEnergy({ preco: '25' })"), "O preço do kWh fica entre R$ 0,01 e R$ 10,00.")
        self.assertEqual(self.error_of("T.api.changeEnergy({ extra: '300' })"), "O percentual a mais vai de 0 a 200.")
        self.assertEqual(self.error_of("T.api.changeEnergy({ ligado: true })"), "Antes de ligar, escolha o fixo, o medidor e o preço do kWh.")
        self.assertEqual(self.js("T.api.changeEnergy({ preco: '' }).then(e => e.preco)"), 0, "o preço apagado")
        e = self.js("T.api.changeEnergy({ fixo: 'r-luz', sensor: 'sensor.energia_da_casa', preco: '1,00', extra: '20', ligado: true })")
        self.assertTrue(e["ligado"])
        self.assertEqual(e["fixos"], [{"id": "r-luz", "nome": "Luz"}])
        u = e["ultimo"]
        self.assertEqual((u["kwh"], u["atual"], u["dia"], u["dias"]), (120, 144, 2, 30), "120 kWh × R$ 1,00 + 20%, no dia 2 de novembro")
        self.assertGreater(u["projetado"], u["atual"])

    def test_senhas_recusa_vazia_e_mostra_so_o_fim(self):
        self.open_(base())
        self.assertEqual(self.error_of("T.api.passwordNew('Cartão', '  ')"), "Digite a senha.")
        r = self.js("T.api.passwordNew('', '12')")
        self.assertEqual([(s["nome"], s["fim"]) for s in r["senhas"]], [("Senha", "••••")], "sem nome, «Senha»; curta, nada do fim")
        r = self.js("T.api.passwordNew('Fatura Azul', '123456')")
        self.assertEqual(r["senhas"][1]["fim"], "••••56")
        r = self.js("T.api.passwordDelete(a)", r["senhas"][0]["id"])
        self.assertEqual([s["nome"] for s in r["senhas"]], ["Fatura Azul"])

    def test_faturas_por_email_que_sumiram_e_o_resto_vazio(self):
        self.open_(base())
        self.assertEqual(self.error_of("T.api.emailAction('ignorar', 'e-x')"), "Esse e-mail não está mais aqui.")
        self.assertEqual(self.error_of("T.api.emailRest('e-x', { lancamentos: [], investimentos: [] })"), "Esse e-mail não está mais aqui.")
        self.js("(T.api._emails = [{ id: 'e-1', estado: 'conferir', endereco: 'fatura@banco-azul.exemplo', resultado: { lancamentos: [{ descricao: 'Mercado' }], investimentos: [] } }], true)")
        self.js("T.api.emailRest('e-1', { lancamentos: [], investimentos: [] })")
        self.assertEqual(self.js("[T.api._emails[0].estado, 'resultado' in T.api._emails[0]]"), ["feito", False], "nada que fica: feito")

    def test_memoria_e_milhas_recusam_como_o_servidor(self):
        self.open_(base())
        self.assertEqual(self.error_of("T.api.memoryChange({ acao: 'nova', texto: ' a ' })"), "Escreva o que é para lembrar.")
        self.assertEqual(self.error_of("T.api.readMiles({ texto: 'nada aqui' })"), "A IA não achou milhas aqui.")
        r = self.js("T.api.readMiles({ texto: 'programa-azul.exemplo/milhas' })")
        self.assertEqual(r["url"], "https://programa-azul.exemplo/milhas", "a página sem https ganha o https")
        self.assertEqual(self.js("T.api.benefitsExplain({}).then(r => r.descricao)"), ": benefício de exemplo, explicado pela IA simulada.")

    def test_o_que_a_previa_nao_manda_avisa(self):
        self.open_(base())
        self.assertEqual(self.error_of("T.api.testNotice()"), "Na prévia o aviso não é enviado.")
        self.assertEqual(self.js("T.api.oportCheck().then(r => Array.isArray(r.tesouro) || typeof r === 'object')"), True)
        self.assertEqual(self.js("T.api.promosCheck().then(r => typeof r === 'object')"), True)

    def test_dicas_da_previa_ja_anual_sem_plano_e_sem_vantagem(self):
        """O preço que a pessoa paga contra a página: já anual, um valor que não bate com nenhum plano e um anual que custa quase o mesmo."""
        rec = lambda id, desc, value, freq="mensal": {"id": id, "tipo": "despesa", "descricao": desc, "valor": value, "dia": 5, "inicio": "2026-01", "freq": freq}  # noqa: E731
        self.open_(base(recorrencias=[rec("r1", "Som da Lua", 239, "anual"), rec("r2", "Escritório Fácil", 80), rec("r3", "Som da Lua Família", 23.9)]))
        r = self.js("T.api.dicas()")
        st = {a["rid"]: a["status"] for a in r["assinaturas"]}
        self.assertEqual(st, {"r1": "ja_anual", "r2": "plano_nao_bate"}, "o mensal do Som da Lua com o anual já cadastrado não entra")

    def test_ler_saldos_e_investimentos_na_previa(self):
        self.open_(base(bancos=BANKS, investimentos=[{"id": "cdb-azul", "nome": "CDB Azul", "banco": "b-azul", "tipo": "cdb", "valor": 1000,
                                                        "data_valor": "2026-11-02", "indexador": "cdi_pct", "taxa": 100, "liquidez": "diaria"}]))
        r = self.js("T.api.aiRead({ so_invest: true, texto: 'Banco Azul 21.500\\nem casa 2 mil\\n123' })")
        self.assertEqual([(i["nome"], i["valor"], i["tipo"], i["existente"]) for i in r["investimentos"]],
                         [("CDB Azul", 21500, "cdb", "cdb-azul"), ("Em casa", 2000, "dinheiro", "")], "o do Banco Azul é o CDB que já existe")
        self.assertEqual(r["lancamentos"], [])
        r = self.js("T.api.aiRead({ modo: 'invest', texto: 'olá' })")
        self.assertEqual([i["nome"] for i in r["itens"]], ["CDB Sol 2028"], "sem nada no texto, o exemplo")
        self.assertEqual(r["itens"][0]["existente"], "cdb-azul", "o CDB que já existe")
        r = self.js("T.api.aiRead({ texto: 'gastei no mercado e recebi do joão' })")
        self.assertEqual([l["descricao"] for l in r["lancamentos"]], ["Mercado", "Pix do João"])


# ---------------------------------------------------------------------------------------------------------------
class TestPreview(SystemScreen):
    """A prévia (apiDemo): o que ela não faz avisa, e o que ela simula responde como o servidor."""

    def test_restaurar_backup_na_previa_explica(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.click('#backup [data-a="ver-backups"]')
        self.pg.wait_for_selector("#sheets .bk-row")
        self.assertEqual(self.account("#sheets .bk-row"), 3)
        self.click('#sheets [data-a="bk-restaurar"]')
        self.assertEqual(self.sheet(), "Restaurar backup?")
        self.click('#sheets [data-a="confirmar"]')
        self.assertEqual(self.wait_for_notice("backups"), "Não consegui restaurar. Na prévia não dá para restaurar backups.")
        self.assertEqual(len(self.data()["bancos"]), 2, "nada mudou")

    def test_restaurar_versao_na_previa_explica(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.click('#versoes [data-a="versoes"]')
        self.pg.wait_for_selector("#sheets .version-row")
        self.assertEqual(self.account("#sheets .version-row"), 3)
        self.click('#sheets [data-a="restaurar"]')
        self.assertEqual((self.sheet(), self.levels_list()), ("Restaurar esta versão?", 2), "a confirmação abre por cima da lista")
        self.click('#sheets [data-a="confirmar"]')
        self.assertEqual(self.wait_for_notice("versões"), "Na prévia não dá para restaurar versões.")

    def test_importar_na_previa_explica(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.gallery('#importar [data-a="importar"]').set_files({"name": "gerencia.json", "mimeType": "application/json", "buffer": b'{"bancos": []}'})
        self.wait()
        self.assertEqual(self.sheet(), "Importar arquivo?")
        self.assertEqual(self.cleaned("#sheets .page-sheet p"), "Os dados de agora são trocados pelos de gerencia.json. Antes, o GerencIA guarda uma cópia do que existe hoje.")
        self.click('#sheets [data-a="confirmar"]')
        self.assertEqual(self.wait_for_notice("importar"), "Não consegui importar. Na prévia não dá para importar arquivos.")
        self.assertEqual(len(self.data()["bancos"]), 2)

    def test_atualizar_indices_busca_e_mostra_a_hora_do_banco_central(self):
        ind = {"cdi": 12.0, "selic": 12.25, "ipca": 4.0, "tr": 0.1}
        self.open_(base(indices=ind), ui={"tab": "mais", "maisTela": "invest"})
        self.hold_api("refreshIndices")
        self.click('#indices [data-a="indices-atualizar"]')
        b = self.pg.locator('#indices [data-a="indices-atualizar"]')
        self.assertEqual((b.inner_text().strip(), b.is_disabled()), ("Buscando…", True), "enquanto busca, o botão espera")
        self.release_api()
        self.assertEqual(self.wait_for_notice("Índices"), "Índices atualizados")
        self.assertEqual(self.js("(e => [e.classList.contains('manual') || e.classList.contains('error'), e.textContent])(document.querySelector('#indices .status'))"),
                         [False, "Atualizado pelo Banco Central em 02/11/2026 às 10:00."], "sem o tom de aviso")
        self.assertEqual([_cleaned(t) for t in self.texts("#indices .idx-row .vl")], [f"{round(starting_rates()[k], 2):g}%".replace(".", ",") for k in ("cdi", "selic", "ipca", "tr")], "os índices de partida")
        self.assertEqual(self.cleaned('#indices [data-a="indices-atualizar"]'), "Atualizar agora")

    def test_atualizar_indices_sem_internet_avisa_e_volta_o_botao(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "invest"})
        self.replace_api("refreshIndices", "async () => { throw new Error('Sem internet.'); }")
        self.click('#indices [data-a="indices-atualizar"]')
        self.assertEqual(self.wait_for_notice("atualizar"), "Não consegui atualizar. Sem internet.")
        self.assertFalse(self.pg.locator('#indices [data-a="indices-atualizar"]').is_disabled())
        self.assertEqual(self.cleaned('#indices [data-a="indices-atualizar"]'), "Atualizar agora")

    def test_conferir_dicas_agora_na_previa(self):
        spotify = {"id": "r-spot", "tipo": "despesa", "descricao": "Som da Lua", "valor": 23.9, "dia": 22, "inicio": "2026-01", "conta": "k-ana", "cartao": True,
                   "categoria": "c-assinaturas"}
        self.open_(base(bancos=BANKS, recorrencias=[spotify]), ui={"tab": "mais", "maisTela": "invest"})
        self.js("T.loadTips()")
        self.wait()
        self.hold_api("checkTips")
        self.click('#dicas [data-a="dicas-conferir"]')
        b = self.pg.locator('#dicas [data-a="dicas-conferir"]')
        self.assertEqual((_cleaned(b.inner_text()), b.is_disabled()), ("Conferindo…", True))
        self.release_api()
        self.pg.wait_for_function("!document.querySelector('#dicas [data-a=\"dicas-conferir\"]').disabled", timeout=4000)
        self.assertEqual(self.js("T.S.dicas.assinaturas.map(a => a.descricao)"), ["Som da Lua"])
        self.assertEqual(self.cleaned('#dicas [data-a="dicas-conferir"]'), "Conferir agora")

    def test_1_164_conferindo_a_assinatura_da_vez(self):
        """Conferindo as dicas, a assinatura da vez, «1 de 2» e a barra, no lugar do «Conferindo agora…»."""
        spotify = {"id": "r-spot", "tipo": "despesa", "descricao": "Som da Lua", "valor": 23.9, "dia": 22, "inicio": "2026-01", "conta": "k-ana", "cartao": True,
                   "categoria": "c-assinaturas"}
        self.open_(base(bancos=BANKS, recorrencias=[spotify]), ui={"tab": "mais", "maisTela": "invest"})
        self.js("T.loadTips()")
        self.wait()
        self.js("(T.S.dicas = Object.assign({}, T.S.dicas, {conferindo: true, progresso: {atual: 'Som da Lua', feitos: 0, total: 2}}), T.render(), true)")
        self.pg.wait_for_function("() => !!document.querySelector('#dicas .confirm-progress')")
        self.assertEqual(" ".join(self.text("#dicas .confirm-progress p").split()), "Conferindo Som da Lua · 1 de 2")
        self.assertEqual(self.pg.get_attribute("#dicas .confirm-progress .program", "aria-valuenow"), "0")
        color = "s => getComputedStyle(document.querySelector(s)).color"
        self.assertEqual(self.pg.evaluate(color, "#dicas .confirm-progress b"), self.pg.evaluate(color, "body"), "o nome da vez na cor do texto, e não no cinza da frase")
        self.assertEqual(self.account("#dicas .tip-when"), 0, "no lugar do Conferindo agora…")

    def test_verificar_a_ia_na_previa(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.assertEqual(self.texts("#ia .status, #falar .status"), ["Na prévia, a leitura por IA é simulada.", "Pronto para ouvir · Na prévia, a fala é simulada."])
        self.click('#ia [data-a="ia-verificar"]')
        self.assertEqual(self.wait_for_notice("IA"), "IA pronta")
        self.assertEqual(self.js("T.S.ia.pronta"), True)

    def test_atualizar_os_bens_na_previa_traz_os_bens_simulados(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"}, assets={"ok": False, "motivo": "O InventarIA não respondeu."})
        self.click('#bens [data-a="bens-atualizar"]')
        self.assertTrue(self.js("T.S.bens.ok && T.S.bens.n > 0"))
        self.assertRegex(self.cleaned("#bens .line-sw span"), r"^R\$ [\d.]+ em \d+ itens do InventarIA no patrimônio\.$")

    def test_leitura_e_fala_simuladas_respondem_como_o_servidor(self):
        self.open_(base(bancos=BANKS, investimentos=[CDB, RESERVE]))
        r = self.js("""Promise.all([T.api.aiRead({ modo: 'holerite', anexo: { b64: 'x' } }), T.api.aiRead({ modo: 'auto', dica: 'caixa', texto: 'gastei 30 na farmácia' }),
            T.api.aiRead({ modo: 'invest', texto: 'apliquei 2 mil num cdb' }), T.api.aiRead({ modo: 'auto', dica: 'invest', texto: 'olha isso' }),
            T.api.spokenText(new Int16Array(16000)), T.api.aiRead({ modo: 'auto', dica: 'caixa', texto: 'gastei 45 no mercado e recebi 150 do Beto pelo pix' })])
            .then(([h, cx, iv, so, voz, fala]) => ({ h: h.holerite, cx, iv, so, voz, fala, cats: T.DEFAULT_CATEGORIES.map(c => c.id) }))""")
        h = r["h"]
        total = lambda l: round(sum(x["valor"] for x in l), 2)  # noqa: E731
        self.assertEqual(total(h["creditos"]), h["total_creditos"], "o bruto é a soma dos créditos")
        self.assertEqual(total(h["debitos"]), h["total_debitos"])
        self.assertAlmostEqual(h["total_creditos"] - h["total_debitos"], h["liquido"], places=2, msg="o líquido bate")
        self.assertLessEqual({d["tipo"] for d in h["debitos"]}, {"imposto", "saude"})
        for cx in (r["cx"], r["fala"]):
            self.assertEqual(cx["investimentos"], [], "texto de gasto: só lançamentos")
            self.assertGreater(len(cx["lancamentos"]), 0)
            for it in cx["lancamentos"]:
                self.assertIn(it["tipo"], ("despesa", "receita"))
                self.assertGreater(it["valor"], 0)
                self.assertRegex(it["data"], r"^\d{4}-\d{2}-\d{2}$")
                self.assertIn(it["categoria"], r["cats"])
        self.assertEqual(r["iv"]["itens"][0]["existente"], "cdb-azul", "investimento: acha o CDB que já existe")
        self.assertEqual((r["so"]["lancamentos"], len(r["so"]["investimentos"]) > 0), ([], True), "sem palavras de gasto, na tela de investimentos: investimentos")
        self.assertTrue(r["voz"]["texto"].strip())

    def test_saldos_simulados_acham_cada_investimento(self):
        self.open_(base(bancos=BANKS, investimentos=[CDB, RESERVE, CDB_BETO]))
        mine_list, beto = self.js("""Promise.all([T.api.aiRead({ modo: 'auto', saldos: true, pessoa: 'meu', texto: 'Banco Azul 21.500\\nCofre 1.200,50\\nBanco Verde 2 mil' }),
            T.api.aiRead({ modo: 'auto', saldos: true, texto: 'saldos do beto\\nBanco Azul, valor atualizado, R$ 800' })]).then(l => l.map(r => r.investimentos))""")
        self.assertEqual([(i["nome"], i["valor"], i["existente"], i["dono"]) for i in mine_list],
                         [("CDB Azul", 21500, "cdb-azul", ""), ("Cofre", 1200.5, "", ""), ("Reserva Verde", 2000, "res-verde", "")])
        self.assertEqual((mine_list[1]["tipo"], mine_list[1]["indexador"]), ("dinheiro", "parado"), "o cofre é dinheiro parado")
        self.assertEqual([(i["valor"], i["existente"], i["dono"]) for i in beto], [(800, "cdb-beto", "Beto")], "o dono vem da linha 'do Beto'")


# ---------------------------------------------------------------------------------------------------------------
class TestRecorder(SystemScreen):
    """A gravação de verdade (classe Gravador) com o microfone falso do Chromium: PCM de 16 kHz, 16 bits, mono."""

    def test_grava_o_microfone_em_16_khz_e_mostra_o_nivel(self):
        self.open_(base())
        r = self.js("""(async () => {
          const md = navigator.mediaDevices, gum = md.getUserMedia;
          let pedido = null;
          md.getUserMedia = c => { pedido = c; return gum.call(md, c); };
          try {
            const niveis = [], g = new T.Recorder(l => niveis.push(l));
            await g.start();
            const stream = g.stream, ctx = g.ctx;
            // pelo menos 3 pedaços de 4096 amostras e o bipe do microfone falso (até uns 4 s)
            for (let k = 0; k < 40 && (g.length < 3 * 4096 || !niveis.some(l => l > 0.05)); k++) await new Promise(r => setTimeout(r, 100));
            const total = g.length, seg = g.seconds(), taxa = g.rate;
            const out = g.stop();
            await new Promise(r => setTimeout(r, 50));
            let mx = 0; for (const v of out) mx = Math.max(mx, Math.abs(v));
            return { pedido, taxa, total, seg, n: out.length, tipo: out.constructor.name, mx, niveis: niveis.length, min: Math.min(...niveis), max: Math.max(...niveis),
              trilhas: stream.getTracks().map(t => t.readyState), ctx: ctx.state, depois: [g.stream, g.node, g.src, g.chunks.length] };
          } finally { delete md.getUserMedia; }
        })()""")
        self.assertEqual(r["pedido"], {"audio": {"channelCount": 1, "echoCancellation": True, "noiseSuppression": True, "autoGainControl": True}})
        self.assertEqual(r["taxa"], 16000, "o navegador grava direto em 16 kHz")
        self.assertGreaterEqual(r["seg"], 3 * 4096 / 16000)
        self.assertAlmostEqual(r["seg"], r["total"] / 16000)
        self.assertEqual((r["tipo"], r["n"]), ("Int16Array", r["total"]), "em 16 kHz, uma amostra por amostra gravada")
        self.assertTrue(0 < r["mx"] <= 32767, "o bipe do microfone falso chega")
        self.assertGreater(r["niveis"], 0)
        self.assertTrue(0 <= r["min"] and r["max"] <= 1 and r["max"] > 0, f"o nível fica entre 0 e 1 ({r['min']}..{r['max']})")
        self.assertEqual(r["trilhas"], ["ended"], "o microfone desliga")
        self.assertEqual(r["ctx"], "closed")
        self.assertEqual(r["depois"], [None, None, None, 0])

    def test_navegador_que_so_grava_na_taxa_dele_reamostra_para_16_khz(self):
        self.open_(base())
        r = self.js("""(async () => {
          const AC0 = window.AudioContext;
          window.AudioContext = class extends AC0 { constructor(o) { if (o) throw new Error('taxa não suportada'); super({ sampleRate: 48000 }); } };
          try {
            const g = new T.Recorder();
            await g.start();
            for (let k = 0; k < 40 && g.length < 3 * 4096; k++) await new Promise(r => setTimeout(r, 100));
            const total = g.length, taxa = g.rate, seg = g.seconds();
            return { total, taxa, seg, n: g.stop().length };
          } finally { window.AudioContext = AC0; }
        })()""")
        self.assertEqual(r["taxa"], 48000)
        self.assertAlmostEqual(r["seg"], r["total"] / 48000)
        self.assertEqual(r["n"], r["total"] // 3, "48 kHz vira 16 kHz: um terço das amostras")

    def test_reamostrar_tira_a_media_de_cada_janela(self):
        self.open_(base())
        r = self.js("""(() => {
          const reamostrar = (taxa, pedacos) => { const g = new T.Recorder(); g.rate = taxa; g.chunks = pedacos.map(p => new Float32Array(p));
            g.length = pedacos.reduce((s, p) => s + p.length, 0); return Array.from(g.stop()); };
          return {
            k3: reamostrar(48000, [[0.5, 0.5, 0.5, 1, 0], [-1, 2, 2, 2, -0.5, -0.5, -0.5]]),
            k1: reamostrar(16000, [[0.1, -0.1, -2]]),
            k441: reamostrar(44100, [Array(441).fill(0.25)]),
            vazio: reamostrar(16000, []),
          };
        })()""")
        self.assertEqual(r["k3"], [16383, 0, 32767, -16384], "média de 3 em 3; acima de 1 fica no máximo; os pedaços se juntam")
        self.assertEqual(r["k1"], [3276, -3276, -32768], "em 16 kHz, cada amostra como está")
        self.assertEqual((len(r["k441"]), set(r["k441"])), (160, {8191}), "44,1 kHz: 441 amostras viram 160")
        self.assertEqual(r["vazio"], [])

    def test_cancelar_desliga_o_microfone_e_joga_fora(self):
        self.open_(base())
        r = self.js("""(async () => {
          const g = new T.Recorder();
          await g.start();
          const stream = g.stream;
          for (let k = 0; k < 40 && !g.length; k++) await new Promise(r => setTimeout(r, 100));
          const antes = g.length;
          g.cancel();
          return { antes, total: g.length, pedacos: g.chunks.length, seg: g.seconds(), trilhas: stream.getTracks().map(t => t.readyState), stream: g.stream };
        })()""")
        self.assertGreater(r["antes"], 0)
        self.assertEqual((r["total"], r["pedacos"], r["seg"], r["trilhas"], r["stream"]), (0, 0, 0, ["ended"], None))

    def test_sem_microfone_ou_bloqueado_o_erro_diz_o_motivo(self):
        self.open_(base())
        r = self.js("""(async () => {
          const nome = async () => { const g = new T.Recorder(); try { await g.start(); return 'gravou'; } catch (e) { g.cancel(); return e.name; } };
          const md = navigator.mediaDevices;
          md.getUserMedia = async () => { throw Object.assign(new Error('Permission denied'), { name: 'NotAllowedError' }); };
          const bloqueado = await nome();
          delete md.getUserMedia;
          Object.defineProperty(navigator, 'mediaDevices', { value: undefined, configurable: true });
          const semApi = await nome();
          delete navigator.mediaDevices;
          return [bloqueado, semApi, !!navigator.mediaDevices.getUserMedia];
        })()""")
        self.assertEqual(r, ["NotAllowedError", "NoApi", True])


# ---------------------------------------------------------------------------------------------------------------
GROCERY_ENTRY = {"tipo": "despesa", "descricao": "Mercado", "valor": 45, "data": "2026-11-02", "categoria": "c-mercado", "parcela_atual": 0, "parcelas_total": 0,
                "cartao": False, "banco": "", "situacao": "feito", "confianca": "alta"}
_BLOCK_IT = "(navigator.mediaDevices.getUserMedia = async () => { throw Object.assign(new Error(a[1]), { name: a[0] }); }, true)"


class SpeechScreen(SystemScreen):
    def setUp(self):
        self.addCleanup(lambda: self.js("(delete navigator.mediaDevices, navigator.mediaDevices && delete navigator.mediaDevices.getUserMedia, true)"))

    def block_microphone(self, name, message=""):
        self.js(_BLOCK_IT, [name, message])

    def no_microphone(self):
        self.js("(Object.defineProperty(navigator, 'mediaDevices', { value: undefined, configurable: true }), true)")

    def speech_fakes(self):
        """A fala para texto e a IA falsas: guardam o que receberam (window.__pcm, window.__lido)."""
        self.replace_api("spokenText", "async pcm => { window.__pcm = pcm.length; return { texto: 'gastei 45 no mercado', nome: 'Fala da Casa' }; }")
        self.replace_api("aiRead", "async c => { window.__lido = c; return { lancamentos: [" + json.dumps(GROCERY_ENTRY) + "], investimentos: [] }; }")
        self.replace_api("chatSend", "async c => { window.__chat = c; return { mensagens: [{ id: 'm1', papel: 'eu', texto: c.texto, fala: !!c.fala }, "
                                      "{ id: 'm2', papel: 'ia', texto: 'Anotado.' }] }; }")
        self.js("(window.__pcm = null, window.__lido = null, window.__chat = null, true)")

    def speak(self):
        self.click('#app .header-top [data-a="falar"]')
        self.pg.wait_for_function("() => { const s = window.GERENCIA_TESTE.AIS; return s && s.etapa === 'voz' && s.rec !== 'starting'; }")
        self.wait()

    def open_chat(self):
        self.click('#app .header-top [data-a="chat"]')
        self.pg.wait_for_function("window.GERENCIA_TESTE.CH && window.GERENCIA_TESTE.CH.msgs")
        self.wait()

    def dictate_text(self):
        self.click('#sheets [data-a="ch-mic"]')
        self.pg.wait_for_function("() => { const c = window.GERENCIA_TESTE.CH; return c && c.rec !== 'starting'; }")
        self.wait()


class TestSpeechInPreview(SpeechScreen):
    """Na prévia, sem microfone ou sem permissão, o Falar e o ditado do chat seguem com a gravação simulada."""

    def test_microfone_bloqueado_na_previa_segue_simulado_ate_a_conferencia(self):
        self.open_(base(bancos=BANKS))
        self.speech_fakes()
        self.block_microphone("NotAllowedError", "Permission denied")
        self.speak()
        self.assertTrue(self.js("T.REC instanceof T.SimulatedRecorder"), "segue com a gravação simulada")
        self.assertIn("Ouvindo…", self.text("#sheets .speech-state"))
        self.assertEqual(self.account("#sheets .msg-error"), 0, "na prévia não aparece o erro do microfone")
        self.pg.wait_for_function("+getComputedStyle(document.querySelector('.speech-mic')).getPropertyValue('--lvl') > 0")  # o nível simulado mexe o anel
        self.click('#sheets [data-a="fala-ok"]')
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.AIS || window.GERENCIA_TESTE.AIS.etapa === 'revisao'")
        self.wait()
        self.assertEqual(self.js("window.__pcm"), 16000, "pelo menos 1 s de áudio simulado (o relógio está parado)")
        self.assertEqual(self.js("[window.__lido.texto, window.__lido.fala]"), ["gastei 45 no mercado", True])
        self.assertEqual(self.sheet(), "Conferir lançamentos")

    def test_sem_microfone_na_previa_usa_o_simulado(self):
        self.open_(base(bancos=BANKS))
        self.speech_fakes()
        self.no_microphone()
        self.speak()
        self.assertEqual(self.js("[T.REC instanceof T.SimulatedRecorder, T.AIS.rec]"), [True, "on"])
        self.go_back()
        self.assertEqual((self.levels_list(), self.js("T.REC")), (1, None), "o Voltar só para de gravar; a janela fica")
        self.go_back()
        self.assertEqual(self.levels_list(), 0, "o Voltar seguinte fecha")

    def test_ditado_na_previa_sem_permissao_segue_simulado(self):
        self.open_(base(bancos=BANKS))
        self.js("(T.CHAT_DEMO.length = 0, true)")
        self.open_chat()
        self.block_microphone("NotAllowedError", "Permission denied")
        self.dictate_text()
        self.assertEqual(self.js("[T.CHG instanceof T.SimulatedRecorder, T.CH.rec, T.CH.erro]"), [True, "on", ""])
        self.go_back()
        self.assertEqual(self.js("T.CHG"), None)

    def test_ditado_mostra_o_tempo_e_para_sozinho_em_dois_minutos(self):
        self.open_(base(bancos=BANKS))
        self.js("(T.CHAT_DEMO.length = 0, true)")
        self.speech_fakes()
        self.js("(window.__G = T.Recorder, window.__seg = 0, T.Recorder = class { async start() {} seconds() { return window.__seg; } "
                "stop() { return new Int16Array(16000 * 3); } cancel() {} }, true)")
        self.addCleanup(lambda: self.js("(T.Recorder = window.__G, true)"))
        self.open_chat()
        self.dictate_text()
        self.js("(window.__seg = 65, true)")
        self.pg.wait_for_function("document.querySelector('#ch-txt').placeholder.includes('1:05')")
        self.assertEqual(self.pg.get_attribute("#ch-txt", "placeholder"), "Ouvindo… 1:05 · toque no visto quando terminar")
        self.assertIsNone(self.js("window.__pcm"), "ainda ouvindo")
        self.js("(window.__seg = 120, true)")
        self.pg.wait_for_function("window.__chat !== null")
        self.wait()
        self.assertEqual(self.js("window.__pcm"), 48000, "parou sozinho e mandou o que ouviu")
        self.assertEqual(self.js("[window.__chat.texto, window.__chat.fala]"), ["gastei 45 no mercado", True])
        self.assertEqual(self.js("T.CH.rec"), "off")


class TestSpeechWithServer(SpeechScreen, ServerScreen):
    """Com o servidor (no app de verdade): o microfone grava de verdade; sem ele, a mensagem explica o que fazer."""

    def setUp(self):
        ServerScreen.setUp(self)
        SpeechScreen.setUp(self)

    def test_falar_grava_de_verdade_manda_o_audio_e_le_com_a_ia(self):
        self.open_(base(bancos=BANKS))
        self.answer("POST api/ia/ler", 200, {"lancamentos": [GROCERY_ENTRY], "investimentos": [], "entidade": "ai_task.ia_da_casa"})
        self.speak()
        self.assertTrue(self.js("T.REC instanceof T.Recorder"), "o gravador de verdade")
        self.pg.wait_for_function("window.GERENCIA_TESTE.REC.seconds() >= 0.7")
        self.pg.wait_for_function("getComputedStyle(document.querySelector('.speech-mic')).getPropertyValue('--lvl').trim() !== '0'")
        self.assertRegex(self.text("#sheets .speech-time"), r"^0:0\d$")
        self.click('#sheets [data-a="fala-ok"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.AIS && window.GERENCIA_TESTE.AIS.etapa === 'revisao'")
        self.wait()
        speech_voice = self.js("window.__srv.pedidos.find(p => p.rota === 'api/voz')")
        self.assertEqual(speech_voice["corpo"]["bytes"], 2 * speech_voice["corpo"]["amostras"], "16 bits por amostra")
        self.assertGreaterEqual(speech_voice["corpo"]["amostras"], 0.7 * 16000)
        read_data = self.js("window.__srv.pedidos.find(p => p.rota === 'api/ia/ler').corpo")
        self.assertEqual((read_data["texto"], read_data["fala"]), ("gastei 45 no mercado", True))
        self.assertEqual(self.sheet(), "Conferir lançamentos")
        self.assertEqual(_cleaned(self.text("#sheets .transcript")), "“gastei 45 no mercado”")

    def test_erros_do_microfone_explicam_o_que_fazer(self):
        cases = [
            ("NotAllowedError", "Permission denied", "O microfone está bloqueado para o Home Assistant. Libere no cadeado ao lado do endereço ou, no "
                                                     "celular, nas permissões do app."),
            ("NotFoundError", "Requested device not found", "Não achei um microfone neste aparelho."),
            ("NotReadableError", "Could not start audio source", "O microfone está sendo usado por outro app. Feche o outro e tente de novo."),
            ("AbortError", "O driver de áudio travou", "Não consegui abrir o microfone. Tente de novo."),
            ("", "", "Não consegui abrir o microfone. Tente de novo."),
            (None, None, "Este navegador não deixa usar o microfone aqui."),
        ]
        for name, msg, awaited in cases:
            with self.subTest(name):
                self.open_(base(bancos=BANKS))
                if name is None:
                    self.no_microphone()
                else:
                    self.block_microphone(name, msg)
                self.speak()
                self.assertEqual(self.text("#sheets .msg-error"), awaited)
                self.assertEqual((self.text("#sheets .speech-state"), self.js("[T.REC, T.AIS.rec]")), ("Toque no microfone e fale", [None, "off"]))
                self.assertTrue(self.pg.locator('#sheets [data-a="fala-ok"]').is_disabled())
                self.js("(delete navigator.mediaDevices, delete navigator.mediaDevices.getUserMedia, true)")

    def test_ditado_sem_microfone_explica_no_chat(self):
        self.open_(base(bancos=BANKS))
        self.open_chat()
        self.block_microphone("NotFoundError", "Requested device not found")
        self.dictate_text()
        self.assertEqual(self.text("#sheets .ch-footer .msg-error"), "Não achei um microfone neste aparelho.")
        self.assertEqual(self.js("[T.CH.rec, T.CHG]"), ["off", None])
        self.assertFalse(self.pg.locator("#ch-txt").is_disabled(), "dá para escrever")

    def test_ditado_grava_de_verdade_e_manda_como_fala(self):
        self.open_(base(bancos=BANKS))
        self.open_chat()
        self.dictate_text()
        self.assertTrue(self.js("T.CHG instanceof T.Recorder"))
        self.pg.wait_for_function("document.querySelector('#ch-txt').placeholder.startsWith('Ouvindo… 0:0')")
        self.pg.wait_for_function("window.GERENCIA_TESTE.CHG.seconds() >= 0.6")
        self.click('#sheets [data-a="ch-mic"]')
        self.pg.wait_for_function("window.__srv.pedidos.some(p => p.rota === 'api/chat' && p.metodo === 'POST')")
        self.pg.wait_for_function("!window.GERENCIA_TESTE.CH.enviando")
        self.wait()
        speech_voice = self.js("window.__srv.pedidos.find(p => p.rota === 'api/voz').corpo")
        self.assertGreaterEqual(speech_voice["amostras"], 0.6 * 16000)
        chat = self.js("window.__srv.pedidos.find(p => p.rota === 'api/chat' && p.metodo === 'POST').corpo")
        self.assertEqual((chat["texto"], chat["fala"], chat["aba"]), ("gastei 45 no mercado", True, "inicio"))
        self.assertEqual([_cleaned(t) for t in self.texts(".ch-msg .ch-bubble")], ["gastei 45 no mercado", "Anotado."])

    def test_ditado_com_erro_ao_transcrever_mostra_o_erro(self):
        self.open_(base(bancos=BANKS))
        self.answer("POST api/voz", 502, {"erro": "A fala para texto do Home Assistant não respondeu."})
        self.js("(window.__G = T.Recorder, T.Recorder = class { async start() {} seconds() { return 2; } stop() { return new Int16Array(32000); } cancel() {} }, true)")
        self.addCleanup(lambda: self.js("(T.Recorder = window.__G, true)"))
        self.open_chat()
        self.dictate_text()
        self.click('#sheets [data-a="ch-mic"]')
        self.pg.wait_for_function("window.GERENCIA_TESTE.CH.rec === 'off'")
        self.wait()
        self.assertEqual(self.text("#sheets .ch-footer .msg-error"), "A fala para texto do Home Assistant não respondeu.")
        self.assertEqual(self.requests("api/chat"), [["GET", "api/chat"]], "nada vai para a IA")
        self.assertEqual(self.account(".ch-msg"), 0)


# ---------------------------------------------------------------------------------------------------------------
class TestDrag(SystemScreen):
    """Arrastar o dedo para o lado troca de aba (Início ⇄ Caixa ⇄ Invest ⇄ Mais), com toques de verdade (CDP) e animação de entrada."""
    MOVEMENT = "no-preference"
    TAP = True

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.cdp = cls.ctx.new_cdp_session(cls.pg)
        # guarda as animações pedidas (a tela nova entra pelo lado do dedo)
        cls.pg.evaluate("""() => { const o = Element.prototype.animate; window.__anim = [];
            Element.prototype.animate = function (k, op) { window.__anim.push({ id: this.id, de: k[0].transform, ms: op && op.duration }); return o.call(this, k, op); }; }""")
        # no primeiro arraste de uma página nova, o Chromium de teste cancela o toque logo no começo (pointercancel) e não entrega o fim:
        # arrastes para a direita no Início (que não trocam nada) antes dos testes. Um só às vezes não bastava no GitHub (o primeiro
        # teste da classe, test_a_tela_nova_entra_pelo_lado_do_dedo, falhou assim uma vez na 1.29.0): três, com uma pausa entre eles
        for _ in range(3):
            for kind, x in [("touchStart", 100), ("touchMove", 160), ("touchMove", 220), ("touchMove", 300), ("touchEnd", None)]:
                cls.tap(cls, kind, [] if x is None else [(x, 80)])
            cls.pg.wait_for_timeout(80)

    def setUp(self):
        self.js("(window.__anim = [], true)")

    def tap(self, kind, point_list):
        self.cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": k} for k, (x, y) in enumerate(point_list)]})

    def drag(self, x0, x1, y=None, y1=None, fingers=1, before_drop=None, cancel=False):
        """Um dedo (ou mais) de x0 a x1; y: a altura do título da tela (onde nada impede o arraste)."""
        y = self.y_title() if y is None else y
        y1 = y if y1 is None else y1
        extra = [(60, y + 60)] * (fingers - 1)
        self.tap("touchStart", [(x0, y)] + extra)
        for k in range(1, 6):
            self.tap("touchMove", [(x0 + (x1 - x0) * k / 5, y + (y1 - y) * k / 5)] + extra)
        if before_drop:
            before_drop()
        self.tap("touchCancel" if cancel else "touchEnd", [])
        self.wait()

    def y_title(self):
        return self.js("(r => r.top + r.height / 2)(document.querySelector('#app .header h1').getBoundingClientRect())")

    def middle(self, sel):
        return self.js("(r => [r.left + r.width / 2, r.top + r.height / 2])(document.querySelector(a).getBoundingClientRect())", sel)

    def tab(self):
        return self.js("T.S.ui.tab")

    def inputs(self):
        """As animações da tela principal: [de onde entrou, duração]."""
        return [[a["de"], a["ms"]] for a in self.js("window.__anim") if a["id"] == "app"]

    def test_dedo_para_a_esquerda_vai_para_a_proxima_aba_ate_mais(self):
        self.open_(base(bancos=BANKS))
        sights = []
        for _ in range(4):
            self.drag(300, 100)
            sights.append(self.tab())
        self.assertEqual(sights, ["caixa", "investimentos", "mais", "mais"], "depois de Mais não há outra")
        self.assertEqual(self.js("document.querySelector('#app .header h1').textContent"), "Mais")
        self.assertEqual(self.js("JSON.parse(localStorage.getItem('gerencia.ui')).tab"), "mais", "a aba fica guardada")

    def test_dedo_para_a_direita_volta_ate_o_inicio(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais"})
        sights = []
        for _ in range(4):
            self.drag(100, 300)
            sights.append(self.tab())
        self.assertEqual(sights, ["investimentos", "caixa", "inicio", "inicio"])

    def test_a_tela_nova_entra_pelo_lado_do_dedo(self):
        self.open_(base(bancos=BANKS))
        self.drag(300, 100)
        self.assertEqual(self.inputs(), [["translateX(40px)", 280]], "a próxima aba entra pela direita")
        self.js("(window.__anim = [], true)")
        self.drag(100, 300)
        self.assertEqual(self.inputs(), [["translateX(-40px)", 280]], "a anterior, pela esquerda")
        self.js("(window.__anim = [], true)")
        self.go_to("mais")
        self.assertEqual(self.inputs(), [], "tocar na aba embaixo troca sem animação")

    def test_com_reduzir_movimento_troca_sem_animar(self):
        self.open_(base(bancos=BANKS))
        self.pg.emulate_media(reduced_motion="reduce")
        self.addCleanup(lambda: self.pg.emulate_media(reduced_motion="no-preference"))
        self.drag(300, 100)
        self.assertEqual((self.tab(), self.inputs()), ("caixa", []))

    def test_o_que_nao_troca_de_aba(self):
        self.open_(base(bancos=BANKS), ui={"tab": "caixa"})
        y = self.y_title()
        nav = self.middle("#nav")
        cases = [
            ("começando na borda esquerda (é o Voltar do celular)", lambda: self.drag(10, 230)),
            ("começando na borda direita", lambda: self.drag(380, 180)),
            ("arraste curto", lambda: self.drag(250, 190)),
            ("mais para baixo que para o lado", lambda: self.drag(300, 200, y, y + 80)),
            ("dois dedos (zoom)", lambda: self.drag(300, 100, fingers=2)),
            ("cancelado pelo sistema", lambda: self.drag(300, 100, cancel=True)),
            ("na barra de abas embaixo", lambda: self.drag(300, 100, nav[1])),
        ]
        for name, make in cases:
            with self.subTest(name):
                make()
                self.assertEqual(self.tab(), "caixa")
        self.assertEqual(self.inputs(), [])

    def test_arraste_devagar_nao_troca(self):
        self.open_(base(bancos=BANKS))
        self.addCleanup(lambda: self.pg.clock.set_fixed_time("2026-11-02T10:00:00-03:00"))
        self.drag(300, 100, before_drop=lambda: self.pg.clock.set_fixed_time("2026-11-02T10:00:01-03:00"))
        self.assertEqual(self.tab(), "inicio", "mais de 0,8 s: é rolagem, não troca de aba")

    def test_num_grafico_o_dedo_mostra_os_valores_e_nao_troca(self):
        self.open_(base(bancos=BANKS, lancamentos=RESTAURANTS), ui={"tab": "caixa", "cxModo": "fluxo"})
        x, y = self.middle("#ch-flow")
        self.drag(x + 80, x - 100, y)
        self.assertEqual(self.tab(), "caixa")

    def test_numa_fileira_que_rola_para_o_lado_nao_troca(self):
        self.pg.set_viewport_size({"width": 320, "height": 700})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
        # As abas de Configurações cabem em 320 px; Os bancos do Filtros de Invest em botões que quebram a linha e vão até o fim dela (não rolam mais
        # para o lado)
        banks = [{"id": f"b-{i}", "nome": f"Banco {n}", "cor": "#56AEFF", "contas": [{"id": f"k-{i}", "pessoa": "Ana", "cartao": False}]}
                  for i, n in enumerate(("Azul", "Verde", "Roxo", "Laranja", "Cinza"))]
        invs = [{"id": f"i-{i}", "nome": f"CDB {i}", "tipo": "cdb", "banco": f"b-{i}", "conta": f"k-{i}", "valor": 1000, "data_valor": "2026-11-01",
                 "indexador": "cdi_pct", "taxa": 100, "liquidez": "diaria", "dono": "meu"} for i in range(5)]
        self.open_(base(bancos=banks, investimentos=invs), ui={"tab": "investimentos"})
        queue = '.chips.filter-chips:has([data-a="banco-f"])'
        self.assertLessEqual(self.js(f"(e => e.scrollWidth - e.clientWidth)(document.querySelector('{queue}'))"), 0, "a fileira dos bancos não rola")
        self.assertGreater(self.js(f"new Set([...document.querySelectorAll('{queue} > .chip')].map(c => Math.round(c.getBoundingClientRect().top))).size"), 1, "quebra a linha")
        self.assertLessEqual(self.js("document.documentElement.scrollWidth"), 320)

    def test_numa_tela_de_mais_para_a_direita_volta_ao_menu(self):
        self.open_(base(bancos=BANKS))
        self.go_to_more("config")
        self.drag(300, 100)
        self.assertEqual((self.tab(), self.js("T.S.ui.maisTela")), ("mais", "config"), "para a esquerda, nada (não há tela depois)")
        self.drag(100, 300)
        self.assertEqual((self.tab(), self.js("T.S.ui.maisTela"), self.text("#app .header h1")), ("mais", "", "Mais"), "para a direita, o menu")
        self.assertEqual(self.inputs(), [["translateX(-40px)", 280]], "o menu entra pela esquerda")
        self.pg.wait_for_function("!(history.state && history.state.tela)")
        self.drag(100, 300)
        self.assertEqual(self.tab(), "investimentos", "do menu, a aba anterior")

    def test_com_janela_aberta_nao_troca(self):
        self.open_(base(bancos=BANKS))
        y = self.y_title()
        self.click('#nav [data-a="novo"]')
        self.drag(300, 100, y)
        self.assertEqual((self.tab(), self.sheet()), ("inicio", "Adicionar"))

    def test_no_computador_nao_troca(self):
        self.open_(base(bancos=BANKS))
        self.pg.set_viewport_size({"width": 1200, "height": 800})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
        self.wait()
        self.drag(700, 450)
        self.assertEqual(self.tab(), "inicio", "no computador há a barra lateral")


# ---------------------------------------------------------------------------------------------------------------
class TestOptions(SystemScreen):
    """Mais › Configurações › Opções: cada chave, o texto dela e o que ela muda nas outras telas."""

    def home(self, **settings):
        """Os dados de entrada: restaurante de julho a outubro e um CDB de maio (100% do CDI)."""
        return base(bancos=BANKS, lancamentos=RESTAURANTS, investimentos=[CDB], ajustes=dict({"corrigir": True}, **settings))

    def options_texts(self):
        return [_cleaned(t) for t in self.texts("#app .more-panel .line-sw span")]

    def key(self, k):
        self.click(f'#app .more-panel [data-a="ajuste"][data-k="{k}"]')

    def test_as_tres_chaves_comecam_ligadas_com_o_que_fazem(self):
        self.open_(self.home(), ui={"tab": "mais", "maisTela": "config", "maisAba": "opcoes"})
        self.assertEqual(self.texts("#app .more-panel .line-sw b"), ["Dicas de economia", "Conferir sozinho", "Avisar no celular",
                                                                      "Prever o dia a dia", "Dividir gastos", "Reembolsos", "O mês fecha", "Avisar no celular", "Corrigir valores pelo rendimento",
                                                                      "Atualizar sozinho", "Avisar no celular", "Financiamentos", "Buscar as oportunidades", "Avisar no celular",
                                                                      "Procurar sozinho"])
        # O mês fecha; O Salário por hora em Integrações; O Procurar sozinho dos benefícios (com a IA); O aviso da conta e o do investimento que
        # vencem, desligados
        self.assertEqual(self.options_texts(), [
            "No Agora, os planos anuais mais baratos e as categorias acima da média.",
            "O GerencIA confere cada assinatura nova assim que você a põe.",
            "Avisa quando aparece uma dica nova.",  # O que faz, sem «Ligado» nem «Desligado»
            "Os próximos meses somam a média do dia a dia, R$ 617 por mês, além dos fixos, das parcelas e das faturas.",  # (450 + 500 + 900) / 3
            "Diga na despesa com quem se divide. O Caixa mostra quem deve a quem.",
            "Diga na despesa que vai pedir de volta. Mais › Reembolsos mostra o que falta pedir e o que falta cair.",
            "O Caixa, o Fluxo e o Fim do mês contam o mês até esse dia.",
            "As contas que vencem e as atrasadas, numa mensagem por dia.",
            "Mostra quanto cada investimento vale hoje, pelo rendimento. A renda variável fica com o último valor que você pôs.",
            "O CDI, a Selic, o IPCA e a TR ficam sempre em dia.",  # Nas Opções
            "Os investimentos que vencem: uns dias antes e no dia.",
            "Em Mais › Financiamentos, quanto falta da casa, do carro ou do empréstimo, e se vale antecipar. O patrimônio desconta o que falta.",
            # As Oportunidades com chave própria (ligadas numa casa que já usava)
            "As taxas do Tesouro Direto, as ofertas dos seus bancos e as assinaturas em promoção, com o GerencIA aberto em Mais › Índices e oportunidades e no horário do aviso.",
            "As oportunidades que passam, no horário.",
            "De tempos em tempos, a IA procura benefícios novos e avisa no celular."])  # Desligado de início
        self.assertEqual(self.js("[...document.querySelectorAll('#app .more-panel .sw')].map(b => b.getAttribute('aria-checked'))"),
                         ["true", "true", "false", "true", "false", "false", "false", "true", "false", "false", "false", "true", "false", "false"])
        # Ligado, diz a cada quantos dias procura e mostra o Horário, o A cada e Quem recebe
        self.key("ben_auto")
        self.assertIs(self.data()["ajustes"]["ben_auto"], True)
        self.pg.wait_for_selector("#op-ben [data-ben-hora]")
        self.assertEqual(_cleaned(self.text("#op-ben .line-sw span")), "A cada 30 dias, a IA procura benefícios novos e avisa quem você escolheu.")

    def test_quem_abre_este_app(self):
        """Todos da casa ou só alguns; quem administra entra sempre; cada toque com o Desfazer."""
        self.addCleanup(self.pg.set_viewport_size, {"width": self.WIDTH, "height": self.HEIGHT})
        for width in (320, 390, 1280):
            self.pg.set_viewport_size({"width": width, "height": 800})
            self.js("(T.S.acesso = undefined, T.api._ac = undefined, true)")
            self.open_(self.home(), ui={"tab": "mais", "maisTela": "config", "maisAba": "opcoes"})
            self.pg.wait_for_selector("#op-acesso .seg")
            self.assertEqual(self.js("[...document.querySelectorAll('#op-acesso [aria-checked]')].map(b => [b.innerText.trim(), b.getAttribute('aria-checked')])"), [["Todos da casa", "false"], ["Só alguns", "true"]])
            who = lambda: self.js("[...document.querySelectorAll('#op-acesso .chip')].map(b => [b.innerText.trim(), b.getAttribute('aria-pressed'), b.disabled])")  # noqa: E731
            self.assertEqual(who(), [["Ana", "true", True], ["Beto", "false", False], ["Tablet da sala", "false", False]])
            self.click('#op-acesso [data-v="beto"]')
            self.pg.wait_for_selector('#op-acesso [data-v="beto"][aria-pressed="true"]')
            self.pg.wait_for_function("() => document.querySelector('#toast').innerText.includes('Beto abre o GerencIA')")  # a escolha aparece no toque; o aviso, depois de salvar
            self.click("#toast .toast-a")
            self.pg.wait_for_selector('#op-acesso [data-v="beto"][aria-pressed="false"]')
            self.assertTrue(self.js("document.documentElement.scrollWidth <= innerWidth"))
            # três nomes: os botões vão até a borda em cada linha (no computador, a grade de três deixava um buraco ao lado do segundo)
            self.pg.wait_for_timeout(250)
            self.assertTrue(self.js("""(() => { const g = document.querySelector('#op-acesso .chips').getBoundingClientRect(), m = {};
              document.querySelectorAll('#op-acesso .chip').forEach(b => { const r = b.getBoundingClientRect(); m[Math.round(r.top)] = Math.max(m[Math.round(r.top)] || 0, r.right); });
              return Object.values(m).every(d => Math.abs(d - g.right) < 1.5); })()"""), width)
            if os.environ.get("GE_FOTOS"):
                self.pg.locator("#op-acesso").screenshot(path=os.path.join(os.environ["GE_FOTOS"], f"acesso-{width}.png"))
            self.click('#op-acesso [data-a="acesso-todos"][data-v="1"]')
            self.pg.wait_for_selector("#op-acesso .chips", state="detached")
            self.click('#op-acesso [data-a="acesso-todos"][data-v=""]')
            self.pg.wait_for_selector("#op-acesso .chips")

    def test_com_a_ia_desligada_as_dicas_nao_falam_dela(self):
        self.open_(self.home(ia=False), ui={"tab": "mais", "maisTela": "config", "maisAba": "opcoes"})
        self.assertEqual(self.options_texts()[0], "No Agora, as categorias acima da média.")

    def test_desligar_as_dicas_tira_do_inicio(self):
        self.open_(self.home(), ui={"tab": "mais", "maisTela": "config", "maisAba": "opcoes"})
        self.go_to("inicio")
        self.assertIn("Restaurantes acima da média", self.text(".card.tips"))
        self.go_to_more("config", "opcoes")
        self.key("dicas")
        self.assertIs(self.data()["ajustes"]["dicas"], False)
        self.assertEqual(self.pg.get_attribute('#op-inicio [data-k="dicas"]', "aria-checked"), "false")
        self.go_to("inicio")
        self.assertEqual(self.account(".card.tips"), 0)
        self.go_to_more("invest")
        self.assertEqual(self.account("#dicas"), 0, "nem o cartão dos Índices")
        self.go_to_more("config", "opcoes")
        self.key("dicas")
        self.go_to("inicio")
        self.assertIn("Restaurantes acima da média", self.text(".card.tips"), "ligada de novo, a dica volta")

    def test_desligar_prever_o_dia_a_dia_tira_a_media_do_fluxo(self):
        self.open_(self.home(), ui={"tab": "caixa", "cxModo": "fluxo"})
        self.assertIn("fixos, parcelas, faturas e dia a dia", self.text("#app .stat-duo"))
        self.assertIn("Dia a dia (média)", self.text("#app .leg"))
        self.assertTrue(self.js("T.flowSeries().some(m => m.prev && m.est > 600)"), "os meses à frente somam a média")
        self.go_to_more("config", "opcoes")
        self.key("prever_dia")
        self.assertIs(self.data()["ajustes"]["prever_dia"], False)
        self.assertEqual(self.pg.get_attribute('#op-caixa [data-k="prever_dia"]', "aria-checked"), "false")
        self.go_to("caixa")
        self.assertIn("fixos, parcelas e faturas já lançados", self.text("#app .stat-duo"))
        self.assertNotIn("Dia a dia (média)", self.text("#app .leg"))
        self.assertTrue(self.js("T.flowSeries().every(m => m.est === 0)"))

    def test_desligar_corrigir_mostra_o_valor_informado(self):
        self.open_(self.home(), ui={"tab": "investimentos"})
        fixed = self.js("T.todayValue(T.S.d.investimentos[0])")
        self.assertGreater(fixed, 10500, "100% do CDI desde maio")
        self.go_to_more("config", "opcoes")
        self.key("corrigir")
        self.assertIs(self.data()["ajustes"]["corrigir"], False)
        self.assertEqual(self.js("document.querySelector('#op-invest .sw').getAttribute('aria-checked')"), "false")
        self.go_to("investimentos")
        self.assertEqual(self.js("document.querySelector('.invest-value').textContent"), "R$ 10.000,00", "o valor informado em maio, sem rendimento")
        self.go_to_more("config")
        self.key("corrigir")
        self.assertAlmostEqual(self.js("T.todayValue(T.S.d.investimentos[0])"), fixed, places=2)


# ---------------------------------------------------------------------------------------------------------------
class TestAssets(SystemScreen):
    """Bens do InventarIA: Atualizar (no card e na janela Bens da casa) e a perda de valor por categoria em Mais › Invest."""

    def setUp(self):
        self.replace_api("bens", "async () => { window.__bens.chamadas.push('bens'); return JSON.parse(JSON.stringify(window.__bens.resp)); }")
        self.replace_api("assetsRefresh", """() => { const b = window.__bens; b.chamadas.push('atualizar'); const r = () => JSON.parse(JSON.stringify(b.resp));
            return b.segura ? new Promise(ok => { b.soltar = () => ok(r()); }) : Promise.resolve(r()); }""")
        self.js("(window.__bens = { chamadas: [], resp: a, segura: false, soltar: null }, true)", NEW_ASSETS)

    def hold(self):
        self.js("(window.__bens.segura = true)")

    def drop(self):
        self.js("(window.__bens.soltar(), true)")
        self.wait()

    def calls(self):
        return self.js("window.__bens.chamadas")

    def test_atualizar_do_inventaria_mostra_procurando_e_depois_o_novo_total(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"}, assets=ASSETS)
        self.assertEqual(self.cleaned("#bens .line-sw span"), "R$ 30.000 em 12 itens do InventarIA no patrimônio.")
        self.hold()
        self.click('#bens [data-a="bens-atualizar"]')
        self.assertEqual(self.cleaned("#bens .status"), "Procurando o InventarIA…")
        self.assertEqual(self.calls(), ["atualizar"], "pede ao InventarIA de novo (sem a cópia de 10 minutos)")
        self.drop()
        self.assertEqual(self.cleaned("#bens .line-sw span"), "R$ 31.500 em 13 itens do InventarIA no patrimônio.")
        self.assertEqual(self.cleaned('#bens [data-a="bens-atualizar"]'), "Atualizar do InventarIA")

    def test_atualizar_dentro_de_bens_da_casa_redesenha_a_janela(self):
        self.open_(base(bancos=BANKS, investimentos=[CDB]), assets=ASSETS)
        self.click('.hl-row[data-a="bens"]')
        self.assertEqual(self.sheet(), "Bens da casa")
        self.assertEqual(self.cleaned("#sheets .stat-duo > div b"), "R$ 30.000")
        self.hold()
        self.click('#sheets [data-a="bens-atualizar"]')
        self.assertEqual(self.cleaned("#sheets .status"), "Procurando o InventarIA…")
        self.drop()
        self.assertEqual((self.sheet(), self.cleaned("#sheets .stat-duo > div b")), ("Bens da casa", "R$ 31.500"))

    def test_inventaria_fora_do_ar_tenta_de_novo(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"}, assets={"ok": False, "motivo": "O InventarIA não respondeu."})
        self.assertEqual(self.cleaned("#bens .status"), "O InventarIA não respondeu.")
        self.click('#bens [data-a="bens-atualizar"]')
        self.assertEqual(self.cleaned('#bens .line-sw span'), "R$ 31.500 em 13 itens do InventarIA no patrimônio.")
        self.assertEqual(self.account("#bens .status"), 0)

    def test_sem_resposta_os_bens_ficam_e_a_tela_diz_o_dia(self):
        """Com o InventarIA fechado, os bens não saem do Patrimônio (caía de R$ 366 mil para R$ 10 mil, sem dizer nada): valem os da última leitura,
        com o dia dela."""
        stale = dict(ASSETS, aviso="O InventarIA não respondeu.", lido_em="2026-11-01T08:00:00")
        self.open_(base(bancos=BANKS, investimentos=[CDB]), assets=stale)
        self.assertIn("30.000", self.cleaned('.hl-row[data-a="bens"]'), "no Agora, como antes")
        self.click('.hl-row[data-a="bens"]')
        self.assertEqual(self.cleaned("#sheets .status"), "O InventarIA não respondeu. Valores de 01/11/2026.")
        self.go_back()
        # o Atualizar sem resposta do próprio app (o celular sem rede, um erro): os que estavam na tela ficam
        self.go_to_more("config", "integracoes")
        self.replace_api("assetsRefresh", "() => Promise.reject(Object.assign(new Error('x'), { semRede: true, curto: 'Sem conexão.' }))")
        self.js("(window.GERENCIA_TESTE.S.bens.lido_em = '2026-11-02T09:00:00', true)")
        self.click('#bens [data-a="bens-atualizar"]')
        self.pg.wait_for_selector("#bens .status")
        self.assertEqual(self.cleaned("#bens .status"), "Sem conexão. Valores de 02/11/2026.")
        self.assertIn("itens do InventarIA no patrimônio.", self.cleaned("#bens .line-sw span"))

    def loss(self, k, text, was_saved=None):
        # digitar e sair do campo num passo só: um redesenho no meio (o que a tela ainda buscava) trocaria o campo, e a
        # mudança iria para o campo de antes, fora da tela (aconteceu no GitHub, que é mais lento); com o valor que deve
        # ficar, espera ele chegar aos dados (lá a gravação e o redesenho depois dela demoram mais)
        # (com a máquina ocupada, o load_assets da mudança de antes redesenha a tela no meio: o campo trocado fica fora dela,
        # e a mudança se perde; então, com o valor que deve ficar, tenta de novo)
        for occasion in range(3):
            self.wait()
            self.pg.locator(f'#perda-bens [data-bens-taxa="{k}"]').evaluate(
                "(e, v) => { e.value = v; e.dispatchEvent(new Event('change', { bubbles: true })); }", text)
            if was_saved is None:
                break
            try:
                self.pg.wait_for_function("([k, v]) => ((window.GERENCIA_TESTE.S.d.ajustes.bens_taxas || {})[k]) === v", arg=[k, was_saved], timeout=2500)
                break
            except Exception:
                if occasion == 2:
                    raise
        self.wait()

    def test_perda_de_valor_lista_as_categorias_pelo_valor(self):
        self.open_(base(investimentos=[CAR, BEACH]), ui={"tab": "mais", "maisTela": "config", "maisAba": "opcoes"}, assets=ASSETS)
        rows = self.js("[...document.querySelectorAll('#perda-bens .assets-tx')].map(l => [l.querySelector('span').innerText.replace(/\\s+/g, ' '), l.querySelector('input').value])")
        self.assertEqual(rows, [["Veículos R$ 40.000", "15"], ["Móveis R$ 26.000", "10"], ["Eletrônicos R$ 14.000", "20"]],
                         "o carro, os móveis (8 mil daqui e 18 mil do InventarIA) e os eletrônicos (2 mil e 12 mil)")

    def test_mudar_a_perda_salva_e_vale_para_os_bens_daqui(self):
        self.open_(base(investimentos=[CAR, BEACH]), ui={"tab": "mais", "maisTela": "config", "maisAba": "opcoes"}, assets=ASSETS)
        self.loss("eletronicos", "25")
        d = self.data()
        self.assertEqual(d["ajustes"]["bens_taxas"], {"eletronicos": 25})
        car, beach = d["investimentos"]
        self.assertEqual([p["taxa"] for p in beach["partes"]], [10, 25], "só a parte de eletrônicos muda")
        self.assertEqual(beach["taxa"], 13, "a taxa do bem é a média das partes, pelo valor: (8000×10 + 2000×25) / 10000")
        self.assertEqual(car["taxa"], 15, "o carro não é eletrônico")
        self.assertEqual(self.wait_for_notice("Perde"), "Perde 25% por ano")
        self.assertIn("bens", self.calls(), "os bens do InventarIA são recalculados")
        self.assertEqual(self.pg.input_value('#perda-bens [data-bens-taxa="eletronicos"]'), "25")
        self.loss("veiculos", "12", was_saved=12)  # com a máquina ocupada, a gravação chega depois
        self.assertEqual(self.data()["investimentos"][0]["taxa"], 12, "um bem de uma categoria só leva a taxa nova")

    def dir_on(self, k):
        return self.text(f'#perda-bens [data-a="bens-dir"][data-k="{k}"].on')

    def test_valoriza_ao_lado_da_perda(self):
        self.open_(base(investimentos=[CAR, BEACH]), ui={"tab": "mais", "maisTela": "config", "maisAba": "opcoes"}, assets=ASSETS)
        self.assertEqual(self.text("#perda-bens h2"), "Valor dos bens por ano")
        self.assertEqual(self.js("[...document.querySelectorAll('#perda-bens .tx-right')].map(g => [...g.querySelectorAll('button')].map(b => b.textContent))"),
                         [["Perde", "Valoriza"]] * 3, "cada categoria: Perde ou Valoriza")
        self.assertEqual(self.dir_on("moveis"), "Perde", "de costume, perde")
        wid = self.js("[...document.querySelectorAll('#perda-bens .tx-right button')].map(b => Math.round(b.getBoundingClientRect().width))")
        self.assertEqual(len(set(wid)), 1, f"os dois botões do mesmo tamanho ({wid})")
        self.click('#perda-bens [data-a="bens-dir"][data-k="moveis"][data-v="-1"]')
        self.wait()
        self.assertEqual(self.data()["ajustes"]["bens_taxas"]["moveis"], -10, "Valoriza: a mesma %, agora valorizando")
        self.assertEqual(self.data()["investimentos"][1]["partes"][0]["taxa"], -10, "e vale para os bens daqui")
        self.assertEqual(self.wait_for_notice("Valoriza"), "Valoriza 10% por ano")
        self.assertEqual((self.dir_on("moveis"), self.pg.input_value('#perda-bens [data-bens-taxa="moveis"]')), ("Valoriza", "10"))
        self.loss("moveis", "3", -3)
        self.assertEqual(self.data()["ajustes"]["bens_taxas"]["moveis"], -3, "com Valoriza marcado, a % digitada valoriza")
        self.click('#perda-bens [data-a="bens-dir"][data-k="moveis"][data-v="1"]')
        self.wait()
        self.assertEqual(self.data()["ajustes"]["bens_taxas"]["moveis"], 3, "Perde de novo")

    def test_the_chosen_direction_stays_at_zero_percent(self):
        """Com 0%, o número não guarda o sinal: o Valoriza escolhido continua marcado quando a tela é desenhada de novo e vale para a % seguinte."""
        self.open_(base(investimentos=[CAR, BEACH]), ui={"tab": "mais", "maisTela": "config", "maisAba": "opcoes"}, assets=ASSETS)
        self.loss("moveis", "0", 0)
        self.assertEqual(self.dir_on("moveis"), "Perde")
        self.click('#perda-bens [data-a="bens-dir"][data-k="moveis"][data-v="-1"]')
        self.js("(T.render(), true)")
        self.assertEqual((self.dir_on("moveis"), self.dir_on("veiculos")), ("Valoriza", "Perde"))
        self.assertEqual(self.pg.get_attribute('#perda-bens [data-bens-taxa="moveis"]', "aria-label"), "Valorização por ano de Móveis, em %")
        self.loss("moveis", "4", -4)
        self.assertEqual(self.dir_on("moveis"), "Valoriza")

    def test_bens_que_valorizam_dizem_quanto_ganham(self):
        self.open_(base(investimentos=[CAR]), assets={**ASSETS, "perde_ano": -900})
        self.assertEqual(self.text('#app .hl-row[data-a="bens"]').split("\n")[-1], "valorizam ≈ R$ 900/ano", "no Início")
        self.open_(base(investimentos=[CAR]), assets={**ASSETS, "perde_ano": 0})
        self.assertEqual(self.text('#app .hl-row[data-a="bens"]').split("\n")[-1], "mantêm o valor")

    def test_perda_fica_entre_menos_50_e_100(self):
        self.open_(base(investimentos=[BEACH]), ui={"tab": "mais", "maisTela": "config", "maisAba": "opcoes"}, assets=ASSETS)
        # um número negativo digitado também vale: vira Valoriza, e o campo mostra a % sem sinal
        for typed, was_saved, was_shown in [("150", 100, "100"), ("-80", -50, "50"), ("abc", 0, "0"), ("−5", -5, "5"), ("7,5", -7.5, "7,5")]:  # com Valoriza marcado, a % digitada valoriza
            with self.subTest(typed):
                self.loss("moveis", typed, was_saved)
                self.assertEqual(self.data()["ajustes"]["bens_taxas"]["moveis"], was_saved)
                self.assertEqual(self.data()["investimentos"][0]["partes"][0]["taxa"], was_saved)
                self.assertEqual(self.pg.input_value('#perda-bens [data-bens-taxa="moveis"]'), was_shown)


# ---------------------------------------------------------------------------------------------------------------
class TestForms(SystemScreen):
    """Casos do formulário de lançamento e da leitura por IA que dependem de tempo, foco e arquivos."""

    def new_expense(self):
        self.go_to("caixa")
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.sheet(), "Nova despesa")

    def help_installments(self):
        return self.js("(e => e ? e.textContent.trim() : null)(document.querySelector('#sheets [data-lf=\"vezes\"]').closest('.duo').querySelector('.help-text'))")

    def test_vezes_do_parcelado_redesenha_depois_sem_perder_o_foco(self):
        self.open_(base(bancos=BANKS))
        self.new_expense()
        self.type_in("#lf-value", "100000")
        self.click('#sheets [data-a="lf-set"][data-k="repete"][data-v="parcelado"]')
        self.assertEqual(self.help_installments(), "10x de R$ 100,00")
        self.type_in('#sheets [data-lf="vezes"]', "4")
        self.assertEqual(self.help_installments(), "10x de R$ 100,00", "enquanto digita, a janela não se redesenha")
        self.pg.wait_for_function("document.querySelector('#sheets [data-lf=\"vezes\"]').closest('.duo').querySelector('.help-text').textContent.includes('4x')")
        self.assertEqual(self.help_installments(), "4x de R$ 250,00")
        self.assertEqual(self.js("[document.activeElement.dataset.lf, document.activeElement.selectionStart]"), ["vezes", 1], "o cursor continua no campo")

    def test_data_futura_vira_a_pagar_depois_de_digitar(self):
        self.open_(base(bancos=BANKS))
        self.new_expense()
        self.assertEqual(self.cleaned('#sheets [data-a="lf-pago"].on'), "Pago")
        self.click('#sheets [data-dc="lf-data"] [data-a="dc-cal"]')
        self.click('#sheets [data-dc="lf-data"] .cal-d[data-v="2026-11-20"]')
        self.pg.wait_for_function("document.querySelector('#sheets [data-a=\"lf-pago\"].on').textContent === 'A pagar'")
        self.assertEqual(self.js("document.activeElement.closest('[data-dc]')?.dataset.dc"), "lf-data", "o foco volta para a data")

    def test_observacao_abre_e_e_salva(self):
        self.open_(base(bancos=BANKS))
        self.new_expense()
        self.assertEqual(self.account('#sheets [data-lf="obs"]'), 0, "fechada no começo")
        self.click('#sheets [data-a="lf-obs"]')
        self.fill_in('#sheets [data-lf="obs"]', "Dividido com o Beto")
        self.click('#sheets [data-a="lf-obs"]')
        self.assertEqual(self.account('#sheets [data-lf="obs"]'), 0)
        self.click('#sheets [data-a="lf-obs"]')
        self.assertEqual(self.pg.input_value('#sheets [data-lf="obs"]'), "Dividido com o Beto", "fechar não apaga")
        self.type_in("#lf-value", "4500")
        self.click('#sheets [data-a="lf-salvar"]:not([data-mais])')
        self.assertIsNone(self.sheet())
        self.assertEqual(self.data()["lancamentos"][0]["obs"], "Dividido com o Beto")

    def test_salvar_e_lancar_outro_limpa_e_continua_na_janela(self):
        self.open_(base(bancos=BANKS))
        self.new_expense()
        self.type_in("#lf-value", "4500")
        self.fill_in("#lf-desc", "Mercado")
        self.click('#sheets [data-a="lf-set"][data-k="categoria"][data-v="c-mercado"]')
        self.click('#sheets [data-a="lf-conta"][data-v="k-verde"]')
        self.click('#sheets [data-a="lf-obs"]')
        self.fill_in('#sheets [data-lf="obs"]', "Feira de domingo")
        self.click('#sheets [data-a="lf-salvar"][data-mais="1"]')
        self.assertEqual(self.wait_for_notice("Lançado"), "Lançado")
        self.assertEqual(self.sheet(), "Nova despesa", "a janela continua aberta")
        self.assertEqual((self.pg.input_value("#lf-value"), self.pg.input_value("#lf-desc"), self.account('#sheets [data-lf="obs"]')), ("", "", 0),
                         "valor, descrição e observação limpos")
        self.assertEqual(self.js("document.activeElement.id"), "lf-desc", "1.192.0: o nome é o primeiro campo, pronto para o próximo lançamento")
        self.assertEqual(self.cleaned('#sheets [data-a="lf-conta"].on'), "Banco Verde · Ana", "a conta continua")
        self.type_in("#lf-value", "1200")
        self.fill_in("#lf-desc", "Padaria")
        self.click('#sheets [data-a="lf-salvar"]:not([data-mais])')
        self.assertIsNone(self.sheet())
        ls = self.data()["lancamentos"]
        self.assertEqual([(l["descricao"], l["valor"], l["conta"], l["categoria"], l["obs"]) for l in ls],
                         [("Mercado", 45, "k-verde", "c-mercado", "Feira de domingo"), ("Padaria", 12, "k-verde", "c-mercado", "")])

    def test_mudar_o_aporte_abre_o_aporte_fixo_do_proximo_mes(self):
        self.open_(base(bancos=BANKS, investimentos=[CDB], recorrencias=[CONTRIBUTION]), ui={"tab": "investimentos"})
        self.assertEqual(self.cleaned('#app [data-a="aporte-ajustar"]'), "Mudar o aporte")
        self.click('#app [data-a="aporte-ajustar"]')
        self.assertEqual(self.sheet(), "Aporte")
        self.assertEqual(self.js("[T.LF.recorrencia, T.LF.competencia, T.LF.valor]"), ["r-apo", "2026-12", 800])
        self.assertIn("Aporte nos seus investimentos, todo dia 10. Valor de cada mês: R$ 800,00. Entra no aporte por mês da projeção, na aba Invest.", _cleaned(self.sheet_text()))

    def test_o_aporte_de_uma_vez_por_ano_diz_o_valor_de_cada_vez(self):
        yearly = dict(CONTRIBUTION, id="r-apo2", descricao="Aporte do décimo terceiro", valor=2400, freq="anual", inicio="2026-12", dia=20)
        self.open_(base(bancos=BANKS, investimentos=[CDB], recorrencias=[yearly]), ui={"tab": "mais", "maisTela": "caixa"})
        self.click('#fixos-ano [data-id="r-apo2"]')
        self.assertIn("Valor de cada vez: R$ 2.400,00. Entra no aporte por mês da projeção, na aba Invest.", _cleaned(self.sheet_text()))

    def test_ver_os_aportes_leva_aos_fixos(self):
        other = dict(CONTRIBUTION, id="r-apo2", descricao="Aporte do décimo terceiro", valor=2400, freq="anual", inicio="2026-12", dia=20)
        self.open_(base(bancos=BANKS, investimentos=[CDB], recorrencias=[CONTRIBUTION, other]), ui={"tab": "investimentos"})
        self.assertEqual(self.cleaned('#app [data-a="aporte-ajustar"]'), "Ver os aportes")
        self.click('#app [data-a="aporte-ajustar"]')
        self.assertIsNone(self.sheet())
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.maisTela]"), ["mais", "caixa"], "abre Mais › Caixa, nos fixos")
        self.assertIn("Aporte mensal", self.text("#fixos"))
        # O de uma vez por ano fica no cartão dele
        self.assertIn("Aporte do décimo terceiro", self.text("#fixos-ano"))

    def test_trocar_o_modo_do_desconto_converte_o_valor(self):
        # obs. nenhum botão da tela chama lf-desc-modo hoje (os impostos são sempre em %); a função segue no app
        self.open_(base(bancos=BANKS))
        r = self.js("""(() => {
          T.openEntry(null, { tipo: 'receita' });
          Object.assign(T.LF, { valor: 5000, descAberto: true, descontos: [{ id: 'd1', descricao: 'INSS', modo: 'fixo', valor: 550, base: '', categoria: 'c-impostos' }] });
          const v = () => [T.LF.descontos[0].modo, T.LF.descontos[0].valor];
          const out = [];
          T.switchDiscountMode(0, 'pct'); out.push(v());
          T.switchDiscountMode(0, 'pct'); out.push(v());
          T.switchDiscountMode(0, 'fixo'); out.push(v());
          T.LF.valor = 0; T.switchDiscountMode(0, 'pct'); out.push(v());
          T.switchDiscountMode(7, 'fixo');
          return out;
        })()""")
        self.assertEqual(r, [["pct", 11], ["pct", 11], ["fixo", 550], ["pct", 0]], "550 de 5.000 = 11%; sem bruto, 0%; um desconto que não existe é ignorado")

    def open_salary(self, entries=()):
        self.open_(base(bancos=BANKS, recorrencias=[SALARY, PLAN_DATA], lancamentos=list(entries)), ui={"tab": "caixa"})
        self.click('#app [data-id="v:r-sal:2026-11"]')
        self.assertEqual(self.sheet(), "Recebimento")

    def summary(self):
        return self.js("[...document.querySelectorAll('#lf-desc-result > div')].map(d => d.querySelector('b').textContent)")

    def enabled(self):
        return [_cleaned(t) for t in self.texts("#sheets .link-l")]

    def test_plano_ligado_aparece_no_salario_fixo_e_desconta_do_liquido(self):
        self.open_salary()
        self.assertEqual(self.enabled(), ["Plano de saúde − R$ 250,00"])
        self.assertEqual(self.summary(), ["R$ 5.000,00", "− R$ 800,00", "R$ 4.200,00"], "INSS 550 e plano 250")

    def test_plano_com_outro_valor_neste_mes_usa_o_do_mes(self):
        month = {"id": "l-plano-nov", "tipo": "despesa", "descricao": "Plano de saúde", "valor": 280, "data": "2026-11-05", "recorrencia": "r-plano",
               "competencia": "2026-11", "categoria": "c-saude", "vinculo": "r-sal", "pago": False}
        self.open_salary([month])
        self.assertEqual(self.enabled(), ["Plano de saúde − R$ 280,00"])
        self.assertEqual(self.summary()[2], "R$ 4.170,00")

    def test_plano_pulado_neste_mes_nao_desconta(self):
        was_skipped = {"id": "l-plano-nov", "tipo": "despesa", "descricao": "Plano de saúde", "valor": 250, "data": "2026-11-05", "recorrencia": "r-plano",
                  "competencia": "2026-11", "categoria": "c-saude", "vinculo": "r-sal", "pago": False, "pulado": True}
        self.open_salary([was_skipped])
        self.assertEqual(self.enabled(), [])
        self.assertEqual(self.summary()[2], "R$ 4.450,00")

    def read_receipt(self, payslip):
        self.replace_api("aiRead", "async c => { window.__recibo = c; return { holerite: " + json.dumps(payslip) + ", entidade: 'ai_task.ia_da_casa' }; }")
        self.gallery('#sheets [data-a="lf-ler-recibo"]').set_files({"name": "recibo-novembro.pdf", "mimeType": "application/pdf", "buffer": PDF})
        self.wait_for_notice("Recibo lido")
        self.wait()

    def november_plan(self):
        return [(l["valor"], l.get("pulado", False)) for l in self.data()["lancamentos"] if l.get("recorrencia") == "r-plano" and l.get("competencia") == "2026-11"]

    def test_recibo_com_plano_de_outro_valor_lanca_so_neste_mes(self):
        self.open_salary()
        self.read_receipt(PAYSLIP)
        self.assertEqual(self.js("[window.__recibo.modo, window.__recibo.anexo.b64.startsWith('data:application/pdf')]"), ["holerite", True])
        self.assertEqual(self.enabled(), ["Plano de saúde · valor do recibo neste mês − R$ 300,00"])
        self.assertEqual(self.cleaned("#sheets .desc-confirm"), "Confere com o líquido do recibo: R$ 3.850,00.")
        self.click('#sheets [data-a="lf-salvar"][data-v="este"]')
        self.assertIsNone(self.sheet())
        self.assertEqual(self.november_plan(), [(300, False)], "o plano de novembro com o valor do recibo")
        d = self.data()
        self.assertEqual(next(r for r in d["recorrencias"] if r["id"] == "r-plano")["valor"], 250, "o fixo continua 250 nos outros meses")
        salt = next(l for l in d["lancamentos"] if l.get("recorrencia") == "r-sal")
        self.assertEqual([(x["descricao"], x["modo"], x["valor"]) for x in salt["descontos"]], [("INSS", "pct", 11), ("Imposto de renda", "pct", 6)])

    def test_recibo_atualiza_o_plano_ja_lancado_no_mes(self):
        month = {"id": "l-plano-nov", "tipo": "despesa", "descricao": "Plano de saúde", "valor": 250, "data": "2026-11-05", "recorrencia": "r-plano",
               "competencia": "2026-11", "categoria": "c-saude", "vinculo": "r-sal", "pago": False}
        self.open_salary([month])
        self.read_receipt(PAYSLIP)
        self.click('#sheets [data-a="lf-salvar"][data-v="este"]')
        self.assertEqual(self.november_plan(), [(300, False)], "o mesmo lançamento, com o valor novo (sem repetir)")

    def test_recibo_com_o_mesmo_valor_nao_mexe_no_plano(self):
        self.open_salary()
        is_equal = dict(PAYSLIP, debitos=PAYSLIP["debitos"][:2] + [{"descricao": "Plano de saúde", "valor": 250, "tipo": "saude"}], total_debitos=1100, liquido=3900)
        self.read_receipt(is_equal)
        self.click('#sheets [data-a="lf-salvar"][data-v="este"]')
        self.assertEqual(self.november_plan(), [], "nada novo: o fixo de 250 já vale")

    # (era bug)
    def test_recibo_com_o_plano_pulado_no_mes_volta_a_lancar_o_plano(self):
        # BUG: com o plano pulado em novembro, o recibo lido mostra o plano como "nova despesa fixa ligada" e o desconta do líquido
        # (confere com o recibo), mas ao salvar o app só muda o valor do lançamento pulado: ele continua pulado e não entra no caixa,
        # e nenhuma despesa nova é criada. O caixa de novembro não bate com o recibo.
        was_skipped = {"id": "l-plano-nov", "tipo": "despesa", "descricao": "Plano de saúde", "valor": 250, "data": "2026-11-05", "recorrencia": "r-plano",
                  "competencia": "2026-11", "categoria": "c-saude", "vinculo": "r-sal", "pago": False, "pulado": True}
        self.open_salary([was_skipped])
        self.read_receipt(PAYSLIP)
        self.assertEqual(self.cleaned("#sheets .desc-confirm"), "Confere com o líquido do recibo: R$ 3.850,00.")
        self.click('#sheets [data-a="lf-salvar"][data-v="este"]')
        self.assertEqual(self.november_plan(), [(300, False)], "o plano de 300 entra em novembro")

    def read_with_ai(self, items):
        self.replace_api("aiRead", "async c => ({ lancamentos: " + json.dumps(items) + ", investimentos: [], entidade: 'ai_task.ia_da_casa' })")
        self.click('#nav [data-a="novo"]')
        self.click('#sheets .op[data-a="ia"]')

    def test_lancar_todos_no_cartao_de_credito(self):
        self.open_(base(bancos=BANKS))
        pix = dict(GROCERY_ENTRY, tipo="receita", descricao="Pix do Beto", valor=150, categoria="c-reembolso")
        self.read_with_ai([GROCERY_ENTRY, pix])
        self.fill_in("#ia-txt", "gastei 45 no mercado e o Beto mandou 150")
        self.click('#sheets [data-a="ia-ler"]')
        self.pg.wait_for_function("window.GERENCIA_TESTE.AIS.etapa === 'revisao'")
        self.wait()
        self.click('#sheets [data-a="iac-conta"][data-v="k-verde"]')
        self.assertEqual(self.account('#sheets [data-a="iac-cartao"]'), 0, "conta sem cartão: sem a escolha")
        self.click('#sheets [data-a="iac-conta"][data-v="k-ana"]')
        self.click('#sheets [data-a="iac-cartao"][data-v="1"]')
        self.assertEqual(self.js("T.AIS.itens.map(i => [i.descricao, i.noCartao])"), [["Mercado", True], ["Pix do Beto", False]], "só o gasto vai para o cartão")
        self.assertIn("na fatura", self.text("#sheets .ai-item"))
        self.assertEqual(self.cleaned('#sheets [data-a="iac-cartao"].on'), "Cartão de crédito")
        self.click('#sheets [data-a="iac-cartao"][data-v=""]')
        self.assertEqual(self.js("T.AIS.itens.map(i => i.noCartao)"), [False, False])
        self.click('#sheets [data-a="iac-cartao"][data-v="1"]')
        self.click('#sheets [data-a="ia-salvar"]')
        self.pg.wait_for_function("!window.GERENCIA_TESTE.AIS")
        self.wait()
        self.assertEqual([(l["descricao"], l["conta"], l["cartao"]) for l in self.data()["lancamentos"]],
                         [("Mercado", "k-ana", True), ("Pix do Beto", "k-ana", False)])

    def test_tirar_o_arquivo_da_leitura(self):
        self.open_(base(bancos=BANKS))
        self.read_with_ai([GROCERY_ENTRY])
        self.gallery('#sheets [data-a="ia-arq"]').set_files({"name": "fatura-azul.pdf", "mimeType": "application/pdf", "buffer": PDF})
        self.pg.wait_for_function("window.GERENCIA_TESTE.AIS.arquivo")
        self.wait()
        self.assertEqual(self.cleaned("#sheets .ai-prev b"), "fatura-azul.pdf")
        self.assertFalse(self.pg.locator('#sheets [data-a="ia-ler"]').is_disabled())
        self.click('#sheets [data-a="ia-arq-rm"]')
        self.assertEqual((self.js("T.AIS.arquivo"), self.account("#sheets .ai-prev")), (None, 0))
        self.assertTrue(self.pg.locator('#sheets [data-a="ia-ler"]').is_disabled(), "sem arquivo nem texto, não há o que ler")
        self.assertEqual(self.account('#sheets [data-a="ia-arq"]'), 1, "o botão de escolher volta")


# ---------------------------------------------------------------------------------------------------------------
class TestCornerCases(SystemScreen):
    """Pequenas coisas: datas da última verificação, dicas sendo conferidas, sugestões de banco, relatório na prévia."""

    def test_quando_foi_a_ultima_verificacao(self):
        self.open_(base())
        r = self.js("['2026-11-02T09:15:00-03:00', '2026-11-01T21:05:00-03:00', '2026-10-28T14:20:00-03:00', '2025-12-30T08:00:00-03:00', 'ontem'].map(T.longWhen)")
        self.assertEqual(r, ["hoje às 09:15", "ontem às 21:05", "28/10 às 14:20", "30/12/2025 às 08:00", ""])

    def test_imposto_do_recibo_vira_porcentagem_redonda_quando_bate(self):
        self.open_(base())
        r = self.js("[[550, 5000], [300, 5000], [123.45, 5000], [1000, 3333.33], [0, 5000], [100, 0]].map(([v, b]) => T.pctOfGross(v, b))")
        self.assertEqual(r, [11, 6, 2.469, 30, 0, 0], "uma casa quando reproduz o valor (30% de 3.333,33 dá 1.000,00 nos centavos); "
                                                      "senão até 4 casas; sem bruto ou sem valor, 0")

    def test_navegador_sem_camera_explica_e_oferece_escolher_a_foto(self):
        self.open_(base(bancos=BANKS))
        self.click('#nav [data-a="novo"]')
        self.click('#sheets .op[data-a="ia"]')
        self.js("(Object.defineProperty(navigator, 'mediaDevices', { value: undefined, configurable: true }), true)")
        self.addCleanup(lambda: self.js("(delete navigator.mediaDevices, true)"))
        self.click('#sheets [data-a="ia-cam"]')
        self.assertEqual(self.cleaned("#camera .cam-msg p"), "Este navegador não deixa usar a câmera aqui. Dá para tirar a foto pelo celular e escolher.",
                         "com https mas sem a câmera no navegador")
        self.assertEqual(self.cleaned('#camera [data-a="cam-galeria"]'), "Tirar ou escolher foto")
        self.js("(T.closeCamera(true), true)")

    def test_dicas_mostram_a_ultima_verificacao(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "invest"})
        self.js("(T.S.dicas = { dicas: [], assinaturas: [], conferindo: false, catalogo: ['Spotify'], atualizado: '2026-11-01T21:05:00-03:00' }, T.render(), true)")
        self.assertEqual(self.cleaned("#dicas .tip-when"), "Última verificação: ontem às 21:05.")

    def test_dicas_sendo_conferidas_aparecem_no_inicio(self):
        light_power = {"id": "l-luz", "tipo": "despesa", "descricao": "Luz", "valor": 180, "data": "2026-11-01", "pago": True, "categoria": "c-contas"}
        self.open_(base(bancos=BANKS, lancamentos=[light_power]))
        self.js("(T.S.dicas = { dicas: [], assinaturas: [{ chave: 'r:x', status: 'conferindo', nome: 'Spotify', descricao: 'Spotify', valor: 23.9 }], conferindo: true }, T.render(), true)")
        self.assertEqual(self.cleaned(".card.tips .tip-confirm"), "Conferindo os preços das suas assinaturas nas páginas oficiais…")

    def test_os_bancos_comuns_ficam_no_novo_banco(self):
        """Os bancos sugeridos saíram do Mais › Bancos; no Novo banco, embaixo do Nome, um toque põe o nome."""
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "bancos"})
        self.assertEqual(self.account('#app .chip[data-a="b-sug"], #app [data-a="bank-sug"], #app [data-fold="bancos-sug"]'), 0, "fora da tela")
        self.assertNotIn("Toque para cadastrar", self.screen())
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.sheet(), "Novo banco")
        sug = self.js("[...document.querySelectorAll('#sheets [data-a=\"b-sug\"]')].map(b => b.textContent)")
        self.assertEqual(sug[:3], ["Nubank", "Itaú", "Bradesco"])
        self.assertLessEqual(len(sug), 10)
        self.assertEqual(self.account('#sheets [data-a="b-sug"] .ic-s'), len(sug), "cada um com o ícone")
        self.assertTrue(self.js("document.querySelector('#b-name').compareDocumentPosition(document.querySelector('#sheets .bank-sug')) & Node.DOCUMENT_POSITION_FOLLOWING"),
                        "embaixo do Nome")
        self.click('#sheets [data-a="b-sug"][data-v="Itaú"]')
        self.assertEqual((self.sheet(), self.pg.input_value("#b-name")), ("Novo banco", "Itaú"))
        self.assertEqual(self.texts('#sheets [data-a="b-sug"].on'), ["Itaú"])
        self.assertIn("341", self.text("#sheets .bank-code"), "com o código do banco")
        self.click('#sheets [data-a="b-salvar"]:not([data-mais])')
        self.assertIn("Itaú", [b["nome"] for b in self.data()["bancos"]])
        self.click('#app [data-a="banco"]:has-text("Itaú")')
        self.assertEqual(self.account('#sheets .bank-sug'), 0, "no Editar banco, nada de sugestões")

    def test_adicionar_recebimento_e_lancar_um_fixo(self):
        self.open_(base(bancos=BANKS))
        self.click('#nav [data-a="novo"]')
        self.click('#sheets [data-a="lanc-novo"][data-v="receita"]')
        self.assertEqual((self.sheet(), self.js("T.LF.tipo")), ("Novo recebimento", "receita"))
        self.go_back()
        self.go_to_more("caixa")
        self.assertIn("Ao lançar, escolha Repetir: Todo mês, Todo ano ou Outro.", self.text("#fixos"), "sem fixos, o card explica")
        self.click('#fixos [data-a="fixo-novo"]')  # O Novo fixo, em laranja
        self.assertEqual((self.js("T.LF.tipo"), self.js("T.LF.repete")), ("despesa", "mensal"))

    def test_tirar_uma_pessoa_do_banco(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "bancos"})
        self.click('#bancos [data-a="banco"][data-id="b-azul"]')
        self.assertEqual(self.account('#sheets [data-a="bc-rm"]'), 2)
        self.click('#sheets [data-a="bc-rm"][data-i="1"]')
        self.assertEqual(self.account('#sheets [data-a="bc-rm"]'), 0, "com uma pessoa só, não dá para tirar")
        self.click('#sheets [data-a="b-salvar"]:not([data-mais])')
        self.assertIsNone(self.sheet())
        self.assertEqual([c["pessoa"] for c in self.data()["bancos"][0]["contas"]], ["Ana"], "o Beto saiu do Banco Azul")

    def test_observacao_do_investimento_abre_e_guarda_o_texto(self):
        self.open_(base(bancos=BANKS, investimentos=[RESERVE]), ui={"tab": "investimentos"})
        self.click('#app [data-a="inv"][data-id="res-verde"]')
        self.assertEqual(self.account('#sheets [data-f="obs"]'), 0)
        self.click('#sheets [data-a="f-obs"]')
        self.fill_in('#sheets [data-f="obs"]', "Reserva de emergência da casa")
        self.click('#sheets [data-a="f-salvar"]:not([data-mais])')
        self.assertIsNone(self.sheet())
        self.assertEqual(self.data()["investimentos"][0]["obs"], "Reserva de emergência da casa")

    def test_relatorio_e_arquivos_na_previa_explicam(self):
        self.open_(base(), ui={"tab": "mais"})
        self.click('#app .menu-row[data-v="relatorio"]')
        # A tela do relatório, que na prévia explica
        self.assertEqual(self.js("document.getElementById('report-body').shadowRoot.textContent.trim()"), "Na prévia, o relatório não abre.")
        self.go_to_more("config", "dados")
        self.assertEqual(self.account('#exportar [data-a="relatorio"]'), 0, "o relatório saiu de Exportar: tem a sua linha no menu")
        self.click('#exportar [data-a="demo-arq"]')
        self.assertEqual(self.wait_for_notice("arquivos"), "Na prévia os arquivos não são baixados.")


class TestNoConnection1192(ServerScreen):
    """O pedido que não chega ao servidor diz o que houve, em português, com onde tocar, e o que falhou se refaz sozinho quando a conexão volta.
    (Antes, «Não consegui salvar. Failed to fetch».)"""
    WITHOUT = "Sem conexão com o Home Assistant. Tente de novo."

    def fall(self, yes=True):
        self.js("(a ? (window.__srv.resp['*'] = { cai: true }) : delete window.__srv.resp['*'], true)", yes)

    def test_gravar_sem_rede(self):
        self.open_(base())
        self.fall()
        self.js("(T.persist(d => { d.ajustes.cor = 'coral'; }, 'Salvo'), true)")
        self.assertEqual(self.wait_for_notice("conexão"), self.WITHOUT, "sem o «Não consegui salvar.» antes e sem inglês")
        self.assertNotEqual(self.js("T.S.d.ajustes.cor"), "coral", "o que não gravou não fica na tela")
        self.fall(False)
        self.js("(T.persist(d => { d.ajustes.cor = 'coral'; }, 'Salvo'), true)")
        self.assertEqual(self.wait_for_notice("Salvo"), "Salvo")

    def test_a_mesma_frase_em_cada_pedido(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.fall()
        for call in ("T.api.state()", "T.api.save({ rev: 1 })", "T.api.importar(new File(['{}'], 'x.json'))", "T.api.chatSend({ texto: 'oi' })"):
            self.assertEqual(self.js(f"{call}.then(() => null, e => [e.message, e.semRede])"), [self.WITHOUT, True], call)
        self.click('#backup [data-a="backup"]')
        self.assertEqual(self.wait_for_notice("conexão"), self.WITHOUT)

    EVERYTHING = {"ia": True, "email": True, "email_aviso": True, "correria": True, "dicas": True, "dicas_aviso": True, "op_aviso": True, "energia": True, "promos": True, "bens": True}
    # o que a casa responde quando a conexão volta (o resto é o do servidor de mentira)
    RETURN = {"GET api/oportunidades": {"titulos": [], "ofertas": [], "paginas": [], "tesouro": {"dia": "2026-11-02", "em": "2026-11-02T08:00:00-03:00"}, "conferindo": False},
             "GET api/dicas": {"dicas": [], "assinaturas": [], "conferindo": False, "catalogo": ["Claude"], "atualizado": "2026-11-02T08:00:00-03:00"},
             "GET api/promocoes": {"ligado": True, "conferindo": False, "promocoes": [], "servicos": [], "atualizado": "2026-11-02T08:00:00-03:00"},
             "GET api/emails": {"contas": [], "itens": [], "conectada": True, "procura": {}}, "GET api/memoria-ia": {"lista": []}, "GET api/cotacoes": {"tem": False, "fim": "", "papeis": 0}, "GET api/senhas": {"senhas": []},
             "GET api/energia": {"disponivel": True, "ligado": False, "fixo": "", "sensor": "", "medidores": [], "preco": 0, "extra": 0, "onde": "", "ultimo": None, "erro": ""},
             "GET api/avisos/pessoas": {"pessoas": [{"id": "ana", "nome": "Ana", "eu": True, "celular": True}]}}
    FIELDS = ["ia", "voz", "uso", "mem", "memPedida", "emails", "senhas", "energia", "cotacoes", "oport", "promos", "dicas", "avisoPessoas", "backups"]

    def back_to_network(self):
        self.fall(False)
        for route, body in self.RETURN.items():
            self.answer(route, 200, body)
        self.js("(window.dispatchEvent(new Event('online')), true)")

    def tearDown(self):
        self.js("(window.__srv.resp = {}, T.MISSING && T.MISSING.clear(), true)")
        super().tearDown()

    def test_cada_cartao_diz_o_que_houve_e_se_completa_na_volta(self):
        """Antes, uns diziam o que não era verdade («Nenhuma senha cadastrada.», «0 ofertas»), outros ficavam em Carregando… até recarregar o app."""
        self.open_(base(bancos=BANKS, investimentos=[CDB], ajustes=self.EVERYTHING))
        fakes = ("Nenhuma senha", "Só dentro do Home Assistant", "Sem dados de uso", "0 ofertas", "Carregando", "Verificando", "Procurando as", "Chave da brapi", "Como configurar")
        for screen, tab, card_list in (("invest", "", ("#oportunidades", "#dicas")), ("beneficios", "", ("#promocoes",)), ("config", "opcoes", ("#op-dicas",)),
                                   ("config", "integracoes", ("#ia", "#falar", "#memoria-ia", "#email", "#cotacoes", "#energia", "#senhas-pdf", "#uso-ia"))):
            with self.subTest(tela=screen, aba=tab):
                self.fall()
                self.js("(a[2].forEach(k => { delete T.S[k]; }), Object.assign(T.S.ui, { tab: 'mais', maisTela: a[0], maisAba: a[1] }), T.loadTips(), T.loadVoice(), T.render(), true)",
                        [screen, tab, self.FIELDS])
                for c in card_list:
                    self.pg.wait_for_function("c => (document.querySelector(c)?.textContent || '').includes('Sem conexão com o Home Assistant.')", arg=c)
                    t = self.text(c)
                    self.assertEqual([x for x in fakes if x in t], [], c)
                    self.assertEqual(len([b for b in self.texts(c + " button.out") if b in ("Tentar de novo", "Verificar de novo")]), 1, c)
                self.back_to_network()
                for c in card_list:
                    self.pg.wait_for_function("c => !/Sem conexão|Tentar de novo|Carregando|Verificando a/.test(document.querySelector(c).textContent)", arg=c)
                self.js("(window.__srv.resp = {}, true)")

    def test_a_conversa_se_completa_na_volta(self):
        """Aberta sem conexão, a Conversa parecia nova, e a frase ficava ali depois da volta."""
        self.open_(base(ajustes={"ia": True}))
        self.fall()
        self.js("(T.openChat(), true)")
        self.pg.wait_for_selector('#sheets [data-a="falta-de-novo"]')
        self.assertIn("Sem conexão com o Home Assistant.", self.text("#sheets .empty-text"))
        self.assertNotIn("Pergunte sobre o que está na tela", self.text("#sheets"), "sem parecer uma conversa nova")
        self.fall(False)
        self.answer("GET api/chat", 200, {"mensagens": [{"id": "m1", "papel": "eu", "texto": "oi"}, {"id": "m2", "papel": "ia", "texto": "Olá, Ana!"}]})
        self.js("(window.dispatchEvent(new Event('online')), true)")
        self.pg.wait_for_selector("#sheets .ch-msg.ai-mark")
        self.assertEqual((self.account("#sheets .ch-msg"), self.account("#sheets .empty-text")), (2, 0))
        # fechada sem conexão: nada fica para pedir depois
        self.js("(T.closeSheet(true), delete window.__srv.resp['GET api/chat'], true)")
        self.fall()
        self.js("(T.openChat(), true)")
        self.pg.wait_for_selector('#sheets [data-a="falta-de-novo"]')
        self.js("(T.closeSheet(true), true)")
        self.assertEqual(self.js("[T.MISSING.has('chat'), T.NO_NETWORK.fazer.has('chat')]"), [False, False])

    LOSES = """n => { const f = window.fetch; window.__perde = n;
      window.fetch = async (u, o) => { const r = await f(u, o); if (String(u).endsWith('api/chat') && o && o.method === 'POST' && window.__perde-- > 0) throw new TypeError('Failed to fetch'); return r; };
      return true; }"""

    def sent_list(self):
        return self.js("window.__srv.pedidos.filter(p => p.rota === 'api/chat' && p.metodo === 'POST').map(p => [p.corpo.texto, p.corpo.pedido])")

    def test_a_resposta_da_conversa_que_se_perde_no_caminho(self):
        """O celular bloqueou com a IA pensando: a mensagem voltava para o campo como se não tivesse ido, e mandar de novo a punha em dobro. A tela
        manda de novo sozinha, com o mesmo número (o servidor responde uma vez só)."""
        self.open_(base(ajustes={"ia": True}))
        self.js("(T.openChat(), true)")
        self.pg.wait_for_selector("#ch-txt")
        self.pg.evaluate(self.LOSES, 1)
        self.pg.fill("#ch-txt", "Quanto sobra?")
        self.pg.click('[data-a="ch-enviar"]')
        self.pg.wait_for_selector("#sheets .ch-msg.ai-mark >> text=Anotado.")
        ids = self.sent_list()
        self.assertEqual(([t for t, _ in ids], len({p for _, p in ids}), bool(ids[0][1])), (["Quanto sobra?"] * 2, 1, True), "o mesmo número nas duas")
        self.assertEqual((self.pg.input_value("#ch-txt"), self.account("#sheets .ch-msg.from-me")), ("", 1))
        # nenhuma volta: o texto fica no campo, com a frase, e o Enviar de novo leva o mesmo número
        self.js("(window.__srv.pedidos.length = 0, window.__perde = 4, true)")
        self.pg.fill("#ch-txt", "E no mês que vem?")
        self.pg.click('[data-a="ch-enviar"]')
        self.pg.wait_for_function("document.querySelector('#ch-txt').value === 'E no mês que vem?'", timeout=20000)
        self.assertIn("Sem conexão com o Home Assistant. Tente de novo.", self.text("#sheets"))
        self.assertEqual(len(self.sent_list()), 4)
        self.pg.click('[data-a="ch-enviar"]')
        self.pg.wait_for_function("document.querySelector('#ch-txt').value === ''")
        self.assertEqual((len(self.sent_list()), len({p for _, p in self.sent_list()})), (5, 1))
        # um erro do app não se repete: a frase aparece na hora
        self.js("(window.__srv.pedidos.length = 0, true)")
        self.answer("POST api/chat", 400, {"erro": "A IA está desligada."})
        self.pg.fill("#ch-txt", "Oi")
        self.pg.click('[data-a="ch-enviar"]')
        self.pg.wait_for_function("document.querySelector('#ch-txt').value === 'Oi'")
        self.assertEqual(len(self.sent_list()), 1)

    def test_o_tentar_de_novo_de_um_cartao(self):
        """Um erro do servidor (não a falta de rede) também tem o botão, e não é pedido de novo a cada desenho."""
        self.open_(base(bancos=BANKS, ajustes=self.EVERYTHING))
        self.answer("GET api/senhas", 500, {"erro": "Não consegui ler as senhas."})
        self.js("(delete T.S.senhas, true)")
        self.go_to_more("config", "integracoes")
        self.pg.wait_for_function("document.querySelector('#senhas-pdf [data-a=\"falta-de-novo\"]')")
        self.assertIn("Não consegui ler as senhas.", self.text("#senhas-pdf"))
        self.clear_requests()
        self.js("(T.render(), T.render(), true)")
        self.assertEqual(self.requests("api/senhas"), [])
        self.answer("GET api/senhas", 200, {"senhas": [{"id": "s1", "nome": "CPF da Ana", "fim": "••••45"}]})
        self.click('#senhas-pdf [data-a="falta-de-novo"]')
        self.pg.wait_for_function("document.querySelector('#senhas-pdf .password-l')")
        self.assertEqual(self.account('#senhas-pdf [data-a="falta-de-novo"]'), 0)

    def test_versoes_e_backups_se_completam_na_volta(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        version = {"nome": "a", "quando": "2026-11-02T09:00:00", "motivo": "auto", "lancamentos": 2, "investimentos": 0, "total": 0}
        backup = {"nome": "gerencia-2026-11-01.json", "quando": "2026-11-01T09:00:00", "tamanho": 2048}
        for opens, route, item_list in (('#versoes [data-a="versoes"], [data-a="versoes"]', "GET api/versoes", [version]), ('#backup [data-a="ver-backups"]', "GET api/backups", {"disponivel": True, "backups": [backup]})):
            with self.subTest(route):
                self.fall()
                self.js("(delete T.S.backups, true)")
                self.click(opens)
                self.pg.wait_for_function("document.querySelector('#sheets .empty-text')")
                self.assertEqual([x for x in self.text("#sheets .empty-text").split("\n") if x.strip()], ["Sem conexão com o Home Assistant.", "Tentar de novo"], "e não «Nenhum backup»")
                self.click('#sheets [data-a="falta-de-novo"]')
                self.pg.wait_for_function("document.querySelector('#sheets .empty-text')")
                self.fall(False)
                self.answer(route, 200, item_list)
                self.js("(window.dispatchEvent(new Event('online')), true)")
                self.pg.wait_for_function("document.querySelectorAll('#sheets .version-row').length === 1")
                self.js("(T.closeSheet(true), true)")

    def test_versoes_e_backups_com_o_erro_do_servidor(self):
        """O servidor que respondeu com um erro também não é «Nenhum backup»: a janela diz o erro e tem o Tentar de novo."""
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        version = {"nome": "a", "quando": "2026-11-02T09:00:00", "motivo": "auto", "lancamentos": 2, "investimentos": 0, "total": 0}
        backup = {"nome": "gerencia-2026-11-01.json", "quando": "2026-11-01T09:00:00", "tamanho": 2048}
        for opens, route, correct in (('#versoes [data-a="versoes"]', "GET api/versoes", [version]), ('#backup [data-a="ver-backups"]', "GET api/backups", {"disponivel": True, "backups": [backup]})):
            with self.subTest(route):
                self.answer(route, 500, {"erro": "Não consegui ler a pasta."})
                self.js("(delete T.S.backups, true)")
                self.click(opens)
                self.pg.wait_for_function("document.querySelector('#sheets .empty-text')")
                self.assertEqual([x for x in self.text("#sheets .empty-text").split("\n") if x.strip()], ["Não consegui ler a pasta.", "Tentar de novo"])
                self.assertNotIn("Nenhum", self.sheet_text())
                self.answer(route, 200, correct)
                self.click('#sheets [data-a="falta-de-novo"]')
                self.pg.wait_for_function("document.querySelectorAll('#sheets .version-row').length === 1")
                self.js("(T.closeSheet(true), true)")

    def test_por_que_o_backup_nao_sai(self):
        """Com menos de 2 GB livres, o Criar backup sozinho espera e o cartão diz, entre os botões e a chave; o botão continua. A pasta que não deixa
        gravar desliga os dois."""
        self.answer("GET api/backups", 200, {"disponivel": True, "backups": [], "sem_espaco": True})
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        self.pg.wait_for_selector("#backup .bk-note")
        self.assertEqual(self.text("#backup .bk-note").replace("\u00a0", " "), "O backup sozinho está parado: falta espaço livre no Home Assistant. Libere espaço.")
        self.assertEqual(self.js("""(() => { const r = s => document.querySelector('#backup ' + s).getBoundingClientRect();
          return [r('.bk-note').top - r('.bk-actions').bottom, r('.line-sw b').top - r('.bk-note').bottom].map(Math.round); })()"""), [18, 18], "o vão de cima e o de baixo")
        disabled = "[...document.querySelectorAll('#backup [data-a=\"backup\"], #backup .sw')].map(b => b.disabled)"
        self.assertEqual(self.js(disabled), [False, False])
        was_deleted = "+getComputedStyle(document.querySelector('#backup .sw')).opacity"
        self.assertEqual(self.js(was_deleted), 1)
        # com a chave desligada, não há o que dizer; ligada de novo, a frase volta
        self.click("#backup .sw")
        self.assertEqual(self.account("#backup .bk-note"), 0)
        self.click("#backup .sw")
        self.assertEqual(self.account("#backup .bk-note"), 1)
        # abrir a aba de novo pergunta de novo: já há espaço
        self.answer("GET api/backups", 200, {"disponivel": True, "backups": []})
        self.click('.more-tab-row [data-v="opcoes"]')
        self.clear_requests()
        self.click('.more-tab-row [data-v="dados"]')
        self.pg.wait_for_function("window.__srv.pedidos.some(p => p.rota === 'api/backups') && window.GERENCIA_TESTE.S.backups")
        self.assertEqual(self.account("#backup .bk-note"), 0)
        # a pasta que não deixa gravar
        self.answer("GET api/backups", 200, {"disponivel": False, "backups": []})
        self.click('.more-tab-row [data-v="opcoes"]')
        self.click('.more-tab-row [data-v="dados"]')
        self.pg.wait_for_selector("#backup .bk-note")
        self.assertEqual(self.text("#backup .bk-note"), "O GerencIA não consegue gravar na pasta do Home Assistant onde ficam os backups. Confira se há espaço livre e reinicie o GerencIA em Configurações › Aplicativos do Home Assistant.")
        self.assertEqual(self.js(disabled), [True, True])
        self.assertLess(self.js(was_deleted), .5, "a chave que não responde ao toque fica apagada, como o botão")

    def test_o_conferir_agora_que_nao_foi_volta_a_ser_tocado(self):
        """Sem conexão, o botão ficava em «Conferindo…», desligado, até recarregar o app."""
        self.open_(base(bancos=BANKS, investimentos=[CDB], ajustes=self.EVERYTHING))
        self.fall()
        for screen, action, field, route in (("invest", "op-conferir", "oport", "GET api/oportunidades"), ("invest", "dicas-conferir", "dicas", "GET api/dicas"),
                                        ("beneficios", "promo-conferir", "promos", "GET api/promocoes")):
            with self.subTest(action):
                self.js("(T.S[a[0]] = a[1], Object.assign(T.S.ui, { tab: 'mais', maisTela: a[2] }), T.render(), true)", [field, self.RETURN[route], screen])
                self.click(f'#app [data-a="{action}"]')
                self.assertEqual(self.wait_for_notice("conexão"), self.WITHOUT)
                self.pg.wait_for_function("a => { const b = document.querySelector(`#app [data-a=\"${a}\"]`); return !b.disabled && b.textContent.trim() === 'Conferir agora'; }", arg=action)
                self.js("(document.getElementById('toast').classList.remove('on'), true)")

    def test_o_app_parado_ou_reiniciando(self):
        """O Home Assistant responde 502, com um texto dele, enquanto o GerencIA reinicia (a atualização)."""
        self.open_(base())
        self.answer("PUT api/state", 502, "502: Bad Gateway")
        self.js("(T.persist(d => { d.ajustes.cor = 'coral'; }, 'Salvo'), true)")
        self.assertEqual(self.wait_for_notice("respondeu"), "O GerencIA não respondeu. Espere um pouco e tente de novo.")
        self.answer("PUT api/state", 503, {"erro": "Disco cheio"})
        self.js("(T.persist(d => { d.ajustes.cor = 'coral'; }, 'Salvo'), true)")
        self.assertEqual(self.wait_for_notice("Disco"), "Não consegui salvar. Disco cheio", "o erro do GerencIA continua o dele")

    def test_uma_pagina_no_lugar_dos_dados(self):
        """O GerencIA responde sempre em JSON. Uma página no lugar (a de entrar, a do túnel de fora com a casa sem internet, a de um
        endereço que mudou), com 200 ou com um erro, diz o que houve. (Antes, «Unexpected token '<'» ou «Erro 530».)"""
        self.open_(base())
        stopped, session = "O GerencIA não respondeu. Espere um pouco e tente de novo.", "A sessão do Home Assistant expirou. Recarregue a página."
        page = "<!DOCTYPE html><html><body>Entrar</body></html>"
        for status, sentence in ((200, stopped), (530, stopped), (500, stopped), (404, stopped), (401, session), (403, session)):
            self.js("(window.__srv.resp['*'] = { status: a[0], corpo: a[1] }, true)", [status, page])
            for call in ("T.api.state()", "T.api.save({ rev: 1 })", "T.api.backup()", "T.api.aiRead({ texto: 'x' })", "T.api.chatSend({ texto: 'oi' })"):
                self.assertEqual(self.js(f"{call}.then(() => null, e => [e.message, e.semRede])"), [sentence, True], (status, call))
        self.fall(False)
        self.assertEqual(self.js("T.api.state().then(d => !!d.ajustes)"), True, "de volta, tudo como antes")

    def test_abrir_com_uma_pagina_no_lugar_dos_dados(self):
        errors = []
        failure = json.dumps({"GET api/state": {"status": 200, "corpo": "<html>Entrar</html>"}})
        pg = self.add_new_page(errors, f"if (window.name !== 'pagina') {{ window.name = 'pagina'; window.__srvInicio = {failure}; }}")
        self.addCleanup(pg.close)
        pg.wait_for_function("document.querySelector('#app .empty-text')")
        self.assertEqual([x for x in pg.inner_text("#app .empty-text").split("\n") if x.strip()], ["O GerencIA não respondeu.", "Tentar de novo"])
        self.assertEqual(errors, [])

    def test_abrir_sem_rede_e_carregar_na_volta(self):
        errors = []
        pg = self.add_new_page(errors, "if (window.name !== 'caiu') { window.name = 'caiu'; window.__srvInicio = { '*': { cai: true } }; }")
        self.addCleanup(pg.close)
        pg.wait_for_function("document.querySelector('#app .empty-text')")
        self.assertEqual([x for x in pg.inner_text("#app .empty-text").split("\n") if x.strip()], ["Sem conexão com o Home Assistant.", "Tentar de novo"])
        self.assertIn("out", pg.get_attribute("#app .empty-text button", "class").split())
        with pg.expect_navigation():  # a rede voltou: carrega sozinho
            pg.evaluate("(delete window.__srv.resp['*'], window.dispatchEvent(new Event('online')))")
        pg.wait_for_function(READY)
        self.assertEqual((pg.evaluate("window.GERENCIA_TESTE.S.usuario"), errors), ("Ana", []))

    def test_nenhuma_tela_pede_sem_parar(self):
        """Sem rede, o que uma tela busca sozinha é pedido uma vez, e não de novo a cada desenho."""
        self.open_(base(bancos=BANKS, investimentos=[CDB], ajustes={"ia": True, "email": True, "email_aviso": True, "correria": True, "dicas": True,
                                                                     "dicas_aviso": True, "op_aviso": True, "energia": True, "promos": True, "bens": True}))
        self.fall()
        read_set = ["ia", "uso", "novidades", "mem", "memPedida", "emails", "senhas", "energia", "cotacoes", "cambio", "oport", "promos", "avisoPessoas", "loteBen", "backups",
                 "previsaoRev", "usoCartoes"]
        screen_list = [{"tab": "inicio"}, {"tab": "caixa"}, {"tab": "investimentos"}] + \
                [{"tab": "mais", "maisTela": t} for t in ("bancos", "caixa", "categorias", "invest", "beneficios", "graficos", "relatorio", "sobre")] + \
                [{"tab": "mais", "maisTela": "config", "maisAba": a} for a in ("integracoes", "dados", "aparencia", "opcoes")]
        did_find = set()
        for ui in screen_list:
            self.js("(a[1].forEach(k => { delete T.S[k]; }), T.MISSING.clear(), Object.assign(T.S.ui, { maisTela: '' }, a[0]), window.__srv.pedidos = [], T.render(), true)", [ui, read_set])
            self.pg.wait_for_timeout(350)
            n = {}
            for m, route in self.requests():
                n[route] = n.get(route, 0) + 1
            did_find |= set(n)
            self.assertLessEqual(max(n.values(), default=0), 2, (ui, n))
        self.assertGreaterEqual(len(did_find), 9, "as telas buscaram o que é delas: %s" % sorted(did_find))

    def test_o_relatorio_tem_onde_tocar_e_abre_sozinho(self):
        sheet = '<style>p{margin:0}</style><main class="report" data-escolhas="{}"><p id="parte">O relatório</p></main>'
        self.open_(base())
        self.fall()
        self.js("(T.goTo('mais', null, 'relatorio'), true)")
        self.pg.wait_for_function("document.querySelector('#report-body .empty-text')")
        self.assertEqual([x for x in self.text("#report-body").split("\n") if x.strip()], ["Sem conexão com o Home Assistant.", "Tentar de novo"])
        self.assertTrue(self.js("(e => e.offsetWidth > 0 && e.offsetHeight >= 44)(document.querySelector('#report-body button'))"), "o botão aparece")
        self.pg.wait_for_timeout(300)
        self.assertEqual(len(self.requests("relatorio")), 1, "um pedido, e não um atrás do outro")
        self.js("(T.render(), true)")
        self.assertEqual(len(self.requests("relatorio")), 1)
        self.click('#report-body [data-a="rel-de-novo"]')
        self.pg.wait_for_function("window.__srv.pedidos.filter(p => p.rota === 'relatorio').length === 2")
        self.pg.wait_for_function("document.querySelector('#report-body .empty-text')")
        self.fall(False)
        self.answer("GET relatorio", 200, sheet)
        self.js("(window.dispatchEvent(new Event('online')), true)")
        self.pg.wait_for_function("(e => e.shadowRoot.querySelector('#parte') && !e.querySelector('.empty-text'))(document.getElementById('report-body'))")
        # outro erro: diz que não abriu, com o mesmo botão, e não fica pedindo sozinho
        self.answer("GET relatorio-graficos", 500, {"erro": "KeyError"})
        self.js("(T.S.ui.relAba = 'graficos', T.render(), true)")
        self.pg.wait_for_function("document.querySelector('#report-body .empty-text')")
        self.assertEqual([x for x in self.text("#report-body").split("\n") if x.strip()], ["Não consegui abrir o relatório.", "Tentar de novo"])
        # uma página que não é a do relatório (a de entrar): não entra no lugar dele
        self.answer("GET relatorio-graficos", 200, "<html><body>Entrar</body></html>")
        self.click('#report-body [data-a="rel-de-novo"]')
        self.pg.wait_for_function("(document.querySelector('#report-body .empty-text')?.textContent || '').includes('não respondeu')")
        self.assertEqual([x for x in self.text("#report-body").split("\n") if x.strip()], ["O GerencIA não respondeu.", "Tentar de novo"])


class TestLostResponse1192(ServerScreen):
    """O servidor gravou, e a resposta se perdeu (a rede do celular piscou). A pessoa lê «Tente de novo» e toca
    de novo: a mudança é uma só. (Antes, a despesa entrava duas vezes e a transferência saía em dobro.)"""
    WITHOUT = "Sem conexão com o Home Assistant. Tente de novo."
    BEFORE = "A mudança de antes foi salva. Confira e tente de novo."
    SAVE = '#sheets [data-a="lf-salvar"]:not([data-mais])'
    WATER = {"id": "l-agua", "tipo": "despesa", "descricao": "Água", "valor": 90, "categoria": "", "conta": "k-verde", "cartao": False, "data": "2026-11-02",
            "pago": False, "obs": ""}

    def home(self, **more):
        d = dict(bancos=BANKS, investimentos=[CDB, RESERVE], lancamentos=[self.WATER])
        d.update(more)
        self.open_(base(**d), ui={"tab": "caixa"})

    def lose(self):
        self.js("(window.__srv.perder = 'PUT api/state')")

    def kept(self):
        """O que o servidor tem, sem os ids."""
        d = self._raw("JSON.parse(JSON.stringify(window.__srv.d))")
        return {"rev": d["rev"], "lancamentos": sorted((l["descricao"], l["valor"], l["pago"]) for l in d["lancamentos"]), "fixos": [r["descricao"] for r in d["recorrencias"]],
                "horas": [(h["data"], h["horas"]) for h in d.get("horas") or []], "invest": {i["id"]: i["valor"] for i in d["investimentos"]}}

    def new_one(self, value="1000", description="Pão novo", more="{}"):
        self.js("(T.openEntry(null, { tipo: 'despesa' }), true)")
        self.type_in("#lf-value", value)
        self.fill_in("#lf-desc", description)
        self.js("(Object.assign(T.LF, %s), T.renderSheet(), true)" % more)

    def test_o_segundo_toque_nao_faz_de_novo(self):
        def hour_list():
            self.home(recorrencias=[SALARY], ajustes={"corrigir": True, "hora_on": True, "hora_fixo": "r-sal", "hora_valor": 50, "hora_mes": 200})
            self.js("(T.openHours(null), true)")
            self.type_in("#hf-hours", "8")

        def transfer():
            self.js("(T.openTransfer('cdb-azul'), true)")
            self.type_in("#transfer-v", "20000")
            self.click('#sheets [data-a="tr-para"][data-v="res-verde"]')

        def apply():
            self.js("(T.openInvest('res-verde'), true)")
            self.type_in("#apply-v", "10000")
            self.click('#sheets [data-a="ap-destino"][data-v="novo"]')

        def adjust():
            self.js("(T.openSetting(), true)")
            self.type_in("#adjust-v", "77700")
        cases = (("despesa", self.new_one, self.SAVE, "Lançado"),
                 ("3 parcelas", lambda: self.new_one("9000", "Tênis novo", "{ repete: 'parcelado', vezes: 3 }"), self.SAVE, "3 parcelas lançadas"),
                 ("fixo", lambda: self.new_one("7000", "Academia nova", "{ repete: 'mensal' }"), self.SAVE, "Fixo cadastrado"),
                 ("horas", hour_list, '#sheets [data-a="horas-salvar"]:not([data-mais])', "8 h lançadas"),
                 ("transferir", transfer, '#sheets [data-a="tr-ok"]', "Transferido"),
                 ("aplicar", apply, '#sheets [data-a="ap-ok"]', "Aplicado"),
                 ("paguei", lambda: self.js("(T.openPay('l-agua'), true)"), '#sheets [data-a="pg-ok"]', "Pagamento confirmado"),
                 ("ajustar", adjust, '#sheets [data-a="aj-ok"]', "Saldo ajustado"))
        for name, opens, button, ok in cases:
            with self.subTest(name):
                self.home()
                opens()
                before = self.kept()
                self.lose()
                self.click(button)
                self.assertEqual(self.wait_for_notice("conexão"), self.WITHOUT)
                self.assertIsNotNone(self.sheet(), "a janela fica, com o que foi digitado")
                single = self.kept()
                self.assertEqual(single["rev"], before["rev"] + 1, "o servidor gravou")
                self.assertNotEqual(single, dict(before, rev=single["rev"]))
                self.click(button)
                self.wait_for_notice(ok)
                self.assertIsNone(self.sheet())
                self.assertEqual(self.kept(), single, "uma vez só")
                self.assertEqual(self.js("T.S.d.rev"), single["rev"], "a tela mostra o que está guardado")
                self.new_one("300", "Café")  # e a próxima entra como sempre
                self.click(self.SAVE)
                self.assertEqual(self.kept()["rev"], single["rev"] + 1)
        self.js("(T.closeSheet(true), true)")

    def test_apagar_e_desfazer(self):
        self.home()
        self.lose()
        delete = "(T.persist(d => { d.lancamentos = d.lancamentos.filter(l => l.id !== 'l-agua'); }, 'Lançamento apagado', true), true)"
        self.js(delete)
        self.wait_for_notice("conexão")
        self.assertEqual(self.kept()["lancamentos"], [])
        self.js(delete)
        self.wait_for_notice("Lançamento apagado")
        self.click("#toast button")
        self.wait_for_notice("Desfeito")
        self.assertEqual(self.kept()["lancamentos"], [("Água", 90, False)], "o Desfazer conhece o que havia antes")

    def test_outra_mudanca_confere_antes(self):
        """A pessoa muda o valor antes de tocar de novo: a de antes aparece na tela, e ela decide."""
        self.home()
        self.new_one()
        self.lose()
        self.click(self.SAVE)
        self.wait_for_notice("conexão")
        self.type_in("#lf-value", "1200")
        self.click(self.SAVE)
        self.assertEqual(self.wait_for_notice("antes"), self.BEFORE)
        self.assertIsNotNone(self.sheet())
        self.assertEqual([l["valor"] for l in self.data()["lancamentos"]], [90, 10], "a tela já mostra a de R$ 10")
        self.click(self.SAVE)
        self.wait_for_notice("Lançado")
        self.assertEqual([x[1] for x in self.kept()["lancamentos"]], [10, 12, 90])

    def test_o_pedido_que_nao_chegou(self):
        self.home()
        self.new_one()
        self.js("(window.__srv.resp['*'] = { cai: true }, true)")
        self.click(self.SAVE)
        self.wait_for_notice("conexão")
        self.clear_requests()
        self.click(self.SAVE)  # ainda sem rede: nem o que há agora ele consegue ler
        self.assertEqual((self.wait_for_notice("conexão"), self.requests()), (self.WITHOUT, [["GET", "api/state"]]))
        self.js("(delete window.__srv.resp['*'], true)")
        self.click(self.SAVE)
        self.wait_for_notice("Lançado")
        self.assertEqual([x[0] for x in self.kept()["lancamentos"]], ["Pão novo", "Água"])
        self.clear_requests()
        self.new_one("300", "Café")
        self.click(self.SAVE)
        self.assertEqual(self.requests("api/state"), [["PUT", "api/state"]], "resolvido: a próxima não pergunta nada")

    def test_o_pedido_que_chega_atrasado(self):
        """O primeiro pedido cai no servidor entre a pergunta e a gravação do segundo toque: vem o conflito, e a mudança já está lá."""
        self.home()
        self.new_one()
        self.js("(window.__srv.resp['PUT api/state'] = { cai: true }, true)")
        self.click(self.SAVE)
        self.wait_for_notice("conexão")
        self.js("""(() => { delete window.__srv.resp['PUT api/state'];
            const perdido = window.__srv.pedidos.filter(p => p.metodo === 'PUT').pop().corpo, de = T.api.state;
            T.api.state = async () => { const d = await de(); T.api.state = de; await T.api.save(perdido); return d; }; return true; })()""")
        self.click(self.SAVE)
        self.wait_for_notice("Lançado")
        self.assertEqual([x[0] for x in self.kept()["lancamentos"]], ["Pão novo", "Água"], "uma vez só")

    def test_a_tela_ja_mostrava_a_de_antes(self):
        """A pessoa fecha a janela e lança de novo. Se a de antes não apareceu, é ela; se já está à vista na lista (a tela confere a
        cada 20 s), é outra igual."""
        for sight, they_stay in ((False, ["Suco", "Água"]), (True, ["Suco", "Suco", "Água"])):
            with self.subTest(vista=sight):
                self.home()
                self.new_one("500", "Suco")
                self.lose()
                self.click(self.SAVE)
                self.wait_for_notice("conexão")
                self.js("(T.closeSheet(true), true)")
                if sight:
                    self.js("(window.__srv.aCada20s(), true)")
                    self.pg.wait_for_function("window.GERENCIA_TESTE.S.d.lancamentos.length === 2")
                self.new_one("500", "Suco")
                self.click(self.SAVE)
                self.wait_for_notice("Lançado")
                self.assertEqual([x[0] for x in self.kept()["lancamentos"]], they_stay)

    def test_o_que_o_app_grava_sozinho_nao_atrapalha(self):
        self.home()
        self.new_one()
        self.lose()
        self.click(self.SAVE)
        self.wait_for_notice("conexão")
        self.js("(T.persist(d => { d.ajustes.avisos_vistos = ['x']; }, '', null, true), true)")
        self.wait()
        self.click(self.SAVE)
        self.wait_for_notice("Lançado")
        self.assertEqual([x[0] for x in self.kept()["lancamentos"]], ["Pão novo", "Água"])

    def test_um_erro_numa_gravacao_nao_trava_as_outras(self):
        self.home()
        self.assertEqual(self.js("T.persist(() => { throw new Error('quebrou'); }, 'Salvo').then(() => 'foi', e => e.message)"), "quebrou")
        self.js("(T.persist(d => { d.ajustes.cor = 'coral'; }, 'Salvo'), true)")
        self.assertEqual(self.wait_for_notice("Salvo"), "Salvo")


class TestWholeHomeReport1192(ServerScreen):
    """O pedido e o PDF sem o quem=; com bens, o Detalhar."""

    def part(self, assets):
        e = {"detalhar": False, "tem_bens": assets, "rotulo_det": "Detalhar bens e imóveis", "pdf": "patrimonio-2026-11-02.pdf"}
        return '<main data-escolhas="%s"><p id="parte">O relatório</p></main>' % json.dumps(e, ensure_ascii=False).replace('"', "&quot;")

    def link(self):
        return self.js("(a => [a.getAttribute('href'), a.getAttribute('download')])(document.querySelector('#app .report-tools a'))")

    def test_o_pedido_e_o_pdf(self):
        searches = "window.__srv.pedidos.filter(p => p.rota === 'relatorio').map(p => p.busca)"
        self.open_(base(ajustes={"tema": "escuro"}))
        self.answer("GET relatorio", 200, self.part(True))
        self.js("(T.S.ui.relAba = 'patrimonio', T.goTo('mais', null, 'relatorio'), true)")
        self.pg.wait_for_selector("#app .report-tools [data-a='rel-det']")  # veio com bens: o Filtros aparece
        self.assertEqual((self.js(searches), self.link()), (["parte=1&tema=escuro"], ["relatorio.pdf", "patrimonio-2026-11-02.pdf"]))
        self.assertEqual(self.text("#app .report-tools .report-detail b"), "Detalhar bens e imóveis", "o nome vem do servidor")
        self.click("#app [data-a='rel-det']")
        self.pg.wait_for_function("(%s).length === 2" % searches)
        self.assertEqual((self.js(searches)[1], self.link()[0]), ("detalhar=1&parte=1&tema=escuro", "relatorio.pdf?detalhar=1"))
        self.click("#app [data-a='rel-det']")
        self.pg.wait_for_function("(%s).length === 3" % searches)
        # o que se lança com o Relatório aberto (o Adicionar do alto) entra nele
        self.js("(T.persist(d => { d.lancamentos.push({ id: 'l-novo', tipo: 'despesa', descricao: 'Feira', valor: 10, data: '2026-11-01', categoria: 'c-mercado', pago: true }); }), true)")
        self.pg.wait_for_function("(%s).length === 4" % searches)
        self.clear_requests()
        # sem nenhum bem: nada para escolher, só o Baixar PDF
        self.answer("GET relatorio", 200, self.part(False))
        self.js("(T.REL.chave = null, T.REL.escolhas = null, T.render(), true)")
        self.pg.wait_for_function("(%s).length === 1" % searches)
        self.pg.wait_for_timeout(150)
        self.assertEqual((self.account("#app .report-tools > *"), self.link()), (1, ["relatorio.pdf", "patrimonio-2026-11-02.pdf"]))


class TestNewsWithServer1199(ServerScreen):
    """As novidades pedidas uma vez, quando o Sobre abre; sem conexão, a tela segue sem o cartão, que aparece na volta."""
    NEW_LIST = {"versoes": [{"versao": "1.199.0", "itens": ["**Caixa**: a comparação com o mês passado."]}]}

    def about(self):
        self.js("(T.S.novidades = null, T.NO_NETWORK.fazer.clear(), true)")
        self.open_(base())
        self.js("(T.goTo('mais', null, 'sobre'), true)")
        self.wait()

    def requested(self):
        return len(self.requests("api/novidades"))

    def test_pede_uma_vez_e_guarda(self):
        self.answer("GET api/novidades", 200, self.NEW_LIST)
        self.about()
        self.pg.wait_for_selector("#novidades")
        self.js("(T.render(), T.goTo('caixa'), true)")
        self.wait()
        self.assertEqual(self.account("#novidades"), 0)
        self.js("(T.goTo('mais', null, 'sobre'), true)")
        self.pg.wait_for_selector("#novidades")
        self.assertEqual(self.requested(), 1)

    def test_sem_conexao_e_com_erro(self):
        self.js("(window.__srv.fora = true, true)")
        self.replace_api("novidades", "() => Promise.reject(Object.assign(new Error('Sem conexão com o Home Assistant.'), { semRede: true, curto: 'Sem conexão' }))")
        self.about()
        self.js("(T.render(), true)")
        self.assertEqual((self.account("#novidades"), self.account("#por-que"), self.js("T.NO_NETWORK.fazer.has('novidades')")), (0, 1, True))
        self.replace_api("novidades", "() => Promise.resolve(" + json.dumps(self.NEW_LIST) + ")")
        self.js("(window.dispatchEvent(new Event('online')), true)")
        self.pg.wait_for_selector("#novidades")
        # o servidor respondeu com erro: sem o cartão, e pede de novo da próxima vez
        self.replace_api("novidades", "() => (window.__nov = (window.__nov || 0) + 1, Promise.reject(new Error('quebrou')))")
        self.about()
        self.assertEqual((self.account("#novidades"), self.account("#por-que")), (0, 1))
        before = self.js("window.__nov")
        self.js("(T.render(), true)")
        self.assertEqual(self.js("window.__nov"), before + 1)


class TestReportCardOrder1199(ServerScreen):
    """O botão no fim de cada aba do Relatório e a janela, com os cartões que a aba tem. A página e o PDF nessa ordem são do servidor
    (test_card_order, test_report_goals e e2e/report_e2e.py)."""
    PAT = ["p_resumo", "dinheiro", "bens", "bancos"]
    ROUTE_LIST = {"patrimonio": "relatorio", "graficos": "relatorio-graficos", "ob": "relatorio-oportunidades"}

    def report(self, tab, card_list, **more):
        e = {"pdf": "x.pdf", "cartoes": card_list, **more}
        self.answer("GET " + self.ROUTE_LIST[tab], 200, '<main data-escolhas="%s"><p id="parte">%s</p></main>' % (json.dumps(e).replace('"', "&quot;"), tab))

    def tab(self, tab):
        self.js("(T.S.ui.relAba = a, T.S.ui.maisTela === 'relatorio' ? T.render() : T.goTo('mais', null, 'relatorio'), true)", tab)
        self.pg.wait_for_function("a => (e => e && e.shadowRoot && e.shadowRoot.querySelector('#parte')?.textContent === a)(document.getElementById('report-body'))", arg=tab)

    def requested(self, tab="patrimonio"):
        return self.js("window.__srv.pedidos.filter(p => p.rota === a).length", self.ROUTE_LIST[tab])

    def order(self):
        self.click("#app .order-end")
        self.assertEqual(self.sheet(), "Ordem dos cartões")

    def rows(self):
        return self.js("[...document.querySelectorAll('#sheets .ord-line')].map(l => [l.dataset.cartao, l.querySelector('.ord-name').textContent, l.querySelector('.sw').getAttribute('aria-checked') === 'true'])")

    def test_a_ordem_de_cada_aba(self):
        self.open_(base())
        self.report("patrimonio", self.PAT)
        self.report("graficos", ["g_resumo", "fluxo", "saldo"])
        self.report("ob", ["o_resumo", "dicas"])
        self.tab("patrimonio")
        self.assertTrue(self.js("document.querySelector('#app').lastElementChild.matches('button.order-end[data-a=\"rel-ordem\"]')"), "o último da aba, como no Agora e nos Gráficos")
        self.assertEqual((self.text("#app .order-end"), self.requested()), ("Ordem dos cartões", 1))
        self.order()
        self.assertEqual(self.rows(), [["p_resumo", "Resumo", True], ["dinheiro", "Seu dinheiro", True], ["bens", "Bens", True], ["bancos", "Por banco", True]])
        self.assertEqual(self.text("#sheets .ord-note"), "A ordem desta aba e quais cartões aparecem, na tela e no PDF, para todos da casa.")
        self.assertTrue(self.js("document.querySelector('#sheets .ord-back').disabled"))
        # esconder: guarda e pede a página de novo, com a janela aberta
        self.click('#sheets .ord-line[data-cartao="bancos"] .sw')
        self.pg.wait_for_function("window.__srv.pedidos.filter(p => p.rota === 'relatorio').length === 2")
        self.assertEqual((self.data()["ajustes"]["relatorio_ocultos"], self.rows()[3], self.sheet()), (["bancos"], ["bancos", "Por banco", False], "Ordem dos cartões"))
        # arrastar pela alça: a ordem das três abas numa lista só
        g, a = (self.pg.locator(f'#sheets .ord-line[data-cartao="{c}"] {s}').bounding_box() for c, s in (("bens", ".grip"), ("p_resumo", "> .more-ic")))
        self.pg.mouse.move(g["x"] + g["width"] / 2, g["y"] + g["height"] / 2)
        self.pg.mouse.down()
        self.pg.mouse.move(g["x"] + g["width"] / 2, a["y"] + a["height"] / 2 - 8, steps=8)
        self.pg.mouse.up()
        self.pg.wait_for_function("window.__srv.pedidos.filter(p => p.rota === 'relatorio').length === 3")
        self.assertEqual([x[0] for x in self.rows()], ["bens", "p_resumo", "dinheiro", "bancos"])
        order = self.data()["ajustes"]["relatorio_ordem"]
        self.assertEqual((order[:3], sorted(order) == sorted(self.js("T.REL_IDS"))), (["bens", "p_resumo", "dinheiro"], True))
        self.assertFalse(self.js("document.querySelector('#sheets .ord-back').disabled"))
        # as outras abas, cada uma com os dela, na ordem de sempre
        self.js("(T.closeSheet(true), true)")
        for tab, has in (("graficos", ["g_resumo", "fluxo", "saldo"]), ("ob", ["o_resumo", "dicas"])):
            self.tab(tab)
            self.order()
            self.assertEqual([x[0] for x in self.rows()], has)
            self.assertTrue(self.js("document.querySelector('#sheets .ord-back').disabled"), tab)
            self.js("(T.closeSheet(true), true)")
        self.click("#app .order-end")
        self.js("(T.dropChart('dicas', 'o_resumo', 'relatorio'), true)")
        self.wait()
        self.js("(T.closeSheet(true), true)")
        # o Voltar à ordem de sempre: só a ordem, e só a da aba aberta
        self.tab("patrimonio")
        self.order()
        self.click("#sheets .ord-back")
        self.assertEqual([x[0] for x in self.rows()], self.PAT)
        aj = self.data()["ajustes"]
        self.assertEqual((self.js("T.chartsSortOrder(a, T.REL_IDS).filter(id => ['o_resumo', 'dicas'].includes(id))", aj["relatorio_ordem"]), aj["relatorio_ocultos"]), (["dicas", "o_resumo"], ["bancos"]))
        self.assertTrue(self.js("document.querySelector('#sheets .ord-back').disabled"))
        self.assertEqual(self.data()["ajustes"].get("graficos_ordem") or [], [], "a dos Gráficos é outra")

    def test_com_tudo_escondido_o_baixar_pdf_fica_desligado(self):
        """Com todos os cartões da aba escondidos, o PDF sairia só com a frase: o botão desligado no lugar do link, em cada aba."""
        self.open_(base())
        self.report("patrimonio", ["p_resumo", "bancos"], tem_bens=True)
        self.report("graficos", ["g_resumo"])
        self.report("ob", ["o_resumo", "dicas"])
        pdf = "(b => [b.tagName, b.textContent.trim(), !!b.disabled])(document.querySelector('#app .report-tools > .btn'))"
        for tab, ids in (("patrimonio", ["p_resumo", "bancos"]), ("graficos", ["g_resumo"]), ("ob", ["o_resumo", "dicas"])):
            with self.subTest(tab):
                self.tab(tab)
                self.assertEqual(self.js(pdf), ["A", "Baixar PDF", False])
                self.js("(a.forEach(id => T.showChart(id, 'relatorio')), true)", ids)
                self.wait()
                self.assertEqual(self.js(pdf), ["BUTTON", "Baixar PDF", True])
                self.js("(T.showChart(a, 'relatorio'), true)", ids[-1])
                self.wait()
                self.assertEqual(self.js(pdf), ["A", "Baixar PDF", False], "um só à vista já basta")
                self.js("(T.showChart(a, 'relatorio'), true)", ids[-1])
                self.wait()
        # um cartão que passou a ter o que mostrar liga o botão, sem sair da tela
        self.report("ob", ["o_resumo", "dicas", "milhas"])
        self.js("(T.showChart('metas', 'relatorio'), true)")
        self.pg.wait_for_function("document.querySelector('#app .report-tools > .btn').tagName === 'A'")

    def test_o_nome_dos_bens_e_sem_cartoes(self):
        self.open_(base())
        self.report("patrimonio", self.PAT, imoveis=True)
        self.tab("patrimonio")
        self.order()
        self.assertEqual(self.rows()[2][1], "Bens e imóveis", "o nome que o cartão tem no relatório")
        self.js("(T.closeSheet(true), true)")
        # um relatório sem nada para mostrar: sem o botão
        self.report("ob", [])
        self.tab("ob")
        self.assertEqual(self.account("#app .order-end"), 0)


class TestReportAtScreenWidth1192(ServerScreen):
    """O app diz ao servidor a largura do cartão, e o relatório sai com a letra de 12 px."""

    def test_o_pedido_leva_a_largura_do_grafico(self):
        widths = "window.__srv.pedidos.filter(p => p.rota === 'relatorio-graficos').map(p => +new URLSearchParams(p.busca).get('larg'))"
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": 390, "height": 844}))
        self.open_(base())
        self.answer("GET relatorio-graficos", 200, '<main class="report" data-escolhas="{}"><p id="parte">Os gráficos</p></main>')
        self.js("(T.S.ui.relAba = 'graficos', T.goTo('mais', null, 'relatorio'), true)")
        self.pg.wait_for_function("(e => e && e.shadowRoot && e.shadowRoot.querySelector('#parte'))(document.getElementById('report-body'))")
        self.assertEqual(self.js(widths), [390 - 32 - 34], "a tela menos o respiro da página e o do cartão")
        self.js("(T.render(), true)")
        self.pg.set_viewport_size({"width": 384, "height": 700})
        self.pg.wait_for_timeout(300)
        self.assertEqual(len(self.js(widths)), 1, "a mesma largura (ou quase): não pede de novo")
        for w, wid in ((320, 254), (1280, 421)):  # 1280: duas colunas
            self.pg.set_viewport_size({"width": w, "height": 800})
            self.pg.wait_for_function("l => (%s).slice(-1)[0] === l" % widths, arg=wid)
        n = len(self.js(widths))
        self.js("(T.S.ui.relAba = 'patrimonio', T.render(), true)")
        self.pg.set_viewport_size({"width": 1000, "height": 800})
        self.pg.wait_for_timeout(300)
        self.assertEqual(len(self.js(widths)), n, "noutra aba, nada")


class TestUnopenedData1192(ServerScreen):
    """O cartão do alto do Agora quando o arquivo dos dados estragou."""

    def with_(self, data, **more):
        self.open_(base(**more))
        self.js("(window.__srv.d.dados = a, T.S.d.dados = JSON.parse(JSON.stringify(a)), T.S.ui.tab = 'inicio', T.render(), true)", data)
        self.addCleanup(lambda: self.js("(delete window.__srv.d.dados, T.S.d.dados = {}, true)"))

    def test_voltou_a_uma_versao(self):
        self.with_({"voltou": "2026-10-31T22:10:00"}, investimentos=[CDB])
        self.assertEqual(self.cleaned("#dados-aviso"), "Os dados não abriram O arquivo dos dados estragou. Voltei à versão de 31/10/2026, 22:10. "
                                                     "O que mudou depois dela se perdeu. Entendi Ver versões")
        self.assertTrue(self.js("document.querySelector('#app .card').id === 'dados-aviso'"), "o primeiro cartão do Agora")
        self.assertEqual(self.texts("#dados-aviso .btn.out"), ["Entendi", "Ver versões"])
        self.click('#dados-aviso [data-a="versoes"]')
        self.assertIn("Versões anteriores", self.sheet_text())
        self.js("(T.closeSheet(), true)")
        self.click('#dados-aviso [data-a="dados-entendi"]')
        self.pg.wait_for_function("!document.querySelector('#dados-aviso')")
        self.assertEqual(self.requests("api/dados/entendi"), [["POST", "api/dados/entendi"]])

    def test_o_entendi_de_um_aparelho_vale_para_os_outros(self):
        self.with_({"voltou": "2026-10-31T22:10:00"})
        self.js("(window.__srv.d.dados = {}, window.__srv.aCada20s(), true)")
        self.pg.wait_for_function("!document.querySelector('#dados-aviso')")

    def test_1_228_os_dados_que_nao_passaram_para_o_banco(self):
        self.with_({"sem_banco": True})
        self.assertEqual(self.account("#dados-aviso"), 0, "no Agora, nada: o app segue como antes")
        self.js("(T.goTo('mais', null, 'config'), T.S.ui.maisAba = 'dados', T.render(), true)")
        self.assertEqual(self.cleaned("#sem-banco"), "Os dados não mudaram de lugar Não consegui atualizar onde os dados ficam guardados. Nada se perdeu. "
                                                   "Confira o espaço livre e reinicie o GerencIA.")
        self.assertEqual(self.account("#exportar a"), 5, "e o Exportar continua")

    def test_sem_versao_boa(self):
        self.with_({"nao_abriu": True}, bancos=[], categorias=[])
        self.assertEqual(self.cleaned("#app").split("Agora ")[1], "Os dados não abriram Não consegui abrir os dados guardados. Nada foi apagado. "
                                                                 "Restaure um backup ou importe um arquivo. Ver backups", "sem o Vamos começar")
        self.assertEqual(self.account("#app .scoreboard"), 0)
        self.js("(T.goTo('mais', null, 'config'), T.S.ui.maisAba = 'dados', T.render(), true)")
        self.assertEqual(self.cleaned("#nao-abriu"), "Os dados não abriram Não consegui abrir os dados guardados. Nada foi apagado. Restaure um backup ou "
                                                   "importe um arquivo. Até lá, o Exportar e o Criar backup ficam desligados, para não guardar uma cópia vazia.")
        self.assertEqual(self.texts("#app .btn[disabled]"), ["Baixar CSV", "Baixar CSV", "Baixar JSON", "Baixar ZIP", "Baixar banco de dados", "Criar backup"])
        self.assertEqual(self.account("#exportar a"), 0, "nenhum link baixa a casa vazia")
        self.assertEqual(self.account('#app .btn:not([disabled])[data-a="ver-backups"]'), 1)
        no = "Não consegui abrir os dados guardados, e nada foi gravado. Restaure um backup ou importe um arquivo em Mais › Configurações › Dados."
        self.answer("PUT api/state", 400, {"erro": no, "codigo": "nao_abriu"})
        self.js("(T.persist(d => { d.ajustes.cor = 'coral'; }, 'Salvo'), true)")
        self.assertEqual(self.wait_for_notice("abrir os dados"), no)

    def test_o_relatorio_diz_que_os_dados_nao_abriram(self):
        """Antes, saía o relatório (e o PDF) de uma casa vazia, com R$ 0,00 de patrimônio."""
        no = "Não consegui abrir os dados guardados, e nada foi gravado. Restaure um backup ou importe um arquivo em Mais › Configurações › Dados."
        for tab, route in (("patrimonio", "relatorio"), ("graficos", "relatorio-graficos"), ("ob", "relatorio-oportunidades")):
            with self.subTest(tab):
                self.with_({"nao_abriu": True}, bancos=[], categorias=[])
                self.answer("GET " + route, 400, {"erro": no, "codigo": "nao_abriu"})
                self.js("(T.S.ui.relAba = a, T.goTo('mais', null, 'relatorio'), true)", tab)
                self.pg.wait_for_function("document.querySelector('#report-body .empty-text')")
                self.assertEqual([x for x in self.text("#report-body").split("\n") if x.strip()],
                                 ["Não consegui abrir os dados guardados. Nada foi apagado. Restaure um backup ou importe um arquivo.", "Tentar de novo"])
                self.assertEqual((self.texts("#app .report-tools .btn[disabled]"), self.account("#app .report-tools a")), (["Baixar PDF"], 0), "nenhum PDF da casa vazia")

    def test_a_pagina_abre_no_agora(self):
        errors = []
        start = json.dumps({"GET api/state": {"status": 200, "corpo": {"rev": 1, "dados": {"nao_abriu": True}}}})
        pg = self.add_new_page(errors, f"localStorage.setItem('gerencia.ui', JSON.stringify({{ tab: 'caixa' }})); window.__srvInicio = {start};")
        self.addCleanup(lambda: (pg.evaluate("localStorage.clear()"), pg.close()))
        pg.wait_for_function("document.querySelector('#dados-aviso')")
        self.assertEqual((pg.evaluate("window.GERENCIA_TESTE.S.ui.tab"), errors), ("inicio", []))


class TestAdminsOnly1193(ServerScreen):
    """Quem não administra o Home Assistant não vê o Importar, as Versões anteriores, o Começar do zero nem o Ver backups; sem saber quem é, tudo
    aparece (o servidor confere)."""
    ALL = ["exportar", "backup", "tabelas", "importar", "versoes", "onde", "zerar"]

    def at_home(self, user_id, data=None, screen="dados", **more):
        """O app dentro do Home Assistant, com essa pessoa: no Agora ou em Configurações › Dados."""
        self.js("(window.parent = { document: { querySelector: s => s === 'home-assistant' ? { hass: { themes: { darkMode: true }, user: a } } : null } }, true)", user_id)
        self.addCleanup(lambda: self.js("(window.parent = window, true)"))
        self.open_(base(**more))
        self.js("(window.__srv.d.dados = a, T.S.d.dados = JSON.parse(JSON.stringify(a)), T.S.ui.tab = 'inicio', T.render(), true)", data or {})
        self.addCleanup(lambda: self.js("(delete window.__srv.d.dados, T.S.d.dados = {}, true)"))
        if screen == "dados":
            self.js("(T.goTo('mais', null, 'config'), T.S.ui.maisAba = 'dados', T.render(), true)")

    def card_list(self):
        return self.js("[...document.querySelectorAll('#app .more-panel > section.card')].map(s => s.id)")

    def test_quem_nao_administra(self):
        self.addCleanup(self.pg.set_viewport_size, {"width": self.WIDTH, "height": self.HEIGHT})
        for width in (320, 390, 1280):
            with self.subTest(largura=width):
                self.pg.set_viewport_size({"width": width, "height": 800})
                self.at_home({"id": "u-beto", "is_admin": False}, investimentos=[CDB])
                self.assertEqual(self.card_list(), ["exportar", "backup", "tabelas", "onde"])
                self.assertEqual(self.texts("#backup .btn"), ["Criar backup"])
                self.assertNotRegex(self.text("#app .more-panel"), "Apagar tudo|Importar|Versões anteriores|Ver backups")
                bt, card = (self.js("(() => { const r = document.querySelector(a).getBoundingClientRect(); return [r.left, r.width]; })()", s) for s in ("#backup .btn", "#backup"))
                self.assertAlmostEqual(bt[1], 280 if width == 1280 else card[1] - 2 * (bt[0] - card[0]), delta=1.5, msg="sozinho, como os outros botões do cartão")
                self.assertTrue(self.js("document.documentElement.scrollWidth <= innerWidth"))

    def test_quem_administra_e_quem_nao_se_sabe(self):
        for user_id in ({"id": "u-ana", "is_admin": True}, {"id": "u-ana"}, None):
            with self.subTest(usuario=user_id):
                self.at_home(user_id, investimentos=[CDB])
                self.assertEqual(self.card_list(), self.ALL)
                self.assertEqual(self.texts("#backup .btn"), ["Criar backup", "Ver backups"])

    def test_o_agora_de_quem_nao_administra(self):
        """O Vamos começar sem o Importar backup, e o aviso dos dados que não abriram diz a quem pedir, sem um botão que não vai funcionar."""
        sentence = "Os dados não abriram Não consegui abrir os dados guardados. Nada foi apagado. "
        for adm in (False, True):
            with self.subTest(adm=adm):
                me = {"id": "u-1", "is_admin": adm}
                self.at_home(me, screen="agora", bancos=[], categorias=[])
                self.assertEqual("Importar backup" in self.texts(".intro .btn"), adm)
                self.at_home(me, {"nao_abriu": True}, "agora", bancos=[], categorias=[])
                self.assertEqual(self.cleaned("#dados-aviso"), sentence + ("Restaure um backup ou importe um arquivo. Ver backups" if adm else "Quem administra pode restaurar uma versão."))
                self.js("(T.goTo('mais', null, 'config'), T.S.ui.maisAba = 'dados', T.render(), true)")
                self.assertIn("importe um arquivo." if adm else "Quem administra pode restaurar uma versão.", self.cleaned("#nao-abriu"))
                self.at_home(me, {"voltou": "2026-10-31T22:10:00"}, "agora", investimentos=[CDB])
                self.assertEqual(self.texts("#dados-aviso .btn"), ["Entendi", "Ver versões"] if adm else ["Entendi"])

    def test_a_recusa_do_servidor_aparece_inteira(self):
        """Sem saber quem é, os botões aparecem; o servidor recusa, e a tela diz a frase dele, sem o «Não consegui salvar.» antes."""
        so = "Só quem administra "
        self.at_home(None, investimentos=[CDB])
        self.answer("PUT api/state", 403, {"erro": so + "apaga tudo.", "codigo": "so_adm"})
        self.click('#zerar [data-a="apagar-tudo"]')
        self.pg.locator("#sheets .btn.risk", has_text="Apagar tudo").click()
        self.assertEqual(self.wait_for_notice("apaga tudo."), so + "apaga tudo.")
        self.assertEqual(self.js("T.S.d.investimentos.length"), 1, "nada saiu da tela")
        self.assertEqual([self.js("T.failedMsg(a, { message: 'x', codigo: 'so_adm' })", x) for x in ("Não consegui importar.", "Não consegui restaurar.")], ["x", "x"])


if __name__ == "__main__":
    unittest.main()
