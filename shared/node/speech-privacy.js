// Para onde vai o áudio de cada fala para texto de fora: a frase que a tela mostra embaixo da escolha. O CorrerIA põe a de hoje no central.json; com um CorrerIA
// antigo, vale a que veio com o módulo. O mesmo que o shared/python/speech_privacy.py.
import fs from "node:fs";

const BUNDLED = JSON.parse(fs.readFileSync(new URL("../tables/speech-privacy.json", import.meta.url), "utf8")).data;
const isNotice = (value) => typeof value === "string" && value.length >= 10 && value.length <= 240 && !/[<\p{Cc}]/u.test(value);

/** A frase da ia (correria.gemini, correria.chatgpt). */
export const speechNotice = (ia, said) => (isNotice(said) ? said : BUNDLED[String(ia).replace(/^correria\./, "")] || "");
