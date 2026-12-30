// As tabelas que mudam por decisão de fora e que o site usa. Uma vez por dia ele baixa a mais nova para a pasta tabelas dos dados; sem internet, vale a que veio com ele.
import path from "node:path";
import { fileURLToPath } from "node:url";
import { TABLE as VERSIONS, checkApiVersions } from "./api-versions.js";
import { LiveTables } from "./live-tables.js";
import { TABLE as PUSH, checkPushServices, isPushService } from "./push-services.js";

const HOUR = 3600000;
const BUNDLED = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "tables");

/** more: o get e a hora de mentira dos testes. */
export function createTables(folder, log, more = {}) {
  const tables = new LiveTables({ valid: { [PUSH]: checkPushServices, [VERSIONS]: checkApiVersions }, bundled: BUNDLED, saved: path.join(folder, "tabelas"), log: { info: log, warn: log }, ...more });
  return Object.assign(tables, { isPushService: (host) => isPushService(tables.data(PUSH), host), apiVersion: (service) => tables.data(VERSIONS)[service] });
}

/** De hora em hora, vê se passou um dia. */
export function keepFresh(tables) {
  tables.refresh();
  return setInterval(() => tables.refresh(), HOUR).unref();
}
