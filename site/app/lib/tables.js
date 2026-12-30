// As tabelas que mudam por decisão de fora e que o site usa. Uma vez por dia ele baixa a mais nova para a pasta tabelas dos dados; sem internet, vale a que veio com ele.
import path from "node:path";
import { fileURLToPath } from "node:url";
import { TABLE as VERSIONS, checkApiVersions, useApiVersions } from "./api-versions.js";
import { LiveTables } from "./live-tables.js";
import { TABLE as PUSH, checkPushServices, isPushService } from "./push-services.js";
import { TABLE as ERRORS, checkServiceErrors, useServiceErrors } from "./service-errors.js";
import { TABLE as PHONES, checkPhoneCodes, usePhoneCodes } from "./phone-codes.js";
import { TABLE as SIZES, checkPageSizes, usePageSizes } from "./page-sizes.js";
import { WEATHER, ZONES, checkWeather, checkZones, useWeather, useZones } from "./outside-lists.js";

const HOUR = 3600000;
const OWN_SERVICES = ["google_calendar", "google_tasks", "microsoft_graph", "open_meteo", "open_meteo_geocoding", "openweather", "weatherapi"]; // os que o site chama
const BUNDLED = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "tables");

/** more: o get e a hora de mentira dos testes. */
export function createTables(folder, log, more = {}) {
  const uses = { [VERSIONS]: useApiVersions, [ERRORS]: useServiceErrors, [ZONES]: useZones, [WEATHER]: useWeather, [PHONES]: usePhoneCodes, [SIZES]: usePageSizes };
  const tables = new LiveTables({
    valid: { [PUSH]: checkPushServices, [VERSIONS]: checkApiVersions(OWN_SERVICES), [ERRORS]: checkServiceErrors, [ZONES]: checkZones, [WEATHER]: checkWeather, [PHONES]: checkPhoneCodes, [SIZES]: checkPageSizes }, bundled: BUNDLED, saved: path.join(folder, "tabelas"), log: { info: log, warn: log },
    changed: (name) => uses[name] && uses[name](tables.data(name)), ...more,
  });
  for (const [name, use] of Object.entries(uses)) use(tables.data(name));
  return Object.assign(tables, { isPushService: (host) => isPushService(tables.data(PUSH), host) });
}

/** De hora em hora, vê se passou um dia. */
export function keepFresh(tables) {
  tables.refresh();
  return setInterval(() => tables.refresh(), HOUR).unref();
}
