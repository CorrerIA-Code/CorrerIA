"""Base dos testes visuais do EconomIA: lojas falsas, dados preparados pela busca de verdade, o servidor do add-on num processo e o Chromium do
Playwright. Cada teste é um script: python3 tests/e2e/ec_list.py

- check(cond, texto) imprime PASS ou FAIL (o run.sh falha com qualquer FAIL ou Traceback)
- as capturas vão para $E2E_TMP/shots (sem E2E_TMP, uma pasta temporária)
- code_png desenha um código de barras EAN-13/EAN-8 num PNG, sem biblioteca de imagem
"""
import asyncio
import importlib
import json
import os
import random
import socket
import struct
import subprocess
import sys
import tempfile
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # tests/, para o support.py

from support import APP, CEP, HOUSE_STORES, FakeStores, category, ean13, free_port, prod, server  # noqa: E402

from fake_ha import Err, FakeHA, state  # noqa: E402

_ = APP, CEP, Err, FakeHA, FakeStores, category, ean13, free_port, prod, server, state  # os testes pegam daqui

# a cobertura da tela (tools/screen_coverage.py): com COBERTURA_TELA=<pasta>, o tests/screen_coverage.py (igual nos apps em
# Python da família) liga a medida do V8 em cada página que o teste abre (a API assíncrona do Playwright também).
# Sem a variável, nada muda.
if os.environ.get("COBERTURA_TELA"):
    importlib.import_module("screen_coverage")  # o ligar() dele lê a variável

TMP = os.environ.get("E2E_TMP") or tempfile.mkdtemp(prefix="economia-e2e-")
SHOTS = os.path.join(TMP, "shots")
os.makedirs(SHOTS, exist_ok=True)

_passed, _failed = 0, []


def check(cond, text):
    global _passed
    print(("PASS " if cond else "FAIL ") + " ".join(str(text).split()), flush=True)
    if cond:
        _passed += 1
    else:
        _failed.append(text)


def summary():
    print(f"{_passed} checks passed" if not _failed else f"{len(_failed)} FAILED, {_passed} passed", flush=True)


def shot(pg, name, **kw):
    return pg.screenshot(path=os.path.join(SHOTS, name + ".png"), **kw)


class App:
    """Lojas falsas + dados + servidor do add-on. Use com `with App(...) as app:`; app.url é o endereço da página. ha=HAFalso liga o Home Assistant
    falso (IA, listas, fala para texto); servicos=True aponta o mapa, o Brave, o Instagram, a Shopee e os sites de encartes para as lojas falsas;
    env: variáveis a mais para o servidor."""

    def __init__(self, config, fetch=True, prepare=None, before=None, ha=None, service_list=False, env=None):
        self.config, self.fetch, self.prepare, self.before = config, fetch, prepare, before
        self.ha, self.service_list, self.env_extra = ha, service_list, env or {}

    def __enter__(self):
        self.stores = FakeStores().__enter__()
        if self.ha:
            self.ha.__enter__()
        if self.prepare:
            self.prepare(self.stores)
        S, self.folder, self.log = server(self.stores.env())
        self.S = S
        S.write_config(dict(self.config))
        if self.before:  # o que o teste quer pronto antes da busca (vocabulário, segredos…)
            self.before(S)
        if self.fetch:  # a busca de verdade, contra as lojas falsas, grava o ofertas.json que a página mostra
            S.blend_result(S.direct_search(S.load_config()), S.load_config(), full=True)
            S.write_vocab()
        S.write_json(S.SITE_STORES, {**HOUSE_STORES, **(S.read_json(S.SITE_STORES, {}) or {})})  # o servidor de verdade lê do arquivo
        self.port = free_port()
        env = dict(os.environ, OFERTAS_DATA=self.folder, OFERTAS_PORT=str(self.port), OFERTAS_ALLOW_ALL="1",
                   OFERTAS_MEDIA=os.path.join(self.folder, "media"), OFERTAS_SHARE=os.path.join(self.folder, "share"), OFERTAS_HA_API="http://127.0.0.1:9/api",
                   OFERTAS_HA_WS="ws://127.0.0.1:9/websocket", SUPERVISOR_TOKEN="", OFERTAS_ESPERA_COTA="0", OFERTAS_SYNC_SEG="3600")
        self.stores.route_list.setdefault("/overpass", lambda p: {"elements": []})  # o mapa responde, e não há nada perto; quem quer lojas troca
        env.update(self.stores.env_services() if self.service_list else {**self.stores.env(), "OFERTAS_OVERPASS": self.stores.base + "/overpass"})
        if self.ha:
            env.update(self.ha.env())
        env.update(self.env_extra)
        self.exit_ = open(os.path.join(TMP, f"servidor-{self.port}.log"), "w")
        self.proc = subprocess.Popen([sys.executable, os.path.join(APP, "server.py")], env=env, stdout=self.exit_, stderr=subprocess.STDOUT)
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", self.port), 0.2).close()
                break
            except OSError:
                time.sleep(0.1)
        self.url = f"http://127.0.0.1:{self.port}/"
        return self

    def __exit__(self, *a):
        self.proc.terminate()
        self.proc.wait(60)  # num computador ocupado, o Windows demora a soltar o processo
        self.exit_.close()
        if self.ha:
            self.ha.__exit__()
        self.stores.__exit__()

    def _saved(self, name):
        for _ in range(20):  # no Windows, abrir o arquivo bem na hora em que o servidor o troca dá «acesso negado»: lê de novo
            try:
                return self.S.read_json(os.path.join(self.folder, name), {})
            except PermissionError:
                time.sleep(0.05)
        return self.S.read_json(os.path.join(self.folder, name), {})

    def saved_config(self):
        return self._saved("config.json")

    def saved_offers(self):
        return self._saved("ofertas.json")

    def api(self, method, full_path, body=None):
        """Um pedido direto à API do servidor (para preparar o cenário ou conferir)."""
        import urllib.request
        req = urllib.request.Request(self.url + full_path.lstrip("/"), method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read() or b"null")


async def waits(pg, js, ms=8000):
    """Espera uma condição na página (sem sleep fixo), até 8 s; quem espera a busca nas lojas passa um tempo maior."""
    await pg.wait_for_function(js, timeout=ms)


CONFIG_TABS = ("integracoes", "casa", "dados", "aparencia", "opcoes")  # A Casa é uma aba das Configurações


async def was_saved(app, cond, s=8):
    """Espera o servidor gravar: a tela muda na hora, e o arquivo, um pouco depois (mais ainda com o computador ocupado)."""
    for _ in range(int(s * 10)):
        try:
            if cond(app.saved_config()):
                return True
        except Exception:  # noqa: BLE001 (o que se espera ainda não está lá)
            pass
        await asyncio.sleep(0.1)
    return False


async def open_more(pg, where, computer=False):
    """Mais é um menu: abre Mais pela barra de baixo (no computador, pela lateral) e a linha da tela (casa, lojas, config ou sobre). Uma aba de
    Configurações (integracoes, dados, aparencia, opcoes) abre Configurações nessa aba. No computador, a Reposição abre pela barra lateral (ela
    sai do Mais); Os Gráficos e o Relatório também."""
    if computer and where in ("reposicao", "graficos", "relatorio"):
        await pg.click(f'#sidebar [data-lado="{where}"]')
        return
    await pg.click('#sidebar [data-lado="mais"]' if computer else '.tabbar [data-view="mais"]')
    # vindo de outra tela de Mais, a entrada dela no histórico é desfeita (history.back): espera antes de abrir a nova
    await waits(pg, "() => !(history.state && history.state.tela) && !document.getElementById('more-menu').hidden")
    screen = "config" if where in CONFIG_TABS else where
    await pg.click(f'#more-menu [data-mais="{screen}"]')
    if screen == "config":
        await pg.click("#tab-" + where)


async def open_sources(pg, *which_ones):
    """Em Integrações, abre o Mais fontes de preço, que nasce fechado, e as linhas pedidas ("shopee", "ali", "serp", "google", "brave", "ml" e
    "insta"); sem nenhuma, todas as que estão à vista."""
    if await pg.get_attribute("#h-fontes > .fold-btn", "aria-expanded") == "false":
        await pg.click("#h-fontes")
    for f in which_ones or ("shopee", "ali", "serp", "google", "brave", "ml", "insta"):
        b = pg.locator(f'#sources [data-fonte="{f}"] > .grouping-l')
        if await b.is_visible() and await b.get_attribute("aria-expanded") == "false":
            await b.click()


NEW_OPEN = "() => { const i = document.querySelector('#window-body #new-item'); return !!(i && i.getClientRects().length); }"


async def new_entry(pg):
    """O Adicionar é a janela Novo item: o + de baixo (no computador, o Adicionar do alto). Aberta, fica."""
    if await pg.evaluate(NEW_OPEN):
        return
    await pg.locator('#tabAdd:visible, [data-acao="adicionar"]:visible').first.click()
    await waits(pg, NEW_OPEN)


async def add(pg, name, where=None, other=False):
    """Abre o Novo item (se fechado), escreve o nome e toca no Adicionar (outro: no Adicionar e abrir outro)."""
    await new_entry(pg)
    if where is not None:
        await pg.click(f'#new-aisle-choice [data-v="{where}"]')  # O Onde comprar em botões
    await pg.fill("#new-item", name)
    await pg.click("#add-other" if other else "#addOk")


# as abas: o papel, a altura, quantas têm ícone e se todas cabem inteiras na barra
TABS = """(sel) => { const t = document.querySelector(sel), bs = [...t.querySelectorAll('button')], r = t.getBoundingClientRect();
  return {papel: [t.getAttribute('role'), bs[0].getAttribute('role')], marcadas: bs.filter((b) => b.getAttribute('aria-selected') === 'true').length,
    alto: Math.round(r.height), icones: bs.filter((b) => b.querySelector('svg') && b.querySelector('svg').getBoundingClientRect().width > 0).length, letra: getComputedStyle(bs[0]).fontSize,
    cabe: t.scrollWidth <= t.clientWidth + 1 && bs.every((b) => b.scrollWidth <= b.clientWidth + 1 && b.getBoundingClientRect().right <= r.right + 1)}; }"""


# os recolhidos: a seta cinza de 18 px no fim da linha (aberto, para baixo; fechado, para o lado), sem o triângulo no começo, com pelo menos 40 px de
# altura e a letra de 15 px
FOLDS = """(sel) => [...document.querySelectorAll(sel)].filter((d) => d.getClientRects().length).map((d) => { const s = d.querySelector(':scope > summary'), a = getComputedStyle(s, '::after'), b = getComputedStyle(s, '::before').content,
    gira = a.transform === 'none' || a.transform === 'matrix(1, 0, 0, 1, 0, 0)' ? 0 : -90, r = s.getBoundingClientRect(), c = getComputedStyle(s);
  return [s.textContent.trim().slice(0, 30), (b === 'none' || b === 'normal') && !/[\\u25b8\\u25be]/.test(s.textContent) && a.width === '18px' && a.content !== 'none' && gira === (d.open ? 0 : -90)
    && r.height >= 40 && c.fontSize === '15px' && c.fontWeight === '500']; })"""


async def open_have(pg, store):
    """O «O que eu tenho aqui» de uma loja, pela linha dela ou pelas Ações. Devolve a janela."""
    button = pg.locator(f'#stores-cats [data-have="{store}"]')
    if not await button.count():
        await open_actions(pg.locator("#stores-cats li.row", has=pg.locator(f'input[data-rede="{store}"], input[data-mkt="{store.removeprefix("mkt:")}"]')))
    await button.first.click()
    await pg.wait_for_selector("#window .have-form")
    return pg.locator("#window .have-form")


async def open_actions(root):
    """As Ações de uma oferta ou de uma loja (o botão que mostra os outros embaixo): `raiz` é a página ou a linha; vale a primeira. Aberta, fica."""
    b = root.locator(".opener-actions").first
    if await b.get_attribute("aria-expanded") == "false":
        await b.click()


# todos os avisos desde o listens_notices: um que chega sozinho («Ofertas atualizadas») pode passar por cima do que o teste espera
LISTENS_NOTICES = """() => { const t = document.getElementById('toast'), diz = () => (t.querySelector('.toast-m') || t).textContent.replace(/\\s+/g, ' ').trim();
  if (window._olhoAvisos) window._olhoAvisos.disconnect(); window._avisos = [];
  window._olhoAvisos = new MutationObserver(() => window._avisos.push(diz())); window._olhoAvisos.observe(t, {childList: true, characterData: true, subtree: true}); }"""


async def listens_notices(pg):
    """Antes do toque: guarda daqui em diante a frase de cada aviso."""
    await pg.evaluate(LISTENS_NOTICES)


async def did_notify(pg, sentence, s=8):
    """Espera a frase entre os avisos desde o listens_notices. Devolve ela, ou a lista do que apareceu (para o FAIL dizer)."""
    seen_items = []
    for _ in range(int(s * 10)):
        seen_items = await pg.evaluate("() => window._avisos || []")
        if sentence in seen_items:
            return sentence
        await asyncio.sleep(0.1)
    return seen_items


async def close_dialog(pg):
    """O X da janela aberta; o «Salvar as mudanças?», se vier, descarta. Espera a entrada dela sair do histórico."""
    if await pg.locator("#window").is_hidden():
        return
    await pg.click("#window-x")
    if await pg.locator("#leave-window").is_visible():
        await pg.click("#leave-discard-button")
    await waits(pg, "() => document.getElementById('window').hidden && !(history.state && history.state.janela)")


# O mesmo toque antes do fill de um Locator (o pg.fill, no pagina)
from playwright.async_api import Locator as _Locator  # noqa: E402
import contextlib

_loc_fill = _Locator.fill


async def _fill_with_tap(self, value, **kw):
    with contextlib.suppress(Exception):
        await self.dispatch_event("pointerdown", {"pointerType": "touch"}, timeout=kw.get("timeout"))
    return await _loc_fill(self, value, **kw)


_Locator.fill = _fill_with_tap


async def page(p, width=390, height=844, dark_tone=True, args=None, permissions=None, tap=True, group="nenhum", without_csp=False, open_items=False, top_edge=True):
    """without_csp: a página sem a CSP do app (o bypass_csp do Playwright), só para os testes da cobertura (o on_the_inside): o window.ECO_T lê o escopo da
    página com o eval, que o script-src da 1.94.13 recusa. Os outros visuais abrem com a CSP. abertos: as Ações e as Outras opções de cada item da
    lista já abertas, como a pessoa que tocou nelas (o app lembra até sair), para os testes de outras partes do cartão. alto: o Agrupar por, o Ver
    como e o Filtros das Lojas já abertos, como a pessoa que tocou neles (na primeira vez nascem fechados no celular); alto=False é a primeira vez
    (o first_time do ec_group_by)."""
    b = await p.chromium.launch(args=args or [])
    ctx = await b.new_context(viewport={"width": width, "height": height}, device_scale_factor=2,
                              color_scheme="dark" if dark_tone else "light", has_touch=tap, permissions=permissions or [],
                              accept_downloads=True, bypass_csp=without_csp)
    ctx.set_default_timeout(8000)  # um clique ou uma leitura que não acha o que procura desiste em 8 s, não nos 30 s do Playwright
    # A Minha lista começa agrupada (Onde comprar ou Loja); os testes de outras partes olham a lista de sempre (Agrupar por Nenhum), a menos que
    # escolham outra coisa (o ec_group_by passa agrupar=None)
    if group is not None:
        await ctx.add_init_script("try{var k='ofertas-bairro:ui',u=JSON.parse(localStorage.getItem(k))||{};if(!('agrupar' in u)){u.agrupar=%s;localStorage.setItem(k,JSON.stringify(u));}}catch(e){}" % json.dumps(group))
    if top_edge:
        await ctx.add_init_script("try{var k='ofertas-bairro:ui',u=JSON.parse(localStorage.getItem(k))||{};['agruparFechado','verFechado','repAgruparFechado','lojasFiltrosFechado','relFiltrosFechado']"
                                  ".forEach(function(x){if(!(x in u))u[x]=false;});localStorage.setItem(k,JSON.stringify(u));}catch(e){}")
    if open_items:
        await ctx.add_init_script("new MutationObserver(function(){document.querySelectorAll('#wish details.i-actions-detail:not([open]),#wish details.i-more:not([open])')"
                                  ".forEach(function(d){d.open=true;});}).observe(document,{childList:true,subtree:true});")
    pg = await ctx.new_page()
    # No celular, o calm_keyboard só deixa o app pôr o foco num campo depois do toque nele (nada abre o teclado sozinho); o pg.fill dos testes põe o
    # foco sem tocar, então ele toca antes, como a pessoa faz
    _fill = pg.fill

    async def fill(selector, value, **kw):
        try:
            await pg.dispatch_event(selector, "pointerdown", {"pointerType": "touch"}, timeout=kw.get("timeout"))
        except Exception:
            pass  # o campo que não está na tela: o fill de sempre diz por quê
        return await _fill(selector, value, **kw)
    pg.fill = fill
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    return b, pg


# ---------- código de barras em PNG (cinza, 8 bits), sem PIL ----------
_L = ["0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011"]
_G = ["".join("1" if c == "0" else "0" for c in x)[::-1] for x in _L]
_R = ["".join("1" if c == "0" else "0" for c in x) for x in _L]
_P = ["LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL"]


def ean_bits(c):
    if len(c) == 8:
        return "101" + "".join(_L[int(x)] for x in c[:4]) + "01010" + "".join(_R[int(x)] for x in c[4:]) + "101"
    b = "101" + "".join((_L if _P[int(c[0])][i] == "L" else _G)[int(x)] for i, x in enumerate(c[1:7])) + "01010"
    return b + "".join(_R[int(x)] for x in c[7:]) + "101"


def code_png(code, module=4, height=160, rotate=0, blur=0, noise=0.0, light_power=True, background=(900, 640), seed=1):
    """PNG com o código no meio de um fundo maior. girar: 0, 90 ou 180; borrar: raio da média; ruido: fração de pontos."""
    rnd = random.Random(seed)
    bits = ean_bits(code)
    w_code = (len(bits) + 22) * module
    W, H = background
    img = [[150 + (60 * x // W if light_power else 0) for x in range(W)] for _ in range(H)]
    x0, y0 = (W - w_code) // 2, (H - height - 20) // 2
    for y in range(y0 - 10, y0 + height + 20):
        for x in range(x0, x0 + w_code):
            img[y][x] = 250
    for i, b in enumerate(bits):
        if b == "1":
            for y in range(y0, y0 + height):
                for x in range(x0 + (11 + i) * module, x0 + (12 + i) * module):
                    img[y][x] = 20
    if blur:
        r = blur
        for y in range(H):
            row, acc = img[y], []
            s = sum(row[:r])
            for x in range(W):
                if x + r < W:
                    s += row[x + r]
                if x - r - 1 >= 0:
                    s -= row[x - r - 1]
                n = min(W - 1, x + r) - max(0, x - r) + 1
                acc.append(s // n)
            img[y] = acc
    if noise:
        for _ in range(int(W * H * noise)):
            img[rnd.randrange(H)][rnd.randrange(W)] = rnd.randint(0, 255)
    if rotate == 180:
        img = [row[::-1] for row in img[::-1]]
    elif rotate == 90:
        img = [list(c) for c in zip(*img[::-1])]
    H, W = len(img), len(img[0])
    uncooked = b"".join(b"\x00" + bytes(row) for row in img)

    def block(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + block(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 0, 0, 0, 0)) + block(b"IDAT", zlib.compress(uncooked, 6)) + block(b"IEND", b"")
