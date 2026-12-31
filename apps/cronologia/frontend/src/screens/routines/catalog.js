// Rotinas › Cadastros: tudo o que está cadastrado, com o Agrupar por, o Selecionar e as esquecidas. Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { formatMoney, everyLabel, eachLabel, UNITS, foldText, namesOf, periodInfo } from "../../../../rootfs/app/services/kinds.js";
import { doneText, skippedText, DIALOG } from "../../../../rootfs/app/services/forgotten.js";
import { saysWho } from "../../../../rootfs/app/services/take-turns.js";
import { placeTags } from "../../components/place-tags.js";
import { offFold } from "../../components/off-fold.js";
import { closedTop, hasAll } from "../../shared/search.js";
import { colorVars, plural, clip, cap, ymd, fromYmd, startOfDay, dayDiff, dayLabel, rruleLabel, failedMsg } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { personColor } from "../family/calendar-owners.js";
import { KIND_UI, KIND_PLURAL, initial, ringOf, SAMPLES } from "./labels.js";

const CAT_GROUP = "cronologia-rotinas-agrupar"; // Mais › Rotinas › Agrupar por (o aparelho lembra)
const CAT_GROUP_CLOSED = "cronologia-rotinas-agrupar-fechado";

export const CatalogScreen = (Base) =>
  class extends Base {
    // ------------------------------------------------------------ Mais › Rotinas

    /**
     * Everything registered, by section: one line per routine, maintenance and bill (at its next time),
     * one per medicine with its times. A tap opens it (and from there, Editar).
     */
    /** Lines of Mais › Rotinas: a medicine with several times counts once. */
    _catalogCount() {
      const seen = new Set();
      for (const c of this._ix().catalog || []) seen.add(c.kind === "remedio" ? `${c.cal}|${foldText(c.summary)}|${foldText(c.who)}|${foldText(c.dose)}` : `${c.key}`);
      return seen.size;
    }

    _renderCatalog() {
      const now = new Date(this._now);
      const all = this._ix().catalog || [];
      const allRooms = this._roomNamesAll();
      const q = (this._catQ || "").trim();
      const needle = foldText(q);
      const found = needle ? all.filter((c) => hasAll(`${c.summary} ${c.reveza ? c.reveza.join(" ") : c.who} ${c.dose} ${c.location} ${namesOf(c.rooms, c.room).join(" ")} ${namesOf(c.equips, c.equip).join(" ")}`, needle)) : all;
      const low = (t) => (t ? t.charAt(0).toLowerCase() + t.slice(1) : "");
      const daily = (c) => /FREQ=DAILY/.test(c.rrule || "") && !/INTERVAL=([2-9]|\d\d)/.test(c.rrule || "");
      const freq = (c) => (c.kind === "manutencao" ? `a cada ${eachLabel(c)}` : c.after ? `volta ${everyLabel(c.after)} depois de feita` : c.rrule ? low(rruleLabel(c.rrule, !c.time)) : "uma vez");
      // on vacation, routines and maintenance rest: not late, not due, until it ends; they go last, folded under Pausadas
      const away = this._awayNow() ? this._away() : null;
      const paused = (c) => !!away && (c.kind === "rotina" || c.kind === "manutencao") && (c.late || c.next <= away.to);
      const when = (c) => {
        const d = dayDiff(fromYmd(c.next), now);
        if (paused(c)) return null;
        if (c.late || d < 0) {
          const verb = c.kind === "rotina" ? "atrasada" : "venceu";
          return { text: d === -1 ? `${verb} ontem` : `${verb} há ${-d} dias`, late: true };
        }
        if (daily(c) && d <= 1) return null;
        const pre = c.kind === "conta" ? "vence" : "próxima vez:";
        return { text: `${pre} ${dayLabel(fromYmd(c.next), now, { long: false, cap: false })}` };
      };
      // the points in the gold of everywhere else (Agora, Para pontuar hoje)
      const pts = (c) => (c.points > 0 && this._scoreOn() ? html`<span class="pts-inline">+${c.points}</span>` : "");
      // medicines: one line per medicine (same name, person and dose), with all its times
      const meds = [];
      for (const c of found.filter((x) => x.kind === "remedio")) {
        const id = `${c.cal}|${foldText(c.summary)}|${foldText(c.who)}|${foldText(c.dose)}`;
        const m = meds.find((x) => x.id === id);
        if (m) {
          if (c.time && !m.times.includes(c.time)) m.times.push(c.time);
          if (c.next < m.first.next || (c.next === m.first.next && c.time < m.first.time)) m.first = c;
          m.keys.push(c.key);
        } else meds.push({ id, first: c, times: c.time ? [c.time] : [], keys: [c.key] });
      }
      // Selecionar: marcar vários de um tipo (segurar o dedo num também começa) e mudar quem, os pontos e os cômodos, ou apagar, de uma vez
      const sel = this._cselOn();
      const rowsSel = new Map();
      const row = (c, hint, w = null, tags = nothing, sid = c.key, keys = [c.key]) => {
        rowsSel.set(sid, { kind: c.kind, keys, c });
        const on = sel && this._csel.ids.has(sid);
        const outside = sel && !!this._csel.kind && this._csel.kind !== c.kind;
        // Fora do Selecionar, o lápis no fim da linha abre o Editar direto (o mesmo da ficha); o toque no nome abre a ficha
        const pencil = !sel && c.uid && this._canEdit(c.cal)
          ? html`<button type="button" class="icon-btn cat-edit" aria-label="Editar ${c.summary}" title="Editar" @click=${() => this._openForm({ ev: this._eventOfItem(c) })}>${icon("pencil")}</button>`
          : nothing;
        return html`<div class="cat-line" data-resultado><button class="row cat-row ${sel ? "selr" : ""} ${on ? "on" : ""} ${outside ? "outside" : ""}" style=${colorVars(this._colorOfEvent(c), this._dark)} ?disabled=${outside} aria-pressed=${sel ? (on ? "true" : "false") : nothing}
          @click=${() => (sel ? this._cselToggle(c.kind, sid) : this._openIndexItem(c))}
          @contextmenu=${(e) => {
            if (sel) return;
            e.preventDefault();
            this._cselStart(c.kind, sid);
          }}>
        ${sel ? html`<span class="sel-mark ${on ? "on" : ""}" aria-hidden="true">${icon("check")}</span>` : nothing}
        <span class="tile" aria-hidden="true">${icon(KIND_UI[c.kind].icon)}</span>
        <span class="grow"><div class="label">${c.summary}</div><div class="hint">${hint}${w ? html`${hint ? " · " : ""}<span class=${w.late ? "late" : ""}>${w.text}</span>` : nothing}</div>${tags}</span>
      </button>${pencil}</div>`;
      };
      const line = (c, parts, tags = nothing) => {
        const ps = parts.filter(Boolean);
        return row(c, ps.length ? ps.map((p, i) => html`${i ? " · " : ""}${p}`) : "", when(c), tags);
      };
      const SECS = [
        { kind: "rotina", ic: "spray-can", tone: "ok", title: "Rotina da casa", add: "Nova rotina", none: "Nenhuma rotina cadastrada." },
        { kind: "remedio", ic: "pill", tone: "accent", title: "Remédios", add: "Novo remédio", none: "Nenhum remédio cadastrado." },
        { kind: "manutencao", ic: "wrench", tone: "gold", title: "Manutenção da casa", add: "Nova manutenção", none: "Nenhuma manutenção cadastrada." },
        { kind: "conta", ic: "receipt", tone: "violet", title: "Contas a pagar", add: "Nova conta", none: "Nenhuma conta cadastrada aqui." },
      ];
      const body = (sec, list) => {
        if (sec.kind === "remedio")
          return meds.filter(({ first }) => list.includes(first)).map(({ id, first: c, times, keys }) => {
            const t = times.toSorted();
            return row(c, [c.dose, c.who, t.length ? t.join(", ") : "", freq(c), c.alert === false ? "sem aviso" : ""].filter(Boolean).join(" · "), null, nothing, id, keys);
          });
        if (sec.kind === "rotina") return list.map((c) => line(c, [saysWho(c), freq(c), c.time || (periodInfo(c.period) || {}).when, pts(c)], placeTags(namesOf(c.rooms, c.room), namesOf(c.equips, c.equip), allRooms, (n) => this._roomColor(n))));
        // the rooms and the equipments as tags under the line, like the ResolvIA
        if (sec.kind === "manutencao") return list.map((c) => line(c, [freq(c), c.who, pts(c)], placeTags(namesOf(c.rooms, c.room), namesOf(c.equips, c.equip), allRooms, (n) => this._roomColor(n))));
        return list.map((c) => line(c, [c.value != null ? formatMoney(c.value) : "", freq(c)]));
      };
      const secs = SECS.map((sec) => {
        const list = found.filter((c) => c.kind === sec.kind);
        const off = list.filter(paused);
        return { sec, list, off, rows: body(sec, list.filter((c) => !paused(c))) };
      });
      // Agrupar por Tipo (como sempre), Quem faz, Cômodo ou Repete; cada grupo é um cartão com o ícone, o nome e quantos, que fecha pelo título; as
      // pausadas ficam no fim, recolhidas os cômodos do InventarIA, na ordem de lá, e depois os que algum cadastro usa e lá não há
      const livingRooms = [...new Set([...allRooms, ...all.flatMap((c) => namesOf(c.rooms, c.room))])];
      const ags = [["tipo", "Tipo", "layers"], ["quem", "Quem faz", "user-round"], ...(livingRooms.length ? [["comodo", "Cômodo", "door-open"]] : []), ["freq", "Repete", "repeat"]]; // O nome do campo da janela
      const agKey = (() => { try { return JSON.parse(localStorage.getItem(CAT_GROUP) || '"tipo"'); } catch { return "tipo"; } })();
      const how = ags.some(([k]) => k === agKey) ? agKey : "tipo";
      const agShut = closedTop((() => { try { return JSON.parse(localStorage.getItem(CAT_GROUP_CLOSED)); } catch { return null; } })());
      const saves = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* sem o aparelho */ } this.requestUpdate(); };
      const days = (c) => {
        const r = /FREQ=(DAILY|WEEKLY|MONTHLY|YEARLY)/.exec(c.rrule || ""), i = +((/INTERVAL=(\d+)/.exec(c.rrule || "") || [])[1] || 1);
        if (r) return { DAILY: 1, WEEKLY: 7, MONTHLY: 30, YEARLY: 365 }[r[1]] * i;
        const e = c.kind === "manutencao" ? c.every : c.after;
        return e && UNITS[e.unit] ? UNITS[e.unit][0] * e.n : 0;
      };
      const FREQS = [["dia", "Todo dia", "sunrise"], ["semana", "Até uma semana", "calendar-days"], ["mes", "Até um mês", "calendar-range"], ["mais", "Mais de um mês", "calendar-clock"], ["uma", "Uma vez", "calendar-check"]];
      const freqOfIt = (c) => { const d = days(c); return !d ? "uma" : d <= 1 ? "dia" : d <= 7 ? "semana" : d <= 31 ? "mes" : "mais"; };
      const groups = () => {
        const actives = found.filter((c) => !paused(c));
        let order, src;
        if (how === "quem") {
          src = (c) => c.reveza || [(c.who || "").trim()]; // A que reveza, no grupo de cada um
          const names = [...new Set(actives.flatMap(src).filter(Boolean))].sort((a, b) => a.localeCompare(b, "pt-BR"));
          order = [...names.map((n) => [n, n, "user-round"]), ["", "Sem quem faz", "users"]];
        } else if (how === "comodo") {
          order = [...livingRooms.map((n) => [n, n, "door-open"]), ["", "Sem cômodo", "door-open"]];
          src = (c) => { const ns = namesOf(c.rooms, c.room); return ns.length ? ns : [""]; };
        } else {
          order = FREQS;
          src = (c) => [freqOfIt(c)];
        }
        const by = new Map(order.map(([k]) => [k, []]));
        for (const c of actives) for (const k of src(c)) if (by.has(k)) by.get(k).push(c);
        return order.map(([k, name, ic]) => {
          const list = by.get(k);
          // O grupo de um cômodo ou de uma pessoa com o ícone na cor dela (Sem cômodo, Sem quem faz: a do app)
          const color = !k ? "" : how === "comodo" ? this._roomColor(k) : how === "quem" ? personColor(this, k) : "";
          return { k, nome: name, ic, cor: color, rows: SECS.flatMap((sec) => body(sec, list.filter((c) => c.kind === sec.kind))) };
        }).filter((g) => g.rows.length);
      };
      const offAll = found.filter(paused);
      const nameAg = (ags.find(([k]) => k === how) || ags[0])[1];
      // O Agrupar por num cartão (.panel.upper-list)
      const group = sel
        ? nothing
        : html`<div class="panel upper-list"><div class="grouping ${agShut ? "is-closed" : ""}">
            <button type="button" class="grouping-l" id="cat-agrupar" tabindex="-1" aria-expanded=${agShut ? "false" : "true"} @click=${() => saves(CAT_GROUP_CLOSED, !agShut)}>${icon("layers", "lbl-ic")}<span>Agrupar por</span>${agShut ? html`<span class="grouping-val">· ${nameAg}</span>` : nothing}${icon("chevron-down", "arrow")}</button>
            ${agShut ? nothing : html`<div class="seg grouping-seg" role="radiogroup" aria-labelledby="cat-agrupar" style="--n:${ags.length}">
              ${ags.map(([k, name, ic]) => html`<button type="button" class=${how === k ? "on" : ""} role="radio" aria-checked=${how === k ? "true" : "false"} @click=${() => saves(CAT_GROUP, k)}>${icon(ic)}<span>${name}</span></button>`)}
            </div>`}
          </div></div>`;
      this._cselRows = rowsSel;
      const total = this._catalogCount();
      const ids = sel ? [...this._csel.ids].filter((s) => rowsSel.has(s)) : [];
      const n = ids.length;
      const same = sel && this._csel.kind ? [...rowsSel].filter(([, r]) => r.kind === this._csel.kind).map(([s]) => s) : [];
      const allItems = same.length > 0 && same.every((s) => this._csel.ids.has(s));
      const nShown = found.filter((c) => c.kind !== "remedio").length + meds.length;
      const head = sel
        ? html`<div class="result-head sel-head">
            <button class="icon-btn" @click=${() => this._cselEnd()} aria-label="Cancelar seleção">${icon("x")}</button>
            <b class="result-n">${n ? `${n} ${n === 1 ? "selecionado" : "selecionados"}` : "Toque no que quer selecionar"}</b>
            ${this._csel.kind ? html`<button class="text-btn" @click=${() => this._cselAll(allItems ? [] : same)}>${icon(allItems ? "x" : "list-checks")}${allItems ? "Nenhum" : "Todos"}</button>` : nothing}
          </div>`
        : total && found.length
          ? html`<div class="result-head"><span class="result-n">${plural(nShown, "cadastro", "cadastros")}</span><button class="text-btn sel-start" @click=${() => this._cselStart()}>${icon("list-checks")}Selecionar</button></div>`
          : nothing;
      const kindSel = sel ? this._csel.kind : "";
      const samples = this._writable().length ? SAMPLES : []; // só para quem pode criar num calendário
      // Quantos na lista (um remédio é uma linha só, com os horários dele)
      return html`
        ${/* O Abrir tudo e o Fechar tudo dos grupos à direita do Procurar (saíram da linha da contagem) */ ""}
        <div class="search-line cat-search-box">
        <label class="search-box cat-search">
          ${icon("search")}
          <input type="search" placeholder="Procurar" .value=${q} @input=${(e) => ((this._catQ = e.target.value), this.requestUpdate())} enterkeyhint="search" aria-label="Procurar nas rotinas, remédios e manutenções" /><kbd aria-hidden="true">/</kbd>
          ${q ? html`<button class="icon-btn" @click=${() => ((this._catQ = ""), this.requestUpdate())} aria-label="Limpar a busca">${icon("x")}</button>` : nothing}
        </label>
        ${sel ? nothing : html`<button type="button" class="fold-all-button" data-cabecas=".panel.cat-sec > .fold-head" data-escopo=".page" data-min="1" hidden></button>`}
        </div>
        ${needle && !found.length ? this._searchNothing("", "", () => ((this._catQ = ""), this.requestUpdate())) : nothing}
        ${total && found.length ? group : nothing}
        ${head}
        ${how !== "tipo"
          ? html`${groups().map((g) => html`<div class="panel cat-sec cat-grp" data-results data-card="agrupar-${how}-${g.k || "sem"}">
                ${this._panelHead(g.ic, "accent", g.nome, String(g.rows.length), { cor: g.cor })}
                ${g.rows}
              </div>`)}
              ${offAll.length ? html`<div class="panel cat-sec cat-grp" data-results>${offFold(this, "cat-pausadas", "Pausadas", offAll.length, () => SECS.flatMap((sec) => body(sec, offAll.filter((c) => c.kind === sec.kind))))}</div>` : nothing}
`
          : nothing}
        ${how !== "tipo" && !sel && !needle && all.some((c) => c.kind === "remedio") ? this._renderSheetButton() : nothing}
        ${/* Sem nada cadastrado, um cartão só com o primeiro passo; E três exemplos */ ""}
        ${!all.length && !needle
          ? html`<div class="panel cat-first">
              ${this._secHead("spray-can", "Cadastre a primeira rotina", samples.length ? "Os exemplos abrem já preenchidos." : null)}
              <div class="intro-acts">
                <button type="button" class="btn primary" @click=${() => this._openKindForm({ kind: "rotina" })}>${icon("plus")}Adicionar</button>
                ${samples.map((x) => html`<button type="button" class="btn outline" @click=${() => this._openSample(x)}>${icon(KIND_UI[x.kind].icon)}${x.title}</button>`)}
              </div>
            </div>`
          : how !== "tipo" ? nothing : secs.map(({ sec, list, off, rows }) => {
          const n = rows.length + off.length;
          if (needle && !n) return nothing;
          return html`<div class="panel cat-sec" id="cat-${sec.kind}" data-results>
            ${this._panelHead(sec.ic, sec.tone, sec.title, n ? String(n) : "")}
            ${rows.length ? rows : off.length ? nothing : html`<p class="empty-line">${sec.none}</p>`}
            ${offFold(this, `cat-${sec.kind}`, "Pausadas", off.length, () => body(sec, off))}
            ${ ""}
            ${sec.kind === "remedio" && n && !sel && !needle ? this._renderSheetButton() : nothing}
            ${/* Sem o .cat-new; o + daqui abre a Nova rotina, com o Tipo para trocar */ ""}
          </div>`;
        })}
        ${sel ? nothing : this._renderForgotten(needle ? new Set(found) : null)}
        ${sel
          ? html`<div class="sel-bar ${kindSel && kindSel !== "conta" ? "two-cols" : ""}">
              <button class="btn outline danger sel-delete" ?disabled=${!n} @click=${() => this._cselDelete()}>${icon("trash")}Apagar</button>
              ${kindSel && kindSel !== "conta"
                ? html`<button class="btn primary sel-edit" ?disabled=${!n} @click=${() => this._cselAlter()}>${icon("pencil")}${n ? `Alterar ${n}` : "Alterar"}</button>`
                : nothing}
            </div>`
          : nothing}
      `;
    }

    /**
     * No fim de Mais › Rotinas, as Mais puladas e as Esquecidas (a conta é a do services/forgotten.js, no índice da casa), cada uma só quando tem
     * alguma. Cada uma na largura toda, uma embaixo da outra, e no computador as rotinas delas em duas colunas, como as seções de cima (o
     * cal-styles.js). Cada linha abre a ficha, e embaixo dela, Fazer hoje (o da ficha) e Mudar a repetição (o Editar). Pausar uma rotina só, não há
     * (só as Férias, para todas). O Procurar também vale aqui: achados, as linhas de Mais › Rotinas que o Procurar achou (a mesma conta das seções,
     * o nome, quem faz, o lugar, os cômodos; antes, só o nome); sem o Procurar, null.
     */
    _renderForgotten(findings = null) {
      const e = this._ix().esquecidas || { puladas: [], esquecidas: [] };
      const now = new Date(this._now);
      const today = ymd(now);
      const cat = this._ix().catalog || [];
      const away = this._awayNow();
      // cada uma com a linha dela em Mais › Rotinas (a próxima vez: o Fazer hoje e o Editar vão nela)
      const src = (itemList) => itemList.map((x) => [x, cat.find((c) => c.kind === "rotina" && c.cal === x.cal && foldText(c.summary) === foldText(x.nome))]).filter(([, c]) => c && (!findings || findings.has(c)));
      const row = ([x, c], hint, ringX = nothing) => {
        const ev = this._eventOfItem(c);
        const can = !!c.uid && this._canEdit(c.cal);
        // Fazer hoje: a que não é de hoje; na que a agenda repete, só esta vez (sem outra vez da série hoje); nas férias, não
        const make = can && !away && c.next !== today && (!c.rrule || (!!c.rid && c.next === ymd(ev.start) && !this._seriesOnDay(ev, startOfDay(now))));
        return html`<div class="left-line" data-resultado>
          <button class="row left-row" style=${colorVars(this._colorOfEvent(c), this._dark)} @click=${() => this._openIndexItem(c)}>
            <span class="tile" aria-hidden="true">${icon("spray-can")}</span>
            <span class="grow"><div class="label">${x.nome}</div><div class="hint">${hint}</div></span>
            ${ringX}
          </button>
          ${can
            ? html`<div class="left-actions ${make ? "two" : ""}">
                ${make ? html`<button type="button" class="btn outline left-today" @click=${() => this._toTomorrow(ev, true)}>${icon("calendar-check")}Fazer hoje</button>` : nothing}
                <button type="button" class="btn outline left-freq" @click=${() => this._openForm({ ev })}>${icon("repeat")}Mudar a repetição</button>
              </div>`
            : nothing}
        </div>`;
      };
      const pul = src(e.puladas);
      const left = src(e.esquecidas);
      if (!pul.length && !left.length) return nothing;
      // as feitas das que eram para ser nos últimos 90 dias, no anel da família (vermelho: está atrasada)
      const runs = (x) => html`<span class="left-ring" role="img" aria-label="Feita ${x.feitas} de ${x.esperadas} vezes em ${DIALOG} dias">${ringOf(x.feitas, x.esperadas, true)}</span>`;
      return html`<div class="left-grid">
        ${pul.length
          ? html`<div class="panel cat-sec left-card" id="cat-puladas" data-results>
              ${this._panelHead("skip-forward", "late", "Mais puladas", String(pul.length))}
              ${pul.map((p) => row(p, `${skippedText(p[0])} · ${doneText(p[0])}`))}
            </div>`
          : nothing}
        ${left.length
          ? html`<div class="panel cat-sec left-card" id="cat-esquecidas" data-results>
              ${this._panelHead("hourglass", "late", "Esquecidas", String(left.length))}
              ${left.map((p) => row(p, html`${p[0].freq} · <span class="late">${doneText(p[0])}</span>`, runs(p[0])))}
            </div>`
          : nothing}
      </div>`;
    }

    // ------------------------------------------------------------ Mais › Rotinas › Selecionar

    /** Selecting in Mais › Rotinas (another screen ends it: the path changes). */
    _cselOn() {
      return !!(this._csel && this._csel.path === this._path);
    }

    /** From Selecionar, or holding a line (that one comes selected). The selection is an entry of the history: Voltar ends it. */
    _cselStart(kind = "", sid = "") {
      this._csel = { path: this._path, kind, ids: new Set(sid ? [sid] : []) };
      this._haptic("light");
      try {
        if (!(history.state && history.state.rvSel)) history.pushState({ ...(history.state || {}), rvSel: true }, "");
      } catch {
        /* ignore */
      }
      this.requestUpdate();
    }

    /** One type at a time: the first one marked says which; none marked, any. */
    _cselToggle(kind, sid) {
      const ids = new Set(this._csel.ids);
      if (ids.has(sid)) ids.delete(sid);
      else ids.add(sid);
      this._csel = { ...this._csel, ids, kind: ids.size ? this._csel.kind || kind : "" };
      this.requestUpdate();
    }

    _cselAll(sids) {
      this._csel = { ...this._csel, ids: new Set(sids), kind: sids.length ? this._csel.kind : "" };
      this.requestUpdate();
    }

    _cselEnd() {
      this._csel = null;
      this.requestUpdate();
      return this._popEntry("rvSel");
    }

    /** The marked lines that are still there: [{kind, keys, c}]. */
    _cselPicked() {
      if (!this._cselOn()) return [];
      const rows = this._cselRows || new Map();
      return [...this._csel.ids].map((s) => rows.get(s)).filter(Boolean);
    }

    /** Alterar: each field starts on Manter (nothing changes until another choice). */
    _cselAlter() {
      const picked = this._cselPicked();
      if (!picked.length) return;
      this._openSheet("catbulk", { kind: picked[0].kind, quem: undefined, pontos: undefined, comodos: undefined, saving: false });
    }

    _renderCatBulkSheet() {
      const f = this._form;
      const picked = this._cselPicked();
      const n = picked.length;
      if (!f || !n) return nothing;
      const ui = KIND_UI[f.kind];
      const home = f.kind === "rotina" || f.kind === "manutencao";
      const all = this._ix().people || [];
      const people = all.filter((p) => f.kind === "remedio" || !p.pet);
      const keep = (on, run) => html`<button class="pick keep ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${run}>${icon("lock")}<span>Manter</span></button>`;
      const rooms = this._roomNamesAll();
      const cs = f.comodos || [];
      const allWith = rooms.length > 1 && rooms.every((r) => cs.some((x) => foldText(x) === foldText(r)));
      const toggleRoom = (r) => this._setForm({ comodos: cs.some((x) => foldText(x) === foldText(r)) ? cs.filter((x) => foldText(x) !== foldText(r)) : [...cs, r] });
      const change = f.quem !== undefined || f.pontos !== undefined || f.comodos !== undefined;
      const label = `${n} ${n === 1 ? ui.label.toLowerCase() : KIND_PLURAL[f.kind]}`;
      return html`${this._sheetHead(`Alterar ${label}`, null, "pencil")}
        <div class="field" data-f="quem">
          <span class="flabel">${icon("user-round", "lbl-ic")}${f.kind === "remedio" ? "Quem toma" : "Quem faz"}</span>
          <div class="chip-row">
            ${keep(f.quem === undefined, () => this._setForm({ quem: undefined }))}
            ${home ? html`<button class="pick ${f.quem === "" ? "on" : ""}" @click=${() => this._setForm({ quem: "" })}>${icon("x")}<span>Ninguém</span></button>` : nothing}
            ${people.map((p) => html`<button class="pick person list ${f.quem === p.name ? "on" : ""}" style=${personColor(this, p.name)} @click=${() => this._setForm({ quem: p.name })}><span class="avatar sm">${p.pet ? icon("paw-print") : initial(p.name)}</span><span>${p.name}</span></button>`)}
          </div>
        </div>
        ${home && this._scoreOn()
          ? html`<div class="field" data-f="pontos">
              <span class="flabel">${icon("trophy", "lbl-ic")}Pontos para quem fizer</span>
              <div class="chip-row c4 pts-row">
                ${keep(f.pontos === undefined, () => this._setForm({ pontos: undefined }))}
                ${[0, 5, 10, 20, 30, 50].map((v) => html`<button class="pick ${f.pontos === v ? "on" : ""}" @click=${() => this._setForm({ pontos: v })}>${icon(v ? "trophy" : "x")}<span>${v ? `+${v}` : "Sem pontos"}</span></button>`)}
              </div>
            </div>`
          : nothing}
        ${home && rooms.length
          ? html`<div class="field" data-f="comodos">
              <span class="flabel">${icon("door-open", "lbl-ic")}Cômodos</span>
              <div class="chip-row">
                ${keep(f.comodos === undefined, () => this._setForm({ comodos: undefined }))}
                <button class="pick ${f.comodos !== undefined && !cs.length ? "on" : ""}" @click=${() => this._setForm({ comodos: [] })}>${icon("x")}<span>Nenhum</span></button>
                ${rooms.length > 1 ? html`<button class="pick ${allWith ? "on" : ""}" @click=${() => this._setForm({ comodos: allWith ? [] : [...rooms] })}>${icon("house")}<span>Todos</span></button>` : nothing}
                ${rooms.map((r) => {
                  const on = f.comodos !== undefined && cs.some((x) => foldText(x) === foldText(r));
                  const color = this._roomColor(r); // O cômodo na cor dele, com o pontinho
                  return html`<button class="pick ${color ? "list" : ""} ${on ? "on" : ""}" style=${color} aria-pressed=${on ? "true" : "false"} @click=${() => toggleRoom(r)}>${color ? html`<span class="dot"></span>` : icon("door-open")}<span>${r}</span></button>`;
                })}
              </div>
            </div>`
          : nothing}
        <div class="sheet-actions two">
          <button class="btn primary" ?disabled=${!change || f.saving} @click=${() => this._cselSave()}>${icon("check")}${f.saving ? "Salvando…" : "Salvar"}</button>
        </div>`;
    }

    async _cselSave() {
      const f = this._form;
      const picked = this._cselPicked();
      const fields = {};
      if (f.quem !== undefined) fields.quem = f.quem;
      if (f.pontos !== undefined) fields.pontos = f.pontos;
      if (f.comodos !== undefined) fields.comodos = f.comodos;
      const items = picked.flatMap((r) => r.keys.map((id) => ({ id, campos: fields })));
      if (!items.length || !Object.keys(fields).length) return;
      const here = this._ofThisWindow({ saving: true });
      try {
        const res = await this.api.catalogBulk("alterar", items);
        await this._closeSheet(here);
        await this._cselEnd();
        this._haptic("success");
        for (const c of new Set(picked.map((r) => r.c.cal))) this._store.refresh(c);
        this._cselToast(res, `${plural(picked.length, "cadastro alterado", "cadastros alterados")}`, res.desfazer && res.desfazer.length
          ? { label: "Desfazer", run: () => this.api.catalogBulk("alterar", res.desfazer).then((r) => this._showToast(r.falhas.length ? `Não deu para desfazer: ${r.falhas[0].erro}` : "Desfeito")).catch((err) => this._showToast(err.message)) }
          : null);
      } catch (err) {
        if (here()) this._setForm({ saving: false });
        this._showToast(failedMsg("Não consegui", err));
      }
    }

    /** Apagar: from here on (what passed stays in the calendar), after a confirmation. */
    _cselDelete() {
      const picked = this._cselPicked();
      if (!picked.length) return;
      const n = picked.length;
      this._openSheet("confirm", {
        title: n === 1 ? `Apagar “${clip(picked[0].c.summary, 28)}”?` : `Apagar ${n} ${KIND_PLURAL[picked[0].kind]}?`,
        text: "Saem da agenda daqui para a frente. O que já passou fica no calendário.",
        label: "Apagar",
        danger: true,
        run: async () => {
          const here = this._ofThisWindow({ andando: "Apagando…" });
          try {
            const res = await this.api.catalogBulk("apagar", picked.flatMap((r) => r.keys));
            await this._closeSheet(here);
            await this._cselEnd();
            this._haptic("medium");
            for (const c of new Set(picked.map((r) => r.c.cal))) this._store.refresh(c);
            this._cselToast(res, plural(n, "cadastro apagado", "cadastros apagados"), this._undoDelete(res.apagados));
          } catch (err) {
            if (here()) this._setForm({ andando: "" });
            this._showToast(failedMsg("Não consegui apagar", err));
          }
        },
      });
    }

    /** What was done, or what the calendar refused (the first reason). */
    _cselToast(res, ok, action = null) {
      const failures = (res && res.falhas) || [];
      if (!failures.length) return this._showToast(cap(ok), action);
      const where = failures.length === 1 ? clip(failures[0].nome, 28) : plural(failures.length, "cadastro", "cadastros");
      this._showToast(`${res.feitos ? `${cap(ok)}. ` : ""}Não deu em ${where}: ${failures[0].erro}`, res.feitos ? action : null);
    }
  };
