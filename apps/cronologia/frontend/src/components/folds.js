// Os cartões e os campos que abrem e fecham, os ícones dos rótulos e o que cada aparelho lembra deles. Mixed into <cronologia-app>.
import { ICONS } from "../helpers/icons.js";
import { paintFieldVals } from "../shared/field-value.js";
import { HEAD } from "../core/keys.js";
import { foldKeyOf, fieldKeyOf } from "../core/labels.js";

/** The icon of the title of an option or of a field, by its words (when its template brings none). */
const LABEL_IC = [
  // O carro pelos quilômetros
  [/^Carro|^Novo carro$/, "car"], [/^Quilômetros|^Quantos quilômetros|^Quanto anda|^Leituras$|^[\d.]+\skm$/, "gauge"], [/^Dia da leitura$/, "calendar-days"], [/^Ligado ao Home Assistant$/, "house"],
  // As horas da casa: o Adiar, o Quanto antes, as Partes do dia e a tomada que mede
  [/^Adiar por$/, "hourglass"], [/^Não avisar/, "moon"], [/^Ler os avisos a cada$/, "refresh-cw"], [/^Quanto antes$/, "calendar-clock"], [/^Manhã$/, "sunrise"], [/^Tarde$/, "sun"], [/^Noite$/, "moon"], [/^Ligado a partir de$/, "zap"],
  // Os jogos do time
  [/^Mostrar os jogos na agenda$/, "calendar-check"], [/^Campeonato$/, "trophy"], [/^Time$/, "soccer-ball"],
  // Os Remédios da viagem
  [/^Remédios da viagem/, "luggage"], [/^Reserva/, "package"], [/^De vez em quando:/, "pill"],
  // O Achar um horário livre e o Mandar
  [/^Achar um horário livre$/, "calendar-search"], [/^Contar os dias$/, "hourglass"], [/^Figura$/, "sparkles"], [/^Mandar para quem/, "send"], [/^Com as observações/, "file-text"], [/^Duração$/, "hourglass"], [/^Parte do dia$/, "sunrise"],
  [/^Alergias/, "wheat"], [/^Modelo$/, "layout-grid"], [/^Prepara/, "list-checks"],
  [/^Documentos? que vence|^Documento$/, "id-card"], [/^Vence em$/, "calendar-x"], [/^Não vence$/, "x"], [/^Peso, pressão|^Pressão|^Máxima|^Mínima/, "activity"], [/^Peso$/, "weight"], [/^Temperatura/, "thermometer"], [/^Medida$/, "layout-grid"], [/^\d+ medidas?$/, "list"], [/^Dia$/, "calendar-days"], [/^Trazer do Saúde/, "smartphone"], [/^Vacinas|^Tomadas/, "syringe"], [/^Nascimento/, "cake"], [/^Ler a caderneta/, "scan-text"], [/^Confira na|^Lidas na/, "list-checks"], [/^Próximas/, "calendar-clock"], [/^WhatsApp|^Preparar a mensagem/, "message-circle"], [/^Pôr o pagamento/, "receipt"], [/hora de sair/, "car"], [/^Mostrar o tempo/, "cloud-sun"], [/se vai chover$/, "cloud-rain"], [/^Avisos de tempestade/, "cloud-lightning"], [/^Alertas da Defesa Civil$/, "shield-alert"], [/^Região$/, "map-pin"],
  [/^Trazer do celular/, "smartphone"], [/^Tipo/, "layers"], [/^Tocar no silencioso/, "bell-ring"], [/^Etiqueta de encostar/, "nfc"], [/^Aparelho/, "plug"], [/^O que fazer/, "list-checks"], [/^Receitas/, "paperclip"], [/^Tenho em casa|^Quantos você comprou/, "package"], [/^Quantos vão em cada dose/, "pill"], [/^Cor do dia/, "calendar"], [/^Cor/, "palette"], [/^Usar IA|^IA usada|Trazer de mensagem/, "sparkles"], [/CorrerIA/, "zap"], [/sensores/i, "activity"],
  [/Trechos no Agora/, "notebook-pen"], [/^A noite no Agora/, "moon"], [/^O que sai na agenda/, "tv"], [/^Fala/, "mic"], [/^Usar a integração/, "blocks"], [/^Mostrar n[oa] (calendário|agenda)/, "calendar-check"],
  [/^Mostrar na tela inicial/, "smartphone"], [/Tarefas|^Lista|^Tarefa/, "list-checks"], [/^Local|^Onde$/, "map-pin"], [/^De férias/, "plane"],
  [/^Mesada/, "wallet"], [/recompensas|^Marcar|pontos|^Pontos|placar|ganha|^Quantos pontos/i, "trophy"], [/^Se .* vencer/, "crown"], [/^Resultado|^Lembrete|^Avisar|^Aviso|^Já avisa/, "bell"],
  [/^Pessoas|^Quem|^De quem|participa/, "users"], [/^Para conversar/, "message-circle"], [/^Para ler fotos/, "scan-text"], [/^Para pesquisar/, "search"], [/^Chave/, "key"], [/^O que adicionar/, "layout-grid"], [/^Código do voo/, "plane"], [/^Data do voo/, "calendar-days"], [/^Voltar para a folha/, "hourglass"], [/^Calendário|^Adicionar em|^Onde guardar/, "calendar-days"], [/^Observações|^O que foi feito/, "notebook-pen"],
  [/^Título|^Nome|^O que f/, "pencil"], [/^Quando|^Começa|^Primeir|^Próxima vez|^Data$|^Vence|^Vencimento|^Feito pela/, "calendar-clock"], [/^Horário/, "clock"], [/^De$|^Até|^Período/, "calendar-range"], [/^Repet|^A cada/, "repeat"],
  [/^Dose/, "pill"], [/^Informações médicas/, "stethoscope"], [/^Perfil/, "user-round"], [/^Valor/, "wallet"], [/^Categoria/, "layers"], [/^Caminho/, "smartphone"], [/^Mensagem/, "message-square-text"],
  [/^Cômodo/, "door-open"], [/^Conta$/, "receipt"], [/^Anexos/, "paperclip"], [/^Detalhes/, "info"], [/feriados/i, "party-popper"], [/^Ninguém em casa/, "plane"], [/Notebook/, "notebook-pen"], [/tela cheia/i, "maximize"], [/^Manutenções/, "wrench"], [/^Rotina/, "spray-can"], [/lista|tarefas/i, "list-checks"], [/^Equipamento|^Bem/, "package"], [/^Calendários/, "layers"], [/^Opções(\s*·|$)/, "toggle-right"],
];
const labelIc = (t) => (LABEL_IC.find(([re]) => re.test(t)) || [0, "circle-check"])[1];
const svgNode = (name, cls) => {
  const t = document.createElement("template");
  t.innerHTML = `<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ICONS.calendar}</svg>`;
  return t.content.firstChild;
};
const FOLD_KEY = "cronologia-fechadas";
const FIELD_KEY = "cronologia-campos";
// O campo que mudou de nome (a chave dele, pela fieldKeyOf) continua fechado em quem o fechou
const FIELD_WAS = { Repetir: "Repete", "Frequência": "Repete", Nota: "Observaçõe", "Observação": "Observaçõe", Quando: "Começa", Data: "Começa" };
const keptSet = (key) => {
  try {
    return new Set(JSON.parse(localStorage.getItem(key) || "[]"));
  } catch {
    return new Set();
  }
};
const keep = (key, set) => {
  try {
    localStorage.setItem(key, JSON.stringify([...set]));
  } catch {
    /* private window: only for now */
  }
};

export const FoldsMixin = (Base) => class extends Base {

  /** The icon before the title of each option and each field that has none of its own (by its words). */
  _labelIcons() {
    const root = this.renderRoot;
    if (!root || !root.querySelectorAll) return;
    for (const l of root.querySelectorAll(".flabel, .row .grow > .label")) {
      if (l.querySelector(":scope > svg") || l.closest(".row:has(> .tile, > .avatar), .now-cards")) continue;
      const t = l.textContent.trim();
      if (t) l.prepend(svgNode(labelIc(t), "lbl-ic"));
    }
  }

  /**
   * Each card with a heading folds; each field of choices of a window too, and Local and Observações (closed: the title
   * and, after it, what is chosen or written, the .fl-val).
   */
  _applyFolds() {
    const root = this.renderRoot;
    if (!root || !root.querySelectorAll) return;
    this._fechadas = this._fechadas || keptSet(FOLD_KEY);
    this._camposFechados = this._camposFechados || new Set([...keptSet(FIELD_KEY)].map((k) => FIELD_WAS[k] || k));
    for (const card of root.querySelectorAll(".panel")) {
      // Os cartões do Relatório ficam sempre abertos, sem a seta
      if (card.closest(".report-screen")) continue;
      const head = card.firstElementChild;
      if (!head || !head.matches(HEAD) || head.matches(".chores-head.sub")) continue;
      head.classList.add("fold-head");
      const key = foldKeyOf(card);
      if (!key) continue;
      const off = this._fechadas.has(key);
      card.classList.add("fold");
      card.classList.toggle("folded", off);
      head.setAttribute("role", "button");
      head.setAttribute("tabindex", "-1"); // Os títulos que fecham ficam fora do Tab
      head.setAttribute("aria-expanded", off ? "false" : "true");
    }
    // Every field of a window with a title folds (Título, Quando, Horário, the dates, Dose, Valor too), not only the ones of choices; a field inside
    // another (the Até of Quando) goes with it
    for (const field of root.querySelectorAll(".sheet .field")) {
      const row = field.querySelector(":scope > .flabel-row");
      const lab = row || field.querySelector(":scope > .flabel");
      if (!lab || (row && !row.querySelector(":scope > .flabel")) || (field.parentElement && field.parentElement.closest(".field"))) continue;
      // O nome do que se cria (Título, Tarefa, Conta, O que fazer) e campos marcados com data-sem-dobrar (ex. Código do voo)
      if (field.querySelector(":scope > .ev-title-input") || field.hasAttribute("data-sem-dobrar")) continue;
      const key = fieldKeyOf(field);
      if (!key) continue;
      const off = this._camposFechados.has(key);
      field.classList.add("foldable");
      field.classList.toggle("shut", off);
      lab.setAttribute("role", "button");
      lab.setAttribute("tabindex", "-1");
      lab.setAttribute("aria-expanded", off ? "false" : "true");
    }
    this._fieldVals();
  }

  /** The closed fields show what is chosen after the title (data-val on the .flabel, drawn by the CSS; field-value.js). */
  _fieldVals() {
    paintFieldVals(this.renderRoot);
  }

  _toggleFold(el, field) {
    const key = field ? fieldKeyOf(el.parentElement) : foldKeyOf(el.parentElement);
    if (!key) return;
    const set = field ? this._camposFechados : this._fechadas;
    if (set.has(key)) set.delete(key);
    else set.add(key);
    keep(field ? FIELD_KEY : FOLD_KEY, set);
    // O título tocado fica no mesmo lugar da tela depois do mosaico (o semPular do CorrerIA 1.152.2). No Abrir tudo e no Fechar tudo, que tocam em
    // todos de uma vez, vale o primeiro: o botão fica no lugar. O título fica preso por 1 s: a rolagem mostra o botão de voltar ao topo, e o desenho
    // seguinte refaz o mosaico
    if (!this._seguraLote) {
      this._segura = { el, y0: el.getBoundingClientRect().top, ate: performance.now() + 1000 };
      this._seguraLote = true;
      queueMicrotask(() => (this._seguraLote = false));
      // No fim do 1 s, solta o título e tira a folga que sobrou (o _trimSlack espera o título ser solto)
      clearTimeout(this._soltaT);
      this._soltaT = setTimeout(() => this._noSkip(), 1050);
    }
    this._applyFolds();
    this._mosaicAfter(); // Um cartão fechado ou aberto muda o mosaico
  }
};
