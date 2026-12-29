// A Tela cheia em blocos: o quadro, os divisores que se arrastam, o tempo, a foto e os cartões dos outros apps. Mixed into <cronologia-app>.
import { html, nothing, repeat } from "../../../vendor/lit-all.min.js";
import { PALETTE } from "../../helpers/util.js";
import { icon, CHAT_SLOT, pnQuadroId, pnGuardar } from "./panel-rules.js";
import { PARTE_IC, CARTAO_IC, VIS_ALERTA, VIS_OK, visSegs, VIS_CORES, visCor, visIniciais, visGrande, TEMPO_IC, BLOCOS9 } from "./panel-cards.js";

export const PanelBlocks = (Base) =>
  class extends Base {
    /**
     * The panel in the nine blocks of the CorrerIA 1.76.0: each column with what goes on top, in the middle and at the bottom (the divider above the
     * one at the bottom, as before). The Conversa open takes the place of the one on top of the right column; the right column without anything (and
     * without the Conversa) goes away, as the sheet did.
     */
    _renderPainel9({ head, p, now, memo, top, chat, tam, alto, tem }) {
      const B = this._blocos;
      // The Acontecendo agora in a block in view: the A seguir is only the A seguir (a CorrerIA of before, or the Acontecendo agora off there: the
      // two together, as they were)
      const aparte = BLOCOS9.some((k) => B[k] && B[k].fixo === "agora");
      const slot = (k) => this._pnSlot(k, B[k], p, now, memo, aparte);
      const col = (c) => ["cima", "meio", "baixo"].map((r) => slot(`${c}_${r}`));
      const E = col("esq");
      const M = col("meio");
      const D = col("dir");
      // The sheet opened by the Anotações goes to the same place (opening one closes the other); With one of the two fixed, both stay, the Conversa
      // on top and the sheet under it
      const folha = this._embedChat && this._memoForce && memo !== nothing ? html`<div class="full-memo">${memo}</div>` : nothing;
      if (chat) D[0] = folha !== nothing ? html`${CHAT_SLOT}${folha}` : CHAT_SLOT;
      else if (folha !== nothing) D[0] = folha;
      const hasD = chat || D.some(tem);
      const modo = hasD ? "three" : "two";
      const cols = Array.isArray(tam[modo]) && tam[modo].length === (hasD ? 3 : 2) ? tam[modo] : null;
      const coluna = (nome, cls, [cima, meio, baixo], antes = nothing) =>
        html`<div class="pn-col nove ${cls} ${tam[nome] > 0 ? "alto" : ""}" data-col=${nome} style=${alto(nome)}>${antes}${cima}${meio}${tem(baixo) && (tem(cima) || tem(meio)) ? this._pnSplitH(nome) : nothing}${baixo}</div>`;
      return html`<section class="page now-page full-page painel">
        ${head}
        <div class="full-cols pn-cols ${modo}" style=${cols ? cols.map((v, i) => `--pn-c${i + 1}:${v}fr`).join(";") : ""}>
          ${coluna("esquerda", "pn-time", E, top)}
          ${this._pnSplitV(0, modo)}
          ${coluna("meio", "pn-day", M)}
          ${hasD ? html`${this._pnSplitV(1, modo)}${coluna("direita", "pn-dir", D)}` : nothing}
        </div>
      </section>`;
    }

    /**
     * What one of the nine blocks shows now: a fixed one of this app, the Placar or a list of the CorrerIA. Agora, the Acontecendo agora alone
     * (nothing going on: nothing, like the sheet); aparte, it is in a block in view.
     */
    _pnSlot(k, q, p, now, memo, aparte = false) {
      if (!q) return nothing;
      if (q.fixo === "agora") return this._pnNow(p, now);
      if (q.fixo === "aseguir") return aparte ? this._pnHero(p, now) : html`${this._pnNow(p, now)}${this._pnHero(p, now)}`;
      if (q.fixo === "depois") return this._pnLater(p, now);
      if (q.fixo === "tarefasdia") return this._pnTasks(p, now);
      // The sheet opened by the Anotações is in the place of the Conversa, not twice
      if (q.fixo === "folha") return memo === nothing || (this._embedChat && this._memoForce) ? nothing : html`<div class="full-memo">${memo}</div>`;
      if (q.placar) return this._renderPlacarNow(this._pnNav(k, q), !!q.compacto);
      return this._pnLista(q, k);
    }

    /** The divider between two columns (i: the one on its left); drags sideways, and the width stays. */
    _pnSplitV(i, modo) {
      const guarda = (ws) => pnGuardar(modo, ws.map((w) => Math.round(w)));
      const larguras = (cx) => [...cx.children].filter((el) => !el.classList.contains("pn-split")).map((el) => el.getBoundingClientRect().width);
      const aplica = (cx, ws) => ws.forEach((w, k) => cx.style.setProperty(`--pn-c${k + 1}`, `${w}fr`));
      const muda = (cx, ws, dx) => {
        const MIN = 220;
        const a = Math.max(MIN, Math.min(ws[i] + ws[i + 1] - MIN, ws[i] + dx));
        const out = ws.slice();
        out[i + 1] = ws[i] + ws[i + 1] - a;
        out[i] = a;
        aplica(cx, out);
        this._tellChatSlot && this._tellChatSlot();
        return out;
      };
      return html`<div class="pn-split pn-split-v" role="separator" aria-orientation="vertical" aria-label="Mudar a largura das colunas" title="Arraste para mudar a largura. Dois cliques voltam ao tamanho de sempre." tabindex="0"
        @pointerdown=${(e) => {
          if (e.button !== 0) return;
          e.preventDefault();
          const bar = e.currentTarget;
          const cx = bar.parentElement;
          const ws = larguras(cx);
          let fim = ws;
          bar.setPointerCapture(e.pointerId);
          bar.classList.add("on");
          const move = (ev) => (fim = muda(cx, ws, ev.clientX - e.clientX));
          const up = () => {
            bar.removeEventListener("pointermove", move);
            bar.classList.remove("on");
            guarda(fim);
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
          guarda(muda(cx, larguras(cx), e.key === "ArrowLeft" ? -24 : 24));
          this.requestUpdate();
        }}
        @dblclick=${() => {
          pnGuardar(modo, null);
          const cx = this.renderRoot.querySelector(".pn-cols");
          if (cx) [1, 2, 3].forEach((k) => cx.style.removeProperty(`--pn-c${k}`));
          this.requestUpdate();
        }}><span aria-hidden="true"></span></div>`;
    }

    /** The divider over the block at the bottom of a column (col: esquerda, meio); drags up and down. */
    _pnSplitH(col) {
      const limites = (bar) => {
        const bloco = bar.nextElementSibling;
        const antes = bar.previousElementSibling;
        const h = bloco ? bloco.getBoundingClientRect().height : 0;
        const topo = bar.getBoundingClientRect().top;
        // the list above keeps at least 120 px
        const piso = antes ? antes.getBoundingClientRect().top + Math.min(120, antes.getBoundingClientRect().height) + 16 : bar.parentElement.getBoundingClientRect().top;
        return { h, max: Math.max(100, h + (topo - piso)) };
      };
      const muda = (bar, h, max, dy) => {
        const n = Math.round(Math.max(100, Math.min(max, h - dy)));
        const c = bar.parentElement;
        c.classList.add("alto");
        c.style.setProperty("--pn-alto", `${n}px`);
        this._placarCabe(); // As listas de cima acompanham a divisória
        return n;
      };
      return html`<div class="pn-split pn-split-h" role="separator" aria-orientation="horizontal" aria-label="Mudar a altura" title="Arraste para mudar a altura. Dois cliques voltam ao tamanho de sempre." tabindex="0"
        @pointerdown=${(e) => {
          if (e.button !== 0) return;
          e.preventDefault();
          const bar = e.currentTarget;
          const { h, max } = limites(bar);
          let fim = h;
          bar.setPointerCapture(e.pointerId);
          bar.classList.add("on");
          const move = (ev) => (fim = muda(bar, h, max, ev.clientY - e.clientY));
          const up = () => {
            bar.removeEventListener("pointermove", move);
            bar.classList.remove("on");
            pnGuardar(col, fim);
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
          const { h, max } = limites(bar);
          pnGuardar(col, muda(bar, h, max, e.key === "ArrowUp" ? -24 : 24));
          this.requestUpdate();
        }}
        @dblclick=${(e) => {
          pnGuardar(col, null);
          const c = e.currentTarget.parentElement;
          c.classList.remove("alto");
          c.style.removeProperty("--pn-alto");
          this.requestUpdate();
        }}><span aria-hidden="true"></span></div>`;
    }

    /**
     * The Quadro de sensores of the CorrerIA (inside it, ?painel=1&conversa=1): a card at the bottom of the left column with the list of now (the
     * CorrerIA sends it, and changes it from time to time). Nothing sent, no card.
     */
    _pnQuadro() {
      return this._pnBloco("esquerda", nothing);
    }

    /**
     * The block at the bottom of the left column and the one of the middle (where the Placar was), each
     * with what the CorrerIA sends now. Outside the CorrerIA, or a CorrerIA of before (no blocos), or the Quadro off there:
     * the panel of always (only the Placar, in the middle).
     */
    _pnBloco(bloco, placar) {
      const meio = bloco === "meio";
      // A Tela cheia daqui, o placar embaixo do Depois, à esquerda
      if (!this._embedChat) return meio ? nothing : placar;
      if (this._blocos === undefined) return meio ? placar : this._pnLista(this._quadro, "esquerda");
      if (this._blocos === null) return meio ? placar : nothing;
      const q = this._blocos[bloco];
      if (!q) return nothing;
      if (q.placar) return this._renderPlacarNow(this._pnNav(bloco, q));
      return this._pnLista(q, bloco);
    }

    /** The ‹ › of a block with more than one list: the CorrerIA goes to the one before or the next. */
    _pnNav(bloco, q) {
      if (!q || q.de < 2) return nothing;
      const go = (passo) => (ev) => {
        ev.stopPropagation();
        try {
          window.parent.postMessage({ painel: "quadro", bloco, passo }, location.origin);
        } catch {
          /* nothing around */
        }
      };
      return html`<span class="pn-nav"><small>${q.n} de ${q.de}</small>
        <button class="pn-nav-bt" aria-label="Lista anterior" title="Lista anterior" @click=${go(-1)}>${icon("chevron-left")}</button>
        <button class="pn-nav-bt" aria-label="Próxima lista" title="Próxima lista" @click=${go(1)}>${icon("chevron-right")}</button></span>`;
    }

    /** A list of sensors: the total big, then one line per sensor; with the numbers, a bar each, like the Energy of the Home Assistant. */
    /** The Tempo of the CorrerIA as a forecast: now, big, and the days side by side. */
    _pnTempo(q, bloco) {
      const t = q.tempo;
      const g = (n) => (n == null ? "" : `${n}°`);
      const hoje = t.dias[0] && t.dias[0].curto === "Hoje" ? t.dias[0] : null;
      return html`<div class="panel pn-quadro pn-tempo" id=${pnQuadroId(bloco)} role="group" aria-label=${q.titulo}>
        ${this._panelHead(TEMPO_IC[t.agora.cond] || "sun", "accent", q.titulo, "", { extra: this._pnNav(bloco, q) })}
        <div class="pn-tp-agora">
          <span class="pn-tp-ic" aria-hidden="true">${icon(TEMPO_IC[t.agora.cond] || "cloud")}</span>
          <div class="pn-tp-num"><b>${t.agora.temp != null ? html`${t.agora.temp}<small>${t.un}</small>` : "–"}</b><span>${t.agora.texto}</span></div>
          ${hoje && (hoje.max != null || hoje.min != null)
            ? html`<div class="pn-tp-hoje"><span aria-label="Máxima">${icon("arrow-up")}${g(hoje.max)}</span><span class="mn" aria-label="Mínima">${icon("arrow-down")}${g(hoje.min)}</span>${hoje.chuva ? html`<span class="ch">${icon("droplet")}${hoje.chuva}%</span>` : nothing}</div>`
            : nothing}
        </div>
        ${t.ar ? html`<p class="pn-tp-air ${t.ar.bad ? "bad" : ""}">${icon("wind")}<span>Ar: <b>${t.ar.palavra} · ${t.ar.indice}</b>${t.ar.evitar ? html`<small>${t.ar.evitar}</small>` : nothing}</span></p>` : nothing}
        ${t.dias.length > 1
          ? html`<ul class="pn-tp-dias" style="--n:${t.dias.length}">${t.dias.map(
              (d) => html`<li class=${d.chuva >= 50 ? "chove" : ""}><span class="d">${d.curto}</span><span class="i" title=${d.texto}>${icon(TEMPO_IC[d.cond] || "cloud")}</span><b>${g(d.max)}</b><span class="mn">${g(d.min)}</span><span class="ch">${d.chuva ? html`${icon("droplet")}${d.chuva}%` : nothing}</span></li>`,
            )}</ul>`
          : nothing}
      </div>`;
    }

    /**
     * A photo, whole, filling the block; what is left around it is the same photo, blurred. The one of before stays under the new one while it comes
     * in (each its own element, by the address: it does not load again).
     */
    _pnFoto(q, bloco) {
      const F = (this._pnFotos = this._pnFotos || {});
      const f = (F[bloco] = F[bloco] || { agora: "", antes: "" });
      if (f.agora !== q.foto) {
        f.antes = f.agora;
        f.agora = q.foto;
      }
      return html`<div class="panel pn-quadro pn-fotos" id=${pnQuadroId(bloco)} role="group" aria-label=${q.titulo}>
        ${repeat(
          [f.antes, f.agora].filter(Boolean),
          (s) => s,
          (s) => html`<div class=${s === f.agora ? "pn-ft entra" : "pn-ft"} aria-hidden=${s === f.agora ? "false" : "true"}><img class="fundo" src=${s} alt="" /><img src=${s} alt=${s === f.agora ? (q.legenda ? q.legenda.titulo : "Foto do álbum") : ""} /></div>`,
        )}
        ${q.legenda ? html`<div class="pn-ft-leg"><b>${q.legenda.titulo}</b>${q.legenda.texto ? html`<p>${q.legenda.texto}</p>` : nothing}${q.legenda.credito ? html`<small>Crédito: ${q.legenda.credito}</small>` : nothing}</div>` : nothing}
        ${this._pnNav(bloco, q)}
      </div>`;
    }

    _pnLista(q, bloco) {
      if (!q || q.placar) return nothing;
      if (q.foto) return this._pnFoto(q, bloco);
      if (q.tempo) return this._pnTempo(q, bloco);
      const nums = q.linhas.filter((l) => typeof l.n === "number");
      const max = nums.length ? Math.max(...nums.map((l) => l.n)) : 0;
      // 1.197.0 (o CorrerIA 1.135.0): a linha com de (a bateria, a umidade: de 0 a 100) vai na escala dela
      const escala = (l) => (l.de > 0 ? l.de : max);
      const barras = nums.some((l) => escala(l) > 0);
      let k = 0;
      const cores = ["turquesa", "laranja", "indigo", "coral", "azul", "verde", "rosa", "ouro"].map((id) => PALETTE.find((c) => c.id === id).fill);
      // The parts (the temperature and the humidity of the Clima da casa) with their icons
      const valor = (l) => (l.partes ? l.partes.map((p) => html`<span class="pn-qd-p">${icon(PARTE_IC[p.ic], "pn-qd-ic")}${p.texto}</span>`) : l.valor);
      const linha = (l) => {
        if (l.destaque || typeof l.n !== "number" || !(escala(l) > 0)) return html`<div class=${l.destaque ? "big" : ""}><dt>${l.nome}</dt><dd>${valor(l)}</dd></div>`;
        const cor = cores[k++ % cores.length];
        return html`<div class="pn-qd-bar"><dt>${l.nome}</dt><span class="pn-qd-t" aria-hidden="true"><span style="width:${Math.max(2, Math.min(100, Math.round((l.n / escala(l)) * 100)))}%;background:${cor}"></span></span><dd>${l.valor}</dd></div>`;
      };
      // In cards (estilo cartoes), each line a card; the lines of always, in 1 to 3 columns
      const cartoes = q.estilo === "cartoes" || (q.estilo === "proprio" && q.vis === "cartoes");
      const cols = q.colunas || (cartoes ? 2 : 1);
      const corpo = cartoes
        ? this._pnCartoes(q, cols)
        : q.estilo === "proprio"
          ? this._pnProprio(q)
          : html`<dl class=${["pn-qd", barras && "barras", cols > 1 && "cols"].filter(Boolean).join(" ")} style=${cols > 1 ? `--c:${cols}` : ""}>${q.linhas.map(linha)}</dl>`;
      return html`<div class=${`panel pn-quadro${q.estilo === "proprio" ? " pn-vis" : ""}`} id=${pnQuadroId(bloco)} role="group" aria-label=${q.titulo}>
        ${this._panelHead((q.estilo === "cartoes" || q.estilo === "proprio") && q.ic ? CARTAO_IC[q.ic] : "activity", "accent", q.titulo, "", { extra: this._pnNav(bloco, q) })}
        ${corpo}
      </div>`;
    }

    /**
     * The cards of a quadro: the line in evidence on top (the summary), then one card per line: the icon (of the line or of the quadro), the name,
     * the big text (the temperature, the battery; without it, a short valor), the mode and the small text. The cold, the wind and the auto spin
     * slowly, the dry, the heat and the playing pulse (still with the reduced motion of the device).
     */
    _pnCartoes(q, cols) {
      const resumo = q.linhas.filter((l) => l.destaque);
      const um = (l) => {
        const c = l.cartao || {};
        const k = CARTAO_IC[c.ic] ? c.ic : q.ic || "sensor";
        const curto = String(l.valor || "").length <= 10;
        const grande = c.grande || (curto ? l.valor : "");
        const pequeno = c.pequeno || (curto ? "" : l.valor);
        return html`<div class="pn-card ic-${k} ${l.tom || ""}">
          <span class="pn-card-ic" aria-hidden="true">${icon(CARTAO_IC[k] || "activity")}</span>
          <span class="pn-card-n">${l.nome}</span>
          ${grande ? html`<b class="pn-card-g">${grande}</b>` : nothing}
          ${c.titulo ? html`<span class="pn-card-t">${c.titulo}</span>` : nothing}
          ${pequeno ? html`<span class="pn-card-p">${pequeno}</span>` : nothing}
        </div>`;
      };
      return html`${resumo.map((l) => html`<p class="pn-card-resumo"><span>${l.nome}</span><b>${l.valor}</b></p>`)}
        <div class="pn-cards" style=${`--c:${cols}`}>${q.linhas.filter((l) => !l.destaque).map(um)}</div>`;
    }

    /**
     * The own design of a ready quadro of the CorrerIA (vis), the same of its Gráficos. The line in evidence is the summary, on top (in numeros, the
     * first box, the whole width).
     */
    _pnProprio(q) {
      const vis = q.vis;
      const ls = q.linhas.filter((l) => !l.destaque);
      const icDe = (l) => CARTAO_IC[(l.cartao && CARTAO_IC[l.cartao.ic] && l.cartao.ic) || q.ic] || "activity";
      const resumo = q.linhas.filter((l) => l.destaque).map((l) => html`<p class="pn-vh"><span>${l.nome}</span><b>${l.valor}</b></p>`);
      const resto = (sg) => (sg.length > 1 ? html`<small>${sg.slice(1).join(" · ")}</small>` : nothing);
      if (vis === "numeros") {
        // the letter by the longest number: it fits in the box (--k in cqi), all of the same size
        const k = Math.min(40, Math.floor(190 / Math.max(4, ...ls.map((l) => visGrande(l).length))));
        const um = (l) => {
          const c = l.cartao || {};
          const ps = l.partes || [];
          const pequeno = c.pequeno || (ps.length ? ps.slice(1).map((x) => x.texto) : visSegs(l.valor).slice(1)).join(" · ");
          const g = visGrande(l);
          return html`<div class=${["pn-vn", l.destaque && "pn-vn-hero", l.tom].filter(Boolean).join(" ")} style=${l.destaque ? `--k:${Math.min(40, Math.floor(190 / Math.max(4, g.length)))}` : ""}>
            <span class="pn-vn-t">${icon(icDe(l))}<span>${l.nome}</span></span><b class="pn-vn-g">${g}</b>${pequeno ? html`<small>${pequeno}</small>` : nothing}
          </div>`;
        };
        return html`<div class="pn-vnum" style=${`--k:${k}`}>${q.linhas.map(um)}</div>`;
      }
      /* 1.197.0 (o CorrerIA 1.135.0): de, a escala da linha (a bateria, a umidade: de 0 a 100); ref, a marca de outro dia (o de
         ontem dos medidores), que entra na escala: um medidor só não enche mais a barra toda */
      if (vis === "barras") {
        const ns = ls.filter((l) => typeof l.n === "number").map((l) => Math.max(l.n, typeof l.ref === "number" ? l.ref : 0));
        const max = ns.length ? Math.max(...ns) : 0;
        const pc = (v, t) => Math.min(100, Math.round((v / t) * 100));
        return html`${resumo}<ul class="pn-vbar">${ls.map((l, i) => {
          const sg = visSegs(l.valor);
          const t = l.de > 0 ? l.de : max;
          const cor = l.tom === "atrasado" ? "var(--rv-late)" : PALETTE.find((c) => c.id === VIS_CORES[i % VIS_CORES.length]).fill;
          return html`<li class=${l.tom || ""}><span class="pn-vb-l"><span>${l.nome}</span><b>${sg[0] || ""}</b></span>${resto(sg)}
            ${typeof l.n === "number" && t > 0
              ? html`<span class="pn-vb-t" aria-hidden="true"><i style=${`background:${cor};width:${Math.max(2, pc(l.n, t))}%`}></i>${typeof l.ref === "number" ? html`<u style=${`left:${pc(l.ref, t)}%`}></u>` : nothing}</span>`
              : nothing}</li>`;
        })}</ul>`;
      }
      if (vis === "estado") {
        const hero = q.linhas.filter((l) => l.destaque).map((l) => {
          const alerta = VIS_ALERTA.test(l.valor) && !/tudo|nenhum|em dia/i.test(l.valor);
          return html`<p class=${["pn-vh", !ls.length && "so", alerta && "alerta"].filter(Boolean).join(" ")}><span>${ls.length ? nothing : icon(alerta ? "triangle-alert" : "check")}${l.nome}</span><b>${l.valor}</b></p>`;
        });
        return html`${hero}${ls.length
          ? html`<ul class="pn-vest">${ls.map((l) => {
              // 1.197.0 (o CorrerIA 1.135.0): o tom que chega decide (o Tocando agora manda o dele: o nome da música não é
              // alerta); sem ele, as palavras: o alerta em vermelho, o seguro em verde, o resto na cor do app
              const tom = l.tom || (VIS_ALERTA.test(`${l.nome} ${l.valor}`) ? "atrasado" : VIS_OK.test(l.valor) ? "hoje" : "");
              return html`<li class=${tom === "atrasado" ? "alerta" : tom === "hoje" ? "ok" : ""}><i class="pn-vdot" aria-hidden="true"></i><span><b>${l.nome}</b>${l.valor ? html`<small>${l.valor}</small>` : nothing}</span></li>`;
            })}</ul>`
          : nothing}`;
      }
      if (vis === "agenda") {
        return html`${resumo}<ol class="pn-vag">${ls.map((l) => {
          const sg = visSegs(l.valor);
          return html`<li class=${l.tom || ""}><span class="pn-va-h">${String(sg[0] || "").replace(/^às\s+/i, "")}</span><i class="pn-va-p" aria-hidden="true"></i><span class="pn-va-t"><b>${l.nome}</b>${resto(sg)}</span></li>`;
        })}</ol>`;
      }
      if (vis === "lista") {
        return html`${resumo}<ul class="pn-vlst">${ls.map((l) => {
          const sg = visSegs(l.valor);
          const direita = sg[0] && sg[0].length <= 14 && /R\$|\d/.test(sg[0]) && !/^(há|em|até|às)\b/i.test(sg[0]);
          const sub = direita ? sg.slice(1) : sg;
          return html`<li class=${l.tom || ""}><span class="pn-vl-ic" aria-hidden="true">${icon(icDe(l))}</span><span class="pn-vl-t"><b>${l.nome}</b>${sub.length ? html`<small>${sub.join(" · ")}</small>` : nothing}</span>${direita ? html`<b class="pn-vl-v">${sg[0]}</b>` : nothing}</li>`;
        })}</ul>`;
      }
      if (vis === "voo") {
        const vs = q.linhas.filter((l) => l.voo);
        if (!vs.length) return html`<p class="pn-vh so"><span>${icon("plane")}${(q.linhas[0] && (q.linhas[0].valor || q.linhas[0].nome)) || "Nenhum voo acompanhado"}</span></p>`;
        const um = vs[0];
        const v = um.voo;
        const prox = vs.slice(1);
        const cls = um.tom === "atrasado" ? "alerta" : um.tom === "hoje" ? "hoje" : "";
        const temRota = !!(v.origem || v.destino);
        const meta = [
          v.data ? ["Data", v.data, false] : null,
          v.hora ? ["Partida", v.hora, false] : null,
          v.terminal ? ["Terminal", v.terminal, false] : null,
          v.portao ? ["Portão", v.portao, true] : null,
        ].filter(Boolean);
        return html`<div class=${`pn-voo ${cls}`}>
          <div class="pn-voo-pass">
            <div class="pn-voo-top">
              <span class="pn-voo-cod">${icon("plane")}<b>${v.codigo}</b>${v.nota ? html`<em class="pn-voo-nota">${v.nota}</em>` : nothing}</span>
              <span class="pn-voo-st">${v.situacao || "Programado"}</span>
            </div>
            <div class="pn-voo-tempo"><small>Embarque</small><b>${v.falta}</b></div>
            ${temRota
              ? html`<div class="pn-voo-rota">
                  <div class="pn-voo-pt"><b>${v.origem || "—"}</b>${v.origem_nome ? html`<span>${v.origem_nome}</span>` : nothing}${v.hora ? html`<small>${v.hora}</small>` : nothing}</div>
                  <div class="pn-voo-trilha" aria-hidden="true"><i></i>${icon("plane", "pn-voo-av")}<i></i></div>
                  <div class="pn-voo-pt dir"><b>${v.destino || "—"}</b>${v.destino_nome ? html`<span>${v.destino_nome}</span>` : nothing}${v.chegada ? html`<small>${v.chegada}</small>` : nothing}</div>
                </div>`
              : html`<div class="pn-voo-aguarda">${icon("clock")}<span>${v.data ? `Voo em ${v.data} · dados ao vivo 24h antes pela AirLabs` : "Aguardando dados da AirLabs"}</span></div>`}
            ${meta.length
              ? html`<div class="pn-voo-perf" aria-hidden="true"></div><div class="pn-voo-meta">${meta.map(([k, val, dest]) => html`<div class=${dest ? "dest" : ""}><span>${k}</span><b>${val}</b></div>`)}</div>`
              : nothing}
          </div>
          ${prox.length
            ? html`<ul class="pn-voo-prox">${prox.map((l) => {
                const x = l.voo;
                const rt = x.origem && x.destino ? `${x.origem} → ${x.destino}` : x.destino || x.origem || x.data;
                return html`<li class=${l.tom || ""}>${icon("plane")}<span class="pn-vp-t"><b>${x.codigo}${x.nota ? ` · ${x.nota}` : ""}</b>${rt ? html`<small>${rt}${x.destino_nome ? ` (${x.destino_nome})` : ""}</small>` : nothing}</span><b class="pn-vp-f">${x.falta}</b></li>`;
              })}</ul>`
            : nothing}
        </div>`;
      }
      // capas
      return html`${resumo}<div class="pn-vcapas">${ls.map(
        (l) => html`<div class=${`pn-vcapa ${l.tom || ""}`} style=${`--c:${visCor(l.nome)}`}><span class="pn-vc-arte" aria-hidden="true">${icon(icDe(l))}<b>${visIniciais(l.nome)}</b></span><b class="pn-vc-n">${l.nome}</b>${l.valor ? html`<small>${l.valor}</small>` : nothing}</div>`,
      )}</div>`;
    }
  };
