// A Tela cheia: a busca e o que ela achou. Mixed into <cronologia-app>.
import { html, nothing, repeat } from "../../../vendor/lit-all.min.js";
import { dizQuem } from "../../../../rootfs/app/services/take-turns.js";
import { colorById, colorVars, startOfDay, addDays } from "../../helpers/util.js";
import { placeText } from "../routines/labels.js";
import { memoKey } from "./memoria-card.js";
import { calLabel } from "../family/calendar-owners.js";
import { icon, KIND_IC, achadosEsquerda, BUSCA_DIAS, buscaPainel, quandoPainel } from "./panel-rules.js";

export const PanelSearch = (Base) =>
  class extends Base {
    /** A lista dos achados do Procurar (520 px) presa ao campo e sempre dentro da tela (o achadosEsquerda). */
    _achadosCabem() {
      const l = this.renderRoot && this.renderRoot.querySelector && this.renderRoot.querySelector("#pn-achados");
      if (!l) return;
      const x = `${achadosEsquerda(l.parentElement.getBoundingClientRect(), l.offsetWidth, document.documentElement.clientWidth)}px`;
      if (l.style.getPropertyValue("--achados-x") !== x) l.style.setProperty("--achados-x", x);
    }

    /**
     * The search of the top of the panel, always right after the clock (with the Pedir algo, between the two). With something written (and the field
     * in use), the found ones open under it, over the panel (_pnAchados); the X (only with something written) and the Esc clear it.
     */
    _pnBuscaCampo() {
      const q = String(this._pnBusca || "");
      const aberta = !!this._pnBuscaAberta && !!q.trim();
      return html`<form class="pn-busca ${q ? "tem" : ""}" role="search" data-no-cursor @submit=${(e) => e.preventDefault()}
          @focusin=${() => (this._pnBuscaAberta = true)}
          @focusout=${(e) => {
            if (!e.currentTarget.contains(e.relatedTarget)) this._pnBuscaAberta = false;
          }}>
          ${icon("search")}
          <input id="pn-busca-q" type="search" .value=${q} placeholder="Procurar" autocomplete="off" enterkeyhint="search" aria-label="Procurar na tela: compromissos, rotinas, remédios, contas, tarefas, anotações e deméritos"
            aria-expanded=${aberta ? "true" : "false"} aria-controls="pn-achados"
            @input=${(e) => {
              this._pnBusca = e.target.value;
              this._pnBuscaAberta = true;
            }}
            @keydown=${(e) => {
              if (e.key !== "Escape" || !q) return;
              e.preventDefault();
              e.stopPropagation(); // not the Esc of the Tela cheia
              this._pnBusca = "";
            }} />
          ${q ? html`<button type="button" class="pn-busca-x" tabindex="-1" aria-label="Limpar a busca" @click=${() => (this._pnBusca = "")}>${icon("x")}</button>` : nothing}
          ${aberta ? this._pnAchados(new Date(this._now)) : nothing}
        </form>`;
    }

    /**
     * A sheet of the MemorIA found by the Procurar opens in the Tela cheia, also outside its time, the way the Anotações button opens it
     * (_memoAbrir); a next one is picked as the ‹ › do (_memoPick), and both go back to the one of now by themselves after the Voltar para a folha
     * de agora. Inside the CorrerIA with its Conversa open, the Conversa closes first (the sheet takes its place back). false: no such sheet now.
     */
    _pnAbreFolha(t) {
      const list = (this._memo && this._memo.trechos) || [];
      const at = t ? list.findIndex((x) => memoKey(x) === memoKey(t)) : -1;
      if (at < 0) return false;
      if (this._embedChat && this._conv && this._conv.aberta) this._tellParent("conversa");
      if (this._embedChat && this._conv && this._conv.youtube_aberto && !this._conv.fixa) this._tellParent("youtube");
      if (this._embedChat && this._conv && this._conv.spotify_aberto) this._tellParent("spotify");
      if (this._embedChat && this._conv && this._conv.radio_aberto) this._tellParent("radio");
      this._memoAbrir(true);
      // The one found, not the last one opened that the _memoAbrir of 1.150.0 picks (it becomes the last one)
      this._memoPick = at > 0 ? memoKey(list[at]) : null;
      if (this._memoGuardar) this._memoGuardar(list[at]);
      if (at > 0) {
        clearTimeout(this._memoBack);
        this._memoBack = setTimeout(() => ((this._memoPick = null), this._memoTop()), this._memoBackMs());
        this._memoTop();
      }
      return true;
    }

    /** The found ones, by kind (Compromissos, Remédios, Rotinas, Manutenções, Contas, Tarefas, Anotações), each with when. */
    _pnAchados(now) {
      const today = startOfDay(now);
      const ix = this._ix();
      // the appointments: from today to BUSCA_DIAS ahead (the window loads once, like the Lista of the Calendário)
      const events = this._events(today, addDays(today, BUSCA_DIAS));
      const memo = this._memoTem && this._memoTem() ? this._memo.trechos : [];
      // The deméritos, as their card in the Agora (the scoreboard on, out of the vacation)
      const demeritos = this._scoreOn() && !(this._awayNow && this._awayNow()) ? this._demerits() : [];
      const r = buscaPainel({ catalog: ix.catalog, todos: this._todos(), events, gerencia: ix.gerencia, memo, demeritos }, this._pnBusca, now);
      if (r && this._comVisita()) {
        r.grupos = r.grupos.filter((g) => g.kind !== "remedio" && g.kind !== "conta");
        r.total = r.grupos.reduce((n, g) => n + g.total, 0);
      }
      const keep = (e) => e.preventDefault(); // the field keeps the focus (the list stays) until the tap opens the sheet
      const line = (x) => {
        const it = x.ref;
        const cal = x.kind === "evento" || x.kind === "conta" ? this._cal(it.cal) : null;
        const onde =
          x.kind === "evento" ? [cal && calLabel(this, cal), it.location]
          : x.kind === "tarefa" ? [it.listName, "ResolvIA"]
          : x.kind === "conta" ? [it.value != null ? new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format(it.value) : "", x.gerencia ? "GerencIA" : cal && calLabel(this, cal)]
          : x.kind === "manutencao" ? [placeText(it)]
          : x.kind === "anotacao" ? [it.bloco !== it.summary ? it.bloco : "", it.linha]
          : x.kind === "demerito" ? ["Tira pontos"]
          : [dizQuem(it), x.kind === "remedio" && it.dose ? `Dose: ${it.dose}` : ""];
        const open = () => {
          this._pnBuscaAberta = false;
          if (x.kind === "evento") return this._openEvent(it);
          if (x.kind === "tarefa") return this._abrirTarefa(it.key);
          if (x.kind === "anotacao") return this._pnAbreFolha(it.trecho);
          // A demérito asks who it was (the same as the buttons of its card), and takes the points
          if (x.kind === "demerito")
            return this._openSheet("who", {
              points: it.points,
              title: it.summary,
              demerito: true,
              run: async (p) => {
                if (this._sheet === "who") await this._closeSheet();
                return this._markDemerit(it.d, p);
              },
            });
          if (x.gerencia) {
            const c = x.gerencia;
            return this._openSheet("bill", { b: { id: c.id, source: "gerencia", title: c.descricao, value: c.valor, due: c.vencimento, paid: !!c.pago, overdue: !!c.atrasada, sub: c.categoria || "", c } });
          }
          return this._openIndexItem(it);
        };
        const cor = x.gerencia ? colorById("ouro") : x.kind === "anotacao" ? this._memoColor(it.cor) : x.kind === "demerito" ? colorById("vermelho") : this._pnColor(x);
        return html`<button type="button" class="pn-ach ${x.late ? "late" : ""} ${x.agora ? "agora" : ""}" role="option" style=${colorVars(cor, this._dark)} @pointerdown=${keep} @click=${open}>
          <span class="pn-ic" aria-hidden="true">${icon(KIND_IC[x.kind] || "calendar")}</span>
          <span class="pn-ach-tx"><b>${it.summary}</b>${onde.filter(Boolean).length ? html`<small>${onde.filter(Boolean).join(" · ")}</small>` : nothing}</span>
          <span class="pn-ach-q">${quandoPainel(x, now)}</span>
        </button>`;
      };
      // Sem nada, a frase e o Limpar de toda busca (o campo continua com o cursor), sem uma lista vazia para o leitor de tela
      if (r && !r.grupos.length) return html`<div class="pn-achados" id="pn-achados" @pointerdown=${keep}>${this._buscaNada("", "", () => (this._pnBusca = ""))}</div>`;
      const corpo = !r
        ? html`<p class="pn-ach-dica">Escreva mais uma letra: acha compromissos, rotinas, remédios, contas, tarefas, anotações e deméritos, também dos próximos dias.</p>`
        : r.grupos.map(
            (g) => html`<div class="pn-ach-grp" role="presentation">${icon(KIND_IC[g.kind] || "calendar")}<span>${g.nome}</span><small>${g.total}</small></div>
              ${repeat(g.lista, (x) => `${x.kind}|${x.ref.key || `${x.ref.cal}|${x.ref.uid}`}`, line)}
              ${g.total > g.lista.length ? html`<p class="pn-ach-mais">e mais ${g.total - g.lista.length}: escreva mais do nome.</p>` : nothing}`,
          );
      return html`<div class="pn-achados" id="pn-achados" role="listbox" tabindex="-1" aria-label="Achados" data-resultados @pointerdown=${keep}>${corpo}</div>`;
    }
  };
