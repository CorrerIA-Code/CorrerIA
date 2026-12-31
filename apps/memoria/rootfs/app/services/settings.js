// As opções do app: gravar e fazer o que cada uma muda, e o backup, sozinho ou pelo botão.
import { untouched } from "../data/tables.js";
import { VERSION } from "../helpers/version.js";
import { seenItems } from "./private.js";
import { log } from "../shared/http.js";
import { store, historyLog, voice, sensorsOn, sensor, usage, backups, photos, correriaOn, roomsOn, equipsOn, assetsOn } from "./context.js";
import { lookAt, correria, integration, inventaria, broadcast } from "./wiring.js";
import { featuresHere, newFromHere } from "../integrations/notebook-screen.js";

/** Mais › Configurações (and memoria_mudar_opcoes, 1.53.0): saved, with what each one sets going. */
export function applySettings({ periods, app }) {
  if (app && "voice_engine" in app) voice.forget();
  const wasOn = correriaOn();
  const newBefore = JSON.stringify([newFromHere(), featuresHere()]);
  const invBefore = `${roomsOn()}|${equipsOn()}|${assetsOn()}`;
  // O sensor de IA só com o Usar IA ligado
  const iaWas = usage.enabled();
  const nowWas = sensorsOn();
  const settings = store.saveSettings({ periods, app });
  if (app && "backup_auto" in app) autoBackup();
  if (settings.app.fotos_ia && app && ("fotos_ia" in app || "ai_off" in app || "ai_entity" in app || "ai_photos" in app)) lookAt.logo(1000);
  if (usage.enabled() !== iaWas) (iaWas ? usage.remove() : usage.publish()).catch(() => {});
  // Criar sensores: desligado, o sensor.memoria_agora sai do Home Assistant; ligado, vai já
  if (sensorsOn() !== nowWas) (nowWas ? sensor.remove() : sensor.publish(true)).catch(() => {});
  if (correriaOn() !== wasOn) {
    correria.publish();
    log.info(`CorrerIA ${correriaOn() ? "ligado" : "desligado"}`);
  } else if (correriaOn() && JSON.stringify([newFromHere(), featuresHere()]) !== newBefore) correria.publish(); // As categorias ligadas ou não; O recursos
  if (`${roomsOn()}|${equipsOn()}|${assetsOn()}` !== invBefore) {
    // Lê o InventarIA de novo e, com os equipamentos ligados ou não, o integracao.json leva ou não as anotacoes
    inventaria.refresh().catch(() => {});
    integration.publish();
  }
  return settings;
}

export async function makeBackup() {
  store.arquivo.conferir(); // never an empty house in the place of the one that did not open
  const out = await backups.create(store.data, VERSION, photos.doZip(store.data));
  log.info(`Backup criado em ${out.folder}/${out.name}`);
  return out;
}

/**
 * Dados › Criar backup sozinho (ligado de início; guarda só o desligado): o mesmo ZIP, quando não há nenhum dos últimos 7 dias. A casa vazia e a que
 * só tem os dois blocos de exemplo, sem ninguém ter mexido, não viram backup. Nunca enche o disco do Home Assistant: com pouco espaço livre, espera.
 */
export async function autoBackup() {
  if (store.data.app.backup_auto === false || store.arquivo.naoAbriu || untouched(store.data)) return;
  try {
    if (!backups.falta()) return;
    if (backups.noSpace()) log.warn("Backup sozinho: falta espaço livre na pasta share");
    else await makeBackup();
  } catch (err) {
    log.warn(`Backup sozinho: ${err.message}`);
  }
}

export const counts = (uid) => {
  const d = seenItems(store.data, uid);
  return { blocks: d.blocks.length, pages: d.pages.length };
};

/** As opções que vieram no arquivo valem já, como as mudadas na tela: os sensores, os cômodos e os equipamentos do InventarIA. */
function followSettings() {
  (sensorsOn() ? sensor.publish(true) : sensor.remove()).catch(() => {});
  (usage.enabled() ? usage.publish() : usage.remove()).catch(() => {});
  inventaria.refresh().catch(() => {});
  integration.publish();
}

/** Everything changed at once (import, restore, erase): every screen reloads. */
export function replaced(data, what) {
  if (what === "começar do zero") historyLog.zerar();
  else {
    historyLog.seed(data);
    followSettings();
  }
  log.info(`Dados trocados (${what}): ${data.blocks.length} blocos, ${data.pages.length} folhas`);
  broadcast({ kind: "reset", data });
}
