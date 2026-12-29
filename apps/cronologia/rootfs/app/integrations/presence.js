// O arquivo que o app deixa na pasta share para os outros da casa: os calendários, a tela e o que ele aceita.
import { default as fs } from "node:fs";
import { default as path } from "node:path";
import { medsList } from "../services/kinds.js";
import { lembrarTela, telaGuardada } from "../shared/correria.js";
import { VERSION } from "../helpers/version.js";
import { alergiasDaCasa } from "../services/allergies.js";
import { log } from "../shared/http.js";
import { DATA_DIR, SHARE_DIR, store, resolviaOn } from "../services/context.js";
import { home, mirror } from "../services/wiring.js";
import { correriaSync } from "./correria-file.js";

// The address of this app in the browser, inside the Home Assistant (/api/hassio_ingress/<token>), from the header the ingress sends
// (X-Ingress-Path); it goes to share/cronologia/integracao.json (tela), so the CorrerIA shows the panel of the Tela cheia beside its Conversa. Kept
// in /data (600), for the restarts. Also in the correria.json (the «Adicionar pelo CorrerIA»), by the lembrarTela and the telaGuardada of
// shared/correria.js
const TELA_FILE = path.join(DATA_DIR, "tela.txt");
export let telaPath = telaGuardada(TELA_FILE);

/**
 * Tells the other apps (ResolvIA) that the CronologIA runs here and how its
 * scoreboard is set up: share/cronologia/integracao.json. Rewritten when the
 * scoreboard or the people change, and every 15 minutes. No key: the points
 * come back as the cronologia_pontos event.
 */
let presenceLast = "";
let presenceAt = 0;
let presenceWarned = false;
/** A request through the ingress: its address in the browser (X-Ingress-Path), kept (600) and told to the other apps. */
export function noteIngress(req) {
  const { tela, mudou } = lembrarTela(req.headers, TELA_FILE);
  if (!mudou) return;
  telaPath = tela;
  publishPresence();
  correriaSync();
}
/** O que o endereço da janela aceita já escrito (routes.js, janelaDe), para quem a abre saber (o MemorIA). */
const JANELA_COM = ["nome", "data", "hora"];
export function publishPresence() {
  const placar = home.placarInfo();
  const espelho = mirror.published();
  // resolvia: Mais › Configurações › Integrações › Tarefas do ResolvIA (false: the ResolvIA gives no points and shows why)
  const resolvia = resolviaOn();
  // donos_listas: whose each list was here (De quem é, before 1.53.0), so the ResolvIA takes it once; it is chosen there now
  const donos_listas = store.data.app.todo_owner || {};
  // tela: the address of this app in the browser (the CorrerIA opens the panel of the Tela cheia with ?painel=1)
  const tela = telaPath || null;
  // remedios: the medicines registered (name, dose, how many times), for the Reposição of the EconomIA
  const remedios = medsList(home.index && home.index.catalog);
  // recados: what the ResolvIA sends while this app is closed waits for it (shared/app-messages.js): there it shows the points longer pessoas: every
  // person and pet of Mais › Família with the color (a palette id, always filled), for the buttons of the other apps, which find a person by the
  // name
  const pessoas = home.pessoasComCor();
  // alergias: who can't eat what (Mais › Família, the window of the person), for the shopping list of the EconomIA
  const alergias = alergiasDaCasa(store.data.app.people);
  // carros: os quilômetros de cada carro e as manutenções dele, para a ficha do InventarIA
  const carros = home.carros.publico((home.index && home.index.maint) || []);
  const body = JSON.stringify({ placar, espelho, resolvia, donos_listas, tela, remedios, pessoas, alergias, carros });
  if (body === presenceLast && Date.now() - presenceAt < 15 * 60 * 1000) return;
  try {
    const dir = path.join(SHARE_DIR, "cronologia");
    fs.mkdirSync(dir, { recursive: true });
    const tmp = path.join(dir, ".integracao.json.tmp");
    // espelho: the maintenance and routines taken to a ResolvIA list ({list: {uid: {pontos, tipo, cal, ev}}}; Cal and ev) the start is the same in
    // every app of the family (app, nome, versao, gravado_em); app is still the name here, for the ResolvIA of before 2.55 (it checks it): the id
    // ("cronologia") comes in a next version, the readers already take both
    fs.writeFileSync(tmp, JSON.stringify({ app: "CronologIA", nome: "CronologIA", versao: VERSION, gravado_em: new Date().toISOString(), resolvia, placar, espelho, donos_listas, tela, remedios, pessoas, alergias, carros, recados: true, janela_com: JANELA_COM }, null, 1));
    fs.renameSync(tmp, path.join(dir, "integracao.json"));
    presenceLast = body;
    presenceAt = Date.now();
    presenceWarned = false;
  } catch (err) {
    if (!presenceWarned) log.warn(`Não consegui gravar share/cronologia/integracao.json: ${err.message}`);
    presenceWarned = true;
  }
}
