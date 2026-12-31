"""O Salvar sempre à vista: abre TODAS as janelas com botões de baixo, em 390, 320 e 1280 px, com o roteiro dos 8 apps (tests/window_footer.py): os
botões presos no fim da janela, nunca fora da tela nem embaixo de nada, e a linha em cima deles só com mais para baixo. Daqui: 18 px do último
campo (ou texto) até os botões; a tela baixa, do teclado aberto, em que os botões rolam com o resto e o título fica; o aviso, que vai para o alto
e não cobre os botões; e nenhuma janela nova de fora desta lista (cada função do app.js que desenha um pé tem de estar aqui). A casa, a nota e as
respostas da IA são inventadas."""
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from e2e_lib import INV_FAKE, INV_T, TESTS, Run, helpers  # noqa: E402
from window_footer import Foot  # noqa: E402

APP = os.path.join(TESTS, "..", "app", "web", "app.js")
BOOT = "if (!PREVIEW || window.INV_BACKEND) boot();"
KEY = "35261111222333000181550010000123451000123459"
SOURCES = "fontes: [{ url: 'https://exemplo.com.br/a', site: 'Exemplo' }]"
NEW_LIST = "novidades: [1, 2, 3, 4, 5, 6].map((n) => ({ titulo: 'Novidade ' + n, texto: 'O que mudou na versão ' + n + ', com o que dá para fazer agora.', fonte: 'https://exemplo.com.br/' + n }))"
APPS = "[1, 2, 3, 4, 5, 6, 7, 8].map((n) => ({ id: 'a' + n, nome: 'App Exemplo ' + n, pacote: 'p.a' + n }))"

# cada janela com botões de baixo: a função do app.js que a desenha, o nome e como abrir (T é o app por dentro, C a casa)
DIALOGS = [
    ("confirmBox", "Confirmar", "T.confirmBox({ title: 'Apagar a Mesa de jantar?', body: 'Ela vai para a lixeira.', ok: 'Apagar', danger: true })"),
    ("askSave", "Salvar ou descartar", "T.askSave()"),
    ("attachmentRead", "Ler com a IA", "F('POST', '/ler$', { sugestoes: { comprado_em: '2026-03-10', valor: 1200, loja: 'Loja Exemplo', garantia_ate: '2027-03-10' } }); T.attachmentRead(C.anexo.id, C.anexo.anexos[0].file)"),
    ("openSaleBy", "À venda", "T.openSaleBy(C.casa)"),
    ("openSaleBy", "À venda, vários", "T.openSaleBy(C.varios)"),
    ("openDevices", "Aparelhos do Home Assistant", "F('GET', '^api/aparelhos$', { aparelhos: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((n) => ({ ids: ['d' + n], nome: 'Sensor ' + n, marca: 'Marca X', modelo: 'S' + n, "
     "area: 'Sala', comodo: 'sala', pilha: null, item: '' })) }); T.openDevices(); await ate(() => topo() && topo().querySelector('[data-ap]'))"),
    ("openEmailInvoice", "Procurar no e-mail", "Object.assign(T.S.settings, { correria: true, anexos: true, nota_email: true }); T.S.nota = { tem: true, meu: true }; "
     "F('POST', '/nota$', { emails: [1, 2, 3, 4, 5, 6].map((n) => ({ id: 'm' + n, de: 'Loja Exemplo', assunto: 'Compra ' + n, dia: '2026-03-10', arquivos: ['nota.pdf'] })) }); "
     "T.openEmailInvoice(C.casa.id); await ate(() => topo() && topo().querySelector('[data-email]'))"),
    ("openPart", "Nova peça", "T.openPart(C.ele)"),
    ("openPart", "Editar peça", "T.openPart(C.ele, { id: 'p1', nome: 'Filtro de água', codigo: 'F123', cada: 45 })"),
    ("openWhy", "Por que vocês amam", "T.openWhy(C.amado)"),
    ("openDislike", "Novo odiado", "T.openDislike('odiados')"),
    ("openDislike", "Editar gosto", "T.openDislike('odiados', { tipo: 'marca', nome: 'Rex', por: 'Cheiro forte', id: 'x1' })"),
    ("openReplace", "Substituir", "T.openReplace(C.cons)"),
    ("pasteMessage", "Substituir, Colar mensagem", "T.openReplace(C.cons); await dorme(200); await clica('[data-sb-imp=\"texto\"]', 250)"),
    ("openDurationRow", "Duração", "T.openDurationRow(C.cons.id)"),
    ("batchDialog", "Alterar vários à venda", "T.selEditSale(C.varios)"),
    ("openSold", "Vendido", "T.openSold(C.casa)"),
    ("openStopRest", "Parar o resto", "F('GET', '/ficou$', { itens: [1, 2, 3, 4, 5, 6].map((n) => ({ id: 'x' + n, app: 'CronologIA', tipo: 'evento', nome: 'Manutenção ' + n, diz: 'a cada 6 meses' })), mudos: [] }); "
     "T.S.sold = [{ ...C.casa, id: 'v1', soldAt: '2026-11-01T10:00:00' }]; T.openStopRest('v1'); await ate(() => topo() && topo().querySelector('[data-ficou]'))"),
    ("batchDialog", "Alterar vários itens", "T.SEL = new Set(C.varios.map((x) => x.id)); T.SEL_SCREEN = 'room'; T.selEdit()"),
    ("batchDialog", "Alterar bens", "T.selEditAssets(C.varios)"),
    ("batchDialog", "Alterar consumíveis", "T.selEditConsumables(C.todosCons)"),
    ("confRest", "Terminar a conferência", "T.confRest(18)"),
    ("openMerge", "Juntar itens", "T.SEL = new Set(C.varios.map((x) => x.id)); await T.openMerge(C.varios, document.createElement('button'))"),
    ("footResearch", "Recursos", "F('GET', 'api/recursos\\\\?item=', { recursos: [1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => ({ nome: 'Recurso ' + n, detalhe: 'O que ele faz' })), fonte: 'https://exemplo.com.br/manual', site: 'Exemplo' }); T.openRec(C.ele)"),
    ("footResearch", "Parecer", f"F('GET', 'api/parecer\\\\?item=', {{ nota: 4, resumo: 'Rende bastante', fortes: ['Barato', 'Rende'], fracos: ['Cheiro forte'], dicas: ['Dilua na água'], alternativas: [{{ nome: 'Outra marca', porque: 'mais barata' }}], {SOURCES}, preco: 'R$ 10', at: '2026-11-01T10:00:00' }}); T.openPair(C.cons)"),
    ("footResearch", "Preço de mercado", f"F('GET', 'api/mercado\\\\?item=', {{ preco_medio: 777, preco_min: 600, preco_max: 900, resumo: 'Usados em bom estado', at: '2026-11-01T10:00:00', {SOURCES} }}); T.openGrocery(C.ele)"),
    ("footResearch", "Manual", f"T.S.busca = {{ ...T.S.busca, modo: 'correria' }}; F('GET', 'api/manual\\\\?item=', {{ r: {{ resumo: 'O manual oficial da marca.', recall: {{ ha: false }}, manual: {{ url: 'https://exemplo.com.br/manual.pdf', titulo: 'Manual do modelo' }}, {SOURCES} }}, ia: 'gemini', em: '2026-11-01T10:00:00' }}); T.openManual(C.ele)"),
    ("footResearch", "Novidades de um item", f"T.newsOv = null; F('GET', '^api/news$', {{ itens: {{ [C.ele.id]: {{ news: {{ {NEW_LIST} }}, at: '' }} }} }}); T.openNews(C.ele)"),
    ("footResearch", "Novidades de um item, procurando", "T.newsOv = null; F('GET', '^api/news$', { itens: {} }); F('POST', '^api/news$', { id: 'j1' }); F('GET', '^api/news/j1$', { stage: 'busy' }); T.openNews(C.ele)"),
    ("footResearch", "Novidades de um app", f"T.S.settings.news_apps = true; T.newsOv = null; T.openAppNews({{ pacote: 'com.exemplo.app', nome: 'App Exemplo', res: {{ news: {{ {NEW_LIST} }}, at: '' }} }})"),
    ("footResearch", "Novidades de um app, procurando", "T.S.settings.news_apps = true; F('POST', '^api/news/app$', { id: 'a1' }); F('GET', '^api/news/a1$', { stage: 'busy' }); T.openAppNews({ pacote: 'com.exemplo.novo', nome: 'Novo Exemplo' })"),
    ("openNewPc", "Novo app do computador", "T.openNewPc(false)"),
    ("openAppName", "Renomear app", "T.openAppName({ nome: 'App Exemplo', pacote: 'com.exemplo.app' })"),
    ("openAppsFinder", "Encontrar apps", "T.openAppsFinder()"),
    ("openAppsFinder", "Encontrar apps, a lista", f"F('POST', '^api/news/apps/ler$', {{ apps: {APPS} }}); T.openAppsFinder(); await dorme(80); escreve('[data-af-in]', 'App Exemplo'); await clica('[data-af-act=\"ler\"]', 250)"),
    ("openCatName", "Nova categoria", "T.openCatName()"),
    ("needAi", "Leitura por IA", "T.aiCache = { at: Date.now() + 1e9, data: { ready: false, reason: 'none', entities: [] } }; T.needAi()"),
    ("roomPhotoPicker", "Fotos do cômodo", "T.roomPhotoPicker('sala')"),
    ("webPhotoSearch", "Buscar foto na internet", "F('POST', '^api/web-photos$', { id: 'u1' }); F('DELETE', '^api/web-photos/', {}); F('GET', '^api/web-photos/u1$', { stage: 'done', product: { name: 'Produto Exemplo', value: 99 }, results: [0, 1, 2, 3, 4, 5].map((n) => ({ n, site: 'exemplo.com', w: 90, h: 80 })) }); T.webPhotoSearch({ name: 'Exemplo', fills: () => ({ name: 'Produto Exemplo' }) }); await dorme(500)"),
    ("openNewTask", "Nova tarefa no ResolvIA", "F('GET', '^api/resolvia/listas$', { listas: [{ id: 'l1', nome: 'Casa', cor: '#3366cc', prazo: true }, { id: 'l2', nome: 'Mercado', app: true }] }); T.openNewTask(C.casa); await dorme(200)"),
    ("itemSheetHtml", "A ficha", "location.hash = '#/i/' + C.casa.id; await ate(() => topo()); await dorme(300)"),
    ("itemSheetHtml", "A ficha de um consumível", "location.hash = '#/i/' + C.cons.id; await ate(() => topo()); await dorme(300)"),
    ("openIdentify", "Identificar com IA", "F('POST', '^api/ai/item$', { item: { name: 'Nome pela IA', details: 'Detalhes pela IA', cat: C.casa.cat, value: 900, resumo: 'O que a IA viu na foto.' } }); T.openIdentify(C.casa); await dorme(250)"),
    ("moveItem", "Mover", "T.moveItem(C.casa)"),
    ("openEditor", "Novo item", "T.openEditor({ room: 'sala' })"),
    ("pasteMessage", "Novo item, Colar mensagem", "T.openEditor({ room: 'sala' }); await dorme(200); await clica('[data-ed=\"paste\"]', 250)"),
    ("openEditor", "Editar item", "T.openEditor({ item: C.casa })"),
    ("openEditor", "Editar consumível", "T.openEditor({ item: C.cons })"),
    ("openCatalog", "Catalogar com IA", "await T.openCatalog()"),
    ("openCatalog", "Catalogar com IA, a revisão", "F('POST', '^api/ai/identify$', { items: [1, 2, 3, 4].map((n) => ({ name: 'Objeto Exemplo ' + n, room: 'sala', cat: 'outros', value: 10 * n, qty: '1' })) }); await T.openCatalog({ file: C.casa.photos[0] }); await dorme(120); await clica('[data-ct=\"read\"]', 400)"),
    ("openCatalog", "Falar", "await T.openCatalog({ voice: true }); await ate(() => !/Abrindo/.test(topo().querySelector('.voice-state').textContent))"),  # o microfone que não abre redesenha os botões
    ("openRoomNew", "Novo cômodo", "T.openRoomNew()"),
    ("openRoomEdit", "Editar cômodo", "T.openRoomEdit('sala')"),
    ("openChartOrder", "Ordem dos cartões do Agora", "await naTela('#/', 'agora-ordem')"),
    ("openChartOrder", "Ordem dos cartões dos Gráficos", "await naTela('#/graficos', 'graf-ordem')"),
    ("openChartOrder", "Ordem dos cartões do Relatório", "await naTela('#/relatorio', 'rel-ordem')"),
    ("importFiles", "Importar", "window.INV_BACKEND = async () => { await dorme(60000); return {}; }; T.importFiles([new File(['x'.repeat(40)], 'casa.json', { type: 'application/json' })])"),
    ("openFiscalReceipt", "Nota fiscal, a conferência", "nota"),
    ("openFiscalReceipt", "Nota fiscal, o gasto", "gasto"),
    ("chooseVehicle", "Escolher o carro na Tabela FIPE", "F('GET', '^api/fipe/escolher', { itens: [{ id: '1', nome: 'Marca Exemplo' }] }); T.chooseVehicle(() => {}); await ate(() => topo().querySelector('[data-pick]')); "
        "topo().querySelector('[data-pick]').click(); await ate(() => topo().querySelector('[data-back]') && !topo().querySelector('[data-back]').hidden)"),
    ("readCode", "Ler código de barras", "T.readCode()"),
    ("openTag", "Imprimir etiqueta", "F('GET', '^api/etiqueta', { enderecos: [{ url: 'https://casa.exemplo.com.br', casa: false }, { url: 'http://homeassistant.local:8123', casa: true }] }); "
     "T.openTag('cozinha'); await ate(() => topo() && topo().querySelector('[data-etq-ok]'))"),
    ("openTag", "Imprimir etiqueta, sem o endereço", "F('GET', '^api/etiqueta', { enderecos: [] }); T.openTag('cozinha'); await ate(() => topo() && !topo().querySelector('[data-etq-de]'))"),
    ("openTouchTag", "Etiqueta de encostar", "T.openTouchTag('cozinha')"),
]
# a janela de cima, no começo, no meio e no fim: a linha em cima dos botões; e, no fim, do que está mais embaixo no miolo (um campo, um
# botão, a linha de uma lista, um texto) até os botões; por último, os botões na largura dos campos e com o texto inteiro
GAP = """async () => { const d = topo(); if (!d) return null; const p = [...d.querySelectorAll('.dlg-f')].pop(), m = d.querySelector('.dlg-b'), bs = p ? [...p.querySelectorAll('button, a')].filter((x) => x.offsetParent) : [], b = bs[0]; if (!b || !m) return null;
  const q = INV_T.dialogScroll(d), antes = q.scrollTop, rola = q.scrollHeight - q.clientHeight, linha = [];
  for (const y of [0, 0.5, 1]) { q.scrollTop = rola * y; await dorme(40); linha.push(!INVISIVEL.test(getComputedStyle(p).boxShadow)); }
  const naTela = (e) => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden' && !e.closest('.sr-only, .outside');
  let fim = -1e9, quem = '';
  for (const e of m.querySelectorAll('*')) { if (!naTela(e) || e.closest('.shut > .lbl')) continue; const s = getComputedStyle(e), r = e.getBoundingClientRect(); if (s.position === 'absolute' || s.position === 'fixed') continue;
    const cheio = e.matches('input, textarea, select, button, a, img, svg, video, li, .switch, .program, .field.shut') || (parseFloat(s.borderBottomWidth) > 0 && s.borderBottomStyle !== 'none') || s.backgroundColor !== 'rgba(0, 0, 0, 0)';
    let y = cheio ? r.bottom : -1e9;
    for (const t of e.childNodes) if (t.nodeType === 3 && t.data.trim()) { const g = document.createRange(); g.selectNodeContents(t); const w = [...g.getClientRects()]; if (w.length) y = Math.max(y, w[w.length - 1].bottom); }
    if (y > fim) { fim = y; quem = e.className && e.className.baseVal === undefined ? e.tagName + '.' + e.className : e.tagName; } }
  const R = (e) => e.getBoundingClientRect(), vao = Math.round((R(b).top - fim) * 10) / 10, s = getComputedStyle(m), c = R(m), fora = Math.round(Math.max(Math.abs(R(b).left - c.left - parseFloat(s.paddingLeft)), Math.abs(c.left + m.clientWidth - parseFloat(s.paddingRight) - Math.max(...bs.map((x) => R(x).right)))));
  const cortado = bs.filter((x) => x.scrollWidth > x.clientWidth + 1 || x.scrollHeight > x.clientHeight + 1 || [...x.querySelectorAll('span')].some((t) => t.scrollWidth > t.clientWidth + 1)).map((x) => x.innerText.trim());
  const esq = c.left + parseFloat(s.paddingLeft), dir = c.left + m.clientWidth - parseFloat(s.paddingRight), passa = [];
  for (const e of m.querySelectorAll('button, input, textarea, select, .chip, .pk, img, li, p')) { if (!naTela(e) || e.closest('.strip, .gal') || e.matches('.chip input, .sw input')) continue; const r = R(e), nome = (e.innerText || e.value || e.getAttribute('aria-label') || e.tagName).trim().slice(0, 30);
    if (r.right > dir + 1 || r.left < esq - 1) passa.push(nome + ' fora da largura');
    if (e.matches('button, .chip, .pk')) for (const x of e.querySelectorAll('span')) if (x.innerText && naTela(x) && (R(x).right > r.right - 2 || R(x).left < r.left + 2)) passa.push(nome + ' encosta na borda'); }
  q.scrollTop = antes; return { vao, quem: quem.slice(0, 60), rola, linha, fora, cortado, passa: [...new Set(passa)] }; }"""
# a tela baixa: o pé rola com o resto (não fica preso) e o título fica no alto
WRITE_OFF = """async () => { const d = topo(), c = d.querySelector('.dlg'), p = [...d.querySelectorAll('.dlg-f')].pop(), h = d.querySelector('.dlg-h'), q = INV_T.dialogScroll(d), t = (e) => e.getBoundingClientRect(), y0 = t(h).top; q.scrollTop = 0; await dorme(60);
  const embaixo = t(p).top > innerHeight - 4, rola = q.scrollHeight - q.clientHeight; q.scrollTop = q.scrollHeight; await dorme(120); const b = [...p.querySelectorAll('button, a')].filter((x) => x.offsetParent).pop(), r = t(b);
  const n = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2), tt = h.querySelector('h2'), k = t(tt), m = document.elementFromPoint(k.left + 8, k.top + k.height / 2);
  return { quem: q === c, rola, embaixo, titulo: Math.abs(t(h).top - y0) < 1 && !!m && h.contains(m), botao: r.bottom <= innerHeight + 0.5 && !!n && p.contains(n) }; }"""
NOTICE = """async () => { T = INV_T; document.querySelectorAll('#toasts .toast').forEach((x) => x.remove()); T.toast('Mesa de jantar foi para a Cozinha, com as fotos e os anexos', { action: 'Desfazer' }); await dorme(120);
  const a = document.querySelector('#toasts .toast').getBoundingClientRect(), d = topo(), p = [...d.querySelectorAll('.dlg-f')].pop(), bs = [...p.querySelectorAll('button, a')].filter((x) => x.offsetParent).map((b) => b.getBoundingClientRect());
  const e = document.elementFromPoint(a.left + 20, a.top + a.height / 2), out = [a.top >= 0 && a.top < 60, bs.some((b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom), !!e && !!e.closest('.toast')];
  document.querySelectorAll('#toasts .toast').forEach((x) => x.remove()); return out; }"""


def xml():
    items = [("SABAO EM PO 1KG", 2, 18.9), ("DETERGENTE NEUTRO 500ML", 3, 2.5), ("VELA DE CITRONELA", 1, 12.0), ("ABAJUR DE MESA", 1, 89.9), ("PANO DE PRATO", 4, 6.0), ("LAMPADA LED 9W", 5, 11.9)]
    det = "".join(f'<det nItem="{i}"><prod><cProd>{i}</cProd><cEAN>SEM GTIN</cEAN><xProd>{n}</xProd><uCom>UN</uCom><qCom>{q}</qCom><vUnCom>{v}</vUnCom><vProd>{q * v:.2f}</vProd></prod></det>' for i, (n, q, v) in enumerate(items, 1))
    return (f'<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe"><NFe><infNFe Id="NFe{KEY}"><ide><dhEmi>2026-11-03T10:00:00-03:00</dhEmi><nNF>12345</nNF><mod>55</mod></ide>'
            f'<emit><xNome>Loja da Praca</xNome></emit>{det}<total><ICMSTot><vNF>{sum(q * v for _, q, v in items):.2f}</vNF></ICMSTot></total></infNFe></NFe></nfeProc>')


def on_the_inside(pg):
    """O Run.por_dentro desta página (o roteiro comum não é async): o app.js chega com o window.INV_T, ao lado do boot."""
    def arrives(route):
        r = route.fetch()
        route.fulfill(status=r.status, headers={"content-type": "text/javascript; charset=utf-8"}, body=r.text().replace(BOOT, f"{INV_T};\n{BOOT}", 1))
    pg.route(re.compile(r"/app\.js(\?.*)?$"), arrives)
    pg.reload()
    pg.wait_for_function("window.INV_T && INV_T.D && INV_T.D.items && INV_T.D.items.length > 0 && document.querySelector('#view > *')")
    pg.evaluate(INV_FAKE)
    pg.evaluate("""() => { const T = window.INV_T, D = T.D; window.INVISIVEL = /^none$|[/,] 0\\)/; // a sombra que não se vê
      const acha = (n) => D.items.find((x) => x.name === n);
      window.escreve = (s, v) => { const e = topo().querySelector(s); e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })); };
      window.C = { casa: D.itemById.get('sal-001'), ele: D.pat.find((x) => x.cat === 'eletronicos' && x.photos.length), varios: D.pat.filter((x) => x.room === 'cozinha').slice(0, 5), anexo: D.itemById.get('var-002'),
        cons: acha('Sabão em pó'), amado: acha('Creme de barbear'), todosCons: D.consItems.slice() };
      window.naTela = async (h, ato) => { location.hash = h; await ate(() => document.querySelector(`#view [data-act="${ato}"]`)); await dorme(150); document.querySelector(`#view [data-act="${ato}"]`).click(); };
      window.fechaTudo = async () => { while (T.stack.length) { const n = T.stack.length; T.requestClose(T.stack[n - 1], { force: true }); if (!await ate(() => T.stack.length < n, 3000)) break; } if (location.hash !== '#/') { location.hash = '#/'; await dorme(200); } await dorme(60); };
      window.abreJanela = async (f) => { await fechaTudo(); Flimpa(); delete window.INV_BACKEND; window.INV_WEB_IMG = () => T.src(C.casa.photos[0]); T.aiCache = { at: Date.now() + 1e9, data: { ready: true, entities: [] } };
        await f(T); await ate(() => topo(), 4000); await dorme(60); }; }""")


class Dialogs:
    """A lista do roteiro comum: cada uma abre e, antes de ele medir, mede daqui os 18 px."""
    def __init__(self, r, file):
        self.r, self.file, self.gaps = r, file, {}

    def on_the_inside(self, pg):
        pg.on("pageerror", lambda e: self.r.logs.append(f"[pageerror] {e}"))
        on_the_inside(pg)

    def opens(self, pg, how):
        if how in ("nota", "gasto"):
            pg.evaluate("""async (gasto) => { await abreJanela(async (T) => { const v = await T.API.get('api/nfce/estado');
              if (gasto) v.gerencia = { ligado: true, contas: [1, 2, 3, 4].map((n) => ({ id: 'c' + n, nome: 'Banco ' + n, cartao: n % 2 === 0 })), categorias: [1, 2, 3, 4, 5, 6, 7, 8].map((n) => ({ id: 'k' + n, nome: 'Categoria ' + n })) };
              F('GET', '^api/nfce/estado$', v); T.openFiscalReceipt(); await ate(() => topo() && topo().querySelector('#nfce-file')); await dorme(200); }); }""", how == "gasto")
            pg.set_input_files("dialog[open] #nfce-file", self.file)
            pg.wait_for_selector("dialog[open] .nfce-li")
            if how == "gasto":
                pg.locator('dialog[open] [data-nfce="ir-fin"]').click()
                pg.wait_for_selector("dialog[open] .nfce-gerencia")
                pg.evaluate("async () => { const c = topo().querySelector('#nfce-gerencia-on'); if (!c.checked) c.click(); await dorme(120); const k = topo().querySelector('[data-nfce=\"ger-forma\"][data-v=\"credito\"]'); if (k) k.click(); await dorme(120); }")
            return
        pg.evaluate(f"async () => abreJanela(async (T) => {{ {how}; }})")

    def errors(self):
        out = []
        for (n, w), v in sorted(self.gaps.items()):
            if not v:  # sem botões por enquanto (as Novidades de um app, procurando)
                continue
            wants = [True, v["linha"][1], False] if v["rola"] > 2 else [False] * 3
            out += [f"{n} ({w} px): {o}" for bad, o in ((not 17 <= v["vao"] <= 23, f"{v['vao']} px depois de {v['quem']}"), (v["fora"] > 1, f"{v['fora']} px fora da largura dos campos"),
                                                         (v["cortado"], f"cortado: {v['cortado']}"), (v["passa"], f"{v['passa']}"), (v["linha"] != wants, f"a linha {v['linha']}, rolando {v['rola']} px")) if bad]
        return out

    def item_list(self):
        def single(name, how):
            def goes(pg):
                self.opens(pg, how)
                pg.wait_for_timeout(350)
                self.gaps[(name, pg.viewport_size["width"])] = pg.evaluate(GAP)
            return goes
        return [(name, single(name, how)) for _, name, how in DIALOGS]


def home(r):
    """O app no ar com a casa de teste, os consumíveis e um anexo; devolve o arquivo da nota fiscal."""
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True, "garantia": True, "anexos": True, "zones": True})
    r.api("POST", "api/rooms", {"kind": "consumiveis"})
    for name, dur in (("Sabão em pó", 30), ("Creme de barbear", 60), ("Pilhas do controle", 90), ("Detergente neutro", 0)):
        it = r.api("POST", "api/items", {"room": "consumiveis", "name": name, **({"dur": dur} if dur else {})})["item"]
        if name.startswith("Creme"):
            r.api("POST", f"api/items/{it['id']}/gosto", {"gosto": "amei", "porque": "Cheiro suave"})
    st, _, _ = r.app.request("POST", "api/items/var-002/anexos?nome=Nota%20da%20bicicleta.pdf", raw=b"%PDF-1.4\n%%EOF", headers={"Content-Type": "application/octet-stream"})
    r.check(st in (200, 201), f"o anexo de um item ({st})")
    file = os.path.join(tempfile.mkdtemp(prefix="inv-pe-"), "nota.xml")
    with open(file, "w", encoding="utf-8") as f:
        f.write(xml())
    return file


def main():
    r = Run("pe")
    try:
        with open(APP, encoding="utf-8") as f:
            rows = f.read().replace("\r\n", "\n").split("\n")
        where, owner_person = set(), ""
        for l in helpers.screen_source().replace("\r\n", "\n").split("\n"):  # como foi escrita, em partes
            m = re.match(r"(?:async )?function (\w+)\(", l) or re.match(r"const (\w+) = (?:async )?\(", l)
            owner_person = m.group(1) if m else owner_person
            if 'class="dlg-f' in l:
                where.add(owner_person)
        r.eq(sorted(where ^ {f for f, _, _ in DIALOGS}), [], "toda janela do app.js com botões de baixo está nesta lista (e só elas)")
        r.eq(sum(BOOT in l for l in rows), 1, "a linha do boot(), por onde o teste entra")

        file = home(r)

        # -- as medidas dos 8 apps, em 390, 320 e 1280 px; e a linha também sem o movimento reduzido
        js = Dialogs(r, file)
        ruler = Foot(r.base + "#/", js.item_list(), dialog="dialog[open]", foot=".dlg-f", is_ready="#view > *", before=js.on_the_inside, context={"bypass_csp": True, "reduced_motion": "reduce"})
        for e in ruler.measure():
            r.check(False, e)
        r.check(len(ruler.seen_items) == len(DIALOGS) * 3, f"{len(DIALOGS)} janelas em 3 larguras")
        r.eq(js.errors(), [], "em cada uma: 18 px do último campo ou texto até os botões, os botões na largura dos campos e com o texto inteiro, a linha só com mais para baixo; e nada no miolo passa da largura")
        they_scroll = sorted({n for (n, w), v in js.gaps.items() if v and v["rola"] > 60})
        r.check(len(they_scroll) >= 12, f"{len(they_scroll)} janelas compridas, com o que rolar por trás dos botões")

        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            # -- a linha em cima dos botões, com o movimento de sempre: aparece com mais para baixo e some no fim
            for stays_quiet in ("no-preference", "reduce"):
                ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="pt-BR", timezone_id="America/Sao_Paulo", bypass_csp=True, reduced_motion=stays_quiet)
                pg = ctx.new_page()
                pg.goto(r.base + "#/")
                js.on_the_inside(pg)
                js.opens(pg, "T.openEditor({ item: C.casa })")
                pg.wait_for_timeout(450)
                row = pg.evaluate("""async () => { const d = topo(), q = INV_T.dialogScroll(d), p = d.querySelector('.dlg-f'), out = [];
                  for (const y of [0, 0.5, 1]) { q.scrollTop = (q.scrollHeight - q.clientHeight) * y; await dorme(80); out.push(!INVISIVEL.test(getComputedStyle(p).boxShadow)); } return out; }""")
                r.eq(row, [True, True, False], f"[{stays_quiet}] a linha em cima do Salvar: com mais para baixo, sim; no fim, não")
                js.opens(pg, "T.openRoomNew()")
                pg.wait_for_timeout(350)
                r.check(pg.evaluate("INVISIVEL.test(getComputedStyle(topo().querySelector('.dlg-f')).boxShadow)"), f"[{stays_quiet}] numa janela curta, sem linha")
                # -- o aviso com a janela aberta: no alto, sem cobrir os botões
                for size in ((390, 844), (320, 568), (1280, 720)):
                    pg.set_viewport_size({"width": size[0], "height": size[1]})
                    for how in ("T.openEditor({ item: C.casa })", "T.openRoomNew()", "T.moveItem(C.casa)"):
                        js.opens(pg, how)
                        pg.wait_for_timeout(250)
                        r.eq(pg.evaluate(NOTICE), [True, False, True], f"[{stays_quiet} {size[0]}] {how.split('(')[0][2:]}: o aviso no alto, à vista, sem cobrir os botões")
                ctx.close()
            # -- a tela baixa (o teclado aberto, ou o celular deitado): os botões rolam com o resto e o título fica
            for size in ((390, 400), (700, 360)):
                ctx = b.new_context(viewport={"width": size[0], "height": size[1]}, is_mobile=True, has_touch=True, locale="pt-BR", timezone_id="America/Sao_Paulo", bypass_csp=True, reduced_motion="reduce")
                pg = ctx.new_page()
                pg.goto(r.base + "#/")
                js.on_the_inside(pg)
                for name in ("Editar item", "Novo item", "A ficha", "Editar cômodo", "Mover", "Alterar vários itens", "Catalogar com IA, a revisão", "Nota fiscal, a conferência"):
                    js.opens(pg, next(c for _, n, c in DIALOGS if n == name))
                    pg.wait_for_timeout(350)
                    v = pg.evaluate(WRITE_OFF)
                    r.eq([v["quem"], v["rola"] > 60, v["embaixo"], v["titulo"], v["botao"]], [True, True, True, True, True], f"[{size[0]}×{size[1]}] {name}: os botões rolam com o resto e o título fica ({v['rola']} px)")
                ctx.close()
            b.close()
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        r.check(False, f"o teste parou: {e.__class__.__name__}: {str(e)[:300]}")
    finally:
        r.finish()


if __name__ == "__main__":
    main()
