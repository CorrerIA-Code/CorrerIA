// Uma lista aberta: os itens, os grupos e as seções por prazo. Mixed into <resolvia-panel>.
import { html, nothing, repeat } from "../../vendor/lit-all.min.js";
import { closedTop } from "../shared/search.js";
import { label } from "../../../rootfs/app/services/repeat-types.js";
import { stripMark } from "./points.js";
import { DUE_GROUPS } from "./suggest.js";
import { F, has, colorVars, fold, plural, clip, dueInfo, splitLinks, keyOf, isDone, hasOrder, brands, fromNet, taskOrItem, countOf } from "../helpers/util.js";
import { icon } from "../helpers/icon.js";
import { hasHA } from "../shared/basics.js";
import { store } from "../core/keys.js";

// Agrupar por dentro de uma lista (a escolha vale para todas as listas; o bloco e os grupos fechados também ficam)
const LIST_GROUP_KEY = "resolvia-lista-agrupar";
const LIST_GROUP_CLOSED_KEY = "resolvia-lista-agrupar-fechado";
const LIST_GROUPS_KEY = "resolvia-lista-grupos";

export const ListScreen = (Base) => class extends Base {
  // ------------------------------------------------------------ actions

  /** false: não deu (a lista não deixa, ou o Home Assistant recusou). */
  async _toggle(list, item) {
    if (!has(list.features, F.UPDATE)) return false;
    const key = keyOf(item);
    const completing = !isDone(item);
    const status = completing ? "completed" : "needs_action";
    this._haptic(completing ? "success" : "light");
    if (completing) {
      clearTimeout(this._recent.get(key));
      this._recent.set(
        key,
        setTimeout(() => {
          this._recent.delete(key);
          this.requestUpdate();
        }, 950),
      );
    } else {
      clearTimeout(this._recent.get(key));
      this._recent.delete(key);
    }
    // Sem conexão, a marca fica guardada no aparelho e vai quando ela voltar (offline-queue.js)
    const before = this._removeMark(list.id, key);
    this._patchItem(list.id, key, { status });
    if (this._noSignal() && this._markInQueue(list, item, status, before)) return true;
    let didStore = false;
    const ok = await this._call("update_item", { item: key, status }, list.id, (err) => (didStore = fromNet(err) && this._markInQueue(list, item, status, before, err.code === "timeout")));
    if (didStore) return true;
    if (!ok) {
      this._patchItem(list.id, key, { status: item.status });
      return false;
    }
    // os pontos de agora (a IA do CorrerIA pode ter posto ou tirado depois de a tela abrir): com os de antes, a tarefa
    // que ganhou pontos pela IA era concluída sem eles; sem resposta, os de antes
    const ptsBefore = this._pts;
    await this._loadPoints();
    if (!this._pts) this._pts = ptsBefore;
    const points = this._pointsOf(list.id, item.summary, item.uid);
    const mirrored = this._mirrored(list.id, item.uid);
    if (completing) {
      const rule = this._ruleFor(list.id, item);
      const back = rule ? ` · ${this._restoreText(rule, item)}` : "";
      const undo = {
        label: "Desfazer",
        run: async () => {
          this._patchItem(list.id, key, { status: "needs_action" });
          if (!(await this._call("update_item", { item: key, status: "needs_action" }, list.id, true))) return this._patchItem(list.id, key, { status });
          if (points || mirrored) this._takePoints(list, item);
        },
      };
      if (points) this._givePoints(list, item, `Concluído: ${clip(item.summary, 18)}`, undo);
      else this._showToast(`Concluído: ${clip(item.summary, rule ? 22 : 30)}${back}${mirrored ? " · volta com a próxima data" : ""}`, undo);
      this._askRepair(list, item, rule);
    } else if (points || mirrored) this._takePoints(list, item);
    return true;
  }

  _confirmClearDone(list) {
    this._openSheet("confirm", {
      title: "Limpar concluídos?",
      text: `${countOf(list, list.done, "concluído")} ${list.done === 1 ? "vai" : "vão"} ser ${taskOrItem(list, "apagada", "apagado")}${list.done === 1 ? "" : "s"} de “${list.name}”.`,
      label: "Limpar",
      run: async () => {
        this._closeSheet();
        this._haptic("warning");
        if (await this._call("remove_completed_items", {}, list.id)) this._showToast("Concluídos apagados");
      },
    });
  }

  // ---------- list detail

  _renderList(id) {
    const l = this._list(id);
    if (!l) {
      return html`<section class="page">
        <div class="panel">
          <div class="empty">
            <div class="emoji-icon">${icon("circle-alert")}</div>
            <h3>Lista não encontrada</h3>
            <p>A lista pode ter sido apagada ou renomeada${hasHA() ? " no Home Assistant" : ""}.</p>
          </div>
        </div>
        <button class="btn outline" style="width:100%" @click=${() => this._go("", true)}>${icon("house")}Voltar ao Agora</button>
      </section>`;
    }
    const canCreate = has(l.features, F.CREATE) && !l.unavailable;
    const canUpdate = has(l.features, F.UPDATE);
    const canMove = has(l.features, F.MOVE);
    const canDelete = has(l.features, F.DELETE);
    // O campo no alto filtra os itens pelo nome e pelas notas
    const items = l.items ? l.items.filter((i) => this._matches("itens", i.summary, stripMark(i.description || ""))) : l.items;
    // Selecionando, a mesma tela, com os grupos e as etiquetas, como em Tarefas
    const sel = this._selOn(id) && !!l.items && l.items.some((i) => !isDone(i));
    const pending = items ? items.filter((i) => !isDone(i) || (!sel && this._recent.has(keyOf(i)))) : [];
    const done = items && !sel ? items.filter((i) => isDone(i) && !this._recent.has(keyOf(i))) : [];
    const total = l.items ? l.items.length : 0;
    const doneOpen = this._doneOpen[id] !== undefined ? this._doneOpen[id] : this._app("show_done", false);
    const color = colorVars(l.color, this._dark);
    const drags = canMove && canUpdate && !this._searching("itens");
    const row = (i, inOrder = true) =>
      sel
        ? this._renderItem(l, i, { selecting: true, selected: this._sel.keys.has(keyOf(i)), locked: this._bulkLocked(l, i) })
        : this._renderItem(l, i, { draggable: drags && inOrder && !isDone(i), selectable: canDelete && !isDone(i) && !this._bulkLocked(l, i) });
    const queue = sel ? nothing : this._renderQueue(id); // O que espera a conexão
    const fold = () => (sel ? nothing : this._foldAll(".grp-h, .queue > .more-head", false, 1));

    return html`
      <section class="page ${sel ? "selecting-page" : ""}">
        <header class="brand-head list-brand">${this._renderBrandRow(((this.hass.user && this.hass.user.name) || "").trim().split(/\s+/)[0], l.id)}</header>
        <div class="detail-head">
          <button class="icon-btn" @click=${() => this._back()} aria-label="Voltar">${icon("chevron-left")}</button>
          ${l.icon ? html`<span class="more-ic page-ic" style=${color} aria-hidden="true">${icon(l.icon)}</span>` : nothing}
          <div class="dh-text">
            ${/* Sem o nome do HA em cima */ ""}
            <h1 class="display">${l.name}</h1>
          </div>
        </div>
        ${/* Só a linha, que aqui é a barra do que já foi resolvido */ ""}
        <div class="progress" role="img" style=${color} aria-label=${total ? `${l.done} de ${total} concluídos` : taskOrItem(l, "Nenhuma tarefa", "Nenhum item")}>
          <span class="bar"><i style="width:${total ? Math.round((l.done / total) * 100) : 0}%"></i></span>
        </div>
        ${/* A busca embaixo do progresso; o item novo pelo Adicionar do meio, que nesta tela é desta lista */ ""}
        ${/* O Abrir tudo e o Fechar tudo dos grupos e dos concluídos saem da linha da busca e vão para a linha da contagem, como no Buscar; já com um grupo */ ""}
        ${/* Com a busca, o Abrir tudo e o Fechar tudo ficam à direita dela; sem a busca (um item só), na linha da contagem */ ""}
        ${l.items && l.items.length > 1 ? this._searchField("itens", taskOrItem(l, "Procurar tarefa", "Procurar item"), !!items && !items.length, fold()) : nothing}
        ${queue}
        ${l.unavailable
          ? html`<div class="panel"><div class="empty"><div class="emoji-icon">${icon("circle-alert")}</div><h3>Lista indisponível</h3><p>O Home Assistant não está conseguindo falar com a integração desta lista agora. Confira a integração em Configurações › Dispositivos e serviços do Home Assistant.</p></div></div>`
          : !items
            ? html`<div class="panel">${[70, 52, 84].map((w) => html`<div class="skeleton" style="width:${w}%"></div>`)}</div>`
            : pending.length
              ? html`${this._renderListGroupBy(l, pending)}
                  ${sel
                    ? this._renderSelHead(this._sel.keys, pending.filter((i) => !this._bulkLocked(l, i)).map(keyOf), (keys) => (this._sel = { ...this._sel, keys }), () => this._endSelect())
                    : html`<div class="result-head">
                    <p class="page-sub">${plural(pending.filter((i) => !isDone(i)).length, "pendente", "pendentes")}</p>
                    ${l.items && l.items.length > 1 ? nothing : fold()}
                    ${canDelete ? html`<button class="text-btn" @click=${() => this._startSelect(l)}>${icon("list-checks")}Selecionar</button>` : nothing}
                  </div>`}${this._listGroupNow(pending)
                  ? this._renderListGroups(l, pending, row)
                  : html`<div class="panel items" data-results>${repeat(pending, keyOf, (i) => row(i, hasOrder(pending)))}</div>`}
                  ${sel
                    ? html`<div class="sel-bar ${["two-cols", "three-cols", "two-cols four-cols"][Number(canDelete) + Number(this._splitOn())]}">
                        ${canDelete ? this._renderSelDelete() : nothing}
                        <button class="btn outline" ?disabled=${!this._bulkRows().length} @click=${() => this._openSheet("move", { listId: l.id })}>${icon("arrow-right-left")}Mover</button>
                        ${this._renderSelSplit()}
                        ${this._renderSelUpdate()}
                      </div>`
                    : nothing}`
              : this._searching("itens") || (!total && queue !== nothing)
                ? nothing
                : html`<div class="panel">
                  <div class="empty">
                    ${total
                      ? html`<div class="big-stamp">RESOLVIDO</div>
                          <h3>Nada pendente</h3>`
                      : html`<div class="emoji-icon">${icon(l.icon)}</div>
                          <h3>Lista vazia</h3>
                          <p>${canCreate ? taskOrItem(l, "Toque em Adicionar para pôr a primeira tarefa.", "Toque em Adicionar para pôr o primeiro item.") : taskOrItem(l, "Esta lista não aceita tarefas novas por aqui.", "Esta lista não aceita itens novos por aqui.")}</p>`}
                  </div>
                </div>`}
        ${/* Os Concluídos são o último grupo, com o Limpar no fim dele, aberto */ ""}
        ${done.length
          ? html`<div class="panel items search-list list-grp completed-list" data-results data-group="feitos">
              <button type="button" class="grp-h" tabindex="-1" aria-expanded=${doneOpen ? "true" : "false"} @click=${() => {
                this._haptic("light");
                this._doneOpen = { ...this._doneOpen, [id]: !doneOpen };
              }}><span class="tile">${icon("circle-check")}</span><span class="grp-t"><b>Concluídos</b><span class="grp-n">${countOf(l, done.length)}</span></span></button>
              ${doneOpen
                ? html`${repeat(done, keyOf, (i) => this._renderItem(l, i))}
                    ${canDelete ? html`<button class="btn outline danger clear" @click=${() => this._confirmClearDone(l)}>${icon("trash")}Limpar</button>` : nothing}`
                : nothing}
            </div>`
          : nothing}
        ${!canUpdate && items && items.length
          ? html`<p class="foot">Esta lista é só leitura: o Home Assistant não deixa editar o que está nela.</p>`
          : nothing}
      </section>
    `;
  }

  // ---------- Agrupar por dentro de uma lista: Prazo, Cômodo (com Usar cômodos) e Quem faz (com Serviços externos); o mesmo bloco do Buscar. Sem o
  // Nenhum; arrastar vale dentro de um grupo que segue a ordem da lista (Cômodo, Quem faz e o Sem prazo)

  _listGroupOps() {
    return [
      ...(this._dueOn() ? [["prazo", "Prazo", "calendar-days"]] : []),
      ...(this._rooms && this._rooms.encontrado && this._roomsOn() ? [["comodo", "Cômodo", "door-open"]] : []),
      ...(this._extOn() ? [["quem", "Quem faz", "hard-hat"]] : []),
    ];
  }

  /** The grouping chosen for the lists (Prazo to begin with); "" with a single item (no groups). */
  _listGroupNow(rows = null) {
    if (rows && !rows.length) return "";
    const ops = this._listGroupOps();
    if (!ops.length) return ""; // Sem o Controlar prazos e sem os outros: a lista sem grupos, na ordem dela
    const v = store.get(LIST_GROUP_KEY, "prazo") || "prazo";
    return ops.some(([k]) => k === v) ? v : ops[0][0];
  }

  _renderListGroupBy(l, rows) {
    const ops = this._listGroupOps();
    // Com uma escolha só, sem o bloco (os grupos ficam)
    if (!rows.length || ops.length < 2) return nothing;
    const cur = this._listGroupNow(rows);
    const shut = closedTop(store.get(LIST_GROUP_CLOSED_KEY));
    const name = (ops.find(([k]) => k === cur) || ops[0])[1];
    const pick = (k) => {
      this._haptic("light");
      store.set(LIST_GROUP_KEY, k);
      this.requestUpdate();
    };
    // Num cartão (.panel.upper-list), como o Filtros e o Agrupar por do Buscar
    return html`<div class="panel upper-list"><button type="button" class="filters-label grouping-l" id="list-grouping" tabindex="-1" aria-expanded=${shut ? "false" : "true"} @click=${() => {
        this._haptic("light");
        store.set(LIST_GROUP_CLOSED_KEY, !shut);
        this.requestUpdate();
      }}>${icon("layers", "lbl-ic")}Agrupar por${shut ? html`<span class="filters-val">· ${name}</span>` : nothing}</button>
      <div class="include ${shut ? "shut" : ""}">
        <div class="seg grouping-seg" role="radiogroup" aria-labelledby="list-grouping" style="--n:${ops.length}">
          ${ops.map(([k, n, ic]) => html`<button type="button" class=${cur === k ? "on" : ""} role="radio" aria-checked=${cur === k ? "true" : "false"} @click=${() => pick(k)}>${icon(ic)}<span>${n}</span></button>`)}
        </div>
      </div></div>`;
  }

  /** The items of a list in groups: [{id, name, icon, rows}], in order (the sooner first inside Prazo). */
  _listGroups(l, rows, how) {
    const by = new Map();
    const put = (id, row) => (by.has(id) ? by.get(id) : by.set(id, []).get(id)).push(row);
    if (how === "prazo") {
      const now = new Date();
      for (const i of rows) {
        const d = l.noDue ? null : dueInfo(i.due, now); // Como no _byDue
        put(d ? DUE_GROUPS.find((g) => g.test(d)).id : "none", { i, at: d ? d.at.getTime() : 0 });
      }
      const all = [...DUE_GROUPS.map((g) => [g.id, g.title, g.icon]), ["none", "Sem prazo", "calendar-off"]];
      return all.filter(([id]) => by.has(id)).map(([id, name, ic]) => ({ id: `prazo:${id}`, name, icon: ic, rows: by.get(id).sort((a, b) => a.at - b.at).map((x) => x.i) }));
    }
    if (how === "comodo") {
      for (const i of rows) put(this._roomIdOf(l.id, i.summary) || "", i);
      const order = this._roomList().map((c) => c.id).filter((id) => by.has(id));
      return [...order.map((id) => ({ id: `comodo:${id}`, name: this._roomName(id), icon: this._roomIc(id), tile: this._roomColor(id), rows: by.get(id) })), ...(by.has("") ? [{ id: "comodo:", name: "Sem cômodo", icon: "ban", rows: by.get("") }] : [])];
    }
    const names = new Map();
    for (const i of rows) {
      const e = this._externalOf(l.id, i.summary);
      const k = !e ? "casa" : e === true ? "ext" : `ext:${fold(e)}`;
      if (typeof e === "string" && !names.has(k)) names.set(k, e);
      put(k, i);
    }
    const named = [...names.entries()].sort((a, b) => a[1].localeCompare(b[1], "pt-BR"));
    return [
      ...(by.has("casa") ? [{ id: "quem:casa", name: "Nós mesmos", icon: "house", rows: by.get("casa") }] : []),
      ...named.map(([k, n]) => ({ id: `quem:${k}`, name: n, icon: "hard-hat", rows: by.get(k) })),
      ...(by.has("ext") ? [{ id: "quem:ext", name: "Serviço externo", icon: "hard-hat", rows: by.get("ext") }] : []),
    ];
  }

  /** The groups of a list: each a card with the icon, the name and how many, folding by its title (kept on the device). */
  _renderListGroups(l, rows, row) {
    const shut = new Set(store.get(LIST_GROUPS_KEY, []) || []);
    const how = this._listGroupNow(rows);
    return this._listGroups(l, rows, how).map((g) => {
      // the order inside a group is the list's (and so it can be dragged), but by Prazo the sooner comes first
      const inOrder = (how !== "prazo" || g.id === "prazo:none") && hasOrder(g.rows);
      const id = `${l.id}|${g.id}`;
      const off = shut.has(id);
      return html`<div class="panel items search-list list-grp" data-results data-group=${g.id}>
        <button type="button" class="grp-h" tabindex="-1" aria-expanded=${off ? "false" : "true"} @click=${() => {
          this._haptic("light");
          off ? shut.delete(id) : shut.add(id);
          store.set(LIST_GROUPS_KEY, [...shut]);
          this.requestUpdate();
        }}><span class="tile" style=${g.tile || ""}>${icon(g.icon)}</span><span class="grp-t"><b>${g.name}</b><span class="grp-n">${countOf(l, g.rows.length)}</span></span></button>
        ${off ? nothing : repeat(g.rows, keyOf, (i) => row(i, inOrder))}
      </div>`;
    });
  }

  _renderText(text, query) {
    return splitLinks(text).map((sec) =>
      sec.url
        ? html`<a class="lnk" href=${sec.url} target="_blank" rel="noopener noreferrer" @click=${(e) => e.stopPropagation()} title=${sec.url}>${icon(sec.icon)}<span>${sec.label}</span></a>`
        : this._highlight(sec.text, query),
    );
  }

  _highlight(text, query) {
    const where = query ? brands(text, query) : [];
    if (!where.length) return text;
    const out = [];
    let from = 0;
    for (const [src, until] of where) {
      if (src > from) out.push(text.slice(from, src));
      out.push(html`<mark>${text.slice(src, until)}</mark>`);
      from = until;
    }
    if (from < text.length) out.push(text.slice(from));
    return out;
  }

  /** Enter e Espaço no que é botão sem ser <button> (o nome da tarefa, que pode ter um link dentro; a linha do Selecionar). */
  _key(e, fn) {
    if (e.target !== e.currentTarget || (e.key !== "Enter" && e.key !== " ")) return;
    e.preventDefault();
    e.stopPropagation();
    fn();
  }

  _renderItem(l, item, opts = {}) {
    const done = isDone(item);
    // Sem o Controlar prazos, a data não aparece em lugar nenhum (antes, uma etiqueta cinza «só informação»)
    const due = !done && this._dueOn() && dueInfo(item.due);
    const canUpdate = has(l.features, F.UPDATE);
    const rule = this._ruleFor(l.id, item);
    const rep = rule
      ? done && rule.reopen_at
        ? html`<span class="tag rep">${icon("repeat")}${this._returnOf(rule)}</span>`
        : html`<span class="tag rep">${icon("repeat")}${label(rule)}</span>`
      : nothing;
    const tags =
      due || opts.showList || rule || (this._splitOn() && this._taskOwner(l.id, item.summary)) || (this._sheetsOn() && this._stored("folhas", l.id, item.summary)) || this._roomIdOf(l.id, item.summary) || this._equipIdOf(l.id, item.summary) || this._externalOf(l.id, item.summary) || this._photosOf(l.id, item.summary).length || this._arriveOf(l.id, item.summary).length || this._stepsOf(l.id, item.summary).length
        ? html`<div class="chips">
            ${opts.showList ? html`<span class="tag list">${l.icon ? icon(l.icon) : nothing}${l.name}</span>` : nothing}
            ${this._renderOwnerTag(l.id, item)} ${this._renderExternalTag(l.id, item)} ${this._renderRoomTag(l.id, item)} ${this._renderEquipTag(l.id, item)} ${this._renderArriveTag(l.id, item)} ${this._renderPhotoTag(l.id, item)} ${this._renderStepsTag(l.id, item)}${opts.selecting || done ? nothing : this._renderHow(this._stored("folhas", l.id, item.summary))}
            ${due
              ? l.noDue
                ? html`<span class="tag info" title=${l.canDue ? "Prazos desligados: a data é só informação" : "Data da integração, não é prazo"}>${icon("clock-fading")}${due.text}</span>`
                : html`<span class="tag ${due.tone === "late" ? "late" : due.tone === "today" ? "today" : ""}">${icon(due.time ? "clock" : "calendar")}${due.text}</span>`
              : nothing}
            ${rep}
          </div>`
        : nothing;
    if (opts.selecting) {
      const on = !!opts.selected;
      const brand = () => (opts.locked ? this._showToast(opts.locked) : opts.onToggle ? opts.onToggle() : this._toggleSel(item));
      return html`
        <div class="item selecting ${on ? "picked" : ""} ${opts.locked ? "locked" : ""}" data-resultado data-key=${keyOf(item)} style=${opts.showList ? colorVars(l.color, this._dark) : ""} title=${opts.locked || ""}
          role="checkbox" tabindex="0" aria-checked=${on ? "true" : "false"} aria-disabled=${opts.locked ? "true" : "false"} aria-label="Selecionar ${item.summary || ""}"
          @click=${brand} @keydown=${(e) => this._key(e, brand)}>
          <span class="sel-mark ${on ? "on" : ""}" aria-hidden="true">${icon(opts.locked ? "lock" : "check")}</span>
          <div class="it-body">
            ${/* A mesma linha de antes (as notas, sem o link, e todas as etiquetas), só com a marca no lugar do círculo */ ""}
            <div class="it-text">${item.summary || ""}</div>
            ${stripMark(item.description) ? html`<div class="it-desc">${stripMark(item.description)}</div>` : nothing}
            ${tags}
          </div>
          ${this._renderPointsTag(l.id, item)}
        </div>
      `;
    }
    // O nome é o botão que abre a tarefa (antes, pelo teclado só se chegava ao círculo de resolver); com um link no nome, que é clicável, ele é um
    // grupo com o mesmo Enter. O toque no resto da linha continua igual
    const opens = canUpdate ? () => this._openTask(l, item) : null; // Com passos, a janela deles
    const link = !!opens && splitLinks(item.summary || "").some((s) => s.url);
    return html`
      <div class="item ${done ? "done" : ""}" data-resultado data-key=${keyOf(item)} ?data-drag=${opts.draggable} style=${opts.showList ? colorVars(l.color, this._dark) : ""} @contextmenu=${opts.onHold ? (e) => (e.preventDefault(), opts.onHold()) : opts.selectable ? (e) => (e.preventDefault(), this._startSelect(l, item)) : null}>
        <button class="check ${done ? "on" : ""}" role="checkbox" aria-checked=${done ? "true" : "false"} aria-label=${done ? "Marcar como pendente" : "Marcar como concluído"} ?disabled=${!canUpdate} @click=${() => this._toggle(l, item)}>
          ${icon("check")}
        </button>
        <div class="it-body" @click=${() => opens && opens()}>
          <div class="it-text" ?data-abre=${!!opens} role=${opens ? (link ? "group" : "button") : nothing} tabindex=${opens ? "0" : nothing} aria-label=${link ? `Abrir ${item.summary}` : nothing} @keydown=${(e) => opens && this._key(e, opens)}>${this._renderText(item.summary || "", opts.query)}</div>
          ${stripMark(item.description) ? html`<div class="it-desc">${this._renderText(stripMark(item.description), opts.query)}</div>` : nothing}
          ${opts.why ? html`<div class="it-why">${icon(opts.whyIcon || "lightbulb")}<span>${opts.why}</span></div>` : nothing}
          ${tags}
        </div>
        ${/* Os pontos do lado do nome, antes da alça, como na CronologIA */ ""}${this._renderPointsTag(l.id, item)}
        ${opts.adiar && !done && this._canSnooze(l, item)
          ? html`<button type="button" class="snooze" aria-label="Adiar ${item.summary || ""}" @click=${() => this._openSnooze(l, item)}>${icon("calendar-clock")}<span>Adiar</span></button>`
          : nothing}
        ${opts.draggable
          ? html`<button class="grip" tabindex="-1" aria-label="Arrastar ${item.summary || ""}" @pointerdown=${(e) => this._dragStart(e, l, item)} @row-move=${(e) => this._dragStart(e, l, item)} @click=${(e) => e.preventDefault()}>${icon("grip-vertical")}</button>`
          : nothing}
      </div>
    `;
  }

  // ---------- due

  /** Open items with a date, soonest first: [{l, i, d}]. */
  _dueRows(lists = this._visible()) {
    const rows = [];
    for (const l of lists) {
      if (l.noDue) continue; // dates from the integration, or deadlines turned off
      for (const i of l.items || []) {
        if (isDone(i) && !this._recent.has(keyOf(i))) continue;
        const d = dueInfo(i.due);
        if (d) rows.push({ l, i, d });
      }
    }
    return rows.sort((a, b) => a.d.at - b.d.at);
  }

  /** The heading of a card of Agora: the icon, the title and the count (like Comece por aqui and Compras). */
  _cardHead(ic, title, n, tone = "") {
    return html`<div class="more-head due-head"><span class="more-ic ${tone}" aria-hidden="true">${icon(ic)}</span><h2>${title}</h2><small class="mh-count">${n}</small></div>`;
  }

  /**
   * Agora (Sugestões up to 2.59), with Controlar prazos on: what is due, by when (Atrasados, Hoje, Amanhã, Próximos 7
   * dias, Mais adiante), and the tasks that come back by themselves. {cards: {late, today, tomorrow, week, later}, coming,
   * rows, late, today}: each card with its icon, in the order of the person (Ordem dos cartões, 2.60.0).
   */
  _dueSections() {
    const lists = this._visible();
    const rows = this._dueOn() ? this._dueRows(lists) : [];
    const used = new Set();
    const groups = DUE_GROUPS.map((b) => {
      const list = rows.filter((r) => !used.has(r) && b.test(r.d));
      list.forEach((r) => used.add(r));
      return { ...b, rows: list };
    });
    const panel = (g) =>
      g.rows.length
        ? html`<div class="panel items due-group" data-card=${g.id}>
            ${this._cardHead(g.icon, g.title, g.rows.length, g.id === "late" ? "late" : "")}
            ${repeat(g.rows, (r) => r.l.id + keyOf(r.i), (r) => this._renderItem(r.l, r.i, { showList: true, adiar: g.id === "late" }))}
          </div>`
        : nothing;

    // Recurring tasks waiting to come back (aguarda a primeira lista responder para evitar salto de layout / CLS sem travar em listas presas).
    const anyLoaded = !lists.length || lists.some((l) => l.items !== undefined) || lists.every((l) => l.unavailable);
    const coming = (anyLoaded && this._dueOn() && this._repeatOn() ? this._rules : [])
      .filter((r) => r.reopen_at)
      .map((r) => {
        const l = this._list(r.entity_id);
        const item = l && l.items && r.uid ? l.items.find((i) => i.uid === r.uid) : null;
        return { r, l, item };
      })
      .filter((x) => x.l && !x.l.hidden)
      .sort((a, b) => a.r.reopen_at - b.r.reopen_at);
    const comingPanel = coming.length
      ? html`<div class="panel items due-group" data-card="coming">
          ${this._cardHead("repeat", "Voltam sozinhas", coming.length)}
          ${repeat(
            coming,
            (x) => x.r.id,
            (x) =>
              x.item
                ? this._renderItem(x.l, x.item, { showList: true })
                : html`<div class="item done" style=${colorVars(x.l.color, this._dark)}>
                    <span class="check on">${icon("repeat")}</span>
                    <div class="it-body" @click=${() => this._go(`/lista/${x.l.id}`)}>
                      <div class="it-text">${x.r.summary}</div>
                      <div class="chips">
                        <span class="tag list">${x.l.icon ? icon(x.l.icon) : nothing}${x.l.name}</span>
                        <span class="tag rep">${icon("repeat")}${this._returnOf(x.r)}</span>
                      </div>
                    </div>
                  </div>`,
          )}
        </div>`
      : nothing;
    return {
      cards: Object.fromEntries(groups.map((g) => [g.id, panel(g)])),
      coming: comingPanel,
      comingN: coming.length,
      rows,
      late: rows.filter((r) => r.d.overdue).length,
      today: rows.filter((r) => !r.d.overdue && r.d.diff === 0).length,
    };
  }
};
