# A cobertura da tela: o app nos outros lugares em que abre: a página solta (o Exemplo, também num arquivo), o site do CorrerIA sem o
# Home Assistant e um navegador antigo, sem o que os de hoje têm. O servidor é de mentira; tudo inventado.
import asyncio
import pathlib

from api_falsa import PAGINA
from base_e2e import check, espera, pagina, resumo
from estados import CAMERA, MAIS_AJUDAS, tela
from playwright.async_api import async_playwright
from por_dentro import por_dentro

SOLTA = {"GET api/estado": (404, {})}  # sem o servidor do app
SO_HA = "Só no Home Assistant"


async def no_exemplo():
    async with tela(respostas=SOLTA) as (pg, api):
        check(await pg.evaluate("() => [T.MODO, T.exemplo]") == ["exemplo", True], "a página solta abre o Exemplo")
        # o que o Exemplo mostra de cada ajuda dos outros apps
        r = await pg.evaluate("""() => { T.estado.repor = {limite: true, casa: true, alergia: true, generico: true, fotos: true, limite_cat: ''}; const l = T.limiteDe(); T.estado.repor.limite_cat = 'Restaurante';
          return [l.nome, l.categorias, T.limiteDe().nome, T.casaDe('Detergente 500 ml').txt, T.casaDe('Pilha'), T.alergiaDe('Leite UHT').txt, T.alergiaDe('Pilha'), !!T.genericoDe('Losartana 50 mg'), T.genericoDe('Pilha')]; }""")
        check(r == ["Mercado", ["Mercado", "Restaurante"], "Restaurante", "Tem 2, na Lavanderia", None, "Tem leite: Davi não pode.", None, True, None], f"as ajudas do Exemplo ({r})")
        r = await pg.evaluate("""async () => { T.irPara('mais', 'config'); T.pintaLimiteOp(); const b = [...document.querySelectorAll('#opLimiteCat .pick, #opLimiteCats .pick, .pick')].filter((x) => x.dataset.v === 'Mercado')[0]; if (b) b.click(); await dorme(60);
          T.estado.lista[0].produto = 'Losartana 50 mg'; T.irPara('lista'); T.tudo(); const m = [await aviso(() => document.querySelector('[data-generico]').click()), await aviso(() => document.querySelector('[data-por-foto]').click())]; return [!!b, T.estado.repor.limite_cat].concat(m); }""")
        check(r[1] in ("Mercado", "Restaurante") and r[2].startswith("No Home Assistant, este botão procura") and r[3] == "No Home Assistant, a foto do item entra por aqui.", f"os botões do Exemplo ({r})")
        # o que só existe no Home Assistant diz isso e nada muda
        r = await pg.evaluate("""async () => { const c = async (id) => await aviso(() => el(id).click()), r = [await c('spTestar'), await c('mlSalvar'), await aviso(() => T.abreAvaliacao('Café')), await aviso(() => muda('#iaSentido', 'correria'))]; r.push(el('iaSentido').value);
          el('spAmazon').dispatchEvent(new Event('change')); T.recarregaGemini(); T.perguntaCorrecao('Café'); T.guardaOrdem('_ordem', ['x']); return r; }""")
        check(r == [SO_HA] * 4 + ["desligado"], f"só no Home Assistant ({r})")
        r = await pg.evaluate("""async () => { T.AV_PESSOAS = undefined; T.estado.lojas_cada = 7; T.estado.lojas_aviso = true; T.irPara('mais', 'config'); T.pintaOpLojas(); T.pessoasAviso(); T.pintaOpLojas(); const n = [...document.querySelectorAll('[data-quem="lojas"] .pick')].map((b) => b.textContent.replace(/\\s+/g, ' ').trim());
          return [n, await aviso(() => document.querySelector('[data-testar]').click())]; }""")
        check(len(r[0]) == 2 and r[0][0].startswith("Ana") and r[1] == "No Home Assistant, o aviso chega no seu celular.", f"as pessoas do Exemplo ({r})")
        r = await pg.evaluate("""async () => { T.GR = null; T.irPara('mais', 'graficos'); T.carregaGraficos(); const a = document.querySelector('#grCorpo').textContent; let e; T.CEP_END = {}; T.enderecoCep('01001-000', (j) => { e = j.endereco; }); let n; T.enderecoCep('01', (j) => { n = j; }); return [a, e, n]; }""")
        check("Os gráficos aparecem no EconomIA instalado" in r[0] and r[1] == "Rua das Flores, Centro, Exemplópolis - SP" and r[2] is None, f"os gráficos e o CEP ({r})")
    # falar, com o microfone recusado: o Exemplo simula
    async with tela(respostas=SOLTA, init=CAMERA) as (pg, _api):
        r = await pg.evaluate("""async () => { window.MIDIA_ERRO = 'NotAllowedError'; T.irPara('lista'); T.abreFala(); await ate(() => T.vozRec === 'on'); T.GRAV.segundos = () => 9999; await ate(() => T.vozRec === 'off' && !el('fotoItens').hidden && el('fotoItens').children.length, 6000); const a = [...el('fotoItens').querySelectorAll('textarea')].map((x) => x.value).join(' '); if (T.JN) T.fechaJanela(); await dorme(80);
          T.abreChat(); await dorme(80); el('chatMic').click(); await ate(() => T.CHAT.voz === 'on'); T.CHAT.grav.segundos = () => 9999; await ate(() => el('chatTxt').value, 4000); return [a, el('chatTxt').value]; }""")
        check("Leite" in r[0] and r[1] == "Onde a compra fica mais barata?", f"falar, no Exemplo, até o tempo máximo ({r})")
    # num arquivo, aberto direto
    async with async_playwright() as p:
        b, pg = await pagina(p, sem_csp=True)
        await por_dentro(pg, pathlib.Path(PAGINA).as_uri())
        await espera(pg, "() => window.ECO_T && ECO_T.estado")
        await pg.evaluate(MAIS_AJUDAS)
        check(await pg.evaluate("() => [T.MODO, document.querySelectorAll('#wish li.item').length > 0]") == ["exemplo", True] and not pg.erros, f"a página num arquivo ({pg.erros})")
        await b.close()


async def no_site():
    """O site do CorrerIA guardando tudo nele: sem o Home Assistant, os passos e as frases são os do site."""
    casa = """(() => { const s = {base: 'site', aparelhos: false, conta: '/conta', pessoa: 'Ana', atual: 'economia', apps: [{id: 'economia', nome: 'EconomIA', endereco: '/e', icone: ''}], escolher() { window.LISTA = 1; }, abrir() {}};
      Object.defineProperty(window, 'parent', {configurable: true, value: {correriaSite: s, postMessage() {}, addEventListener() {}, document: null}}); })()"""
    ias = {"tarefas": [], "assistentes": [], "correria": []}
    async with tela(init=casa, config={"usar_ia": True, "ia": {}}, respostas={"GET api/ias": (200, ias), "GET api/avisos/pessoas": (200, {"pessoas": []})}) as (pg, _api):
        r = await pg.evaluate("""async () => { T.irPara('mais', 'config'); await dorme(100); const r = [T.daCasa().ha, el('h-ha').lastChild.textContent, el('alexaComo').hidden, document.querySelectorAll('#iaComo ol li').length, txt('#zeroLista'), !!txt('#dadosOnde')];
          T.IA_ST = {}; T.IAS = {tarefas: [], agentes: [], centrais: []}; T.pintaIA(); r.push(el('iaConversa').options[0].textContent, el('iaComo').hidden, el('iaFotosSt').textContent); T.IAS = {falhou: true}; T.pintaIA(); r.push(el('iaComo').hidden); return r; }""")
        check(r[:6] == [False, "Lista de tarefas", True, 3, "do site", True], f"as Configurações no site ({r})")
        check(r[6] == "Escolha uma" and r[8] == "Escolha a IA em Para conversar." and r[9] is True, f"a IA no site ({r})")
        r = await pg.evaluate("() => { T.AV_PESSOAS = {pessoas: []}; const a = renderDetached(T.quemRecebe('lojas', 'lojas')).textContent; T.AV_PESSOAS = {pessoas: null}; return [a, renderDetached(T.quemRecebe('lojas', 'lojas')).textContent, T.erroMicrofone({name: 'NoApi'}), T.erroMicrofone({name: 'NotAllowedError'}), T.semHA()]; }")
        check("Nenhuma pessoa cadastrada no site." in r[0] and "Não consegui ver as pessoas da casa." in r[1] and r[2] == "O microfone só funciona num endereço seguro (https)." and "bloqueado para o site" in r[3] and r[4].startswith("Sem conexão com o site."), f"as frases no site ({r})")
        await pg.click(".eyebrow .brand")
        check(await pg.evaluate("() => window.LISTA") == 1, "o nome do app no alto abre a lista de apps")


async def num_navegador_antigo():
    """Sem o AbortController, o requestSubmit, o CSS.escape, o visualViewport e o animate: o app abre, grava e adiciona igual."""
    velho = """(() => { for (const n of ['AbortController', 'visualViewport', 'AudioContext']) Object.defineProperty(window, n, {configurable: true, value: undefined}); window.CSS = undefined; delete HTMLFormElement.prototype.requestSubmit; Element.prototype.animate = undefined; })()"""
    async with tela(init=velho, respostas={"POST api/reposicao/comprado": (200, {})}, config={"lista": [{"produto": "Vela"}, {"produto": "Arroz"}], "sync": {"ativo": False}, "reposicao": []}) as (pg, api):
        check(await pg.evaluate("() => T.MODO") == "addon", "abriu com os dados da casa")
        r = await pg.evaluate("""async () => { T.irPara('mais', 'reposicao'); T.abreRep(null); await dorme(60); el('repNome').value = 'Filtro'; const a = await aviso(() => T.JN.salvar()); await quieto(); await dorme(60); T.abreRep(null); await dorme(60); el('repNome').value = 'Pilha'; const b = await aviso(() => el('repOutro').click()); T.fechaJanela(); await quieto(); await dorme(60);
          return [a, b, T.estado.reposicao.map((x) => x.nome)]; }""")
        check(r[0].startswith('"Filtro" volta em') and r[1] == "Adicionado. Pode adicionar o próximo." and r[2] == ["Filtro", "Pilha"], f"a reposição ({r})")
        r = await pg.evaluate("""async () => { const loja = async (n, f) => { T.irPara('mais', 'lojas'); T.abreLoja(); await dorme(60); el('novaLoja').value = n; const m = await aviso(f); if (T.JN) { T.JN.foto = null; T.fechaJanela(); } await quieto(); await dorme(60); return m; }; return [await loja('Mercado da Ana', () => T.JN.salvar()), await loja('Mercado do Beto', () => el('lojaOutro').click())]; }""")
        check(all("Mercado d" in x or "Adicionad" in x for x in r), f"a loja ({r})")
        r = await pg.evaluate("async () => { T.irPara('lista'); T.irAoItem('vela'); await ate(() => document.querySelector('li.achada')); const a = !!document.querySelector('li.achada'); T.repAvisaInventaria('Vela', 0, T.hojeSP()); await ate(() => !T.invNaFila().length); return [a, T.invNaFila().length]; }")
        check(r == [True, 0], f"ir ao item e o aviso ao InventarIA ({r})")
        r = await pg.evaluate("async () => { muda('#novoItem', 'ar'); el('novoItem').focus(); T.sugAbre && T.sugAbre(el('novoItem')); await dorme(60); return true; }")
        check(r, "as sugestões sem o visualViewport")
        api.respostas["GET api/estado"] = (None, {})
        r = await pg.evaluate("async () => { T.recarrega(); await dorme(60); return T.estado.lista.length; }")
        check(r == 2, "ler de novo sem conexão não muda a lista")


async def main():
    await no_exemplo()
    await no_site()
    await num_navegador_antigo()


asyncio.run(main())
resumo()
