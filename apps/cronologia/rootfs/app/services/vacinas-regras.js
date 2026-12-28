// Vacinas em dia. A tabela é a do Calendário Nacional de Vacinação de 2026, do Ministério da Saúde (o da criança, atualizado em 30/01/2026, e a
// Instrução Normativa do CNV 2026): a idade de cada dose, até quando ela pode ser dada e o intervalo desde a anterior. O calendário muda quase todo
// ano: conferir a tabela em janeiro. Ficam de fora a gestante, quem tem doença crônica, o profissional de saúde e os povos indígenas, que têm regras
// próprias: quem decide a dose é o posto ou o médico. Os pets: a da raiva, a partir dos 3 meses, todo ano; as outras, a pessoa põe em Outra vacina.
// Usado pela tela (vacinas-ui.js), pelo servidor (vacinas.js, store.js) e pela IA que lê a caderneta (ai.js).
import { foldText } from "./kinds.js";

export const ANO = 2026;
const LIVRE = 1800; // sem limite de idade
const YMD = /^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$/;
const pad = (n) => String(n).padStart(2, "0");

/** O dia mais n meses, no fim do mês quando o dia não existe (31/01 + 1 = 28/02). */
export function somaMeses(dia, n) {
  const [a, m, d] = dia.split("-").map(Number);
  const t = a * 12 + (m - 1) + n;
  const ano = Math.floor(t / 12);
  const mes = (t % 12) + 1;
  return `${ano}-${pad(mes)}-${pad(Math.min(d, new Date(Date.UTC(ano, mes, 0)).getUTCDate()))}`;
}
export const somaDias = (dia, n) => new Date(Date.parse(`${dia}T12:00:00Z`) + n * 86400000).toISOString().slice(0, 10);
export const diasAte = (dia, hoje) => Math.round((Date.parse(`${dia}T12:00:00Z`) - Date.parse(`${hoje}T12:00:00Z`)) / 86400000);
const maior = (a, b) => (a > b ? a : b);

// Cada dose: [id, nome da dose, idade em meses, até antes de (meses), dias desde a anterior, o mínimo de dias quando o prazo aperta]
const D = (id, dose, de, ate, int = 0, min = int) => ({ id, dose, de, ate, int, min });
const SERIES = [
  { nome: "BCG", contra: "tuberculose", doses: [D("bcg:1", "Dose única", 0, 60)] },
  { nome: "Hepatite B", contra: "", doses: [D("hbn:1", "Ao nascer", 0, 1)] },
  { nome: "Penta", contra: "difteria, tétano, coqueluche, hepatite B e Hib", doses: [D("penta:1", "1ª dose", 2, 84), D("penta:2", "2ª dose", 4, 84, 60, 30), D("penta:3", "3ª dose", 6, 84, 60, 30)] },
  { nome: "Poliomielite (VIP)", contra: "paralisia infantil", doses: [D("vip:1", "1ª dose", 2, 60), D("vip:2", "2ª dose", 4, 60, 60, 30), D("vip:3", "3ª dose", 6, 60, 60, 30), D("vip:4", "Reforço", 15, 60, 274, 183)] },
  // sem a 1ª até os 11 meses e 29 dias, a criança perde as duas
  { nome: "Rotavírus", contra: "diarreia grave", emOrdem: true, doses: [D("rota:1", "1ª dose", 2, 12), D("rota:2", "2ª dose", 4, 24, 60, 30)] },
  // as duas primeiras valem até 1 ano; depois, uma dose só
  { nome: "Pneumocócica 10", contra: "pneumonia, meningite e otite", doses: [D("pneumo:1", "1ª dose", 2, 12), D("pneumo:2", "2ª dose", 4, 12, 60, 30), D("pneumo:3", "Reforço", 12, 60, 60)] },
  { nome: "Meningocócica C", contra: "meningite", doses: [D("menc:1", "1ª dose", 3, 12), D("menc:2", "2ª dose", 5, 12, 60, 30)] },
  { nome: "Covid-19", contra: "", doses: [D("covid:1", "1ª dose", 6, 60), D("covid:2", "2ª dose", 7, 60, 28), D("covid:3", "3ª dose", 9, 60, 56)] },
  { nome: "Febre amarela", contra: "", doses: [D("fa:1", "1ª dose", 9, 720), D("fa:2", "Reforço", 48, 720, 30)] },
  { nome: "Meningocócica ACWY", contra: "meningite", doses: [{ ...D("acwy:1", "Reforço", 12, 60, 60), depois: "menc:2" }] },
  { nome: "Tríplice viral", contra: "sarampo, caxumba e rubéola", doses: [D("scr:1", "1ª dose", 12, 720), D("scr:2", "2ª dose", 15, 360, 30)] },
  { nome: "Hepatite A", contra: "", doses: [D("hepa:1", "Dose única", 15, 60)] },
  { nome: "Tríplice bacteriana (DTP)", contra: "difteria, tétano e coqueluche", doses: [{ ...D("dtp:1", "1º reforço", 15, 84, 183), depois: "penta:3" }, D("dtp:2", "2º reforço", 48, 84, 1004, 183)] },
  { nome: "Varicela", contra: "catapora", doses: [D("vz:1", "1ª dose", 15, 84), D("vz:2", "2ª dose", 48, 84, 91)] },
  { nome: "HPV", contra: "câncer do colo do útero e outros", doses: [D("hpv:1", "Dose única", 108, 180)] },
  { nome: "Dengue", contra: "", doses: [D("dengue:1", "1ª dose", 120, 180), D("dengue:2", "2ª dose", 123, 180, 91)] },
  { nome: "Meningocócica ACWY", contra: "meningite", doses: [D("acwy:2", "Dos 11 anos", 132, 180)] },
  // dos 7 anos em diante, para quem não tomou as 3 da Penta
  { nome: "Hepatite B", contra: "", doses: [D("hb:1", "1ª dose", 84, LIVRE), D("hb:2", "2ª dose", 84, LIVRE, 30), D("hb:3", "3ª dose", 84, LIVRE, 150)] },
];
// As que se repetem: de quantos em quantos meses, e em que idades (em meses) entram na rotina
const PERIODICAS = [
  { id: "dt", nome: "Difteria e tétano (dT)", contra: "", dose: "A cada 10 anos", cada: 120, faixas: [[168, LIVRE]] },
  { id: "gripe", nome: "Gripe", contra: "", dose: "Todo ano", cada: 12, faixas: [[6, 72], [720, LIVRE]] },
  { id: "covid60", nome: "Covid-19", contra: "", dose: "A cada 6 meses", cada: 6, faixas: [[720, LIVRE]] },
];
const RAIVA = { id: "raiva", nome: "Raiva", contra: "", dose: "Todo ano", cada: 12, faixas: [[3, LIVRE]], pet: true };
const REPETE = new Set([...PERIODICAS.map((v) => v.id), RAIVA.id]);
const UMA = new Map(SERIES.flatMap((s) => s.doses.map((d) => [d.id, { ...d, nome: s.nome }])));

/** Para a IA que lê a caderneta: [id, «Penta, 1ª dose»]. */
export const paraLer = () => [...UMA.keys(), ...REPETE].map((id) => [id, nomeDe(id)]);
export const conhecida = (id) => UMA.has(id) || REPETE.has(id);
export const repete = (id) => REPETE.has(id) || /^x\d+$/.test(id);
/** «Penta, 1ª dose»; das que se repetem, só o nome. */
export const nomeDe = (id) => (UMA.has(id) ? `${UMA.get(id).nome}, ${UMA.get(id).dose}` : ([...PERIODICAS, RAIVA].find((v) => v.id === id) || { nome: "" }).nome);

// ---- o que se guarda: people[nome].nasc, .vac {id: "AAAA-MM-DD" | "sim" (sem o dia) | "nao" (não precisa) | [as que se repetem]} e .vacx
const marca1 = (v) => (v === "sim" || v === "nao" || (typeof v === "string" && YMD.test(v)) ? v : "");
const datas = (l) => [...new Set((Array.isArray(l) ? l : []).filter((v) => v === "sim" || (typeof v === "string" && YMD.test(v))))].sort((a, b) => (a === "sim" ? -1 : b === "sim" ? 1 : a < b ? -1 : 1)).slice(-30);
const UNIDADES = { dias: 0, semanas: 0, meses: 1, anos: 12 };

/** {nasc, vac, vacx} do que veio da tela ou do arquivo; só o que vale. */
export function limpaVacinas(v = {}) {
  const out = {};
  if (typeof v.nasc === "string" && YMD.test(v.nasc)) out.nasc = v.nasc;
  const vac = {};
  for (const [id, m] of Object.entries(v.vac && typeof v.vac === "object" ? v.vac : {})) {
    if (REPETE.has(id)) {
      const l = m === "nao" ? "nao" : datas(m);
      if (l.length) vac[id] = l;
    } else if (UMA.has(id) && marca1(m)) vac[id] = m;
  }
  if (Object.keys(vac).length) out.vac = vac;
  const vacx = [];
  for (const x of (Array.isArray(v.vacx) ? v.vacx : []).slice(0, 30)) {
    const nome = String((x && x.nome) || "").replace(/\s+/g, " ").trim().slice(0, 60);
    if (!nome || !/^x\d{1,4}$/.test(x.id) || vacx.some((y) => y.id === x.id)) continue;
    const n = Math.round(Number(x.cada && x.cada.n));
    vacx.push({
      id: x.id,
      nome,
      datas: datas(x.datas),
      ...(typeof x.para === "string" && YMD.test(x.para) ? { para: x.para } : {}),
      ...(n >= 1 && n <= 999 && x.cada.unit in UNIDADES ? { cada: { n, unit: x.cada.unit } } : {}),
    });
  }
  if (vacx.length) out.vacx = vacx;
  return out;
}

/** Marca (ou, com valor "", desmarca) uma dose: {vac, vacx} novos, sem mexer no que veio. A que se repete ganha (ou perde) a última. */
export function marca(p, id, valor) {
  const troca = (era) => (valor === "nao" ? "nao" : valor ? datas([...(Array.isArray(era) ? era : []), valor]) : (Array.isArray(era) ? era : []).slice(0, -1));
  const vac = { ...(p.vac || {}) };
  let vacx = p.vacx || [];
  if (/^x\d+$/.test(id)) {
    vacx = vacx.map((x) => {
      if (x.id !== id) return x;
      const { para, ...resto } = x;
      return { ...resto, datas: valor === "nao" ? x.datas : troca(x.datas) };
    });
  } else if (REPETE.has(id)) vac[id] = troca(vac[id]);
  else vac[id] = valor;
  if (!vac[id] || !vac[id].length) delete vac[id];
  return { vac, vacx };
}

// ---- a conta
const ultima = (v) => (Array.isArray(v) ? [...v].reverse().find((x) => x !== "sim") || "" : "");
const tomou = (v) => !!v && v !== "nao" && v.length > 0;
const cadaTexto = ({ n, unit }) => (n === 1 ? { dias: "Todo dia", semanas: "Toda semana", meses: "Todo mês", anos: "Todo ano" }[unit] : `A cada ${n} ${unit}`);
const somaCada = (dia, { n, unit }) => (UNIDADES[unit] ? somaMeses(dia, n * UNIDADES[unit]) : somaDias(dia, n * (unit === "semanas" ? 7 : 1)));

/** A dose vale para esta pessoa? (o limite de idade é conferido à parte) */
function cabe(id, i, vac, nasc, hoje) {
  if (id === "fa:2") {
    // só para quem tomou a 1ª antes dos 5 anos
    const cinco = somaMeses(nasc, 60);
    const v = vac["fa:1"];
    return YMD.test(v || "") ? v < cinco : v !== "nao" && hoje < cinco;
  }
  if (id.startsWith("hb:")) return hoje >= somaMeses(nasc, 84) && i >= ["penta:1", "penta:2", "penta:3"].filter((k) => tomou(vac[k])).length;
  return true;
}

function dasSeries(p, hoje, out) {
  const vac = p.vac || {};
  for (const s of SERIES) {
    let antes = "";
    let primeira = true;
    let perdeu = false;
    s.doses.forEach((d, i) => {
      const linha = { id: d.id, nome: s.nome, contra: s.contra, dose: d.dose, idade: d.de };
      const v = vac[d.id];
      if (v) {
        out.push({ ...linha, feita: v, grupo: "feitas" });
        antes = v;
        return;
      }
      if (perdeu || !cabe(d.id, i, vac, p.nasc, hoje)) return;
      const ate = somaMeses(p.nasc, d.ate);
      const idade = somaMeses(p.nasc, d.de);
      const desde = d.depois ? vac[d.depois] : antes;
      let quando = idade;
      if (YMD.test(desde || "")) {
        quando = maior(idade, somaDias(desde, d.int));
        if (quando >= ate) quando = maior(idade, somaDias(desde, d.min));
      }
      if (hoje >= ate || quando >= ate) {
        perdeu = perdeu || !!s.emOrdem;
        return;
      }
      // dos 30 aos 59 anos, a tríplice viral é uma dose só
      if (d.id === "scr:1" && hoje >= somaMeses(p.nasc, 360)) linha.dose = "Dose única";
      out.push({ ...linha, quando, ate, grupo: quando <= hoje ? "conferir" : "proximas", vez: primeira });
      primeira = false;
    });
  }
}

function daPeriodica(v, p, hoje, out) {
  const vac = p.vac || {};
  const era = vac[v.id];
  const linha = { id: v.id, nome: v.nome, contra: v.contra, dose: v.dose, repete: true };
  const ult = ultima(era);
  if (tomou(era) || era === "nao") out.push({ ...linha, feita: era === "nao" ? "nao" : ult || "sim", grupo: "feitas", semData: era !== "nao" && !ult });
  if (era === "nao" || (tomou(era) && !ult)) return; // sem o dia da última, não dá para saber a próxima
  let quando = ult ? somaMeses(ult, v.cada) : "";
  if (v.id === "dt" && !ult && YMD.test(vac["dtp:2"] || "")) quando = somaMeses(vac["dtp:2"], v.cada);
  // a criança que toma a da gripe pela primeira vez toma a 2ª dose 30 dias depois
  if (v.id === "gripe" && ult && era.length === 1 && hoje < somaMeses(p.nasc, 72) && diasAte(ult, hoje) > -180) {
    quando = somaDias(ult, 30);
    linha.dose = "2ª dose";
  }
  if (!p.nasc) quando = quando || hoje; // o pet sem a data de nascimento
  else {
    // dentro de uma das idades; a que começa daqui a mais de um ano espera
    const f = v.faixas.map(([a, b]) => [somaMeses(p.nasc, a), somaMeses(p.nasc, b)]).find(([, b]) => (quando || hoje) < b);
    if (!f) return;
    if (!quando || quando < f[0]) quando = f[0];
    if (!ult && v.id !== "dt" && quando > somaMeses(hoje, 12)) return;
    if (!ult && v.id === "dt" && !vac["dtp:2"] && quando > somaMeses(hoje, 12)) return;
  }
  out.push({ ...linha, quando, grupo: quando <= hoje ? "conferir" : "proximas", vez: true });
}

/**
 * As doses de uma pessoa ou de um pet: [{id, nome, contra, dose, idade, grupo, feita, quando, ate, vez}]. grupo: "conferir" (já passou da
 * idade e não está marcada), "proximas" ou "feitas"; vez: a primeira que falta da série, a única que vira aviso.
 */
export function dosesDe(p, hoje) {
  const out = [];
  if (p.pet) {
    if (p.perfil !== "outro") daPeriodica(RAIVA, p, hoje, out);
  } else if (p.nasc) {
    dasSeries(p, hoje, out);
    for (const v of PERIODICAS) daPeriodica(v, p, hoje, out);
  }
  for (const x of p.vacx || []) {
    const linha = { id: x.id, nome: x.nome, contra: "", dose: x.cada ? cadaTexto(x.cada) : "", repete: true, minha: true };
    const ult = ultima(x.datas);
    if (x.datas.length) out.push({ ...linha, feita: ult || "sim", grupo: "feitas", semData: !ult && !!x.cada });
    const quando = x.para || (x.cada && ult ? somaCada(ult, x.cada) : "");
    if (quando) out.push({ ...linha, quando, grupo: quando <= hoje ? "conferir" : "proximas", vez: true });
    else if (!x.datas.length) out.push({ ...linha, quando: hoje, grupo: "conferir", vez: true });
  }
  const ordem = (a, b) => (a.quando || "").localeCompare(b.quando || "") || a.nome.localeCompare(b.nome, "pt-BR");
  const recente = (a, b) => (YMD.test(b.feita) ? b.feita : "").localeCompare(YMD.test(a.feita) ? a.feita : "") || a.nome.localeCompare(b.nome, "pt-BR");
  return [...out.filter((d) => d.grupo === "conferir").sort(ordem), ...out.filter((d) => d.grupo === "proximas").sort(ordem), ...out.filter((d) => d.grupo === "feitas").sort(recente)];
}

/** Já começou a marcar (ou é bebê de até 3 meses, ou pet): só então o que passou da idade vira pendência no Agora e no aviso. */
export const comecou = (p, hoje) => !!p.pet || !!(p.vac && Object.keys(p.vac).length) || !!(p.vacx && p.vacx.length) || (!!p.nasc && hoje < somaMeses(p.nasc, 3));

/** O que pede uma ação: [{quem, pet, doses}], do que passou ou vence em até `dias`. */
export function pendentes(people, hoje, dias = 14) {
  const ate = somaDias(hoje, dias);
  return Object.entries(people || {})
    .filter(([, p]) => comecou(p, hoje) && (!p.pet || p.vac || p.vacx))
    .map(([quem, p]) => ({ quem, pet: !!p.pet, doses: dosesDe(p, hoje).filter((d) => d.vez && d.quando <= ate) }))
    .filter((x) => x.doses.length)
    .sort((a, b) => a.doses[0].quando.localeCompare(b.doses[0].quando) || a.quem.localeCompare(b.quem, "pt-BR"));
}

// ---- os textos
export const dataBR = (d) => `${d.slice(8)}/${d.slice(5, 7)}/${d.slice(0, 4)}`;
/** «aos 15 meses», «aos 4 anos», «ao nascer». */
export const idadeTexto = (m) => (!m ? "ao nascer" : m < 24 ? `aos ${m} meses` : `aos ${Math.floor(m / 12)} anos`);
/** «hoje», «amanhã», «em 5 dias»; o que passou, "". */
export function quandoTexto(dia, hoje) {
  const n = diasAte(dia, hoje);
  return n < 0 ? "" : n === 0 ? "hoje" : n === 1 ? "amanhã" : n <= 14 ? `em ${n}\u00a0dias` : `em ${dataBR(dia)}`;
}
/** «Penta, Rotavírus e mais 2», sem repetir. */
export function nomesDe(doses, max = 3) {
  const l = [...new Set(doses.map((d) => d.nome))];
  return l.length > max ? `${l.slice(0, max - 1).join(", ")} e mais ${l.length - max + 1}` : l.length > 1 ? `${l.slice(0, -1).join(", ")} e ${l[l.length - 1]}` : l[0] || "";
}
/** Embaixo do nome, em Mais › Família: o que falta marcar ou a próxima. */
export function resumoDe(p, hoje) {
  const l = dosesDe(p, hoje);
  const conferir = l.filter((d) => d.grupo === "conferir");
  const prox = l.filter((d) => d.grupo === "proximas");
  if (!p.pet && !p.nasc && !l.length) return "Falta a data de nascimento";
  if (conferir.length) return `${conferir.length} para marcar`;
  if (prox.length) return `Em dia · ${nomesDe(prox.filter((d) => d.quando === prox[0].quando), 2)} ${quandoTexto(prox[0].quando, hoje)}`;
  return l.length ? "Em dia" : "Nenhuma vacina";
}
/** O nome (ou o id) dito pela pessoa ou por outra IA vira a dose que falta; sem achar, null. */
export function acha(doses, dito) {
  const d = foldText(String(dito || "")).trim();
  if (!d) return null;
  const igual = doses.find((x) => x.id === String(dito).trim());
  if (igual) return igual;
  const tem = (x) => foldText(`${x.nome} ${x.contra} ${x.dose}`);
  return doses.find((x) => foldText(x.nome) === d) || doses.find((x) => foldText(`${x.nome} ${x.dose}`) === d) || doses.find((x) => d.split(/[\s,]+/).filter(Boolean).every((w) => tem(x).includes(w))) || null;
}
