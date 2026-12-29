// Configurações › Integrações: os cartões IA, Falar e Uso da IA, e o que eles pedem ao servidor. Cada app põe o que é só dele
// (screens/settings-ai.js): a frase do Usar IA, a IA de pesquisar do CronologIA, a chave de gravar do MemorIA.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { APP } from "../core/app.js";
import { icon } from "../core/keys.js";
import { ServerCalls } from "../core/server-calls.js";
import { USO_NOMES } from "../helpers/usage-names.js";
import { temHA } from "./basics.js";
import { naoVeio } from "./search.js";
import { aiLabel, usagePanel } from "./usage-panel.js";
import { FALA_CENTRAL } from "./voice.js";

/** O ícone de um título de campo: no CronologIA, os destes cartões não têm. */
const rotulo = (ic) => (APP.semIcone ? nothing : icon(ic, "lbl-ic"));

export const AiPanels = (Base) =>
  class extends ServerCalls(Base) {
    _aiInfo() {
      return this._ai || {};
    }

    // ------------------------------------------------------------ Falar

    /** Whether Falar works here (the speech-to-text of Home Assistant). */
    async _loadVoice(fresh = false) {
      if (!this._sabe("voiceStatus")) return;
      try {
        this._voice = await this._pede("voiceStatus", fresh);
      } catch (err) {
        this._voice = { ready: false, fora: true, reason: this._diz(err, "", "fala") }; // não se sabe se há fala para texto
      }
      this.requestUpdate();
    }

    /** Falar: the speech-to-text the app uses ("" = the voice assistant's). */
    async _chooseVoice(id) {
      if ((await this._guardaOpcoes({ voice_engine: id || null })) === false) return;
      await this._loadVoice(true);
      this._showToast("Fala para texto atualizada");
    }

    _renderVoicePanel(lead = "Quem transforma a sua fala em texto, na Conversa.", fim = nothing) {
      const v = this._voice;
      const sel = this._app("voice_engine", "") || "";
      const opts = (v && v.options) || [];
      const notice = (opts.find((o) => o.id === sel) || {}).notice; // para onde o áudio vai
      const checking = !v || this._voiceChecking;
      const tone = checking ? "off" : v.ready && !v.missing ? "ok" : v.ready ? "warn" : "bad";
      // o Home Assistant só não respondeu: o cartão diz isso, com o Tentar de novo (dizia «Sem fala para texto»)
      const fora = !checking && !v.ready && v.fora;
      const [, oque, fazer] = (fora && v.reason.match(/^(.+?)\. (.+)$/)) || [];
      const title = checking ? "Verificando…" : v.ready ? "Pronto para ouvir" : oque || "Sem fala para texto";
      const detail = checking
        ? ""
        : v.ready
          ? `Transcreve com ${v.name}.${v.missing ? " O escolhido não foi encontrado: usando o automático." : ""}`
          : temHA() ? fazer || v.reason || "" : "Veja abaixo como ligar.";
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
              <span class="flabel">${rotulo("mic")}Fala para texto</span>
              <select class="select" aria-label="Fala para texto" @change=${(e) => this._chooseVoice(e.target.value)}>
                <option value="" ?selected=${!sel}>Automático${v && v.auto ? `: ${v.auto.name}` : ""}</option>
                ${opts.map((o) => html`<option value=${o.id} ?selected=${o.id === sel}>${o.name}</option>`)}
                ${sel && !opts.some((o) => o.id === sel) ? html`<option value=${sel} selected>${FALA_CENTRAL[sel] || sel} (não encontrado)</option>` : nothing}
              </select>
              ${notice && v && !v.missing
                ? html`<span class="field-hint">${icon("info")}<span>${notice}</span></span>`
                : nothing}
            </label>`
          : nothing}
        <div class="ai-actions"><button class="btn outline" ?disabled=${checking} @click=${again}>${icon("rotate-ccw")}${fora ? "Tentar de novo" : "Verificar de novo"}</button></div>
        ${v && !v.ready && !v.fora
          ? html`<div class="steps-box">
              <b>Como configurar</b>
              <ol class="steps">
                ${!temHA() ? window.appsDoSite.casa().passosFala.map((p) => html`<li>${p}</li>`) : html`<li>Com o <a class="site" href="https://www.nabucasa.com/" target="_blank" rel="noopener noreferrer">Home Assistant Cloud</a>, a fala para texto já vem pronta.</li>
                <li>Sem ele, instale o app Whisper e aceite a integração que o Home Assistant oferecer. Ele é de graça e roda em casa.</li>
                <li>Volte aqui, toque em Verificar de novo e escolha o motor na lista.</li>`}
              </ol>
            </div>`
          : nothing}
        ${fim}
      </div>`;
    }

    // ------------------------------------------------------------ IA

    /** Which AI Home Assistant gives the app, and if it is ready. */
    async _refreshAi(force = true) {
      if (!this._sabe("aiStatus")) return;
      if (!force && Date.now() - this._aiAt < 60000) return;
      this._aiChecking = true;
      this.requestUpdate();
      try {
        this._ai = await this._pede("aiStatus");
      } catch (err) {
        this._ai = { ...this._aiInfo(), ready: false, images: false, reason: this._diz(err) };
      }
      this._aiAt = Date.now();
      this._aiChecking = false;
      this.requestUpdate();
    }

    /** key ai_entity (for conversing and reading text), ai_photos (for photos and PDFs; none: the same) or ai_search (the web). */
    async _chooseAi(id, key = "ai_entity") {
      if ((await this._guardaOpcoes({ [key]: id || null })) === false) return;
      await this._refreshAi();
      this._showToast(key === "ai_search" ? "IA para pesquisar na internet atualizada" : `IA do ${APP.nome} atualizada`);
    }

    _ligaIa(on) {
      return this._guardaOpcoes({ ai_off: on ? null : true });
    }

    /** As opções de uma escolha de IA; a que saiu (do Home Assistant ou do CorrerIA) fica, só com o nome, que cabe na caixa no
     *  celular: o porquê vai no alto do cartão. */
    _opcoesIa(ents, sel, todas = ents) {
      return html`${ents.map((e) => html`<option value=${e.id} ?selected=${e.id === sel}>${e.name}${e.available ? "" : " (indisponível)"}</option>`)}
        ${sel && !todas.some((e) => e.id === sel) ? html`<option value=${sel} selected>${aiLabel(sel)}</option>` : nothing}`;
    }

    /** usar: a frase embaixo do Usar IA; mais: {detalhe, campo}, a outra escolha que só um app tem. */
    _renderAiCard(usar, mais = null) {
      const on = this._aiOn();
      const head = html`${this._secHead("sparkles", "IA", temHA() ? "Usa a IA do Home Assistant ou o Claude, o Gemini e o ChatGPT pelo CorrerIA." : window.appsDoSite.casa().ia)}
        <div class="row switch-row ai-switch">
          <div class="grow"><div class="label">${rotulo("sparkles")}Usar IA</div><div class="hint" style="white-space:normal">${usar}</div></div>
          ${this._switch(on, "Usar IA", (e) => this._ligaIa(e.target.checked))}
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
        if (mais && mais.detalhe) detail += ` ${mais.detalhe}`;
      }
      if (ai.sem_ia) detail = `${temHA() ? "Nenhuma IA no Home Assistant." : "Nenhuma IA escolhida."} ${ents.length ? "Escolha uma na lista abaixo." : "Siga os passos abaixo."}`;
      else if (ai.reason) detail = `${detail} ${ai.reason}`.trim();
      return html`<div class="panel" id="leitura-ia">
        ${head}
        <div class="sub-op"><div class="sub-box">
        <div class="ai-state ${tone}"><span class="dot"></span><div><b>${title}</b>${detail ? html`<span>${detail}</span>` : nothing}</div></div>
        ${ents.length || sel || selPhotos || (mais && mais.tem)
          ? html`<label class="field">
                <span class="flabel">${rotulo("message-circle")}Para conversar</span>
                <select class="select" aria-label="IA para conversar" @change=${(e) => this._chooseAi(e.target.value)}>
                  <option value="" ?selected=${!sel}>${temHA() ? "Padrão do Home Assistant" : "Escolha uma"}</option>
                  ${this._opcoesIa(ents, sel)}
                </select>
              </label>
              <label class="field">
                <span class="flabel">${rotulo("scan-text")}Para ler fotos e PDFs</span>
                <select class="select" aria-label="IA para ler fotos e PDFs" @change=${(e) => this._chooseAi(e.target.value, "ai_photos")}>
                  <option value="" ?selected=${!selPhotos}>Igual à de conversar</option>
                  ${this._opcoesIa(ents.filter((e) => e.images || e.id === selPhotos), selPhotos, ents)}
                </select>
              </label>
              ${mais ? mais.campo : nothing}`
          : nothing}
        ${/* os passos são para quem não tem IA (ou uma que leia fotos): com ela fora do ar, o motivo, em cima, já diz o que fazer */ ""}
        ${!ai.sem_ia && !(ai.ready && !ai.images)
          ? nothing
          : html`<div class="steps-box">
              <b>Como configurar</b>
              <ol class="steps">
                ${!temHA() ? window.appsDoSite.casa().passosIa.map((p) => html`<li>${p}</li>`) : html`<li>No Home Assistant, abra Configurações › Dispositivos e serviços › Adicionar integração.</li>
                <li>Escolha a IA: Anthropic para o Claude, OpenAI, Google Gemini ou Ollama, que roda em casa e é de graça. Cole a chave quando o Home Assistant pedir.</li>
                <li>Na integração, adicione uma tarefa de IA. Para ler fotos, escolha um modelo que entenda imagens.</li>
                <li>Volte aqui e escolha essa IA na lista.</li>`}
              </ol>
            </div>`}
        </div></div>
        ${/* o Verificar de novo fora do quadro recuado, no fim do cartão, com a mesma largura e o mesmo lado dos outros botões */ ""}
        <div class="ai-actions"><button class="btn outline" ?disabled=${this._aiChecking} @click=${() => this._refreshAi()}>${icon("rotate-ccw")}Verificar de novo</button></div>
      </div>`;
    }

    // ------------------------------------------------------------ Uso da IA

    /** The calls counted by the server (uso_ia.json). */
    async _loadUsage() {
      if (!this._sabe("aiUsage")) return;
      try {
        this._usage = await this._pede("aiUsage");
        this._usageErro = "";
      } catch (err) {
        this._usageErro = naoVeio(err, APP.nome); // o que já tinha chegado continua na tela
      }
      this.requestUpdate();
    }

    /** O cartão do que não carregou: a frase e o Tentar de novo. */
    _naoChegou(id, head, texto, deNovoJa) {
      return html`<div class="panel ${id === "uso-ia" ? "uso-panel " : ""}nao-veio" id=${id}>${head}<p>${texto}</p><button type="button" class="btn outline" @click=${() => { this.requestUpdate(); deNovoJa(); }}>${icon("rotate-ccw")}Tentar de novo</button></div>`;
    }

    _renderUsage() {
      const ai = this._aiInfo();
      const head = this._secHead("chart-column", "Uso da IA", `Quantas vezes o ${APP.nome} usou a IA, dia a dia.`);
      // sem a resposta do app, o «Carregando…» não acabava
      if (this._usageErro && !this._usage) return this._naoChegou("uso-ia", head, this._usageErro, () => ((this._usageErro = ""), this._loadUsage()));
      return usagePanel({
        u: this._usage,
        day: this._usageDay,
        onDay: (d) => ((this._usageDay = d), this.requestUpdate()),
        head,
        app: APP.nome,
        using: [ai.using && ai.using.id, ai.photos && ai.photos.id], // a de conversar e a de ler fotos: o consumo de cada uma
        names: Object.fromEntries((ai.entities || []).map((e) => [e.id, e.name])),
        kinds: USO_NOMES,
      });
    }

    // ------------------------------------------------------------ os outros pedidos

    /** Sobre › Novidades da versão: o CHANGELOG.md da imagem, pelo servidor; sem a resposta, o cartão não aparece. */
    async _loadNovidades() {
      if (this._novidades || !this._sabe("novidades")) return;
      try {
        this._novidades = (await this._pede("novidades")).versoes;
      } catch {
        return; // na próxima vez que o Sobre abrir
      }
      this.requestUpdate();
    }

    /** Memória da IA: the command of the server (get, add, del) -> {lista, max}. */
    _memoriaIaCall(acao, payload = {}) {
      return this._pede("memoriaIa", acao, payload);
    }

    /** Quem abre este app: o servidor (access.js). */
    _acessoCall(corpo) {
      return this._pede("acesso", corpo);
    }
  };
