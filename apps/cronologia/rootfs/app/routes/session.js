// A tela aberta (o WebSocket): quem é, o que pode pedir e as rotas de cada pedido.
import { ingressUrl } from "../services/home.js";
import { VERSION } from "../helpers/version.js";
import { ler as lerNovidades } from "../shared/release-notes.js";
import { abre } from "../shared/access.js";
import { asActor } from "../helpers/actor.js";
import { SessionBase } from "../shared/session.js";
import {
  DEV, SHARE_DIR, store, ha, pedido, dizer, ai, calStates, calWatchers, prefWatchers, homeWatchers, mandaHome, soQuemAdministra,
} from "../services/context.js";
import { gerencia, home } from "../services/wiring.js";
import { registryState, loadStates, registry } from "../services/calendars.js";
import { checkRoutes } from "./checks.js";
import { eventRoutes, calendarRoutes } from "./events.js";
import { scoreRoutes, taskRoutes } from "./score.js";
import { dataRoutes } from "./data.js";
import { aiRoutes } from "./ai.js";
import { alertRoutes, healthRoutes, flightRoutes } from "./health.js";
import { footballRoutes } from "./football.js";

// ------------------------------------------------------------------ browser side

const NOVIDADES = lerNovidades(); // o CHANGELOG.md não muda com o app aberto

/** O que só quem administra o Home Assistant faz (shared/admin-only.js): Restaurar, Começar do zero e, a chave dos voos e a do futebol (o Importar é no /api/import). */
const SO_QUEM_ADMINISTRA = { "cronologia/versions/restore": "restaurar", "cronologia/backups/restore": "restaurar", "cronologia/data/reset": "zerar", "cronologia/voos/chave": "chaves", "cronologia/football/key": "chaves" };

export class Session extends SessionBase {
  constructor(ws, headers) {
    let user = { id: headers["x-remote-user-id"] || "", name: headers["x-remote-user-display-name"] || headers["x-remote-user-name"] || "" };
    // dev only (tests): the browser can't send the ingress headers on a WebSocket
    if (DEV && !user.id && process.env.CRONOLOGIA_DEV_USER_ID) user = { id: process.env.CRONOLOGIA_DEV_USER_ID, name: process.env.CRONOLOGIA_DEV_USER_NAME || "" };
    super(ws, user, [ha, store.arquivo]); // without Home Assistant, and with the data that did not open, the screen says so
    this.vigias = [calWatchers, prefWatchers, homeWatchers];
  }
  pedido(fn) {
    // the Extrato of the placar says who did it: the person of this Home Assistant user
    const person = home.personOfUser(this.user.id, this.user.name) || this.user.name || "";
    return asActor({ by: home.participant(person) || person }, () => pedido(fn));
  }
  falhou(id, type, err) {
    this.error(id, err.code || "failed", dizer(err));
  }

  /** A pessoa abre este outro app da casa? */
  abre(app) {
    return abre(SHARE_DIR, app, this.user.id);
  }

  get rotas() {
    return ROTAS;
  }
  async recusa(type) {
    // Restaurar e começar do zero, só quem administra
    return Object.hasOwn(SO_QUEM_ADMINISTRA, type) ? soQuemAdministra(this.user.id, SO_QUEM_ADMINISTRA[type]) : null;
  }
}

/** Abrir a tela e acompanhar o que muda. */
export const sessionRoutes = {
  ping(id) {
    return this.send({ id, type: "pong" });
  },

  // O Sobre › Novidades da versão, o que o CHANGELOG.md diz
  "cronologia/novidades"(id) {
    return this.result(id, { versoes: NOVIDADES });
  },

  async "cronologia/bootstrap"(id) {
    await ha.whenReady(0); // for as long as it takes: the screen says what it waits for
    if (!calStates.size) await loadStates().catch(() => {});
    const [reg, aiStatus] = await Promise.all([registry(), ai.status().catch((err) => ({ ready: false, images: false, entities: [], reason: err.message }))]);
    return this.result(id, {
      version: VERSION,
      user: { ...this.user, person: home.personOfUser(this.user.id, this.user.name) },
      time_zone: process.env.TZ || null,
      // Opções › Atalho no celular: the path of the panel (null outside Home Assistant)
      atalho: ingressUrl(),
      ai: aiStatus,
      prefs: store.prefs,
      med_info: store.allMedInfo(),
      states: Object.fromEntries(calStates),
      entities: reg.entities,
      devices: reg.devices,
    });
  },

  "cronologia/home/subscribe"(id) {
    const w = this.watch(homeWatchers, id);
    this.result(id);
    if (home.index) mandaHome(w, home.index);
    else home.changed();
    gerencia.refresh().catch(() => {});
    return;
  },

  async "cronologia/registry"(id) {
    registryState.cache = null;
    return this.result(id, await registry());
  },

  "cronologia/subscribe_calendars"(id) {
    this.watch(calWatchers, id);
    return this.result(id);
  },

  "cronologia/prefs/subscribe"(id) {
    this.watch(prefWatchers, id);
    return this.result(id);
  },

  unsubscribe_events(id, type, msg) {
    const sub = this.subs.get(msg.subscription);
    if (!sub) return this.error(id, "not_found", "Subscription not found.");
    sub.unsubscribe();
    this.subs.delete(msg.subscription);
    return this.result(id);
  },
};

export const ROTAS = { ...sessionRoutes, ...checkRoutes, ...eventRoutes, ...scoreRoutes, ...taskRoutes, ...dataRoutes, ...aiRoutes, ...alertRoutes, ...healthRoutes, ...flightRoutes, ...footballRoutes, ...calendarRoutes };
