# A cobertura da tela: o app nos outros lugares em que abre: a página solta (o Exemplo, também num arquivo), o site do CorrerIA sem o
# Home Assistant e um navegador antigo, sem o que os de hoje têm. O servidor é de mentira; tudo inventado.
import asyncio
import pathlib

from fake_api import PAGE
from base_e2e import check, waits, page, summary
from states import CAMERA, MORE_HELPS, screen
from playwright.async_api import async_playwright
from inside import on_the_inside

RELEASE = {"GET api/estado": (404, {})}  # sem o servidor do app
HA_ONLY = "Só no Home Assistant"


async def in_sample():
    async with screen(responses=RELEASE) as (pg, api):
        check(await pg.evaluate("() => [T.MODE, T.example]") == ["exemplo", True], "a página solta abre o Exemplo")
        # o que o Exemplo mostra de cada ajuda dos outros apps
        r = await pg.evaluate("""() => { T.state.repor = {limite: true, casa: true, alergia: true, generico: true, fotos: true, limite_cat: ''}; const l = T.limitOf(); T.state.repor.limite_cat = 'Restaurante';
          return [l.nome, l.categorias, T.limitOf().nome, T.homeOf('Detergente 500 ml').txt, T.homeOf('Pilha'), T.allergyOf('Leite UHT').txt, T.allergyOf('Pilha'), !!T.genericOf('Losartana 50 mg'), T.genericOf('Pilha')]; }""")
        check(r == ["Mercado", ["Mercado", "Restaurante"], "Restaurante", "Tem 2, na Lavanderia", None, "Tem leite: Davi não pode.", None, True, None], f"as ajudas do Exemplo ({r})")
        r = await pg.evaluate("""async () => { T.goTo('mais', 'config'); T.renderLimitOp(); const b = [...document.querySelectorAll('#option-limit-cat .pick, #opLimiteCats .pick, .pick')].filter((x) => x.dataset.v === 'Mercado')[0]; if (b) b.click(); await dorme(60);
          T.state.lista[0].produto = 'Losartana 50 mg'; T.goTo('lista'); T.everything(); const m = [await aviso(() => document.querySelector('[data-generico]').click()), await aviso(() => document.querySelector('[data-por-foto]').click())]; return [!!b, T.state.repor.limite_cat].concat(m); }""")
        check(r[1] in ("Mercado", "Restaurante") and r[2].startswith("No Home Assistant, este botão procura") and r[3] == "No Home Assistant, a foto do item entra por aqui.", f"os botões do Exemplo ({r})")
        # o que só existe no Home Assistant diz isso e nada muda
        r = await pg.evaluate("""async () => { const c = async (id) => await aviso(() => el(id).click()), r = [await c('sp-test'), await c('ml-save'), await aviso(() => T.openRating('Café')), await aviso(() => muda('#ai-direction', 'correria'))]; r.push(el('ai-direction').value);
          el('spAmazon').dispatchEvent(new Event('change')); T.reloadsGemini(); T.askCorrection('Café'); T.storeOrder('_ordem', ['x']); return r; }""")
        check(r == [HA_ONLY] * 4 + ["desligado"], f"só no Home Assistant ({r})")
        r = await pg.evaluate("""async () => { T.AV_PEOPLE = undefined; T.state.lojas_cada = 7; T.state.lojas_aviso = true; T.goTo('mais', 'config'); T.renderStoresOp(); T.noticePeople(); T.renderStoresOp(); const n = [...document.querySelectorAll('[data-quem="lojas"] .pick')].map((b) => b.textContent.replace(/\\s+/g, ' ').trim());
          return [n, await aviso(() => document.querySelector('[data-testar]').click())]; }""")
        check(len(r[0]) == 2 and r[0][0].startswith("Ana") and r[1] == "No Home Assistant, o aviso chega no seu celular.", f"as pessoas do Exemplo ({r})")
        r = await pg.evaluate("""async () => { T.GR = null; T.goTo('mais', 'graficos'); T.loadsCharts(); const a = document.querySelector('#gr-body').textContent; let e; T.CEP_ADDR = {}; T.zipAddress('01001-000', (j) => { e = j.endereco; }); let n; T.zipAddress('01', (j) => { n = j; }); return [a, e, n]; }""")
        check("Os gráficos aparecem no EconomIA instalado" in r[0] and r[1] == "Rua das Flores, Centro, Exemplópolis - SP" and r[2] is None, f"os gráficos e o CEP ({r})")
    # falar, com o microfone recusado: o Exemplo simula
    async with screen(responses=RELEASE, init=CAMERA) as (pg, _api):
        r = await pg.evaluate("""async () => { window.MIDIA_ERRO = 'NotAllowedError'; T.goTo('lista'); T.openSpeech(); await ate(() => T.voiceRec === 'on'); T.REC.seconds = () => 9999; await ate(() => T.voiceRec === 'off' && !el('photo-items').hidden && el('photo-items').children.length, 6000); const a = [...el('photo-items').querySelectorAll('textarea')].map((x) => x.value).join(' '); if (T.DLG) T.closeDialog(); await dorme(80);
          T.opensChat(); await dorme(80); el('chatMic').click(); await ate(() => T.CHAT.voz === 'on'); T.CHAT.grav.seconds = () => 9999; await ate(() => el('chatTxt').value, 4000); return [a, el('chatTxt').value]; }""")
        check("Leite" in r[0] and r[1] == "Onde a compra fica mais barata?", f"falar, no Exemplo, até o tempo máximo ({r})")
    # num arquivo, aberto direto
    async with async_playwright() as p:
        b, pg = await page(p, without_csp=True)
        await on_the_inside(pg, pathlib.Path(PAGE).as_uri())
        await waits(pg, "() => window.ECO_T && ECO_T.state")
        await pg.evaluate(MORE_HELPS)
        check(await pg.evaluate("() => [T.MODE, document.querySelectorAll('#wish li.item').length > 0]") == ["exemplo", True] and not pg.errors, f"a página num arquivo ({pg.errors})")
        await b.close()


async def no_site():
    """O site do CorrerIA guardando tudo nele: sem o Home Assistant, os passos e as frases são os do site."""
    home = """(() => { const s = {base: 'site', aparelhos: false, conta: '/conta', pessoa: 'Ana', atual: 'economia', apps: [{id: 'economia', nome: 'EconomIA', endereco: '/e', icone: ''}], escolher() { window.LISTA = 1; }, abrir() {}};
      Object.defineProperty(window, 'parent', {configurable: true, value: {correriaSite: s, postMessage() {}, addEventListener() {}, document: null}}); })()"""
    ais = {"tarefas": [], "assistentes": [], "correria": []}
    async with screen(init=home, config={"usar_ia": True, "ia": {}}, responses={"GET api/ias": (200, ais), "GET api/avisos/pessoas": (200, {"pessoas": []})}) as (pg, _api):
        r = await pg.evaluate("""async () => { T.goTo('mais', 'config'); await dorme(100); const r = [T.ofHome().ha, el('h-ha').lastChild.textContent, el('alexa-how-to').hidden, document.querySelectorAll('#ai-how-to ol li').length, txt('#zero-list'), !!txt('#data-where')];
          T.IA_ST = {}; T.AIS = {tarefas: [], agentes: [], centrais: []}; T.renderAI(); r.push(el('ai-conversation').options[0].textContent, el('ai-how-to').hidden, el('ai-photos-st').textContent); T.AIS = {falhou: true}; T.renderAI(); r.push(el('ai-how-to').hidden); return r; }""")
        check(r[:6] == [False, "Lista de tarefas", True, 3, "do site", True], f"as Configurações no site ({r})")
        check(r[6] == "Escolha uma" and r[8] == "Escolha a IA em Para conversar." and r[9] is True, f"a IA no site ({r})")
        r = await pg.evaluate("() => { T.AV_PEOPLE = {pessoas: []}; const a = renderDetached(T.whoGets('lojas', 'lojas')).textContent; T.AV_PEOPLE = {pessoas: null}; return [a, renderDetached(T.whoGets('lojas', 'lojas')).textContent, T.micError({name: 'NoApi'}), T.micError({name: 'NotAllowedError'}), T.noHA()]; }")
        check("Nenhuma pessoa cadastrada no site." in r[0] and "Não consegui ver as pessoas da casa." in r[1] and r[2] == "O microfone só funciona num endereço seguro (https)." and "bloqueado para o site" in r[3] and r[4].startswith("Sem conexão com o site."), f"as frases no site ({r})")
        await pg.click(".eyebrow .brand")
        check(await pg.evaluate("() => window.LISTA") == 1, "o nome do app no alto abre a lista de apps")


async def old_browser_num():
    """Sem o AbortController, o requestSubmit, o CSS.escape, o visualViewport e o animate: o app abre, grava e adiciona igual."""
    stale = """(() => { for (const n of ['AbortController', 'visualViewport', 'AudioContext']) Object.defineProperty(window, n, {configurable: true, value: undefined}); window.CSS = undefined; delete HTMLFormElement.prototype.requestSubmit; Element.prototype.animate = undefined; })()"""
    async with screen(init=stale, responses={"POST api/reposicao/comprado": (200, {})}, config={"lista": [{"produto": "Vela"}, {"produto": "Arroz"}], "sync": {"ativo": False}, "reposicao": []}) as (pg, api):
        check(await pg.evaluate("() => T.MODE") == "addon", "abriu com os dados da casa")
        r = await pg.evaluate("""async () => { T.goTo('mais', 'reposicao'); T.openRepeat(null); await dorme(60); el('restock-name').value = 'Filtro'; const a = await aviso(() => T.DLG.salvar()); await quieto(); await dorme(60); T.openRepeat(null); await dorme(60); el('restock-name').value = 'Pilha'; const b = await aviso(() => el('restock-other').click()); T.closeDialog(); await quieto(); await dorme(60);
          return [a, b, T.state.reposicao.map((x) => x.nome)]; }""")
        check(r[0].startswith('"Filtro" volta em') and r[1] == "Adicionado. Pode adicionar o próximo." and r[2] == ["Filtro", "Pilha"], f"a reposição ({r})")
        r = await pg.evaluate("""async () => { const loja = async (n, f) => { T.goTo('mais', 'lojas'); T.openStore(); await dorme(60); el('new-store').value = n; const m = await aviso(f); if (T.DLG) { T.DLG.foto = null; T.closeDialog(); } await quieto(); await dorme(60); return m; }; return [await loja('Mercado da Ana', () => T.DLG.salvar()), await loja('Mercado do Beto', () => el('store-other').click())]; }""")
        check(all("Mercado d" in x or "Adicionad" in x for x in r), f"a loja ({r})")
        r = await pg.evaluate("async () => { T.goTo('lista'); T.goToItem('vela'); await ate(() => document.querySelector('li.found')); const a = !!document.querySelector('li.found'); T.repAvisaInventaria('Vela', 0, T.todayISO()); await ate(() => !T.invInQueue().length); return [a, T.invInQueue().length]; }")
        check(r == [True, 0], f"ir ao item e o aviso ao InventarIA ({r})")
        r = await pg.evaluate("async () => { muda('#new-item', 'ar'); el('new-item').focus(); T.sugAbre && T.sugAbre(el('new-item')); await dorme(60); return true; }")
        check(r, "as sugestões sem o visualViewport")
        api.responses["GET api/estado"] = (None, {})
        r = await pg.evaluate("async () => { T.reloads(); await dorme(60); return T.state.lista.length; }")
        check(r == 2, "ler de novo sem conexão não muda a lista")


async def main():
    await in_sample()
    await no_site()
    await old_browser_num()


asyncio.run(main())
summary()
