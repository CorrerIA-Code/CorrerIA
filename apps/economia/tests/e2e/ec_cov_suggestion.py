# A cobertura da tela: as sugestões ao digitar (um campo sem fonte, um fora de rótulo, o Esc, outra tecla, o foco que sai de outro campo), o abrir e
# fechar das seções (um cartão sem cabeçalho, um sem chave, o Enter e o Espaço no título, outra tecla) e o cupom do resumo das ofertas (o maior
# valor, em reais e em texto). Pelo window.ECO_T; tudo inventado.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, page, summary
from inside import on_the_inside

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-azul", "Mercado Azul", 0.8), ("merc-verde", "Mercado Verde", 1.5)], coupons=[
        {"rede": "merc-azul", "codigo": "AZUL5", "beneficio": "R$ 5 de desconto", "status": "confirmado", "valor": 5},
        {"rede": "merc-verde", "codigo": "VERDE10", "beneficio": "Dez por cento em frutas", "status": "confirmado", "valor": 10},
        {"rede": "merc-verde", "codigo": "SEMVALOR", "beneficio": "Brinde", "status": "confirmado"}])],
    "lista": [{"produto": "Arroz de Exemplo", "precos": {"merc-azul": 20}}]}
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Arroz de Exemplo"}]}


async def main():
    with App(CFG, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p, without_csp=True)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await on_the_inside(pg, app.url)

            # -- as sugestões
            r = await pg.evaluate("""async () => { const T = ECO_T, r = [];
              const solto = document.createElement('input'); solto.dataset.sug = 'nao-existe'; document.body.appendChild(solto);
              T.sugShowList(solto); r.push(T.SUG);
              const meu = document.createElement('input'); meu.dataset.sug = 'teste'; document.body.appendChild(meu); T.SUG_SOURCES.teste = () => ['Arroz', 'arroz', 'Feijão', ''];
              meu.value = ''; T.sugShowList(meu); r.push(T.SUG && T.SUG.box.querySelectorAll('.sug-op').length);
              meu.dispatchEvent(new KeyboardEvent('keydown', {key: 'a', bubbles: true})); r.push(!!T.SUG);
              solto.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true})); r.push(!!T.SUG);
              solto.dispatchEvent(new FocusEvent('focusout', {bubbles: true})); await dorme(200); r.push(!!T.SUG);
              meu.focus(); meu.dispatchEvent(new FocusEvent('focusout', {bubbles: true})); await dorme(200); r.push(!!T.SUG);
              meu.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true})); r.push(T.SUG);
              solto.remove(); meu.remove(); delete T.SUG_SOURCES.teste; return r; }""")
            check(r[:5] == [None, 2, True, True, True] and r[6] is None, f"as sugestões ({r})")

            # -- o abrir e fechar das seções
            r = await pg.evaluate("""() => { const T = ECO_T, r = [], v = document.getElementById('v-lista');
              const a = document.createElement('section'); a.className = 'panel'; a.innerHTML = '<p>sem cabeçalho</p>'; v.appendChild(a);
              const b = document.createElement('section'); b.className = 'panel'; b.innerHTML = '<div class="sec-head"><h2>Sem chave</h2></div>'; v.appendChild(b);
              const c = document.createElement('section'); c.className = 'panel'; c.setAttribute('aria-labelledby', 'secExemplo'); c.innerHTML = '<div class="sec-head"><h3>Com chave</h3></div><p>corpo</p>'; v.appendChild(c);
              T.appliesFolds(); r.push(a.classList.contains('fold'), b.classList.contains('fold'), c.classList.contains('fold'));
              const h = c.querySelector('.sec-head'), bt = h.querySelector(':scope > h3 > button.fold-btn'); r.push(bt.textContent + ' ' + bt.getAttribute('aria-expanded'));
              bt.click(); r.push(c.classList.contains('folded')); h.click(); r.push(c.classList.contains('folded'));
              T.appliesFolds(); r.push(h.querySelectorAll('.fold-btn').length);
              a.remove(); b.remove(); c.remove(); return r; }""")
            check(r == [False, False, True, "Com chave true", True, False, 1], f"o abrir e fechar das seções: pelo botão de dentro do título e pelo cabeçalho todo ({r})")

            # -- o cupom do resumo das ofertas
            r = await pg.evaluate("""() => { const T = ECO_T, c = T.CAT; T.CAT = T.D.categorias.find((x) => x.id === 'mercados'); T.renderSummary(); const a = [document.getElementById('sum-coupon').textContent, document.getElementById('sum-coupon-s').textContent];
              T.CAT.cupons = T.CAT.cupons.filter((x) => x.codigo !== 'VERDE10'); T.renderSummary(); a.push(document.getElementById('sum-coupon').textContent, document.getElementById('sum-coupon-s').textContent);
              T.CAT = c; return a; }""")
            check(r[0] == "VERDE10" and "dez por cento em frutas" in r[1], f"o cupom de maior valor, em texto ({r[:2]})")
            check(r[2] == "AZUL5" and "R$ 5 de desconto" in r[3], f"o cupom em reais ({r[2:]})")

            check(not errors, f"nenhum erro na tela ({errors})")
            await b.close()


asyncio.run(main())
summary()
