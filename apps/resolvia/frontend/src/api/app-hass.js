// Builds a `hass`-like object on top of the app's own websocket (/ws),
// so the same panel component runs inside the Home Assistant app (ingress).
import { useConsumerLaw } from "../../../rootfs/app/services/consumer-law.js";
import { assign as setHolidays, useHolidays } from "../../../rootfs/app/shared/holidays.js";
import { requestAccess } from "../shared/access.js";
import { AppConnection, appEnv, fileBody, jsonBody, voiceBody, detectDark, wsAddress, mql, parentHass, askFor } from "../shared/connection.js";
import { noConnection } from "../helpers/util.js";
import { useHouseDial } from "../../../rootfs/app/shared/phone-codes.js";

export { appEnv };

/** O que grava, ou lê os dados da tela, mandado e sem resposta (a rede do celular que morreu sem avisar). */
const WITH_LIMIT = /^(call_service|todo\/item\/list|resolvia\/(lists\/create|place\/move|points\/done|[a-z]+\/(get|set(_app|_list)?)))$/;

/**
 * O que a tela diz antes de abrir: nada enquanto carrega (é a logo da abertura), sem o Home Assistant ou o que não foi, que tenta de novo sozinho;
 * antes, a mensagem crua do erro e uma página parada.
 */
export const waitText = (up, err = null) =>
  up ? "" : err && !noConnection(err) ? "Não consegui abrir o ResolvIA. Tentando de novo…" : `Sem conexão com o ${globalThis.appsDoSite?.casa().onde || "Home Assistant"}. Reconectando…`;
const OPEN_MS = 3000;

/** onEspera(up, err): before the screen is there, the app without Home Assistant (false) and with it again (true); err: why
 *  it did not open. */
export async function createAppHass(onChange, onWait) {
  let hass = null;
  let data = null;
  const update = (patch) => {
    hass = { ...hass, ...patch };
    onChange(hass);
  };
  const conn = new AppConnection(wsAddress(), {
    onStatus: (up) => hass && update({ connected: up }),
    onHa: (up) => (hass ? update({ ha: up }) : onWait && onWait(up)),
    onDados: (d) => {
      const changed = d !== data;
      data = d;
      if (hass && changed) update({ dados: data });
    },
    comLimite: WITH_LIMIT,
  });
  let boot = null;
  while (!boot) {
    boot = await conn.sendMessagePromise({ type: "resolvia/bootstrap" }).catch((err) => {
      console.warn(err);
      if (onWait) onWait(false, err);
      return new Promise((r) => setTimeout(() => r(null), OPEN_MS));
    });
  }
  useHolidays(boot.holidayRules);
  useConsumerLaw(boot.consumerLaw);
  useHouseDial(boot.dial);
  setHolidays(boot.feriados); // Os da BrasilAPI (o ano que falta, a conta)
  const p = parentHass();
  hass = {
    states: boot.states || {},
    entities: boot.entities || {},
    devices: boot.devices || {},
    user: {
      name: (p && p.user && p.user.name) || (boot.user && boot.user.name) || "",
      is_admin: p && p.user ? !!p.user.is_admin : true,
    },
    themes: { darkMode: detectDark() },
    language: "pt-BR",
    connected: true,
    ha: true,
    dados: data,
    version: boot.version,
    resolvia: {
      ai: boot.ai || { ready: false, images: false, entities: [] },
      atalho: boot.atalho || null,
      acesso: requestAccess, // Opções › Quem abre este app (access.js)
      aiStatus: () => conn.sendMessagePromise({ type: "resolvia/ai/status" }),
      // Falar: the speech-to-text of Home Assistant
      voiceStatus: (fresh = false) => conn.sendMessagePromise({ type: "resolvia/voice/status", ...(fresh ? { fresh: true } : {}) }),
      voiceText: (pcm) => askFor("api/voice", voiceBody(pcm)),
      // Conversa with the clip: the files go by POST
      chat: (payload) => askFor("api/chat", jsonBody(payload)),
      extract: (payload) => askFor("api/extract", jsonBody(payload)),
      // The photos of a task: the file goes by POST (a JPEG already made small); the address to show one 2.161.0 (Anexos): or a PDF, as it is; the
      // name it had goes in X-Nome (only for the screen and for Baixar)
      async uploadPhoto(blob, name = "") {
        const headers = { "content-type": (blob && blob.type) || "image/jpeg" };
        if (name) headers["x-nome"] = encodeURIComponent(String(name).slice(0, 120));
        const { file } = await askFor("api/photo", { headers, body: blob });
        if (!file) throw new Error("Não consegui guardar o arquivo. Tente de novo.");
        return file;
      },
      photoUrl: (file) => new URL(`api/photo/${encodeURIComponent(file)}`, location.href).href,
      // Mais › Relatório: a page of the server, to print or save as PDF
      report: (query) => new URL(`relatorio?${query}`, location.href).href,
      // Mais › Configurações › Dados
      data: {
        url: (fmt) => new URL(`api/export/${fmt}`, location.href).href,
        entendi: () => conn.sendMessagePromise({ type: "resolvia/dados/entendi" }), // the card «Os dados não abriram», read
        import: (file) => askFor("api/import", fileBody(file)),
        versions: () => conn.sendMessagePromise({ type: "resolvia/versions/list" }),
        restoreVersion: (name) => conn.sendMessagePromise({ type: "resolvia/versions/restore", name }),
        backups: () => conn.sendMessagePromise({ type: "resolvia/backups/list" }),
        createBackup: () => conn.sendMessagePromise({ type: "resolvia/backups/create" }),
        restoreBackup: (name) => conn.sendMessagePromise({ type: "resolvia/backups/restore", name }),
        erase: () => conn.sendMessagePromise({ type: "resolvia/data/erase" }),
        apagados: () => conn.sendMessagePromise({ type: "resolvia/apagados/list" }),
        tables: boot.tables || [],
        refreshTables: async () => {
          const r = await conn.sendMessagePromise({ type: "resolvia/tables/refresh" });
          useHolidays(r.holidayRules);
          useConsumerLaw(r.consumerLaw);
          useHouseDial(r.dial);
          hass.resolvia.data.tables = r.tables;
          return r;
        },
      },
    },
    connection: conn,
    callWS: (msg) => conn.sendMessagePromise(msg),
    // mais ({fica: true}, 2.183.0): o item só muda de lista, e não vai para os Apagados
    callService: (domain, service, data, target, more = {}) =>
      conn.sendMessagePromise({ type: "call_service", domain, service, service_data: data || {}, target, ...more }),
  };

  conn.subscribeMessage(
    (ev) => {
      const states = { ...hass.states };
      if (ev.new_state) states[ev.entity_id] = ev.new_state;
      else delete states[ev.entity_id];
      update({ states });
    },
    { type: "resolvia/subscribe_lists" },
  );
  conn.onReconnect(async () => {
    try {
      const b = await conn.sendMessagePromise({ type: "resolvia/bootstrap" });
      useHolidays(b.holidayRules);
      useConsumerLaw(b.consumerLaw);
      useHouseDial(b.dial);
      setHolidays(b.feriados);
      update({ states: b.states || {}, entities: b.entities || {}, devices: b.devices || {} });
    } catch {
      /* next reconnect */
    }
  });

  const syncTheme = () => {
    const d = detectDark();
    if (hass && d !== hass.themes.darkMode) update({ themes: { ...hass.themes, darkMode: d } });
  };
  setInterval(syncTheme, 1500);
  if (mql && mql.addEventListener) mql.addEventListener("change", syncTheme);
  return hass;
}
