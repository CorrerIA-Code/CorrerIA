# A cobertura da tela: as funções da página que nenhum teste chamava. Pelo window.ECO_T (inside.py), as contas puras são chamadas direto e
# conferidas; os eventos (toque, tecla, mudança) vão para os elementos de verdade; com a rede cortada, os avisos de falha. Nomes, lojas e preços
# inventados.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, check, page, summary
from inside import on_the_inside

CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Arroz de Exemplo 5kg"}]}

# o estado estranho que o normaliza limpa: os pets numa lista, a lista pronta com os comprados, o folheto, o desconto
STRANGE = {
    "perfil": {"pets": ["cachorro", "zebra"], "interesses": ["pet"], "restricoes": ["lactose"], "nunca": ["alcool"]},
    "cotidiano": {"mercado": ["Mercado Azul"], "farmacia": ["Farmácia Exemplo"]},
    "listas": [{"id": "semanal", "nome": "Compra semanal", "comprados": ["arroz", "", 3]}],
    "online": {"entrega_sim": ["merc-azul", "", None]},
    "lojas": {"folhetos": [{"nome": "Folheto Exemplo"}, {}]},
    "descontos": {"merc-azul": {"pct": 5, "como": "Cartão"}, "outra": {"pct": 90}},
    "roteiro": {"listas": ["semanal", "semanal", "nao-existe"]},
}


async def main():
    with App(CFG, fetch=False) as app:
        async with async_playwright() as p:
            b, pg = await page(p, without_csp=True)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await on_the_inside(pg, app.url)

            # -- contas puras
            n = await pg.evaluate("(c) => ECO_T.normalizes(c)", STRANGE)
            check(n["perfil"]["pets"] == {"cachorro": 1, "gato": 0, "outros": 0}, f"os pets numa lista: só os que existem ({n['perfil']['pets']})")
            check(n["listas"][0]["comprados"] == ["arroz"], "os comprados da lista pronta: só os textos")
            check(n["online"]["entrega_sim"] == ["merc-azul"], "as lojas que entregam: só os textos")
            check([f["nome"] for f in n["lojas"]["folhetos"]] == ["Folheto Exemplo"], "os folhetos sem nome saem")
            check(list(n["descontos"]) == ["merc-azul"], "o desconto fora de 0,5 a 50% sai")
            check(n["roteiro"]["listas"] == ["semanal"], f"o roteiro: a repetida e a que não existe saem ({n['roteiro']['listas']})")
            two = await pg.evaluate("(c) => ECO_T.normalizes(c).roteiro.listas", {**STRANGE, "listas": STRANGE["listas"] + [{"id": "mensal", "nome": "Compra mensal"}], "roteiro": {"listas": ["semanal", "mensal"]}})
            check(two == [], f"o roteiro com duas listas fica sem nenhuma ({two})")
            tag = await pg.evaluate("[ECO_T.mainTag({tags: ['alimentos', 'bebe']}), ECO_T.mainTag({tags: ['alimentos']}), ECO_T.mainTag({})]")
            check(tag[0] == "bebe" and tag[1] is None and tag[2] is None, f"tagPrincipal: a das que nunca aparecem primeiro ({tag})")
            msgs = await pg.evaluate("""['NotAllowedError', 'NotFoundError', 'NotReadableError', 'NoApi', 'Outro'].map((n) => ECO_T.micError({name: n}))""")
            check(msgs[0].startswith("O microfone está bloqueado") and msgs[1] == "Não achei um microfone neste aparelho." and len(set(msgs)) == 5,
                  "erroMicrofone: uma frase para cada erro")
            target = await pg.evaluate("""(() => { const s = ECO_T.state, A = ECO_T.TARGET; s.perfil.interesses = ['pet']; s.perfil.restricoes = ['lactose'];
              s.perfil.nunca = ['alcool']; s.cotidiano.mercado = ['M']; s.cotidiano.farmacia = ['F'];
              return [A.pInt(), A.pRestr(), A.pNunca(), A.dMercado(), A.dFarmacia()]; })()""")
            check(target == [["pet"], ["lactose"], ["alcool"], ["M"], ["F"]], "ALVO: a lista de cada campo do perfil")
            name = await pg.evaluate("""(async () => { const m = ECO_T.MODE; ECO_T.MODE = 'exemplo';
              try { return await ECO_T.itemName('Arroz de Exemplo 5kg'); } finally { ECO_T.MODE = m; } })()""")
            check(name == "Arroz de Exemplo", f"nomeDoItem na prévia: só sai o tamanho ({name})")
            # O desenho é o da palavra que vem primeiro no nome, e cada fruta tem a dela
            DRAWINGS = {"Detergente líquido perfume de limão": "🧽", "Desinfetante lavanda e limão": "🧹", "Suco de laranja": "🧃", "Refrigerante de laranja 2 L": "🥤",
                        "Bolo de cenoura": "🍰", "Ração para gatos sabor frango": "🐾", "Sabonete de aveia": "🧴", "Chocolate ao leite": "🍫", "Pão de queijo": "🍞",
                        "Abacaxi": "🍍", "Banana prata": "🍌", "Limão taiti": "🍋", "Uva sem semente": "🍇", "Maçã gala": "🍎", "Laranja pera": "🍊", "Morango": "🍓",
                        "Lenço umedecido": "🍼", "Água sanitária": "🧹", "Água de coco": "🥥", "Água mineral": "💧", "Creme de leite": "🥛", "Creme dental": "🪥",
                        "Cápsulas de café": "☕", "Leite UHT integral": "🥛", "Peito de frango": "🍗", "Vela Flor": "🛒"}
            ic = await pg.evaluate("(ns) => ns.map((n) => renderDetached(ECO_T.itemIcon(n)).textContent)", list(DRAWINGS))
            bad = {n: v for n, v in zip(DRAWINGS, ic) if v != DRAWINGS[n]}
            check(not bad, f"iconeItem: o desenho da palavra que vem primeiro no nome ({bad})")
            cancel = await pg.evaluate("(() => { const g = {iv: setInterval(() => {}, 1000)}; ECO_T.SimulatedRecorder.prototype.cancel.call(g); return true; })()")
            check(cancel, "GravadorSimulado.cancel para o relógio")

            # -- a rede cortada: o aviso ao Inventário não quebra a tela
            await pg.route("**/api/reposicao/comprado", lambda r: r.abort())
            await pg.evaluate("ECO_T.repAvisaInventaria('Arroz de Exemplo', 30)")
            await pg.evaluate("ECO_T.repAvisaInventaria('', 0)")
            await pg.wait_for_timeout(300)
            check(not errors, f"o aviso sem rede não dá erro ({errors})")

            # -- os eventos que nenhum teste mandava
            did = await pg.evaluate("""(() => {
              const ev = (id, tipo, init) => { const e = document.getElementById(id); if (!e) return id; e.dispatchEvent(tipo === 'keydown' ? new KeyboardEvent('keydown', {bubbles: true, ...init}) : new Event(tipo, {bubbles: true})); return ''; };
              document.dispatchEvent(new Event('touchcancel'));
              return [ev('cmpCancel', 'click'), ev('mem-search-x', 'click'), ev('cfg-search-in', 'input'), ev('cfg-search-x', 'click'), ev('sync-ending', 'change'),
                ev('restock-every-heading', 'keydown', {key: 'Enter'}), ev('wish', 'keydown', {key: 'Enter'}), ev('chat-files', 'click'),
                ev('flyer-prev', 'click'), ev('coupon-list', 'click'), ev('household-dogs', 'change')].filter(Boolean); })()""")
            check(did == [], f"os elementos existem ({did})")
            await pg.wait_for_timeout(400)
            check(not errors, f"nenhum erro na tela ({errors})")
            await pg.evaluate("ECO_T.toast('Aviso de exemplo')")
            await pg.wait_for_timeout(7300)
            check(await pg.locator("#toast").is_hidden(), "o aviso some sozinho depois de 7 s")
            await b.close()
    summary()


asyncio.run(main())
