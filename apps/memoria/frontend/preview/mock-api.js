// In-memory stand-in for the MemorIA server, used by the preview page.
// Mirrors the server's rules (ids, times, conflicts) closely enough for the UI.
import { DEFAULT_PERIODS, PAPERS, PERIODS, durOk, normTime, ownerName } from "../../rootfs/app/services/schedule.js";
import { doMerge } from "../../rootfs/app/data/merge.js";
import { MAX_TEXT, setCheck } from "../../rootfs/app/helpers/writing.js";
import { rowWent, buildSheet } from "../../rootfs/app/ai/conversation-page.js";
import { changeMenu, repeatWeek } from "../../rootfs/app/services/week-menu.js";
import { readTexts } from "../../rootfs/app/services/text-files.js";
import { wifiOf } from "../../rootfs/app/services/wifi.js";
import { cleanSpoken, photosOf } from "../../rootfs/app/helpers/links.js";
import { dueOk, idleOk } from "../../rootfs/app/services/block-days.js";
import { NAME } from "../../rootfs/app/shared/text-sizes.js";

const COLORS = ["vermelho", "coral", "laranja", "ouro", "verde", "menta", "turquesa", "azul", "indigo", "lilas", "rosa", "grafite"];
const id = () => Math.random().toString(16).slice(2, 14).padEnd(12, "0");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const clone = (x) => JSON.parse(JSON.stringify(x));
const times = (list) => [...new Set((list || []).map(normTime).filter(Boolean))].sort();

function sample() {
  const now = Date.now();
  const day = 86400000;
  const categories = [
    { id: "catpessoal1", name: "Pessoal", color: "lilas", order: 0 },
    { id: "cattrabalho", name: "Trabalho", color: "laranja", order: 1 },
  ].map((c) => ({ ...c, created: now - 30 * day, updated: now - 30 * day }));
  const blocks = [
    // Treino is Beto's (it doesn't open in Ana's Agora); Diário is Ana's; Viagem, archived
    { id: "treino00001", name: "Treino", color: "azul", paper: "quadriculado", periods: [], times: ["07:00"], order: 0, category: "catpessoal1", owner: "Beto" },
    { id: "trabalho001", name: "Trabalho", color: "laranja", paper: "pautado", periods: ["manha", "tarde"], times: [], order: 1, category: "cattrabalho" },
    { id: "diario00001", name: "Diário", color: "lilas", paper: "pautado", periods: ["noite"], times: ["22:00"], order: 2, category: "catpessoal1", owner: "Ana" },
    { id: "ideias00001", name: "Ideias", color: "menta", paper: "pontilhado", periods: [], times: [], order: 3 },
    { id: "viagem00001", name: "Viagem", color: "ouro", paper: "pautado", periods: [], times: ["08:00"], order: 4, archived: now - 20 * day },
  ].map((b) => ({ ...b, created: now - 30 * day, updated: now - 2 * day }));
  const pg = (block, text, ago, extra = {}) => ({ id: id(), block, text, times: [], created: now - ago, updated: now - ago, ...extra });
  const pages = [
    pg("treino00001", "Treino A — peito e tríceps\n\nSupino reto 4x10 · 40 kg\nSupino inclinado 3x12\nCrucifixo 3x12\nTríceps corda 4x12\nPrancha 3x 45s\n\nSemana que vem: subir a carga do supino.", 3 * day),
    pg("treino00001", "Treino B — costas e bíceps\n\nPuxada frente 4x10\nRemada baixa 3x12\nRosca direta 3x10\nRosca martelo 3x12\nAbdominal 3x20", 1 * day),
    pg("trabalho001", "Semana\n\n- Revisar a proposta do cliente\n- Ligar para o contador\n- Mandar o orçamento da reforma\n- Fechar o relatório de outubro", 2 * day),
    pg("trabalho001", "Reunião das 10h\n\nPauta:\n1. Cronograma do projeto\n2. Orçamento de outubro\n3. Próximos passos\n\nLevar o notebook e o carregador.", 1 * day, { times: ["10:00"] }),
    pg("diario00001", "Domingo\n\nAlmoço com a família e à tarde arrumei a garagem. Achei a caixa de fotos antigas, vale separar umas para emoldurar.", 2 * day),
    pg("diario00001", "Hoje\n\nGratidão:\n• café da manhã com calma\n• terminei o livro da semana\n• caminhada no fim da tarde\n\nAmanhã: acordar 6h30 e não pular o treino.", 6 * 3600000),
    pg("ideias00001", "Bolo de cenoura\n\nReceita para domingo:\n[Receita da vó](https://www.receitas-exemplo.com.br/receita/23-bolo-de-cenoura.html)\n\nCobertura de chocolate: https://www.google.com/search?q=cobertura+de+chocolate+para+bolo&sca_esv=a1b2c3&ei=XyZ123abc&oq=cobertura&gs_lp=EgZwc3ktYWIiCWNvYmVydHVyYQ.\n\nComprar: cenoura, ovos, farinha.", 3 * day),
    pg("viagem00001", "Roteiro da serra\n\nSexta: sair cedo, almoço na estrada.\nSábado: trilha da cachoeira.\nDomingo: feira e volta.", 40 * day),
    pg("viagem00001", "Mala\n\n- Casaco\n- Bota de trilha\n- Protetor solar", 39 * day),
    pg("ideias00001", "Ideias para a casa\n\n- Sensor de presença no corredor\n- Luz da varanda acender no pôr do sol\n- Quadro de recados na cozinha\n- Lembrete de regar as plantas às 18h", 4 * day),
  ];
  return { version: 1, periods: { ...DEFAULT_PERIODS }, app: {}, categories, blocks, pages };
}

// As pessoas e os pets da CronologIA com a cor de cada um (o pessoas do integracao.json de lá)
const PEOPLE_LIST = [{ nome: "Ana", pet: false, cor: "rosa" }, { nome: "Beto", pet: false, cor: "menta" }, { nome: "Rex", pet: true, cor: "ouro" }];

// Um InventarIA inventado para a prévia (Integrações › InventarIA), lido só com as opções ligadas
const INV = {
  comodos: [
    { id: "cozinha", nome: "Cozinha", itens: 2, cor: "laranja" }, // A cor do cômodo no InventarIA
    { id: "sala", nome: "Sala", itens: 2, cor: "azul" },
    { id: "lavanderia", nome: "Lavanderia", itens: 1 },
    { id: "bens", nome: "Bens", itens: 1, tipo: "bens" }, // A área Bens (sem o Usar bens, fica de fora)
  ],
  itens: [
    { id: "geladeira", nome: "Geladeira", comodo: "cozinha", zona: "" },
    { id: "fogao", nome: "Fogão", comodo: "cozinha", zona: "" },
    { id: "tv", nome: "TV", comodo: "sala", zona: "Rack" },
    { id: "ar-sala", nome: "Ar-condicionado", comodo: "sala", zona: "" },
    { id: "lavadora", nome: "Máquina de lavar", comodo: "lavanderia", zona: "" },
    { id: "carro", nome: "Carro", comodo: "bens", zona: "" },
  ],
};
const invIds = (list, max) => (Array.isArray(list) ? [...new Set(list.filter((x) => typeof x === "string" && /^[A-Za-z0-9_-]{1,64}$/.test(x)))].slice(0, max) : []);

const CONVERSATION = buildSheet({
  titulo: "Consulta da Ana com a pediatra",
  resumo: "- A garganta está inflamada, sem infecção.\n- O xarope é por 7 dias, depois das refeições.\n- Se a febre passar de 38,5 °C, é para ligar para o consultório.",
  fazer: [
    { texto: "Voltar na consulta", data: "2027-01-08", hora: "15:30" },
    { texto: "Tomar o xarope de 8 em 8 horas", data: "", hora: "" },
    { texto: "Marcar o exame de sangue no laboratório perto da escola e levar o pedido assinado", data: "2027-01-04", hora: "" },
  ],
  falas: [{ nome: "Médica", texto: "Bom dia, Ana. O que está acontecendo?" }, { nome: "Ana", texto: "Bom dia, doutora. A garganta dói desde sexta." }],
});

export class MockApi {
  constructor() {
    this.data = sample();
    this.subs = new Set();
    this.lista = new Set(); // A lista do EconomIA inventado
    this.compras = true;
    this.grava = { da: true, gravacoes: [], livre: 41000, janelas: { cronologia: "/app/cronologia", resolvia: "/app/resolvia" } }; // 1.136.0
  }

  // 1.136.0, o Gravar conversa (inventado): el.api.grava.gravacoes são as gravações; el.api.semRede = true, a rede caiu. O texto da
  // folha sai pronto um pouco depois do Pronto
  emitWrite() {
    this.emit({ kind: "gravacoes", ...clone(this.grava) });
  }
  async gravarComecar(block) {
    await wait(40);
    const g = { id: id(), bloco: block, uid: "u-ana", quem: "Ana", em: Date.now(), estado: "gravando", segundos: 0 };
    this.grava.gravacoes.push(g);
    this.emitWrite();
    return { id: g.id };
  }
  _recording(id) {
    const g = this.grava.gravacoes.find((x) => x.id === id);
    if (!g) throw Object.assign(new Error("Esta gravação não existe mais."), { code: "gone" });
    return g;
  }
  async gravarSom(id, pos, sound) {
    await wait(20);
    if (this.semRede) throw Object.assign(new Error("Sem conexão."), { code: "disconnected" });
    const g = this._recording(id);
    this.som = Math.max(this.som || 0, pos + sound.length);
    g.segundos = Math.floor(this.som / 32000);
    return { tem: this.som };
  }
  async gravarEscrever(id) {
    await wait(30);
    const g = this._recording(id);
    Object.assign(g, { estado: "escrevendo", parte: 0, partes: 1 });
    this.emitWrite();
    setTimeout(async () => {
      const page = await this.savePage({ block: g.bloco, text: CONVERSATION });
      Object.assign(g, { estado: "pronta", page: page.id, nome: CONVERSATION.split("\n")[0] });
      this.emitWrite();
    }, 900);
  }
  async gravarApagar(id) {
    await wait(30);
    this._recording(id);
    this.grava.gravacoes = this.grava.gravacoes.filter((x) => x.id !== id);
    this.emitWrite();
  }

  /** 1.86.0: os cômodos e os equipamentos do InventarIA inventado, como o servidor manda. */
  roomsState() {
    const on = this.data.app.rooms_on === true;
    const eon = this.data.app.equips_on === true;
    if (!on && !eon) return { encontrado: true, comodos: [], itens: [], erro: null, versao: null, at: null };
    const bon = this.data.app.bens_on === true;
    const outside = (x) => bon || (x.tipo !== "bens" && x.comodo !== "bens");
    return { encontrado: true, comodos: clone(INV.comodos).filter(outside), itens: eon ? clone(INV.itens).filter(outside) : [], erro: null, versao: "1.153.0", at: new Date().toISOString(), bens: true };
  }

  async rooms() {
    await wait(200);
    return this.roomsState();
  }

  // 1.106.0, Gemini Notebook (the estado.json of the CorrerIA, invented): off in the preview; the visual checks turn it on
  // with el.api.nb.conectado = true and el.api.emitNotebook()
  notebookState() {
    if (!this.nb) this.nb = { conectado: false, blocos: {} };
    return clone(this.nb);
  }
  emitNotebook() {
    this.emit({ kind: "notebook", notebook: this.notebookState() });
  }
  async notebook() {
    await wait(30);
    return this.notebookState();
  }
  async notebookMandar(blockId) {
    await wait(60);
    if (!this.notebookState().conectado) throw Object.assign(new Error("O Gemini Notebook não está conectado no CorrerIA."), { code: "invalid_format" });
    this.nb.blocos[blockId] = { estado: "fila", texto: "Na fila do CorrerIA" };
    this.emitNotebook();
    return this.notebookState();
  }

  // 1.130.0, a lista de compras do EconomIA (inventada): el.api.lista é o que está nela, e o Café foi comprado ontem
  async comprasSaber(names) {
    await wait(120);
    const yesterday = new Date(Date.now() - 86400000);
    const ymd = `${yesterday.getFullYear()}-${String(yesterday.getMonth() + 1).padStart(2, "0")}-${String(yesterday.getDate()).padStart(2, "0")}`;
    return { itens: names.map((name) => ({ nome: name, item: name, na_lista: this.lista.has(name), ultima: /^(café|carvão)$/i.test(name) ? ymd : "" })) };
  }
  async comprasPor(names) {
    await wait(120);
    const gasStations = names.filter((n) => !this.lista.has(n));
    for (const n of gasStations) this.lista.add(n);
    return { postos: gasStations, novos: gasStations, lista: "" };
  }
  async comprasTirar(names) {
    await wait(60);
    for (const n of names) this.lista.delete(n);
    return { tirados: names };
  }

  onStatus() {}
  onReconnect() {}

  emit(event) {
    for (const cb of this.subs) setTimeout(() => cb(clone(event)), 10);
  }

  async novidades() {
    return { versoes: typeof __NOVIDADES__ === "undefined" ? [] : __NOVIDADES__ };
  }

  async bootstrap() {
    await wait(60);
    // atalho: no path in the preview (outside Home Assistant); ?atalho=/app/... shows the card (the visual checks)
    const shortcut = (typeof location !== "undefined" && new URLSearchParams(location.search).get("atalho")) || null;
    return { version: typeof __MEMORIA_VERSION__ === "string" ? __MEMORIA_VERSION__ : "dev", atalho: shortcut, user: { name: "Ana Souza", person: "Ana", login: true }, people: ["Ana", "Beto"], pessoas: PEOPLE_LIST, ai: await this.aiStatus(), data: clone(this.data), correria: { ultimo: null }, rooms: this.roomsState(), notebook: this.notebookState(), compras: this.compras, gravar: clone(this.grava) };
  }

  // De quem é: the people of the house (Ana uses the preview)
  async people() {
    await wait(40);
    return { people: ["Ana", "Beto"], person: "Ana", pessoas: PEOPLE_LIST };
  }

  async aiStatus() {
    await wait(300);
    const entities = [
      { id: "ai_task.google_ai_task", name: "Google AI Task", images: true, available: true },
      { id: "ai_task.ollama_ai_task", name: "Ollama AI Task", images: false, available: true },
    ];
    const sel = this.data.app.ai_entity || "";
    // a escolhida que saiu (do Home Assistant ou do CorrerIA): sem IA, e o porquê, como o servidor (ai/ai.js, resolve)
    if (sel && !entities.some((e) => e.id === sel)) {
      const central = { "correria.claude": "Claude pelo CorrerIA", "correria.gemini": "Gemini pelo CorrerIA" }[sel];
      const reason = central
        ? `O ${central} não está mais disponível. Ligue em Mais › Configurações › Integrações › CorrerIA e confira as Chaves para os módulos no CorrerIA.`
        : "A IA escolhida não está mais no Home Assistant. Escolha outra em Mais › Configurações › Integrações.";
      return { ready: false, images: false, selected: sel, selected_photos: this.data.app.ai_photos || "", using: null, entities, reason };
    }
    const using = entities.find((e) => e.id === sel) || entities[0];
    return {
      ready: true,
      images: using.images,
      selected: sel,
      selected_photos: this.data.app.ai_photos || "",
      using: { id: using.id, name: using.name },
      entities,
      reason: using.images ? null : `${using.name} não lê fotos. Escolha outra IA em Mais › Configurações › Integrações.`,
    };
  }

  async subscribe(cb) {
    this.subs.add(cb);
    return () => this.subs.delete(cb);
  }

  async savePage(input) {
    await wait(40);
    const d = this.data;
    const now = Date.now();
    let p = d.pages.find((x) => x.id === input.id);
    if (!p && typeof input.antes === "string") throw Object.assign(new Error("A folha foi apagada em outro aparelho"), { code: "gone" });
    const block = "block" in input ? input.block : p && p.block;
    if (!d.blocks.some((b) => b.id === block)) throw Object.assign(new Error("bloco não existe"), { code: "invalid_format" });
    if (p && Number.isFinite(input.base) && input.base < p.updated && "text" in input && input.text !== p.text) {
      // como o servidor: linhas diferentes se juntam
      const together = typeof input.antes === "string" ? doMerge(input.antes, String(input.text), p.text) : null;
      if (together == null) throw Object.assign(new Error("Esta folha mudou em outro aparelho"), { code: "conflict", page: clone(p) });
      input = { ...input, text: together };
    }
    // como o servidor: grande demais é recusada, e o updated é a hora do texto (os horários e o bloco não mudam)
    if ("text" in input && String(input.text).length > MAX_TEXT) throw Object.assign(new Error("A folha ficaria grande demais."), { code: "invalid_format" });
    const newItem = !p;
    if (!p) {
      const created = Number.isFinite(input.created) && input.created <= now ? input.created : now;
      p = { id: /^[a-z0-9]{6,32}$/i.test(input.id || "") ? input.id : id(), block, text: "", times: [], created };
      d.pages.push(p);
    }
    const before = p.text;
    p.block = block;
    if ("text" in input) p.text = String(input.text);
    if ("times" in input) p.times = times(input.times);
    if ("dur" in input) {
      if (durOk(input.dur)) p.dur = input.dur;
      else delete p.dur;
    }
    if (newItem || p.text !== before) p.updated = Math.max(now, (p.updated || 0) + 1);
    this.emit({ kind: "page", page: p, ...(newItem || p.text !== before ? { quem: "Ana" } : {}) });
    return clone(p);
  }

  async saveMarks(pid, at, lines) {
    await wait(30);
    const d = this.data;
    if (!d.pages.some((p) => p.id === pid)) throw Object.assign(new Error("página não existe"), { code: "invalid_format" });
    d.marks = { ...(d.marks || {}) };
    const clean = [...new Set((lines || []).map((l) => String(l).replace(/\s+/g, " ").trim()).filter(Boolean))];
    if (clean.length) d.marks[pid] = { at, lines: clean };
    else delete d.marks[pid];
    this.emit({ kind: "marks", id: pid, marks: d.marks[pid] || null });
    return clone(d.marks[pid] || null);
  }

  /** 1.137.0: o Wi-Fi da visita (como o servidor; sem wifiPdfUrl: na prévia não há PDF). */
  async saveWifi(pid, wifi) {
    await wait(60);
    const d = this.data;
    if (!d.pages.some((p) => p.id === pid)) throw Object.assign(new Error("Esta folha foi apagada em outro aparelho"), { code: "gone" });
    d.wifi = { ...(d.wifi || {}) };
    if (wifi) d.wifi[pid] = wifiOf(wifi);
    else delete d.wifi[pid];
    this.emit({ kind: "wifi", id: pid, wifi: d.wifi[pid] || null });
    return clone(d.wifi[pid] || null);
  }

  /** Marcar no Agora, uma linha, sobre as marcas daqui (como o servidor). */
  async markLine(pid, at, line, marked) {
    const m = (this.data.marks || {})[pid];
    const set = new Set(m && m.at === at ? m.lines : []);
    if (marked) set.add(line);
    else set.delete(line);
    return this.saveMarks(pid, at, [...set]);
  }

  /** Marcar uma caixa da folha, só a linha (como o servidor). */
  async checkLine(pid, n, text, done, wasDone = "") {
    const p = this.data.pages.find((x) => x.id === pid);
    if (!p) throw Object.assign(new Error("A folha foi apagada em outro aparelho"), { code: "gone" });
    const newItem = wasDone ? rowWent(p.text, n, text, wasDone) : setCheck(p.text, n, text, done);
    if (newItem == null) throw Object.assign(new Error("Esta linha mudou em outro aparelho. Marque de novo."), { code: "changed", page: clone(p) });
    return this.savePage({ id: pid, text: newItem });
  }

  async deletePage(pid) {
    await wait(30);
    const page = this.data.pages.find((p) => p.id === pid);
    if (page && page.text.trim()) this._didDelete("folha", this.data.blocks.find((b) => b.id === page.block), [page]);
    this.data.pages = this.data.pages.filter((p) => p.id !== pid);
    if (this.data.wifi) delete this.data.wifi[pid];
    this.emit({ kind: "page_deleted", id: pid });
    return null;
  }

  // O Cardápio da semana
  // Os consumíveis do InventarIA inventado que estão para vencer: el.api.vencendo = [{nome, tambem, vence}]
  async cardapioVencendo() {
    await wait(40);
    return { itens: clone(this.vencendo || []) };
  }
  async cardapioRepetir(blockId, start) {
    await wait(120);
    if (this.semConexao) throw new Error("Sem conexão com o Home Assistant. Tente de novo.");
    const b = this.data.blocks.find((x) => x.id === blockId);
    const days = repeatWeek(this.data, b, start, new Date());
    if (days.length) b.menu = days.reduce((menu, d) => changeMenu(menu, d.dia, d.escolha), b.menu);
    return { block: structuredClone(b), dias: days };
  }
  async cardapioDia(blockId, day, choice) {
    await wait(120);
    if (this.semConexao) throw new Error("Sem conexão com o Home Assistant. Tente de novo.");
    const b = this.data.blocks.find((x) => x.id === blockId);
    const menu = changeMenu(b.menu, day, choice);
    if (menu) b.menu = menu;
    else delete b.menu;
    return structuredClone(b);
  }

  async saveBlock(input) {
    await wait(40);
    const d = this.data;
    const now = Date.now();
    let b = input.id && d.blocks.find((x) => x.id === input.id);
    if (input.id && !b) throw Object.assign(new Error("Este bloco foi apagado em outro aparelho"), { code: "gone" });
    const isNew = !b;
    if (!b) {
      b = { id: id(), created: now, order: d.blocks.length };
      d.blocks.push(b);
    }
    // only what came (like the server): Arquivar sends just {id, archived}
    if ("name" in input || isNew) b.name = (input.name || "Novo bloco").slice(0, NAME);
    if ("color" in input || isNew) b.color = COLORS.includes(input.color) ? input.color : "lilas";
    if ("paper" in input || isNew) b.paper = PAPERS.includes(input.paper) ? input.paper : "pautado";
    if ("periods" in input || isNew) b.periods = (input.periods || []).filter((p) => PERIODS.some((x) => x.id === p));
    if ("times" in input || isNew) b.times = times(input.times);
    if ("dur" in input) {
      if (durOk(input.dur)) b.dur = input.dur;
      else delete b.dur;
    }
    for (const [k, ok] of [["parado", idleOk], ["vence", dueOk]]) if (k in input && ok(input[k])) b[k] = input[k];
    if ("owner" in input) {
      const owner = ownerName(input.owner);
      if (owner) b.owner = owner;
      else delete b.owner;
    }
    // 1.133.0, Só eu vejo: o servidor põe o login de quem ligou, e o bloco fica dela
    if ("so" in input) {
      if (input.so) b.so = "u-ana";
      else delete b.so;
    }
    if (b.so) b.owner = "Ana";
    for (const [k, max] of [["rooms", 40], ["equips", 10]]) {
      if (!(k in input)) continue;
      const ids = invIds(input[k], max);
      if (ids.length) b[k] = ids;
      else delete b[k];
    }
    if ("archived" in input) {
      if (input.archived) b.archived = b.archived || now;
      else delete b.archived;
    }
    if ("nb_auto" in input) {
      if (input.nb_auto === true) b.nb_auto = true;
      else delete b.nb_auto;
    }
    if ("nb" in input) {
      if (input.nb === true) b.nb = true;
      else {
        delete b.nb;
        delete b.nb_auto;
      }
    }
    if ("cardapio" in input) {
      if (input.cardapio === true) b.cardapio = true;
      else delete b.cardapio;
    }
    if ("category" in input) {
      if (input.category && !d.categories.some((c) => c.id === input.category)) throw Object.assign(new Error("categoria não existe"), { code: "invalid_format" });
      if (input.category) b.category = input.category;
      else delete b.category;
    }
    b.updated = now;
    this.emit({ kind: "block", block: b });
    return clone(b);
  }

  async saveCategory(input) {
    await wait(40);
    const d = this.data;
    const now = Date.now();
    const key = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
    let c = input.id && d.categories.find((x) => x.id === input.id);
    if ("name" in input || !c) {
      const name = String(input.name || "").replace(/\s+/g, " ").trim().slice(0, NAME);
      if (!name) throw Object.assign(new Error("Dê um nome à categoria."), { code: "invalid_format" });
      if (d.categories.some((x) => x !== c && key(x.name) === key(name))) throw Object.assign(new Error(`Já existe a categoria ${name}.`), { code: "invalid_format" });
      if (!c) {
        c = { id: id(), created: now, order: d.categories.length, color: "grafite" };
        d.categories.push(c);
      }
      c.name = name;
    }
    if (COLORS.includes(input.color)) c.color = input.color;
    if ("inactive" in input) {
      if (input.inactive === true) c.inactive = true;
      else delete c.inactive;
    }
    c.updated = now;
    this.emit({ kind: "category", category: c });
    return clone(c);
  }

  async deleteCategory(cid) {
    await wait(40);
    const d = this.data;
    // Em algum bloco, ela fica inativa, como no servidor
    if (d.blocks.some((b) => b.category === cid)) {
      const category = await this.saveCategory({ id: cid, inactive: true });
      return { inativa: true, category, blocks: [] };
    }
    d.categories = d.categories.filter((c) => c.id !== cid);
    const blocks = [];
    for (const b of d.blocks) {
      if (b.category !== cid) continue;
      delete b.category;
      blocks.push(b);
    }
    this.emit({ kind: "category_deleted", id: cid, blocks: clone(blocks) });
    return { blocks: clone(blocks) };
  }

  async deleteBlock(bid) {
    await wait(40);
    const d = this.data;
    const pages = d.pages.filter((p) => p.block === bid).map((p) => p.id);
    const block = d.blocks.find((b) => b.id === bid);
    this._didDelete("bloco", block, d.pages.filter((p) => p.block === bid));
    d.blocks = d.blocks.filter((b) => b.id !== bid);
    d.pages = d.pages.filter((p) => p.block !== bid);
    for (const pid of pages) if (d.wifi) delete d.wifi[pid];
    this.emit({ kind: "block_deleted", id: bid, pages });
    return { pages };
  }

  /** O Desfazer do Apagar bloco (como o servidor). */
  restoreBlock(bid) {
    return this.voltaApagado(bid);
  }

  /** 1.128.0: Dados › Apagados (como o servidor). */
  _didDelete(kind, block, pages) {
    const marks = Object.fromEntries(Object.entries(this.data.marks || {}).filter(([k]) => pages.some((p) => p.id === k)));
    this.lixo = [{ id: kind === "bloco" ? block.id : pages[0].id, tipo: kind, em: Date.now(), block, pages, marks }, ...(this.lixo || [])];
  }

  async apagados() {
    await wait(60);
    return (this.lixo || []).map((x) => ({ id: x.id, tipo: x.tipo, nome: x.tipo === "bloco" ? x.block.name : x.pages[0].text.split("\n")[0], bloco: x.block.name, folhas: x.pages.length, em: x.em }));
  }

  async voltaApagado(id) {
    await wait(40);
    const x = (this.lixo || []).find((y) => y.id === id);
    if (!x) throw Object.assign(new Error("Não dá mais para trazer de volta."), { code: "gone" });
    this.lixo = this.lixo.filter((y) => y !== x);
    if (!this.data.blocks.some((b) => b.id === x.block.id)) this.data.blocks.push(x.block);
    this.data.pages.push(...x.pages);
    this.data.marks = { ...(this.data.marks || {}), ...x.marks };
    const back = { block: x.block, pages: x.pages, marks: x.marks };
    this.emit({ kind: "block_restored", ...clone(back) });
    return clone(back);
  }

  /** 1.128.0: Versões desta folha: duas de exemplo. */
  async versoesDaFolha(id) {
    await wait(60);
    const p = this.data.pages.find((x) => x.id === id);
    const t = Date.now();
    this.versoes = this.versoes || { [id]: [{ em: t - 26 * 3600000, text: `${p.text}\n☐ Fermento\n☐ Canela em pó` }, { em: t - 3 * 86400000, text: p.text.split("\n").slice(0, 2).join("\n") }] };
    return clone((this.versoes[id] || []).filter((v) => v.text !== p.text));
  }

  async voltarFolha(id, at) {
    const v = (await this.versoesDaFolha(id)).find((x) => x.em === at);
    return this.savePage({ id, text: v.text });
  }

  /** 1.128.0: Importar arquivos de texto (text-files.js), como o servidor. */
  async importTexts(texts) {
    await wait(150);
    const now = Date.now();
    const readSet = readTexts(texts, this.data);
    for (const [i, b] of readSet.entries()) {
      const block = { id: id(), name: b.nome, color: COLORS[(this.data.blocks.length + 2) % COLORS.length], paper: "pautado", periods: b.periodos, times: b.horarios, order: this.data.blocks.length, created: now + i, updated: now + i };
      const pages = b.folhas.map((f, n) => ({ id: id(), block: block.id, text: f.texto, times: f.horarios, created: f.criada || now + n, updated: f.criada || now + n }));
      this.data.blocks.push(block);
      this.data.pages.push(...pages);
      this.emit({ kind: "block_restored", block: clone(block), pages: clone(pages), marks: {} });
    }
    return { blocks: readSet.length, pages: readSet.reduce((n, b) => n + b.folhas.length, 0) };
  }

  async saveSettings({ periods, app }) {
    await wait(30);
    const d = this.data;
    if (periods) for (const k of Object.keys(DEFAULT_PERIODS)) if (k in periods && normTime(periods[k])) d.periods[k] = normTime(periods[k]);
    if (app) {
      d.app = { ...d.app, ...app };
      if (!d.app.ai_entity) delete d.app.ai_entity;
      if (app.fotos_ia === "antes") this.readPhotos(); // 1.139.0
      for (const k of Object.keys(d.app)) if (d.app[k] == null) delete d.app[k];
    }
    const res = { periods: clone(d.periods), app: clone(d.app) };
    this.emit({ kind: "settings", ...res });
    if (app && ("rooms_on" in app || "equips_on" in app || "bens_on" in app)) this.emit({ kind: "rooms", rooms: this.roomsState() });
    return res;
  }

  // Uso da IA, invented: a few calls in the last days
  /** Memória da IA: na prévia, uma lista inventada que vive só nesta página. */
  async memoriaIa(action, p = {}) {
    const m = (this._memIa = this._memIa || [{ id: "m1", texto: "O café é sempre o da marca azul", em: "2026-11-02T09:30:00-0300", app: "MemorIA", quem: "Ana" }]);
    if (action === "add") {
      const text = String(p.texto || "").replace(/\s+/g, " ").trim().slice(0, 4000);
      if (text.length < 3) throw new Error("Escreva o que é para lembrar.");
      m.push({ id: `m${m.length + 1}${Date.now()}`, texto: text, em: "2026-11-04T10:00:00-0300", app: "MemorIA", quem: "Ana" });
    } else if (action === "del") this._memIa = m.filter((x) => x.id !== p.frase);
    return { lista: this._memIa.map((x) => ({ ...x })), max: 1000 };
  }

  /** Quem abre este app: na prévia, a Ana administra. */
  async acesso(body) {
    this._quemAbre = { todos: true, quem: [], ...this._quemAbre, ...body };
    const { todos: allItems, quem: who } = this._quemAbre;
    return { administra: true, todos: allItems, logins: [["u-ana", "Ana", true], ["u-beto", "Beto", false], ["u-tablet", "Tablet da sala", false]].map(([id, name, admin]) => ({ id, nome: name, admin, pode: admin || who.includes(id) })) };
  }

  // O histórico dos Gráficos, inventado: Ana no Diário e Beto no Treino nos últimos 40 dias
  async historico() {
    await wait(30);
    const now = new Date();
    const day = (k) => {
      const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() - k);
      return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    };
    const editions = [];
    for (let k = 40; k >= 0; k--) {
      if (k % 3 !== 1) editions.push([day(k), "diario00001", "Ana", 1 + (k % 2)]);
      if (k % 4 === 0) editions.push([day(k), "treino00001", "Beto", 1]);
    }
    return { desde: day(40), edicoes: editions, marcas: [[day(1), "trabalho001"]], checks: {} };
  }

  async aiUsage() {
    await wait(60);
    const ymd = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    const now = new Date();
    const counts = [2, 0, 4, 1, 0, 3, 2];
    const days = counts.map((n, i) => ({ dia: ymd(new Date(now.getFullYear(), now.getMonth(), now.getDate() - 6 + i)), chamadas: n, erros: i === 2 ? 1 : 0, cota: 0 }));
    const total = (n) => ({ chamadas: n, erros: 1, cota: 0, tokens: n * 900, imagens: 3, segundos: n * 4, tipos: { mensagem: 5, fotos: 3, conversa: n - 8 }, ias: { "ai_task.google_ai_task": n } });
    const ago = (m) => new Date(now.getTime() - m * 60000).toISOString();
    return {
      hoje: { ...total(2), erros: 0, tipos: { conversa: 2 } },
      semana: total(12),
      mes: total(19),
      dias: days,
      ultimas: [
        { quando: ago(25), tipo: "conversa", ia: "ai_task.google_ai_task", resultado: "ok", segundos: 3.1, tokens: 820, imagens: 0 },
        { quando: ago(70), tipo: "conversa", ia: "ai_task.google_ai_task", resultado: "ok", segundos: 2.4, tokens: 640, imagens: 0 },
        { quando: ago(60 * 26), tipo: "fotos", ia: "ai_task.google_ai_task", resultado: "ok", segundos: 6.8, tokens: 1300, imagens: 2 },
      ],
      desde: days[0].dia,
      sensor: "sensor.memoria_ia_hoje",
      sensor_on: this.data.app.sensor_ia === true,
    };
  }

  // Falar: the speech-to-text of Home Assistant, simulated (the microphone is the browser's)
  async voiceStatus() {
    await wait(120);
    const options = [
      { id: "stt.home_assistant_cloud", name: "Home Assistant Cloud" },
      { id: "stt.faster_whisper", name: "faster-whisper" },
    ];
    const sel = this.data.app.voice_engine || "";
    const chosen = options.find((o) => o.id === sel);
    return { ready: true, engine: (chosen || options[0]).id, name: (chosen || options[0]).name, chosen: !!chosen, selected: sel, missing: false, options, auto: { engine: options[0].id, name: options[0].name } };
  }

  async voiceText(pcm) {
    await wait(700);
    if (!pcm || pcm.length < 16000 * 0.4) throw Object.assign(new Error("Não ouvi nada. Toque no microfone e fale."), { code: "invalid_format" });
    return { text: "Lembrar de comprar pão, regar as plantas e ligar para a Ana às seis", engine: "stt.home_assistant_cloud", name: "Home Assistant Cloud" };
  }

  // Conversa, simulated: "crie uma folha no BLOCO com TEXTO" and "acrescente TEXTO na folha N do BLOCO" propose actions
  async chat(messages, context, files = []) {
    await wait(700);
    if (files.length) return { reply: `Na prévia eu só simulo: no MemorIA, a IA do Home Assistant olha ${files.length > 1 ? `os ${files.length} arquivos` : "o arquivo"} e responde.`, actions: [], provider: "Google AI Task" };
    const last = (messages[messages.length - 1] || {}).text || "";
    const block = (name) => (context.blocos || []).find((b) => b.nome.toLowerCase() === String(name).trim().toLowerCase());
    let m;
    if ((m = /crie uma folha no (.+?) com (.+)$/i.exec(last)) && block(m[1])) {
      const b = block(m[1]);
      return { reply: `Posso criar uma folha em ${b.nome}.`, actions: [{ tipo: "criar", bloco: b.id, nome: b.nome, texto: m[2].replace(/;\s*/g, "\n") }], provider: "Google AI Task" };
    }
    if ((m = /acrescente (.+?) na folha (\d+) do (.+?)$/i.exec(last)) && block(m[3])) {
      const b = block(m[3]);
      const f = b.folhas.find((x) => x.n === Number(m[2]));
      if (f) return { reply: `Posso acrescentar na folha ${f.n} de ${b.nome}.`, actions: [{ tipo: "acrescentar", bloco: b.id, nome: b.nome, folha: f.n, titulo: f.titulo, texto: m[1] }], provider: "Google AI Task" };
    }
    const open = (context.blocos || []).find((b) => b.aberto);
    return { reply: open ? `Na prévia eu só simulo. Você está em ${open.nome}, com ${open.total} ${open.total === 1 ? "folha" : "folhas"}.` : "Na prévia eu só simulo a conversa. No MemorIA, quem responde é a IA do Home Assistant.", actions: [], provider: "Google AI Task" };
  }

  // Dados: in the preview nothing leaves the page.
  exportUrl() {
    return null;
  }

  async importFile(file) {
    await wait(200);
    if (!/\.json$/i.test(file.name)) throw new Error("Na prévia só dá para importar um .json.");
    const raw = JSON.parse(await file.text());
    if (!Array.isArray(raw.blocks) || !Array.isArray(raw.pages)) throw new Error("Esse arquivo não parece um backup do MemorIA.");
    this.data = { ...this.data, categories: Array.isArray(raw.categories) ? raw.categories : [], blocks: raw.blocks, pages: raw.pages };
    this.emit({ kind: "reset", data: this.data });
    return { blocks: raw.blocks.length, pages: raw.pages.length };
  }

  async versions() {
    await wait(150);
    const t = Date.now();
    return [
      { name: "memoria-1-auto.json", when: t - 25 * 60000, reason: "auto", blocks: 4, pages: 7 },
      { name: "memoria-2-auto.json", when: t - 26 * 3600000, reason: "auto", blocks: 4, pages: 6 },
      { name: "memoria-3-antes-de-importar.json", when: t - 3 * 86400000, reason: "antes-de-importar", blocks: 2, pages: 1 },
    ];
  }

  async restoreVersion() {
    await wait(150);
    throw new Error("Na prévia as versões são só de exemplo.");
  }

  async backups() {
    await wait(150);
    return { available: true, folder: "share/memoria", backups: [{ name: "memoria-2026-10-12-2210.zip", size: 18400, date: Date.now() - 7 * 86400000 }] };
  }

  async createBackup() {
    await wait(300);
    return { name: "memoria-exemplo.zip", folder: "share/memoria" };
  }

  async restoreBackup() {
    await wait(150);
    throw new Error("Na prévia os backups são só de exemplo.");
  }

  async eraseAll() {
    await wait(150);
    this.data = { ...this.data, blocks: [], pages: [] };
    this.emit({ kind: "reset", data: this.data });
    return { blocks: 0, pages: 0 };
  }

  /** 1.132.0: a foto de uma folha fica só nesta aba (com o id do servidor, a letra do fim diz a forma). */
  async mandaFoto(blob) {
    await wait(120);
    const bmp = await createImageBitmap(blob);
    const shape = bmp.width > bmp.height * 1.12 ? "h" : bmp.height > bmp.width * 1.12 ? "v" : "q";
    const id = `${Math.random().toString(16).slice(2).padEnd(7, "0").slice(0, 7)}${shape}`;
    (this.fotos ||= {})[id] = URL.createObjectURL(blob);
    return { id };
  }

  /** 1.139.0: o que há numa foto da folha; e a leitura das de antes, uma inventada para cada. */
  async descreveFoto(id, photo, text) {
    await wait(60);
    const p = this.data.pages.find((x) => x.id === id);
    if (!p) throw Object.assign(new Error("Esta folha foi apagada em outro aparelho"), { code: "gone" });
    p.fotos = { ...p.fotos, [photo]: cleanSpoken(text) };
    this.emit({ kind: "page", page: p });
    return clone(p);
  }
  async readPhotos() {
    for (const p of this.data.pages) {
      for (const f of photosOf(p.text).filter((x) => !(x in (p.fotos || {})))) {
        await wait(150);
        await this.descreveFoto(p.id, f, "Quadro de luz com os nomes dos disjuntores. Escrito: Chuveiro, Cozinha, Sala");
      }
    }
  }

  fotoUrl(id) {
    return (this.fotos && this.fotos[id]) || `foto/${id}`;
  }

  // 1.138.0, a Receita da internet (inventada): um link com «sem-foto», «sem-passos», «ia» ou «erro» devolve cada caso
  async receita(url) {
    await wait(700);
    if (/erro/.test(url)) throw Object.assign(new Error("Este site não deixa o MemorIA ler a página. Copie o texto da receita e use Colar mensagem."), { code: "barrou" });
    const steps = /sem-passos/.test(url) ? [] : ["", "**Modo de preparo**", "1. Bata a cenoura, os ovos e o óleo no liquidificador.", "2. Misture o açúcar, a farinha e o fermento.", "3. Asse em forno médio por 40 minutos."];
    return {
      titulo: "Bolo de cenoura", site: "receitas.exemplo", passos: steps.length ? 3 : 0,
      texto: ["Bolo de cenoura", "Rende 8 porções · 1 h", "", "**Ingredientes**", "- 3 cenouras médias", "- 4 ovos", "- 1 xícara de óleo", "- 2 xícaras de açúcar", "- 2 xícaras de farinha", ...steps, "", `[Receita do site receitas.exemplo](${url})`].join("\n"),
      foto: /sem-foto/.test(url) ? null : { mime: "image/png", data: "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==" },
      ...(/ia/.test(url) ? { provider: "Google AI Task" } : {}),
    };
  }

  async extract({ text, images }) {
    await wait(1100);
    if (images && images.length) {
      return {
        provider: "Google AI Task",
        text: "Receita do bolo de cenoura da vó\n\n3 cenouras médias\n4 ovos\n1 xícara de óleo\n2 xícaras de açúcar\n2 xícaras de farinha\n1 colher de fermento\n\nBater tudo no liquidificador, menos a farinha e o fermento. Forno 180° por 40 min.",
      };
    }
    // el.api.para = true: a IA para no meio da próxima mensagem, e o Ler o resto manda o fim
    if (this.para) {
      this.para = false;
      const all = String(text || "").split("\n"), half = Math.ceil(all.length / 2);
      return { provider: "Google AI Task", text: all.slice(0, half).join("\n"), resto: all.slice(half).join("\n") };
    }
    const lines = String(text || "")
      .split(/\n+/)
      .map((l) => l.replace(/^\[[^\]]*\]\s*[^:]+:\s*/, "").trim())
      .filter(Boolean);
    return { provider: "Google AI Task", text: lines.length > 1 ? `${lines[0]}\n\n${lines.slice(1).join("\n")}` : lines.join("\n") };
  }
}
