// O backup na pasta share, sozinho ou pelo botão.
import { appData, backupZip } from "../data/data.js";
import { VERSION } from "../helpers/version.js";
import { log } from "../shared/http.js";
import { store, ha, calStates, backups, files } from "./context.js";
import { home } from "./wiring.js";
import { isConnected, allEvents, appEvents } from "./calendars.js";
import { isSwapping } from "./swap-data.js";

/** inteiro: com um calendário sem resposta, não cria; só diz quais (fora). */
let doingBackup = 0;
export async function makeBackup({ inteiro: integer = false } = {}) {
  store.arquivo.conferir(); // never an empty house in the place of the one that did not open
  doingBackup++;
  try {
    await isConnected(); // Nem um backup sem os eventos do app
    const { cals, fora: outside, range } = await allEvents();
    if (integer && outside.length) return { fora: outside };
    const out = backups.save(backupZip(appData(store, VERSION, appEvents(cals), outside), cals, VERSION, range, files.toZip(), outside));
    log.info(`Backup criado em ${out.folder}/${out.name} (${cals.length} calendários)`);
    return { ...out, fora: outside };
  } finally {
    doingBackup--;
  }
}

/**
 * Dados › Criar backup sozinho: o mesmo .zip, quando não há nenhum dos últimos dias que a casa escolheu. Só os últimos ficam: por isso não cria com a casa vazia nem
 * com a que tem um backup para restaurar (de_antes), que tirariam o lugar de um bom; e com um calendário sem resposta espera a próxima hora, por até
 * um dia. Nunca enche o disco do Home Assistant: com pouco espaço, espera.
 */
let waitList = 0;
export async function autoBackup() {
  const { backup_auto, de_antes: fromBefore } = store.data.app;
  if (doingBackup || isSwapping || backup_auto === false || fromBefore === "tinha" || store.arquivo.naoAbriu || !ha.ready || !calStates.size) return;
  if (store.vazia() && !((home.index || {}).catalog || []).length) return;
  try {
    if (!backups.falta()) return;
    if (backups.noSpace()) return log.warn("Backup sozinho: falta espaço livre na pasta share");
    waitList = (await makeBackup({ inteiro: waitList < 24 })).name ? 0 : waitList + 1;
  } catch (err) {
    log.warn(`Backup sozinho: ${err.message}`);
  }
}
