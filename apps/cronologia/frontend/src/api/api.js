// O que o CronologIA pede ao servidor dele (o que é igual nos três apps está no shared/connection.js).
import { ApiBase, appEnv, corpoArquivo, corpoJson, corpoVoz, detectDark, parentHass, pedir as pedirHttp } from "../shared/connection.js";
import { falha } from "../shared/phrases.js";

export { appEnv, detectDark, parentHass };

/** Um pedido por HTTP; sem a frase do servidor, «Erro 502». */
const pedir = (caminho, opts) => pedirHttp(caminho, opts, (res) => falha(`Erro ${res.status}`));

/** Live API used by the agenda screens. */
export class Api extends ApiBase {
  constructor() {
    super({ fila: 0 });
  }

  registry() {
    return this.meu("registry");
  }

  /** cb({entity_id, new_state}) whenever a calendar entity changes. */
  subscribeCalendars(cb) {
    return this.conn.subscribeMessage(cb, { type: "cronologia/subscribe_calendars" });
  }

  subscribePrefs(cb) {
    return this.conn.subscribeMessage(cb, { type: "cronologia/prefs/subscribe" });
  }

  /** cb({events}) now and on every change. Resolves to an unsubscribe function. */
  subscribeEvents(entityId, start, end, cb) {
    return this.conn.subscribeMessage(cb, { type: "calendar/event/subscribe", entity_id: entityId, start, end });
  }

  listEvents(entityId, start, end) {
    return this.meu("events/list", { entity_id: entityId, start, end });
  }

  /** O lugar que o Google acha para o Local de um compromisso: {lugar, endereco}. */
  lugarDoLocal(local) {
    return this.meu("sair/lugar", { local });
  }

  /** Dados › Tabelas: busca agora. {changed: [nome], failed, tables}. */
  refreshTables() {
    return this.meu("tables/refresh");
  }

  /** As cidades de uma região do INMET, para os alertas da Defesa Civil: [{ibge, nome}]. */
  cidadesDaRegiao(regiao) {
    return this.meu("tempo/cidades", { regiao });
  }

  /** A guia do eSocial do mês (AAAA-MM), paga ou não. */
  guiaPaga(mes, paga = true) {
    return this.meu("diarista/guia", { mes, paga });
  }

  // ---- Os carros (services/cars.js)
  /** {id?, nome, sensor, por_mes, km?} -> o carro */
  async carroSalva(carro) {
    return (await this.meu("carros/salva", { carro })).carro;
  }
  async carroApaga(id) {
    return (await this.meu("carros/apaga", { carro: id })).carro;
  }
  async carroVolta(id) {
    return (await this.meu("carros/volta", { carro: id })).carro;
  }
  /** -> {leitura, mudaram: [{nome, dia}]} */
  carroAnota(id, km, em) {
    return this.meu("carros/anota", { carro: id, km, em });
  }
  async carroTira(id, em) {
    return (await this.meu("carros/tira", { carro: id, em })).leitura;
  }
  /** Os sensores de quilômetros do Home Assistant: [{id, nome, km}] */
  async carroSensores() {
    return (await this.meu("carros/sensores")).sensores;
  }

  /** As medidas de uma pessoa: {medidas: [{id, t, v, w, em, de}]}, da mais antiga para a mais nova. */
  medidas(quem) {
    return this.meu("medidas/lista", { quem });
  }

  /** medida: {t, v, w, em, id}; com o id de uma que existe, troca. */
  anotaMedida(quem, medida) {
    return this.meu("medidas/anota", { quem, medida });
  }

  apagaMedida(quem, medida) {
    return this.meu("medidas/apaga", { quem, medida });
  }

  /**
   * avisar: os minutos do Avisar antes; null tira; sair: quanto antes chegar, para a Hora de sair. pedido: o número da janela; com ele, o Salvar de
   * novo (deNovo) acha o que já entrou, em vez de criar outro.
   */
  createEvent(entityId, event, { pedido, deNovo, avisar, sair, etiqueta, aparelho, folha } = {}) {
    return this.call("calendar/event/create", { entity_id: entityId, event, ...(pedido ? { pedido, de_novo: !!deNovo } : {}), ...(avisar == null ? {} : { avisar }), ...(sair == null ? {} : { sair }), ...(etiqueta ? { etiqueta } : {}), ...(aparelho ? { aparelho } : {}), ...(folha ? { folha } : {}) });
  }

  /** A próxima etiqueta que a pessoa encostar: {tag, de}; {} em 1 minuto sem nenhuma. O mesmo pedido continua o de antes. */
  lerEtiqueta(pedido) {
    return this.meu("etiqueta/ler", { pedido });
  }

  pararEtiqueta(pedido) {
    return this.meu("etiqueta/parar", { pedido });
  }

  /** A etiqueta de um item da agenda; "" tira. */
  guardarEtiqueta(entityId, uid, etiqueta) {
    return this.meu("etiqueta/guardar", { entity_id: entityId, uid, etiqueta });
  }

  /** Os dias que faltam para um compromisso (services/countdown.js, no servidor); antes: ele, como está na tela. */
  contagemPor(entityId, uid, rid, figura, antes) {
    return this.meu("contagem/por", { entity_id: entityId, uid, ...(rid ? { recurrence_id: rid } : {}), figura, antes });
  }

  /** Os remédios de uma viagem. ref: {entity_id, uid, recurrence_id, antes} ou {fora: true}; o guarda leva o que mudou. */
  malaVer(ref) {
    return this.meu("mala/ver", ref);
  }

  malaGuarda(ref) {
    return this.meu("mala/guarda", ref);
  }

  contagemTirar(chave) {
    return this.meu("contagem/tirar", { chave });
  }

  /** O Como se faz: {tem, abre} do MemorIA; com lista, {folhas, erro} para escolher (shared/how-to-pages.js, no servidor). */
  folhas(lista = false) {
    return this.meu("folhas/get", { lista });
  }

  /** A folha de um item que já existe, sem mexer na agenda; null tira. */
  folhaGuarda(entityId, uid, folha) {
    return this.meu("folhas/guarda", { entity_id: entityId, uid, folha });
  }

  /** Os preparativos de um compromisso (services/preparations.js, no servidor): {chave, criadas, faltam}. */
  preparosCriar(pedido) {
    return this.meu("preparos/criar", pedido);
  }

  /** As tarefas abertas saem da lista: {sairam}; evento: saem com o compromisso, e voltam com ele. */
  preparosApagar(chave, evento = false) {
    return this.meu("preparos/apagar", { chave, evento });
  }

  preparosVoltar(chave) {
    return this.meu("preparos/voltar", { chave });
  }

  preparosDeixar(chave) {
    return this.meu("preparos/deixar", { chave });
  }

  /** O modelo da casa sai (valor null) ou volta como era. */
  preparosModelo(modelo, valor) {
    return this.meu("preparos/modelo", { modelo, valor });
  }

  /** Os aparelhos do Home Assistant que dizem quando terminam, abrem ou desligam: {aparelhos: [{nome, onde, opcoes}]}. palavras: os que dizem o estado com
   *  palavras que o CronologIA não reconhece. */
  aparelhosDaCasa(palavras = false) {
    return this.meu("aparelho/lista", palavras ? { palavras } : {});
  }

  /** Os estados que um sensor já teve: {estados: [{estado, quer_dizer}]}. */
  estadosDoAparelho(sensor) {
    return this.meu("aparelho/estados", { sensor });
  }

  /** Os sensores que servem em cada campo («medidas» ou «sono»): {opcoes: {campo: [{id, nome, onde, agora}]}, sugestoes: {pessoa: {campo: id}}}. */
  sensoresDaCasa(grupo) {
    return this.meu("sensores/lista", { grupo });
  }

  /** O aparelho de uma rotina: {id, faz, modo, aparelho}; null tira. */
  guardarAparelho(entityId, uid, aparelho) {
    return this.meu("aparelho/guardar", { entity_id: entityId, uid, aparelho });
  }

  /**
   * Mudar um evento, numa ordem só: {entity_id, uid} do que ficou. Onde o calendário não deixa mudar, o servidor troca (data/swap-event.js). para: vai
   * para outro calendário; outro: vira outro evento (a série que passa a voltar depois de feita); antes: como a janela o abriu; avisar: os minutos
   * do Avisar antes; sair: quanto antes chegar; null tira.
   */
  updateEvent(entityId, uid, event, { recurrenceId, range, para, outro, antes, avisar, sair, folha } = {}) {
    const msg = { entity_id: entityId, uid, event };
    if (recurrenceId) msg.recurrence_id = recurrenceId;
    if (range) msg.recurrence_range = range;
    if (para) msg.para = para;
    if (outro) msg.outro = true;
    if (folha !== undefined) msg.folha = folha; // A do Como se faz; null tira
    if (antes) msg.antes = antes;
    if (avisar !== undefined) msg.avisar = avisar;
    if (sair !== undefined) msg.sair = sair;
    return this.call("calendar/event/update", msg);
  }

  /** Onde está agora, e com que uid, o evento que a janela aberta conhece: {entity_id, uid, recurrence_id}. */
  eventoAtual(entityId, uid, recurrenceId) {
    return this.meu("event/atual", { entity_id: entityId, uid, ...(recurrenceId ? { recurrence_id: recurrenceId } : {}) });
  }

  /** antes: o evento como a tela o conhece, para os Apagados. -> {entity_id, uid, apagado: o id dele lá} */
  deleteEvent(entityId, uid, { recurrenceId, range, antes } = {}) {
    const msg = { entity_id: entityId, uid, ...(antes ? { antes } : {}) };
    if (recurrenceId) msg.recurrence_id = recurrenceId;
    if (range) msg.recurrence_range = range;
    return this.call("calendar/event/delete", msg);
  }

  setCalendarPrefs(entityId, prefs) {
    return this.meu("prefs/set_calendar", { entity_id: entityId, prefs });
  }

  setAppPrefs(prefs) {
    return this.meu("prefs/set_app", { prefs });
  }

  // ---- models: doses, chores, bills, maintenance (see services/home.js on the server)

  /** cb(index) now and whenever today's doses, chores, bills or maintenance change. */
  subscribeHome(cb) {
    return this.conn.subscribeMessage(cb, { type: "cronologia/home/subscribe" });
  }

  /** Pular: a routine or a dose not done this time -> {skipped, next?} */
  skipCheck(key) {
    return this.meu("check/set", { key, done: true, kind: "rotina", skip: true });
  }

  /** frac: a routine concluded with only that part, no rest for tomorrow. */
  setCheck(key, done, kind, who, frac) {
    return this.meu("check/set", { key, done, kind, ...(who ? { who } : {}), ...(frac ? { frac } : {}) });
  }

  /** Feito em parte: 25, 50 or 75% of a routine; the rest goes to the next day. */
  checkPart(key, frac, who) {
    return this.meu("check/part", { key, frac, ...(who ? { who } : {}) });
  }

  /** km: os quilômetros do painel, na manutenção de um carro. */
  maintDone(entityId, uid, who, km = null) {
    return this.meu("maint/done", { entity_id: entityId, uid, ...(who ? { who } : {}), ...(km != null ? { km } : {}) });
  }

  /**
   * Mais › Rotinas › Selecionar. acao "alterar" with itens [{id, campos: {quem?, pontos?, comodos?}}], or "apagar" with itens [id] -> {feitos,
   * falhas: [{nome, erro}], desfazer: [{id, campos}]}
   */
  catalogBulk(acao, itens) {
    return this.meu("catalog/bulk", { acao, itens });
  }

  /** Amanhã: this time of a routine or a maintenance goes to tomorrow -> {moved, next, undo}; Desfazer: maintUndo */
  toTomorrow(entityId, uid, hoje = false, rid = null) {
    // rid (Fazer hoje): this time of one the calendar repeats
    return this.meu("event/tomorrow", { entity_id: entityId, uid, ...(hoje ? { para: "hoje" } : {}), ...(rid ? { recurrence_id: rid } : {}) });
  }

  /** Pular a maintenance: not done this time -> {skipped, moved, next?, undo?, key?} */
  maintSkip(entityId, uid) {
    return this.meu("maint/skip", { entity_id: entityId, uid });
  }

  // ---- Recompensas
  scoreReassign(key, who) {
    return this.meu("score/reassign", { key, who });
  }

  scoreExtra(who, points, title) {
    return this.meu("score/extra", { who, points, title });
  }

  scoreDemerit(id, who) {
    return this.meu("score/demerit", { demerit: id, who });
  }

  scoreRemove(key) {
    return this.meu("score/remove", { key });
  }

  scoreLog(before, limit, from, to) {
    return this.meu("score/log", { before, limit, ...(from ? { from, to } : {}) });
  }

  scoreRestore(key) {
    return this.meu("score/restore", { key });
  }

  scorePrizes(period, shared, per) {
    return this.meu("score/prizes", { period, shared, per });
  }

  scoreReward(period, text) {
    return this.meu("score/reward", { period, text });
  }

  scoreDelivered(period, delivered) {
    return this.meu("score/delivered", { period, delivered });
  }

  maintUndo(entityId, uid) {
    return this.meu("maint/undo", { entity_id: entityId, uid });
  }

  /** data: paga num dia que já passou. */
  payBill(id, valor, data) {
    return this.meu("contas/pagar", { conta: id, ...(valor ? { valor } : {}), ...(data ? { data } : {}) });
  }

  unpayBill(id) {
    return this.meu("contas/desfazer", { conta: id });
  }

  newBill(conta) {
    return this.meu("contas/nova", { conta });
  }

  // ---- Dados: exports, backups, import, versions
  dataUrl(fmt) {
    return new URL(`api/export/${fmt}`, location.href).href;
  }

  importData(file) {
    return pedir("api/import", corpoArquivo(file));
  }

  /** O que o Restaurar deixou de fora por já estar no calendário em outro dia ou horário, e a pessoa quer também. */
  bringEvents(events) {
    return this.meu("data/bring", { events });
  }

  /** entityId: outro calendário, quando o de antes não existe mais. -> {voltaram, haviam, calendario, cals, falhas, faltou} */
  trazDeVolta(ids, entityId = "") {
    return this.meu("apagados/voltar", { ids, ...(entityId ? { entity_id: entityId } : {}) });
  }

  /** As cópias antigas de rotinas que o app esconde: [{key, cal, summary, dia}]. */
  copias() {
    return this.meu("copias/list");
  }

  /** -> {sairam, faltam, erro: a frase} */
  tirarCopias(keys) {
    return this.meu("copias/tirar", { keys });
  }

  /** Mais › Configurações › Dados › Começar do zero. */
  resetData() {
    return this.meu("data/reset");
  }

  addTodo(entityId, task) {
    return this.meu("todo/add", { entity_id: entityId, task });
  }

  /** Agora › MemorIA: the trecho of now and the next two, of the person of this screen (fresh: past the cache). */
  /** The sheet of now of the MemorIA, at the clock of this phone (like the Agora of the MemorIA, in any time zone). */
  memoriaNow(fresh = false, now = new Date(), casa = false) {
    const two = (n) => String(n).padStart(2, "0");
    return this.meu("memoria/agora", { fresh, ...(casa ? { casa: true } : {}), hora: `${two(now.getHours())}:${two(now.getMinutes())}`, dia: `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}` });
  }

  aiUsage() {
    return this.meu("ai/usage");
  }

  // Informações médicas dos remédios
  medInfoList() {
    return this.meu("med_info/list");
  }

  medInfoFetch(payload) {
    return this.meu("med_info/fetch", payload);
  }

  medInfoSave(payload) {
    return this.meu("med_info/save", payload);
  }

  medInfoDelete(payload) {
    return this.meu("med_info/delete", payload);
  }

  // Quanto resta do remédio: o que há em casa, o Comprei mais (n menor que zero desfaz) e a lista de compras do EconomIA
  estoqueSave(payload) {
    return this.meu("estoque/save", payload);
  }

  estoqueSoma(payload) {
    return this.meu("estoque/soma", payload);
  }

  estoqueLista(payload) {
    return this.meu("estoque/lista", payload);
  }

  footballState() {
    return this.meu("football/state");
  }

  footballKey(key) {
    return this.meu("football/key", { key });
  }

  footballTeams(league) {
    return this.meu("football/teams", { league });
  }

  voosEstado() {
    return this.meu("voos/estado");
  }

  voosChave(key) {
    return this.meu("voos/chave", { key });
  }

  voosTestar() {
    return this.meu("voos/testar");
  }

  voosAdicionar({ codigo, data, nota = "" }) {
    return this.meu("voos/adicionar", { codigo, data, nota });
  }

  voosRemover(vooId) {
    return this.meu("voos/remover", { voo_id: vooId });
  }

  voosAtualizar(vooId = "") {
    return this.meu("voos/atualizar", vooId ? { voo_id: vooId } : {});
  }

  /** Trazer uma lista do ResolvIA: what each task would become, then create the routines. */
  bringPreview(entityId) {
    return this.meu("todo/bring_preview", { entity_id: entityId });
  }

  bring(entityId, calendar, uids, remove = true) {
    return this.meu("todo/bring", { entity_id: entityId, calendar, uids, remove });
  }

  setTodo(entityId, uid, done, who = "") {
    return this.meu("todo/set", { entity_id: entityId, uid, done, who });
  }

  /** Testar (Mais › Avisos): a test alert on the phones of this person (never a device picked here). */
  testAlert(person) {
    return this.meu("notify/test", { person });
  }

  /** Lembrete diário › Testar: on the phones of the one using the app. */
  testScoreReminder() {
    return this.meu("score/remind_test", {});
  }

  /** Lembrar alguém: quem da casa tem celular, e o lembrete de uma rotina ou manutenção. */
  lembrarPessoas() {
    return this.meu("lembrar/people");
  }

  lembrar(key, para) {
    return this.meu("lembrar", { key, para });
  }

  exportUrl({ calendars, start, end }) {
    const u = new URL("api/export/ics", location.href);
    u.searchParams.set("calendars", calendars.join(","));
    u.searchParams.set("start", start);
    u.searchParams.set("end", end);
    return u.href;
  }

  /** Raw PCM (Int16, 16 kHz, mono) -> {text} */
  voiceText(pcm) {
    return pedir("api/voice", corpoVoz(pcm));
  }

  /** Conversa with the clip: the files go by POST. */
  chat(payload) {
    return pedir("api/chat", corpoJson(payload));
  }

  extract(payload) {
    return pedir("api/extract", corpoJson(payload));
  }

  // Os arquivos das contas, das manutenções e dos remédios (/api/anexos)
  /** {anexos, notebook (o CorrerIA conectado), receitas (a chave das receitas)} de um item (o calendário e o uid). */
  anexos(chave) {
    return pedir(`api/anexos?${new URLSearchParams({ chave })}`, { method: "GET" });
  }

  /** Guarda um arquivo: q = {chave} (ou {cal, titulo, inicio}, o item novo) + {tipo, rotulo, dia, titulo}. */
  anexar(q, file) {
    return pedir(`api/anexos?${new URLSearchParams(q)}`, { body: file, headers: { "x-file-name": encodeURIComponent(file.name || "") } });
  }

  anexoUrl(a) {
    return new URL(`api/anexos/${a.hash}/${a.id}`, location.href).href;
  }

  apagarAnexo(a) {
    return pedir(`api/anexos/${a.hash}/${a.id}`, { method: "DELETE" });
  }

  /** Ler com a IA: {item, tipo}, as sugestões (nada muda sozinho). */
  lerAnexo(a) {
    return pedir(`api/anexos/${a.hash}/${a.id}/ler`, { method: "POST" });
  }

  /** Mandar ao Gemini Notebook: deixa na pasta de entrada daqui; o CorrerIA manda. */
  anexoNotebook(a) {
    return pedir(`api/anexos/${a.hash}/${a.id}/notebook`, { method: "POST" });
  }

  /** Quem tem remédio e as receitas de cada um: {pessoas: [{nome, receitas}], fora}. */
  folhaMedica() {
    return pedir("api/folha-medica", { method: "GET" });
  }

  folhaPdfUrl({ quem, dias, cor }) {
    return new URL(`api/folha-medica.pdf?${new URLSearchParams({ quem, dias, ...(cor ? { cor } : {}) })}`, location.href).href;
  }

  /** Dados para Gráficos e Relatório (e URL do PDF). */
  reportData(qs = "") {
    return pedir(`api/relatorio${qs ? `?${qs}` : ""}`, { method: "GET" });
  }

  reportPdfUrl(qs = "") {
    return new URL(`api/relatorio.pdf${qs ? `?${qs}` : ""}`, location.href).href;
  }
}
