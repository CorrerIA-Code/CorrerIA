// A Tela cheia em blocos: o quadro, os divisores que se arrastam, o tempo, a foto e os cartões dos outros apps. Mixed into <cronologia-app>.
import { html, nothing, repeat } from "../../../vendor/lit-all.min.js";
import { PALETTE } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { CHAT_SLOT, pnBoardId, pnStore } from "./panel-rules.js";
import { PART_IC, CARD_IC, VIS_ALERT, VIS_OK, visSegs, VIS_COLORS, visColor, visInitials, visLarge, WEATHER_IC, BLOCKS9 } from "./panel-cards.js";

export const PanelBlocks = (Base) =>
  class extends Base {
    /**
     * The panel in the nine blocks of the CorrerIA 1.76.0: each column with what goes on top, in the middle and at the bottom (the divider above the
     * one at the bottom, as before). The Conversa open takes the place of the one on top of the right column; the right column without anything (and
     * without the Conversa) goes away, as the sheet did.
     */
    _renderPanel9({ head, p, now, memo, top, chat, tam: size, alto: topEdge, tem: has }) {
      const B = this._blocos;
      // The Acontecendo agora in a block in view: the A seguir is only the A seguir (a CorrerIA of before, or the Acontecendo agora off there: the
      // two together, as they were)
      const aside = BLOCKS9.some((k) => B[k] && B[k].fixo === "agora");
      const slot = (k) => this._pnSlot(k, B[k], p, now, memo, aside);
      const col = (c) => ["cima", "meio", "baixo"].map((r) => slot(`${c}_${r}`));
      const E = col("esq");
      const M = col("meio");
      const D = col("dir");
      // The sheet opened by the Anotações goes to the same place (opening one closes the other); With one of the two fixed, both stay, the Conversa
      // on top and the sheet under it
      const sheet = this._embedChat && this._memoForce && memo !== nothing ? html`<div class="full-memo">${memo}</div>` : nothing;
      if (chat) D[0] = sheet !== nothing ? html`${CHAT_SLOT}${sheet}` : CHAT_SLOT;
      else if (sheet !== nothing) D[0] = sheet;
      const hasD = chat || D.some(has);
      const mode = hasD ? "three" : "two";
      const cols = Array.isArray(size[mode]) && size[mode].length === (hasD ? 3 : 2) ? size[mode] : null;
      const column = (name, cls, [upward, middle, low], before = nothing) =>
        html`<div class="wall-col nine-cols ${cls} ${size[name] > 0 ? "upper" : ""}" data-col=${name} style=${topEdge(name)}>${before}${upward}${middle}${has(low) && (has(upward) || has(middle)) ? this._pnSplitH(name) : nothing}${low}</div>`;
      return html`<section class="page now-page full-page wall-panel">
        ${head}
        <div class="full-cols wall-cols ${mode}" style=${cols ? cols.map((v, i) => `--wall-c${i + 1}:${v}fr`).join(";") : ""}>
          ${column("esquerda", "wall-time", E, top)}
          ${this._pnSplitV(0, mode)}
          ${column("meio", "wall-day", M)}
          ${hasD ? html`${this._pnSplitV(1, mode)}${column("direita", "pn-dir", D)}` : nothing}
        </div>
      </section>`;
    }

    /**
     * What one of the nine blocks shows now: a fixed one of this app, the Placar or a list of the CorrerIA. Agora, the Acontecendo agora alone
     * (nothing going on: nothing, like the sheet); aparte, it is in a block in view.
     */
    _pnSlot(k, q, p, now, memo, aside = false) {
      if (!q) return nothing;
      if (q.fixo === "agora") return this._pnNow(p, now);
      if (q.fixo === "aseguir") return aside ? this._pnHero(p, now) : html`${this._pnNow(p, now)}${this._pnHero(p, now)}`;
      if (q.fixo === "depois") return this._pnLater(p, now);
      if (q.fixo === "tarefasdia") return this._pnTasks(p, now);
      // The sheet opened by the Anotações is in the place of the Conversa, not twice
      if (q.fixo === "folha") return memo === nothing || (this._embedChat && this._memoForce) ? nothing : html`<div class="full-memo">${memo}</div>`;
      if (q.placar) return this._renderScoreboardNow(this._pnNav(k, q), !!q.compacto);
      return this._pnList(q, k);
    }

    /** The divider between two columns (i: the one on its left); drags sideways, and the width stays. */
    _pnSplitV(i, mode) {
      const stashes = (ws) => pnStore(mode, ws.map((w) => Math.round(w)));
      const widths = (cx) => [...cx.children].filter((el) => !el.classList.contains("wall-split")).map((el) => el.getBoundingClientRect().width);
      const applies = (cx, ws) => ws.forEach((w, k) => cx.style.setProperty(`--wall-c${k + 1}`, `${w}fr`));
      const change = (cx, ws, dx) => {
        const MIN = 220;
        const a = Math.max(MIN, Math.min(ws[i] + ws[i + 1] - MIN, ws[i] + dx));
        const out = ws.slice();
        out[i + 1] = ws[i] + ws[i + 1] - a;
        out[i] = a;
        applies(cx, out);
        this._tellChatSlot && this._tellChatSlot();
        return out;
      };
      return html`<div class="wall-split wall-split-v" role="separator" aria-orientation="vertical" aria-label="Mudar a largura das colunas" title="Arraste para mudar a largura. Dois cliques voltam ao tamanho de sempre." tabindex="0"
        @pointerdown=${(e) => {
          if (e.button !== 0) return;
          e.preventDefault();
          const bar = e.currentTarget;
          const cx = bar.parentElement;
          const ws = widths(cx);
          let end = ws;
          bar.setPointerCapture(e.pointerId);
          bar.classList.add("on");
          const move = (ev) => (end = change(cx, ws, ev.clientX - e.clientX));
          const up = () => {
            bar.removeEventListener("pointermove", move);
            bar.classList.remove("on");
            stashes(end);
            this.requestUpdate();
          };
          bar.addEventListener("pointermove", move);
          bar.addEventListener("pointerup", up, { once: true });
          bar.addEventListener("pointercancel", up, { once: true });
        }}
        @keydown=${(e) => {
          if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
          e.preventDefault();
          const cx = e.currentTarget.parentElement;
          stashes(change(cx, widths(cx), e.key === "ArrowLeft" ? -24 : 24));
          this.requestUpdate();
        }}
        @dblclick=${() => {
          pnStore(mode, null);
          const cx = this.renderRoot.querySelector(".wall-cols");
          if (cx) [1, 2, 3].forEach((k) => cx.style.removeProperty(`--wall-c${k}`));
          this.requestUpdate();
        }}><span aria-hidden="true"></span></div>`;
    }

    /** The divider over the block at the bottom of a column (col: esquerda, meio); drags up and down. */
    _pnSplitH(col) {
      const limits = (bar) => {
        const block = bar.nextElementSibling;
        const before = bar.previousElementSibling;
        const h = block ? block.getBoundingClientRect().height : 0;
        const top = bar.getBoundingClientRect().top;
        // the list above keeps at least 120 px
        const floor = before ? before.getBoundingClientRect().top + Math.min(120, before.getBoundingClientRect().height) + 16 : bar.parentElement.getBoundingClientRect().top;
        return { h, max: Math.max(100, h + (top - floor)) };
      };
      const change = (bar, h, max, dy) => {
        const n = Math.round(Math.max(100, Math.min(max, h - dy)));
        const c = bar.parentElement;
        c.classList.add("upper");
        c.style.setProperty("--wall-upper", `${n}px`);
        this._scoreboardFits(); // As listas de cima acompanham a divisória
        return n;
      };
      return html`<div class="wall-split wall-split-h" role="separator" aria-orientation="horizontal" aria-label="Mudar a altura" title="Arraste para mudar a altura. Dois cliques voltam ao tamanho de sempre." tabindex="0"
        @pointerdown=${(e) => {
          if (e.button !== 0) return;
          e.preventDefault();
          const bar = e.currentTarget;
          const { h, max } = limits(bar);
          let end = h;
          bar.setPointerCapture(e.pointerId);
          bar.classList.add("on");
          const move = (ev) => (end = change(bar, h, max, ev.clientY - e.clientY));
          const up = () => {
            bar.removeEventListener("pointermove", move);
            bar.classList.remove("on");
            pnStore(col, end);
            this.requestUpdate();
          };
          bar.addEventListener("pointermove", move);
          bar.addEventListener("pointerup", up, { once: true });
          bar.addEventListener("pointercancel", up, { once: true });
        }}
        @keydown=${(e) => {
          if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
          e.preventDefault();
          const bar = e.currentTarget;
          const { h, max } = limits(bar);
          pnStore(col, change(bar, h, max, e.key === "ArrowUp" ? -24 : 24));
          this.requestUpdate();
        }}
        @dblclick=${(e) => {
          pnStore(col, null);
          const c = e.currentTarget.parentElement;
          c.classList.remove("upper");
          c.style.removeProperty("--wall-upper");
          this.requestUpdate();
        }}><span aria-hidden="true"></span></div>`;
    }

    /**
     * The block at the bottom of the left column and the one of the middle (where the Placar was), each
     * with what the CorrerIA sends now. Outside the CorrerIA, or a CorrerIA of before (no blocos), or the Quadro off there:
     * the panel of always (only the Placar, in the middle).
     */
    _pnBlock(block, scoreboard) {
      const middle = block === "meio";
      // A Tela cheia daqui, o placar embaixo do Depois, à esquerda
      if (!this._embedChat) return middle ? nothing : scoreboard;
      if (this._blocos === undefined) return middle ? scoreboard : this._pnList(this._board, "esquerda");
      if (this._blocos === null) return middle ? scoreboard : nothing;
      const q = this._blocos[block];
      if (!q) return nothing;
      if (q.placar) return this._renderScoreboardNow(this._pnNav(block, q));
      return this._pnList(q, block);
    }

    /** The ‹ › of a block with more than one list: the CorrerIA goes to the one before or the next. */
    _pnNav(block, q) {
      if (!q || q.de < 2) return nothing;
      const go = (step) => (ev) => {
        ev.stopPropagation();
        try {
          window.parent.postMessage({ painel: "quadro", bloco: block, passo: step }, location.origin);
        } catch {
          /* nothing around */
        }
      };
      return html`<span class="wall-nav"><small>${q.n} de ${q.de}</small>
        <button class="wall-nav-bt" aria-label="Lista anterior" title="Lista anterior" @click=${go(-1)}>${icon("chevron-left")}</button>
        <button class="wall-nav-bt" aria-label="Próxima lista" title="Próxima lista" @click=${go(1)}>${icon("chevron-right")}</button></span>`;
    }

    /** A list of sensors: the total big, then one line per sensor; with the numbers, a bar each, like the Energy of the Home Assistant. */
    /** The Tempo of the CorrerIA as a forecast: now, big, and the days side by side. */
    _pnTime(q, block) {
      const t = q.tempo;
      const g = (n) => (n == null ? "" : `${n}°`);
      const today = t.dias[0] && t.dias[0].curto === "Hoje" ? t.dias[0] : null;
      return html`<div class="panel wall-board wall-weather" id=${pnBoardId(block)} role="group" aria-label=${q.titulo}>
        ${this._panelHead(WEATHER_IC[t.agora.cond] || "sun", "accent", q.titulo, "", { extra: this._pnNav(block, q) })}
        <div class="wall-tp-now">
          <span class="wall-tp-ic" aria-hidden="true">${icon(WEATHER_IC[t.agora.cond] || "cloud")}</span>
          <div class="wall-tp-num"><b>${t.agora.temp != null ? html`${t.agora.temp}<small>${t.un}</small>` : "–"}</b><span>${t.agora.texto}</span></div>
          ${today && (today.max != null || today.min != null)
            ? html`<div class="wall-tp-today"><span aria-label="Máxima">${icon("arrow-up")}${g(today.max)}</span><span class="mn" aria-label="Mínima">${icon("arrow-down")}${g(today.min)}</span>${today.chuva ? html`<span class="ch">${icon("droplet")}${today.chuva}%</span>` : nothing}</div>`
            : nothing}
        </div>
        ${t.ar ? html`<p class="wall-tp-air ${t.ar.bad ? "bad" : ""}">${icon("wind")}<span>Ar: <b>${t.ar.palavra} · ${t.ar.indice}</b>${t.ar.evitar ? html`<small>${t.ar.evitar}</small>` : nothing}</span></p>` : nothing}
        ${t.dias.length > 1
          ? html`<ul class="wall-tp-days" style="--n:${t.dias.length}">${t.dias.map(
              (d) => html`<li class=${d.chuva >= 50 ? "raining" : ""}><span class="d">${d.curto}</span><span class="i" title=${d.texto}>${icon(WEATHER_IC[d.cond] || "cloud")}</span><b>${g(d.max)}</b><span class="mn">${g(d.min)}</span><span class="ch">${d.chuva ? html`${icon("droplet")}${d.chuva}%` : nothing}</span></li>`,
            )}</ul>`
          : nothing}
      </div>`;
    }

    /**
     * A photo, whole, filling the block; what is left around it is the same photo, blurred. The one of before stays under the new one while it comes
     * in (each its own element, by the address: it does not load again).
     */
    _pnPhoto(q, block) {
      const F = (this._pnFotos = this._pnFotos || {});
      const f = (F[block] = F[block] || { agora: "", antes: "" });
      if (f.agora !== q.foto) {
        f.antes = f.agora;
        f.agora = q.foto;
      }
      return html`<div class="panel wall-board wall-photos" id=${pnBoardId(block)} role="group" aria-label=${q.titulo}>
        ${repeat(
          [f.antes, f.agora].filter(Boolean),
          (s) => s,
          (s) => html`<div class=${s === f.agora ? "wall-ft enter" : "wall-ft"} aria-hidden=${s === f.agora ? "false" : "true"}><img class="backdrop" src=${s} alt="" /><img src=${s} alt=${s === f.agora ? (q.legenda ? q.legenda.titulo : "Foto do álbum") : ""} /></div>`,
        )}
        ${q.legenda ? html`<div class="wall-ft-leg"><b>${q.legenda.titulo}</b>${q.legenda.texto ? html`<p>${q.legenda.texto}</p>` : nothing}${q.legenda.credito ? html`<small>Crédito: ${q.legenda.credito}</small>` : nothing}</div>` : nothing}
        ${this._pnNav(block, q)}
      </div>`;
    }

    _pnList(q, block) {
      if (!q || q.placar) return nothing;
      if (q.foto) return this._pnPhoto(q, block);
      if (q.tempo) return this._pnTime(q, block);
      const nums = q.linhas.filter((l) => typeof l.n === "number");
      const max = nums.length ? Math.max(...nums.map((l) => l.n)) : 0;
      // A linha com de (a bateria, a umidade: de 0 a 100) vai na escala dela
      const scale = (l) => (l.de > 0 ? l.de : max);
      const bars = nums.some((l) => scale(l) > 0);
      let k = 0;
      const colors = ["turquesa", "laranja", "indigo", "coral", "azul", "verde", "rosa", "ouro"].map((id) => PALETTE.find((c) => c.id === id).fill);
      // The parts (the temperature and the humidity of the Clima da casa) with their icons
      const value = (l) => (l.partes ? l.partes.map((p) => html`<span class="wall-board-tile-p">${icon(PART_IC[p.ic], "wall-board-tile-ic")}${p.texto}</span>`) : l.valor);
      const row = (l) => {
        if (l.destaque || typeof l.n !== "number" || !(scale(l) > 0)) return html`<div class=${l.destaque ? "big" : ""}><dt>${l.nome}</dt><dd>${value(l)}</dd></div>`;
        const color = colors[k++ % colors.length];
        return html`<div class="wall-board-tile-bar"><dt>${l.nome}</dt><span class="wall-board-tile-t" aria-hidden="true"><span style="width:${Math.max(2, Math.min(100, Math.round((l.n / scale(l)) * 100)))}%;background:${color}"></span></span><dd>${l.valor}</dd></div>`;
      };
      // In cards (estilo cartoes), each line a card; the lines of always, in 1 to 3 columns
      const cardList = q.estilo === "cartoes" || (q.estilo === "proprio" && q.vis === "cartoes");
      const cols = q.colunas || (cardList ? 2 : 1);
      const body = cardList
        ? this._pnCards(q, cols)
        : q.estilo === "proprio"
          ? this._pnOwn(q)
          : html`<dl class=${["wall-board-tile", bars && "bars", cols > 1 && "cols"].filter(Boolean).join(" ")} style=${cols > 1 ? `--c:${cols}` : ""}>${q.linhas.map(row)}</dl>`;
      return html`<div class=${`panel wall-board${q.estilo === "proprio" ? " pn-vis" : ""}`} id=${pnBoardId(block)} role="group" aria-label=${q.titulo}>
        ${this._panelHead((q.estilo === "cartoes" || q.estilo === "proprio") && q.ic ? CARD_IC[q.ic] : "activity", "accent", q.titulo, "", { extra: this._pnNav(block, q) })}
        ${body}
      </div>`;
    }

    /**
     * The cards of a quadro: the line in evidence on top (the summary), then one card per line: the icon (of the line or of the quadro), the name,
     * the big text (the temperature, the battery; without it, a short valor), the mode and the small text. The cold, the wind and the auto spin
     * slowly, the dry, the heat and the playing pulse (still with the reduced motion of the device).
     */
    _pnCards(q, cols) {
      const summary = q.linhas.filter((l) => l.destaque);
      const one = (l) => {
        const c = l.cartao || {};
        const k = CARD_IC[c.ic] ? c.ic : q.ic || "sensor";
        const short = String(l.valor || "").length <= 10;
        const big = c.grande || (short ? l.valor : "");
        const small = c.pequeno || (short ? "" : l.valor);
        return html`<div class="wall-card ic-${k} ${l.tom || ""}">
          <span class="wall-card-ic" aria-hidden="true">${icon(CARD_IC[k] || "activity")}</span>
          <span class="wall-card-n">${l.nome}</span>
          ${big ? html`<b class="wall-card-g">${big}</b>` : nothing}
          ${c.titulo ? html`<span class="wall-card-t">${c.titulo}</span>` : nothing}
          ${small ? html`<span class="wall-card-p">${small}</span>` : nothing}
        </div>`;
      };
      return html`${summary.map((l) => html`<p class="wall-card-summary"><span>${l.nome}</span><b>${l.valor}</b></p>`)}
        <div class="wall-cards" style=${`--c:${cols}`}>${q.linhas.filter((l) => !l.destaque).map(one)}</div>`;
    }

    /**
     * The own design of a ready quadro of the CorrerIA (vis), the same of its Gráficos. The line in evidence is the summary, on top (in numeros, the
     * first box, the whole width).
     */
    _pnOwn(q) {
      const vis = q.vis;
      const ls = q.linhas.filter((l) => !l.destaque);
      const icOf = (l) => CARD_IC[(l.cartao && CARD_IC[l.cartao.ic] && l.cartao.ic) || q.ic] || "activity";
      const summary = q.linhas.filter((l) => l.destaque).map((l) => html`<p class="wall-vh"><span>${l.nome}</span><b>${l.valor}</b></p>`);
      const rest = (sg) => (sg.length > 1 ? html`<small>${sg.slice(1).join(" · ")}</small>` : nothing);
      if (vis === "numeros") {
        // the letter by the longest number: it fits in the box (--k in cqi), all of the same size
        const k = Math.min(40, Math.floor(190 / Math.max(4, ...ls.map((l) => visLarge(l).length))));
        const one = (l) => {
          const c = l.cartao || {};
          const ps = l.partes || [];
          const small = c.pequeno || (ps.length ? ps.slice(1).map((x) => x.texto) : visSegs(l.valor).slice(1)).join(" · ");
          const g = visLarge(l);
          return html`<div class=${["wall-vn", l.destaque && "wall-vn-hero", l.tom].filter(Boolean).join(" ")} style=${l.destaque ? `--k:${Math.min(40, Math.floor(190 / Math.max(4, g.length)))}` : ""}>
            <span class="wall-vn-t">${icon(icOf(l))}<span>${l.nome}</span></span><b class="wall-vn-g">${g}</b>${small ? html`<small>${small}</small>` : nothing}
          </div>`;
        };
        return html`<div class="wall-vnum" style=${`--k:${k}`}>${q.linhas.map(one)}</div>`;
      }
      /* De, a escala da linha (a bateria, a umidade: de 0 a 100); ref, a marca de outro dia (o de
         ontem dos medidores), que entra na escala: um medidor só não enche mais a barra toda */
      if (vis === "barras") {
        const ns = ls.filter((l) => typeof l.n === "number").map((l) => Math.max(l.n, typeof l.ref === "number" ? l.ref : 0));
        const max = ns.length ? Math.max(...ns) : 0;
        const pc = (v, t) => Math.min(100, Math.round((v / t) * 100));
        return html`${summary}<ul class="wall-vbar">${ls.map((l, i) => {
          const sg = visSegs(l.valor);
          const t = l.de > 0 ? l.de : max;
          const color = l.tom === "atrasado" ? "var(--rv-late)" : PALETTE.find((c) => c.id === VIS_COLORS[i % VIS_COLORS.length]).fill;
          return html`<li class=${l.tom || ""}><span class="wall-vb-l"><span>${l.nome}</span><b>${sg[0] || ""}</b></span>${rest(sg)}
            ${typeof l.n === "number" && t > 0
              ? html`<span class="wall-vb-t" aria-hidden="true"><i style=${`background:${color};width:${Math.max(2, pc(l.n, t))}%`}></i>${typeof l.ref === "number" ? html`<u style=${`left:${pc(l.ref, t)}%`}></u>` : nothing}</span>`
              : nothing}</li>`;
        })}</ul>`;
      }
      if (vis === "estado") {
        const hero = q.linhas.filter((l) => l.destaque).map((l) => {
          const alert = VIS_ALERT.test(l.valor) && !/tudo|nenhum|em dia/i.test(l.valor);
          return html`<p class=${["wall-vh", !ls.length && "only", alert && "warning"].filter(Boolean).join(" ")}><span>${ls.length ? nothing : icon(alert ? "triangle-alert" : "check")}${l.nome}</span><b>${l.valor}</b></p>`;
        });
        return html`${hero}${ls.length
          ? html`<ul class="wall-vest">${ls.map((l) => {
              // O tom que chega decide (o Tocando agora manda o dele: o nome da música não é
              // alerta); sem ele, as palavras: o alerta em vermelho, o seguro em verde, o resto na cor do app
              const hue = l.tom || (VIS_ALERT.test(`${l.nome} ${l.valor}`) ? "atrasado" : VIS_OK.test(l.valor) ? "hoje" : "");
              return html`<li class=${hue === "atrasado" ? "warning" : hue === "hoje" ? "ok" : ""}><i class="wall-vdot" aria-hidden="true"></i><span><b>${l.nome}</b>${l.valor ? html`<small>${l.valor}</small>` : nothing}</span></li>`;
            })}</ul>`
          : nothing}`;
      }
      if (vis === "agenda") {
        return html`${summary}<ol class="wall-slot">${ls.map((l) => {
          const sg = visSegs(l.valor);
          return html`<li class=${l.tom || ""}><span class="wall-va-h">${String(sg[0] || "").replace(/^às\s+/i, "")}</span><i class="wall-va-p" aria-hidden="true"></i><span class="wall-va-t"><b>${l.nome}</b>${rest(sg)}</span></li>`;
        })}</ol>`;
      }
      if (vis === "lista") {
        return html`${summary}<ul class="wall-vlst">${ls.map((l) => {
          const sg = visSegs(l.valor);
          const right = sg[0] && sg[0].length <= 14 && /R\$|\d/.test(sg[0]) && !/^(há|em|até|às)\b/i.test(sg[0]);
          const sub = right ? sg.slice(1) : sg;
          return html`<li class=${l.tom || ""}><span class="wall-vl-ic" aria-hidden="true">${icon(icOf(l))}</span><span class="wall-vl-t"><b>${l.nome}</b>${sub.length ? html`<small>${sub.join(" · ")}</small>` : nothing}</span>${right ? html`<b class="wall-vl-v">${sg[0]}</b>` : nothing}</li>`;
        })}</ul>`;
      }
      if (vis === "voo") {
        const vs = q.linhas.filter((l) => l.voo);
        if (!vs.length) return html`<p class="wall-vh only"><span>${icon("plane")}${(q.linhas[0] && (q.linhas[0].valor || q.linhas[0].nome)) || "Nenhum voo acompanhado"}</span></p>`;
        const one = vs[0];
        const v = one.voo;
        const nxt = vs.slice(1);
        const cls = one.tom === "atrasado" ? "warning" : one.tom === "hoje" ? "hoje" : "";
        const hasRoute = !!(v.origem || v.destino);
        const meta = [
          v.data ? ["Data", v.data, false] : null,
          v.hora ? ["Partida", v.hora, false] : null,
          v.terminal ? ["Terminal", v.terminal, false] : null,
          v.portao ? ["Portão", v.portao, true] : null,
        ].filter(Boolean);
        return html`<div class=${`wall-flight ${cls}`}>
          <div class="wall-flight-pass">
            <div class="wall-flight-top">
              <span class="wall-flight-code">${icon("plane")}<b>${v.codigo}</b>${v.nota ? html`<em class="wall-flight-note">${v.nota}</em>` : nothing}</span>
              <span class="wall-flight-st">${v.situacao || "Programado"}</span>
            </div>
            <div class="wall-flight-time"><small>Embarque</small><b>${v.falta}</b></div>
            ${hasRoute
              ? html`<div class="wall-flight-route">
                  <div class="wall-flight-pt"><b>${v.origem || "—"}</b>${v.origem_nome ? html`<span>${v.origem_nome}</span>` : nothing}${v.hora ? html`<small>${v.hora}</small>` : nothing}</div>
                  <div class="wall-flight-track" aria-hidden="true"><i></i>${icon("plane", "wall-flight-av")}<i></i></div>
                  <div class="wall-flight-pt at-right"><b>${v.destino || "—"}</b>${v.destino_nome ? html`<span>${v.destino_nome}</span>` : nothing}${v.chegada ? html`<small>${v.chegada}</small>` : nothing}</div>
                </div>`
              : html`<div class="wall-flight-waiting">${icon("clock")}<span>${v.data ? `Voo em ${v.data} · dados ao vivo 24h antes pela AirLabs` : "Aguardando dados da AirLabs"}</span></div>`}
            ${meta.length
              ? html`<div class="wall-flight-perforation" aria-hidden="true"></div><div class="wall-flight-meta">${meta.map(([k, val, dest]) => html`<div class=${dest ? "dest" : ""}><span>${k}</span><b>${val}</b></div>`)}</div>`
              : nothing}
          </div>
          ${nxt.length
            ? html`<ul class="wall-flight-next">${nxt.map((l) => {
                const x = l.voo;
                const rt = x.origem && x.destino ? `${x.origem} → ${x.destino}` : x.destino || x.origem || x.data;
                return html`<li class=${l.tom || ""}>${icon("plane")}<span class="wall-vp-t"><b>${x.codigo}${x.nota ? ` · ${x.nota}` : ""}</b>${rt ? html`<small>${rt}${x.destino_nome ? ` (${x.destino_nome})` : ""}</small>` : nothing}</span><b class="wall-vp-f">${x.falta}</b></li>`;
              })}</ul>`
            : nothing}
        </div>`;
      }
      // capas
      return html`${summary}<div class="wall-covers">${ls.map(
        (l) => html`<div class=${`wall-cover ${l.tom || ""}`} style=${`--c:${visColor(l.nome)}`}><span class="wall-vc-art" aria-hidden="true">${icon(icOf(l))}<b>${visInitials(l.nome)}</b></span><b class="wall-vc-n">${l.nome}</b>${l.valor ? html`<small>${l.valor}</small>` : nothing}</div>`,
      )}</div>`;
    }
  };
