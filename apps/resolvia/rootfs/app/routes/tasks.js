// O que o app guarda de cada tarefa.
import { default as fs } from "node:fs";
import { default as path } from "node:path";
import { PHOTO_RE, photoList } from "../data/store.js";
import { CAMPOS } from "../services/por-tarefa.js";
import { abre } from "../shared/acesso.js";
import {
  SHARE_DIR, store, PHOTO_DIR, ANEXO_TIPO, notebook, pedidos, ha, avisarDados, historico, placar, roomsOn, itemsOn, folhas, consertosTela,
  ai, correriaOn,
} from "../services/context.js";
import { inventaria } from "../services/wiring.js";
import { sweepPhotos } from "../services/copies.js";
import { palpitaTempos, guardaConserto, roomsState, roomsFromEquips, pessoasDaDivisao, gravaDivisao } from "../services/house.js";
import { sendPoints, pointsDone, pointsState } from "../services/points.js";
import { chegar } from "../services/alerts.js";
import { isTodo } from "../services/lists.js";
import { anexosInfo } from "./photos.js";
import { publishPresence } from "../integrations/presence.js";

// 2.193.0 (por-tarefa.js): quanto tempo cada tarefa leva e o que ficou para depois
const daTarefaTela = () => Object.fromEntries(Object.keys(CAMPOS).map((c) => [c, store.data[c] || {}]));
// O Mandar ao Gemini Notebook aparece só com o CorrerIA ligado aqui e conectado ao Gemini Notebook lá
const nbOn = () => correriaOn() && notebook.conectado();
const notebookTela = () => notebook.paraTela(store.photosInUse(), nbOn());

/** O que o app guarda de cada tarefa: cômodo, equipamento, passos, fotos, pontos, quem conserta, quem divide. */
export const taskRoutes = {
  // ---- Recompensas: points per task, given to the CronologIA scoreboard
  // ---- Cômodos do InventarIA
  "resolvia/rooms/get"(id) {
    if (inventaria.state.erro) inventaria.refresh().catch(() => {});
    return this.result(id, roomsState());
  },

  // A new name or another list: the rooms and the items kept go along, with the options on or off
  "resolvia/place/move"(id, type, msg) {
    if (store.movePlace(msg.entity_id, String(msg.summary || ""), msg.to_entity_id, String(msg.to_summary || ""))) publishPresence();
    return this.result(id, roomsState());
  },

  async "resolvia/rooms/refresh"(id) {
    await inventaria.refresh();
    return this.result(id, roomsState());
  },

  "resolvia/equips/set"(id, type, msg) {
    if (!itemsOn()) return this.error(id, "equips_off", "Os equipamentos estão desligados em Mais › Configurações › Integrações.");
    // equips: the list of items of the task ([] removes); equip: one item (older screens)
    const value = Array.isArray(msg.equips) ? msg.equips.map(String) : msg.equip ? String(msg.equip) : null;
    store.setEquip(msg.entity_id, String(msg.summary || ""), value, msg.previous_summary == null ? null : String(msg.previous_summary));
    roomsFromEquips(msg.entity_id, String(msg.summary || ""));
    publishPresence();
    return this.result(id, roomsState());
  },

  "resolvia/rooms/set"(id, type, msg) {
    if (!roomsOn()) return this.error(id, "rooms_off", "Os cômodos estão desligados em Mais › Configurações › Integrações.");
    // rooms: the list (several when the items of the task are in several rooms); room: one (older screens)
    const rooms = Array.isArray(msg.rooms) ? msg.rooms.map(String) : msg.room ? String(msg.room) : null;
    store.setRoom(msg.entity_id, String(msg.summary || ""), rooms, msg.previous_summary == null ? null : String(msg.previous_summary));
    publishPresence();
    return this.result(id, roomsState());
  },

  // ---- Serviço externo: tasks done by someone from outside ({ext: {todo.x: {task key: true | "who"}}})
  "resolvia/external/get"(id) {
    return this.result(id, { ext: store.external });
  },

  "resolvia/external/set"(id, type, msg) {
    store.setExternal(msg.entity_id, String(msg.summary || ""), msg.value == null ? null : msg.value, msg.previous_summary == null ? null : String(msg.previous_summary));
    return this.result(id, { ext: store.external });
  },

  // ---- Quem consertou ({consertos: [...], gerencia: dá para lançar o gasto lá})
  "resolvia/consertos/get"(id) {
    return this.result(id, consertosTela());
  },

  async "resolvia/consertos/set"(id, type, msg) {
    // o mesmo pedido mandado duas vezes vale um (o gasto não entra em dobro)
    return this.result(id, await pedidos.faz(msg.n, () => guardaConserto(msg.conserto, msg.gasto === true, msg.volta === true)));
  },

  "resolvia/consertos/del"(id, type, msg) {
    store.delConserto(String(msg.conserto || ""));
    avisarDados({ consertos: true });
    publishPresence();
    return this.result(id, consertosTela());
  },

  // ---- Quanto tempo cada tarefa leva e as paradas que ficaram para depois ({tempos, depois}: por-tarefa.js)
  "resolvia/tarefa/get"(id) {
    return this.result(id, daTarefaTela());
  },

  "resolvia/tarefa/set"(id, type, msg) {
    store.poeNasTarefas(String(msg.campo || ""), (Array.isArray(msg.itens) ? msg.itens : []).slice(0, 500).map((i) => ({ ...i, summary: String(i.summary || "") })));
    avisarDados({ tarefa: true });
    return this.result(id, daTarefaTela());
  },

  // ---- Como se faz ({tem, abre} do MemorIA; com lista, {folhas: [{id, titulo, bloco}]} para escolher, ou o erro)
  async "resolvia/folhas/get"(id, type, msg) {
    const out = { ...folhas.estado(), erro: "" };
    if (!abre(SHARE_DIR, "memoria", this.user.id)) return this.result(id, { ...out, abre: null, fechado: true });
    if (msg.lista === true) {
      try {
        out.folhas = await folhas.lista();
      } catch (err) {
        out.erro = err.message;
      }
    }
    return this.result(id, out);
  },

  // ---- Dividir as tarefas: quem está em casa; grava {itens: [{entity_id, summary, quem}], avisar}
  async "resolvia/dividir/pessoas"(id) {
    await ha.whenReady();
    return this.result(id, await pessoasDaDivisao());
  },

  async "resolvia/dividir"(id, type, msg) {
    const falhou = await gravaDivisao(msg.itens, msg.avisar === true);
    return this.result(id, { ...daTarefaTela(), falhou });
  },

  // Tenho um tempinho: o palpite da IA para as que não têm tempo ([{key: "todo.x|nome", lista, texto}])
  async "resolvia/tarefa/tempos_ia"(id, type, msg) {
    if (store.prefs.app.ai_off) return this.error(id, "ai_off", "A IA está desligada. Ligue em Mais › Configurações › Integrações › Usar IA.");
    await palpitaTempos(msg.itens);
    return this.result(id, daTarefaTela());
  },

  // ---- Os passos de uma tarefa ({passos: {todo.x: {task key: [{t, f}]}}})
  "resolvia/passos/get"(id) {
    return this.result(id, { passos: store.passos });
  },

  "resolvia/passos/set"(id, type, msg) {
    store.setPassos(msg.entity_id, String(msg.summary || ""), msg.passos, msg.previous_summary == null ? null : String(msg.previous_summary));
    avisarDados({ passos: true });
    publishPresence();
    return this.result(id, { passos: store.passos });
  },

  "resolvia/passos/marcar"(id, type, msg) {
    if (!store.marcaPasso(msg.entity_id, String(msg.summary || ""), String(msg.passo || ""), msg.feito === true)) return this.error(id, "gone", "Este passo não está mais na tarefa.");
    avisarDados({ passos: true });
    return this.result(id, { passos: store.passos });
  },

  // ---- Quando chegar em ({chegar: {todo.x: {task key: ["zone.mercado"]}}, lugares: [{id, nome}]}); sem: de quem falta o celular ou a localização
  "resolvia/chegar/get"(id) {
    return this.result(id, { chegar: store.chegar, lugares: chegar.lista() });
  },

  async "resolvia/chegar/sem"(id, type) {
    return this.result(id, { sem: await chegar.sem(await ha.send({ type: "get_states" })) });
  },

  "resolvia/chegar/set"(id, type, msg) {
    store.setChegar(msg.entity_id, String(msg.summary || ""), msg.lugares, msg.previous_summary == null ? null : String(msg.previous_summary));
    avisarDados({ chegar: true });
    return this.result(id, { chegar: store.chegar, lugares: chegar.lista() });
  },

  // ---- The photos of a task ({photos: {todo.x: {task key: ["file.jpg"]}}}) 2.161.0: info, what the screen shows of each attachment; notebook, the
  // Mandar ao Gemini Notebook
  "resolvia/photos/get"(id) {
    return this.result(id, { photos: store.photos, info: anexosInfo(), notebook: notebookTela() });
  },

  // Apagar of an attachment that is in no task yet (Novo item): the file goes now
  "resolvia/anexos/apagar"(id, type, msg) {
    const file = String(msg.file || "");
    if (!PHOTO_RE.test(file)) return this.error(id, "not_found", "Esse anexo não existe.");
    if (!store.photosInUse().has(file)) sweepPhotos([file]);
    return this.result(id, null);
  },

  // Ler com a IA um anexo guardado: sugestões do nome e do prazo, que a pessoa confirma uma por uma
  async "resolvia/anexos/ler"(id, type, msg) {
    if (store.prefs.app.ai_off) return this.error(id, "ai_off", "A IA está desligada. Ligue em Mais › Configurações › Integrações › Usar IA.");
    const file = String(msg.file || "");
    let data;
    try {
      data = PHOTO_RE.test(file) ? fs.readFileSync(path.join(PHOTO_DIR, file)) : null;
    } catch {
      data = null;
    }
    if (!data) return this.error(id, "not_found", "Esse anexo não existe mais.");
    const out = await ai.lerAnexo({ mime: ANEXO_TIPO[path.extname(file).slice(1)], data });
    if (store.prefs.app.due_off === true) delete out.sugestoes.prazo;
    return this.result(id, out);
  },

  // Mandar ao Gemini Notebook (só com o CorrerIA ligado e conectado ao Gemini Notebook lá)
  "resolvia/notebook/mandar"(id, type, msg) {
    if (!nbOn()) return this.error(id, "notebook_off", "O Gemini Notebook não está conectado no CorrerIA.");
    const file = String(msg.file || "");
    if (!PHOTO_RE.test(file) || !store.photosInUse().has(file)) return this.error(id, "not_found", "Salve o item com o anexo antes de mandar.");
    let data;
    try {
      data = fs.readFileSync(path.join(PHOTO_DIR, file));
    } catch {
      return this.error(id, "not_found", "Esse anexo não existe mais.");
    }
    const tarefa = String(msg.titulo || "").replace(/\s+/g, " ").trim().slice(0, 120);
    const nome = store.anexoMeta(file).nome || `Anexo ${path.extname(file).slice(1).toUpperCase()}`;
    notebook.mandar(file, data, tarefa ? `${tarefa} — ${nome}` : nome);
    return this.result(id, { notebook: notebookTela() });
  },

  "resolvia/photos/set"(id, type, msg) {
    const summary = String(msg.summary || "");
    const previous = msg.previous_summary == null ? null : String(msg.previous_summary);
    let files = photoList(msg.photos).filter((f) => fs.existsSync(path.join(PHOTO_DIR, f)));
    // antes: as fotos que a tela via ao abrir a tarefa. A que chegou depois (a anexar_foto do CorrerIA) a tela não
    // tirou: fica, no fim (antes, a tela velha a mandava embora e o sweepPhotos apagava o arquivo)
    if (Array.isArray(msg.antes)) {
      const viu = new Set(photoList(msg.antes));
      const tem = [...store.photosFor(msg.entity_id, summary), ...(previous != null ? store.photosFor(msg.entity_id, previous) : [])];
      files = photoList([...files, ...tem.filter((f) => !viu.has(f))]);
    }
    sweepPhotos(store.setPhotos(msg.entity_id, summary, files, previous));
    publishPresence(); // Quantos anexos a tarefa tem, para o CronologIA
    return this.result(id, { photos: store.photos, info: anexosInfo(), notebook: notebookTela() });
  },

  "resolvia/points/get"(id) {
    return this.result(id, pointsState(this.user.id));
  },

  "resolvia/points/set"(id, type, msg) {
    store.setPoints(msg.entity_id, String(msg.summary || ""), msg.points, msg.previous_summary == null ? null : String(msg.previous_summary));
    publishPresence();
    return this.result(id, pointsState(this.user.id));
  },

  /**
   * A task was completed (or reopened) here. {entity_id, uid, summary, done, quem?}
   * -> {points: 0} | {ask: true, points, participantes} | {key, who, points, participantes}
   */
  async "resolvia/points/done"(id, type, msg) {
    if (!isTodo(msg.entity_id) || typeof msg.uid !== "string" || !msg.uid) return this.recusar(id, "invalid_format", "item inválido");
    return this.result(id, await pointsDone({ ...msg, userId: this.user.id }));
  },

  async "resolvia/points/reassign"(id, type, msg) {
    const who = placar.participant(String(msg.quem || ""));
    if (!who || !/^(resolvia|espelho)\|todo\.[a-z0-9_]+\|/.test(String(msg.key || ""))) return this.error(id, "invalid_format", "Essa pessoa não está no placar.");
    await sendPoints({ acao: "trocar", chave: String(msg.key), quem: who });
    const k = /^(?:resolvia|espelho)\|(todo\.[a-z0-9_]+)\|([^|]+)/.exec(String(msg.key));
    historico.quem(k[1], k[2], who); // O Foi Beto também no Concluídas por pessoa
    return this.result(id, { who });
  },
};
