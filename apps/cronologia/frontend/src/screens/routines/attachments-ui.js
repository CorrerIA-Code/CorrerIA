// Os Anexos das contas (boleto, fatura e o comprovante do Paguei), das manutenções (nota, laudo, garantia e manual) e dos remédios (receita e bula),
// na janela do item e no formulário. Cada arquivo: Baixar, Apagar (com confirmação), Ler com a IA (só com o Usar IA; só sugestões, cada uma marcada
// por quem usa) e Mandar ao Gemini Notebook (só com o CorrerIA conectado; a receita e a bula, só com Opções › Anexos › Permitir mandar receitas ao
// Gemini Notebook). Rotina, tarefa, placar, feriados e evento comum: sem anexos. O que está escrito nos arquivos nunca vai para as observações.
// Mixed into <cronologia-app>.
import { html, nothing, css } from "../../../vendor/lit-all.min.js";
import { ymd, fromYmd, addDays, clip, failedMsg } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { readFields } from "../calendar/read-items.js";
import { everyLabel, addEvery } from "../../../../rootfs/app/services/kinds.js";


/** O que cada tipo guarda, na ordem dos botões (o primeiro é o de início). */
export const LABELS = {
  conta: [["boleto", "Boleto"], ["fatura", "Fatura"], ["comprovante", "Comprovante"]],
  manutencao: [["nota", "Nota"], ["laudo", "Laudo"], ["garantia", "Garantia"], ["manual", "Manual"]],
  remedio: [["receita", "Receita"], ["bula", "Bula"]],
};
export const ACCEPTS = "application/pdf,image/jpeg,image/png,image/webp";
export const MAX_ATTACHMENTS = 6;
const MAX_BYTES = 15 * 1024 * 1024;
const KIND_OK = /^(application\/pdf|image\/(jpeg|png|webp))$/;
const NAME_OK = /\.(pdf|jpe?g|png|webp)$/i;

export const textSize = (n) => (n >= 1024 * 1024 ? `${(n / 1048576).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round((n || 0) / 1024))} KB`);
export const formatOf = (mime) => (mime === "application/pdf" ? "PDF" : String(mime || "").split("/")[1] === "jpeg" ? "JPG" : String(String(mime || "").split("/")[1] || "").toUpperCase());
export const brDate = (v) => (/^\d{4}-\d{2}-\d{2}$/.test(v || "") ? `${v.slice(8, 10)}/${v.slice(5, 7)}/${v.slice(0, 4)}` : "");
/** O dia de um momento guardado em UTC, no relógio da casa (às 23h, o arquivo de hoje saía com a data de amanhã). */
export const dayOf = (at) => (/T/.test(at || "") && !isNaN(new Date(at)) ? brDate(ymd(new Date(at))) : brDate(String(at || "").slice(0, 10)));
/** 1.201.0: o ícone de cada rótulo, antes do nome. */
export const LABEL_IC = { boleto: "receipt", fatura: "file-text", comprovante: "circle-check", nota: "receipt", laudo: "clipboard-list", garantia: "shield", manual: "book-open", receita: "stethoscope", bula: "pill" };
const labelOf = (kind, k) => ((LABELS[kind] || []).find(([x]) => x === k) || [])[1] || "";

/** O estado no Gemini Notebook, em palavras (o do estado.json do CorrerIA, ou na fila daqui). */
export function notebookText(nb) {
  if (!nb || !nb.estado) return "";
  if (nb.estado === "na_fila") return "Na fila do Gemini Notebook";
  if (nb.estado === "enviado") return `Enviado ao Gemini Notebook${dayOf(nb.em) ? ` em ${dayOf(nb.em).slice(0, 5)}` : ""}`;
  if (nb.estado === "repetido") return "Já estava no Gemini Notebook";
  return `O Gemini Notebook não recebeu${nb.motivo ? `: ${clip(nb.motivo, 60)}` : ""}`;
}

/** O item e o dia de uma vez, pelo key do índice (o calendário, o uid e o dia ou o recurrence_id). */
export function turnKey(key) {
  const p = String(key || "").split("|");
  if (p.length < 3 || !/^calendar\./.test(p[0]) || !p[1]) return null;
  const m = /^(\d{4})-?(\d{2})-?(\d{2})/.exec(p.slice(2).join("|"));
  return { chave: `${p[0]}|${p[1]}`, cal: p[0], dia: m ? `${m[1]}-${m[2]}-${m[3]}` : "" };
}

/** Um arquivo que dá para anexar: PDF, JPG, PNG ou WebP, até 15 MB (o servidor confere de novo, pelos bytes). */
export function rejectedFile(file) {
  if (!file) return "Nenhum arquivo";
  if (file.size > MAX_BYTES) return "grande demais (até 15 MB)";
  if (!KIND_OK.test(file.type || "") && !NAME_OK.test(file.name || "")) return "só PDF, JPG, PNG ou WebP";
  return "";
}

/**
 * As sugestões da IA (o item lido de um anexo) para os campos do formulário f (ou do item, na janela: f null). Cada uma:
 * {label, texto, muda} (o que muda no formulário) ou {label, texto, lembrete: {summary, date}} (um evento no dia).
 * Sem as observações: o que está escrito no arquivo não vai para lá.
 */
export function suggestionsOf(kind, item, ctx = {}, f = null, today = ymd(new Date())) {
  if (!item) return [];
  const ch = readFields(kind, item, {});
  const add = f && f.mode === "add";
  const out = [];
  const sug = (label, text, change) => text && out.push({ label, texto: text, muda: change });
  if (ch.title && ch.title !== (f ? f.title : ctx.titulo)) sug("Nome", ch.title, { title: ch.title });
  if (kind === "conta") {
    if (ch.value) sug("Valor", `R$\u00a0${ch.value}`, { value: ch.value });
    if (ch.date) sug("Vencimento", brDate(ch.date), { date: ch.date });
    if (item.repeat === "monthly" || item.repeat === "yearly") sug("Repete", item.repeat === "monthly" ? "Todo mês" : "Todo ano", { repeat: ch.repeat });
  }
  if (kind === "manutencao") {
    if (ch.every) sug("A cada", everyLabel(ch.every), { every: ch.every });
    if (ch.last) {
      const every = ch.every || (f && f.every) || ctx.every;
      // no Editar, a data é a da próxima vez: a última mais o intervalo
      if (add) sug("Feito pela última vez", brDate(ch.last), { last: ch.last });
      else if (every && every.n > 0) {
        const nxt = ymd(addEvery(fromYmd(ch.last), every));
        sug("Próxima vez", `${brDate(nxt)} (a última foi em ${brDate(ch.last)})`, { date: nxt });
      }
    }
  }
  if (kind === "remedio") {
    if (ch.dose) sug("Dose", ch.dose, { dose: ch.dose });
    if (add && ch.times && ch.times.length) sug("Horários", ch.times.join(", "), { times: ch.times });
    if (ch.days) sug("Por quanto tempo", `${ch.days} dias`, { dur: "dias", days: ch.days });
    if (ch.date) sug("Começa", brDate(ch.date), { date: ch.date });
  }
  const name = (f && f.title) || ctx.titulo || ch.title || "";
  const reminder = (label, data, summary) => {
    if (/^\d{4}-\d{2}-\d{2}$/.test(data || "") && data > today) out.push({ label, texto: `${brDate(data)} · criar um lembrete no dia`, lembrete: { summary, date: data } });
  };
  if (kind === "manutencao") reminder("Garantia até", item.warranty_until, `Fim da garantia: ${name}`);
  if (kind === "remedio") reminder("Receita vale até", item.valid_until, `Renovar a receita: ${name}`);
  return out;
}

export const AttachmentsMixin = (Base) =>
  class extends Base {
    /** Os anexos de um evento na janela: só conta, manutenção e remédio do calendário (com o uid). */
    _eventAttachments(e) {
      const kind = e && e.kind && e.kind.kind;
      if (!LABELS[kind] || !e.uid || e.gerencia || e.todo) return null;
      const day = e.day || (e.start instanceof Date ? ymd(e.start) : String(e.start || "").slice(0, 10));
      return { chave: `${e.cal}|${e.uid}`, tipo: kind, titulo: e.summary, dia: day, cal: e.cal, every: e.kind.every || null, ev: e };
    }

    /** No formulário do Editar: o item que já existe (o calendário de antes e o uid). */
    _formAttachments(f) {
      if (!LABELS[f.kind] || f.mode !== "edit" || !f.uid || !f.origCal) return null;
      return { chave: `${f.origCal}|${f.uid}`, tipo: f.kind, titulo: f.title, dia: f.date || "", cal: f.origCal, every: f.every || null };
    }

    _attState(ctx) {
      if (!this._anxSt || this._anxSt.chave !== ctx.chave) {
        this._anxSt = { chave: ctx.chave, lista: null, notebook: false, receitas: false, rotulo: "", apagar: null, lendo: null, sug: null, mandando: null, enviando: 0 };
        this._attLoad(ctx.chave);
      }
      return this._anxSt;
    }

    async _attLoad(key) {
      let r = null;
      try {
        r = await this.api.anexos(key);
      } catch (err) {
        r = { anexos: [], erro: err.message };
      }
      const s = this._anxSt;
      if (!s || s.chave !== key) return;
      Object.assign(s, { lista: r.anexos || [], notebook: !!r.notebook, receitas: !!r.receitas, erro: r.erro || "" });
      this.requestUpdate();
    }

    async _attChose(ev, ctx) {
      const files = [...((ev.target && ev.target.files) || [])];
      if (ev.target) ev.target.value = "";
      const s = this._attState(ctx);
      for (const file of files) {
        const bad = rejectedFile(file);
        if (bad) {
          this._showToast(`${clip(file.name || "Arquivo", 30)}: ${bad}`);
          continue;
        }
        if ((s.lista || []).length >= MAX_ATTACHMENTS) {
          this._showToast(`Até ${MAX_ATTACHMENTS} anexos por item: apague um antes`);
          break;
        }
        s.enviando++;
        this.requestUpdate();
        try {
          const { anexo: attachment } = await this.api.anexar({ chave: ctx.chave, tipo: ctx.tipo, rotulo: s.rotulo, dia: ctx.dia || "", titulo: ctx.titulo || "" }, file);
          s.lista = [attachment, ...(s.lista || [])];
          if (this._haptic) this._haptic("success");
        } catch (err) {
          this._showToast(failedMsg(`Não anexei ${clip(file.name || "o arquivo", 30)}`, err));
        }
        s.enviando--;
        this.requestUpdate();
      }
    }

    async _attDelete(a) {
      const s = this._anxSt;
      if (s.apagando) return; // o segundo toque dizia «Não apaguei» do arquivo que acabou de sair
      s.apagando = true;
      try {
        await this.api.apagarAnexo(a);
        s.lista = (s.lista || []).filter((x) => x.id !== a.id);
        if (s.sug && s.sug.id === a.id) s.sug = null;
        this._showToast(`${clip(a.nome, 30)}: apagado`);
      } catch (err) {
        this._showToast(failedMsg("Não apaguei", err));
      }
      s.apagando = false;
      s.apagar = null;
      this.requestUpdate();
    }

    /** Ler com a IA: as sugestões aparecem embaixo do arquivo, nenhuma marcada; nada muda sem o Usar. */
    async _attRead(a, ctx, f) {
      const s = this._anxSt;
      Object.assign(s, { lendo: a.id, sug: null });
      this.requestUpdate();
      try {
        const r = await this.api.lerAnexo(a);
        const items = suggestionsOf(r.tipo || ctx.tipo, r.item, ctx, f);
        if (!items.length) this._showToast("Não achei nada para sugerir nesse arquivo");
        else s.sug = { id: a.id, nome: a.nome, itens: items, marcados: new Set() };
      } catch (err) {
        this._showToast(err.code === "ai_off" ? "A IA está desligada em Mais › Configurações › Integrações" : failedMsg("Não li", err));
      }
      s.lendo = null;
      this.requestUpdate();
    }

    /** Usar as marcadas: os campos vão para o formulário (no Editar, para conferir e salvar) e os lembretes viram eventos. */
    async _attUse(ctx, f) {
      const s = this._anxSt;
      const sel = s.sug.itens.filter((_, i) => s.sug.marcados.has(i));
      s.sug = null;
      this.requestUpdate();
      const change = Object.assign({}, ...sel.filter((x) => x.muda).map((x) => x.muda));
      let reminders = 0;
      for (const l of sel.filter((x) => x.lembrete)) {
        try {
          await this.api.createEvent(ctx.cal, { summary: l.lembrete.summary, start: l.lembrete.date, end: ymd(addDays(fromYmd(l.lembrete.date), 1)) });
          reminders++;
        } catch (err) {
          this._showToast(failedMsg("O lembrete não foi", err));
        }
      }
      if (reminders && this._store) this._store.refresh(ctx.cal);
      if (Object.keys(change).length) {
        if (!f && ctx.ev) this._openForm({ ev: ctx.ev });
        if (this._sheet === "form") this._setForm(change);
        this._showToast(`${reminders ? `${reminders === 1 ? "Lembrete criado" : `${reminders} lembretes criados`}; ` : ""}confira e salve`);
      } else if (reminders) this._showToast(reminders === 1 ? "Lembrete criado" : `${reminders} lembretes criados`);
    }

    async _attSend(a) {
      const s = this._anxSt;
      s.mandando = a.id;
      this.requestUpdate();
      try {
        const r = await this.api.anexoNotebook(a);
        a.notebook = r.notebook || { estado: "na_fila" };
        this._showToast("Na fila do CorrerIA para o Gemini Notebook");
      } catch (err) {
        this._showToast(failedMsg("Não consegui mandar ao Gemini Notebook", err));
      }
      s.mandando = null;
      this.requestUpdate();
    }

    _attLabels(kind, current, choose) {
      return html`<div class="seg compact attachment-labels" role="radiogroup" aria-label="O que é o arquivo">${LABELS[kind].map(
        ([k, t]) => html`<button role="radio" aria-checked=${current === k ? "true" : "false"} class=${current === k ? "on" : ""} @click=${() => choose(k)}>${icon(LABEL_IC[k])}<span>${t}</span></button>`,
      )}</div>`;
    }

    _attButtons(onPick, sending = false) {
      return html`<div class="attachment-add">
        <label class="btn outline attachment-pick">${icon("paperclip")}<span>${sending ? "Anexando…" : "Escolher arquivo"}</span><input type="file" accept=${ACCEPTS} multiple hidden @change=${onPick} /></label>
        <label class="btn outline attachment-pick">${icon("camera")}<span>Tirar foto</span><input type="file" accept="image/*" capture="environment" hidden @change=${onPick} /></label>
      </div>`;
    }

    /** A seção Anexos de um item que já existe (a janela do evento e o Editar): f é o formulário, no Editar. */
    _renderAttachments(ctx, f = null) {
      const s = this._attState(ctx);
      const itemList = s.lista || [];
      // A foto de um documento fica fora da IA e do Gemini Notebook
      const ia = ctx.tipo !== "documento" && this._aiOn ? this._aiOn() : false;
      const doSend = s.notebook && ctx.tipo !== "documento" && (ctx.tipo !== "remedio" || s.receitas);
      return html`<div class="field attachments" data-anexos=${ctx.tipo}>
        <span class="flabel">Anexos${itemList.length ? html`<span class="fl-val">· ${itemList.length}</span>` : nothing}</span>
        ${s.lista == null ? html`<p class="hint">Carregando…</p>` : nothing}
        ${s.erro ? html`<p class="hint attachment-error">Não abri os anexos: ${clip(s.erro, 80)}</p>` : nothing}
        ${itemList.length ? html`<ul class="attachment-list">${itemList.map((a) => this._renderAttachment(a, ctx, s, ia, doSend, f))}</ul>` : nothing}
        ${itemList.length < MAX_ATTACHMENTS
          ? this._attButtons((e) => this._attChose(e, ctx), s.enviando > 0)
          : nothing}
        ${/* Sem os tipos e o tamanho (um arquivo que não serve diz o porquê ao escolher) */ ""}
        ${ctx.tipo === "remedio" && s.notebook && !s.receitas ? html`<p class="hint attachment-hint">Para mandar a receita ao Gemini Notebook: Mais › Configurações › Opções › Anexos.</p>` : nothing}
      </div>`;
    }

    _renderAttachment(a, ctx, s, ia, doSend, f) {
      if (s.apagar === a.id)
        return html`<li class="attachment-row confirm-box"><span class="attachment-txt">Apagar <b>${clip(a.nome, 40)}</b>? Não volta.</span><div class="attachment-acts">
          <button class="btn outline sm" @click=${() => ((s.apagar = null), this.requestUpdate())}>${icon("x")}<span>Cancelar</span></button>
          <button class="btn danger sm" @click=${() => this._attDelete(a)}>${icon("trash")}<span>Apagar</span></button>
        </div></li>`;
      const meta = [labelOf(ctx.tipo, a.rotulo), formatOf(a.mime), textSize(a.tamanho), dayOf(a.em)].filter(Boolean).join(" · ");
      const nb = notebookText(a.notebook);
      return html`<li class="attachment-row">
        <span class="attachment-ic">${icon(a.mime === "application/pdf" ? "file-text" : "images")}</span>
        <div class="attachment-txt"><b class="attachment-name" title=${a.nome}>${a.nome}</b><span class="attachment-meta">${meta}</span>${nb ? html`<span class="attachment-nb">${icon("notebook-pen", "sm")}${nb}</span>` : nothing}</div>
        <div class="attachment-acts">
          <a class="btn outline sm" href=${this.api.attachmentUrl(a)} download=${a.nome}>${icon("download")}<span>Baixar</span></a>
          ${ia ? html`<button class="btn outline sm" ?disabled=${!!s.lendo} @click=${() => this._attRead(a, ctx, f)}>${icon("sparkles")}<span>${s.lendo === a.id ? "Lendo…" : "Ler com a IA"}</span></button>` : nothing}
          ${doSend ? html`<button class="btn outline sm" ?disabled=${s.mandando === a.id} @click=${() => this._attSend(a)}>${icon("send")}<span>Mandar ao Gemini Notebook</span></button>` : nothing}
          <button class="btn outline sm attachment-delete" aria-label=${`Apagar ${a.nome}`} @click=${() => ((s.apagar = a.id), this.requestUpdate())}>${icon("trash")}<span>Apagar</span></button>
        </div>
        ${s.sug && s.sug.id === a.id ? this._renderAttachmentSug(ctx, s, f) : nothing}
      </li>`;
    }

    _renderAttachmentSug(ctx, s, f) {
      const g = s.sug;
      const brand = (i, on) => {
        if (on) g.marcados.add(i);
        else g.marcados.delete(i);
        this.requestUpdate();
      };
      return html`<div class="attachment-sug" role="group" aria-label="Sugestões da IA">
        <p class="attachment-sug-t">${icon("sparkles", "sm")}A IA sugere (marque o que usar):</p>
        ${g.itens.map(
          (x, i) => html`<label class="attachment-sug-l"><input type="checkbox" class="circle" .checked=${g.marcados.has(i)} @change=${(e) => brand(i, e.target.checked)} /><span><b>${x.label}</b> ${x.texto}</span></label>`,
        )}
        <div class="attachment-acts">
          <button class="btn outline sm" @click=${() => ((s.sug = null), this.requestUpdate())}>${icon("x")}<span>Agora não</span></button>
          <button class="btn outline sm" ?disabled=${!g.marcados.size} @click=${() => this._attUse(ctx, f)}>${icon("check")}<span>Usar ${g.marcados.size > 1 ? `as ${g.marcados.size}` : "a marcada"}</span></button>
        </div>
      </div>`;
    }

    // ---------------------------------------------------------------- o Adicionar (o item ainda não existe)

    _attNew(ev) {
      const f = this._form;
      const files = [...((ev.target && ev.target.files) || [])];
      if (ev.target) ev.target.value = "";
      const newOnes = [...(f.anexosNovos || [])];
      for (const file of files) {
        const bad = rejectedFile(file);
        if (bad) {
          this._showToast(`${clip(file.name || "Arquivo", 30)}: ${bad}`);
          continue;
        }
        if (newOnes.length >= MAX_ATTACHMENTS) {
          this._showToast(`Até ${MAX_ATTACHMENTS} anexos por item`);
          break;
        }
        newOnes.push({ file, rotulo: "" });
      }
      this._setForm({ anexosNovos: newOnes });
    }

    /** No Adicionar: os arquivos escolhidos ficam aqui e vão depois de salvar. */
    _renderNewAttachments(f) {
      const newOnes = f.anexosNovos || [];
      return html`<div class="field attachments" data-anexos=${f.kind}>
        <span class="flabel">Anexos${newOnes.length ? html`<span class="fl-val">· ${newOnes.length}</span>` : nothing}</span>
        ${newOnes.length
          ? html`<ul class="attachment-list">${newOnes.map(
              (n, i) => html`<li class="attachment-row"><span class="attachment-ic">${icon(/pdf/i.test(n.file.type || n.file.name) ? "file-text" : "images")}</span>
                <div class="attachment-txt"><b class="attachment-name">${n.file.name}</b><span class="attachment-meta">${[labelOf(f.kind, n.rotulo), textSize(n.file.size), "vai junto ao salvar"].filter(Boolean).join(" · ")}</span></div>
                <div class="attachment-acts"><button class="icon-btn" aria-label=${`Tirar ${n.file.name}`} @click=${() => this._setForm({ anexosNovos: newOnes.filter((_, j) => j !== i) })}>${icon("x")}</button></div></li>`,
            )}</ul>`
          : nothing}
        ${newOnes.length < MAX_ATTACHMENTS ? this._attButtons((e) => this._attNew(e)) : nothing}
      </div>`;
    }

    /** A seção no formulário de um tipo: a do item (Editar) ou a dos escolhidos (Adicionar). */
    _renderAttachmentsForm(f) {
      if (!LABELS[f.kind]) return nothing;
      const ctx = this._formAttachments(f);
      if (ctx) return this._renderAttachments(ctx, f);
      return f.mode === "add" ? this._renderNewAttachments(f) : nothing;
    }

    /** Depois do Salvar de um item novo: os escolhidos vão para ele (achado pelo calendário, o título e o início). */
    async _attachNew(f, ev) {
      const newOnes = f.anexosNovos || [];
      if (!newOnes.length) return 0;
      let ok = 0;
      let key = null;
      let error = "";
      for (const n of newOnes) {
        try {
          const where = key ? { chave: key } : { cal: f.cal, titulo: ev.summary, inicio: ev.start };
          const r = await this.api.anexar({ ...where, tipo: f.kind, rotulo: n.rotulo, dia: String(ev.start).slice(0, 10), titulo: ev.summary }, n.file);
          key = r.chave || key;
          ok++;
        } catch (err) {
          error = err.message;
        }
      }
      this._showToast(ok === newOnes.length ? (ok === 1 ? "Anexo salvo" : `${ok} anexos salvos`) : `Anexei ${ok} de ${newOnes.length}: ${error}`);
      return ok;
    }

    // ---------------------------------------------------------------- o comprovante do Paguei

    /** Depois do Paguei de uma conta do calendário: anexar o comprovante? (dá para pular) */
    _requestReceipt(it) {
      const v = turnKey(it && it.key);
      // com outra janela aberta enquanto o calendário não respondia, a pergunta não toma o lugar do que a pessoa escreve
      if (!v || this._dialog || (this._sheet && this._sheet !== "event")) return;
      this._openSheet("comprovante", { chave: v.chave, cal: v.cal, dia: v.dia, titulo: it.summary || "", enviando: false });
    }

    async _attReceipt(ev) {
      const f = this._form;
      const file = ev.target && ev.target.files && ev.target.files[0];
      if (ev.target) ev.target.value = "";
      if (!file) return;
      const bad = rejectedFile(file);
      if (bad) return this._showToast(`${clip(file.name || "Arquivo", 30)}: ${bad}`);
      const here = this._ofThisWindow({ enviando: true });
      try {
        await this.api.anexar({ chave: f.chave, tipo: "conta", rotulo: "comprovante", dia: f.dia, titulo: f.titulo }, file);
        if (this._haptic) this._haptic("success");
        if (this._anxSt && this._anxSt.chave === f.chave) this._anxSt = null;
        this._closeSheet(here);
        this._showToast("Comprovante anexado");
      } catch (err) {
        if (here()) this._setForm({ enviando: false });
        this._showToast(failedMsg("Não anexei", err));
      }
    }

    _renderReceiptSheet() {
      const f = this._form || {};
      return html`
        ${this._sheetHead("Comprovante", null, "receipt")}
        <p class="sheet-note attachment-paid">${icon("circle-check")}<span><b>${clip(f.titulo || "A conta", 40)}</b> está paga. Quer anexar o comprovante?</span></p>
        ${this._attButtons((e) => this._attReceipt(e), f.enviando)}
        <div class="sheet-actions"><button class="btn outline" @click=${() => this._closeSheet()}>${icon("x")}Agora não</button></div>
      `;
    }
  };

export const attachmentsStyles = css`
  .attachments .attachment-list {
    list-style: none;
    margin: 6px 0 8px;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .attachment-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 10px;
    padding: 8px 10px;
    border: 1px solid var(--rv-line, rgba(127, 127, 127, 0.25));
    border-radius: 12px;
    background: var(--rv-card, transparent);
  }
  .attachment-ic {
    display: inline-flex;
    color: var(--rv-accent-ink, currentColor);
    flex: none;
  }
  .attachment-txt {
    flex: 1 1 160px;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .attachment-name {
    overflow-wrap: anywhere;
    font-weight: 600;
  }
  .attachment-meta,
  .attachment-nb {
    font-size: 0.85em;
    opacity: 0.75;
  }
  .attachment-nb {
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }
  .attachment-acts {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
  }
  .attachment-row .btn.sm {
    min-height: 38px;
    padding: 4px 10px;
    font-size: 0.88em;
  }
  /* Abaixo de 720 px, os botões embaixo do nome em 2 colunas iguais, como no InventarIA; o último, sozinho, ocupa a linha; o Apagar com o nome, como
     os outros */
  @container anexos (max-width: 719.98px) {
    .attachment-row > .attachment-acts:has(> .btn) {
      flex: 1 1 100%;
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 8px;
    }
    .attachment-row > .attachment-acts:has(> .btn) > * {
      min-width: 0;
      height: auto;
      justify-content: center;
      text-align: center;
    }
    .attachment-row > .attachment-acts:has(> .btn) > :last-child:nth-child(odd) {
      grid-column: 1 / -1;
    }
  }
  /* a pergunta do Apagar numa linha de texto só («Apagar boleto.pdf? Não volta.»), não uma palavra embaixo da outra */
  .attachment-row.confirm-box > .attachment-txt {
    display: block;
  }
  /* Pela largura da lista, não da tela (a mesma linha fica na ficha e nas janelas). De 720 px: uma linha só, o nome (cortado, com o tipo embaixo) e
     os botões na direita; de 480 a 719: os botões embaixo do nome, dois por linha e da mesma largura (um que não cabe na metade vai sozinho na
     linha; o último, sozinho, fica na metade); abaixo de 480, como era */
  .attachment-list {
    container: anexos / inline-size;
  }
  @container anexos (min-width: 480px) and (max-width: 719.98px) {
    .attachment-row > .attachment-acts:has(> .btn) > * {
      white-space: nowrap;
    }
  }
  @container anexos (min-width: 720px) {
    .attachment-row > .attachment-txt {
      flex: 1 1 0;
    }
    .attachment-name {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .attachment-row > .attachment-acts {
      flex: none;
      flex-wrap: nowrap;
      white-space: nowrap;
    }
  }
  .attachment-sug {
    flex: 1 1 100%;
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 8px 10px;
    border-radius: 10px;
    background: var(--rv-accent-soft, rgba(127, 127, 127, 0.1));
  }
  .attachment-sug-t {
    margin: 0;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-weight: 600;
  }
  .attachment-sug-l {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    cursor: pointer;
  }
  .attachment-sug-l .circle {
    appearance: none;
    flex: none;
    width: 26px;
    height: 26px;
    margin: 0;
    border: 2px solid var(--rv-line-strong);
    border-radius: 50%;
    background: var(--rv-surface);
    cursor: pointer;
  }
  .attachment-sug-l .circle:checked {
    border-color: var(--rv-accent);
    background: var(--rv-accent);
  }
  .attachment-sug-l .circle:checked::before {
    content: "";
    display: block;
    width: 100%;
    height: 100%;
    background: var(--rv-on-accent);
    clip-path: polygon(24% 50%, 32% 42%, 43% 53%, 68% 28%, 76% 36%, 43% 69%);
  }
  .attachment-add {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 2px;
  }
  .attachment-list + .attachment-add {
    margin-top: 8px;
  }
  .attachment-pick {
    cursor: pointer;
  }
  .attachment-labels {
    margin-top: 4px;
  }
  .attachment-hint {
    margin: 6px 0 0;
  }
  .attachment-paid {
    display: flex;
    align-items: center;
    gap: 8px;
  }
`;
