/* FA-V01, «Como faço para…?»: o botão Abrir da Conversa leva ao lugar que o manual diz, como «Mais › Configurações › Opções ›
   Família»: abre a tela e a aba, abre o cartão que está fechado, rola até ele e mostra por um instante onde é. Não liga nem
   muda nada: quem toca é a pessoa.

   Arquivo igual em todos os apps. Sem exportar nada: num app com módulos, `import "./open-path.js"`; numa
   página comum, <script src="open-path.js">. Os dois põem window.abreCaminho:

     abreCaminho.sabe(nomes, mapa)   nomes: ["Mais", "Configurações", "Opções", "Família"] → {tela, aba, resto}, ou null quando
                                     o app não tem essa tela (é uma do Home Assistant ou de um manual velho)
     abreCaminho.ir(nomes, mapa)     abre; devolve o que achou na tela

   mapa: {telas: [[chave, "Nome"], …] as do Mais; abas: [[chave, "Nome"], …] as das Configurações; config: a chave das
   Configurações; abre(tela, aba): o app abre a tela; raiz(): o document ou o shadowRoot; fora: o seletor do que não conta (o
   menu, as barras, a Conversa); cor: a do contorno; espera: até quantos ms procurar cada nome} */
(function () {
  if (typeof window === "undefined" || window.abreCaminho) return;
  const fold = (s) =>
    String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/\s*\((\d+|desligad[oa])\)$/, "").replace(/\s+/g, " ").trim();
  const waits = (ms) => new Promise((ok) => setTimeout(ok, ms));
  const key = (itemList, name) => ((itemList || []).find(([, n]) => fold(n) === fold(name)) || [])[0];

  function knows(names, mapData) {
    const ps = (names || []).filter(Boolean);
    if (ps[0] !== "Mais" || ps.length < 2) return null;
    const screen = key(mapData.telas, ps[1]);
    if (screen === undefined) return null;
    if (screen !== mapData.config || ps.length < 3) return { tela: screen, aba: "", resto: ps.slice(2) };
    const tab = key(mapData.abas, ps[2]);
    return tab === undefined ? null : { tela: screen, aba: tab, resto: ps.slice(3) };
  }

  /** O elemento da tela com esse nome: o igual (um título ou uma chave antes de um botão: o Adicionar do alto não é o cartão Adicionar);
   *  sem ele, o que começa por ele («Filmes e séries» e «Filmes e séries (TMDB)»). */
  function finds(root, name, outside) {
    const n = fold(name);
    let isEqual = null, button = null, near = null;
    for (const el of root.querySelectorAll("h2, h3, h4, h5, b, strong, span, label, button, summary, div, p")) {
      if (el.childElementCount > 6 || el.textContent.length > name.length + 60) continue;
      const t = fold(el.textContent);
      if (!t || (t !== n && !t.startsWith(n + " ") && !n.startsWith(t + " ("))) continue;
      if (!el.getClientRects().length || (outside && el.closest(outside))) continue;
      if (t === n && [...el.querySelectorAll("button:not([aria-expanded]), a")].some((x) => fold(x.textContent) === n)) continue; // só a volta do botão
      const b = el.closest("button, a, [aria-expanded]");
      if (t === n && b && !b.hasAttribute("aria-expanded")) {
        if (!button || button.contains(el)) button = el;
      } else if (t === n) {
        if (!isEqual || isEqual.contains(el)) isEqual = el; // o de dentro
        else break;
      } else if (!near || near.contains(el)) near = el;
    }
    return isEqual || button || near;
  }
  async function search(mapData, name, ms) {
    for (const end = Date.now() + ms; ; await waits(60)) {
      const el = finds(mapData.raiz(), name, mapData.fora);
      if (el || Date.now() > end) return el;
    }
  }

  function shows(el, color) {
    let block = el.closest("[aria-expanded], label, li") || el;
    for (let i = 0; i < 3 && block.parentElement && block.getBoundingClientRect().height < 36; i++) block = block.parentElement;
    block.scrollIntoView({ block: "center" });
    if (!block.animate) return;
    const c = color || "currentColor";
    block.animate([{ outline: `3px solid ${c}`, outlineOffset: "4px", borderRadius: "12px" }, { outline: `3px solid ${c}`, outlineOffset: "4px", borderRadius: "12px", offset: 0.8 }, { outline: "3px solid transparent", outlineOffset: "4px", borderRadius: "12px" }], { duration: 2200 });
  }

  async function goTo(names, mapData) {
    const where = knows(names, mapData);
    if (!where) return null;
    await mapData.abre(where.tela, where.aba);
    await waits(80); // a tela de antes sai
    let last = null;
    for (const name of where.resto) {
      let el = await search(mapData, name, mapData.espera || (last ? 700 : 2500));
      if (!el) break;
      const hdr = el.closest("[aria-expanded]");
      if (hdr && hdr.getAttribute("aria-expanded") === "false" && !hdr.hasAttribute("aria-haspopup")) {
        hdr.click();
        await waits(120);
        el = (el.isConnected && el) || (await search(mapData, name, 700)) || el; // o app desenhou de novo
      }
      last = el;
    }
    if (last) shows(last, mapData.cor);
    return last;
  }

  window.abreCaminho = { sabe: knows, ir: goTo };
})();
