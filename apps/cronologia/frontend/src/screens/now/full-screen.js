// A Tela cheia: o botão, o que ela pede e o relógio grande. Mixed into <cronologia-app>.
import { html, svg, nothing } from "../../../vendor/lit-all.min.js";
import { parentHass } from "../../api/api.js";
import { WEATHER_IC } from "./panel-cards.js";
import { hm } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { EMBED_CHAT } from "../../core/keys.js";

const svgLine = (x1, y1, x2, y2, cls) => svg`<line class=${cls} x1=${x1} y1=${y1} x2=${x2} y2=${y2}></line>`;
const svgPath = (d, cls) => svg`<path class=${cls} d=${d}></path>`;

export const FullScreen = (Base) => class extends Base {
  /**
   * The clock of the Tela cheia with its icon and, beside it, the temperature of now (the first weather.* that answers in the Home Assistant around,
   * like the Tempo of the CorrerIA), with the icon of the condition.
   */
  _fullClock() {
    const p = parentHass();
    const w = p && p.states
      ? Object.values(p.states)
          .filter((s) => s && String(s.entity_id).startsWith("weather.") && !["unavailable", "unknown"].includes(s.state))
          .sort((a, b) => a.entity_id.localeCompare(b.entity_id))[0]
      : null;
    const t = w && w.attributes ? Number(w.attributes.temperature) : NaN;
    const temp = Number.isFinite(t)
      ? html`<span class="full-temp" title=${w.attributes.friendly_name || "Tempo"}>${icon(WEATHER_IC[w.state] || "cloud")}${Math.round(t)}°</span>`
      : nothing;
    return html`<span class="full-clock">${icon("clock-3", "fc-ic")}${hm(new Date(this._now))}${temp}</span>`;
  }

  /**
   * O Tela cheia do Agora vai com as ações do alto, antes do Adicionar, com o nome ao lado do ícone, como o Conversar e o Falar; antes ficava
   * sozinho na linha do título. Na Tela cheia, o Sair continua no alto dela (o _withFullBtn).
   */
  _fullTopBtn() {
    if (this._view().name !== "now" || !this._cals().length || !this._wide || this._embed || this._fullOn()) return nothing;
    return html`<button class="mic-top full-top" @click=${() => this._setFull(true)} aria-label="Tela cheia" title="Tela cheia">${icon("maximize")}<span class="top-lbl">Tela cheia</span></button>`;
  }

  // ---------- Tela cheia, like the MemorIA: Agora only, for the tablet on the wall or the TV of the house

  /** Tela cheia is on, on a big screen, and Agora is on screen. */
  _fullOn() {
    return !!this._full && (!!this._wide || !!this._embed) && this._shownView().name === "now";
  }

  /**
   * Dentro do CorrerIA, o Adicionar laranja depois do Sair da tela cheia; o toque manda ao CorrerIA o lugar do botão ({painel: "adicionar", x, y, w,
   * h}), e o menu dos apps dele abre embaixo, por cima do painel.
   */
  _renderAddPanel(tell) {
    const opens = (e) => {
      const r = e.currentTarget.getBoundingClientRect();
      tell("adicionar", { x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height) });
    };
    return html`<button class="full-btn add" @click=${opens} aria-haspopup="true" aria-label="Adicionar" title="Adicionar">${icon("plus")}<span class="top-lbl">Adicionar</span></button>`;
  }

  /** Agora, on a big screen (like the MemorIA): the title with the button of the Tela cheia at its right (on, the same place leaves it). */
  _withFullBtn(h1) {
    if (this._view().name !== "now" || !this._cals().length || (!this._wide && !this._embed)) return h1;
    const on = this._fullOn();
    // inside the CorrerIA: the clock only (the CorrerIA has its own Sair da tela cheia)
    if (this._embed) {
      // Inside the CorrerIA, its Conversa and its Sair da tela cheia here at the top (no strip at its side)
      const tell = (action, extra) => this._tellParent(action, extra);
      const c = this._conv || {};
      // O número, com o desenho do número do Agora; com um CorrerIA de antes, só o ponto
      const talk = c.novas ? `Conversar: ${c.novas} ${c.novas === 1 ? "mensagem não lida" : "mensagens não lidas"}` : "Conversar";
      const chat = EMBED_CHAT
        ? html`${c.conversar === false ? nothing : html`<button class="full-btn conv ${c.aberta ? "on" : ""} ${c.novidade && !c.novas ? "is-new" : ""}" aria-pressed=${c.aberta ? "true" : "false"} @click=${() => tell("conversa")} aria-label=${talk} title=${talk}>${icon("message-circle")}<span class="top-lbl">Conversar</span>${c.novas ? html`<span class="side-badge" aria-hidden="true">${c.novas > 99 ? "99+" : c.novas}</span>` : nothing}</button>`}
            <button class="full-btn" @click=${() => tell("sair")} aria-label="Sair da tela cheia" title="Sair da tela cheia">${icon("minimize")}<span class="top-lbl">Sair da tela cheia</span></button>${c.adicionar ? this._renderAddPanel(tell) : nothing}`
        : nothing;
      // The quick request (the CorrerIA 1.51.0 says it takes it: pedir). Depois do relógio
      const askFor = EMBED_CHAT && on && c.pedir ? this._renderRequest() : nothing;
      // The Anotações of the MemorIA, before the Conversar (with it open, the button closes it and shows the sheet); Always with the MemorIA
      // answering, and the sheet opens in the place of the Conversa (_renderPanel9) 1.193.0: com o YouTube aberto (e não fixado), abrir as
      // Anotações fecha o YouTube como fecha a Conversa
      const guest = c.youtube_aberto ? "youtube" : c.spotify_aberto ? "spotify" : c.radio_aberto ? "radio" : c.aberta ? "conversa" : "";
      const memo = on ? this._renderMemoBtn(!!(EMBED_CHAT && guest), () => tell(guest)) : nothing;
      // O YouTube entre as Anotações e o Conversar; o toque manda {painel: "youtube"}
      const yt = EMBED_CHAT && on && c.youtube
        ? html`<button class="full-btn yt-btn ${c.youtube_aberto ? "on" : ""}" aria-pressed=${c.youtube_aberto ? "true" : "false"} @click=${() => tell("youtube")} aria-label="YouTube" title="YouTube">${icon("youtube")}<span class="top-lbl">YouTube</span></button>`
        : nothing;
      const spotify = EMBED_CHAT && on && c.spotify
        ? html`<button class="full-btn spotify-btn ${c.spotify_aberto ? "on" : ""}" aria-pressed=${c.spotify_aberto ? "true" : "false"} @click=${() => tell("spotify")} aria-label="Spotify" title="Spotify">${icon("music")}<span class="top-lbl">Spotify</span></button>`
        : nothing;
      const radio = EMBED_CHAT && on && c.radio
        ? html`<button class="full-btn spotify-btn ${c.radio_aberto ? "on" : ""}" aria-pressed=${c.radio_aberto ? "true" : "false"} @click=${() => tell("radio")} aria-label="Rádio" title="Rádio">${icon("radio")}<span class="top-lbl">Rádio</span></button>`
        : nothing;
      // A Visita, que tira os remédios e as contas do painel; o toque manda {painel: "visita"}
      const withVisitor = this._withVisit();
      const visitSays = withVisitor ? "Visita em casa: mostrar tudo de novo" : "Visita em casa: esconder o dinheiro, os remédios e as contas";
      const visit = EMBED_CHAT && on && c.visita != null
        ? html`<button class="full-btn visit-btn ${withVisitor ? "on" : ""}" aria-pressed=${withVisitor ? "true" : "false"} @click=${() => tell("visita")} aria-label=${visitSays} title=${visitSays}>${icon("eye-off")}<span class="top-lbl">Visita</span></button>`
        : nothing;
      // O Procurar sempre logo depois do relógio (com o Pedir algo, entre os dois)
      return html`<div class="title-row">${h1}${on ? this._fullClock() : nothing}${on ? this._pnSearchField() : nothing}${askFor}${memo}${yt}${spotify}${radio}${visit}${chat}</div>`;
    }
    if (!on) return h1; // Fora da Tela cheia, o botão vai com as ações do alto (_fullTopBtn)
    const label = "Sair da tela cheia";
    // In the Tela cheia, the clock, big (for the TV); The Anotações of the MemorIA before the Sair 1.149.0: o Procurar da tela inteira logo depois
    // do relógio, como dentro do CorrerIA
    return html`<div class="title-row">${h1}${on ? this._fullClock() : nothing}${on ? this._pnSearchField() : nothing}${on ? this._renderMemoBtn() : nothing}<button class="full-btn" @click=${() => this._setFull(!on)} aria-label=${label} title=${label}>${icon(on ? "minimize" : "maximize")}${on ? html`<span class="top-lbl">${label}</span>` : nothing}</button></div>`;
  }

  /**
   * A line at the top of the panel;
   * what is written goes to the Conversa of the CorrerIA without opening it, and the answer shows under the line, with Sim
   * and Não when the AI waits for the yes, Abrir na Conversa and the X.
   */
  _renderRequest() {
    const p = this._request;
    const busy = !!(p && p.enviando);
    const send = (text) => {
      text = String(text || "").trim().slice(0, 300);
      if (!text || busy) return;
      this._tellParent("pedir", { texto: text });
      this._setRequest({ enviando: true, texto: text });
    };
    const resp = p && (p.enviando || p.resposta || p.erro)
      ? html`<div class="wall-answer ${p.erro ? "error" : ""}" role="status" aria-live="polite">
          <p class="wall-answer-t">${p.enviando ? "Pensando…" : p.erro || p.resposta}</p>
          ${p.enviando
            ? nothing
            : html`<div class="wall-answer-bts">
                ${p.confirmar
                  ? html`<button type="button" class="btn outline sm" @click=${() => send("Não")}>${icon("x")}Não</button><button type="button" class="btn primary sm" @click=${() => send("Sim")}>${icon("check")}Sim</button>`
                  : nothing}
                <button type="button" class="btn outline sm" @click=${() => { this._setRequest(null); this._tellParent("conversa"); }}>${icon("message-circle")}Abrir na Conversa</button>
                <button type="button" class="icon-btn" aria-label="Fechar a resposta" title="Fechar" @click=${() => this._setRequest(null)}>${icon("x")}</button>
              </div>`}
        </div>`
      : nothing;
    return html`<form class="wall-ask ${busy ? "busy" : ""}" role="search" @submit=${(e) => {
      e.preventDefault();
      const i = e.currentTarget.querySelector("input");
      send(i.value);
      i.value = "";
    }}>
      ${icon("sparkles")}<input type="text" enterkeyhint="send" maxlength="300" autocomplete="off" placeholder="Pedir algo…" aria-label="Pedir algo à IA, sem abrir a Conversa" ?disabled=${busy} />
      <button type="submit" class="wall-ask-bt" aria-label="Enviar" title="Enviar" ?disabled=${busy}>${icon(busy ? "loader-circle" : "send")}</button>
      ${resp}
    </form>`;
  }

  /** The answer stays until it is closed, waits for the yes, or (an answer only) for 40 seconds. */
  _setRequest(p) {
    this._request = p;
    clearTimeout(this._pedidoFim);
    if (p && !p.enviando && !p.confirmar) this._pedidoFim = setTimeout(() => (this._request = null), 40000);
  }

  /**
   * Tela cheia: only the cards of Agora (the top row, the search, Ordem dos cartões and the bar at the bottom go away;
   * Sair da tela cheia at the top right, Esc and the Voltar of the phone leave it) and, when the browser lets, the
   * whole screen (without the bar of the Home Assistant). popped: the Voltar of the phone already took its entry.
   */
  _setFull(on, popped = false) {
    if (!!this._full === on) return;
    this._haptic("light");
    this._full = on;
    if (on) {
      try {
        history.pushState({ ...(history.state || {}), rvFull: true }, "");
      } catch {
        /* ignore */
      }
    } else if (!popped && history.state && history.state.rvFull) history.back();
    let el = document.documentElement;
    try {
      // inside the Home Assistant, the frame of the app (the same origin): the whole screen is the app
      if (window.frameElement) el = window.frameElement;
    } catch {
      // another origin around: only this page
    }
    const doc = el.ownerDocument;
    if (this._fsDoc !== doc) {
      if (this._fsDoc) this._fsDoc.removeEventListener("fullscreenchange", this._onFsChange);
      this._fsDoc = doc;
      doc.addEventListener("fullscreenchange", this._onFsChange);
    }
    try {
      if (on && !doc.fullscreenElement && el.requestFullscreen) el.requestFullscreen().catch(() => {});
      if (!on && doc.fullscreenElement && doc.exitFullscreen) doc.exitFullscreen().catch(() => {});
    } catch {
      // the browser doesn't let: only the app without its top and its bar
    }
  }

  /**
   * A small analog clock: the event's span as an arc on the dial and the
   * hands at its start time (or at "now" while it is happening).
   */
  _clock(e, now, live = false) {
    const C = 40;
    const R = 34;
    const angle = (d) => (((d.getHours() % 12) * 60 + d.getMinutes()) / 720) * 2 * Math.PI;
    const pt = (a, r) => [C + r * Math.sin(a), C - r * Math.cos(a)];
    const arc = (a0, a1, r) => {
      let sweep = a1 - a0;
      while (sweep <= 0) sweep += 2 * Math.PI;
      sweep = Math.max(sweep, 0.42); // a 15-minute event still shows on the dial
      if (sweep >= 2 * Math.PI - 0.01) return `M ${C} ${C - r} A ${r} ${r} 0 1 1 ${C - 0.01} ${C - r}`;
      const [x0, y0] = pt(a0, r);
      const [x1, y1] = pt(a0 + sweep, r);
      return `M ${x0.toFixed(2)} ${y0.toFixed(2)} A ${r} ${r} 0 ${sweep > Math.PI ? 1 : 0} 1 ${x1.toFixed(2)} ${y1.toFixed(2)}`;
    };
    const ticks = Array.from({ length: 12 }, (_, i) => {
      const a = (i / 12) * 2 * Math.PI;
      const [x0, y0] = pt(a, i % 3 ? 27 : 24);
      const [x1, y1] = pt(a, 29);
      return svgLine(x0, y0, x1, y1, i % 3 ? "tick" : "tick major");
    });
    let span = "";
    let done = "";
    let at = now;
    if (e) {
      const long = e.end - e.start >= 12 * 3600000;
      span = long ? arc(0, 2 * Math.PI, R) : arc(angle(e.start), angle(e.end), R);
      if (live && !long) done = arc(angle(e.start), angle(now), R);
      at = live ? now : e.start;
    }
    const hourA = angle(at);
    const minA = (at.getMinutes() / 60) * 2 * Math.PI;
    const [hx, hy] = pt(hourA, 15);
    const [mx, my] = pt(minA, 23);
    return html`<svg viewBox="0 0 80 80" aria-hidden="true">
      <circle class="dial" cx="40" cy="40" r="30"></circle>
      ${ticks}
      ${span ? svgPath(span, live ? "span faint" : "span") : nothing}
      ${done ? svgPath(done, "span") : nothing}
      ${svgLine(C, C, hx, hy, "hand hour")}
      ${svgLine(C, C, mx, my, "hand min")}
      <circle class="pin" cx="40" cy="40" r="3"></circle>
    </svg>`;
  }
};
