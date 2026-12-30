// A data escrita no nome: «Ligar para o dentista sexta às 10h» já vem com o prazo, sem IA e sem internet. O app marca o trecho no próprio campo e
// diz embaixo o que entendeu; um toque desfaz, e o trecho fica no nome. Funções puras (achaData, nomeSem) e o que a tela desenha (campoMarcado,
// brandStyles). O mesmo arquivo no ResolvIA e no CronologIA. Na dúvida, não marca: «pão de segunda», «segunda via», «reunião de
// sexta», «toda sexta» e «1/2 xícara» não são prazos.

const pad = (n) => String(n).padStart(2, "0");
const ymd = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const more = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
/** Sem acento e em minúsculas, com o mesmo tamanho: a posição no texto liso é a do texto da pessoa. */
const plain = (s) => [...String(s || "")].map((c) => ((x) => (x.length === c.length ? x : c))(c.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase())).join("");

const DAYS = ["domingo", "segunda", "terca", "quarta", "quinta", "sexta", "sabado"];
const MONTHS = ["janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
const NUM = { um: 1, uma: 1, dois: 2, duas: 2, tres: 3, quatro: 4, cinco: 5, seis: 6, sete: 7, oito: 8, nove: 9, dez: 10, quinze: 15, vinte: 20, trinta: 30 };
const N = `\\d{1,2}|${Object.keys(NUM).join("|")}`;
const MONTH = `${MONTHS.join("|")}|jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez`;
const monthOf = (t) => (/^\d/.test(t) ? Number(t) : MONTHS.findIndex((m) => m.startsWith(t.slice(0, 3))) + 1);

const INI = "(?<![\\p{L}\\d/])";
const END = "(?![\\p{L}\\d/]|[-,.:]\\d)";
/** O que vem antes da data e sai junto: «até», «para a», «no», «nesta»… */
const BEFORE = /(?<![\p{L}\d])(?:(?:(?:ate|para|pra|pro)(?: [oa])?|n[oa]|em|nest[ea]|ness[ea]|est[ea]|ess[ea]) +){1,2}$/u;
/** O que vem antes e diz que a data é do nome («pão de segunda», «toda sexta», «entre segunda e quarta»). */
const OF_NAME = /(?:^|[^\p{L}\d])(?:d[eao]s?|tod[ao]s?(?: [oa]s?)?|cada|[ao]s?|u(?:m|ma)|e|ou|entre|desde|menos|exceto|pel[ao]s?|sem|dest[ea]|dess[ea])[ ,]+$/u;
/** Depois de «segunda», «terça», «quarta», «quinta» e «sexta» sozinhos (segunda via, sexta edição), só isto diz que é o dia. */
const AFTER_DAY = /^(?:$|\s*[,.;:!?)–—-]|\s+(?:as? \d|\d{1,2}(?:h|:\d)|ao meio|ate |de (?:manha|tarde|noite)|a (?:tarde|noite)|cedo|com |para |pra |n[oa] |em |sem falta|\p{L}{2,}(?:ar|er|ir)(?![\p{L}])))/u;
/** Um intervalo («hoje ou amanhã», «dia 1 a 5») não é um prazo. */
const INTERVAL = new RegExp(`^ +(?:e|ou|a|ate|ao?) +(?:o? *dia +)?(?:\\d|amanha|${DAYS.join("|")})`, "u");
const PART = "(?:(?:da|de|a) (manha|tarde|noite|madrugada))";

/** A data de cada jeito de dizer: [expressão, (achado, hoje, contexto) => Date ou null]. */
const WAYS = [
  ["depois de amanha", (m, h) => more(h, 2)],
  ["amanha", (m, h) => more(h, 1)],
  ["hoje(?! em dia)", (m, h) => h],
  [
    `(?:proxim[oa] )?(${DAYS.join("|")})([- ]feira)?( que vem| proxim[oa])?`,
    (m, h, { antes: before, depois: after }) => {
      const day = DAYS.indexOf(m[1]);
      const correct = m[2] || m[3] || m[0].startsWith("proxim");
      // «segunda via», «na quinta parcela»: sem a feira, o que vem depois decide; no começo da frase, só quem não é também um número
      if (!correct && !(AFTER_DAY.test(after) && (before.trim() || day === 0 || day >= 5 || /^\s*[,:–—-]/.test(after))) && !(day % 6 === 0)) return null;
      return more(h, (day - h.getDay() + 7) % 7 || 7);
    },
  ],
  [
    `dia (\\d{1,2})(?:(?:/| de )(\\d{1,2}|${MONTH})(?:(?:/| de )(\\d{4}|\\d{2}))?)?`,
    (m, h) => {
      if (m[2]) return ofYear(m[1], m[2], m[3], h);
      const d = Number(m[1]);
      if (d < 1 || d > 31) return null;
      for (let k = 0; k < 3; k++) {
        const x = new Date(h.getFullYear(), h.getMonth() + k, d);
        if (x.getDate() === d && x >= h) return x;
      }
      return null;
    },
  ],
  // «3/4 de polegada» não é uma data: o mês com dois algarismos, o ano, ou um «até», «em» antes
  ["(\\d{1,2})/(\\d{1,2})(?:/(\\d{4}|\\d{2}))?", (m, h, { antes: before }) => (m[2].length === 2 || m[3] || BEFORE.test(before) || (Number(m[1]) > 12 && m[0] !== "24/7") ? ofYear(m[1], m[2], m[3], h) : null)],
  [`(\\d{1,2}|primeiro)[oº°]? de (${MONTH})(?: de (\\d{4}))?`, (m, h) => ofYear(m[1] === "primeiro" ? 1 : m[1], m[2], m[3], h)],
  [
    `daqui (?:a |ha )?(${N}) (dias?|semanas?|mes(?:es)?)`,
    (m, h) => {
      const n = NUM[m[1]] || Number(m[1]);
      if (!n) return null;
      if (!m[2].startsWith("mes")) return more(h, n * (m[2][0] === "s" ? 7 : 1));
      const end = new Date(h.getFullYear(), h.getMonth() + n + 1, 0);
      return new Date(end.getFullYear(), end.getMonth(), Math.min(h.getDate(), end.getDate()));
    },
  ],
  ["semana que vem|proxima semana", (m, h) => more(h, (8 - h.getDay()) % 7 || 7)],
  ["mes que vem|proximo mes", (m, h) => new Date(h.getFullYear(), h.getMonth() + 1, 1)],
  ["(?:proximo )?fi(?:m|nal) de semana", (m, h) => (h.getDay() === 0 ? h : more(h, 6 - h.getDay()))],
  ["fi(?:m|nal) do mes", (m, h) => new Date(h.getFullYear(), h.getMonth() + 1, 0)],
].map(([re, data]) => [new RegExp(`${INI}(?:${re})${END}`, "gu"), data]);

/** O dia e o mês: o deste ano ou, se já passou, o do ano que vem; com o ano escrito, uma data que já passou não é prazo. */
function ofYear(day, month, year, h) {
  const d = Number(day);
  const m = monthOf(String(month));
  if (m < 1 || m > 12 || d < 1) return null;
  const at = (a) => ((x) => (x.getDate() === d ? x : null))(new Date(a, m - 1, d));
  if (year) return ((x) => (x && x >= h ? x : null))(at(Number(year) + (Number(year) < 100 ? 2000 : 0)));
  for (let k = 0; k < 9; k++) {
    const x = at(h.getFullYear() + k); // 29 de fevereiro espera o ano que o tem
    if (x && x >= h) return x;
  }
  return null;
}

// A hora: «às 10h», «às 10:30», «às 3 da tarde», «ao meio-dia»; perto do dia, também «10h» e «às 10»
const HOUR = `(\\d{1,2})(?:(?: ?h(?:oras?|s)?|:)(\\d{2})?(?:min)?)?( e meia)?(?: ${PART})?`;
const TIME_AFTER = new RegExp(`^(?: ${PART}| cedo)?,? +(?:(?:ate )?(as? )?${HOUR}|(?:ao |ate o? ?)?(meio[- ]dia))${END}`, "u");
const TIME_BEFORE = new RegExp(`(?:^|(?<=[^\\p{L}\\d]))(?:ate )?(?:as? ${HOUR}|(?:ao )?(meio[- ]dia)),?(?: +d[eao])? +$`, "u");
const TIME_ONLY = new RegExp(`${INI}(?:ate )?(?:as? ${HOUR}|(?:ao|ate o?) ?(meio[- ]dia))${END}`, "gu");

/** "10:30" dos pedaços da expressão, ou null. escrita: disse «h», «:», «da tarde» ou «e meia» (um número só não é uma hora). */
function timeOf([h, min, halfHour, part, noon], t) {
  if (noon) return { hora: "12:00", escrita: true };
  let n = Number(h);
  const m = halfHour ? 30 : Number(min || 0);
  if (h == null || n > 23 || m > 59) return null;
  if ((part === "tarde" || part === "noite") && n < 12) n += 12;
  // «às 3» é de tarde; quem quer a madrugada escreve 03:00 ou «da manhã»
  else if (!part && n >= 1 && n <= 5 && h.length === 1) n += 12;
  return { hora: `${pad(n)}:${pad(m)}`, escrita: !!(min || halfHour || part || /\d ?h|\d:/.test(t)) };
}

/** Tira o trecho e o que sobrou em volta («Pagar a luz ,» vira «Pagar a luz»); no começo da frase, a maiúscula passa adiante. */
function stripExcerpt(text, ini, end) {
  const name = `${text.slice(0, ini)} ${text.slice(end)}`
    .replace(/\s+/g, " ")
    .replace(/ ([,.;:!?])/g, "$1")
    .replace(/,+([.;:!?])/g, "$1")
    .replace(/^[\s,;:.–—-]+|[\s,;:–—-]+$/g, "");
  return ini === 0 || !text.slice(0, ini).trim() ? name.charAt(0).toUpperCase() + name.slice(1) : name;
}

/**
 * A data escrita no texto: {ini, fim, trecho, date: "2027-01-01", time: "10:00" ou null, nome: o texto sem ela}, ou null.
 * hora: a lista guarda a hora (sem isso, «às 10h» fica no nome). nao: o trecho que a pessoa desfez. Com duas, vale a última.
 */
export function findDate(text, { now = new Date(), hora: time = true, nao: no = "" } = {}) {
  const s = String(text || "");
  const t = plain(s);
  if (t.length !== s.length) return null;
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  let best = null;
  let wasLeft = true; // «Amanhã às 10h»: a frase é só a data, e o nome ficaria vazio
  const stashes = (ini, end, day, time) => {
    const name = stripExcerpt(s, ini, end);
    const excerpt = s.slice(ini, end);
    const refused = plain(no);
    if (!/\p{L}{2}/u.test(name)) return void (wasLeft = false);
    if (refused && (plain(excerpt).includes(refused) || refused.includes(plain(excerpt)))) return void (wasLeft = false);
    if (!best || end > best.fim || (end === best.fim && ini < best.ini)) best = { ini, fim: end, trecho: excerpt, date: ymd(day), time, nome: name };
  };
  for (const [re, data] of WAYS) {
    for (const m of t.matchAll(re)) {
      let ini = m.index;
      let end = ini + m[0].length;
      const after = t.slice(end);
      if (INTERVAL.test(after)) continue;
      const day = data(m, today, { antes: t.slice(0, ini), depois: after });
      if (!day) continue;
      let hour = null;
      const until = t.slice(0, ini).match(BEFORE);
      if (until) ini -= until[0].length;
      const before = time && t.slice(0, ini).match(TIME_BEFORE);
      const h1 = before && timeOf(before.slice(1), before[0]);
      if (h1 && h1.escrita) [ini, hour] = [before.index, h1.hora];
      else if (OF_NAME.test(t.slice(0, ini))) continue;
      const sec = !hour && time && after.match(TIME_AFTER);
      const h2 = sec && timeOf([sec[3], sec[4], sec[5], sec[6] || sec[1], sec[7]], sec[0]);
      if (h2 && (h2.escrita || sec[2])) [end, hour] = [end + sec[0].length, h2.hora];
      stashes(ini, end, day, hour);
    }
  }
  if (best || !time || !wasLeft) return best;
  // só a hora: hoje ou, se já passou, amanhã
  for (const m of t.matchAll(TIME_ONLY)) {
    const h = timeOf(m.slice(1), m[0]);
    const before = t.slice(0, m.index);
    if (!h || !h.escrita || OF_NAME.test(before) || /\d\s?h?\s*$/.test(before) || /^a (?!1(?:h|:))/.test(m[0]) || INTERVAL.test(t.slice(m.index + m[0].length))) continue;
    const [hh, mm] = h.hora.split(":").map(Number);
    const passed = now.getHours() * 60 + now.getMinutes() >= hh * 60 + mm;
    stashes(m.index, m.index + m[0].length, more(today, passed ? 1 : 0), h.hora);
  }
  return best;
}

/** O texto igual ao do campo, por trás dele, com o trecho pintado (só a tinta: quem lê a tela ouve o botão de baixo). */
export function markedBackground(html, text, found) {
  if (!found) return html`<div class="marca-fundo" aria-hidden="true"></div>`;
  const s = String(text || "");
  // o espaço no fim segura a última linha, como no campo
  return html`<div class="marca-fundo" aria-hidden="true">${s.slice(0, found.ini)}<mark>${s.slice(found.ini, found.fim)}</mark>${s.slice(found.fim)} </div>`;
}

/** O campo cresceu e rola: o fundo rola junto. */
export const scrollBackground = (e) => {
  const background = e.target.previousElementSibling;
  if (background) background.scrollTop = e.target.scrollTop;
};

/** cor: a do trecho pintado; fundo e canto: os do campo do app. */
export const brandStyles = ({ cor: color, fundo: background, canto: corner }) => `
  .com-marca { position: relative; display: grid; border-radius: ${corner}; background: ${background}; }
  .com-marca > textarea, .field .com-marca > textarea { position: relative; background: transparent; }
  .marca-fundo {
    position: absolute;
    inset: 0;
    padding: 12px 14px;
    border: 1.5px solid transparent;
    font-size: 16px;
    line-height: 1.4;
    white-space: pre-wrap;
    overflow-wrap: break-word;
    hyphens: manual;
    overflow: hidden;
    color: transparent;
    pointer-events: none;
  }
  .marca-fundo mark { color: transparent; border-radius: 4px; background: ${color}; box-shadow: 0 0 0 2px ${color}; }
  /* o Safari do iPhone põe 3 px a mais dos lados dentro de um campo de texto */
  @supports (-webkit-touch-callout: none) {
    .marca-fundo { padding-inline: 17px; }
  }
  .marca-acao { width: 100%; }
  .marca-acao > span { flex: 1; min-width: 0; text-align: left; }
`;
