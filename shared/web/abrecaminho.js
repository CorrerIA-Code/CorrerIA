/* FA-V01, «Como faço para…?»: o botão Abrir da Conversa leva ao lugar que o manual diz, como «Mais › Configurações › Opções ›
   Família»: abre a tela e a aba, abre o cartão que está fechado, rola até ele e mostra por um instante onde é. Não liga nem
   muda nada: quem toca é a pessoa.

   Arquivo igual em todos os apps (tools/iguais.py). Sem exportar nada: num app com módulos, `import "./abrecaminho.js"`; numa
   página comum, <script src="abrecaminho.js">. Os dois põem window.abreCaminho:

     abreCaminho.sabe(nomes, mapa)   nomes: ["Mais", "Configurações", "Opções", "Família"] → {tela, aba, resto}, ou null quando
                                     o app não tem essa tela (é uma do Home Assistant ou de um manual velho)
     abreCaminho.ir(nomes, mapa)     abre; devolve o que achou na tela

   mapa: {telas: [[chave, "Nome"], …] as do Mais; abas: [[chave, "Nome"], …] as das Configurações; config: a chave das
   Configurações; abre(tela, aba): o app abre a tela; raiz(): o document ou o shadowRoot; fora: o seletor do que não conta (o
   menu, as barras, a Conversa); cor: a do contorno; espera: até quantos ms procurar cada nome} */
(function () {
  if (typeof window === "undefined" || window.abreCaminho) return;
  const dobra = (s) =>
    String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/\s*\((\d+|desligad[oa])\)$/, "").replace(/\s+/g, " ").trim();
  const espera = (ms) => new Promise((ok) => setTimeout(ok, ms));
  const chave = (lista, nome) => ((lista || []).find(([, n]) => dobra(n) === dobra(nome)) || [])[0];

  function sabe(nomes, mapa) {
    const ps = (nomes || []).filter(Boolean);
    if (ps[0] !== "Mais" || ps.length < 2) return null;
    const tela = chave(mapa.telas, ps[1]);
    if (tela === undefined) return null;
    if (tela !== mapa.config || ps.length < 3) return { tela, aba: "", resto: ps.slice(2) };
    const aba = chave(mapa.abas, ps[2]);
    return aba === undefined ? null : { tela, aba, resto: ps.slice(3) };
  }

  /** O elemento da tela com esse nome: o igual (um título ou uma chave antes de um botão: o Adicionar do alto não é o cartão Adicionar);
   *  sem ele, o que começa por ele («Filmes e séries» e «Filmes e séries (TMDB)»). */
  function acha(raiz, nome, fora) {
    const n = dobra(nome);
    let igual = null, botao = null, perto = null;
    for (const el of raiz.querySelectorAll("h2, h3, h4, h5, b, strong, span, label, button, summary, div, p")) {
      if (el.childElementCount > 6 || el.textContent.length > nome.length + 60) continue;
      const t = dobra(el.textContent);
      if (!t || (t !== n && !t.startsWith(n + " ") && !n.startsWith(t + " ("))) continue;
      if (!el.getClientRects().length || (fora && el.closest(fora))) continue;
      if (t === n && [...el.querySelectorAll("button:not([aria-expanded]), a")].some((x) => dobra(x.textContent) === n)) continue; // só a volta do botão
      const b = el.closest("button, a, [aria-expanded]");
      if (t === n && b && !b.hasAttribute("aria-expanded")) {
        if (!botao || botao.contains(el)) botao = el;
      } else if (t === n) {
        if (!igual || igual.contains(el)) igual = el; // o de dentro
        else break;
      } else if (!perto || perto.contains(el)) perto = el;
    }
    return igual || botao || perto;
  }
  async function procura(mapa, nome, ms) {
    for (const fim = Date.now() + ms; ; await espera(60)) {
      const el = acha(mapa.raiz(), nome, mapa.fora);
      if (el || Date.now() > fim) return el;
    }
  }

  function mostra(el, cor) {
    let bloco = el.closest("[aria-expanded], label, li") || el;
    for (let i = 0; i < 3 && bloco.parentElement && bloco.getBoundingClientRect().height < 36; i++) bloco = bloco.parentElement;
    bloco.scrollIntoView({ block: "center" });
    if (!bloco.animate) return;
    const c = cor || "currentColor";
    bloco.animate([{ outline: `3px solid ${c}`, outlineOffset: "4px", borderRadius: "12px" }, { outline: `3px solid ${c}`, outlineOffset: "4px", borderRadius: "12px", offset: 0.8 }, { outline: "3px solid transparent", outlineOffset: "4px", borderRadius: "12px" }], { duration: 2200 });
  }

  async function ir(nomes, mapa) {
    const onde = sabe(nomes, mapa);
    if (!onde) return null;
    await mapa.abre(onde.tela, onde.aba);
    await espera(80); // a tela de antes sai
    let ultimo = null;
    for (const nome of onde.resto) {
      let el = await procura(mapa, nome, mapa.espera || (ultimo ? 700 : 2500));
      if (!el) break;
      const cab = el.closest("[aria-expanded]");
      if (cab && cab.getAttribute("aria-expanded") === "false" && !cab.hasAttribute("aria-haspopup")) {
        cab.click();
        await espera(120);
        el = (el.isConnected && el) || (await procura(mapa, nome, 700)) || el; // o app desenhou de novo
      }
      ultimo = el;
    }
    if (ultimo) mostra(ultimo, mapa.cor);
    return ultimo;
  }

  window.abreCaminho = { sabe, ir };
})();
