// Builds a `hass`-like object on top of the app's own websocket (/ws),
// so the same panel component runs inside the Home Assistant app (ingress).
import { useConsumerLaw } from "../../../rootfs/app/services/consumer-law.js";
import { definir as definirFeriados, useHolidays } from "../../../rootfs/app/shared/holidays.js";
import { pedirAcesso } from "../shared/access.js";
import { AppConnection, appEnv, corpoArquivo, corpoJson, corpoVoz, detectDark, enderecoWs, mql, parentHass, pedir } from "../shared/connection.js";
import { semConexao } from "../helpers/util.js";

export { appEnv };

/** O que grava, ou lê os dados da tela, mandado e sem resposta (a rede do celular que morreu sem avisar). */
const COM_LIMITE = /^(call_service|todo\/item\/list|resolvia\/(lists\/create|place\/move|points\/done|[a-z]+\/(get|set(_app|_list)?)))$/;

/**
 * O que a tela diz antes de abrir: nada enquanto carrega (é a logo da abertura), sem o Home Assistant ou o que não foi, que tenta de novo sozinho;
 * antes, a mensagem crua do erro e uma página parada.
 */
export const textoDaEspera = (up, err = null) =>
  up ? "" : err && !semConexao(err) ? "Não consegui abrir o ResolvIA. Tentando de novo…" : `Sem conexão com o ${globalThis.appsDoSite?.casa().onde || "Home Assistant"}. Reconectando…`;
const ABRE_MS = 3000;

/** onEspera(up, err): before the screen is there, the app without Home Assistant (false) and with it again (true); err: why
 *  it did not open. */
export async function createAppHass(onChange, onEspera) {
  let hass = null;
  let dados = null;
  const update = (patch) => {
    hass = { ...hass, ...patch };
    onChange(hass);
  };
  const conn = new AppConnection(enderecoWs(), {
    onStatus: (up) => hass && update({ connected: up }),
    onHa: (up) => (hass ? update({ ha: up }) : onEspera && onEspera(up)),
    onDados: (d) => {
      const mudou = d !== dados;
      dados = d;
      if (hass && mudou) update({ dados });
    },
    comLimite: COM_LIMITE,
  });
  let boot = null;
  while (!boot) {
    boot = await conn.sendMessagePromise({ type: "resolvia/bootstrap" }).catch((err) => {
      console.warn(err);
      if (onEspera) onEspera(false, err);
      return new Promise((r) => setTimeout(() => r(null), ABRE_MS));
    });
  }
  useHolidays(boot.holidayRules);
  useConsumerLaw(boot.consumerLaw);
  definirFeriados(boot.feriados); // Os da BrasilAPI (o ano que falta, a conta)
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
    dados,
    version: boot.version,
    resolvia: {
      ai: boot.ai || { ready: false, images: false, entities: [] },
      atalho: boot.atalho || null,
      acesso: pedirAcesso, // Opções › Quem abre este app (access.js)
      aiStatus: () => conn.sendMessagePromise({ type: "resolvia/ai/status" }),
      // Falar: the speech-to-text of Home Assistant
      voiceStatus: (fresh = false) => conn.sendMessagePromise({ type: "resolvia/voice/status", ...(fresh ? { fresh: true } : {}) }),
      voiceText: (pcm) => pedir("api/voice", corpoVoz(pcm)),
      // Conversa with the clip: the files go by POST
      chat: (payload) => pedir("api/chat", corpoJson(payload)),
      extract: (payload) => pedir("api/extract", corpoJson(payload)),
      // The photos of a task: the file goes by POST (a JPEG already made small); the address to show one 2.161.0 (Anexos): or a PDF, as it is; the
      // name it had goes in X-Nome (only for the screen and for Baixar)
      async uploadPhoto(blob, nome = "") {
        const headers = { "content-type": (blob && blob.type) || "image/jpeg" };
        if (nome) headers["x-nome"] = encodeURIComponent(String(nome).slice(0, 120));
        const { file } = await pedir("api/photo", { headers, body: blob });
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
        import: (file) => pedir("api/import", corpoArquivo(file)),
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
          hass.resolvia.data.tables = r.tables;
          return r;
        },
      },
    },
    connection: conn,
    callWS: (msg) => conn.sendMessagePromise(msg),
    // mais ({fica: true}, 2.183.0): o item só muda de lista, e não vai para os Apagados
    callService: (domain, service, data, target, mais = {}) =>
      conn.sendMessagePromise({ type: "call_service", domain, service, service_data: data || {}, target, ...mais }),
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
      definirFeriados(b.feriados);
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
