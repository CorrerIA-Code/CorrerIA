// As peças que se falam: a descrição das fotos, a gravação de conversa, as ferramentas do CorrerIA, o InventarIA e o aviso às telas
// abertas. (Fora do context.js, que abre primeiro e não conhece nenhuma delas.)
import { default as path } from "node:path";
import { VERSION } from "../helpers/version.js";
import { avisoPara } from "./private.js";
import { CASOS_DA_IA, Olhar } from "../ai/look-at-photos.js";
import { Correria } from "../shared/correria.js";
import { Integracao, NOTES_ROUTE } from "../integrations/shared-now.js";
import { Inventaria } from "../integrations/inventaria.js";
import { Gravacoes, peloCorreria } from "../data/recordings.js";
import { janelasDosApps } from "../integrations/app-windows.js";
import { log } from "../shared/http.js";
import { tela, recursosAqui, novosDaqui } from "../integrations/notebook-screen.js";
import { juntados, paraTela, dadosDaTela, leuInventaria } from "../integrations/inventory-screen.js";
import { daPessoa } from "./people.js";
import {
  DEV, PORT, DATA_DIR, SHARE_DIR, store, fora, ai, aiOff, offError, sensor, usage, countAi, fotos, correriaOn, roomsOn, equipsOn, bensOn,
  watchers,
} from "./context.js";

export const olhar = new Olhar({
  store: fora, fotos, log,
  chave: () => (store.data.app.fotos_ia && !aiOff() ? { desde: store.data.app.fotos_ia, ate: store.data.app.fotos_ate } : null),
  mudou: (page) => broadcast({ kind: "page", page }),
  ler: async (foto) => {
    const started = Date.now();
    try {
      const out = await ai.olhar(foto);
      countAi("olhar", { entity: out.entity, output: out.texto.length, images: 1, started, uso: out.uso });
      return out.texto;
    } catch (err) {
      if (!CASOS_DA_IA.includes(err.code)) countAi("olhar", { images: 1, started, err });
      throw err;
    }
  },
});
export const correria = new Correria({
  about: { app: "memoria", nome: "MemorIA", assunto: "anotações em blocos (cadernos): folhas, categorias e links" },
  dir: SHARE_DIR, dataDir: DATA_DIR, port: PORT, version: VERSION, log, enabled: () => correriaOn(),
  url: process.env.MEMORIA_URL_INTERNA || "",
  // E o recursos (o que está ligado aqui, com os ids da família: categorias, comodos, equipamentos, bens e ia)
  extra: () => ({ ...(tela ? { tela } : {}), novos: novosDaqui(), recursos: recursosAqui() }),
});
// O Gravar conversa (data/recordings.js). O som vai ao Gemini do CorrerIA, que separa as vozes, e a IA de conversar daqui resume; a folha nasce no
// bloco escolhido, por quem gravou
export const vozes = peloCorreria(correria, usage);
export const gravacoes = new Gravacoes({
  dir: path.join(DATA_DIR, "gravacoes"), log, vozes, mudou: () => broadcast(gravarTela()),
  ...(DEV && process.env.MEMORIA_GRAVAR_ESPERA ? { esperas: [Number(process.env.MEMORIA_GRAVAR_ESPERA)] } : {}),
  resumir: async (texto, em) => {
    if (aiOff()) throw offError();
    const started = Date.now();
    try {
      const r = await ai.gravada(texto, em);
      countAi("resumo", { entity: r.entity, input: texto.length, output: r.resumo.length, started, uso: r.uso });
      return r;
    } catch (err) {
      if (err.code !== "no_ai") countAi("resumo", { input: texto.length, started, err });
      throw err;
    }
  },
  criar: (bloco, textos, quem) => {
    if (!store.data.blocks.some((b) => b.id === bloco)) throw Object.assign(new Error("O bloco desta gravação foi apagado. Traga ele de volta em Mais › Configurações › Dados e toque em Tentar de novo."), { code: "gone" });
    const folhas = textos.map((text) => store.comAutor(quem, () => store.savePage({ block: bloco, text })));
    for (const page of folhas) broadcast({ kind: "page", page, quem });
    return folhas[0].id;
  },
});
/** O Gravar conversa na tela: da (o CorrerIA separa as vozes), as gravações e os apps que recebem uma linha do O que fazer. */
export const gravarTela = () => ({ kind: "gravacoes", da: vozes.segundos() > 0, aviso: vozes.aviso(), gravacoes: gravacoes.lista(), janelas: janelasDosApps(path.dirname(SHARE_DIR)) });
// the other apps of the family (the CronologIA): what holds now, always on, with the key of share/memoria/integracao.json 1.86.0: o arquivo leva
// também as anotacoes (a rota das anotações de um equipamento), só com Usar equipamentos ligado: e a tela (o endereço da tela no navegador), para a
// ficha do item abrir a janela Nova folha daqui (<tela>/?novo=folha&janela=1&equipamento=<id>&nome=<nome>)
export const integracao = new Integracao({ dataDir: DATA_DIR, shareDir: SHARE_DIR, port: PORT, version: VERSION, log, extra: () => (equipsOn() ? { anotacoes: NOTES_ROUTE, ...(tela ? { tela } : {}) } : {}) });
export const inventaria = new Inventaria({ shareDir: path.dirname(SHARE_DIR), log, enabled: roomsOn, items: equipsOn, bens: bensOn, onChange: () => leuInventaria() });

/** Avisa as telas. `antes`: como o bloco ou a folha era, para quem deixou ou passou a ver (services/private.js). */
export function broadcast(event, antes) {
  const e = dadosDaTela(event);
  const vai = juntados.size ? { ...e, ...(e.block ? { block: paraTela(e.block) } : {}), ...(e.data ? { data: dadosDaTela(e.data) } : {}) } : e;
  for (const w of watchers) {
    const dele = avisoPara(vai, store.data, w.session.user.id, antes);
    if (dele) w.session.event(w.id, daPessoa(dele, w.session.user.id));
  }
  sensor.changed();
}
