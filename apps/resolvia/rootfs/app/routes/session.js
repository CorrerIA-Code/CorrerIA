// A tela aberta (o WebSocket): quem é, o que pode pedir e as rotas de cada pedido.
import { toScreen, FAILED_MSG } from "../integrations/error-phrase.js";
import { ingressUrl } from "../services/due-alert.js";
import { VERSION } from "../helpers/version.js";
import { read as lerNovidades } from "../shared/release-notes.js";
import { log } from "../shared/http.js";
import { SessionBase } from "../shared/session.js";
import {
  DEV, store, ha, todoStates, itemWatchers, holidaysApi, tablesForScreen, ai, accountOf, adminsOnly, listWatchers, ruleWatchers, dataWatchers,
} from "../services/context.js";
import { recurring, loadStates, registry } from "../services/lists.js";
import { aiRoutes } from "./ai.js";
import { settingsRoutes } from "./settings.js";
import { dataRoutes } from "./data.js";
import { itemRoutes } from "./items.js";
import { taskRoutes } from "./tasks.js";

// Mais › Sobre › Novidades da versão (o CHANGELOG.md não muda com o app aberto)
const NEWS_ITEMS = lerNovidades();
/**
 * What only who administers Home Assistant does (shared/admin-only.js): a new list and Importar, Restaurar and Começar do zero. A child or a guest
 * with a user there opened the app and erased the house.
 */
const ADMINS_ONLY = {
  "resolvia/lists/create": "listas",
  "resolvia/versions/restore": "restaurar",
  "resolvia/backups/restore": "restaurar",
  "resolvia/data/erase": "zerar",
};

// ------------------------------------------------------------------ browser side

export class Session extends SessionBase {
  constructor(ws, headers) {
    const user = {
      id: accountOf(headers),
      // RESOLVIA_DEV_USER_NAME: the same, for the name (Buscar › De quem é starts on who uses the app)
      name: headers["x-remote-user-display-name"] || headers["x-remote-user-name"] || (DEV && process.env.RESOLVIA_DEV_USER_NAME) || "",
    };
    super(ws, user, [ha, store.arquivo]); // without Home Assistant, and with the data that did not open, the screen says so
    this.vigias = [listWatchers, ruleWatchers, itemWatchers, dataWatchers];
  }
  pedido(fn) {
    return ha.pedido(fn);
  }
  falhou(id, type, err) {
    const f = toScreen(err);
    if (f.crua) log.warn(`${err && err.doHA ? "O Home Assistant recusou" : "Não deu certo:"} ${String(type).slice(0, 60)}: ${f.crua}`);
    this.error(id, f.code, f.message);
  }
  /** A request no screen makes (or the one of a page from before an update): why goes to the log. */
  refuse(id, code, why, sentence = FAILED_MSG) {
    log.warn(`Pedido recusado: ${why}`);
    this.error(id, code, sentence);
  }

  get rotas() {
    return ROUTE_LIST;
  }
  async recusa(type) {
    return Object.hasOwn(ADMINS_ONLY, type) ? adminsOnly(this.user.id, ADMINS_ONLY[type]) : null;
  }
  unknown(id, type) {
    this.refuse(id, "unknown_command", `unknown command ${String(type).slice(0, 60)}`, "Não deu certo. Recarregue a página.");
  }
}

/** Abrir a tela e acompanhar o que muda. */
export const sessionRoutes = {
  ping(id) {
    return this.send({ id, type: "pong" });
  },

  async "resolvia/bootstrap"(id) {
    await ha.whenReady(0); // for as long as it takes: the screen says what it waits for
    if (!todoStates.size) await loadStates().catch(() => {});
    const [reg, aiStatus] = await Promise.all([registry(), ai.status().catch((err) => ({ ready: false, images: false, entities: [], reason: toScreen(err).message }))]);
    return this.result(id, {
      version: VERSION,
      ai: aiStatus,
      user: this.user,
      time_zone: process.env.TZ || null,
      // Opções › Atalho no celular: the path of the panel (null outside Home Assistant)
      atalho: ingressUrl(),
      states: Object.fromEntries(todoStates),
      entities: reg.entities,
      devices: reg.devices,
      // Os feriados da BrasilAPI (o ano que falta, a tela calcula)
      feriados: holidaysApi.toScreen(),
      ...tablesForScreen(),
    });
  },

  // Mais › Sobre › Novidades da versão
  "resolvia/novidades"(id) {
    return this.result(id, { versoes: NEWS_ITEMS });
  },

  "resolvia/subscribe_lists"(id) {
    this.watch(listWatchers, id);
    return this.result(id);
  },

  // {ferramenta} each time a tool of the CorrerIA writes; the screen reads what it keeps again
  "resolvia/data/subscribe"(id) {
    this.watch(dataWatchers, id);
    return this.result(id);
  },

  "resolvia/recurring/subscribe"(id) {
    this.watch(ruleWatchers, id);
    this.result(id);
    return this.event(id, { rules: recurring.publicRules() });
  },

  unsubscribe_events(id, type, msg) {
    const sub = this.subs.get(msg.subscription);
    if (!sub) return this.refuse(id, "not_found", "subscription not found");
    sub.unsubscribe();
    this.subs.delete(msg.subscription);
    return this.result(id);
  },
};

export const ROUTE_LIST = { ...sessionRoutes, ...aiRoutes, ...settingsRoutes, ...dataRoutes, ...itemRoutes, ...taskRoutes };
