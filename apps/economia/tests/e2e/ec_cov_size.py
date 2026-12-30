# A cobertura da tela: os caminhos do best_size, a Melhor compra pelo tamanho, que o ec_sizes só passa por alguns: sem tamanho que compare, a
# referência sem preço no de sempre, o Compensa o menor e o maior, o online que chega depois de acabar, o Compensa, mas dura muito, o palpite do
# tamanho (o item sem tamanho no nome) e as notas do Tamanho de sempre. Pelo window.ECO_T (inside.py), trocando o D.lista a cada caso; lojas,
# itens e valores inventados.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, page, summary
from inside import on_the_inside

OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-azul", "Mercado Azul", 0.8), ("merc-verde", "Mercado Verde", 1.5)]),
    category("online", [("onl-exemplo", "Loja Online Exemplo", None)])], "lista": []}
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "online"], "perfil": {"adultos": 2},
       "lista": [{"produto": "Arroz de Exemplo"}]}

# cada caso: o item do D.lista (sem o produto), o item da lista, o ritmo (r) e o espaço para estoque
WHEEL = """([prod, cru, it, r, estoque]) => {
  const T = ECO_T, antes = T.D.lista, est = T.state.cotidiano.estoque;
  T.D.lista = [Object.assign({produto: prod}, cru)];
  T.state.cotidiano.estoque = estoque;
  try {
    const item = Object.assign({produto: prod}, it), m = T.bestSize(item, r, T.pricesOf(prod));
    if (!m) return null;
    const d = renderDetached(m.html), lis = renderDetached([m.lista, m.fora], 'ul');
    const t = (e) => e ? e.textContent.replace(/\\u00a0/g, ' ') : '';
    return {chip: t(d.querySelector('.dchip')), chipOn: !!d.querySelector('.dchip.on'), chipWarn: !!d.querySelector('.dchip.warn'),
      linha: t(d.querySelector('p:not(.i-nota)')), nota: t(d.querySelector('.i-nota')), economia: m.economia, principal: m.principal,
      n: m.n, nFora: m.nFora, foraTxt: m.foraTxt, dica: !!m.dica, prox: !!(m.dica && m.dica.prox), escolhida: lis.querySelectorAll('li.escolhida').length};
  } finally { T.D.lista = antes; T.state.cotidiano.estoque = est; }
}"""

KG = {"quantidade": 1, "unidade": "kg"}


def size(network, q, price, **x):
    return dict({"rede": network, "quantidade": q, "preco": price}, **x)


async def main():
    with App(CFG, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p, without_csp=True)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await on_the_inside(pg, app.url)
            runs = lambda *a: pg.evaluate(WHEEL, list(a))  # noqa: E731

            # -- sem o que comparar: null
            check(await runs("Feijão de Exemplo", {"precos": {"merc-azul": 8}}, {}, {}, "normal") is None, "sem base nem tamanhos, nada")
            check(await runs("Feijão de Exemplo", {"precos": {"merc-azul": 8}, "base": {"quantidade": 0, "unidade": "kg"},
                                                   "tamanhos": [size("merc-verde", 5, 30)]}, {}, {}, "normal") is None, "o de sempre sem quantidade, nada")
            check(await runs("Feijão de Exemplo", {"precos": {}, "base": KG, "tamanhos": [size("merc-verde", 5, 30)]}, {}, {}, "normal") is None,
                  "uma opção só, nada")
            check(await runs("Feijão de Exemplo", {"precos": {"merc-azul": 8, "merc-verde": 9}, "base": KG,
                                                   "tamanhos": [size("merc-verde", 1, 9.5)]}, {}, {}, "normal") is None, "um tamanho só, nada")

            # -- a referência sem preço no tamanho de sempre: o menor acima dele; nenhum acima, o primeiro
            r1 = await runs("Feijão de Exemplo", {"precos": {}, "base": KG, "tamanhos": [size("merc-azul", 2, 16), size("merc-verde", 5, 45)]},
                            {}, {"media": 14}, "")
            check(r1 is not None and r1["foraTxt"].endswith("no seu ritmo).") and "6 meses" in r1["foraTxt"], f"sem o de sempre, o de 2 kg ({r1})")
            r2 = await runs("Feijão de Exemplo", {"precos": {}, "base": {"quantidade": 100, "unidade": "kg"},
                                                  "tamanhos": [size("merc-azul", 1, 9), size("merc-verde", 2, 17)]}, {}, {"media": 30}, "outro")
            check(r2 is not None and r2["n"] >= 1, f"o de sempre grande demais, o primeiro; o estoque que não existe vale 180 dias ({r2})")

            # -- Tamanho de sempre: os pacotes de sempre saem mais em conta que o grande
            s1 = await runs("Feijão de Exemplo", {"precos": {"merc-azul": 10}, "base": KG, "tamanhos": [size("merc-verde", 5, 50.5)]},
                            {}, {}, "normal")
            check(s1["chip"] == "Tamanho de sempre" and s1["nota"].startswith("5 × 1 kg sai R$ 50,00 (Mercado Azul), menos que 5 kg por R$ 50,50"),
                  f"5 do de sempre, menos que o grande ({s1})")
            # o grande economiza pouco
            s2 = await runs("Feijão de Exemplo", {"precos": {"merc-azul": 10}, "base": KG, "tamanhos": [size("merc-verde", 5, 49)]},
                            {}, {}, "normal")
            check(s2["chip"] == "Tamanho de sempre" and "economiza só R$ 1,00" in s2["nota"], f"o grande economiza pouco ({s2})")
            # o grande não cabe em pacotes de sempre (30 kg) e sai mais caro por quilo
            s3 = await runs("Feijão de Exemplo", {"precos": {"merc-azul": 10}, "base": KG, "tamanhos": [size("merc-verde", 30, 400)]},
                            {}, {}, "normal")
            check(s3["chip"] == "Tamanho de sempre" and "mais caro que o de 1 kg" in s3["nota"], f"o grande mais caro por quilo ({s3})")
            # o de sempre é o maior: sem nota
            s4 = await runs("Feijão de Exemplo", {"precos": {"merc-azul": 50}, "base": {"quantidade": 5, "unidade": "kg"},
                                                  "tamanhos": [size("merc-verde", 1, 12)]}, {}, {}, "normal")
            check(s4["chip"] == "Tamanho de sempre" and s4["nota"] == "" and s4["linha"].startswith("5 kg sai R$ 10,00/kg"), f"o de sempre é o maior ({s4})")

            # -- Compensa o menor, online, que chega depois de acabar; e um ainda mais barato que dura demais
            m1 = await runs("Feijão de Exemplo", {"precos": {"merc-azul": 60}, "base": {"quantidade": 5, "unidade": "kg"},
                                                  "tamanhos": [size("onl-exemplo", 2, 16, frete=0, prazo_dias=5), size("merc-verde", 20, 100)]},
                            {}, {"media": 14, "dias": 2}, "mes")
            check(m1["chip"] == "Compensa o menor" and m1["chipOn"] and not m1["principal"] and m1["dica"]
                  and "Chega em 5 dias, depois de acabar: compre o de sempre agora" in m1["nota"]
                  and "20 kg sai mais barato, mas duraria uns" in m1["nota"] and "para " not in m1["nota"].split("duraria")[1]
                  and m1["nFora"] == 1, f"Compensa o menor, online e depois de acabar ({m1})")
            # Compensa o maior, sem o ritmo (para 2 pessoas), na loja: principal
            m2 = await runs("Feijão de Exemplo", {"precos": {"merc-azul": 10}, "base": KG, "tamanhos": [size("merc-verde", 5, 40)]},
                            {}, {}, "normal")
            check(m2["chip"] == "Compensa o maior" and m2["principal"] and m2["economia"] >= 0 and "Para 2 pessoas, dura uns" in m2["nota"],
                  f"Compensa o maior ({m2})")
            # com o maior escolhido: a linha escolhida
            m3 = await runs("Feijão de Exemplo", {"precos": {"merc-azul": 10}, "base": KG, "tamanhos": [size("merc-verde", 5, 40), size("merc-azul", 2, 19)]},
                            {"escolha": {"rede": "merc-azul", "q": 2}}, {}, "normal")
            check(m3["escolhida"] == 1, f"a escolhida marcada ({m3})")

            # -- Compensa, mas dura muito: o mais barato dura mais que o estoque
            d1 = await runs("Feijão de Exemplo", {"precos": {"merc-azul": 10}, "base": KG, "tamanhos": [size("merc-verde", 5, 30)]},
                            {}, {"media": 7}, "mes")
            check(d1["chip"] == "Compensa, mas dura muito" and d1["chipWarn"] and "Fique no de 1 kg" in d1["nota"] and "no seu ritmo, dura" in d1["nota"],
                  f"Compensa, mas dura muito ({d1})")
            # o menor que compensa, mas dura mais que o estoque (o de sempre também dura)
            d2 = await runs("Feijão de Exemplo", {"precos": {"merc-azul": 100}, "base": {"quantidade": 10, "unidade": "kg"},
                                                  "tamanhos": [size("merc-verde", 8, 60)]}, {}, {"media": 60}, "mes")
            check(d2["chip"] == "Compensa o menor" and d2["chipWarn"] and d2["nota"].endswith("."), f"o menor que dura muito ({d2})")

            # -- o palpite: o item sem tamanho no nome, com o de sempre bem acima do comum
            pal = {"precos": {"merc-azul": 18.4}, "base": {"quantidade": 0.4, "unidade": "kg"},
                   "tamanhos": [size("onl-exemplo", 1, 17, frete=0, prazo_dias=3), size("merc-verde", 1, 18), size("merc-verde", 5, 75)]}
            p1 = await runs("Peito de Exemplo", pal, {}, {"media": 7, "dias": 1}, "mes")
            check(p1["chip"] == "Mais barato por quilo" and not p1["principal"] and p1["prox"] and "Chega em 3 dias, depois de acabar." in p1["nota"]
                  and "5 kg sai mais barato, mas duraria uns" in p1["nota"] and "contra" in p1["nota"], f"o palpite, online e depois de acabar ({p1})")
            p2 = await runs("Peito de Exemplo", pal, {}, {}, "normal")
            check(p2["chip"] == "Mais barato por quilo" and p2["principal"] and "Chega em" not in p2["nota"], f"o palpite, sem o ritmo ({p2})")

            med = await pg.evaluate("[ECO_T.median([]), ECO_T.median([3, 1, 2]), ECO_T.median([4, 1, 0, 2, 3])]")
            check(med == [0, 2, 2.5], f"a mediana ({med})")
            check(not errors, f"nenhum erro na tela ({errors})")
            await b.close()


asyncio.run(main())
summary()
