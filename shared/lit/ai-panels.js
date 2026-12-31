// Configurações › Integrações: os cartões IA, Falar e Uso da IA, e o que eles pedem ao servidor. Cada app põe o que é só dele
// (screens/settings-ai.js): a frase do Usar IA, a IA de pesquisar do CronologIA, a chave de gravar do MemorIA.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { APP } from "../core/app.js";
import { ServerCalls } from "../core/server-calls.js";
import { USAGE_NAMES } from "../helpers/usage-names.js";
import { icon } from "../helpers/icon.js";
import { hasHA } from "./basics.js";
import { didNotCome } from "./search.js";
import { aiLabel, usagePanel } from "./usage-panel.js";
import { VOICE_NUMBERS } from "./number-field.js";
import { HouseNumbers } from "./number-options.js";
import { CENTRAL_SPEECH } from "./voice.js";

/** O ícone de um título de campo: no CronologIA, os destes cartões não têm. */
const label = (ic) => (APP.semIcone ? nothing : icon(ic, "lbl-ic"));

export const AiPanels = (Base) =>
  class extends HouseNumbers(ServerCalls(Base)) {
    _aiInfo() {
      return this._ai || {};
    }

    // ------------------------------------------------------------ Falar

    /** Whether Falar works here (the speech-to-text of Home Assistant). */
    async _loadVoice(fresh = false) {
      if (!this._knows("voiceStatus")) return;
      try {
        this._voice = await this._asks("voiceStatus", fresh);
      } catch (err) {
        this._voice = { ready: false, fora: true, reason: this._says(err, "", "fala") }; // não se sabe se há fala para texto
      }
      this.requestUpdate();
    }

    /** Falar: the speech-to-text the app uses ("" = the voice assistant's). */
    async _chooseVoice(id) {
      if ((await this._storesOptions({ voice_engine: id || null })) === false) return;
      await this._loadVoice(true);
      this._showToast("Passar a fala para texto: atualizado");
    }

    _renderVoicePanel(lead = "Quem transforma a sua fala em texto, na Conversa.", end = nothing) {
      const v = this._voice;
      const sel = this._app("voice_engine", "") || "";
      const opts = (v && v.options) || [];
      const notice = (opts.find((o) => o.id === sel) || {}).notice; // para onde o áudio vai
      const checking = !v || this._voiceChecking;
      const tone = checking ? "off" : v.ready && !v.missing ? "ok" : v.ready ? "warn" : "bad";
      // o Home Assistant só não respondeu: o cartão diz isso, com o Tentar de novo (dizia «Sem fala para texto»)
      const outside = !checking && !v.ready && v.fora;
      const [, what, make] = (outside && v.reason.match(/^(.+?)\. (.+)$/)) || [];
      const title = checking ? "Verificando…" : v.ready ? "Pronto para ouvir" : what || "Sem fala para texto";
      const detail = checking
        ? ""
        : v.ready
          ? `Transcreve com ${v.name}.${v.missing ? " O escolhido não foi encontrado: usando o automático." : ""}`
          : hasHA() ? make || v.reason || "" : "Veja abaixo como ligar.";
      const again = async () => {
        this._voiceChecking = true;
        this.requestUpdate();
        await this._loadVoice(true);
        this._voiceChecking = false;
        this.requestUpdate();
      };
      return html`<div class="panel" id="falar">
        ${this._secHead("mic", "Falar", lead)}
        <div class="ai-state ${tone}"><span class="dot"></span><div><b>${title}</b>${detail ? html`<span>${detail}</span>` : nothing}</div></div>
        ${opts.length || sel
          ? html`<label class="field">
              <span class="flabel">${label("mic")}Passar a fala para texto</span>
              <select class="select" aria-label="Passar a fala para texto" @change=${(e) => this._chooseVoice(e.target.value)}>
                <option value="" ?selected=${!sel}>Automático${v && v.auto ? `: ${v.auto.name}` : ""}</option>
                ${opts.map((o) => html`<option value=${o.id} ?selected=${o.id === sel}>${o.name}</option>`)}
                ${sel && !opts.some((o) => o.id === sel) ? html`<option value=${sel} selected>${CENTRAL_SPEECH[sel] || sel} (não encontrado)</option>` : nothing}
              </select>
              ${notice && v && !v.missing
                ? html`<span class="field-hint">${icon("info")}<span>${notice}</span></span>`
                : nothing}
            </label>`
          : nothing}
        ${v && v.ready ? this._copyNumbers.of("speak", VOICE_NUMBERS, this._copyValues()) : nothing}
        <div class="ai-actions"><button class="btn outline" ?disabled=${checking} @click=${again}>${icon("rotate-cw")}${outside ? "Tentar de novo" : "Verificar de novo"}</button></div>
        ${v && !v.ready && !v.fora
          ? html`<div class="steps-box">
              <b>Como configurar</b>
              <ol class="steps">
                ${!hasHA() ? window.appsDoSite.casa().passosFala.map((p) => html`<li>${p}</li>`) : html`<li>Com o <a class="site" href="https://www.nabucasa.com/" target="_blank" rel="noopener noreferrer">Home Assistant Cloud</a>, a fala para texto já vem pronta.</li>
                <li>Sem ele, instale o app Whisper e aceite a integração que o Home Assistant oferecer. Ele é de graça e roda em casa.</li>
                <li>Volte aqui, toque em Verificar de novo e escolha o motor na lista.</li>`}
              </ol>
            </div>`
          : nothing}
        ${end}
      </div>`;
    }

    // ------------------------------------------------------------ IA

    /** Which AI Home Assistant gives the app, and if it is ready. */
    async _refreshAi(force = true) {
      if (!this._knows("aiStatus")) return;
      if (!force && Date.now() - this._aiAt < 60000) return;
      this._aiChecking = true;
      this.requestUpdate();
      try {
        this._ai = await this._asks("aiStatus");
      } catch (err) {
        this._ai = { ...this._aiInfo(), ready: false, images: false, reason: this._says(err) };
      }
      this._aiAt = Date.now();
      this._aiChecking = false;
      this.requestUpdate();
    }

    /** key ai_entity (for conversing and reading text), ai_photos (for photos and PDFs; none: the same) or ai_search (the web). */
    async _chooseAi(id, key = "ai_entity") {
      if ((await this._storesOptions({ [key]: id || null })) === false) return;
      await this._refreshAi();
      this._showToast(key === "ai_search" ? "IA para pesquisar na internet atualizada" : `IA do ${APP.nome} atualizada`);
    }

    _enableAi(on) {
      return this._storesOptions({ ai_off: on ? null : true });
    }

    /** As opções de uma escolha de IA; a que saiu (do Home Assistant ou do CorrerIA) fica, só com o nome, que cabe na caixa no
     *  celular: o porquê vai no alto do cartão. */
    _aiOptions(ents, sel, everyOne = ents) {
      return html`${ents.map((e) => html`<option value=${e.id} ?selected=${e.id === sel}>${e.name}${e.available ? "" : " (indisponível)"}</option>`)}
        ${sel && !everyOne.some((e) => e.id === sel) ? html`<option value=${sel} selected>${aiLabel(sel)}</option>` : nothing}`;
    }

    /** usar: a frase embaixo do Usar IA; mais: {detalhe, campo}, a outra escolha que só um app tem. */
    _renderAiCard(use, more = null) {
      const on = this._aiOn();
      const head = html`${this._secHead("sparkles", "IA", window.appsDoSite.casa().aiSource(this._app("correria_on", this._app("correria", false)) === true))}
        <div class="row switch-row ai-switch">
          <div class="grow"><div class="label">${label("sparkles")}Usar IA</div><div class="hint" style="white-space:normal">${use}</div></div>
          ${this._switch(on, "Usar IA", (e) => this._enableAi(e.target.checked))}
        </div>`;
      if (!on) return html`<div class="panel" id="leitura-ia">${head}</div>`;
      const ai = this._aiInfo();
      const ents = ai.entities || [];
      const sel = this._app("ai_entity", "");
      const selPhotos = this._app("ai_photos", "");
      const tone = this._aiChecking ? "off" : ai.ready && ai.images ? "ok" : ai.ready ? "warn" : "bad";
      const title = this._aiChecking ? "Verificando…" : ai.ready && ai.images ? "Pronta para ler fotos" : ai.ready ? "Só lê mensagens" : ai.sem_ia ? "Não configurada" : "A IA não está pronta";
      let detail = "";
      if (ai.ready && ai.using) {
        detail = `Usando ${ai.using.name}${sel ? "" : ", a IA padrão do Home Assistant"}.`;
        if (ai.photos) detail += ` Para fotos, ${ai.photos.name}.`;
        if (more && more.detalhe) detail += ` ${more.detalhe}`;
      }
      if (ai.sem_ia) detail = `${hasHA() ? "Nenhuma IA no Home Assistant." : "Nenhuma IA escolhida."} ${ents.length ? "Escolha uma na lista abaixo." : "Siga os passos abaixo."}`;
      else if (ai.reason) detail = `${detail} ${ai.reason}`.trim();
      return html`<div class="panel" id="leitura-ia">
        ${head}
        <div class="sub-op"><div class="sub-box">
        <div class="ai-state ${tone}"><span class="dot"></span><div><b>${title}</b>${detail ? html`<span>${detail}</span>` : nothing}</div></div>
        ${ents.length || sel || selPhotos || (more && more.tem)
          ? html`<label class="field">
                <span class="flabel">${label("message-circle")}Para conversar</span>
                <select class="select" aria-label="IA para conversar" @change=${(e) => this._chooseAi(e.target.value)}>
                  <option value="" ?selected=${!sel}>${hasHA() ? "Padrão do Home Assistant" : "Escolha uma"}</option>
                  ${this._aiOptions(ents, sel)}
                </select>
              </label>
              <label class="field">
                <span class="flabel">${label("scan-text")}Para ler fotos e PDFs</span>
                <select class="select" aria-label="IA para ler fotos e PDFs" @change=${(e) => this._chooseAi(e.target.value, "ai_photos")}>
                  <option value="" ?selected=${!selPhotos}>Igual à de conversar</option>
                  ${this._aiOptions(ents.filter((e) => e.images || e.id === selPhotos), selPhotos, ents)}
                </select>
              </label>
              ${more ? more.campo : nothing}`
          : nothing}
        ${/* os passos são para quem não tem IA (ou uma que leia fotos): com ela fora do ar, o motivo, em cima, já diz o que fazer */ ""}
        ${!ai.sem_ia && !(ai.ready && !ai.images)
          ? nothing
          : html`<div class="steps-box">
              <b>Como configurar</b>
              <ol class="steps">
                ${!hasHA() ? window.appsDoSite.casa().passosIa.map((p) => html`<li>${p}</li>`) : html`<li>No Home Assistant, abra Configurações › Dispositivos e serviços › Adicionar integração.</li>
                <li>Escolha a IA: Anthropic para o Claude, OpenAI, Google Gemini ou Ollama, que roda em casa e é de graça. Cole a chave quando o Home Assistant pedir.</li>
                <li>Na integração, adicione uma tarefa de IA. Para ler fotos, escolha um modelo que entenda imagens.</li>
                <li>Volte aqui e escolha essa IA na lista.</li>`}
              </ol>
            </div>`}
        </div></div>
        ${/* o Verificar de novo fora do quadro recuado, no fim do cartão, com a mesma largura e o mesmo lado dos outros botões */ ""}
        <div class="ai-actions"><button class="btn outline" ?disabled=${this._aiChecking} @click=${() => this._refreshAi()}>${icon("rotate-cw")}Verificar de novo</button></div>
      </div>`;
    }

    // ------------------------------------------------------------ Uso da IA

    /** The calls counted by the server (uso_ia.json). */
    async _loadUsage() {
      if (!this._knows("aiUsage")) return;
      try {
        this._usage = await this._asks("aiUsage");
        this._usageErro = "";
      } catch (err) {
        this._usageErro = didNotCome(err, APP.nome); // o que já tinha chegado continua na tela
      }
      this.requestUpdate();
    }

    /** O cartão do que não carregou: a frase e o Tentar de novo. */
    _didNotArrive(id, head, text, retry) {
      return html`<div class="panel ${id === "uso-ia" ? "usage-panel " : ""}did-not-come" id=${id}>${head}<p>${text}</p><button type="button" class="btn outline" @click=${() => { this.requestUpdate(); retry(); }}>${icon("rotate-cw")}Tentar de novo</button></div>`;
    }

    _renderUsage() {
      const ai = this._aiInfo();
      const head = this._secHead("chart-column", "Uso da IA", `Quantas vezes o ${APP.nome} usou a IA, dia a dia.`);
      // sem a resposta do app, o «Carregando…» não acabava
      if (this._usageErro && !this._usage) return this._didNotArrive("uso-ia", head, this._usageErro, () => ((this._usageErro = ""), this._loadUsage()));
      return usagePanel({
        u: this._usage,
        day: this._usageDay,
        onDay: (d) => ((this._usageDay = d), this.requestUpdate()),
        head,
        app: APP.nome,
        using: [ai.using && ai.using.id, ai.photos && ai.photos.id], // a de conversar e a de ler fotos: o consumo de cada uma
        names: Object.fromEntries((ai.entities || []).map((e) => [e.id, e.name])),
        kinds: USAGE_NAMES,
      });
    }

    // ------------------------------------------------------------ os outros pedidos

    /** Sobre › Novidades da versão: o CHANGELOG.md da imagem, pelo servidor; sem a resposta, o cartão não aparece. */
    async _loadNews() {
      if (this._newsItems || !this._knows("novidades")) return;
      try {
        this._newsItems = (await this._asks("novidades")).versoes;
      } catch {
        return; // na próxima vez que o Sobre abrir
      }
      this.requestUpdate();
    }

    /** Memória da IA: the command of the server (get, add, del) -> {lista, max}. */
    _aiMemoryCall(action, payload = {}) {
      return this._asks("memoriaIa", action, payload);
    }

    /** Quem abre este app: o servidor (access.js). */
    _accessCall(body) {
      return this._asks("acesso", body);
    }
  };
