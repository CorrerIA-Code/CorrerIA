// O backup na pasta share, sozinho ou pelo botão.
import { appData, backupZip } from "../data/data.js";
import { VERSION } from "../helpers/version.js";
import { log } from "../shared/http.js";
import { store, ha, calStates, backups, arquivos } from "./context.js";
import { home } from "./wiring.js";
import { conectado, allEvents, eventosDoApp } from "./calendars.js";
import { trocando } from "./swap-data.js";

/** inteiro: com um calendário sem resposta, não cria; só diz quais (fora). */
let fazendoBackup = 0;
export async function makeBackup({ inteiro = false } = {}) {
  store.arquivo.conferir(); // never an empty house in the place of the one that did not open
  fazendoBackup++;
  try {
    await conectado(); // Nem um backup sem os eventos do app
    const { cals, fora, range } = await allEvents();
    if (inteiro && fora.length) return { fora };
    const out = backups.save(backupZip(appData(store, VERSION, eventosDoApp(cals), fora), cals, VERSION, range, arquivos.paraZip(), fora));
    log.info(`Backup criado em ${out.folder}/${out.name} (${cals.length} calendários)`);
    return { ...out, fora };
  } finally {
    fazendoBackup--;
  }
}

/**
 * Dados › Criar backup sozinho: o mesmo .zip, quando não há nenhum dos últimos 7 dias. Os 10 últimos ficam: por isso não cria com a casa vazia nem
 * com a que tem um backup para restaurar (de_antes), que tirariam o lugar de um bom; e com um calendário sem resposta espera a próxima hora, por até
 * um dia. Nunca enche o disco do Home Assistant: com pouco espaço, espera.
 */
let esperas = 0;
export async function backupSozinho() {
  const { backup_auto, de_antes } = store.data.app;
  if (fazendoBackup || trocando || backup_auto === false || de_antes === "tinha" || store.arquivo.naoAbriu || !ha.ready || !calStates.size) return;
  if (store.vazia() && !((home.index || {}).catalog || []).length) return;
  try {
    if (!backups.falta()) return;
    if (backups.semEspaco()) return log.warn("Backup sozinho: há menos de 2 GB livres na pasta share");
    esperas = (await makeBackup({ inteiro: esperas < 24 })).name ? 0 : esperas + 1;
  } catch (err) {
    log.warn(`Backup sozinho: ${err.message}`);
  }
}
