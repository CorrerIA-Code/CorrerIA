// Adicionar uma folha: escrever, colar, falar, as fotos e o que a IA leu. Mixed into <memoria-app>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { nomeDe } from "./folhas.js";
import { RECEITA_DA_INTERNET } from "./receita.js";
import { ymd, newId } from "../helpers/util.js";
import { icon } from "../core/keys.js";
import { SpeakBase } from "../shared/speak.js";

export const AddScreen = (Base) => class extends SpeakBase(Base) {
  _falando() {
    return this._sheet === "new";
  }
  /** O que foi dito vai como uma mensagem colada: a IA organiza, e a pessoa revisa. */
  _ouviu(text) {
    this._setForm({ text, heard: text, result: "" });
    this._readText(true);
  }
  _passoFalar() {
    return this._sheet === "gravar" || super._passoFalar(); // O Gravar conversa
  }

  _renderVoiceStep(head) {
    const target = this._block(this._form.target);
    return this._renderVoiceBody(head, {
      soMostra: true, // Eram dois botões para a mesma coisa
      exemplo: html`<i>“Reunião de sexta: levar o orçamento e confirmar o horário com a Ana”</i>`,
      vai: target ? html`<p class="voice-hint">Vai para <b>${target.name}</b> (dá para trocar na revisão).</p>` : nothing,
    });
  }

  // ------------------------------------------------------------ new page / import (message, photos, scan)

  _defaultTarget() {
    const pad = this._pad;
    const pb = pad && this._block(pad.block);
    if (pb && !pb.archived) return pb.id;
    const b = this._blocks().find((x) => this._mine(x)) || this._blocks()[0];
    return b ? b.id : null;
  }

  /**
   * O Adicionar do meio (e o da barra lateral) sabe onde está: em Blocos, um bloco novo; em Categorias, uma categoria nova; no resto, uma folha (com
   * um bloco aberto, nele).
   */
  _addHere(view) {
    if (view.name === "shelf") return this._openBlockSheet(null);
    if (view.name === "categorias") return this._openCategorySheet(null);
    return this._openNew();
  }

  /** O que o _addHere cria na tela (o title do Adicionar do alto e do + da barra); no resto, o Adicionar (a janela com o jeito de escrever). */
  _addLabel(view) {
    return view.name === "shelf" ? "Novo bloco" : view.name === "categorias" ? "Nova categoria" : "Adicionar";
  }

  /**
   * Na tela, sempre Adicionar; o nome do botão (o aria-label) começa por ele, como o botaoAdicionar do CorrerIA: «Adicionar: novo bloco» quando cria
   * uma coisa só, e só «Adicionar» no resto.
   */
  _addRotulo(view) {
    const n = this._addLabel(view);
    return n === "Adicionar" ? n : `Adicionar: ${n.toLowerCase()}`;
  }

  async _openNew(start = "pick", alvo = null) {
    const target = (alvo && this._block(alvo) ? alvo : null) || this._defaultTarget();
    if (!target) {
      this._openBlockSheet(null);
      return;
    }
    this._releaseImages();
    this._importToken = 0;
    const opening = this._openSheet("new", { target, step: start === "text" ? "text" : start === "voice" ? "voice" : "pick", text: "", images: [], result: "", provider: null, error: null, note: null });
    if (start === "voice") this.updateComplete.then(() => this._startVoice());
    if (start === "photos") this._pickFiles("photos");
    if (start === "scan") this._openCamera();
    if (start === "text") this._focusSheetText();
    return opening;
  }

  /** Esta pessoa escreveu a folha agora, aqui ou em outro aparelho (o Continuar da Nova folha). */
  _escreveu(id) {
    const dia = ymd(new Date());
    const antes = this._escritas && this._escritas.dia === dia ? this._escritas.ids : [];
    this._escritas = { dia, ids: [id, ...antes.filter((x) => x !== id)].slice(0, 10) };
  }

  /** A última folha que esta pessoa escreveu hoje; null: nenhuma, ou é a que está aberta na tela. */
  _folhaDeHoje() {
    const e = this._escritas;
    if (this.janela || !e || e.dia !== ymd(new Date())) return null;
    const p = e.ids.map((id) => this._page(id)).find((x) => x && x.text.trim() && !(this._block(x.block) || { archived: 1 }).archived);
    const aberta = ["now", "block"].includes(this._view().name) && this._pad && this._pad.page === (p || {}).id;
    return aberta ? null : p || null;
  }

  _write() {
    // No modo janela não há o caderno atrás: o Escrever é um passo da janela (o texto e o Criar folha)
    if (this.janela) {
      this._passoEntra();
      this._setForm({ step: "escrever", result: "", error: null, note: null });
      return;
    }
    const target = this._form.target;
    this._closeSheet();
    this._openPage(target, "new");
  }

  _focusSheetText() {
    this._cursorNo(".sheet textarea");
  }

  async _runExtract({ text, images, appending = false }) {
    const token = (this._importToken = Date.now());
    const live = () => token === this._importToken && this._sheet === "new";
    const before = appending ? (this._form.result || "").trim() : "";
    try {
      const res = await this.api.extract({ text, images: images ? images.map(({ data, mime }) => ({ data, mime })) : undefined });
      if (!live()) return;
      const found = (res.text || "").trim();
      if (!found) {
        const msg = text ? "A IA não devolveu nada para essa mensagem." : "Não consegui ler essa foto. Tente mais de perto e com boa luz.";
        if (appending) this._setForm({ step: "review", note: msg });
        else this._setForm({ step: text ? "text" : "pick", error: msg });
        return;
      }
      this._haptic("success");
      this._setForm({ step: "review", result: before ? `${before}\n\n${found}` : found, provider: res.provider || null, note: null, error: null });
    } catch (err) {
      if (!live()) return;
      if (text) {
        this._setForm({ step: "review", result: text.trim(), provider: "local", note: err.code === "grande" ? err.message : "A IA não respondeu, então mantive o texto como veio." });
        return;
      }
      if (appending) this._setForm({ step: "review", note: err.message || "Algo deu errado" });
      else this._setForm({ step: "pick", error: err.message || "Algo deu errado" });
    }
  }

  _readText(useAi) {
    const text = (this._form.text || "").trim();
    if (!text) {
      this._focusSheetText();
      return;
    }
    if (useAi && this._aiEff().ready) {
      this._setForm({ step: "loading", error: null, note: null, prevStep: this._form.heard ? "voice" : "text", loadingText: "Organizando com IA…" });
      this._runExtract({ text });
      return;
    }
    this._createFromText(text);
  }

  async _pasteClipboard() {
    try {
      const t = await navigator.clipboard.readText();
      if (!t) throw new Error("empty");
      this._setForm({ text: t, result: "", error: null });
    } catch {
      this._focusSheetText();
      this._showToast("Toque e segure no campo para colar");
    }
  }

  _createFromText(text, outro = false) {
    // o bloco escolhido pode ter sido apagado em outro aparelho com a janela aberta: vai para o de sempre
    const target = this._block(this._form.target) ? this._form.target : this._defaultTarget();
    if (!target || !text.trim()) return;
    if (this._form.foto) return this._criaComFoto(text, outro); // A foto da receita da internet
    if (this.janela) return this._janelaCriarFolha(target, text, outro);
    const now = Date.now();
    const page = { id: newId(), block: target, text: text.trim(), times: [], created: now, updated: now };
    this._putPage(page);
    this._queueSave(page.id, 0);
    if (outro) return this._outroFolha(page.text);
    this._haptic("success");
    this._closeSheet();
    this._openPage(target, page.id);
    if (this._page(page.id).text === page.text) this._showToast("Folha criada"); // repartida em várias: fica o aviso disso
  }

  _renderNewSheet() {
    const f = this._form;
    const ai = this._aiEff();
    const blocks = this._blocks();
    const target = this._block(f.target);
    const toPick = () => {
      if (history.state && history.state.rvStep && this._passo) return history.go(history.state.rvOver ? -2 : -1); // Pelo Voltar
      this._importToken = 0;
      this._setForm({ step: "pick", error: null, note: null });
    };
    const error = f.error ? html`<div class="imp-error">${icon("circle-alert")}<span>${f.error}</span></div>` : nothing;
    const thumbs = f.images && f.images.length ? html`<div class="thumbs">${f.images.map((img) => (img.pdf ? html`<span class="thumb-pdf" title=${img.nome || "PDF"}>${icon("file-text")}</span>` : html`<img src=${img.url} alt="" width="72" height="72" loading="lazy" decoding="async" />`))}</div>` : nothing;
    const writeBtn = html`<div class="new-strip">
      <button class="main" @click=${() => this._write()}>${icon("pen-line")}<span>Escrever${target && blocks.length <= 1 ? ` em ${target.name}` : ""}</span></button>
    </div>`;
    // Na escolha da Nova folha, o Escrever vai dentro do campo dobrável No bloco (com um bloco só, não há No bloco e ele fica só)
    const targets = (extra = nothing) =>
      blocks.length > 1
        ? html`<div class="field">
            <span class="flabel">${icon("notebook", "lbl-ic")}No bloco</span>
            <div class="chip-row grid block-pick">
              ${blocks.map((b) => html`<button class="pick list ${f.target === b.id ? "on" : ""}" style=${this._cv(b)} @click=${() => this._setForm({ target: b.id })}><span class="dot"></span><span>${b.name}</span></button>`)}
            </div>
            ${extra}
          </div>`
        : extra;

    if (f.step === "text") {
      return html`
        ${this._sheetHead("Colar mensagem", toPick)}
        <label class="field">
          <span class="flabel">${icon("message-square-text", "lbl-ic")}Mensagem</span>
          <textarea rows="7" .value=${f.text} placeholder="Cole aqui a mensagem do WhatsApp, e-mail ou anotação…" @input=${(e) => this._setForm({ text: e.target.value, result: "", error: null })}></textarea>
        </label>
        ${error} ${targets()}
        ${ai.ready || ai.off ? nothing : html`<p class="sheet-note">Sem IA configurada: a mensagem vira uma folha do jeito que está.</p>`}
        <div class="sheet-actions ${ai.ready ? "tri" : ""}">
          <button class="btn outline" @click=${() => this._pasteClipboard()}>${icon("clipboard-paste")}Colar</button>
          ${ai.ready ? html`<button class="btn outline" ?disabled=${!(f.text || "").trim()} @click=${() => this._readText(false)}>${icon("notebook-text")}Como está</button>` : nothing}
          <button class="btn primary" ?disabled=${!(f.text || "").trim()} @click=${() => this._readText(true)}>${ai.ready ? html`${icon("sparkles")}Organizar` : html`${icon("plus")}Adicionar`}</button>
        </div>
      `;
    }

    if (f.step === "receita") return this._renderPassoReceita(toPick);

    if (f.step === "voice") return this._renderVoiceStep(this._sheetHead("Falar", () => (this._stopVoice(), toPick())));

    // O Escrever no modo janela (no app, o Escrever abre a folha nova no caderno)
    if (f.step === "escrever") {
      return html`
        ${this._sheetHead("Escrever", toPick, "pen-line")}
        <textarea class="review-text" .value=${f.result || ""} aria-label="Texto da folha" placeholder="Escreva a folha…" @input=${(e) => this._setForm({ result: e.target.value })}></textarea>
        ${targets()}
        <div class="sheet-actions">
          <button class="btn outline outro" ?disabled=${!(f.result || "").trim() || f.busy} @click=${() => this._createFromText(f.result, true)}>${icon("plus")}Adicionar e abrir outro</button>
          <button class="btn primary" ?disabled=${!(f.result || "").trim() || f.busy} @click=${() => this._createFromText(f.result)}>${icon("plus")}Adicionar</button>
        </div>
      `;
    }

    if (f.step === "loading") {
      const oque = /^(Organizando|Transcrevendo)/.exec(f.loadingText || ""); // uma mensagem colada ou a fala; senão, as fotos
      return html`
        ${this._sheetHead(oque ? `${oque[0]}…` : "Lendo…")}
        ${thumbs}
        <div class="imp-loading"><span class="spin">${icon("loader-circle")}</span><span>${f.loadingText || "Lendo…"}</span></div>
        <div class="sheet-actions">
          <button class="btn outline" @click=${() => {
            this._importToken = 0;
            this._setForm({ step: f.prevStep || "pick" });
          }}>${icon("x")}Cancelar</button>
        </div>
      `;
    }

    if (f.step === "review") {
      const leu = (f.images && f.images.length) || f.receita ? "Lido" : "Organizado"; // as fotos e o PDF ela lê; a mensagem e a fala, organiza
      const from = f.provider === "local" ? "Texto original." : f.provider ? `${leu} por ${f.provider}.` : "";
      return html`
        ${this._sheetHead("Revisar folha", toPick)}
        ${f.foto ? html`<div class="thumbs"><img src=${f.foto.url} alt="Foto da receita" width="72" height="72" /></div>` : thumbs}
        ${from ? html`<p class="sheet-note top">${from}</p>` : nothing}
        ${f.heard ? html`<div class="heard">${icon("mic")}<span>${f.heard}</span></div>` : nothing}
        ${f.note ? html`<div class="imp-error soft">${icon(f.receita ? "info" : "sparkles")}<span>${f.note}</span></div>` : nothing}
        <textarea class="review-text" .value=${f.result} aria-label="Texto da folha" @input=${(e) => this._setForm({ result: e.target.value })}></textarea>
        ${ai.images && !f.receita
          ? html`<div class="extra-row chip-row grid two">
              <button class="pick" @click=${() => this._pickFiles("photos")}>${icon("images")}<span>Mais fotos</span></button>
              <button class="pick" @click=${() => this._openCamera()}>${icon("scan-text")}<span>Digitalizar mais</span></button>
            </div>`
          : nothing}
        ${targets()}
        <div class="sheet-actions">
          <button class="btn outline outro" ?disabled=${!(f.result || "").trim() || f.busy} @click=${() => this._createFromText(f.result, true)}>${icon("plus")}Adicionar e abrir outro</button>
          <button class="btn primary" ?disabled=${!(f.result || "").trim() || f.busy} @click=${() => this._createFromText(f.result)}>${icon("plus")}Adicionar</button>
        </div>
      `;
    }

    // Quem volta à mesma folha várias vezes no dia (a lista do mercado, a reunião) não passa por Blocos
    const ultima = this._folhaDeHoje();
    const continuar = ultima
      ? html`<div class="imp-options">
          <button class="imp-opt" @click=${() => this._openPage(ultima.block, ultima.id)}>
            <span class="imp-ic">${icon("notebook-text")}</span>
            <span class="imp-tx"><b>Continuar: ${nomeDe(ultima).replace(/^[☐☑]\s*/, "")}</b><small>${this._block(ultima.block).name}</small></span>
            ${icon("chevron-right")}
          </button>
        </div>`
      : nothing;
    return html`
      ${this._sheetHead("Nova folha")}
      ${continuar}
      ${targets(writeBtn)}
      <div class="imp-options">
        ${ai.ready && this._voice && this._voice.ready
          ? html`<button class="imp-opt" @click=${() => (this._passoEntra(), this._setForm({ step: "voice", error: null, heard: "" }), this.updateComplete.then(() => this._startVoice()))}>
              <span class="imp-ic">${icon("mic")}</span>
              <span class="imp-tx"><b>Falar</b><small>Diga a anotação; a IA organiza</small></span>
              ${icon("chevron-right")}
            </button>`
          : nothing}
        ${this._temGravar()
          ? html`<button class="imp-opt" @click=${() => this._openGravar(f.target)}>
              <span class="imp-ic">${icon("audio-lines")}</span>
              <span class="imp-tx"><b>Gravar conversa</b><small>A consulta ou a reunião vira resumo e o que fazer</small></span>
              ${icon("chevron-right")}
            </button>`
          : nothing}
        <button class="imp-opt" @click=${() => (this._passoEntra(), this._setForm({ step: "text", error: null }), this._focusSheetText())}>
          <span class="imp-ic">${icon("message-square-text")}</span>
          <span class="imp-tx"><b>Colar mensagem</b><small>WhatsApp, e-mail, anotação</small></span>
          ${icon("chevron-right")}
        </button>
        ${this._temReceita()
          ? html`<button class="imp-opt" @click=${() => this._abreReceita()}>
              <span class="imp-ic">${icon("chef-hat")}</span>
              <span class="imp-tx"><b>${RECEITA_DA_INTERNET}</b><small>Cole o link de um site; a folha sai com a foto</small></span>
              ${icon("chevron-right")}
            </button>`
          : nothing}
        ${ai.off
          ? nothing
          : html`<button class="imp-opt" ?disabled=${!ai.images} @click=${() => this._pickFiles("photos")}>
                <span class="imp-ic">${icon("images")}</span>
                <span class="imp-tx"><b>Escolher fotos ou PDF</b><small>Prints, fotos da galeria ou um PDF</small></span>
                ${icon("chevron-right")}
              </button>
              <button class="imp-opt" ?disabled=${!ai.images} @click=${() => this._openCamera()}>
                <span class="imp-ic">${icon("scan-text")}</span>
                <span class="imp-tx"><b>Digitalizar com IA</b><small>Fotografe uma anotação em papel</small></span>
                ${icon("chevron-right")}
              </button>`}
      </div>
      ${!ai.images && !ai.off
        ? html`<div class="imp-error soft">${icon("sparkles")}<span>${ai.reason || "Para ler fotos, o Home Assistant precisa de uma integração de IA com tarefa de IA que entenda imagens."}
            <button class="text-btn inline" @click=${() => this._openAiSettings()}>${icon("sparkles")}Ver IA</button></span></div>`
        : nothing}
      ${error}
    `;
  }
};
