// As opções do app: gravar e fazer o que cada uma muda, e o backup, sozinho ou pelo botão.
import { intocada } from "../data/tabelas.js";
import { VERSION } from "../helpers/version.js";
import { vistos } from "./privado.js";
import { log } from "../shared/http.js";
import { store, historico, voice, sensorsOn, sensor, usage, backups, fotos, correriaOn, roomsOn, equipsOn, bensOn } from "./context.js";
import { olhar, correria, integracao, inventario, broadcast } from "./wiring.js";
import { recursosAqui, novosDaqui } from "../integrations/notebook-screen.js";

/** Mais › Configurações (and memoria_mudar_opcoes, 1.53.0): saved, with what each one sets going. */
export function applySettings({ periods, app }) {
  if (app && "voice_engine" in app) voice.forget();
  const wasOn = correriaOn();
  const novosAntes = JSON.stringify([novosDaqui(), recursosAqui()]);
  const invAntes = `${roomsOn()}|${equipsOn()}|${bensOn()}`;
  // O sensor de IA só com o Usar IA ligado
  const iaWas = usage.enabled();
  const agoraWas = sensorsOn();
  const settings = store.saveSettings({ periods, app });
  if (app && "backup_auto" in app) backupSozinho();
  if (settings.app.fotos_ia && app && ("fotos_ia" in app || "ai_off" in app || "ai_entity" in app || "ai_photos" in app)) olhar.logo(1000);
  if (usage.enabled() !== iaWas) (iaWas ? usage.remove() : usage.publish()).catch(() => {});
  // Criar sensores: desligado, o sensor.memoria_agora sai do Home Assistant; ligado, vai já
  if (sensorsOn() !== agoraWas) (agoraWas ? sensor.remove() : sensor.publish(true)).catch(() => {});
  if (correriaOn() !== wasOn) {
    correria.publish();
    log.info(`CorrerIA ${correriaOn() ? "ligado" : "desligado"}`);
  } else if (correriaOn() && JSON.stringify([novosDaqui(), recursosAqui()]) !== novosAntes) correria.publish(); // As categorias ligadas ou não; O recursos
  if (`${roomsOn()}|${equipsOn()}|${bensOn()}` !== invAntes) {
    // Lê o InventarIA de novo e, com os equipamentos ligados ou não, o integracao.json leva ou não as anotacoes
    inventario.refresh().catch(() => {});
    integracao.publish();
  }
  return settings;
}

export async function makeBackup() {
  store.arquivo.conferir(); // never an empty house in the place of the one that did not open
  const out = await backups.create(store.data, VERSION, fotos.doZip(store.data));
  log.info(`Backup criado em ${out.folder}/${out.name}`);
  return out;
}

/**
 * Dados › Criar backup sozinho (ligado de início; guarda só o desligado): o mesmo ZIP, quando não há nenhum dos últimos 7 dias. A casa vazia e a que
 * só tem os dois blocos de exemplo, sem ninguém ter mexido, não viram backup. Nunca enche o disco do Home Assistant: com pouco espaço livre, espera.
 */
export async function backupSozinho() {
  if (store.data.app.backup_auto === false || store.arquivo.naoAbriu || intocada(store.data)) return;
  try {
    if (!backups.falta()) return;
    if (backups.semEspaco()) log.warn("Backup sozinho: há menos de 2 GB livres na pasta share");
    else await makeBackup();
  } catch (err) {
    log.warn(`Backup sozinho: ${err.message}`);
  }
}

export const counts = (uid) => {
  const d = vistos(store.data, uid);
  return { blocks: d.blocks.length, pages: d.pages.length };
};

/** Everything changed at once (import, restore, erase): every screen reloads. */
export function replaced(data, what) {
  if (what === "começar do zero") historico.zerar();
  else historico.semear(data);
  log.info(`Dados trocados (${what}): ${data.blocks.length} blocos, ${data.pages.length} folhas`);
  broadcast({ kind: "reset", data });
}
