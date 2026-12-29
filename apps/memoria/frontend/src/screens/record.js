// Na Nova folha, o Gravar conversa. A gravação é do app, não da janela: fechada, ela continua, com a faixa no alto de todas as telas. O som vai para
// o MemorIA aos poucos (recorder.js); o Pronto fecha, e o cartão do Agora diz quando a folha saiu (data/recordings.js). As linhas do O que fazer da
// folha vão para a agenda, os remédios ou as tarefas pela janela de cadastro do outro app (other-app.js).
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { Gravador } from "../components/recorder.js";
import { micError } from "../shared/voice.js";
import { plural } from "../helpers/util.js";
import { fazerDaFolha } from "../../../rootfs/app/ai/conversation-page.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const p2 = (n) => String(n).padStart(2, "0");
const tempo = (s) => (s >= 3600 ? `${Math.floor(s / 3600)}:${p2(Math.floor(s / 60) % 60)}:${p2(Math.floor(s) % 60)}` : `${Math.floor(s / 60)}:${p2(Math.floor(s) % 60)}`);
const durou = (s) => (s < 60 ? plural(s, "segundo", "segundos") : s < 3600 ? `${Math.round(s / 60)} min` : `${Math.floor(s / 3600)} h ${Math.round((s % 3600) / 60)} min`);
const maiuscula = (s) => s && s[0].toUpperCase() + s.slice(1);
// o que o servidor diz e insistir não muda
const SEM_VOLTA = new Set(["gone", "too_big", "invalid_format"]);
const PRONTAS = ["parada", "falhou", "pronta"];
// quem vai ser gravado sabe antes, e para onde o áudio vai
const AVISO = "Avise quem vai ser gravado. O áudio vai para o Google. No nível grátis, o Google usa o áudio para melhorar os produtos dele.";

export const GravarMixin = (Base) =>
  class extends Base {
    /** O Gravar conversa aparece na Nova folha: a chave ligada, o CorrerIA que separa as vozes e a IA que resume. */
    _temGravar() {
      return !this.janela && this._app("gravar_on", false) === true && !!(this._gravar && this._gravar.da) && this._aiEff().ready === true;
    }

    /** Mais › Configurações › Integrações › Falar › Gravar conversa (desligado de início). */
    _renderChaveGravar() {
      const on = this._app("gravar_on", false) === true;
      const da = !!(this._gravar && this._gravar.da);
      return html`<div class="row switch-row">
          <div class="grow"><div class="label">${icon("audio-lines", "lbl-ic")}Gravar conversa</div><div class="hint" style="white-space:normal">Grave uma consulta ou uma reunião na Nova folha. A folha sai com o resumo, o que fazer e quem falou o quê.</div></div>
          ${this._switch(on, "Gravar conversa", (e) => this._saveSettings({ app: { gravar_on: e.target.checked ? true : null } }))}
        </div>
        ${!on ? nothing : html`<span class="field-hint grava-dica">${icon("info")}<span>${da ? AVISO : "Falta a chave do Gemini no CorrerIA. Lá, ligue Chaves para os módulos e, aqui, Usar com o CorrerIA."}</span></span>`}`;
    }

    /** As gravações daqui, menos a que está gravando neste aparelho (a faixa do alto já a mostra). */
    _gravacoes() {
      return ((this._gravar && this._gravar.gravacoes) || []).filter((g) => !this._grav || g.id !== this._grav.id);
    }

    /** As que esperam a pessoa, no número do Agora. */
    _gravacoesPendentes() {
      return this._gravacoes().filter((g) => PRONTAS.includes(g.estado)).length;
    }

    async _openGravar(target) {
      await this._closeSheet();
      return this._openSheet("gravar", { target: target || this._defaultTarget() });
    }

    /** O Começar a gravar; com `de` (uma gravação que parou), continua a mesma. */
    async _comecaGravar(de = null) {
      if (this._grav || this._abrindo) return;
      this._abrindo = true;
      const aberta = () => this._sheet === "gravar";
      try {
        if (!aberta()) await this._openSheet("gravar", { target: de.bloco });
        this._setForm({ error: null, abrindo: true });
        const alvo = this._form.target;
        const g = { id: de ? de.id : "", secs: 0, level: 0, vezes: 0 };
        g.rec = new Gravador((n) => (g.level = n), (pos, som) => this.api.gravarSom(g.id, pos, som));
        try {
          await g.rec.start();
          if (!aberta()) return g.rec.cancel(); // desistiu enquanto o navegador perguntava do microfone
          if (de) {
            g.rec.pos = (await this.api.gravarSom(g.id, 0, new Uint8Array(0))).tem;
            g.rec.antes = g.rec.pos / 32000;
          } else {
            const r = await this.api.gravarComecar(alvo);
            g.id = r.id;
          }
          g.max = 7200;
        } catch (err) {
          g.rec.cancel();
          if (aberta()) this._setForm({ error: err.code ? err.message : micError(err) });
          return;
        }
        this._grav = g;
        this._haptic("success");
        g.t = setInterval(() => this._gravTick(g), 1000);
        this._segura = (e) => e.preventDefault(); // fechar a página com a gravação aberta: o navegador pergunta
        window.addEventListener("beforeunload", this._segura);
        this._volta = () => document.visibilityState === "visible" && this._acesa();
        document.addEventListener("visibilitychange", this._volta);
        this._acesa();
      } finally {
        this._abrindo = false;
        if (aberta()) this._setForm({ abrindo: false });
        this.requestUpdate();
      }
    }

    /** A tela acesa enquanto grava: apagada, o celular para o microfone. */
    async _acesa() {
      try {
        const trava = await navigator.wakeLock.request("screen");
        if (this._grav) this._trava = trava;
        else trava.release();
      } catch {
        /* sem suporte ou em segundo plano: a janela avisa para deixar a tela ligada */
      }
    }

    _gravTick(g) {
      g.secs = g.rec.seconds();
      g.parou = g.rec.parou();
      if (g.secs >= g.max) return void this._terminaGravar();
      if (++g.vezes % 5 === 0) {
        g.rec.drena();
        g.rec.envia().then(
          () => (g.fora = false),
          (err) => {
            g.fora = !SEM_VOLTA.has(err.code) && err.code !== "falta";
            if (err.code === "gone") this._soltaGravacao(g, "Esta gravação foi fechada em outro aparelho.");
          },
        );
      }
      this.requestUpdate();
    }

    /** Continuar: o microfone aberto de novo, na mesma gravação. */
    async _seguirGravando() {
      const g = this._grav;
      try {
        await g.rec.continua();
        g.parou = false;
      } catch (err) {
        this._showToast(micError(err));
      }
      this._acesa();
      this.requestUpdate();
    }

    /** Solta o microfone, a tela e os ouvidos da página. */
    _soltaMic(g) {
      clearInterval(g.t);
      window.removeEventListener("beforeunload", this._segura);
      document.removeEventListener("visibilitychange", this._volta);
      if (this._trava) this._trava.release();
      this._trava = null;
    }

    _soltaGravacao(g, diz = "") {
      this._soltaMic(g);
      g.rec.cancel();
      if (this._grav === g) this._grav = null;
      if (this._sheet === "gravar") this._closeSheet();
      if (diz) this._showToast(diz);
      this.requestUpdate();
    }

    /** O Pronto: o resto do som vai (sem a rede, espera ela voltar) e o MemorIA começa a escrever. */
    async _terminaGravar() {
      const g = this._grav;
      if (!g || g.fim) return;
      g.fim = true;
      this._soltaMic(g);
      g.rec.fecha();
      this.requestUpdate();
      let diz = "Escrevendo a folha. O Agora avisa quando ela ficar pronta.";
      for (;;) {
        try {
          await g.rec.envia().catch((err) => {
            if (!SEM_VOLTA.has(err.code)) throw err;
          });
          await this.api.gravarEscrever(g.id);
          break;
        } catch (err) {
          if (this._grav !== g) return;
          if (SEM_VOLTA.has(err.code)) {
            diz = err.message;
            if (err.code === "invalid_format") this.api.gravarApagar(g.id).catch(() => {}); // nada foi ouvido
            break;
          }
          g.fora = true;
          this.requestUpdate();
          await new Promise((ok) => setTimeout(ok, this._esperaGravar || 3000));
        }
      }
      if (this._grav === g) this._soltaGravacao(g, diz);
    }

    _descartaGravar() {
      const g = this._grav;
      this._openConfirm({
        title: "Descartar a gravação?",
        text: `${durou(Math.max(1, Math.floor(g.secs)))} de conversa ${g.secs < 120 ? "sai" : "saem"} sem virar folha.`,
        label: "Descartar",
        icon: "trash",
        danger: true,
        run: async () => {
          await this._closeSheet();
          this._soltaGravacao(g);
          this._apagaGravacao(g.id);
        },
      });
    }

    async _apagaGravacao(id) {
      try {
        await this.api.gravarApagar(id);
      } catch (err) {
        if (err.code !== "gone") this._showToast(err.message);
      }
    }

    _confirmaApagarGravacao(g) {
      this._openConfirm({
        title: "Apagar a gravação?",
        text: `A conversa de ${this._dateTime(g.em)} sai sem virar folha.`,
        label: "Apagar",
        run: async () => {
          await this._closeSheet();
          this._apagaGravacao(g.id);
        },
      });
    }

    async _escreveGravacao(id) {
      try {
        await this.api.gravarEscrever(id);
      } catch (err) {
        this._showToast(err.message);
      }
    }

    _abreGravacao(g) {
      if (this._page(g.page)) this._openPage(g.bloco, g.page);
      else this._showToast("A folha foi apagada ou mudou de bloco.");
      this._apagaGravacao(g.id);
    }

    // ------------------------------------------------------------ a janela, a faixa e os cartões

    _renderGravar() {
      const g = this._grav;
      const f = this._form;
      const blocos = this._blocks();
      const cab = this._sheetHead("Gravar conversa", null, "audio-lines");
      if (!g) {
        return html`${cab}
          <p class="sheet-note top">${AVISO}</p>
          ${blocos.length > 1
            ? html`<div class="field">
                <span class="flabel">${icon("notebook", "lbl-ic")}No bloco</span>
                <div class="chip-row grid block-pick">
                  ${blocos.map((b) => html`<button class="pick list ${f.target === b.id ? "on" : ""}" style=${this._cv(b)} @click=${() => this._setForm({ target: b.id })}><span class="dot"></span><span>${b.name}</span></button>`)}
                </div>
              </div>`
            : nothing}
          ${f.error ? html`<div class="imp-error">${icon("circle-alert")}<span>${f.error}</span></div>` : nothing}
          <div class="sheet-actions">
            <button class="btn primary" ?disabled=${f.abrindo} @click=${() => this._comecaGravar()}>${icon("mic")}${f.abrindo ? "Abrindo o microfone…" : "Começar a gravar"}</button>
          </div>`;
      }
      return html`${cab}
        <div class="voice ${g.fim || g.parou ? "" : "on"}">
          <div class="voice-mic" style="--lvl:${(g.fim || g.parou ? 0 : g.level).toFixed(2)}" aria-hidden="true"><span class="voice-ring"></span>${icon("mic")}</div>
          <div class="voice-state">${g.fim ? "Guardando a gravação…" : html`<b>${g.parou ? "A gravação parou" : "Gravando"}</b> <span class="voice-time">${tempo(g.secs)}</span>`}</div>
          <p class="voice-hint">${g.fim ? "Deixe o MemorIA aberto até terminar." : g.parou ? "O celular parou o microfone. Toque em Continuar." : "Deixe a tela ligada, perto de quem fala. Com esta janela fechada, a gravação continua."}</p>
        </div>
        ${g.fora ? html`<div class="imp-error soft">${icon("wifi-off")}<span>Sem conexão. O áudio espera neste aparelho.</span></div>` : nothing}
        ${g.fim
          ? nothing
          : html`<div class="sheet-actions">
              <button class="btn danger" aria-label="Descartar a gravação" title="Descartar a gravação" @click=${() => this._descartaGravar()}>${icon("trash")}</button>
              ${g.parou ? html`<button class="btn outline" @click=${() => this._seguirGravando()}>${icon("mic")}Continuar</button>` : nothing}
              <button class="btn primary" @click=${() => this._terminaGravar()}>${icon("check")}Pronto</button>
            </div>`}`;
    }

    /** Em todas as telas, enquanto grava. */
    _renderFaixaGravar() {
      const g = this._grav;
      if (!g) return nothing;
      const diz = g.fim ? "Guardando a gravação…" : g.parou ? "A gravação parou" : `Gravando ${tempo(g.secs)}`;
      return html`<button class="faixa-grava ${g.parou && !g.fim ? "parou" : ""}" @click=${() => this._sheet || this._openSheet("gravar", {})}>${icon("mic")}<span>${diz}</span>${icon("chevron-right")}</button>`;
    }

    _renderHojeNoAgora() {
      return html`${this._fullOn() ? nothing : this._gravacoes().map((g) => this._renderGravacao(g))}${super._renderHojeNoAgora()}`;
    }

    _renderGravacao(g) {
      const quando = `Conversa de ${this._dateTime(g.em)}${g.segundos ? `, ${durou(g.segundos)}` : ""}.`;
      const apagar = html`<button class="btn danger" aria-label="Apagar a gravação" title="Apagar a gravação" @click=${() => this._confirmaApagarGravacao(g)}>${icon("trash")}</button>`;
      const cartao = (ic, titulo, diz, botoes = nothing) => html`<div class="panel gravacao">${this._secHead(ic, titulo, diz)}${botoes === nothing ? nothing : html`<div class="grav-bts">${botoes}</div>`}</div>`;
      if (g.estado === "gravando") return cartao("audio-lines", "Gravando em outra tela", quando);
      if (g.estado === "escrevendo") return cartao("hourglass", "Escrevendo a folha…", `${quando}${g.partes > 1 ? ` Parte ${Math.min(g.parte + 1, g.partes)} de ${g.partes}.` : ""}`);
      if (g.estado === "parada")
        return cartao("circle-alert", "A gravação parou", quando, html`${apagar}
          ${this._grav ? nothing : html`<button class="btn outline" @click=${() => this._comecaGravar(g)}>${icon("mic")}Continuar</button>`}
          <button class="btn primary" @click=${() => this._escreveGravacao(g.id)}>${icon("sparkles")}Escrever a folha</button>`);
      if (g.estado === "falhou")
        return cartao("circle-alert", "A folha não saiu", `${quando} ${g.erro}`, html`${apagar}
          ${g.vazia ? nothing : html`<button class="btn primary" @click=${() => this._escreveGravacao(g.id)}>${icon("rotate-ccw")}Tentar de novo</button>`}`);
      return cartao("audio-lines", g.nome, quando, html`
        ${this._temFazer(this._page(g.page)) ? html`<button class="btn outline" @click=${() => this._openFazer(g.page)}>${icon("list-checks")}O que fazer</button>` : nothing}
        <button class="btn primary" @click=${() => this._abreGravacao(g)}>${icon("notebook-text")}Abrir a folha</button>`);
    }

    // ------------------------------------------------------------ O que fazer

    /** Para onde uma linha pode ir: só os apps que aceitam a janela com o nome, o dia e a hora. */
    _destinos() {
      const j = (this._gravar && this._gravar.janelas) || {};
      return [
        { tipo: "evento", nome: "Pôr na agenda", ic: "calendar-plus", tela: j.cronologia, app: "CronologIA" },
        { tipo: "remedio", nome: "Virar remédio", ic: "pill", tela: j.cronologia, app: "CronologIA" },
        { tipo: "item", nome: "Virar tarefa", ic: "square-check", tela: j.resolvia, app: "ResolvIA" },
      ].filter((d) => d.tela);
    }

    _temFazer(page) {
      return !!page && !this.janela && this._destinos().length > 0 && fazerDaFolha(page.text).length > 0;
    }

    _openFazer(id) {
      return this._openSubSheet("fazer", { page: id });
    }

    _renderFazer() {
      const page = this._page(this._form.page);
      const linhas = page ? fazerDaFolha(page.text) : [];
      const destinos = this._destinos();
      return html`${this._sheetHead("O que fazer", null, "list-checks")}
        ${linhas.length ? nothing : html`<p class="sheet-note top">A folha não tem mais nada em O que fazer.</p>`}
        <div class="fazer">
          ${linhas.map((l) => html`<div class="fazer-item">
            <div class="fazer-nome ${l.feito ? "feito" : ""}"><b>${l.nome}</b>${l.data ? html`<span>${l.data.split("-").reverse().join("/")}${l.hora ? ` às ${l.hora}` : ""}</span>` : nothing}</div>
            ${l.feito
              ? html`<div class="fazer-foi">${icon("check")}${maiuscula(l.foi) || "Feito"}</div>`
              : html`<div class="chip-row grid fazer-bts" style="--n:${destinos.length}">${destinos.map((d) => html`<button class="pick" aria-label="${d.nome}: ${l.nome}" @click=${() => this._levaLinha(page.id, l, d)}>${icon(d.ic)}<span>${d.nome}</span></button>`)}</div>`}
          </div>`)}
        </div>`;
    }

    _levaLinha(id, l, d) {
      this._haptic("light");
      this._abreOutro({ tela: d.tela, app: d.app, tipo: d.tipo, nome: l.nome, data: l.data, hora: l.hora }, async () => {
        try {
          const p = await this.api.checkLine(id, l.n, l.linha, true, d.tipo);
          if (p && p.id) this._poeFolha(p);
        } catch (err) {
          this._showToast(`Salvo em ${d.app}. A linha da folha não foi marcada: ${err.message}`);
        }
      });
    }

    disconnectedCallback() {
      super.disconnectedCallback();
      if (this._grav) {
        this._soltaMic(this._grav);
        this._grav.rec.cancel();
        this._grav = null;
      }
    }
  };

export const gravarStyles = `
  .faixa-grava { flex: none; display: flex; align-items: center; justify-content: center; gap: 8px; width: 100%; min-height: 44px; padding: 6px 16px; border: 0; background: var(--rv-accent-soft); color: var(--rv-accent-ink); font: inherit; font-size: 15px; font-weight: 600; font-variant-numeric: tabular-nums; cursor: pointer; }
  .faixa-grava.parou { background: var(--rv-late-soft); color: var(--rv-late-ink); }
  .faixa-grava .i { width: 18px; height: 18px; }
  .voice + .imp-error { margin: 14px 0 0; }
  .panel.gravacao { padding: 20px 18px; }
  .panel.gravacao > .mais-head { padding: 0; margin: 0; }
  .panel.gravacao > .panel-lead { margin: 10px 0 0; }
  .grav-bts { display: flex; gap: 10px; margin-top: 14px; }
  .grav-bts > .btn { flex: 1 1 0; min-width: 0; min-height: 50px; }
  .grav-bts > .btn.danger { flex: none; width: 56px; padding: 0; }
  .grava-dica { margin: 0 0 14px; }
  .fazer { display: grid; gap: 20px; }
  .fazer-item { display: grid; gap: 8px; align-content: start; }
  .fazer-nome > b { display: block; font-size: 16px; font-weight: 600; line-height: 1.4; overflow-wrap: anywhere; }
  .fazer-nome > span { display: block; margin-top: 2px; font-size: 13.5px; color: var(--rv-muted); }
  .fazer-nome.feito > b { color: var(--rv-muted); }
  .fazer-foi { display: flex; align-items: center; gap: 8px; font-size: 14px; font-weight: 500; color: var(--rv-accent-ink); }
  .fazer-foi .i { width: 18px; height: 18px; }
  .sheet .chip-row.grid.fazer-bts { grid-template-columns: repeat(var(--n), minmax(0, 1fr)); margin: 0; }
  @media (min-width: 1000px) {
    .grav-bts { justify-content: flex-end; }
    .grav-bts > .btn:not(.danger) { flex: none; width: 280px; max-width: 100%; }
    .fazer { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 24px; }
  }
`;
