// O leitor de código de barras (a pistola) e os atalhos do teclado. Mixed into <cronologia-app>.
import { EMBED_CHAT } from "./keys.js";

/** A chave de acesso de uma nota; desde julho de 2026, com letras nas 12 primeiras posições do CNPJ. No dígito, cada letra vale o código dela menos 48. */
const NFCE_KEY = /\d{6}[0-9A-Z]{12}\d{26}/;

export const BarcodeMixin = (Base) => class extends Base {
  /** Na Tela cheia do CorrerIA (?painel=1), captura bip de leitor QR/código de barras NF-e/NFC-e mesmo sem campo focado. */
  _bipLimpar() {
    this._bipBuf = "";
    this._bipUlt = 0;
    clearTimeout(this._bipTimer);
    this._bipTimer = 0;
  }

  _ehCupomNfce(texto) {
    const t = String(texto || "").trim();
    if (!t || /\n/.test(t)) return false;
    const chOk = (ch) => {
      if (ch.length !== 44 || !NFCE_KEY.test(ch)) return false;
      const uf = Number(ch.slice(0, 2)), mes = Number(ch.slice(4, 6)), mod = ch.slice(20, 22);
      if (uf < 11 || uf > 53 || mes < 1 || mes > 12 || (mod !== "55" && mod !== "65")) return false;
      let soma = 0, peso = 2;
      for (let i = 42; i >= 0; i--) { soma += (ch.charCodeAt(i) - 48) * peso; peso = peso === 9 ? 2 : peso + 1; }
      const r = soma % 11;
      return (r < 2 ? 0 : 11 - r) === Number(ch[43]);
    };
    if (/^https?:\/\/\S+$/i.test(t)) {
      const m = t.toUpperCase().match(NFCE_KEY);
      if (m && chOk(m[0])) return true;
      return /(?:sefaz|sef\.|fazenda|nfe|nfce|sat\.)/i.test(t) && /[?&](?:p|chNFe|chave)=/i.test(t);
    }
    return /^[\dA-Z\s.\-/]+$/i.test(t) && chOk(t.replace(/[\s.\-/]/g, "").toUpperCase());
  }

  _onBipNfce = (e) => {
    if (!EMBED_CHAT || this._sheet || this._cam) { if (this._bipBuf) this._bipLimpar(); return; }
    const el = (e.composedPath && e.composedPath()[0]) || e.target;
    if (el && el.closest && el.closest("input, textarea, select, [contenteditable]")) { if (this._bipBuf) this._bipLimpar(); return; }
    if (e.key === "Shift" || e.key === "AltGraph" || e.key === "CapsLock" || e.key === "Dead") return;
    if (e.ctrlKey || e.altKey || e.metaKey) { if (this._bipBuf) this._bipLimpar(); return; }
    const agora = Date.now();
    if (this._bipBuf && agora - (this._bipUlt || 0) > 180) this._bipLimpar();
    const enviar = () => {
      const v = String(this._bipBuf || "").trim();
      this._bipLimpar();
      if (this._ehCupomNfce(v)) this._tellParent("nfce", { texto: v });
    };
    if (e.key === "Enter" || e.key === "Tab") {
      if ((this._bipBuf || "").length >= 10 && this._ehCupomNfce(this._bipBuf)) {
        e.preventDefault();
        e.stopPropagation();
        enviar();
        return;
      }
      this._bipLimpar();
      return;
    }
    if (e.key.length === 1) {
      this._bipBuf = (this._bipBuf || "") + e.key;
      this._bipUlt = agora;
      if (this._bipBuf.length > 500) { this._bipLimpar(); return; }
      if (this._bipBuf.length >= 8 && (/^https?:/i.test(this._bipBuf) || /^\d{8,}$/.test(this._bipBuf))) {
        if (e.key === " " || e.key === "/") e.preventDefault();
      }
      clearTimeout(this._bipTimer);
      if (this._bipBuf.length >= 44) this._bipTimer = setTimeout(enviar, 260);
    } else {
      this._bipLimpar();
    }
  };

  /** "/" opens the search (Calendário › Lista) with the cursor in it, unless something is being typed. */
  _onKey = (e) => {
    if (e.ctrlKey && !e.altKey && !e.metaKey && (e.code === "Space" || e.key === " ")) {
      if (this._toggleChatKey()) e.preventDefault();
      return;
    }
    // Tela cheia: Esc leaves it (a window open over it closes first, by its own Esc)
    if (e.key === "Escape" && this._full && !this._embed && !this._sheet && !this._cam) {
      const t = (e.composedPath && e.composedPath()[0]) || e.target;
      if (!(t && t.closest && t.closest(".sheet"))) this._setFull(false);
      return;
    }
    // Tela cheia, → and ← step through the next sheets of the MemorIA (unless something is being typed)
    if ((e.key === "ArrowRight" || e.key === "ArrowLeft") && this._fullOn() && !this._sheet && !e.ctrlKey && !e.metaKey && !e.altKey && !e.shiftKey) {
      const t = (e.composedPath && e.composedPath()[0]) || e.target;
      if (t && t.closest && t.closest("input, textarea, select, [contenteditable]")) return;
      if (this._memoStep(e.key === "ArrowRight" ? 1 : -1)) e.preventDefault();
      return;
    }
    if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey || this._sheet || this._fullOn()) return;
    const t = (e.composedPath && e.composedPath()[0]) || e.target;
    if (t && t.closest && t.closest("input, textarea, select, [contenteditable]")) return;
    e.preventDefault();
    // 1.224.0 (a tecla / nos 8 apps): o Procurar da tela em que a pessoa está (o do Agora abre a busca na primeira letra); sem ele, a busca de sempre
    const raiz = this.renderRoot;
    const aqui = raiz && raiz.querySelectorAll ? [...raiz.querySelectorAll(".page .search-box input, .page .busca-rapida input")].find((i) => i.offsetWidth) : null;
    if (aqui) aqui.focus();
    else this._toSearch();
  };

  /** Buscar: the search of Calendário › Lista (from the box of Agora, the sidebar or "/"), the cursor in it. */
  _toSearch(q = null) {
    if (q != null) this._query = q;
    this._focusSearch = true;
    this._mode = "lista"; // not saved: the calendar opens next time as you left it
    if (this._view().name !== "calendar") this._go("/calendario");
    else this.requestUpdate();
  }
};
