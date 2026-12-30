// Reads items out of a pasted message or photos (handwritten/printed lists, screenshots). Like the other apps (InventarIA, GerencIA, EconomIA), it
// only uses the AI configured in Home Assistant (ai_task.generate_data) and keeps no API key: the person picks which AI in Mais > Configurações >
// Integrações > Leitura por IA. Or the Claude or the Gemini of the CorrerIA (the keys stay there; shared/correria.js), in the same selects.
import { readTimes, durationInstructions, DURATION_STRUCTURE } from "../services/per-task.js";
import { CHAT_STRUCTURE, cleanChat, chatInstructions, parseChatActions } from "./chat.js";
import { MIMES } from "../shared/ai-attachments.js";
import { AiBase, coded, withMemories, MATERIAL_ONLY, materialOnly } from "../shared/ai-base.js";
import { foldTrim } from "../shared/text.js";
import { replyOf } from "../shared/chat-text.js";

export { withMemories, MATERIAL_ONLY, materialOnly };

// O task_name que vai ao Home Assistant e ao CorrerIA é «ResolvIA: » e o nome do tipo no Uso da IA, o mesmo do frontend/src/helpers/usage-names.js (o
// teste confere). O CorrerIA agrupa o custo por ele e corta depois de 40 letras.
export const TASKS = {
  mensagem: "Ler mensagem colada",
  fotos: "Ler fotos e PDF",
  anexo: "Ler anexo da tarefa",
  arquivo: "Ler arquivo pelo CorrerIA",
  sugestao: "Sugestões de tarefas para começar",
  tempo: "Quanto tempo leva cada tarefa",
  voz: "Passar a fala para texto",
  conversa: "Conversa por chat",
};
export const task = (kind) => `ResolvIA: ${TASKS[kind] || TASKS.mensagem}`;

/** A IA fica do outro lado do Home Assistant: sem ele, a mesma frase das telas, com o que fazer. */
const NO_HA = "Sem conexão com o Home Assistant. Tente de novo.";
// Quanto texto vai em cada pedido à IA: uma lista comprida é lida em partes, até o fim, porque numa resposta só a IA para no meio
const PART_LINES = 120;
const PART_CHARS = 12000;
const SUGGEST_BATCH = 300; // tarefas por pedido, no Sugerir com IA

const STRUCTURE = {
  items: {
    description: "Cada item ou tarefa encontrado, um por elemento, em português do Brasil.",
    required: true,
    selector: { text: { multiple: true } },
  },
};

// Ler com a IA um anexo guardado na tarefa. A IA sugere o nome da tarefa e o vencimento (de um boleto, de uma guia, de uma conta); a pessoa confirma
// cada um na tela. Nunca um número de série, IMEI, telefone, CPF, cartão, conta de banco ou a linha digitável inteira: o pedido diz, e o servidor
// tira de novo (attachmentSuggestions) o que vier assim.
const ATTACHMENT_STRUCTURE = {
  titulo: { description: "Um nome curto para a tarefa, em português do Brasil (ex.: Pagar a conta de luz de dezembro). Vazio se não der para saber.", required: false, selector: { text: {} } },
  vencimento: { description: "A data de vencimento ou o prazo que está no arquivo, no formato AAAA-MM-DD. Vazio se não houver.", required: false, selector: { text: {} } },
};
const ATTACHMENT_INSTRUCTIONS = [
  "Você recebe um anexo de uma tarefa da casa: uma conta, um boleto, uma guia de imposto, um orçamento, um manual, uma nota fiscal ou uma foto.",
  "Sugira, só com o que está no arquivo:",
  '- titulo: o nome curto da tarefa, começando com letra maiúscula e com um verbo quando for uma conta (ex.: "Pagar a conta de luz de dezembro", "Pagar o IPTU (parcela 3)", "Orçamento da pintura da sala");',
  "- vencimento: a data de vencimento ou o prazo, no formato AAAA-MM-DD; vazio quando não houver.",
  "Privacidade: nunca extraia nem devolva número de série, IMEI, telefone, CPF, CNPJ, número de cartão, de conta ou de agência bancária, nem a linha digitável ou o código de barras do boleto; uma referência curta (o mês, a parcela, o nome da empresa) basta.",
  "Não invente: o que não estiver no arquivo fica vazio.",
].join("\n");

// a run of 8 digits or more (with dots, dashes, spaces or parentheses between them), or a code with 6 digits or more
// among letters (a série "AB12345678"), and the label before it, if any
const LABEL = "(?:\\b(?:imei|cpf|cnpj|s[ée]rie|serial|sn|s\\/n|tel(?:efone)?|celular|cart[ãa]o|conta|ag[êe]ncia|linha\\s+digit[áa]vel|c[óo]digo\\s+de\\s+barras|n[º°o]\\.?)\\s*[:#º°.-]*\\s*)?";
const LONG_NUMBER = new RegExp(`${LABEL}\\(?\\d[\\d\\s.()-]{6,}\\d`, "giu");
const CODE = new RegExp(`${LABEL}\\b[A-Za-z0-9-]*\\d[A-Za-z0-9-]*\\b`, "giu");
const digits = (m) => m.replace(/\D/g, "").length;
/** The text without long numbers (série, IMEI, CPF, cartão, conta, telefone, linha digitável). */
export function stripNumbers(s) {
  return String(s || "")
    .replace(CODE, (m) => {
      const tok = m.trim().split(/\s+/).pop();
      return /[A-Za-z]/.test(tok) && digits(tok) >= 6 ? " " : m;
    })
    .replace(LONG_NUMBER, (m) => (digits(m) >= 8 ? " " : m))
    .replace(/\s+([,.;:)])/g, "$1")
    .replace(/\(\s*\)/g, "")
    .replace(/\s{2,}/g, " ")
    .replace(/[\s,;:(–-]+$/, "")
    .trim();
}

/** What the AI said of an attachment -> {titulo?, prazo?} (prazo "YYYY-MM-DD"); every other key is left behind. */
export function attachmentSuggestions(raw) {
  const out = {};
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return out;
  const title = stripNumbers(typeof raw.titulo === "string" ? raw.titulo : "").slice(0, 120);
  if (title.length >= 2) out.titulo = title.charAt(0).toUpperCase() + title.slice(1);
  const v = typeof raw.vencimento === "string" ? raw.vencimento.trim() : "";
  let m;
  let [y, mo, d] = [0, 0, 0];
  if ((m = /^(\d{4})-(\d{2})-(\d{2})/.exec(v))) [y, mo, d] = [+m[1], +m[2], +m[3]];
  else if ((m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(v))) [d, mo, y] = [+m[1], +m[2], +m[3]];
  if (y) {
    const dt = new Date(Date.UTC(y, mo - 1, d));
    if (y >= 2000 && y <= 2100 && dt.getUTCMonth() === mo - 1 && dt.getUTCDate() === d) out.prazo = `${y}-${String(mo).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
  }
  return out;
}

/** With several lists to choose from: a second field, the list of each item (in the same order). */
function structureFor(lists, listName, rooms = [], equips = []) {
  const out = { ...STRUCTURE };
  if (lists && lists.length > 1) {
    out.listas = {
      description: `Para cada item, na mesma ordem dos itens, o nome da lista em que ele deve entrar, escrito exatamente como um destes: ${lists.map((l) => l.name).join("; ")}.${listName ? ` Na dúvida, "${listName}".` : ""}`,
      required: false,
      selector: { text: { multiple: true } },
    };
  }
  // Cômodos do InventarIA: where in the house each task is done ("" when none fits)
  if (rooms && rooms.length) {
    out.comodos = {
      description: `Para cada item, na mesma ordem dos itens, o cômodo da casa onde ele é feito, escrito exatamente como um destes: ${rooms.map((r) => r.name).join("; ")}. Use "" quando o item não é de um cômodo (compras, ligações, pagamentos).`,
      required: false,
      selector: { text: { multiple: true } },
    };
  }
  // Equipamentos do InventarIA: the thing a task is about ("" when none)
  if (equips && equips.length) {
    out.equipamentos = {
      description: `Para cada item, na mesma ordem dos itens, o equipamento ou móvel da casa de que ele trata, escrito exatamente como um destes: ${equips.map((e) => e.name).join("; ")}. Use "" quando o item não trata de nenhum deles.`,
      required: false,
      selector: { text: { multiple: true } },
    };
  }
  return out;
}

/** An equipment the AI wrote: the same label, or the same name without the room (no loose match: "Ar" is not "Armário"). */
export function matchExact(name, list) {
  const n = foldTrim(name);
  if (!n || !list || !list.length) return null;
  const hit = list.find((x) => foldTrim(x.name) === n) || list.find((x) => foldTrim(x.name).replace(/\s*\([^)]*\)$/, "") === n);
  return hit ? hit.id : null;
}

/** The list a name the AI wrote stands for: the same name, or one that contains the other. */
export function matchList(name, lists) {
  const n = foldTrim(name);
  if (!n || !lists || !lists.length) return null;
  const exact = lists.find((l) => foldTrim(l.name) === n);
  if (exact) return exact.id;
  const near = lists.find((l) => foldTrim(l.name).includes(n) || n.includes(foldTrim(l.name)));
  return near ? near.id : null;
}

/** O texto em partes, sem cortar uma linha; a linha comprida demais (tudo separado por vírgulas) se parte numa vírgula ou num espaço. */
export function textParts(text) {
  const rows = [];
  for (let row of text.split("\n")) {
    while (row.length > PART_CHARS) {
      const cut = row.lastIndexOf(",", PART_CHARS - 1) + 1 || row.lastIndexOf(" ", PART_CHARS - 1) + 1 || PART_CHARS;
      rows.push(row.slice(0, cut));
      row = row.slice(cut);
    }
    rows.push(row);
  }
  const parts = [[]];
  let size = 0;
  for (const row of rows) {
    if (parts.at(-1).length >= PART_LINES || (size && size + row.length > PART_CHARS)) {
      parts.push([]);
      size = 0;
    }
    parts.at(-1).push(row);
    size += row.length + 1;
  }
  return parts.map((p) => p.join("\n").trim()).filter(Boolean);
}

function instructions({ text, images, listName, lists, rooms = [], equips = [] }) {
  const source = images ? (images > 1 ? "fotos" : "uma foto") : "uma mensagem";
  return [
    `Você recebe ${source} com uma lista de compras ou de tarefas (pode ser manuscrita, impressa, print de conversa ou mensagem de WhatsApp).`,
    "Extraia cada item ou tarefa separadamente, na ordem em que aparecem.",
    "Regras:",
    "- Um item por elemento, curto e claro, em português do Brasil, começando com letra maiúscula.",
    '- Mantenha quantidades, marcas e detalhes úteis no próprio item (ex.: "Leite integral (2 caixas)").',
    "- Ignore saudações, assinaturas, horários e nomes de quem mandou a mensagem, comentários soltos, preços e totais.",
    "- Ignore itens riscados ou marcados como já feitos.",
    "- Não invente itens. Se não houver nenhum item, devolva a lista vazia.",
    lists && lists.length > 1
      ? `Listas que existem: ${lists.map((l) => `"${l.name}"`).join(", ")}. Para cada item, escolha a lista que combina com ele (compras numa lista de compras, uma tarefa de alguém na lista dessa pessoa, e assim por diante) e devolva em "listas", na mesma ordem dos itens.${listName ? ` Quando nenhuma combinar, use "${listName}".` : ""}`
      : listName
        ? `A lista de destino se chama "${listName}".`
        : "",
    rooms && rooms.length
      ? `Cômodos da casa: ${rooms.map((r) => `"${r.name}"`).join(", ")}. Para cada item, diga em "comodos" o cômodo onde ele é feito (consertar a pia → a cozinha ou o banheiro em que ela está), na mesma ordem dos itens; "" quando não é de um cômodo.`
      : "",
    equips && equips.length
      ? `Equipamentos e móveis da casa: ${equips.map((e) => `"${e.name}"`).join(", ")}. Para cada item que trata de um deles (trocar o filtro do ar-condicionado → o ar-condicionado), diga em "equipamentos" qual, na mesma ordem dos itens; "" quando não trata de nenhum.`
      : "",
    text ? `\nMensagem:\n"""\n${text}\n"""` : "",
  ]
    .filter(Boolean)
    .join("\n");
}

/** The items and, for each one, the id of the list the AI picked (null when none matched). */
export function cleanItemsWithLists(raw, lists, rooms = [], equips = []) {
  let items = raw;
  let names = [];
  let roomNames = [];
  let equipNames = [];
  if (items && !Array.isArray(items) && typeof items === "object") {
    names = Array.isArray(items.listas) ? items.listas : [];
    roomNames = Array.isArray(items.comodos) ? items.comodos : [];
    equipNames = Array.isArray(items.equipamentos) ? items.equipamentos : [];
    items = items.items;
  }
  if (typeof items === "string") items = items.split(/\r?\n/);
  if (!Array.isArray(items)) return { items: [], lists: [], rooms: [], equips: [] };
  const seen = new Set();
  const out = [];
  const outLists = [];
  const outRooms = [];
  const outEquips = [];
  items.forEach((v, i) => {
    const one = cleanItems([v]);
    if (!one.length) return;
    const key = one[0].toLowerCase();
    if (seen.has(key)) return;
    seen.add(key);
    out.push(one[0]);
    outLists.push(matchList(names[i], lists));
    outRooms.push(matchList(roomNames[i], rooms));
    outEquips.push(matchExact(equipNames[i], equips));
  });
  return { items: out, lists: outLists, rooms: outRooms, equips: outEquips };
}

export function cleanItems(raw) {
  let list = raw;
  if (typeof list === "string") list = list.split(/\r?\n/);
  if (list && !Array.isArray(list) && Array.isArray(list.items)) list = list.items;
  if (!Array.isArray(list)) return [];
  const seen = new Set();
  const out = [];
  for (let v of list) {
    if (v && typeof v === "object") v = v.summary || v.item || v.name || v.text || "";
    if (typeof v !== "string") continue;
    // a list number ("1.", "2)") goes, a quantity ("1.5 kg") stays
    let s = v.trim().replace(/^([-*•·▪◦‣–—]|\d+[.)](?!\d)|\[[ xX✓]?\])\s*/, "").trim();
    if (!s) continue;
    s = s.slice(0, 255);
    s = s.charAt(0).toUpperCase() + s.slice(1);
    const key = s.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(s);
  }
  return out;
}

// Sugestões › Pedir à IA: which pending items to resolve now, and why.
const SUGGEST_STRUCTURE = {
  items: {
    description: 'Até 5 itens escolhidos, um por elemento, no formato "número | motivo curto".',
    required: true,
    selector: { text: { multiple: true } },
  },
};
const WEEKDAY = ["domingo", "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado"];
const MONTH = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
const oneLine = (v, max) => String(v == null ? "" : v).replace(/[\r\n|"]+/g, " ").replace(/\s+/g, " ").trim().slice(0, max);

/** The items the app sends (already only the visible, pending ones): {key, lista, texto, dias, pontos, repete}. */
export function cleanSuggestItems(raw) {
  const out = [];
  for (const i of Array.isArray(raw) ? raw : []) {
    if (!i || typeof i.key !== "string" || !/^todo\.[a-z0-9_]+\|.{1,200}$/.test(i.key)) continue;
    const text = oneLine(i.texto, 140);
    if (!text) continue;
    out.push({
      key: i.key,
      lista: oneLine(i.lista, 60),
      texto: text,
      dias: Number.isFinite(i.dias) && i.dias >= 0 ? Math.min(Math.round(i.dias), 9999) : null,
      pontos: Number.isFinite(i.pontos) && i.pontos > 0 ? Math.min(Math.round(i.pontos), 999) : 0,
      repete: Number.isFinite(i.repete) && i.repete > 0 ? Math.min(Math.round(i.repete), 365) : 0,
      comodo: oneLine(i.comodo, 60),
      equipamento: oneLine(i.equipamento, 120),
      // Serviço externo: someone from outside does it ("Eletricista"; "sim" when not said)
      externo: oneLine(i.externo, 60),
      // Days until the due date (0 today, negative late); null without one
      prazo: Number.isInteger(i.prazo) && Math.abs(i.prazo) <= 9999 ? i.prazo : null,
    });
  }
  return out;
}

/**
 * Um serviço externo sem prazo não é coisa para agora. Do que a IA escolheu, fica no máximo um deles, e por último; o que a família resolve sozinha
 * e o que tem prazo vêm antes.
 */
export function tameExternal(picks, items) {
  const loose = (p) => {
    const i = items[p.n - 1];
    return !!(i && i.externo && i.prazo == null);
  };
  return [...picks.filter((p) => !loose(p)), ...picks.filter(loose).slice(0, 1)];
}

export function suggestInstructions(items, now = new Date()) {
  const when = `${WEEKDAY[now.getDay()]}, ${now.getDate()} de ${MONTH[now.getMonth()]}, ${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
  const rows = items.map((i, n) =>
    [
      n + 1,
      i.lista,
      i.texto,
      i.dias == null ? "idade desconhecida" : i.dias === 0 ? "entrou hoje" : `${i.dias} ${i.dias === 1 ? "dia" : "dias"} na lista`,
      i.pontos ? `${i.pontos} pontos` : "",
      i.repete ? `repete a cada ${i.repete} dias` : "",
      i.comodo ? `cômodo: ${i.comodo}` : "",
      i.equipamento ? `equipamento: ${i.equipamento}` : "",
      i.externo ? `serviço externo: ${i.externo}` : "",
      i.prazo == null ? (i.externo ? "sem prazo" : "") : i.prazo === 0 ? "vence hoje" : i.prazo < 0 ? `atrasado há ${-i.prazo} ${i.prazo === -1 ? "dia" : "dias"}` : `vence em ${i.prazo} ${i.prazo === 1 ? "dia" : "dias"}`,
    ]
      .filter((x) => x !== "")
      .join(" | "),
  );
  return [
    "Você ajuda uma família a decidir o que resolver agora nas listas de tarefas da casa.",
    `Agora é ${when}.`,
    `Abaixo estão os itens pendentes, um por linha: número | lista | item | há quanto tempo está na lista | pontos | repetição | cômodo | equipamento${items.some((i) => i.externo) ? " | serviço externo" : ""} | prazo.`,
    "Escolha até 5 itens que valem a pena resolver agora, por quem está em casa. Dê preferência ao que está atrasado ou vence hoje, ao que está parado há muito tempo, ao que é rápido de fazer, ao que fecha uma lista, ao que vale pontos e ao que combina com o dia e a hora.",
    items.some((i) => i.comodo) ? "Itens do mesmo cômodo podem ser feitos de uma vez: quando fizer sentido, escolha juntos e diga isso no motivo." : "",
    items.some((i) => i.externo)
      ? "Um item de serviço externo é feito por outra pessoa (um profissional, uma loja): o que a família faz é chamar, marcar ou cobrar; diga isso no motivo. " +
        "Com prazo, ele já está combinado e entra pelo prazo. Sem prazo, ainda não foi combinado com ninguém e não se resolve agora: escolha no máximo um desses, " +
        "por último, e só depois do que a própria família consegue fazer; o motivo dele é o primeiro passo (pedir um orçamento ou marcar o dia)."
      : "",
    'Responda um elemento por item escolhido, do mais importante para o menos, no formato "número | motivo". O motivo explica por que começar por ele (até 100 caracteres), todo em português do Brasil (sem palavras em inglês), fala com a família e não repete o texto do item.',
    "Não invente itens nem números.",
    `\nItens:\n"""\n${rows.join("\n")}\n"""`,
  ].filter(Boolean).join("\n");
}

/** "3 | Está parado há 2 semanas" -> {n: 3, motivo}; up to 5, no repeats. */
export function parseSuggestions(raw, count) {
  let list = raw;
  if (list && !Array.isArray(list) && Array.isArray(list.items)) list = list.items;
  if (typeof list === "string") list = list.split(/\r?\n/);
  if (!Array.isArray(list)) return [];
  const out = [];
  const seen = new Set();
  for (const v of list) {
    let n = null;
    let reason = "";
    if (v && typeof v === "object") {
      n = Number(v.numero ?? v.n ?? v.id);
      reason = String(v.motivo || v.reason || "");
    } else if (typeof v === "string") {
      const m = v.match(/^\s*(?:item\s*)?#?(\d{1,3})\s*[|:.)\-–—]\s*(.*)$/i);
      if (m) {
        n = Number(m[1]);
        reason = m[2];
      }
    }
    if (!Number.isInteger(n) || n < 1 || n > count || seen.has(n)) continue;
    seen.add(n);
    reason = oneLine(reason, 120).replace(/^[-–—:]\s*/, "");
    out.push({ n, motivo: reason ? reason.charAt(0).toUpperCase() + reason.slice(1) : "" });
    if (out.length >= 5) break;
  }
  return out;
}

export class AI extends AiBase {
  /** external: Mais › Configurações › Opções › Serviços externos; off, the AI is not told who from outside does a task. */
  constructor({ external = null, ...more }) {
    const conversation = { CHAT_STRUCTURE, chatInstructions, parseChatActions, replyOf: replyOf, cleanChat: (raw) => this._noOutsiders(cleanChat(raw)) };
    super({ ...more, app: { nome: "ResolvIA", chave: "resolvia" }, tarefa: task, conversa: conversation, semHa: NO_HA });
    this.external = external || (() => true);
  }

  _noOutsiders(payload) {
    if (!this.external()) for (const l of payload.context.listas) for (const i of l.itens) i.externo = "";
    return payload;
  }

  /**
   * `kind`: "arquivo" for the resolvia_ler_arquivo of the CorrerIA, in Uso da IA apart from the Colar mensagem and the photos of the screen (every
   * call to the AI has a clear name of what it is). A long text goes in parts, one call each, and what each one brings is joined; when one fails, what
   * was read so far comes with `resto`: the text still to read.
   */
  async extract({ text, images, listName, lists, rooms, equips, kind }) {
    equips = Array.isArray(equips) ? equips.filter((e) => e && typeof e.id === "string" && e.name).map((e) => ({ id: e.id, name: String(e.name).slice(0, 140) })) : [];
    // Cômodos do InventarIA (when on): the AI says where each task is done
    rooms = Array.isArray(rooms) ? rooms.filter((r) => r && typeof r.id === "string" && r.name).map((r) => ({ id: r.id, name: String(r.name).slice(0, 60) })) : [];
    // the lists to choose from (the app sends the ones you can add to): the AI picks one for each item
    lists = Array.isArray(lists)
      ? lists
          .filter((l) => l && typeof l.id === "string" && /^todo\.[a-z0-9_]+$/.test(l.id) && typeof l.name === "string")
          .map((l) => ({ id: l.id, name: l.name.slice(0, 80) }))
      : [];
    images = Array.isArray(images) ? images.slice(0, 6) : [];
    text = typeof text === "string" ? text.trim() : "";
    if (!text && !images.length) return { items: [], provider: null };
    const entity = await this._para(images.length);
    const name = typeof listName === "string" ? listName.slice(0, 120) : "";
    kind = kind || (images.length ? "fotos" : "mensagem");
    const readPart = (part, photos) =>
      this._request(
        {
          entity,
          kind,
          prompt: materialOnly(instructions({ text: part, images: photos.length, listName: name, lists, rooms, equips })),
          structure: structureFor(lists, name, rooms, equips),
          files: photos.map((img) => ({ data: img.data, mime: MIMES[img.mime] ? img.mime : "image/jpeg" })),
          mede: (_, readData) => readData && readData.items,
        },
        (data) => cleanItemsWithLists(data, lists, rooms, equips),
      );
    const parts = text ? textParts(text) : [""];
    const all = { items: [], lists: [], rooms: [], equips: [] };
    const seen = new Set();
    let rest = "";
    for (const [n, part] of parts.entries()) {
      let got;
      try {
        got = await readPart(part, n ? [] : images);
      } catch (err) {
        if (!n) throw err;
        rest = parts.slice(n).join("\n");
        break;
      }
      got.items.forEach((item, i) => {
        if (seen.has(item.toLowerCase())) return;
        seen.add(item.toLowerCase());
        for (const k of Object.keys(all)) all[k].push(got[k][i]);
      });
    }
    return { items: all.items, lists: all.lists, rooms: rooms.length ? all.rooms : undefined, equips: equips.length ? all.equips : undefined, provider: entity.name, entity: entity.id, ...(rest ? { resto: rest } : {}) };
  }

  /**
   * Sugestões › Pedir à IA. Returns [{key, motivo}] for up to 5 of the items. A house with more tasks than fit in a request: the AI picks from each
   * part, and then among the ones it picked.
   */
  async suggest(rawItems) {
    const ext = this.external();
    const items = cleanSuggestItems(rawItems).map((i) => (ext ? i : { ...i, externo: "" }));
    if (!items.length) return { picks: [], provider: null };
    const entity = await this._para();
    let among = items;
    while (among.length > SUGGEST_BATCH) {
      const picked = new Set();
      for (let i = 0; i < among.length; i += SUGGEST_BATCH) for (const p of (await this._suggestAmong(entity, among.slice(i, i + SUGGEST_BATCH))).picks) picked.add(p.key);
      among = among.filter((i) => picked.has(i.key));
    }
    return this._suggestAmong(entity, among);
  }

  _suggestAmong(entity, items) {
    return this._request({ entity, kind: "sugestao", prompt: materialOnly(suggestInstructions(items)), structure: SUGGEST_STRUCTURE }, (out) => {
      const picks = tameExternal(parseSuggestions(out, items.length), items).map((p) => ({ key: items[p.n - 1].key, motivo: p.motivo }));
      if (!picks.length) throw coded("formato", "A IA não conseguiu sugerir agora. Tente de novo.");
      return { picks, provider: entity.name };
    });
  }

  /** 2.193.0 (Tenho um tempinho): quantos minutos leva cada tarefa: [{key, m}], só das que a IA disse. */
  async tempos(items) {
    const entity = await this._para();
    return this._request({ entity, kind: "tempo", prompt: durationInstructions(items), structure: DURATION_STRUCTURE }, (out) => {
      const didFind = readTimes(out, items.length);
      if (!didFind.size) throw coded("formato", "A IA não conseguiu dizer o tempo agora. Tente de novo.");
      return [...didFind].map(([n, m]) => ({ key: items[n - 1].key, m }));
    });
  }

  /** Ler com a IA um anexo da tarefa ({mime, data: Buffer}) -> {sugestoes: {titulo?, prazo?}, provider}. */
  async readAttachment({ mime, data }) {
    if (!MIMES[mime] || !Buffer.isBuffer(data)) throw coded("invalid_format", "Esse anexo não é uma foto nem um PDF.");
    const entity = await this._para(1);
    // The attachment apart from the photos of Adicionar (Ler anexo da tarefa in Uso da IA)
    const request = { entity, kind: "anexo", prompt: materialOnly(ATTACHMENT_INSTRUCTIONS), structure: ATTACHMENT_STRUCTURE, files: [{ mime, data: data.toString("base64") }], mede: (_, readData) => readData && readData.sugestoes };
    return this._request(request, (d) => ({ sugestoes: attachmentSuggestions(d), provider: entity.name }));
  }
}
