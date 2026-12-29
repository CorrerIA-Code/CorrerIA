// Trocar os dados da casa: importar, restaurar uma versão ou um backup, trazer de volta o que saiu e começar do zero.
import { default as fs } from "node:fs";
import { default as path } from "node:path";
import { seriesDe, doApp, vezesDe } from "../data/series.js";
import { eventosDoArquivo, voltarEventos, SEM_RESPOSTA } from "../data/bring-back.js";
import { cleanAway } from "./kinds.js";
import { ymdDe } from "../data/history.js";
import { zipEntries } from "../data/data.js";
import { tirarCopias } from "../data/old-copies.js";
import { log } from "../shared/http.js";
import { store, ha, dizer, calStates, arquivos, historico, coded } from "./context.js";
import { home, mirror, apagados } from "./wiring.js";
import { recados, lembrar } from "./alerts.js";
import { publicarCorreria } from "../integrations/correria-file.js";
import { conectado, daquiA, nomeDoCal, lerCalendario, deLonge } from "./calendars.js";
import { pushPrefs } from "./options.js";

/** Os calendários daqui, para o data/bring-back.js criar o que falta. */
export const casa = () => ({
  calendarios: () => [...calStates].map(([id, st]) => ({ id, responde: !!st && st.state !== "unavailable", nomes: [nomeDoCal(id), String(((st && st.attributes) || {}).friendly_name || "")] })),
  pode: (id) => home.features(id),
  ler: (id, desde) => lerCalendario(id, desde),
  mandar: (msg) => ha.send(msg),
  agora: (id, uid) => {
    const foi = home.trocas.atual(id, uid);
    const vezes = vezesDe(home.eventosDe(foi.cal), foi.uid);
    return (foi.cal !== id || foi.uid !== uid) && vezes.size ? { cal: foi.cal, uid: foi.uid, vezes } : null;
  },
  ate: ymdDe(daquiA(399)),
  log,
});

/** Uma troca dos dados de cada vez (um segundo toque criaria os eventos em dobro), sem mandar aviso das doses no meio. */
export let trocando = false;
async function trocarDados(fn) {
  if (trocando) throw coded("busy", "Os dados já estão sendo trocados. Espere terminar.");
  trocando = home.quieto = true;
  try {
    return await fn();
  } finally {
    trocando = home.quieto = false;
    arquivos.largar();
  }
}

/** Os anexos de um .zip (o Importar e o backup), ou da pasta ao lado de uma versão anterior, um a um. */
export const anexosDoZip = (buf) => {
  const porNome = new Map(zipEntries(buf).map((e) => [e.name, e.data]));
  return (nome) => porNome.get(`anexos/${nome}`);
};
export const anexosDaVersao = (name) => (nome) => {
  const arq = path.join(store.versionsDir, name.replace(/json$/, "anexos"), nome);
  return fs.existsSync(arq) ? fs.readFileSync(arq) : null;
};

/** Os eventos que voltaram: os anexos vão com eles, e as telas leem de novo os calendários que mudaram. */
function voltaram(v) {
  for (const [de, t] of v.trocas) arquivos.mover(de, t.para);
  apagados.voltou(v.trocas);
  for (const id of v.calendarios) {
    home.noteCalendar(id);
    home.refreshCalendar(id);
  }
}

/**
 * Importar, Restaurar e Versões anteriores: primeiro voltam aos calendários os eventos do app que faltam, depois entram os dados do arquivo, com as
 * marcações, os pontos e os anexos nas chaves deles. Os parecidos com um do calendário, em outro dia ou horário, ficam de fora: a resposta diz
 * quais, e o botão deles chama o porTambem. Antes de tudo, os anexos do arquivo (lerAnexo: data/attached-files.js, preparar) e a cópia de antes já no
 * disco; sem espaço para um dos dois, nada muda.
 */
export const trazerDados = (raw, motivo, oque, lerAnexo) =>
  trocarDados(async () => {
    const cals = eventosDoArquivo(raw);
    if (cals.length) await conectado();
    arquivos.preparar(lerAnexo);
    const copia = store.copiaDeAntes(motivo);
    const v = await voltarEventos(cals, casa());
    replaced(store.replaceAll(raw, motivo, null, v.trocas, copia), oque);
    const n = arquivos.entrar();
    if (n) log.info(`Anexos: ${n} ${n === 1 ? "arquivo voltou" : "arquivos voltaram"} do backup`);
    voltaram(v);
    if (cals.length) log.info(`Dados do CronologIA trocados: ${v.voltaram} eventos de volta aos calendários, ${v.haviam} já estavam lá, ${v.parecidos.length} em outro dia ou horário`);
    return { ...counts(), events: v.voltaram, haviam: v.haviam, faltou: v.faltou, parecidos: v.parecidos, traz_eventos: Array.isArray(raw.events) };
  });

/** O Adicionar de um que ficou de fora: a pessoa quer os dois. events: [{entity_id, name, events: [a série]}], como a resposta trouxe. */
export const porTambem = (events) =>
  trocarDados(async () => {
    const cals = eventosDoArquivo({ events });
    if (!cals.length) throw coded("invalid_format", "Evento inválido");
    await conectado();
    const v = await voltarEventos(cals, casa(), { todos: true });
    store.seguir(v.trocas);
    voltaram(v);
    home.changed();
    return { events: v.voltaram, haviam: v.haviam, faltou: v.faltou };
  });

/** O Trazer de volta dos Apagados, e o Desfazer de quem apagou. para: outro calendário, quando o de antes não existe mais. */
export const trazerDeVolta = (ids, para = "") =>
  trocarDados(async () => {
    await conectado();
    return apagados.voltar(ids, para);
  });
/** As cópias antigas de rotinas saem do Google (data/old-copies.js). -> {sairam, faltam, erro: a frase} */
export const semCopias = (chaves) =>
  trocarDados(async () => {
    await conectado();
    const r = await tirarCopias(home, chaves, log);
    return { ...r, erro: r.erro ? dizer(r.erro) : "" };
  });

/**
 * Começar do zero: the calendars that are on here (not hidden, that let the app delete), with their events from a year back to 400 days ahead, one
 * per series. Only what the app put there (the revisão completa de 9/12): the events with its mark (#remédio, #rotina, #conta, #manutenção:
 * `parseKind`); what the person made outside the app stays, and so the copy of before (and restoring it) has only what was erased. Sem conexão, nada
 * sai; o que não saiu é dito ({nome, eventos, motivo}).
 */
export const comecarDoZero = () =>
  trocarDados(async () => {
    await conectado();
    const ate = ymdDe(daquiA(399));
    const cals = [];
    const ficou = [];
    for (const [id, st] of calStates) {
      if ((store.data.calendars[id] || {}).hidden) continue;
      const name = nomeDoCal(id);
      try {
        if (!st || st.state === "unavailable") throw new Error("indisponível");
        if (!(home.features(id) & 2)) continue;
        const lidos = await lerCalendario(id, Infinity, () => ficou.push({ nome: deLonge(name), eventos: 0, motivo: "sem_resposta", quais: [] }));
        const events = doApp(seriesDe(lidos, { ate })).filter((e) => e.uid);
        if (events.length) cals.push({ entity_id: id, name, events });
      } catch (err) {
        log.warn(`Começar do zero: ${id} ficou de fora (${err.message})`);
        if (store.data.kind_cals.includes(id)) ficou.push({ nome: name, eventos: 0, motivo: "sem_resposta", quais: [] });
      }
    }
    replaced(store.resetAll({ events: cals }), "começar do zero");
    recados.zerar();
    lembrar.zerar();
    let apagados = 0;
    for (const c of cals) {
      const uids = [...new Map(c.events.map((e) => [e.uid, e.summary]))];
      const resta = ha.ready ? [] : uids.map(([, s]) => s); // a conexão caiu no meio: não espera por ela em cada um
      for (const [i, [uid, summary]] of ha.ready ? uids.entries() : []) {
        try {
          await ha.send({ type: "calendar/event/delete", entity_id: c.entity_id, uid });
          apagados++;
        } catch (err) {
          log.warn(`Começar do zero: não consegui apagar «${summary}» de ${c.entity_id}: ${err.message}`);
          resta.push(summary);
          if (!SEM_RESPOSTA.has(err.code)) continue;
          resta.push(...uids.slice(i + 1).map(([, s]) => s)); // a conexão caiu: os outros também não sairiam
          break;
        }
      }
      if (resta.length) ficou.push({ nome: c.name, eventos: resta.length, motivo: "ficou", quais: resta.slice(0, 3) });
      home.refreshCalendar(c.entity_id);
    }
    historico.zerar(); // Os Gráficos também começam do zero
    home.trocas.apagados.zerar();
    log.info(`Começar do zero: ${apagados} eventos apagados de ${cals.length} calendários`);
    mirror.schedule(0);
    return { ...counts(), events: apagados, ficou };
  });

// ------------------------------------------------------------------ Dados

const counts = () => ({ calendars: Object.keys(store.data.calendars).length, points: store.data.score.entries.length, checks: Object.keys(store.data.checks).length });

/** Everything changed at once (import, restore): every screen gets the new settings. */
function replaced(data, what) {
  log.info(`Dados do CronologIA trocados (${what})`);
  pushPrefs();
  publicarCorreria(); // a opção CorrerIA pode ter vindo no arquivo
  // A semana que passou no arquivo fecha antes de abrir a de agora (sem aviso no celular)
  home.rollover(true).catch((err) => log.warn(`Placar: ${err.message}`));
  home.resetPeriod();
  home.changed();
}

/** Como as doses e as rotinas contam (o Agora, os gráficos e o Relatório): a tolerância da dose e os dias que não contam. */
export const comoConta = () => ({ late: home.settings().atraso, ferias: cleanAway(store.data.app.away), feriados: store.data.app.feriados !== false, espera: (ev) => home.aparelhos.dias(ev) });
