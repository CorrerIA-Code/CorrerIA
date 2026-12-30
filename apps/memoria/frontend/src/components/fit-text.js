// O nome dos blocos cabe na capa: a letra diminui até caber. Mixed into <memoria-app>.
export const FitText = (Base) => class extends Base {
  /**
   * A name as a title (a block on its screen or in Agora) never breaks inside a word: when a word doesn't fit the
   * width, the letters get smaller until it does (down to 20 px).
   */
  _fitTitles() {
    for (const el of this.renderRoot.querySelectorAll(".fit-title")) {
      const key = `${el.textContent}|${el.clientWidth}`;
      if (el.dataset.fit === key) continue;
      el.style.fontSize = "";
      let size = parseFloat(getComputedStyle(el).fontSize) || 34;
      // Até 16 px; com o Voltar ao lado do nome, em 320 px uma palavra comprida não cabia com 20 px. Até 12 px; com o ícone do bloco entre o Voltar
      // e o nome, sobra menos lugar
      while (el.scrollWidth > el.clientWidth + 1 && size > 12) {
        size -= 2;
        el.style.fontSize = `${size}px`;
      }
      el.dataset.fit = key;
    }
  }

  /**
   * O nome na capa do caderno, sempre inteiro. A capa tem sempre o mesmo tamanho: quem cede é a letra (25, 22 e 20 px), até a maior palavra caber
   * inteira e o nome ficar em três linhas; o mais comprido segue em mais linhas (antes, «…»), e a letra só diminui de novo (até 14 px) se ele ou uma
   * palavra ainda não cabe na capa. Só a palavra que nem assim cabe quebra no meio.
   */
  _fitCovers() {
    const passes = (b) => b.scrollWidth > b.clientWidth;
    const doesNotFit = (b) => b.closest(".cover").scrollHeight > b.closest(".cover").clientHeight;
    // todas de uma vez, primeiro lendo e depois mudando: uma por uma, a tela era medida de novo a cada capa
    let names = [...this.renderRoot.querySelectorAll(".cover .sticker b")]
      .map((b) => [b, b.clientWidth, `${b.textContent}|${b.clientWidth}`])
      .filter(([b, wid, key]) => wid && b.dataset.fit !== key)
      .map(([b, , key]) => ((b.dataset.fit = key), b.removeAttribute("style"), b));
    let before = 25;
    for (const px of [22, 20, 18, 16, 14]) {
      names = names.filter((b) => passes(b) || (px >= 20 ? b.clientHeight > before * 3.7 : doesNotFit(b))); // 3,7 letras: mais de três linhas
      for (const b of names) b.style.fontSize = `${px}px`;
      before = px;
    }
    for (const b of names.filter(passes)) b.style.cssText = "font-size: 20px; overflow-wrap: anywhere";
  }
};
