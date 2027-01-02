# A cobertura da tela: caminhos pequenos de várias funções que os outros testes não passam: a validade de um cupom, o Abrir na loja de uma oferta
# vista numa página geral (a busca do site da loja ou o Google só no site), os pets da casa, o Copiar do atalho, o salvar (o servidor que recusa, que
# junta o que chegou do Home Assistant, sem conexão e sem o armazenamento do aparelho), o acompanhar de uma loja sem dados, ligar um marketplace e as
# palavras do Nunca mostrar. Pelo window.ECO_T (inside.py); lojas, itens e valores inventados.
import asyncio
from datetime import datetime, timedelta, timezone

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, page, summary
from inside import on_the_inside

TODAY = (datetime.now(timezone.utc) - timedelta(hours=3)).date()
D = lambda n: (TODAY + timedelta(days=n)).isoformat()  # noqa: E731

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-azul", "Mercado Azul", 0.8)]),
    category("online", [("onl-exemplo", "Loja Online Exemplo", None), ("onl-ifood", "iFood · Mercado Exemplo", None, {"regional": True})])], "lista": []}
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "online"], "lista": [{"produto": "Arroz de Exemplo"}]}

# o fetch do api/config troca pelo que se pede: {ok: false}, um JSON ou cair
SAVES = """async (modo) => { const T = ECO_T, f0 = window.fetch, t = document.getElementById('toast'); await quieto();
  window.fetch = (u, o) => { if (String(u).indexOf('api/config') < 0) return f0(u, o);
    if (modo === 'cai') return Promise.reject(new TypeError('Failed to fetch'));
    if (modo === 'recusa') return Promise.resolve({ok: false, json: () => Promise.resolve({})});
    const cfg = JSON.parse(JSON.stringify(T.state));
    if (modo === 'junta' && !window.JUNTOU){ window.JUNTOU = 1; cfg.lista.push({produto: 'Feijão de Exemplo'}); return Promise.resolve({status: 409, ok: false, json: () => Promise.resolve({config: cfg})}); }
    if (modo === 'sem-rev') cfg.rev = 'x';
    return Promise.resolve({ok: true, json: () => Promise.resolve({config: cfg})}); };
  t.hidden = true; t.textContent = '';
  try { await T.save(modo === 'sem-rev' ? false : 'Pronto'); await dorme(50); }
  finally { window.fetch = f0; }
  return [t.hidden ? '' : t.textContent, T.state.lista.map((x) => x.produto)]; }"""


async def main():
    with App(CFG, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p, without_csp=True)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await on_the_inside(pg, app.url)

            # -- a validade de um cupom
            v = await pg.evaluate("(ds) => [{status: 'testar'}, {status: 'login'}, {}].concat(ds.map((d) => ({valido_ate: d}))).map((c) => ECO_T.validity(c).t)",
                                  [D(0), D(1), D(3)])
            check(v == ["Não confirmado", "Sem data de validade", "Sem data de validade", "Vence hoje", "Vence em 1 dia", "Vence em 3 dias"], f"a validade ({v})")

            # -- o Abrir na loja de uma oferta vista na página de ofertas
            lk = await pg.evaluate("""() => { const T = ECO_T, o = {rede: 'merc-azul', produto: 'Café de Exemplo · 500 g', fonte: 'https://azul.exemplo/ofertas'};
              const sem = T.offerLink(o); T.SITE_SEARCHES = {[T.storeKey('Mercado Azul')]: 'https://azul.exemplo/busca?q={}'};
              const com = T.offerLink(o); T.SITE_SEARCHES = {};
              return [sem, com, T.generalPage('nao e um endereco'), T.generalPage('https://azul.exemplo/produto/cafe-123')]; }""")
            check(lk[0]["url"].startswith("https://www.google.com/search?q=site%3Aazul.exemplo%20Caf") and lk[0]["achado"] is False, f"no Google, só no site ({lk[0]})")
            check(lk[1] == {"url": "https://azul.exemplo/busca?q=Caf%C3%A9%20de%20Exemplo", "achado": False}, f"na busca do site ({lk[1]})")
            check(lk[2:] == [True, False], f"a página geral ({lk[2:]})")

            pets = await pg.evaluate("ECO_T.describePets({cachorro: 1, gato: 2, outros: 0})")
            check(pets.startswith("1 ") and " e 2 " in pets, f"os pets ({pets})")

            # -- o Copiar do atalho: copiou, recusou ou sem a área de transferência
            cp = await pg.evaluate("""async () => { ECO_T.renderShortcut('/app/economia_exemplo'); const r = [], t = document.getElementById('toast');
              for (const w of [() => Promise.resolve(), () => Promise.reject(new Error('não')), () => { throw new Error('sem'); }]) {
                Object.defineProperty(navigator, 'clipboard', {value: {writeText: w}, configurable: true});
                t.hidden = true; document.getElementById('option-shortcut-copy').click(); await dorme(60); r.push(t.textContent); }
              return r; }""")
            check(cp == ["Caminho copiado", "Toque e segure no texto para copiar", "Toque e segure no texto para copiar"], f"o Copiar ({cp})")

            # -- o salvar
            r = await pg.evaluate(SAVES, "recusa")
            check(r[0] == "Não consegui salvar. Tente de novo.", f"o servidor recusou ({r})")
            r = await pg.evaluate(SAVES, "cai")
            check(r[0] == "Sem conexão. A mudança vai quando a conexão voltar.", f"sem conexão ({r})")  # A mudança espera a rede
            r = await pg.evaluate(SAVES, "sem-rev")
            check(r[0] == "", f"sem aviso ({r})")
            r = await pg.evaluate(SAVES, "junta")
            check(r[0] == "Salvo, junto com o que mudou em outro lugar" and "Feijão de Exemplo" in r[1], f"junto com o que chegou ({r})")
            loc = await pg.evaluate("""async () => { const T = ECO_T, s0 = Storage.prototype.setItem, t = document.getElementById('toast');
              T.MODE = 'exemplo'; Storage.prototype.setItem = () => { throw new Error('cheio'); };
              try { t.hidden = true; await T.save(); return t.textContent; } finally { Storage.prototype.setItem = s0; T.MODE = 'addon'; } }""")
            check(loc == "Salvo só até fechar a página", f"sem o armazenamento do aparelho ({loc})")

            # -- acompanhar: a rede sem loja (a gêmea vale), a online sem dados, o raio do online, ligar um marketplace
            ac = await pg.evaluate("""() => { const T = ECO_T;
              T.G['merc-gemea'] = {nome: 'Mercado Azul', cat: 'mercados'}; T.G['merc-orfa'] = {nome: 'Mercado Sumido', cat: 'mercados'};
              T.G['onl-solta'] = {nome: 'Loja Solta', cat: 'online'};
              const r = [T.isTracking('merc-gemea'), T.isTracking('merc-orfa'), T.isTracking('onl-solta'), T.radiusOf('onl-exemplo') > 0];
              ['merc-gemea', 'merc-orfa', 'onl-solta'].forEach((k) => delete T.G[k]);
              T.state.online.mercados_entrega = false;
              T.setFollows('onl-ifood', true);
              r.push(T.state.online.marketplaces.indexOf('ifood') >= 0, T.state.online.mercados_entrega);
              T.setFollows('onl-ifood', false);
              r.push(T.state.online.marketplaces.indexOf('ifood') >= 0);
              return r; }""")
            check(ac == [True, False, True, True, True, True, False], f"acompanhar ({ac})")

            # -- o Nunca mostrar
            nu = await pg.evaluate("""() => { const T = ECO_T, n0 = T.state.perfil.nunca_produtos; T.state.perfil.nunca_produtos = ['', 'energ'];
              const r = [T.neverTerm({produto: 'Energético de Exemplo'}), T.neverTerm({}), T.wordOf('12 kg 5 L'), T.wordOf('')];
              T.state.perfil.nunca_produtos = n0; return r; }""")
            check(nu == ["energ", None, "12", ""], f"o Nunca mostrar ({nu})")

            check(not errors, f"nenhum erro na tela ({errors})")
            await b.close()


asyncio.run(main())
summary()
