// Um número das Configurações que cada casa escolhe: os botões prontos, o Sem limite (guardado como 0) e o Outro, que abre o campo. Quem diz as classes, os
// ícones e como grava é o app (look). As faixas são as do kept_copies.py e do kept-copies.js, no servidor.

const size = (n) => (n < 1000 ? `${n} MB` : `${String(n / 1000).replace(".", ",")} GB`);
const span = (n) => (n % 365 ? `${n} ${n === 1 ? "dia" : "dias"}` : n === 365 ? "1 ano" : `${n / 365} anos`);
export const COPY_NUMBERS = {
  backup_dias: { start: 7, ready: [1, 7, 15, 30], low: 1, high: 90, unit: ["dia", "dias"], title: "Criar a cada", icon: "calendar" },
  backup_guardar: { start: 10, ready: [5, 10, 30, 0], low: 1, high: 1000, unit: ["backup", "backups"], unlimited: "Todos", text: String, title: "Quantos backups guardar", icon: "archive" },
  backup_livre: { start: 2000, ready: [500, 1000, 2000, 5000], low: 500, high: 20000, unit: ["MB", "MB"], text: size, title: "Parar quando sobrar menos de", icon: "database" },
  versoes_guardar: { start: 3, ready: [3, 10, 30, 0], low: 1, high: 1000, unit: ["versão", "versões"], unlimited: "Todas", text: String, title: "Quantas versões guardar", icon: "archive-restore" },
  uso_ia_dias: { start: 120, ready: [120, 365, 1825, 0], low: 30, high: 7300, unit: ["dia", "dias"], unlimited: "Sempre", text: span, title: "Guardar o Uso da IA por", icon: "activity" },
};
/** Só com o Usar IA ligado. */
export const USAGE_NUMBERS = { uso_ia_dias: COPY_NUMBERS.uso_ia_dias };
/** Só dos módulos que têm os Apagados e o histórico dos gráficos. */
export const DELETED_NUMBERS = {
  apagados_dias: { start: 30, ready: [30, 90, 365, 0], low: 7, high: 7300, unit: ["dia", "dias"], unlimited: "Sempre", text: span, title: "Guardar os apagados por", icon: "calendar" },
};
export const HISTORY_NUMBERS = {
  historico_dias: { start: 0, ready: [400, 730, 1825, 0], low: 400, high: 7300, unit: ["dia", "dias"], unlimited: "Sempre", text: span, title: "Guardar o histórico por", icon: "calendar" },
};
/** Dos módulos que guardam fotos: o lado maior de cada uma, em pixels. */
const SIZES = { 1200: "Menor", 1600: "Normal", 2400: "Maior" };
export const PHOTO_NUMBERS = {
  foto_lado: { start: 1600, ready: [1200, 1600, 2400], low: 1200, high: 2400, unit: ["pixel", "pixels"], text: (n) => SIZES[n] || `${n} pixels`, title: "Tamanho das fotos novas", icon: "image" },
};
/** Só no CorrerIA: as cópias do álbum da Tela cheia. */
export const SPACE_NUMBERS = {
  fotos_livre: { start: 1000, ready: [500, 1000, 2000, 5000], low: 500, high: 20000, unit: ["MB", "MB"], text: size, title: "Parar de copiar quando sobrar menos de", icon: "database" },
};
/** O Falar. */
export const VOICE_NUMBERS = {
  falar_minutos: { start: 2, ready: [1, 2, 3, 5], low: 1, high: 5, unit: ["minuto", "minutos"], text: (n) => `${n} min`, title: "Falar por até", icon: "mic" },
};
/** Só no CorrerIA, e vale para todos os módulos. */
export const WAIT_NUMBERS = {
  ia_espera: { start: 0, ready: [0, 3, 5, 10], low: 1, high: 15, unit: ["minuto", "minutos"], text: (n) => `${n} min`, unlimited: "Automático", title: "Esperar a IA por até", icon: "clock" },
};
/** Dos módulos com uma chave do Google que cobra depois do grátis. */
export const FREE_NUMBERS = {
  google_pct: { start: 90, ready: [50, 75, 90, 100], low: 10, high: 100, unit: ["%", "%"], text: (n) => `${n}%`, title: "Quanto usar do que é de graça", icon: "gauge" },
};
export const numberText = (o, n) => (n === 0 && o.unlimited ? o.unlimited : o.text ? o.text(n) : `${n} ${o.unit[n === 1 ? 0 : 1]}`);
/** «De 1 dia a 90 dias.», «De 1 a 1000 backups.» */
export const rangeText = (o) => (o.text === String ? `De ${o.low} a ${o.high} ${o.unit[1]}.` : o.unit[1] === "pixels" ? `De ${o.low} a ${o.high} pixels.` : `De ${numberText(o, o.low)} a ${numberText(o, o.high)}.`);
/** «por 30 dias», «por 1 ano» ou «para sempre»: quanto tempo os apagados ficam. */
export const keptFor = (n = 30) => (n ? `por ${span(n)}` : "para sempre");
/** A linha do Criar backup sozinho. */
export const backupEvery = (n = 7) => (n === 7 ? "Um por semana." : n === 1 ? "Um por dia." : `Um a cada ${n} dias.`);

/**
 * O Mais opções, a linha que dobra com o que quase ninguém muda: começa fechada, e abre até recarregar a tela. look: ic(ícone) ou rowIc(ícone), arrow() (o que vai no fim da linha, no
 * app que desenha a setinha), fold: a classe da linha, box(campos): o quadro de dentro, redraw().
 */
export function moreOptions({ html, look }) {
  const opened = new Set();
  const more = (key, fields) => {
    const shut = !opened.has(key);
    const toggle = () => { if (shut) opened.add(key); else opened.delete(key); look.redraw(); };
    return html`<div class="grouping${shut ? " is-closed" : ""}" data-more-options="${key}"><button type="button" class="${look.fold || "grouping-l"}" aria-expanded="${!shut}" @click=${toggle}>${(look.rowIc || look.ic)("sliders-horizontal")}<span>Mais opções</span>${look.arrow ? look.arrow() : ""}</button>${shut ? "" : look.box(fields())}</div>`;
  };
  more.open = (...keys) => keys.forEach((key) => opened.add(key));
  return more;
}

/**
 * Os campos com o html e o live (o que não apaga o que se escreve) do app.
 * look: {field, group, choice, other, input, error: as classes; label(ícone, título), ic(ícone), redraw(), disabled, e o arrow e o box do Mais opções};
 * save(chave, n) grava.
 */
export function numberFields({ html, live, look, save }) {
  let open = "", wrong = "";
  const field = (key, o, now) => {
    const value = now ?? o.start, other = open === key || !o.ready.includes(value), bad = wrong === key;
    const choose = (n) => { open = wrong = ""; if (n === value) look.redraw(); else save(key, n); };
    const typed = (ev) => {
      const n = /^\d+$/.test(ev.target.value.trim()) ? +ev.target.value : -1;
      if (n >= o.low && n <= o.high) { choose(n); return; }
      wrong = key;
      look.redraw();
    };
    const button = (on, words, icon, act) => html`<button type="button" class="${look.choice}${on ? " on" : ""}" aria-pressed="${on}" ?disabled=${!!look.disabled?.()} @click=${act}>${look.ic(icon)}<span>${words}</span></button>`;
    return html`<div class="${look.field}" data-number-field="${key}">${look.label(o.icon, o.title)}<div class="${look.group}" data-choice-grid role="group" aria-label="${o.title}">${
      o.ready.map((n) => button(!other && n === value, numberText(o, n), o.icon, () => choose(n)))}${button(other, "Outro", "pencil", () => { open = key; wrong = ""; look.redraw(); })}</div>${
      other
        ? html`<div class="${look.other}"><input class="${look.input}" type="text" inputmode="numeric" maxlength="${String(o.high).length}" autocomplete="off" enterkeyhint="done" .value=${live(value ? String(value) : "")} aria-label="${o.title}: outro número" aria-invalid="${bad}" @change=${typed}><span>${o.unit[1]}</span></div>
          <p class="${look.error}" role="alert" ?hidden=${!bad}>${rangeText(o)}</p>`
        : ""}</div>`;
  };
  const more = moreOptions({ html, look });
  return {
    field,
    open: more.open,
    /** O Mais opções com o que o cartão quiser dentro. */
    fold: more,
    /** O Mais opções de um cartão, com os campos de uma tabela. */
    of: (key, table, values) => more(key, () => Object.entries(table).map(([k, o]) => field(k, o, values[k]))),
    /** Os do cartão do backup: de quanto em quanto tempo e quanto deixar livre, só com o Criar backup sozinho ligado (auto). */
    backup: (values, auto) => more("backup", () => (auto ? ["backup_dias", "backup_guardar", "backup_livre"] : ["backup_guardar"]).map((key) => field(key, COPY_NUMBERS[key], values[key]))),
    versions: (values) => more("versions", () => field("versoes_guardar", COPY_NUMBERS.versoes_guardar, values.versoes_guardar)),
  };
}
