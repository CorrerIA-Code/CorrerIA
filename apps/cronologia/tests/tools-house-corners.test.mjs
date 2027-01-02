// Os cantos das ferramentas do CorrerIA sobre os remédios, as rotinas e o placar: o que não foi pedido e não pode mudar, o nome inteiro que ganha do pedaço,
// quem não está no placar, o prêmio certo para entregar e os limites de cada número. Na casa inventada, com o relógio parado.
import { at, addDaysYmd } from "./helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { liveTools } from "./live-tools.mjs";
import { buildDescription } from "../rootfs/app/services/kinds.js";
import { medKey } from "../rootfs/app/ai/medicine-info.js";
import { POINTS_MAX } from "../rootfs/app/helpers/plenty.js";

const NOW = at(2026, 12, 2, 14);
const TODAY = "2026-12-02";
const day = (n) => addDaysYmd(TODAY, n);
beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW.getTime() }));
afterEach(() => mock.timers.reset());

const casa = (o = {}) => liveTools({ now: () => new Date(), ...o });
const put = (h, summary, k, n = 0, more = {}) => {
  h.criar({ summary, start: day(n), end: day(n + 1), description: k ? buildDescription(k) : "", ...more });
  return h.chave(h.vez(summary));
};
const med = (who, dose = "1 comprimido") => ({ kind: "remedio", dose, who });
const DAILY = { rrule: "FREQ=DAILY" };
const refuses = (p, re) => assert.rejects(p, (e) => e.status === 400 && re.test(e.message));

describe("os remédios", () => {
  it("o nome inteiro ganha dos que só o têm no meio", async () => {
    const h = casa();
    put(h, "Cálcio com vitamina D", med("Ana"), 0, DAILY);
    put(h, "Cálcio", med("Ana"), 0, DAILY);
    assert.match(await h.ask("remedio_em_casa", { remedio: "calcio", tem: 10 }), /^Gravado\. Cálcio \(Ana\): 10 comprimidos/);
    assert.deepEqual(Object.keys(h.store.data.estoque), [medKey("Cálcio", "Ana")]);
  });
  it("a viagem de ida e volta no mesmo dia, com até 30 dias de reserva; 31, não", async () => {
    const h = casa({ app: { mala_on: true } });
    put(h, "Cálcio", med("Ana"), 0, DAILY);
    const r = await h.ask("remedios_da_viagem", { de: day(3), ate: day(3), reserva: 30 });
    assert.deepEqual([r.saida, r.volta, r.dias, r.pessoas[0].remedios[0].leve], [day(3), day(3), 1, "1 comprimido, e 30 de reserva"]);
    await refuses(h.ask("remedios_da_viagem", { de: day(3), ate: day(3), reserva: 31 }), /0 a 30/);
    await refuses(h.ask("remedios_da_viagem", { de: day(3), ate: day(2) }), /antes da saída/);
  });
  it("as informações médicas dizem de quem são e a idade, e só o que há; o aviso da dose, só quando ela não confere", async () => {
    const h = casa({ app: { people: { Ana: { nasc: "1990-05-10" } } } });
    const info = (more) => ({ nome: "Cálcio", quem: "Ana", resumo: "Para os ossos", como_tomar: [], efeitos_colaterais: [], cuidados: ["Com água"], interacoes: [], aviso_dose: "Dose alta", em: "2026-11-01T10:00:00.000Z", ...more });
    const read = async (more) => (h.store.setMedInfo(medKey("Cálcio", "Ana"), info(more)), (await h.ask("informacoes_medicas", {})).remedios[0]);
    const base = { remedio: "Cálcio", quem: "Ana", idade: "36 anos", resumo: "Para os ossos", cuidados: ["Com água"], confere: true, atualizado_em: "2026-11-01" };
    assert.deepEqual(await read({ confere: true }), base);
    assert.deepEqual(await read({ confere: false }), { ...base, confere: false, aviso_dose: "Dose alta" });
  });
  it("os de vez em quando, só os de quem vai", async () => {
    const h = casa({ app: { mala_on: true } });
    put(h, "Dor de cabeça", med("Ana"), -10);
    put(h, "Enjoo", med("Beto"), -10);
    const loose = async (pessoas) => ((await h.ask("remedios_da_viagem", { de: day(3), ate: day(5), ...(pessoas ? { pessoas } : {}) })).de_vez_em_quando || []).map((x) => x.remedio);
    assert.deepEqual([await loose(["Ana"]), await loose(["Beto"]), await loose()], [["Dor de cabeça"], ["Enjoo"], ["Dor de cabeça", "Enjoo"]]);
  });
});

describe("as rotinas", () => {
  it("a diarista não vem, mas a guia vence: a guia aparece", async () => {
    const h = casa({ app: { diarista: { on: true } } });
    h.home.index = { diarista: { visita: null, guia: { mes: "novembro", vence: "2026-12-18" } } };
    assert.deepEqual(await h.ask("diarista"), { guia_do_esocial: { mes: "novembro", vence: "2026-12-18" } });
    h.home.index = { diarista: { visita: null, guia: null } };
    assert.match(await h.ask("diarista"), /^Nenhum compromisso «Diarista»/);
  });
  it("feito por quem não está no placar: com pontos, pergunta quem foi, também na manutenção e com 1 ponto; sem pontos, marca", async () => {
    const h = casa();
    for (const k of [{ kind: "manutencao", every: { n: 6, unit: "meses" }, points: 5 }, { kind: "rotina", points: 1 }]) {
      const id = put(h, `Com pontos, ${k.kind}`, k);
      await refuses(h.ask("marcar_feito", { id, quem: "Davi" }), /Davi não está no placar/);
    }
    const id = put(h, "Sem pontos", { kind: "rotina", points: 0 });
    await h.ask("marcar_feito", { id, quem: "Davi" });
    assert.equal(h.store.data.checks[id].by, "Davi");
  });
  it("a pulada leva o nome de quem pediu, e não o da IA", async () => {
    const h = casa();
    const id = put(h, "Louça", { kind: "rotina", points: 5 });
    await h.ask("pular", { id });
    assert.deepEqual([h.store.data.checks[id].by, h.store.data.checks[id].skipped], ["Ana", true]);
  });
  it("a conta do GerencIA vai para hoje, e a outra que já era para hoje continua", async () => {
    const contas = [{ id: "luz", descricao: "Luz", valor: 100, vencimento: day(5) }, { id: "agua", descricao: "Água", valor: 50, vencimento: day(6) }];
    const h = casa({ app: { gerencia_on: true, pagar_em: { agua: TODAY, gas: day(-1) } }, gerencia: { ligado: true, contas } });
    assert.equal(await h.ask("mudar_dia", { id: "gerencia|luz", para: "hoje" }), "Luz: a pagar em 02/12/2026 (vence 07/12/2026).");
    assert.deepEqual(h.store.data.app.pagar_em, { agua: TODAY, luz: TODAY });
    await refuses(h.ask("mudar_dia", { id: "gerencia|luz", para: day(-1) }), /hoje em diante/);
  });
});

describe("as opções das recompensas", () => {
  const FULL = { enabled: true, participants: ["Ana", "Beto"], period: "mes", anchor: "2026-11-01", notify: false, manual: true, remind: "20:00", remind_to: ["Ana"], mesada: { on: true, pessoas: { Ana: { fixo: 10, ponto: 0.5 } } } };
  it("mudar uma só não mexe nas outras", async () => {
    const h = casa({ app: { score: FULL } });
    const before = structuredClone(h.store.data.app.score);
    await h.ask("recompensas", { pontuar_a_mao: false });
    assert.deepEqual(h.store.data.app.score, { ...before, manual: false });
    const on = casa({ app: { score: { ...FULL, notify: true } } });
    await on.ask("recompensas", { pontuar_a_mao: false });
    assert.equal(on.store.data.app.score.notify, true);
  });
  it("um pet não entra no placar", async () => {
    const h = casa({ people: ["Ana", "Beto", "Rex"], app: { people: { Rex: { pet: true } } } });
    await refuses(h.ask("recompensas", { participantes: ["Ana", "Rex"] }), /Rex/);
  });
  it("a mesada só por ponto, com o valor por período zerado", async () => {
    const h = casa({ app: { gerencia_on: true }, gerencia: { ligado: true, contas: [], cofrinhos: [] } });
    h.home.mesada.cofrinhos = () => [];
    await h.ask("recompensas", { valores: [{ pessoa: "Ana", por_periodo: 0, por_ponto: 0.5 }] });
    assert.deepEqual(h.store.data.app.score.mesada, { on: true, pessoas: { Ana: { fixo: 0, ponto: 0.5 } } });
    await refuses(h.ask("recompensas", { valores: [{ pessoa: "Ana", por_ponto: -1 }] }), /de zero para cima/);
  });
});

describe("o placar", () => {
  const period = (start, end, more) => ({ key: start, start, end, totals: { Ana: 5, Beto: 3 }, winner: "Ana", reward: "Cinema", delivered: false, ...more });
  const with3 = () => {
    const h = casa();
    h.store.data.score.history = [
      period("2026-11-23", "2026-11-30", { winner: null, totals: { Ana: 5, Beto: 5 } }),
      period("2026-11-16", "2026-11-23", { delivered: true }),
      period("2026-11-09", "2026-11-16", { winner: "Beto", reward: "Pizza" }),
      period("2026-11-02", "2026-11-09", { reward: "" }),
    ];
    return h;
  };
  it("o prêmio que espera a entrega não é o do empate, nem o já entregue, nem o de um período sem prêmio", async () => {
    const h = with3();
    assert.match(await h.ask("premio_entregue"), /^Entregue: o prêmio de Beto \(Pizza\), do período de 09\/11\/2026 a 15\/11\/2026\.$/);
    await refuses(h.ask("premio_entregue"), /Nenhum prêmio esperando/);
  });
  it("o período de um dia: o último dia é dele, e o dia em que ele acaba já é do outro", async () => {
    const h = with3();
    assert.match(await h.ask("premio_entregue", { periodo: "2026-11-15" }), /de Beto/);
    assert.match(await h.ask("premio_entregue", { periodo: "2026-11-16" }), /de Ana/);
    await refuses(h.ask("premio_entregue", { periodo: "2026-11-30" }), /Nenhum período fechado/);
  });
  it("os anteriores: até 104, e o total só quando há mais do que os mostrados", async () => {
    const h = with3();
    const of = async (anteriores) => {
      const r = await h.ask("placar", { anteriores });
      return [r.anteriores.length, r.anteriores_total];
    };
    assert.deepEqual([await of(3), await of(4), await of(104)], [[3, 4], [4, undefined], [4, undefined]]);
    await refuses(h.ask("placar", { anteriores: 105 }), /de 1 a 104/);
  });
  it("os pontos e os deméritos vão até o máximo, e nada além", async () => {
    const h = casa();
    await h.ask("dar_pontos", { quem: "Ana", pontos: POINTS_MAX, motivo: "Pintou a casa" });
    await h.ask("demeritos", { acao: "novo", nome: "Quebrou a TV", pontos: POINTS_MAX });
    assert.deepEqual([h.store.data.score.entries[0].points, h.store.data.app.demerits[0].points], [POINTS_MAX, POINTS_MAX]);
    await refuses(h.ask("dar_pontos", { quem: "Ana", pontos: POINTS_MAX + 1, motivo: "x" }), /pontos/);
    await refuses(h.ask("demeritos", { acao: "novo", nome: "Outro", pontos: POINTS_MAX + 1 }), /pontos/);
  });
});
