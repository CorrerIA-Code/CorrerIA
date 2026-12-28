// As opções do app e de cada lista.
import { store, ha } from "../services/context.js";
import { taskSensors, ferramentas } from "../services/wiring.js";
import { dueAlert } from "../services/lists.js";
import { applyApp, peopleNames } from "../services/house.js";
import { lembrarDe } from "../services/alerts.js";
import { pessoaDoUsuario } from "../services/snapshots.js";
import { publishPresence } from "../integrations/presence.js";

/** As opções do app e de cada lista, as pessoas e os avisos. */
export const settingsRoutes = {
  "resolvia/prefs/get"(id) {
    return this.result(id, store.prefs);
  },

  // Nova lista (a janela da tela e o Adicionar do CorrerIA): a mesma nova_lista das ferramentas, só para quem administra o Home Assistant
  async "resolvia/lists/create"(id, type, msg) {
    const cor = typeof msg.color === "string" && msg.color ? { cor: msg.color } : {};
    return this.result(id, { texto: await ferramentas.novaLista({ nome: msg.name, ...cor }) });
  },

  // Avisar o que vence hoje: who gets it (each person; phone: has one tied in Home Assistant; me: the one using the app), and Testar on mine
  async "resolvia/due_alert/people"(id) {
    return this.result(id, (await dueAlert.recipients()).map((r) => ({ id: r.id, name: r.name, phone: r.phones.length > 0, me: !!(this.user.id && r.user_id === this.user.id) })));
  },

  // De quem é (Personalizar): the people of the house and those of the scoreboard of the CronologIA
  async "resolvia/people"(id) {
    return this.result(id, await peopleNames());
  },

  // Lembrar alguém, no Editar item: {entity_id, uid, para: "person.x"}
  async "resolvia/lembrar"(id, type, msg) {
    await ha.whenReady();
    return this.result(id, await lembrarDe(`${msg.entity_id}:${msg.uid}`, String(msg.para || ""), pessoaDoUsuario(this.user.id) || String(this.user.name || "").slice(0, 40)));
  },

  async "resolvia/due_alert/test"(id) {
    return this.result(id, await dueAlert.test(this.user.id));
  },

  "resolvia/prefs/set_list"(id, type, msg) {
    const prefs = store.setListPrefs(msg.entity_id, msg.prefs);
    // dates_info, owner, name, color, hidden: what goes to the other apps (sem_prazo, donos, listas) and the sensors
    publishPresence();
    taskSensors.schedule();
    return this.result(id, prefs);
  },

  "resolvia/prefs/set_app"(id, type, msg) {
    return this.result(id, applyApp(msg.prefs));
  },
};
