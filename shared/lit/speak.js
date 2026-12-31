// O Falar: o microfone, a transcrição (o servidor manda para a fala para texto da casa) e o passo da janela.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { icon } from "../helpers/icon.js";
import { APP } from "../core/app.js";
import { ServerCalls } from "../core/server-calls.js";
import { Recorder, micError, talkFor, VOICE_MAX_S, VOICE_RATE } from "./voice.js";

export const SpeakBase = (Base) =>
  class extends ServerCalls(Base) {
    /** A janela do Falar continua aberta? */
    _speaking() {
      return !!this._form;
    }

    /** O que foi dito vai como uma mensagem colada: a IA lê, e a pessoa revisa. */
    _heard(text) {
      this._setForm({ text, heard: text });
      this._readText();
    }

    /** Falar: the microphone opens; Pronto sends what was said to the speech-to-text and the text to the AI. */
    async _startVoice() {
      if (this._rec || !this._form) return;
      this._setForm({ step: "voice", rec: "starting", secs: 0, level: 0, error: null, heard: "" });
      talkFor(this._app("falar_minutos", null));
      const rec = new Recorder((lvl) => (this._voiceLevel = lvl));
      this._rec = rec;
      try {
        await rec.start();
      } catch (err) {
        rec.cancel();
        if (this._rec === rec) this._rec = null;
        if (this._form && this._form.step === "voice") this._setForm({ rec: "off", error: micError(err) });
        return;
      }
      if (this._rec !== rec || !this._form || this._form.step !== "voice") return rec.cancel();
      this._setForm({ rec: "on" });
      clearInterval(this._recTimer);
      this._recTimer = setInterval(() => {
        if (this._rec !== rec) return clearInterval(this._recTimer);
        const secs = rec.seconds();
        this._setForm({ secs, level: this._voiceLevel || 0 });
        if (secs >= VOICE_MAX_S) this._finishVoice();
      }, 120);
    }

    async _finishVoice() {
      const rec = this._rec;
      if (!rec) return;
      clearInterval(this._recTimer);
      this._rec = null;
      const pcm = rec.stop();
      if (pcm.length < VOICE_RATE * 0.4) {
        this._setForm({ rec: "off", error: "Não ouvi nada. Toque no microfone e fale." });
        return;
      }
      const token = (this._importToken = (this._importToken || 0) + 1);
      this._setForm({ step: "loading", error: null, prevStep: "voice", loadingText: "Transcrevendo o que você disse…" });
      try {
        const r = await this._asks("voiceText", pcm);
        if (this._importToken !== token || !this._speaking()) return;
        this._heard(r.text);
      } catch (err) {
        if (this._importToken !== token || !this._speaking()) return;
        this._setForm({ step: "voice", rec: "off", error: this._says(err, APP.naoTranscreveu) });
      }
    }

    _stopVoice() {
      clearInterval(this._recTimer);
      if (this._rec) this._rec.cancel();
      this._rec = null;
    }

    /** head: o alto da janela; exemplo: o que dizer; vai: para onde vai; soMostra: ouvindo, o círculo só mostra a voz, e quem
     *  termina é o Pronto, embaixo. */
    _renderVoiceBody(head, { exemplo: example, vai: goes = nothing, soMostra: showOnly = false }) {
      const f = this._form;
      const v = this._voice || {};
      const on = f.rec === "on";
      const mm = Math.floor((f.secs || 0) / 60);
      const ss = String(Math.floor((f.secs || 0) % 60)).padStart(2, "0");
      const level = on ? (f.level || 0).toFixed(2) : 0;
      return html`
        ${head}
        <div class="voice ${on ? "on" : ""}">
          ${on && showOnly
            ? html`<div class="voice-mic" style="--lvl:${level}" aria-hidden="true"><span class="voice-ring"></span>${icon("mic")}</div>`
            : html`<button class="voice-mic" style="--lvl:${level}" aria-label=${on ? "Pronto: enviar o que falei" : "Começar a falar"} @click=${() => (on ? this._finishVoice() : this._startVoice())}><span class="voice-ring"></span>${icon(on ? "check" : "mic")}</button>`}
          <div class="voice-state">${on ? html`<b>Ouvindo…</b> <span class="voice-time">${mm}:${ss}</span>` : f.rec === "starting" ? "Abrindo o microfone…" : "Toque no microfone e fale"}</div>
          <p class="voice-hint">${on ? (showOnly ? "Toque em Pronto quando terminar." : "Toque de novo quando terminar.") : html`Por exemplo: ${example}.`}</p>
          ${goes}
        </div>
        ${f.error ? html`<div class="imp-error">${icon("circle-alert")}<span>${f.error}</span></div>` : nothing}
        ${v.ready ? nothing : html`<p class="sheet-note">${v.reason || ""}</p>`}
        <div class="sheet-actions">
          <button class="btn primary" ?disabled=${!on} @click=${() => this._finishVoice()}>${icon("sparkles")}Pronto</button>
        </div>
      `;
    }

    /**
     * O Falar (e o Transcrevendo… depois dele): a janela pequena, até 440 px no computador, também quando é um passo da janela larga de adicionar;
     * nos outros passos, a largura de sempre.
     */
    _stepSpeak() {
      const f = this._form || {};
      return this._sheet === APP.janelaIa && (f.step === "voice" || (f.step === "loading" && f.prevStep === "voice"));
    }
  };
