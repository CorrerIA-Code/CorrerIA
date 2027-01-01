// Adicionar: escrever, colar, falar, as fotos e a câmera, e o que a IA leu, para conferir. Mixed into <resolvia-panel>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { rejectedField } from "../shared/rejected-field.js";
import { renderEquipPicker } from "../shared/equip-picker.js";
import { splitLong } from "../../../rootfs/app/helpers/long-name.js";
import { F, has, colorVars, parseListText, why, taskOrItem, countOf } from "../helpers/util.js";
import { icon } from "../helpers/icon.js";
import { store } from "../core/keys.js";
import { SpeakBase } from "../shared/speak.js";
import { restOf, unread } from "../shared/unread.js";

const LAST_LIST_KEY = "resolvia.lastList";

export const AddScreen = (Base) => class extends SpeakBase(Base) {
  _renderVoiceStep(head) {
    const target = this._list(this._form.target);
    return this._renderVoiceBody(head("Falar"), {
      exemplo: html`<i>“Comprar pilhas, trocar a lâmpada da sala e ligar para o encanador”</i>`,
      vai: target ? html`<p class="voice-hint">Vai para <b>${target.name}</b>. Você troca a lista na revisão.</p>` : nothing,
    });
  }

  /** A lista de um item novo: a pedida, a última usada ou a primeira que aceita itens novos ("": nenhuma). */
  _listForNew(listId) {
    const requested = listId && this._list(listId);
    if (requested && has(requested.features, F.CREATE)) return listId;
    const candidates = this._visible().filter((l) => has(l.features, F.CREATE) && !l.unavailable);
    const last = store.get(LAST_LIST_KEY, null);
    const l = candidates.find((x) => x.id === last) || candidates[0];
    return l ? l.id : "";
  }

  _lastList(id) {
    store.set(LAST_LIST_KEY, id);
  }

  _openAdd(listId, extra = {}) {
    const target = this._listForNew(listId);
    if (!target) {
      // Sem nenhuma lista, o primeiro passo é criar uma (a janela aberta por outro app só avisa)
      if (!this._dialog && this._addList(this._view())) return this._newList();
      this._showToast("Nenhuma lista deixa adicionar nada");
      return;
    }
    this._openSheet("item", {
      mode: "add",
      listId: target,
      target,
      summary: "",
      description: "",
      date: null,
      time: null,
      ...this._repForm(null),
      room: null,
      // Também os cômodos, os pontos e os anexos contam na pergunta antes de fechar sem salvar (unsaved-changes.js)
      rooms: extra.room ? [extra.room] : [],
      equips: [],
      ext: null,
      points: 0,
      photos: [],
      passos: [],
      tempo: null,
      dono: null,
      folha: null,
      chegar: [],
      ...extra,
    });
    this._semLugar = undefined; // Quem ligou a localização agora já não aparece
    this._sheetsAtOpening();
    this.updateComplete.then(() => {
      const ta = this.renderRoot.querySelector(".sheet textarea");
      if (ta) ta.focus({ preventScroll: true }); // Sem pedir rolagem (a janela ainda está subindo)
    });
  }

  _canImport() {
    return this._aiOn() && !!(this.hass && this.hass.resolvia && this.hass.resolvia.extract);
  }

  _importTarget(listId) {
    const ok = (id) => {
      const l = id && this._list(id);
      return l && has(l.features, F.CREATE) && !l.unavailable ? id : null;
    };
    const candidates = this._visible().filter((l) => has(l.features, F.CREATE) && !l.unavailable);
    return ok(listId) || ok(store.get(LAST_LIST_KEY, null)) || (candidates[0] && candidates[0].id) || null;
  }

  /** start: "pick" | "text" | "photos" | "scan". Photos/scan open the file chooser right away. sub: aberta de dentro do
   *  Nova tarefa (o Voltar volta para ele). */
  _openImport(listId, start = "pick", sub = false, swap = false) {
    const target = this._importTarget(listId);
    if (!target) {
      this._showToast("Nenhuma lista deixa adicionar nada");
      return;
    }
    this._releaseImages();
    this._importToken = 0;
    this[sub ? "_openSubSheet" : "_openSheet"]("import", {
      target,
      step: start === "text" ? "text" : start === "voice" ? "voice" : "pick",
      rec: start === "voice" ? "starting" : "off",
      text: "",
      images: [],
      items: [],
      provider: null,
      error: null,
      note: null,
    }, swap);
    if (start === "photos") this._pickFiles("photos");
    if (start === "scan") this._openCamera();
    if (start === "text") this._focusSheetText();
    if (start === "voice") this.updateComplete.then(() => this._startVoice());
  }

  _focusSheetText() {
    this.updateComplete.then(() => {
      const ta = this.renderRoot.querySelector(".sheet textarea");
      if (ta) ta.focus({ preventScroll: true }); // Sem pedir rolagem (a janela ainda está subindo)
    });
  }

  async _runExtract({ text, images, appending = false }) {
    const token = (this._importToken = Date.now());
    const target = this._list(this._form.target);
    const live = () => token === this._importToken && this._sheet === "import";
    const keep = appending ? this._form.items || [] : [];
    const pending = appending ? this._form.rest : null;
    const merge = (found, lists = [], rooms = [], equips = []) => {
      const seen = new Set(keep.map((i) => i.text.trim().toLowerCase()));
      // the room of the equipment, when the AI gave the equipment but no room
      const roomOf = (eq, room) => room || (eq && this._roomsOn() && (this._equipOf(eq) || {}).comodo) || null;
      const fresh = found.map((t, k) => ({ text: t, on: true, list: lists[k] || null, room: roomOf(equips[k], rooms[k]), equip: equips[k] || null })).filter((it) => !seen.has(it.text.trim().toLowerCase()));
      return [...keep, ...fresh];
    };
    try {
      const res = await this.hass.resolvia.extract({
        text,
        images: images ? images.map(({ data, mime }) => ({ data, mime })) : undefined,
        list_name: target ? target.name : undefined,
        // the AI picks the list of each item among these
        lists: this._importTargets().map((l) => ({ id: l.id, name: l.name })),
      });
      if (!live()) return;
      this._setForm({ parou: null });
      const found = res.items || [];
      const rest = unread(pending, res.resto || "", res.fotos_resto && images ? images.slice(-res.fotos_resto) : []);
      if (!found.length && !rest) {
        const msg = text ? "Não encontrei nada para adicionar nessa mensagem." : "Não achei nada para adicionar nessa foto. Tente mais de perto e com boa luz.";
        if (appending) this._setForm({ step: "review", note: msg, rest: pending });
        else this._setForm({ step: text ? "text" : "pick", error: msg });
        return;
      }
      this._haptic("success");
      this._setForm({ step: "review", items: merge(found, res.lists || [], res.rooms || [], res.equips || []), provider: res.provider || null, note: rest ? `A IA parou no meio: ${restOf(rest)}.` : null, error: null, rest });
    } catch (err) {
      if (!live()) return;
      this._setForm({ parou: null });
      if (text) {
        const local = parseListText(text);
        if (local.length) {
          this._setForm({
            step: "review",
            items: merge(local),
            provider: "local",
            note: "A IA não respondeu, então separei por linhas e vírgulas.",
            rest: unread(pending, "", images || []),
          });
          return;
        }
      }
      const no = why(err, "A IA não respondeu. Tente de novo.");
      if (appending) this._setForm({ step: "review", note: no, rest: unread(pending, "", images || []) });
      else this._setForm({ step: text ? "text" : "pick", error: no });
    }
  }

  _readText() {
    const text = (this._form.text || "").trim();
    if (!text) {
      this._focusSheetText();
      return;
    }
    if (this._aiInfo().ready) {
      this._setForm({ step: "loading", error: null, note: null, loadingText: "Separando a lista com IA…" });
      this._runExtract({ text });
      return;
    }
    const items = parseListText(text);
    if (items.length) this._setForm({ step: "review", items: items.map((t) => ({ text: t, on: true })), provider: "local", error: null });
    else this._setForm({ error: "Não encontrei nada para adicionar nesse texto." });
  }

  /** O fim da mensagem e as fotos que a IA não chegou a ler: o que vier se junta ao que já está na revisão. */
  _readRest() {
    const { rest, note } = this._form;
    const { text, images } = rest;
    this._setForm({ step: "loading", note: null, rest: null, parou: { rest, note }, prevStep: "review", loadingText: "Lendo o resto…" }); // parou: o Cancelar devolve
    return this._runExtract({ text, images: images.length ? images : undefined, appending: true });
  }

  _setImportItem(i, changes) {
    const items = this._form.items.slice();
    items[i] = { ...items[i], ...changes };
    this._setForm({ items });
  }

  /**
   * Abre (ou fecha) a escolha do equipamento de uma linha, uma por vez. A própria linha guarda que está aberta (choosing): pelo lugar dela na lista,
   * apagar uma de cima passava a escolha, e o equipamento, para a seguinte.
   */
  _choosesEquip(i) {
    this._setForm({ items: this._form.items.map((it, j) => ({ ...it, choosing: j === i && !it.choosing })), eqQ: "", eqMore: false });
  }

  /** The lists an import can go to: the ones that take new items (and the one already picked). */
  _importTargets() {
    const f = this._form || {};
    return this._L.filter((l) => has(l.features, F.CREATE) && !l.unavailable && (!l.hidden || l.id === f.target));
  }

  /** The list of an item under review: its own (picked by the AI or by hand), else the one of all. */
  _importListOf(it) {
    const ok = this._importTargets();
    return (it.list && ok.some((l) => l.id === it.list) && it.list) || this._form.target;
  }

  /**
   * Fotos e mensagens: Colar mensagem, Escolher fotos ou PDF and Digitalizar com IA (what the app reads to make the items), without notes that only
   * take room. One title, and the same buttons as the other choices (they were dashed tiles with the icon on top and a second title).
   */
  _renderImportTiles(run, { label = true } = {}) {
    const ai = this._aiInfo();
    const bt = (key, ic, text, off = false, note = "") => html`<button type="button" class="pick ${note ? "no-cam" : ""}" ?disabled=${off} @click=${run[key]}>${icon(ic)}<span>${text}${note ? html`<small>${note}</small>` : nothing}</span></button>`;
    return html`<div class="field imp-field">
        ${label ? html`<span class="flabel">${icon("sparkles", "lbl-ic")}Fotos e mensagens</span>` : nothing}
        <div class="chip-row grid imp-acts">
          ${bt("text", "clipboard-paste", "Colar mensagem")}
          ${bt("photos", "image", "Escolher fotos ou PDF", !ai.images)}
          ${bt("scan", "scan-text", "Digitalizar com\u00a0IA", !ai.images, this._camOk() ? "" : "Precisa de endereço seguro")}
        </div>
      </div>
      ${ai.ready ? nothing : html`<div class="ai-box">${icon("scan-text")}<span>Cada linha ou vírgula vira ${taskOrItem(this._list(this._form.target), "uma tarefa", "um item")}.${label ? " Para ler fotos, configure a IA em Mais › Configurações › Integrações." : ""}</span></div>`}`;
  }

  _renderImportSheet() {
    const f = this._form;
    const ai = this._aiInfo();
    const head = (title, back) => html`<div class="sheet-head">
      ${back ? html`<button class="icon-btn back" @click=${back} aria-label="Voltar">${icon("chevron-left")}</button>` : nothing}
      <h3 class="display">${icon({ Falar: "mic", "Lendo…": "scan-text", "Revisar a lista": "list-checks" }[title] || "list-plus", "sh-ic")}${title}</h3>
      <button class="icon-btn" tabindex="-1" @click=${() => this._requestClose()} aria-label="Fechar">${icon("x")}</button>
    </div>`;
    const toPick = () => {
      this._importToken = 0;
      // Aberta da Nova tarefa, a seta volta para ele (os mesmos botões já estão lá); Com o passo, pelo Voltar
      if (this._parentSheet) return this._requestClose();
      if (this._step && history.state && history.state.rvStep) return history.go(history.state.rvOver ? -2 : -1);
      this._setForm({ step: "pick", error: null, note: null });
    };
    const error = f.error ? html`<div class="imp-error">${icon("circle-alert")}<span>${f.error}</span></div>` : nothing;
    const thumbs = f.images && f.images.length ? html`<div class="thumbs">${f.images.map((img) => (img.pdf ? html`<span class="thumb-pdf" title=${img.nome || "PDF"}>${icon("file-text")}</span>` : html`<img src=${img.url} alt="" width="72" height="72" decoding="async" />`))}</div>` : nothing;

    if (f.step === "voice") return this._renderVoiceStep(head);
    if (f.step === "text") {
      return html`
        ${head(f.heard ? "O que você disse" : "Colar mensagem", toPick)}
        <label class="field">
          <span class="flabel">${icon("message-square-text", "lbl-ic")}Mensagem</span>
          <textarea rows="7" .value=${f.text} placeholder="Cole aqui a mensagem do WhatsApp, e-mail ou anotação…" @input=${(e) => this._setForm({ text: e.target.value, error: null })}></textarea>
        </label>
        ${ai.ready ? nothing : html`<p class="sheet-note">Sem IA configurada: separo por linhas, vírgulas e “e”.</p>`}
        ${error}
        <div class="sheet-actions">
          ${this._clipOk() ? html`<button class="btn outline" @click=${() => this._pasteClipboard()}>${icon("clipboard-paste")}Colar</button>` : nothing}
          <button class="btn primary" ?disabled=${!(f.text || "").trim()} @click=${() => this._readText()}>${icon(ai.ready ? "sparkles" : "list-checks")}${taskOrItem(this._list(f.target), "Separar tarefas", "Separar itens")}</button>
        </div>
      `;
    }

    if (f.step === "loading") {
      return html`
        ${head("Lendo…")}
        ${thumbs}
        <div class="imp-loading">
          <span class="spin">${icon("loader-circle")}</span>
          <span>${f.loadingText || "Lendo…"}</span>
        </div>
        <div class="sheet-actions"><button class="btn outline" @click=${() => (f.prevStep === "review" ? ((this._importToken = 0), this._setForm({ step: "review", ...f.parou, parou: null })) : toPick())}>${icon("x")}Cancelar</button></div>
      `;
    }

    if (f.step === "review") {
      this._list(f.target);
      const chosen = f.items.filter((i) => i.on && i.text.trim()).length;
      const targets = this._importTargets();
      const many = targets.length > 1;
      const dests = new Set(f.items.filter((i) => i.on && i.text.trim()).map((i) => this._importListOf(i)));
      return html`
        ${head("Revisar a lista", toPick)}
        ${thumbs}
        ${f.heard ? html`<p class="heard">${icon("mic")}<span>“${f.heard}”</span></p>` : nothing}
        <p class="sheet-note top">${countOf(f.items.map((i) => this._list(this._importListOf(i))), f.items.length, "encontrado")}.</p>
        ${f.note ? html`<div class="imp-error soft">${icon("sparkles")}<span>${f.note}</span></div>` : nothing}
        ${f.rest ? html`<button type="button" class="btn outline imp-rest" @click=${() => this._readRest()}>${icon("scan-text")}Ler o resto</button>` : nothing}
        <div class="imp-list">
          ${f.items.map(
            (it, i) => {
              const dest = this._list(this._importListOf(it));
              return html`<div class="imp-row ${it.on ? "" : "off"} ${many || this._roomsOn() || this._equipsOn() ? "has-dest" : ""} ${splitLong(it.text).rest ? "is-long" : ""}">
              <button class="check ${it.on ? "on" : ""}" role="checkbox" aria-checked=${it.on ? "true" : "false"} aria-label="Incluir" @click=${() => this._setImportItem(i, { on: !it.on })}>${icon("check")}</button>
              <textarea class="imp-text" rows="1" data-size="off" .value=${it.text} placeholder=${taskOrItem(dest, "Nova tarefa", "Novo item")} aria-label=${taskOrItem(dest, "Tarefa", "Item")} @keydown=${(e) => e.key === "Enter" && !e.shiftKey && !e.isComposing && e.keyCode !== 229 && e.preventDefault()} @input=${(e) => this._setImportItem(i, { text: e.target.value })}></textarea>
              <button class="icon-btn mini" aria-label=${taskOrItem(dest, "Tirar tarefa", "Tirar item")} @click=${() => this._setForm({ items: f.items.filter((_, j) => j !== i) })}>${icon("x")}</button>
              ${splitLong(it.text).rest ? html`<p class="field-hint imp-long">${icon("notebook-pen")}<span>O nome vai até “…${splitLong(it.text).name.slice(-24).trimStart()}”. O resto fica nas Observações.</span></p>` : nothing}
              ${many || this._roomsOn() || this._equipsOn()
                ? html`<div class="imp-chips">
              ${many && dest
                ? html`<label class="imp-dest" style=${colorVars(dest.color, this._dark)}>
                    <span class="dot"></span><span class="dname">${dest.name}</span>${icon("chevron-down")}
                    <select aria-label="Lista de ${it.text}" @change=${(e) => this._setImportItem(i, { list: e.target.value })}>
                      ${targets.map((t) => html`<option value=${t.id} ?selected=${t.id === dest.id}>${t.name}</option>`)}
                    </select>
                  </label>`
                : nothing}
              ${this._roomsOn()
                ? html`<label class="imp-dest imp-room ${it.room ? "" : "none"}" style=${this._roomColor(it.room)}>
                    ${icon(this._roomIc(it.room))}<span class="dname">${it.room === "*" ? "Todos os cômodos" : it.room ? this._roomName(it.room) || "" : "Cômodo"}</span>${icon("chevron-down")}
                    <select aria-label="Cômodo de ${it.text}" @change=${(e) => this._setImportItem(i, { room: e.target.value || null })}>
                      <option value="" ?selected=${!it.room}>Nenhum</option>
                      ${this._houseRooms().length > 1 ? html`<option value="*" ?selected=${it.room === "*"}>Todos os cômodos</option>` : nothing}
                      ${this._houseRooms().map((c) => html`<option value=${c.id} ?selected=${c.id === it.room}>${c.nome}</option>`)}
                    </select>
                  </label>`
                : nothing}
              ${this._equipsOn()
                ? html`<button type="button" class="imp-dest imp-room imp-equip ${it.equip ? "" : "none"} ${it.choosing ? "open" : ""}" aria-expanded=${it.choosing ? "true" : "false"} aria-label="Equipamento de ${it.text}" @click=${() => this._choosesEquip(i)}>
                    ${icon("package")}<span class="dname">${it.equip ? (this._equipOf(it.equip) || {}).nome || "" : "Equipamento"}</span>${icon("chevron-down")}
                  </button>`
                : nothing}
                  </div>`
                : nothing}
              ${it.choosing && this._equipsOn()
                ? html`<div class="imp-eq">${renderEquipPicker({
                    lit: { html, nothing },
                    icon,
                    items: this._equipItems(),
                    roomField: this._roomsOn(),
                    room: this._roomsOn() && it.room !== "*" ? it.room : null,
                    roomName: this._roomsOn() && it.room && it.room !== "*" ? this._roomName(it.room) || "" : "",
                    value: null,
                    query: f.eqQ || "",
                    more: !!f.eqMore,
                    autofocus: true,
                    onQuery: (q) => this._setForm({ eqQ: q, eqMore: false }),
                    onMore: () => this._setForm({ eqMore: true }),
                    onPick: (id) => {
                      const e = this._equipOf(id);
                      const room = e && e.comodo && this._roomsOn() && this._roomList().some((c) => c.id === e.comodo) ? e.comodo : it.room;
                      this._setImportItem(i, { equip: id, room, choosing: false });
                    },
                  })}
                  ${it.equip ? html`<button type="button" class="eq-more" @click=${() => this._setImportItem(i, { equip: null, choosing: false })}>${icon("x")}Sem equipamento</button>` : nothing}
                </div>`
                : nothing}
            </div>`;
            },
          )}
          <button class="pick ghost add-row" @click=${() => {
            this._setForm({ items: [...f.items, { text: "", on: true }] });
            // No computador, o foco vai para ela; no celular, nunca (abriria o teclado)
            this.updateComplete.then(() => rejectedField([...this.renderRoot.querySelectorAll(".imp-row .imp-text")].at(-1)));
          }}>${icon("plus")}<span>Adicionar linha</span></button>
        </div>
        ${ai.images
          ? html`<div class="more-photos">
              <button class="pick" @click=${() => this._pickFiles("photos")}>${icon("images")}<span>Mais fotos</span></button>
              <button class="pick" @click=${() => this._openCamera()}>${icon("scan-text")}<span>Digitalizar mais</span></button>
            </div>`
          : nothing}
        ${many
          ? html`<div class="field">
              <span class="flabel">${icon("list-todo", "lbl-ic")}Todos em</span>
              <div class="chip-row grid">
                ${targets.map((t) => html`<button class="pick list ${dests.size === 1 && dests.has(t.id) ? "on" : ""}" style=${colorVars(t.color, this._dark)} @click=${() => this._setForm({ target: t.id, items: f.items.map((it) => ({ ...it, list: t.id })) })}><span class="dot"></span><span>${t.name}</span></button>`)}
              </div>
            </div>`
          : nothing}
        ${this._noticeSave(f)}
        <div class="sheet-actions">
          ${this._parentSheet ? nothing : html`<button class="btn outline other" ?disabled=${!chosen || !!f.busy} @click=${() => this._importAdd(true)}>${this._icSave(f, "outro", "plus")}Adicionar e abrir outro</button>`}
          <button class="btn primary" ?disabled=${!chosen || !!f.busy} @click=${() => this._importAdd()}>
            ${this._icSave(f, "salvar", "plus")}${chosen ? `Adicionar ${countOf([...dests].map((id) => this._list(id)), chosen)}` : "Nada marcado"}${chosen && dests.size > 1 ? ` em ${dests.size} listas` : ""}
          </button>
        </div>
      `;
    }

    // pick
    return html`
      ${head("Importar uma lista")}
      ${this._renderImportTiles(
        {
          text: () => (this._stepEnter(), this._setForm({ step: "text", error: null }), this._focusSheetText()),
          photos: () => this._pickFiles("photos"),
          scan: () => this._openCamera(),
        },
        { label: false },
      )}
      ${!ai.images
        ? html`<div class="imp-error soft">${icon("sparkles")}<span>${ai.reason || "Para ler fotos, escolha uma IA que entenda imagens em Mais › Configurações › Integrações."}
            <button class="text-btn inline" @click=${() => this._goAiSettings()}>${icon("sparkles")}Ver IA</button></span></div>`
        : nothing}
      ${error}
    `;
  }
};
