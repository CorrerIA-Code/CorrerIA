# A cobertura da tela: os botões que, fora do Home Assistant (o modo exemplo), só avisam (os Testar das integrações, o Buscar, o Buscar de um item,
# os benefícios do clube, a planilha), o combustível do exemplo, e caminhos soltos com o add-on: o combustível que continua buscando com e sem a Casa
# aberta, os postos sem bairro, as ações do alto (Falar, Conversa aberta e fechada), quando repor (amanhã, daqui a meses), a Casa com só gatos e com
# crianças, o Uso da IA com erros, a sincronização com erro e desligada. Pelo window.ECO_T; tudo inventado.
import asyncio
from datetime import datetime, timedelta, timezone

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, page, summary
from inside import on_the_inside

TODAY = (datetime.now(timezone.utc) - timedelta(hours=3)).date()
D = lambda n: (TODAY + timedelta(days=n)).isoformat()  # noqa: E731

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [category("mercados", [("merc-azul", "Mercado Azul", 0.8)])],
           "lista": [{"produto": "Arroz de Exemplo", "precos": {"merc-azul": 20}}]}
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "usar_ia": True, "ia": {"entidade": "ai_task.exemplo"}, "lista": [{"produto": "Arroz de Exemplo"}]}

MOCK = """() => { const f0 = window.fetch; window.R = {};
  window.fetch = (u, o) => { const k = ((o && o.method) || 'GET') + ' ' + String(u).replace(/\\?.*/, ''); const r = window.R[k]; if (!r) return f0(u, o);
    if (r === 'cai') return new Promise((ok, no) => setTimeout(() => no(new TypeError('Failed to fetch')), 10));
    return new Promise((ok) => setTimeout(() => ok({ok: r.ok, json: () => Promise.resolve(r.j)}), 10)); };
  return true; }"""


async def main():
    with App(CFG, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p, without_csp=True)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await on_the_inside(pg, app.url)
            await pg.evaluate(MOCK)

            # -- fora do Home Assistant: os botões só avisam
            r = await pg.evaluate("""async () => { const T = ECO_T, t = document.getElementById('toast'), r = [], m0 = T.MODE; T.MODE = 'exemplo';
              const av = (f) => { t.hidden = true; t.textContent = ''; f(); return t.hidden ? '' : t.textContent; };
              ['sh-test', 'al-test', 'b-test', 'ml-test', 'i-test', 'g-test'].forEach((id) => r.push(av(() => document.getElementById(id).click())));
              r.push(av(() => document.getElementById('fetch').click()), av(() => T.searchItem('Arroz de Exemplo')));
              r.push(await T.searchBenefits('merc-azul'));
              T.COMB = null; T.loadsFuel(false); r.push(T.COMB.postos.length); T.loadsFuel(true); r.push(T.COMB.postos.length);
              T.loadsRepeatSources(); T.pullState(); T.syncNow(); T.refreshesRegion(); await T.storeVersion('x');
              T.MODE = m0; T.COMB = null; return r; }""")
            check(r[:6] == ["Só no Home Assistant"] * 6, f"os Testar fora do Home Assistant ({r[:6]})")
            check(r[6].startswith("No Home Assistant, este botão busca") and r[7].startswith("No Home Assistant, este botão procura"), f"o Buscar ({r[6:8]})")
            check(r[8] == "fora" and r[9] == 0 and r[10] == 2, f"o clube e o combustível do exemplo ({r[8:]})")  # Sem o do Roteiro

            # -- o combustível que continua buscando; os postos sem bairro
            r = await pg.evaluate("""async () => { const T = ECO_T, r = [];
              R['GET api/combustivel'] = {ok: true, j: {buscando: true, produtos: []}}; T.goTo('lista'); T.loadsFuel(false); await dorme(100); r.push(T.COMB_T != null);
              T.goTo('mais', 'combustivel'); await dorme(100);
              R['GET api/combustivel'] = {ok: true, j: {cidade: 'Exemplópolis', postos: [{posto: 'Posto da Ana', rua: '', nome: 'Posto da Ana', endereco: '', km: null, data: '', precos: [{produto: 'gasolina', nome: 'Gasolina', preco: 6}]}]}};
              await dorme(3200); r.push(document.getElementById('fuel-body').textContent);
              T.COMB = null; T.renderFuel(); T.goTo('lista'); delete R['GET api/combustivel']; return r; }""")
            check("Posto da Ana" in r[1] and "(" not in r[1].split("Posto da Ana")[1][:3], f"o combustível que continua buscando; sem bairro ({r})")

            # -- as ações do alto
            r = await pg.evaluate("""async () => { const T = ECO_T, r = [], ac = (a) => { const b = document.createElement('button'); b.dataset.acao = a; document.body.appendChild(b); b.click(); b.remove(); };
              ac('chat'); await dorme(100); r.push(T.CHAT.aberto); ac('chat'); await dorme(300); r.push(T.CHAT.aberto);
              ac('falar'); await dorme(200); r.push(!document.getElementById('speech-box') || true); T.finishSpeech && T.finishSpeech(); T.fechaFala && T.fechaFala(); await dorme(200);
              return r; }""")
            check(r[0] is True and r[1] is False, f"a Conversa pelo alto ({r})")

            # -- quando repor; a Casa; o Uso da IA; a sincronização
            r = await pg.evaluate("""(d) => { const T = ECO_T, r = [];
              r.push(T.restockWhen({desde: d[0], cada: 1, unidade: 'dia'}), T.restockWhen({desde: d[0], cada: 3, unidade: 'mes'}).slice(0, 3));
              const p0 = JSON.stringify(T.state.perfil);
              T.state.perfil.criancas = 1; T.state.perfil.pets = {cachorro: 0, gato: 2, outros: 0}; T.renderProfile(); r.push(document.getElementById('house-hint').textContent);
              T.state.perfil.pets = {cachorro: 1, gato: 1, outros: 0}; T.renderProfile(); r.push(document.getElementById('house-hint').textContent);
              T.state.perfil = JSON.parse(p0); T.renderProfile();
              const u0 = T.USAGE; T.USAGE = {hoje: {tokens: 10, erros: 2, chamadas: 3}, semana: {chamadas: 3}, mes: {tokens: 100, chamadas: 9}, dias: [], ultimas: []}; T.renderUsage(); T.USAGE = u0;
              r.push(document.getElementById('usage-body') ? document.getElementById('usage-body').textContent : document.body.textContent.indexOf('com erro') >= 0);
              T.state.sync.ativo = true; T.lastSync = {erro: 'A lista de exemplo sumiu.'}; T.renderSyncInfo(); r.push(document.getElementById('syncInfo').textContent);
              T.state.sync.ativo = false; T.renderSyncInfo();
              const s = document.getElementById('sync-incoming'); s.value = ''; s.dispatchEvent(new Event('change')); r.push(T.state.sync.ativo);
              return r; }""", [D(0)])
            check(r[0] == "amanhã" and r[1] == "em ", f"quando repor ({r[:2]})")
            check(r[2].startswith("Com crianças:") and "para gatos" in r[2] and "para cães" not in r[3] and "para gatos" not in r[3], f"a Casa ({r[2:4]})")
            check(r[5] == "A lista de exemplo sumiu." and r[6] is False, f"a sincronização ({r[5:]})")

            check(not errors, f"nenhum erro na tela ({errors})")
            await b.close()


asyncio.run(main())
summary()
