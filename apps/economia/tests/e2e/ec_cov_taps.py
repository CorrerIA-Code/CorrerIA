# A cobertura da tela: os toques que caem fora dos botões (cada lista e cada caixa só reage ao botão dela), os atalhos [data-ir] (os itens, as lojas,
# o importar, a casa e uma aba das ofertas), a aba de lojas com a busca escrita, os botões sem ação das janelas de Versões e Backups, a pergunta de
# salvar (o toque fora dela, o fundo da janela com mudança e o Esc com ela aberta) e o Tirar do desconto fixo. Pelo window.ECO_T; tudo inventado.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, page, summary
from inside import on_the_inside

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-azul", "Mercado Azul", 0.8)]), category("farmacias", [("farm-ana", "Farmácia da Ana", 1.2)])],
    "lista": [{"produto": "Arroz de Exemplo", "precos": {"merc-azul": 20}}]}
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias"], "usar_ia": True, "ia": {"entidade": "ai_task.exemplo"},
       "lista": [{"produto": "Arroz de Exemplo"}], "descontos": {"merc-azul": {"pct": 5, "como": "cartão"}}}

CONTAINERS = ["photo-prev", "chatMenu", "chatSug", "chatMsgs", "restock-now-list", "stores-cats", "stores-tabs", "coupon-prev", "coupon-list", "colors", "theme",
              "mem-list", "household-never-prod", "v-mais", "sidebar", "hist-list", "wish", "route-stops"]


async def main():
    with App(CFG, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p, without_csp=True)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await on_the_inside(pg, app.url)

            # -- os toques fora dos botões: nada muda
            r = await pg.evaluate("""(ids) => { const T = ECO_T, v0 = T.ui.view, falta = [];
              ids.forEach((id) => { const el = document.getElementById(id); if (!el){ falta.push(id); return; }
                el.dispatchEvent(new MouseEvent('click', {bubbles: true})); });
              const ci = document.getElementById('coupon-items'); const x = document.createElement('input'); ci.appendChild(x); x.dispatchEvent(new Event('change', {bubbles: true})); x.remove();
              const lc = document.getElementById('stores-cats'); const f = document.createElement('form'); lc.appendChild(f); f.dispatchEvent(new Event('submit', {bubbles: true, cancelable: true})); f.remove();
              return [falta, T.ui.view === v0]; }""", CONTAINERS)
            check(r == [[], True], f"os toques fora dos botões ({r})")

            # -- os atalhos [data-ir]
            r = await pg.evaluate("""async () => { const T = ECO_T, r = [], vai = (ir, cat) => { const b = document.createElement('button'); b.dataset.ir = ir; if (cat) b.dataset.cat = cat;
                document.body.appendChild(b); b.click(); b.remove(); return T.ui.view + '|' + (T.ui.maisTela || ''); };
              T.goTo('lista'); r.push(vai('itens'), vai('lojasSec'), vai('importar'), vai('mais'), vai('ofertas', 'farmacias'), T.ui.aba);
              T.goTo('lista'); return r; }""")
            # A Casa é uma aba das Configurações (o Preencher o perfil abre Configurações › Casa)
            check(r == ["lista|", "mais|lojas", "mais|config", "mais|config", "ofertas|", "farmacias"], f"os atalhos ({r})")

            # -- a aba de lojas com a busca escrita
            r = await pg.evaluate("""() => { const T = ECO_T; T.goTo('mais', 'lojas'); T.STORE_TERM = 'azul'; document.getElementById('store-search').value = 'azul';
              const b = document.querySelector('#stores-tabs [data-loja-aba]'); b.click(); const r = [T.STORE_TERM, document.getElementById('store-search').value]; T.goTo('lista'); return r; }""")
            check(r == ["", ""], f"a aba das lojas limpa a busca ({r})")

            # -- as janelas de Versões e Backups: o toque fora de botão e o botão sem ação
            r = await pg.evaluate("""() => { const T = ECO_T, d = document.createElement('div'), b = document.createElement('button'); d.appendChild(b);
              T.versionsClick({target: d}); T.versionsClick({target: b}); T.backupsClick({target: d}); T.backupsClick({target: b}); return true; }""")
            check(r is True, "as janelas sem ação")

            # -- a pergunta de salvar: o toque fora dela, o fundo da janela com mudança e o Esc com ela aberta; o Tirar do desconto
            r = await pg.evaluate("""async () => { const T = ECO_T, r = [];
              T.openDialog('Exemplo', 'mp-dados', Object.assign(document.createElement('input'), {id: 'xCampo', value: 'a'})); T.DLG.foto = T.photoJn(); document.getElementById('xCampo').value = 'b';
              const jn = document.getElementById('window'); jn.dispatchEvent(new MouseEvent('click', {bubbles: true})); const s = document.getElementById('leave-window'); r.push(s.hidden);
              s.dispatchEvent(new MouseEvent('click', {bubbles: true})); r.push(s.hidden);
              jn.dispatchEvent(new MouseEvent('click', {bubbles: true})); document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape'})); r.push(s.hidden, !!T.DLG);
              T.DLG.foto = null; T.closeDialog(); await dorme(200);
              T.goTo('mais', 'lojas'); T.openDiscount('merc-azul'); await dorme(50); document.getElementById('discount-remove').click(); await dorme(200);
              r.push(!!(T.state.descontos || {})['merc-azul'], T.DLG); T.goTo('lista'); return r; }""")
            check(r[:4] == [False, True, True, True], f"a pergunta de salvar ({r[:4]})")
            check(r[4] is False and r[5] is None, f"o Tirar do desconto fixo ({r[4:]})")

            check(not errors, f"nenhum erro na tela ({errors})")
            await b.close()


asyncio.run(main())
summary()
