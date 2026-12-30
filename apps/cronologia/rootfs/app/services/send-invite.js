// A mensagem do WhatsApp com o dia, a hora, o endereço, o mapa e um link que põe o compromisso na agenda de quem recebe. A tela e a ferramenta
// mandar_compromisso usam.

const WEEK = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
const MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
const [MAX_NOTE_COUNT, MAX_LINK_NOTES] = [1000, 300];
const p2 = (n) => String(n).padStart(2, "0");
const hm = (d) => `${p2(d.getHours())}:${p2(d.getMinutes())}`;
const sameDay = (a, b) => a.toDateString() === b.toDateString();
const dayMinus = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate() - 1);
const capitalize = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const cleaned = (s, n) => String(s || "").replace(/[ \t]+/g, " ").trim().slice(0, n);

/** «sábado, 9 de janeiro» (com o ano, quando não é o de agora). */
const dayText = (d, now) => `${WEEK[d.getDay()]}, ${d.getDate()} de ${MONTHS[d.getMonth()]}${d.getFullYear() === now.getFullYear() ? "" : ` de ${d.getFullYear()}`}`;

/** «Sábado, 9 de janeiro, das 15:00 às 18:00». ev: {inicio, fim, diaTodo} (o fim do de dia todo é o dia seguinte, como na agenda). */
export function whenText({ inicio: start, fim: end, diaTodo: allDay }, now = new Date()) {
  const day = (d) => dayText(d, now);
  if (allDay) {
    const last = dayMinus(end);
    return capitalize(last > start ? `de ${day(start)}, até ${day(last)}` : day(start));
  }
  if (!(end > start)) return capitalize(`${day(start)}, às ${hm(start)}`);
  if (sameDay(start, end) || end - start < 12 * 3600000) return capitalize(`${day(start)}, das ${hm(start)} às ${hm(end)}`);
  return capitalize(`de ${day(start)}, às ${hm(start)}, até ${day(end)}, às ${hm(end)}`);
}

const dayOnly = (d) => `${d.getFullYear()}${p2(d.getMonth() + 1)}${p2(d.getDate())}`;
const inUtc = (d) => d.toISOString().replace(/[-:]|\.\d{3}/g, "");
export const mapLink = (local) => `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(local).replaceAll("%20", "+")}`;

/** O link que abre o Google Agenda de quem recebe, com o compromisso pronto para salvar. */
export function calendarLink({ titulo: title, inicio: start, fim: end, diaTodo: allDay, local = "", notas: notesList = "" }) {
  const when = allDay ? `${dayOnly(start)}/${dayOnly(end)}` : `${inUtc(start)}/${inUtc(end > start ? end : new Date(start.getTime() + 3600000))}`;
  const q = [["action", "TEMPLATE"], ["text", title], ["dates", when], ["location", local], ["details", cleaned(notesList, MAX_LINK_NOTES)]].filter(([, v]) => v);
  return `https://calendar.google.com/calendar/render?${new URLSearchParams(q)}`; // o espaço vira +, e o link fica mais curto
}

/** A mensagem inteira. As observações só vão quando a pessoa marca (notas vazio: sem elas). */
export function message(ev, now = new Date()) {
  const e = { ...ev, titulo: cleaned(ev.titulo, 200).replace(/\*/g, "") || "Compromisso", local: cleaned(ev.local, 300), notas: cleaned(ev.notas, MAX_NOTE_COUNT) };
  return [
    [`*${e.titulo}*`, whenText(e, now), e.local].filter(Boolean).join("\n"),
    e.notas,
    e.local ? `Mapa: ${mapLink(e.local)}` : "",
    `Para pôr na sua agenda: ${calendarLink(e)}`,
  ].filter(Boolean).join("\n\n");
}
