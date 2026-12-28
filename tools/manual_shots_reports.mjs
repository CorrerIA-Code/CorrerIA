// Os números dos Gráficos e do Relatório dos três apps em Node, que na demonstração não têm servidor: as contas de verdade de cada app, com uma casa
// inventada. Quem chama é o tools/manual_shots.py; a saída é um JSON: o que cada tela pediria ao servidor.
import { resumoDosDias, somaDias, ymdDe } from "../apps/cronologia/rootfs/app/data/historico.js";
import { cronologiaReportData, rangeFromKey } from "../apps/cronologia/rootfs/app/reports/relatorio.js";
import { occurrenceKey } from "../apps/cronologia/rootfs/app/services/kinds.js";
import { pendencias, reportHtml as resolviaHtml } from "../apps/resolvia/rootfs/app/reports/report.js";
import { tendencias } from "../apps/resolvia/rootfs/app/services/tendencias.js";
import { anotacoes, reportHtml as memoriaHtml } from "../apps/memoria/rootfs/app/reports/report.js";

const DIA = 86400000;
const agora = Date.now();
const hoje = ymdDe(new Date(agora));
const no = (dia, hora) => new Date(`${dia}T${hora}:00`).toISOString();

function cronologia() {
  const casa = [], remedios = [], pessoal = [], checks = {}, entries = [];
  const marca = (cal, ev, dia, hora) => { checks[occurrenceKey(cal, ev)] = { at: new Date(`${dia}T${hora}:00`).getTime() }; };
  const rotinas = [["Lavar a louça", 10, 1], ["Regar as plantas", 5, 2], ["Tirar o lixo", 10, 3], ["Limpar a caixa de areia", 15, 3]];
  for (let k = 45; k >= 0; k--) {
    const dia = somaDias(hoje, -k);
    for (const [nome, hora, quem] of [["Vitamina D", "09:00", "Ana"], ["Ômega 3", "15:00", "Beto"]]) {
      const ev = { uid: `${nome}-${dia}`, start: no(dia, hora), end: no(dia, hora), summary: nome, description: `#remédio\nDose: 1 cápsula\nQuem toma: ${quem}` };
      remedios.push(ev);
      if ((k * 7 + nome.length) % 9 > (k > 20 ? 1 : 0)) marca("calendar.remedios", ev, dia, k % 6 ? hora : "20:00");
    }
    rotinas.forEach(([nome, pontos, cada], i) => {
      if (k % cada) return;
      const quem = (k + i) % 3 ? "Ana" : "Beto";
      const ev = { uid: `${nome}-${dia}`, start: dia, end: somaDias(dia, 1), all_day: true, summary: nome, description: `#rotina\nQuem faz: ${quem}\nPontos: ${pontos}` };
      casa.push(ev);
      if ((k * 5 + i) % 7 > (k > 20 ? 2 : 0) && k) {
        marca("calendar.casa", ev, dia, "18:00");
        entries.push({ key: `x|${dia}|${quem}|${nome}`, at: no(dia, "18:00"), who: quem, points: pontos, title: nome, kind: "rotina" });
      }
    });
    if (k % 7 === 2) pessoal.push({ uid: `p-${dia}`, start: no(dia, "09:00"), end: no(dia, "10:00"), summary: "Pilates", location: "Studio Corpo Leve" });
    if (k % 15 === 4) pessoal.push({ uid: `d-${dia}`, start: no(dia, "15:00"), end: no(dia, "16:00"), summary: "Dentista", location: "Clínica Sorriso" });
  }
  const calendars = [
    { entity_id: "calendar.casa", name: "Casa", color: "turquesa", events: casa },
    { entity_id: "calendar.pessoal", name: "Pessoal", color: "lilas", events: pessoal },
    { entity_id: "calendar.remedios", name: "Remédios", color: "coral", events: remedios },
  ];
  const ontem = somaDias(hoje, -1), desde = somaDias(hoje, -45);
  const dias = resumoDosDias({ calendars, checks, desde, ate: ontem });
  const historico = { versao: 1, desde, fechado: ontem, dias, meses: {} };
  const dados = (periodo) => {
    const r = rangeFromKey(periodo, new Date(agora), {});
    const doPeriodo = calendars.map((c) => ({ ...c, events: c.events.filter((e) => String(e.start).slice(0, 10) >= r.startYmd) }));
    return { ...cronologiaReportData({ calendars: doPeriodo, checks, score: { entries }, scoreOn: true, startYmd: r.startYmd, endYmd: r.endYmd, dias: r.dias, historico, hoje }), periodoLabel: r.label };
  };
  return { "30d": dados("30d"), mes: dados("mes") };
}

function resolvia() {
  const IDS = ["todo.casa", "todo.compras", "todo.tarefas"];
  const dias = {}, feitas = [];
  for (let k = 39; k >= 0; k--) {
    const casa = 9 + Math.round(2 * Math.sin(k / 5)) - (k < 10 ? 2 : 0), atraso = k < 5 ? 1 : k < 12 ? 2 : k < 20 ? 4 : k < 30 ? 3 : 2;
    dias[somaDias(hoje, -k)] = {
      l: { "todo.casa": { p: casa, a: atraso, c: 1 + (k % 2), f: 1 + (k % 3 ? 1 : 0) }, "todo.compras": { p: 4 + (k % 3), a: 0, c: k % 2, f: k % 2 }, "todo.tarefas": { p: 12 + (k % 4), a: 0, c: k % 3 ? 0 : 1, f: k % 4 ? 0 : 1 } },
      q: {},
    };
    feitas.push({ em: agora - k * DIA - 3600000, l: "todo.casa", u: `a${k}`, q: k % 3 ? "Ana" : "Beto" });
    if (k % 3 === 0) feitas.push({ em: agora - k * DIA - 7200000, l: "todo.casa", u: "r", r: "rg1", n: "Regar as plantas da varanda", ok: k % 9 !== 0 });
    if (k % 7 === 0) feitas.push({ em: agora - k * DIA - 5400000, l: "todo.casa", u: "s", r: "rg2", n: "Trocar roupa de cama", ok: true });
  }
  const velhas = (n, passo) => Object.fromEntries(Array.from({ length: n }, (_, i) => [`i${i}`, agora - (i * passo + 1) * DIA]));
  const hist = tendencias({ hist: { inicio: somaDias(hoje, -39), dias, feitas }, idades: { "todo.casa": velhas(9, 6), "todo.compras": velhas(4, 2), "todo.tarefas": velhas(12, 5) }, idadesInicio: agora - 120 * DIA, ids: IDS, now: agora });
  const item = (summary, prazo, mais = {}) => ({ uid: summary, summary, status: "needs_action", ...(prazo === null ? {} : { due: somaDias(hoje, prazo) }), ...mais });
  const lists = [["todo.casa", "Casa", "#ff5a4f"], ["todo.compras", "Lista de compras", "#ff9f43"], ["todo.tarefas", "Lista de tarefas", "#a78bfa"]].map(([id, name, color]) => ({ id, name, color, owner: "", hidden: false, due: true }));
  const items = new Map([
    ["todo.casa", [item("Pagar conta de luz", -2), item("Trocar filtro do ar-condicionado", 0), item("Tirar o lixo", 0), item("Levar o carro na revisão", 3), item("Comprar lâmpadas da varanda", null), item("Trocar o filtro de água", 5), item("Pintar o portão", 40)]],
    ["todo.compras", [item("Leite", null), item("Café", null), item("Detergente", null), item("Sabão em pó", null)]],
    ["todo.tarefas", [item("Renovar o seguro", 12), item("Marcar o oculista", null), item("Separar roupas para doar", null)]],
  ]);
  const rep = pendencias({ lists, items, now: agora, extra: () => ({ repeat: "", points: 0, rooms: [], roomIds: [], equips: [], equipIds: [], external: null, photos: 0 }) });
  rep.tend = hist;
  return { hist, html: resolviaHtml(rep, { tema: "escuro", cor: "#F2C14E", parte: true, itens: false }) };
}

function memoria() {
  const bloco = (id, name, color, category, owner = "") => ({ id, name, color, category, owner, order: Number(id.slice(1)), created: agora - 200 * DIA, slots: [], times: [] });
  const folha = (id, block, k, text) => ({ id, block, text, created: agora - (k + 3) * DIA, updated: agora - k * DIA, times: [] });
  const dados = {
    app: {}, periods: { manha: "05:00", tarde: "12:00", noite: "18:00" },
    categories: [{ id: "c1", name: "Trabalho", color: "azul", order: 1 }, { id: "c2", name: "Pessoal", color: "lilas", order: 2 }],
    blocks: [bloco("b1", "Trabalho", "azul", "c1"), bloco("b2", "Diário", "lilas", "c2", "Ana"), bloco("b3", "Ideias", "ouro", "")],
    pages: [
      folha("p1", "b1", 1, "Reunião das 10h\n- [x] Levar o orçamento\n- [ ] Confirmar o horário com o Beto"), folha("p2", "b1", 2, "Semana\n- [ ] Revisar o contrato\n- [x] Enviar a proposta"),
      folha("p3", "b2", 0, "Hoje\nCaminhada de 40 minutos no parque."), folha("p4", "b2", 9, "Domingo\nAlmoço com a família."),
      folha("p5", "b3", 3, "Bolo de cenoura\n3 cenouras, 4 ovos, 1 xícara de óleo."), folha("p6", "b3", 24, "Ideias para a casa\n- [ ] Prateleira na lavanderia\n- [ ] Luz na varanda"),
    ],
  };
  return { html: memoriaHtml(anotacoes(dados, { now: agora }), { tema: "escuro", cor: "#F2C14E", parte: true }) };
}

process.stdout.write(JSON.stringify({ cronologia: cronologia(), resolvia: resolvia(), memoria: memoria() }));
