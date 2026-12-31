// The tools of the ResolvIA for the CorrerIA (the WhatsApp, the Claude and the Gemini): read the lists and change
// them. The CorrerIA lists them (GET /api/integracao/ferramentas) and calls one (POST {nome, argumentos, pessoa,
// cliente}); the answer is a text for the AI. The list is in definitions.js, and each subject has its file (task-tools.js, list-tools.js…).
// No AI here: who thinks is the AI of the CorrerIA, the Claude or the Gemini.
// The writes do what the screen does (frontend/src/core/resolvia-panel.js: _saveItem, _toggle, _deleteItem) with the same
// functions of the server: the to-do actions of Home Assistant, the rules of Recurring and what the Store keeps by
// the name of the task (points, rooms, equipment, Serviço externo). The tools follow what is on in the app: without
// points, no points; without rooms, no rooms (the same as the screens).
import { MANUAL } from "./manual.js";
import { unknownArgument } from "../shared/correria.js";
import { line, err } from "./tool-values.js";
import { obj, ALL_ENABLED, toolList } from "./definitions.js";
import { PhotoTools, photosOf } from "./photo-tools.js";
import { ListTools } from "./list-tools.js";
import { TaskTools } from "./task-tools.js";
import { RoomTools } from "./room-tools.js";
import { SuggestTools } from "./suggest-tools.js";
import { OverviewTools } from "./overview-tools.js";
import { OptionTools } from "./option-tools.js";

/** A tool that does not exist (404). */
export class UnknownTool extends Error {
  constructor(name) {
    super(`Ferramenta desconhecida: ${line(name, 60)}.`);
    this.status = 404;
  }
}

export class Tools extends ListTools(TaskTools(RoomTools(SuggestTools(PhotoTools(OverviewTools(OptionTools(Object))))))) {
  /**
   * ctx: {lists() → [{id, name, features, hidden, owner, unavailable, due}] in the order of the app, items(id) → the
   * items of a list (fresh), call(service, data, entityId) → a to-do action of Home Assistant, store, recurring,
   * placar, inventaria, on() → {due, repeat, points, rooms, equips, ext}, userOf(pessoa) → the user id of Home Assistant
   * of that person, pointsPlan(msg) and pointsDone(msg) (the same as resolvia/points/done), roomsFromEquips(list,
   * summary), changed() (tells the CronologIA), now() → ms}.
   */
  constructor(ctx) {
    super();
    this.c = ctx;
    this.mudas = new Set(); // the lists whose last reading failed
  }

  lista() {
    return toolList(this.c.on());
  }

  /** Runs a tool and returns the text for the AI. Throws ToolError (400) or UnknownTool (404). */
  async callFn(name, arguments_, { pessoa: person = null, anexo: attachment = null, anexos: attachments = null } = {}) {
    const a = arguments_ && typeof arguments_ === "object" && !Array.isArray(arguments_) ? { ...arguments_ } : {};
    const on = this.c.on();
    const run = {
      resumo: () => this.resumo(on, person),
      tarefas: () => this.tarefas(a, on),
      relatorio: () => this.relatorio(a, on),
      repeticoes: () => this.repeticoes(on, a),
      consertos: () => this.consertos(on, a),
      guardar_conserto: () => this.storeFix(on, a),
      pontos: () => this.pontos(on, person),
      criar_tarefa: () => this.criar(a, on, photosOf(attachment, attachments)),
      editar_tarefa: () => this.editar(a, on, photosOf(attachment, attachments)),
      concluir_tarefa: () => this.concluir(a, on, person),
      lembrar_alguem: () => this.remindSomeone(a, person),
      apagar_tarefa: () => this.apagar(a),
      apagados: () => this.apagados(),
      trazer_de_volta: () => this.bringBack(a),
      anexar_foto: () => this.attachPhoto(a, attachment, attachments),
      comece_por_aqui: () => this.begin(a, on),
      opcoes: () => this.opcoes(on),
      como_usar: () => this.howUse(a, on),
      mudar_opcoes: () => this.changeOptions(a),
      tirar_fotos: () => this.removePhotos(a),
      anexos: () => this.anexos(a),
      apagar_repeticoes: () => this.deleteRepeats(on),
      fazer_backup: () => this.makeBackup(),
      nova_lista: async () => {
        const no = this.c.adminsOnly && (await this.c.adminsOnly(person, "listas")); // Como na tela (routes/session.js)
        if (no) throw err(no.message);
        return this.newList(a);
      },
      editar_lista: () => this.editList(a, on),
      ler_arquivo: () => this.readFile(a, attachment, attachments),
      alterar_tarefas: () => this.updateSeveral(a, on),
      apagar_tarefas: () => this.deleteSeveral(a),
      dividir_tarefas: () => this.dividir(a),
      agora: () => this.agora(on),
      por_pessoa: () => this.byPerson(on),
      indicadores: () => this.indicadores(a),
    }[String(name || "")];
    if (!run) throw new UnknownTool(name);
    const fields = (isEnabled) => Object.keys((toolList(isEnabled).find((f) => f.nome === String(name)) || { entrada: obj({}) }).entrada.properties);
    const leftover = unknownArgument(a, fields(ALL_ENABLED), fields(on));
    if (leftover) throw err(leftover);
    await this.getToKnow(a, on);
    if (a.de_quem && (name === "editar_lista" ? on.owners : on.dividir)) a.de_quem = await this.whoseIs(a.de_quem);
    return run();
  }

  async howUse(a, on) {
    const question = String(a.pergunta || "").trim().slice(0, 300);
    if (!question) throw err("pergunta: o que a pessoa quer saber fazer no ResolvIA.");
    return MANUAL.resposta(question, await this.opcoes(on));
  }

  now() {
    return new Date(this.c.now());
  }
}
