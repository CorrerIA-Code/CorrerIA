# A cobertura da tela: o Benefícios de todas (fora do Home Assistant, com outra procura rodando, nada para procurar, duas lojas com e sem clube,
# nenhuma com clube, a procura que falha e o Parar no meio) e os cupons guardados (de uma loja que saiu, sem código, o Apagar; os prints sem arquivo;
# o nome vazio). Pelo window.ECO_T; tudo inventado.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, page, summary
from inside import on_the_inside

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-azul", "Mercado Azul", 0.8), ("merc-verde", "Mercado Verde", 1.5)])],
    "lista": [{"produto": "Arroz de Exemplo", "precos": {"merc-azul": 20}}]}
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "usar_ia": True, "ia": {"entidade": "ai_task.exemplo"}, "lista": [{"produto": "Arroz de Exemplo"}]}

MOCK = """() => { const f0 = window.fetch; window.R = {};
  window.fetch = (u, o) => { const k = ((o && o.method) || 'GET') + ' ' + String(u).replace(/\\?.*/, ''); let r = window.R[k]; if (!r) return f0(u, o);
    if (Array.isArray(r)) r = r.length > 1 ? r.shift() : r[0];
    return new Promise((ok) => setTimeout(() => ok({ok: r.ok, json: () => Promise.resolve(r.j)}), 40)); };
  return true; }"""


async def main():
    with App(CFG, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p, without_csp=True)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await on_the_inside(pg, app.url)
            await pg.evaluate(MOCK)

            r = await pg.evaluate("""async () => { const T = ECO_T, t = document.getElementById('toast'), r = [], msg = () => document.getElementById('benefit-all-msg').textContent;
              const av = (f) => { t.hidden = true; t.textContent = ''; f(); return t.hidden ? '' : t.textContent; };
              const limpa = () => { Object.keys(T.BEN_CLUBS).forEach((k) => delete T.BEN_CLUBS[k]); };
              const espera = async () => { for (let i = 0; i < 40 && T.BEN_BATCH; i++) await dorme(50); };
              T.goTo('mais', 'lojas');
              const m0 = T.MODE; T.MODE = 'exemplo'; r.push(av(() => T.allBenefits())); T.MODE = m0;
              T.CLUB_SEARCH = 'merc-azul'; T.allBenefits(); r.push(T.BEN_BATCH); T.CLUB_SEARCH = null;
              limpa(); R['POST api/clube/beneficios'] = [{ok: true, j: {clube: 'Clube Azul', em: new Date().toISOString()}}, {ok: true, j: {beneficios: [], em: new Date().toISOString()}}];
              T.allBenefits(); await espera(); r.push(msg());
              r.push(av(() => T.allBenefits()));
              limpa(); R['POST api/clube/beneficios'] = [{ok: true, j: {beneficios: []}}]; T.allBenefits(); await espera(); r.push(msg());
              limpa(); R['POST api/clube/beneficios'] = [{ok: false, j: {erro: 'A IA de exemplo caiu.'}}]; T.allBenefits(); await espera(); r.push(msg());
              limpa(); R['POST api/clube/beneficios'] = [{ok: true, j: {beneficios: []}}]; T.allBenefits(); await dorme(5); T.allBenefits(); r.push(msg()); await espera(); r.push(msg());
              limpa(); delete R['POST api/clube/beneficios']; T.goTo('lista'); return r; }""")
            check(r[0].startswith("No Home Assistant, a IA procura os benefícios") and r[1] is None, f"fora do Home Assistant; outra procura ({r[:2]})")
            check(r[2].startswith("Benefícios procurados em ") and r[2].endswith(" lojas: 1 com clube.") and r[3].startswith("Os benefícios de todas as lojas já foram procurados"), f"duas lojas; nada para procurar ({r[2:4]})")
            check(r[4].endswith(" lojas. Nenhuma com clube.") and r[5] == "A IA de exemplo caiu.", f"nenhuma com clube; falha ({r[4:6]})")
            check(r[6] == "Parando depois desta loja…" and r[7] == "Benefícios procurados em 1 loja. Nenhuma com clube.", f"o Parar ({r[6:]})")

            r = await pg.evaluate("""() => { const T = ECO_T, r = [];
              T.state.cupons_meus.push({id: 'meu-x', rede: 'rede-que-saiu', beneficio: 'Brinde de exemplo', codigo: null, valido_ate: null});
              T.renderCouponList(); r.push(document.getElementById('coupon-list').textContent.indexOf('rede-que-saiu · já está no app') >= 0);
              const b = [...document.querySelectorAll('#coupon-list [data-cup]')].pop(); b.click(); r.push(T.state.cupons_meus.some((k) => k.id === 'meu-x'));
              const inp = document.getElementById('coupon-file'); inp.dispatchEvent(new Event('change')); r.push(T.nameChain(''), T.nameChain(null));
              return r; }""")
            check(r == [True, False, "", ""], f"os cupons guardados ({r})")

            check(not errors, f"nenhum erro na tela ({errors})")
            await b.close()


asyncio.run(main())
summary()
