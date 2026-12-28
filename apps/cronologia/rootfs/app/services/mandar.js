// A mensagem do WhatsApp com o dia, a hora, o endereço, o mapa e um link que põe o compromisso na agenda de quem recebe. A tela e a ferramenta
// mandar_compromisso usam.

const SEMANA = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
const MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
const [MAX_NOTAS, MAX_NOTAS_LINK] = [1000, 300];
const p2 = (n) => String(n).padStart(2, "0");
const hm = (d) => `${p2(d.getHours())}:${p2(d.getMinutes())}`;
const mesmoDia = (a, b) => a.toDateString() === b.toDateString();
const diaMenos = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate() - 1);
const maiuscula = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const limpo = (s, n) => String(s || "").replace(/[ \t]+/g, " ").trim().slice(0, n);

/** «sábado, 9 de janeiro» (com o ano, quando não é o de agora). */
const diaTexto = (d, agora) => `${SEMANA[d.getDay()]}, ${d.getDate()} de ${MESES[d.getMonth()]}${d.getFullYear() === agora.getFullYear() ? "" : ` de ${d.getFullYear()}`}`;

/** «Sábado, 9 de janeiro, das 15:00 às 18:00». ev: {inicio, fim, diaTodo} (o fim do de dia todo é o dia seguinte, como na agenda). */
export function quandoTexto({ inicio, fim, diaTodo }, agora = new Date()) {
  const dia = (d) => diaTexto(d, agora);
  if (diaTodo) {
    const ultimo = diaMenos(fim);
    return maiuscula(ultimo > inicio ? `de ${dia(inicio)}, até ${dia(ultimo)}` : dia(inicio));
  }
  if (!(fim > inicio)) return maiuscula(`${dia(inicio)}, às ${hm(inicio)}`);
  if (mesmoDia(inicio, fim) || fim - inicio < 12 * 3600000) return maiuscula(`${dia(inicio)}, das ${hm(inicio)} às ${hm(fim)}`);
  return maiuscula(`de ${dia(inicio)}, às ${hm(inicio)}, até ${dia(fim)}, às ${hm(fim)}`);
}

const soDia = (d) => `${d.getFullYear()}${p2(d.getMonth() + 1)}${p2(d.getDate())}`;
const emUtc = (d) => d.toISOString().replace(/[-:]|\.\d{3}/g, "");
export const linkDoMapa = (local) => `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(local).replaceAll("%20", "+")}`;

/** O link que abre o Google Agenda de quem recebe, com o compromisso pronto para salvar. */
export function linkDaAgenda({ titulo, inicio, fim, diaTodo, local = "", notas = "" }) {
  const quando = diaTodo ? `${soDia(inicio)}/${soDia(fim)}` : `${emUtc(inicio)}/${emUtc(fim > inicio ? fim : new Date(inicio.getTime() + 3600000))}`;
  const q = [["action", "TEMPLATE"], ["text", titulo], ["dates", quando], ["location", local], ["details", limpo(notas, MAX_NOTAS_LINK)]].filter(([, v]) => v);
  return `https://calendar.google.com/calendar/render?${new URLSearchParams(q)}`; // o espaço vira +, e o link fica mais curto
}

/** A mensagem inteira. As observações só vão quando a pessoa marca (notas vazio: sem elas). */
export function mensagem(ev, agora = new Date()) {
  const e = { ...ev, titulo: limpo(ev.titulo, 200).replace(/\*/g, "") || "Compromisso", local: limpo(ev.local, 300), notas: limpo(ev.notas, MAX_NOTAS) };
  return [
    [`*${e.titulo}*`, quandoTexto(e, agora), e.local].filter(Boolean).join("\n"),
    e.notas,
    e.local ? `Mapa: ${linkDoMapa(e.local)}` : "",
    `Para pôr na sua agenda: ${linkDaAgenda(e)}`,
  ].filter(Boolean).join("\n\n");
}
