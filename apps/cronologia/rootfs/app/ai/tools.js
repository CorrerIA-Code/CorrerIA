// Ferramentas do CronologIA para o CorrerIA (o WhatsApp, e o Claude e o Gemini como servidor MCP da casa):
// ler a agenda e gravar nela. O CorrerIA lista as ferramentas (GET /api/integracao/ferramentas) e chama uma
// (POST {nome, argumentos, pessoa, cliente}). A lista está no definitions.js; aqui o callFn() acha a ferramenta pelo nome (a agenda é o
// método _agenda), e cada assunto tem o seu arquivo (appointment-tools.js, routine-tools.js…). As gravações usam as mesmas
// funções da tela e do servidor (criar, mudar e apagar eventos pelo Home Assistant; Feito, Pular, Desfazer,
// manutenção feita e pontos pelo Home), e a tela se atualiza como quando outra pessoa muda algo.
// callFn() -> {texto, grava}.
import { asActor } from "../helpers/actor.js";
import { guideNumbers } from "../services/cleaner-rules.js";
import { correriaFiles, inArchive } from "../shared/ai-attachments.js";
import { MANUAL } from "./manual.js";
import { unknownArgument } from "../shared/correria.js";
import { error, row } from "./tool-values.js";
import { TOOLS, itemList } from "./definitions.js";
import { AppointmentTools } from "./appointment-tools.js";
import { CalendarTools } from "./calendar-tools.js";
import { OverviewTools } from "./overview-tools.js";
import { RoutineTools } from "./routine-tools.js";
import { ScoreTools } from "./score-tools.js";
import { MedicineTools } from "./medicine-tools.js";
import { VaccineTools } from "./vaccine-tools.js";
import { MeasureTools } from "./health-tools.js";
import { NowTool } from "./now-tool.js";
import { DocumentTools } from "./document-tools.js";
import { CarTools } from "./car-tools.js";
import { ResolviaTools } from "./resolvia-tools.js";
import { OptionTools } from "./option-tools.js";
import { OutsideTools } from "./outside-tools.js";

// errors of home.js, gerencia.js and the calendar commands of Home Assistant that mean "not like this"
const RULE_ERRORS = new Set(["invalid_format", "not_found", "not_supported", "away", "gerencia_off", "no_gerencia", "gerencia_error"]);
const BY_NAME_MAP = new Map(TOOLS.map((f) => [f.nome, f]));

export class Tools extends AppointmentTools(CalendarTools(OverviewTools(RoutineTools(ScoreTools(MedicineTools(VaccineTools(MeasureTools(NowTool(DocumentTools(CarTools(ResolviaTools(OptionTools(OutsideTools(Object)))))))))))))) {
  /**
   * store, home, gerencia (contas do GerencIA) and gerenciaOn(); calStates() (id -> state of Home Assistant);
   * fetchEvents(cal, startIso, endIso) -> events; createEvent(cal, ev), updateEvent(cal, uid, ev, {recurrence_id,
   * recurrence_range}), deleteEvent(cal, uid, opts): the same as the screen's commands.
   */
  constructor({ lembrar: remember = null, indicadores: indicators = null, arquivos: files = null, voos: flights = null, store, home, gerencia, gerenciaOn = () => false, calStates, fetchEvents, createEvent, updateEvent, deleteEvent, apagados: deleted = () => [], trazerDeVolta: bringBack = null, copias: backups = () => [], tirarCopias: removeCopies = null, acharFolha: findSheet = null, log, ler: read = null, awaySync = () => {}, prefsChanged = () => {}, setApp = null, backup = null }) {
    super();
    Object.assign(this, { lembrar: remember, indicadores: indicators, arquivos: files, voos: flights, store, home, gerencia, gerenciaOn, calStates, fetchEvents, createEvent, updateEvent, deleteEvent, apagados: deleted, trazerDeVolta: bringBack, copias: backups, tirarCopias: removeCopies, acharFolha: findSheet, log, ler: read, awaySync, prefsChanged, backup });
    // As opções pela IA gravam pelo mesmo caminho da tela (o applyApp do server.js); sem ele (testes), só o store a revisão: as férias e os
    // deméritos também passam por aqui (o applyApp do server.js: a tela aberta vê na hora); sem ele (nos testes), o store e, nas férias, o awaySync
    this.setApp =
      setApp ||
      ((p) => {
        const r = this.store.setApp(p);
        if (p && "away" in p) this.awaySync();
        return r;
      });
  }

  /** O que está ligado agora (a lista de ferramentas e o recursos do correria.json). */
  enabled() {
    const app = this.store.data.app || {};
    const details = app.event_details === true;
    return { placar: !!this.placarOn(), notas: details, local: details || app.sair_on === true, sair: app.sair_on === true, carros: app.carros_on === true, resolvia: app.resolvia_on === true, feriados: app.feriados !== false, ia: !app.ai_off, diarista: !!(app.diarista && app.diarista.on), vacinas: !!(app.vacinas && app.vacinas.on), medidas: !!(app.medidas && app.medidas.on), documentos: !!(app.documentos && app.documentos.on), preparos: app.resolvia_on === true && app.preparar_on === true, livre: app.horario_livre === true, mandar: app.mandar_on === true, contagem: app.contagem_on === true, mala: app.mala_on === true, folhas: app.folhas_on === true, copias: this.copias().length > 0, futebol: !!this.football && this.football.index().on, familia: !!((app.vacinas && app.vacinas.on) || (app.documentos && app.documentos.on)) };
  }

  /** A lista do GET de /api/integracao/ferramentas, só com o que está ligado. */
  listItems() {
    return itemList(this.enabled());
  }

  async _como_usar(a) {
    const question = String(a.pergunta || "").trim().slice(0, 300);
    if (!question) throw error("pergunta: o que a pessoa quer saber fazer no CronologIA.");
    return MANUAL.resposta(question, await this._opcoes(), guideNumbers);
  }

  /** What the AI of this app reads in the file the person sent (the same reading of the screen). */
  async _ler_arquivo(a, ctx) {
    // All the photos and PDFs of the message (anexos), read together
    const { files, total } = correriaFiles(ctx.anexo, ctx.anexos);
    if (!total) throw error("Falta o arquivo: peça para a pessoa mandar a foto ou o PDF na conversa e tente de novo.");
    if (!files.length) throw error("O CronologIA lê foto (JPG, PNG ou WebP) ou PDF. Diga isso à pessoa.");
    if (!this.ler) throw error("A leitura por IA não está disponível no CronologIA.");
    let out;
    try {
      out = await this.ler({ text: typeof a.dica === "string" ? a.dica.slice(0, 500) : "", images: files });
    } catch (err) {
      throw error(`O CronologIA não conseguiu ler o arquivo: ${err.message} Diga isso à pessoa, sem inventar o que há nele.`);
    }
    const evs = (out && out.events) || [];
    if (!evs.length) return "A IA do CronologIA leu o arquivo e não achou nenhum compromisso com data nele. Diga isso à pessoa e pergunte o que ela quer fazer.";
    const REP = { daily: "todo dia", weekly: "toda semana", monthly: "todo mês", yearly: "todo ano" };
    const lines = evs.map((e) => {
      const when = `${e.date}${e.start ? ` ${e.start}` : ""}${e.end ? `–${e.end}` : ""}${e.end_date ? ` até ${e.end_date}` : ""}`;
      return `- ${e.title} · ${when}${e.location ? ` · ${e.location}` : ""}${e.repeat ? ` · repete ${REP[e.repeat] || e.repeat}` : ""}${e.notes ? ` · observações: ${e.notes.replace(/\s+/g, " ").slice(0, 200)}` : ""}`;
    });
    return `${inArchive(files.length)} (lido pela IA do CronologIA${out.provider ? `, ${out.provider}` : ""}) ${evs.length === 1 ? "há 1 compromisso" : `há ${evs.length} compromissos`}:\n${lines.join("\n")}\nNada foi criado. Mostre à pessoa e crie com cronologia_criar_compromisso os que ela quiser.`;
  }

  async callFn(name, arguments_, { pessoa: person, cliente: client, anexo: attachment = null, anexos: attachments = null } = {}, now = new Date()) {
    const f = BY_NAME_MAP.get(String(name || ""));
    if (!f) throw Object.assign(new Error(`Ferramenta desconhecida: ${name}.`), { status: 404 });
    const a = arguments_ && typeof arguments_ === "object" && !Array.isArray(arguments_) ? arguments_ : {};
    const fields = (x) => Object.keys((x || f).entrada.properties);
    const leftover = unknownArgument(a, fields(f), fields(this.listItems().find((x) => x.nome === f.nome)));
    if (leftover) throw error(leftover);
    const p = person && typeof person === "object" ? person : {};
    // who connected (approved in the panel): the person of Home Assistant by the id, else the name sent
    const known = typeof p.id === "string" && this.home.persons ? this.home.persons.get(p.id) : null;
    const ctx = { nome: row(known ? known.name : p.nome, 40), cliente: row(client, 20) || "CorrerIA", anexo: attachment, anexos: attachments };
    // the Extrato of the placar says who did it and where from ("pelo Claude")
    return asActor({ by: this.home.participant(ctx.nome) || ctx.nome, via: ctx.cliente }, async () => {
      try {
        const text = await this[f.nome === "pessoas" ? "_toolPeople" : `_${f.nome}`](a, ctx, now);
        return { texto: text, grava: f.grava };
      } catch (err) {
        // what the rules of the app (or the calendar) refuse is said to the AI as a wrong argument
        if (!err.status && RULE_ERRORS.has(err.code)) throw error(err.message);
        throw err;
      }
    });
  }

  index(now) {
    this.home.rebuild();
    return this.home.index || { meds: [], routines: [], bills: [], maint: [], catalog: [], people: [], checks: {}, esquecidas: { puladas: [], esquecidas: [] } };
  }
}
