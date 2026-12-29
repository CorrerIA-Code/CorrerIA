// A fala para texto da prévia: dois motores de mentira e sempre a mesma frase.
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

export const withVoice = (Base) => class extends Base {
  async voiceStatus() {
    const sel = (this.prefs.app && this.prefs.app.voice_engine) || "";
    const options = [
      { id: "stt.home_assistant_cloud", name: "Home Assistant Cloud" },
      { id: "stt.faster_whisper", name: "faster-whisper" },
    ];
    const e = options.find((o) => o.id === sel) || options[0];
    return { ready: true, engine: e.id, language: "pt-BR", name: e.name, chosen: !!sel, selected: sel, missing: false, options, auto: { engine: options[0].id, name: options[0].name } };
  }

  async voiceText() {
    await wait(700);
    return { text: "Dentista quinta às 15 horas na Clínica Sorriso", engine: "stt.home_assistant_cloud" };
  }
};
