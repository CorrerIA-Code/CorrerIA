// Falar: o gravador do microfone (voice-recorder.js) e os nomes das IAs do CorrerIA na fala para texto.
export { Recorder, talkFor, VOICE_MAX_S, VOICE_RATE, micError } from "./voice-recorder.js";

/** The AIs of the CorrerIA in the fala para texto: the name when it left the list. */
export const CENTRAL_SPEECH = { "correria.gemini": "Gemini (pelo CorrerIA)", "correria.chatgpt": "ChatGPT (pelo CorrerIA)" };
