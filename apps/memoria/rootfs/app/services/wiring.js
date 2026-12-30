// As peças que se falam: a descrição das fotos, a gravação de conversa, as ferramentas do CorrerIA, o InventarIA e o aviso às telas
// abertas. (Fora do context.js, que abre primeiro e não conhece nenhuma delas.)
import { default as path } from "node:path";
import { VERSION } from "../helpers/version.js";
import { noticeFor } from "./private.js";
import { AI_CASES, PhotoReader } from "../ai/look-at-photos.js";
import { Correria } from "../shared/correria.js";
import { Integration, NOTES_ROUTE } from "../integrations/shared-now.js";
import { Inventaria } from "../integrations/inventaria.js";
import { Recordings, viaCorreria } from "../data/recordings.js";
import { appsDialogs } from "../integrations/app-windows.js";
import { log } from "../shared/http.js";
import { screen, featuresHere, newFromHere } from "../integrations/notebook-screen.js";
import { merged, toScreen, screenData, leuInventaria } from "../integrations/inventory-screen.js";
import { ofPerson } from "./people.js";
import { RECORD_HOURS } from "./block-days.js";
import {
  DEV, PORT, DATA_DIR, SHARE_DIR, store, outside, ai, aiOff, offError, sensor, usage, countAi, photos, correriaOn, roomsOn, equipsOn, assetsOn,
  watchers,
} from "./context.js";

export const lookAt = new PhotoReader({
  store: outside, fotos: photos, log,
  chave: () => (store.data.app.fotos_ia && !aiOff() ? { desde: store.data.app.fotos_ia, ate: store.data.app.fotos_ate } : null),
  mudou: (page) => broadcast({ kind: "page", page }),
  ler: async (photo) => {
    const started = Date.now();
    try {
      const out = await ai.olhar(photo);
      countAi("olhar", { entity: out.entity, output: out.texto.length, images: 1, started, uso: out.uso });
      return out.texto;
    } catch (err) {
      if (!AI_CASES.includes(err.code)) countAi("olhar", { images: 1, started, err });
      throw err;
    }
  },
});
export const correria = new Correria({
  about: { app: "memoria", nome: "MemorIA", assunto: "anotações em blocos (cadernos): folhas, categorias e links" },
  dir: SHARE_DIR, dataDir: DATA_DIR, port: PORT, version: VERSION, log, enabled: () => correriaOn(),
  url: process.env.MEMORIA_URL_INTERNA || "",
  // E o recursos (o que está ligado aqui, com os ids da família: categorias, comodos, equipamentos, bens e ia)
  extra: () => ({ ...(screen ? { tela: screen } : {}), novos: newFromHere(), recursos: featuresHere() }),
});
// O Gravar conversa (data/recordings.js). O som vai ao Gemini do CorrerIA, que separa as vozes, e a IA de conversar daqui resume; a folha nasce no
// bloco escolhido, por quem gravou
export const voices = viaCorreria(correria, usage);
export const recordings = new Recordings({
  dir: path.join(DATA_DIR, "gravacoes"), log, vozes: voices, mudou: () => broadcast(recordScreen()), horas: () => store.data.app.gravar_horas || RECORD_HOURS,
  ...(DEV && process.env.MEMORIA_GRAVAR_ESPERA ? { esperas: [Number(process.env.MEMORIA_GRAVAR_ESPERA)] } : {}),
  resumir: async (text, at) => {
    if (aiOff()) throw offError();
    const started = Date.now();
    try {
      const r = await ai.gravada(text, at);
      countAi("resumo", { entity: r.entity, input: text.length, output: r.resumo.length, started, uso: r.uso });
      return r;
    } catch (err) {
      if (err.code !== "no_ai") countAi("resumo", { input: text.length, started, err });
      throw err;
    }
  },
  criar: (block, texts, who) => {
    if (!store.data.blocks.some((b) => b.id === block)) throw Object.assign(new Error("O bloco desta gravação foi apagado. Traga ele de volta em Mais › Configurações › Dados e toque em Tentar de novo."), { code: "gone" });
    const sheets = texts.map((text) => store.withAuthor(who, () => store.savePage({ block: block, text })));
    for (const page of sheets) broadcast({ kind: "page", page, quem: who });
    return sheets[0].id;
  },
});
/** O Gravar conversa na tela: da (o CorrerIA separa as vozes), as gravações e os apps que recebem uma linha do O que fazer. */
/** Quantos MB livres há onde as gravações ficam; null quando o disco não diz. */
function freeForRecording() {
  try {
    return Math.floor(recordings.livre() / 1048576);
  } catch {
    return null;
  }
}
export const recordScreen = () => ({ kind: "gravacoes", da: voices.segundos() > 0, aviso: voices.aviso(), gravacoes: recordings.lista(), livre: freeForRecording(), janelas: appsDialogs(path.dirname(SHARE_DIR)) });
// the other apps of the family (the CronologIA): what holds now, always on, with the key of share/memoria/integracao.json 1.86.0: o arquivo leva
// também as anotacoes (a rota das anotações de um equipamento), só com Usar equipamentos ligado: e a tela (o endereço da tela no navegador), para a
// ficha do item abrir a janela Nova folha daqui (<tela>/?novo=folha&janela=1&equipamento=<id>&nome=<nome>)
export const integration = new Integration({ dataDir: DATA_DIR, shareDir: SHARE_DIR, port: PORT, version: VERSION, log, extra: () => (equipsOn() ? { anotacoes: NOTES_ROUTE, ...(screen ? { tela: screen } : {}) } : {}) });
export const inventaria = new Inventaria({ shareDir: path.dirname(SHARE_DIR), log, enabled: roomsOn, items: equipsOn, bens: assetsOn, onChange: () => leuInventaria() });

/** Avisa as telas. `antes`: como o bloco ou a folha era, para quem deixou ou passou a ver (services/private.js). */
export function broadcast(event, before) {
  const e = screenData(event);
  const goes = merged.size ? { ...e, ...(e.block ? { block: toScreen(e.block) } : {}), ...(e.data ? { data: screenData(e.data) } : {}) } : e;
  for (const w of watchers) {
    const dele = noticeFor(goes, store.data, w.session.user.id, before);
    if (dele) w.session.event(w.id, ofPerson(dele, w.session.user.id));
  }
  sensor.changed();
}
