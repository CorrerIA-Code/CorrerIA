/* O relatório numa tela do app. O servidor faz a parte do relatório (relatorio?parte=1: o estilo dele e o conteúdo, sem a página em volta) e o
   <rel-corpo> põe essa parte num Shadow DOM só dela: o visual do relatório não mexe no do app, nem o contrário. O app desenha o alto da tela (a
   barra lateral, o ‹ Mais), as escolhas e o Baixar PDF.

   Igual no ResolvIA e no MemorIA (frontend/src/shared/report-screen.js). */

/** <rel-corpo .html=${"<style>…</style><main>…</main>"}>: a parte do relatório que o servidor fez. */
// fora do navegador (os testes no Node), uma classe vazia no lugar do HTMLElement
const Element = typeof HTMLElement === "undefined" ? class {} : HTMLElement;
export class ReportBody extends Element {
  set html(v) {
    const t = String(v == null ? "" : v);
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    if (this._html === t) return;
    this._html = t;
    this.shadowRoot.innerHTML = t;
  }

  get html() {
    return this._html || "";
  }
}
if (typeof customElements !== "undefined" && !customElements.get("rel-corpo")) customElements.define("rel-corpo", ReportBody);

/**
 * Baixar PDF: o app fica no quadro do Home Assistant, e o app do Home Assistant no Android só baixa o que a página dele
 * pede (o link do quadro não faz nada lá). Então o link vai para a página de cima, como o Home Assistant baixa os
 * backups dele: um link lá, com download, clicado. Devolve true quando baixou assim; noutra origem (sem o quadro), false,
 * e o link baixa como sempre.
 */
export function downloadAtTop(ev) {
  const a = ev && ev.currentTarget;
  if (!a || !a.href) return false;
  try {
    const d = window.top.document;
    const l = d.createElement("a");
    l.href = a.href;
    l.download = a.getAttribute("download") || "";
    l.target = "_blank";
    l.style.display = "none";
    d.body.appendChild(l);
    l.dispatchEvent(new MouseEvent("click"));
    d.body.removeChild(l);
    ev.preventDefault();
    return true;
  } catch {
    return false;
  }
}

/** O nome do arquivo com o dia de hoje: pendencias-2026-12-01.pdf. */
export function nameOfDay(prefix, d = new Date()) {
  const p = (n) => String(n).padStart(2, "0");
  return `${prefix}-${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}.pdf`;
}

/** Os dados que a parte do relatório traz na .relatorio (data-escolhas: as escolhas do alto da tela; data-faltam: os emojis
 *  que o PDF ainda não tem), lidos do texto que o servidor mandou. */
export function partData(text) {
  const main = /<(?:main|div)\b[^>]*>/.exec(String(text || ""));
  const read = (k, empty) => {
    const m = main && new RegExp(`\\sdata-${k}="([^"]*)"`).exec(main[0]);
    if (!m) return empty;
    const v = m[1].replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");
    try {
      return JSON.parse(v);
    } catch {
      return empty;
    }
  };
  return { escolhas: read("escolhas", null), faltam: read("faltam", []) };
}

/**
 * Os emojis do PDF (MemorIA 1.41.0): o servidor não tem a figura de cada emoji; o app desenha os que faltam (48 × 48, com
 * a transparência), como a página do relatório fazia, e devolve {emoji: os bytes em base64} para mandar a ele. Nada das
 * folhas vai: só como este aparelho desenha cada emoji.
 */
export function drawEmojis(stillMissing) {
  const S = 48;
  const g = {};
  try {
    const c = document.createElement("canvas");
    c.width = c.height = S;
    const x = c.getContext("2d", { willReadFrequently: true });
    for (const e of stillMissing || []) {
      x.clearRect(0, 0, S, S);
      x.font = '38px "Noto Color Emoji","Apple Color Emoji","Segoe UI Emoji","Twemoji Mozilla",sans-serif';
      x.textAlign = "center";
      x.textBaseline = "middle";
      x.fillStyle = "#141a22";
      x.fillText(e, S / 2, S / 2 + 2);
      const d = x.getImageData(0, 0, S, S).data;
      let has = false;
      for (let i = 3; i < d.length; i += 4) if (d[i] > 8) { has = true; break; }
      if (!has) continue;
      let s = "";
      for (let i = 0; i < d.length; i++) s += String.fromCharCode(d[i]);
      g[e] = btoa(s);
    }
  } catch {
    return {};
  }
  return g;
}