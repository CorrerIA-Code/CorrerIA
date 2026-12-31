// Mais › Calendários: quais aparecem, o nome, a cor e de quem é cada um. Mixed into <cronologia-app>.
import { html, nothing, repeat, live } from "../../../vendor/lit-all.min.js";
import { colorPicker } from "../../shared/look.js";
import { foldText } from "../../../../rootfs/app/services/kinds.js";
import { offFold } from "../../components/off-fold.js";
import { personColor } from "../family/calendar-owners.js";
import { PALETTE, colorById, colorVars } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";

export const CalendarsScreen = (Base) => class extends Base {
  // ---------- Agendas

  /** Mais › Calendários: every calendar (name, color, show/hide), where new events go, adding calendars. */
  _renderCalendarsTab(side = nothing) {
    const allItems = this._cals();
    // O Procurar (o SearchMixin), pelo nome, o nome de antes, o dono, a integração e o id
    const cals = allItems.filter((c) => this._matches("cals", c.name, c.origName || "", this._calOwners().get(c.id) || "", c.group || "", c.id));
    // each group of calendars (an integration, like Google Agenda) in its card; its hidden ones last in it, folded under Ocultos (inside the card of
    // their group, no longer a card of their own)
    const groups = [];
    for (const c of cals) {
      let g = groups.find((x) => x.label === c.group);
      if (!g) groups.push((g = { label: c.group, list: [], off: [] }));
      (c.hidden ? g.off : g.list).push(c);
    }
    const errors = this._store ? this._store.errors() : new Map();
    const writable = this._writable();
    const def = this._defaultCal();
    const row = (c) => html`<div class="row cal-row ${c.hidden ? "off" : ""}" data-resultado style=${colorVars(c.color, this._dark)}>
      <button class="tile" @click=${() => this._openCalSheet(c)} aria-label="Personalizar ${c.name}">${icon(c.icon)}</button>
      <button class="grow" data-abre style="text-align:left" @click=${() => this._openCalSheet(c)}>
        <div class="label">${c.name}</div>
        <div class="hint">${[this._calOwners().get(c.id) ? `de ${this._calOwners().get(c.id)}` : "", c.device, errors.get(c.id) ? "não carregou" : c.unavailable ? "indisponível" : c.canCreate ? (c.canUpdate ? "cria e edita" : "cria compromissos") : "só leitura"].filter(Boolean).join(" · ")}</div>
      </button>
      <span class="opener-sep" aria-hidden="true"></span><label class="switch"><input type="checkbox" switch role="switch" .checked=${live(!c.hidden)} @change=${(e) => this._saveCalPrefs(c.id, { hidden: e.target.checked ? null : true })} aria-label="Mostrar ${c.name}" /><span class="track"></span></label>
    </div>`;
    return html`
      ${allItems.length ? this._searchField("cals", "Procurar nos calendários", !cals.length, side) : nothing}
      ${groups.map(
        (g) => html`<div class="panel" data-results>
          ${this._secHead("calendar-days", g.label)}
          ${repeat(g.list, (c) => c.id, row)}
          ${g.off.length ? html`<div class="cal-hidden">${offFold(this, `cals:${g.label}`, "Ocultos", g.off.length, () => repeat(g.off, (c) => c.id, row))}</div>` : nothing}
        </div>`,
      )}
      <div class="panel" id="novos-eventos">
        ${this._secHead("calendar-plus", "Novos compromissos")}
        ${writable.length
          ? html`<label class="field">
              <span class="flabel">Calendário padrão</span>
              <select class="select" @change=${(e) => this._saveAppPrefs({ default_calendar: e.target.value })}>
                ${writable.map((c) => html`<option value=${c.id} ?selected=${c.id === def}>${this._calLabel(c)}</option>`)}
              </select>
            </label>`
          : html`<div class="row"><div class="hint" style="white-space:normal">Nenhum calendário aceita compromissos novos.</div></div>`}
      </div>
      ${this._renderAddCalendars()}
    `;
  }

  _renderAddCalendars() {
    const admin = this._isAdmin();
    const row = (ic, label, hint, run) => html`<button class="row" @click=${run}>
      <span class="tile" style=${colorVars(this._accent(), this._dark)}>${icon(ic)}</span>
      <span class="grow"><div class="label">${label}</div><div class="hint" style="white-space:normal">${hint}</div></span>
      ${icon("chevron-right")}
    </button>`;
    const add = (domain) => () => (admin ? this._openInHA(`/config/integrations/dashboard/add?domain=${domain}`) : this._showToast("Peça para um administrador do Home Assistant adicionar."));
    return html`<div class="panel">
      ${this._secHead("plus", "Adicionar calendários")}
      ${row("calendar-plus", "Calendário local", "Fica no próprio Home Assistant e aceita tudo: criar, editar, repetir.", add("local_calendar"))}
      ${row("calendar-days", "Google Agenda", "Integração oficial do Home Assistant, que atualiza sozinha.", add("google"))}
      ${row("briefcase", "Outlook / Microsoft 365", "Pelo MS365 Calendar (HACS) ou por um link .ics. Toque para ver como.", () => this._openSheet("outlook", {}))}
      ${row("link", "Link .ics (calendário remoto)", "Qualquer agenda publicada por link. Só leitura; o Home Assistant atualiza sozinho.", add("remote_calendar"))}
      ${row("party-popper", "Feriados", "Feriados nacionais e do seu estado.", add("holiday"))}
    </div>`;
  }

  _openCalSheet(c) {
    this._openSheet("calendar", { id: c.id, name: c.colorId || c.name !== c.origName ? c.name : "", color: c.colorId, hidden: c.hidden, avisa: c.avisa, dono: this._calOwners().get(c.id) || "" });
  }

  async _saveCalSheet() {
    const f = this._form;
    const c = this._cal(f.id);
    if (!c) return;
    const here = this._ofThisWindow();
    const name = (f.name || "").trim();
    if ((await this._saveCalPrefs(f.id, { name: name && name !== c.origName ? name : null, color: f.color || null, hidden: f.hidden ? true : null, ...(f.avisa !== c.avisa ? { avisa: f.avisa } : {}) })) === false) return;
    // De quem é o calendário: o `cal` da pessoa (o mesmo de Mais › Avisos › Pessoas e pets); quem era o dono fica sem calendário (`cal: false`),
    // senão continuaria dono pelo nome
    const before = this._calOwners().get(f.id) || "";
    if (c.canCreate && foldText(f.dono || "") !== foldText(before)) {
      const people = { ...(this._app("people", null) || {}) };
      const key = (n) => Object.keys(people).find((k) => foldText(k) === foldText(n)) || n;
      if (before) people[key(before)] = { ...(people[key(before)] || {}), cal: false };
      if (f.dono) people[key(f.dono)] = { ...(people[key(f.dono)] || {}), cal: f.id };
      if ((await this._saveAppPrefs({ people })) === false) return;
    }
    this._closeSheet(here);
    this._showToast("Calendário salvo");
  }

  _renderCalSheet() {
    const f = this._form;
    const c = this._cal(f.id);
    if (!c) return this._sheetHead("Calendário");
    const color = colorById(f.color) || c.color;
    return html`
      ${this._sheetHead("Personalizar")}
      <div class="preview-tile" style=${colorVars(color, this._dark)}>
        <span class="tile">${icon(c.icon)}</span>
        <span class="lc-main"><span class="lc-title">${(f.name || "").trim() || c.origName}</span><span class="lc-meta">${c.group}${c.device ? ` · ${c.device}` : ""}</span></span>
      </div>
      <label class="field" data-sem-dobrar>
        <span class="flabel">Nome no CronologIA</span>
        <input type="text" maxlength="60" .value=${f.name} placeholder=${c.origName} @input=${(e) => this._setForm({ name: e.target.value })} />
      </label>
      ${this._renderCalOwner(c)}
      <div class="field">
        <span class="flabel">Cor</span>
        ${colorPicker({ palette: PALETTE, value: color.id, rotulo: "Cor", onPick: (id) => this._setForm({ color: id }) })}
      </div>
      ${'' /* O campo Opções, com os dois no quadro recuado */}
      <div class="field" data-f="opcoes">
        <span class="flabel">Opções</span>
        <div class="opt-rows">
          <div class="row">
            <div class="grow"><div class="label">Mostrar na agenda</div><div class="hint">${c.canCreate ? (c.canUpdate ? "Cria e edita compromissos" : "Cria compromissos") : "Só leitura"} · <code>${c.id}</code></div></div>
            <label class="switch"><input type="checkbox" switch role="switch" .checked=${!f.hidden} @change=${(e) => this._setForm({ hidden: !e.target.checked })} aria-label="Mostrar na agenda" /><span class="track"></span></label>
          </div>
          <div class="row">
            <div class="grow"><div class="label">Já avisa no celular</div><div class="hint">Por outro aplicativo, como o do Google ou o do Outlook. O <b>Avisar antes</b> some deste calendário, para não avisar em dobro.</div></div>
            <label class="switch"><input type="checkbox" switch role="switch" .checked=${f.avisa === true} @change=${(e) => this._setForm({ avisa: e.target.checked })} aria-label="Já avisa no celular" /><span class="track"></span></label>
          </div>
          ${this._isAdmin() ? html`<button class="ha-row" @click=${() => this._openInHA(`/calendar?entity_id=${c.id}`)}>${icon("external-link")}Abrir na tela padrão do HA</button>` : nothing}
        </div>
      </div>
      <div class="sheet-actions">
        <button class="btn outline" @click=${() => this._setForm({ name: "", color: null, hidden: false })}>${icon("rotate-ccw")}Padrão</button>
        <button class="btn primary" @click=${() => this._saveCalSheet()}>${icon("check")}Salvar</button>
      </div>
    `;
  }

  /** De quem é o calendário (só nos que aceitam eventos novos): as pessoas, sem os pets, e Ninguém. */
  _renderCalOwner(c) {
    const peopleList = ((this._ix && this._ix().people) || []).filter((p) => !p.pet);
    if (!c.canCreate || !peopleList.length) return nothing;
    const f = this._form;
    const bt = (name, label, av) => html`<button class="pick person ${name ? "list" : ""} ${foldText(f.dono || "") === foldText(name) ? "on" : ""}" style=${personColor(this, name)} @click=${() => this._setForm({ dono: name })}><span class="avatar sm">${av}</span><span>${label}</span></button>`;
    return html`<div class="field cal-owner">
      <span class="flabel">De quem</span>
      <div class="chip-row">${peopleList.map((p) => bt(p.name, p.name, p.name.trim().charAt(0).toUpperCase()))}${bt("", "Ninguém", icon("users"))}</div>
    </div>`;
  }
};
