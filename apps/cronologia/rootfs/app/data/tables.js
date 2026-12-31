// O que o CronologIA guarda no banco (/data/cronologia.db, shared/database.js) e como cada coisa aparece num programa de banco de dados. Os eventos não
// estão aqui: eles ficam nos calendários do Home Assistant. Fora do banco ficam as chaves e quem abre (*.key, segredos.json, acesso.json), o que é
// da ligação com os outros apps e com os celulares (correria-uso.json, tela.txt, recados.json, lembretes.json), o que se refaz sozinho
// (feriados.json), os anexos com o índice deles (anexos/, que troca de lugar inteira e vai nas Versões anteriores), as Versões anteriores e o
// voltou.json (que conta do próprio banco).
import { Database, columns } from "../shared/database.js";
import { KINDS as DOCUMENTOS } from "../services/document-rules.js";
import { toRead } from "../services/vaccine-rules.js";
import { VERSION } from "../helpers/version.js";

const noNothing = (v) => !v || (typeof v === "object" && Object.values(v).every(noNothing));
// o que o app anota sozinho, só de ler os calendários e as listas
const AUTO = new Set(["version", "abertas", "sent", "mirror", "ids", "kind_cals", "longe", "trocas", "caminho", "uma_vez", "gente", "medidas_cel"]);
/** A casa em que ninguém mexeu: sem nenhuma marcação e com os ajustes como nasceram (o aviso dos remédios desligado; server.js). */
export const untouched = ({ app, score, ...rest }) => {
  const { de_antes: fromBefore, alerts: alertList, ...settings } = app || {};
  const { current, ...scoreboard } = score || {};
  return noNothing(settings) && (!alertList || (!alertList.meds && (alertList.late ?? 30) === 30 && noNothing(alertList.caregivers))) && noNothing(scoreboard) && Object.entries(rest).every(([k, v]) => AUTO.has(k) || noNothing(v));
};

const DOCS = {
  dados: {
    arquivo: "cronologia.json",
    principal: true,
    listas: { carros: "carros", carros_saidos: "carros_que_sairam" },
    // {a chave: valor}; a de um evento é «calendário|id do evento», com o começo da vez no fim quando é só dela
    mapas: {
      calendars: "calendarios", checks: "marcacoes", parts: "feitas_em_parte", sent: "avisos_mandados", mirror: "levadas_ao_resolvia", longe: "dias_mais_longe", med_info: "sobre_os_remedios", estoque: "remedios_em_casa",
      vez: "revezam", avisar: "avisar_antes", sair: "chegar_antes", etiquetas: "etiquetas", aparelhos: "aparelhos", contagens: "contagens", folhas: "como_se_faz", malas: "malas", medidas: "medidas", carros_dia: "manutencoes_dos_carros",
    },
    nova: untouched,
  },
  apagados: { arquivo: "apagados.json", listas: { itens: "apagados" } },
  historico: { arquivo: "historico.json", mapas: { dias: "dias", meses: "meses" } },
  antigas: { arquivo: "antigas.json", mapas: { marcas: "marcacoes_antigas", extrato: "extrato_antigo", pontos: "pontos_antigos" } }, // por mês: data/old-records.js
  voos: { arquivo: "voos.json", listas: { voos: "voos" } },
  uso_ia: { arquivo: "uso_ia.json", listas: { ultimas: "uso_ia_pedidos" }, mapas: { dias: "uso_ia_dias" } },
};

const field = (c, src = "dados") => `json_extract(${src}, '${c}')`;
const x = (c) => field(c, "x.value");
/** Milésimos desde 1970 -> AAAA-MM-DD HH:MM:SS, na hora de quem abre. */
const when = (v) => `strftime('%Y-%m-%d %H:%M:%S', ${v} / 1000, 'unixepoch', 'localtime')`;
/** O mesmo, de 2026-12-25T11:00:00.000Z. */
const onTheSpot = (v) => `strftime('%Y-%m-%d %H:%M:%S', ${v}, 'localtime')`;
const yes = (v) => `coalesce(${v}, 0)`;
/** O dia, ou o dia e a hora, de um evento: 2026-12-25, 2026-12-25T08:00:00-03:00 ou 20261225T080000. */
const dayTime = (v) => `CASE WHEN ${v} GLOB '????-??-??*' THEN replace(substr(${v}, 1, 16), 'T', ' ') WHEN ${v} GLOB '????????T????*' THEN
    substr(${v}, 1, 4) || '-' || substr(${v}, 5, 2) || '-' || substr(${v}, 7, 2) || ' ' || substr(${v}, 10, 2) || ':' || substr(${v}, 12, 2)
    WHEN ${v} GLOB '????????' THEN substr(${v}, 1, 4) || '-' || substr(${v}, 5, 2) || '-' || substr(${v}, 7, 2) END`;
const untilTheBar = (v) => `substr(${v}, 1, instr(${v} || '|', '|') - 1)`;
const afterSlash = (v) => `substr(${v}, instr(${v} || '|', '|') + 1)`;
/** O último pedaço da chave de uma marcação: o começo da vez dela. */
const keyEnd = (v) => `substr(${v}, length(rtrim(${v}, replace(${v}, '|', ''))) + 1)`;
/** O nome que a casa deu ao calendário ou, sem ele, o id dele. */
const nameOfCal = (id) => `coalesce((SELECT json_extract(c.dados, '$.name') FROM calendarios c WHERE c.id = ${id}), ${id})`;
const rows = (c, src) => `(SELECT group_concat(y.value, char(10)) FROM json_each(${src}, '${c}') y)`;
/** Uma linha por item de uma parte dos dados que não tem tabela (o placar, as pessoas, os preparativos). */
const fromGeneral = (key, path) => `FROM geral JOIN json_each(geral.dados, '${path}') x WHERE geral.doc = 'dados' AND geral.chave = '${key}'`;
const itemList = (fields) => fields.map(([name, v]) => `${v} AS "${name}"`).join(", ");
const text = (s) => `'${s.replaceAll("'", "''")}'`;
const nameOf = (v, pairs) => `CASE ${v} ${pairs.map(([id, name]) => `WHEN ${text(id)} THEN ${text(name)}`).join(" ")} ELSE ${v} END`;

// o nome de cada marcação que deu pontos (o calendário é que tem os nomes; a dose de um remédio fica sem ele); o CAST deixa o SQLite
// achar pela chave (sem ele, uma casa com um ano de pontos esperava 4 segundos)
const NAMES = `WITH nomes AS MATERIALIZED (SELECT CAST(${x("$.key")} AS TEXT) AS chave, max(${x("$.title")}) AS nome ${fromGeneral("score", "$.entries")} GROUP BY 1)`;
const OF_DAY = [
  ["esperadas", x("$.e")],
  ["feitas", x("$.f")],
  ["doses_na_hora", x("$.d.t")],
  ["doses_atrasadas", x("$.d.a")],
  ["minutos_de_atraso", x("$.d.min")],
  ["doses_sem_marcar", x("$.d.p")],
];

const VIEW_MODES = {
  v_calendarios: columns("calendarios", [["id", "id"], ["nome", "$.name"], ["cor", "$.color"], ["escondido", yes(field("$.hidden"))]]),
  v_marcacoes: `${NAMES} SELECT ${itemList([
    ["marcado_em", onTheSpot(field("$.at", "m.dados"))],
    ["o_que", `coalesce(${field("$.moved.summary", "m.dados")}, n.nome, ${untilTheBar(field("$.tirou.chave", "m.dados"))})`],
    ["calendario", nameOfCal(untilTheBar("m.id"))],
    ["para_quando", dayTime(keyEnd("m.id"))],
    ["tipo", field("$.kind", "m.dados")],
    ["quem", field("$.by", "m.dados")],
    ["pulada", yes(field("$.skipped", "m.dados"))],
    ["quanto", `coalesce(${field("$.part.frac", "m.dados")}, ${field("$.frac", "m.dados")}, 1)`],
  ])} FROM marcacoes m LEFT JOIN nomes n ON n.chave = m.id ORDER BY m.ordem`,
  // as de mais de uns 4 meses, que o app só abre quando alguém pede
  v_marcacoes_antigas: `SELECT ${itemList([
    ["marcado_em", onTheSpot(x("$.at"))],
    ["o_que", `coalesce(${x("$.moved.summary")}, ${untilTheBar(x("$.tirou.chave"))})`],
    ["calendario", nameOfCal(untilTheBar("x.key"))],
    ["para_quando", dayTime(keyEnd("x.key"))],
    ["tipo", x("$.kind")],
    ["quem", x("$.by")],
    ["pulada", yes(x("$.skipped"))],
  ])} FROM marcacoes_antigas m JOIN json_each(m.dados) x ORDER BY m.id, marcado_em`,
  v_feitas_em_parte: `${NAMES} SELECT ${itemList([
    ["o_que", `(SELECT n.nome FROM nomes n WHERE n.chave = ${x("$.entry")})`],
    ["quanto", x("$.frac")],
    ["quem", x("$.by")],
    ["pontos", x("$.points")],
    ["feita_em", onTheSpot(x("$.at"))],
  ])} FROM feitas_em_parte p JOIN json_each(p.dados, '$.list') x ORDER BY p.ordem, x.key`,
  v_pontos: `SELECT ${itemList([["quando", onTheSpot(x("$.at"))], ["quem", x("$.who")], ["pontos", x("$.points")], ["o_que", x("$.title")], ["tipo", x("$.kind")]])} ${fromGeneral("score", "$.entries")} ORDER BY x.key`,
  v_extrato: `SELECT ${itemList([["quando", onTheSpot(x("$.at"))], ["o_que_houve", x("$.type")], ["quem", x("$.who")], ["pontos", x("$.points")], ["o_que", x("$.title")], ["de_quem_era", x("$.from")], ["anotado_por", x("$.by")], ["por_onde", x("$.via")]])}
    ${fromGeneral("score", "$.log")} ORDER BY x.key`,
  v_extrato_antigo: `SELECT ${itemList([["quando", onTheSpot(x("$.at"))], ["o_que_houve", x("$.type")], ["quem", x("$.who")], ["pontos", x("$.points")], ["o_que", x("$.title")], ["de_quem_era", x("$.from")], ["anotado_por", x("$.by")], ["por_onde", x("$.via")]])}
    FROM extrato_antigo m JOIN json_each(m.dados) x ORDER BY m.id, x.key`,
  v_placares: `SELECT ${itemList([["de", x("$.start")], ["ate", x("$.end")], ["pessoa", "p.key"], ["pontos", "p.value"], ["venceu", `p.key = coalesce(${x("$.winner")}, '')`], ["premio", x("$.reward")], ["entregue", yes(x("$.delivered"))]])}
    FROM geral JOIN json_each(geral.dados, '$.history') x JOIN json_each(x.value, '$.totals') p WHERE geral.doc = 'dados' AND geral.chave = 'score' ORDER BY x.key, p.value DESC`,
  v_remedios_em_casa: columns("remedios_em_casa", [["remedio", "$.nome"], ["pessoa", "$.quem"], ["tem", "$.tem"], ["sai_por_dose", "$.sai"], ["contado_em", onTheSpot(field("$.em"))]]),
  v_sobre_os_remedios: columns("sobre_os_remedios", [
    ["remedio", "$.nome"],
    ["pessoa", "$.quem"],
    ["para_que_serve", "$.resumo"],
    ["como_tomar", rows("$.como_tomar", "sobre_os_remedios.dados")],
    ["efeitos_colaterais", rows("$.efeitos_colaterais", "sobre_os_remedios.dados")],
    ["cuidados", rows("$.cuidados", "sobre_os_remedios.dados")],
    ["nao_misturar", rows("$.interacoes", "sobre_os_remedios.dados")],
    ["guardado_em", onTheSpot(field("$.em"))],
  ]),
  v_medidas: `SELECT ${itemList([["pessoa", "t.id"], ["quando", onTheSpot(x("$.em"))], ["tipo", x("$.t")], ["valor", x("$.v")], ["minima", x("$.w")], ["do_celular", `coalesce(${x("$.de")}, '') = 'cel'`]])} FROM medidas t JOIN json_each(t.dados) x ORDER BY t.ordem, x.key`,
  v_pessoas: `SELECT ${itemList([["nome", "x.key"], ["pet", yes(x("$.pet"))], ["nascimento", x("$.nasc")], ["quem_cuida", x("$.care")], ["alergias", `(SELECT group_concat(y.value, ', ') FROM json_each(x.value, '$.alergias') y)`], ["outras_alergias", x("$.alergia_outra")]])}
    ${fromGeneral("app", "$.people")} ORDER BY x.id`,
  v_vacinas: `SELECT p.key AS "pessoa", ${nameOf("x.key", toRead())} AS "vacina", ${nameOf("coalesce(d.value, x.value)", [["sim", "tomada, sem o dia"], ["nao", "não precisa"]])} AS "quando"
    FROM geral JOIN json_each(geral.dados, '$.people') p JOIN json_each(p.value, '$.vac') x LEFT JOIN json_each(CASE x.type WHEN 'array' THEN x.value ELSE '[]' END) d WHERE geral.doc = 'dados' AND geral.chave = 'app'
    UNION ALL SELECT p.key, ${x("$.nome")}, ${nameOf("d.value", [["sim", "tomada, sem o dia"]])}
    FROM geral JOIN json_each(geral.dados, '$.people') p JOIN json_each(p.value, '$.vacx') x LEFT JOIN json_each(x.value, '$.datas') d WHERE geral.doc = 'dados' AND geral.chave = 'app' ORDER BY 1, 2, 3`,
  v_documentos: `SELECT p.key AS "pessoa", coalesce(${x("$.nome")}, ${nameOf(x("$.t"), Object.entries(DOCUMENTOS).map(([id, t]) => [id, t.nome]))}) AS "documento", nullif(${x("$.vence")}, '') AS "vence"
    FROM geral JOIN json_each(geral.dados, '$.people') p JOIN json_each(p.value, '$.docs') x WHERE geral.doc = 'dados' AND geral.chave = 'app' ORDER BY 1, 3`,
  v_carros: columns("carros", [["carro", "$.nome"], ["km_por_mes", "$.por_mes"], ["km", "$.leituras[#-1].km"], ["lido_em", "$.leituras[#-1].em"]]),
  v_carros_km: `SELECT ${itemList([["carro", field("$.nome", "t.dados")], ["dia", x("$.em")], ["km", x("$.km")]])} FROM carros t JOIN json_each(t.dados, '$.leituras') x ORDER BY t.ordem, x.key`,
  v_contagens: columns("contagens", [["compromisso", "$.nome"], ["dia", "$.data"], ["calendario", nameOfCal(untilTheBar("contagens.id"))]]),
  v_revezam: columns("revezam", [["rotina", "$.rotina"], ["de_quem_e_a_vez", "$.nome"], ["desde", onTheSpot(field("$.em"))]]),
  v_preparativos: `SELECT ${itemList([["compromisso", field("$.nome", "e.value")], ["dia", field("$.data", "e.value")], ["tarefa", x("$.nome")], ["prazo", x("$.prazo")], ["feita", yes(x("$.feita"))]])}
    FROM geral JOIN json_each(geral.dados, '$.feitos') e JOIN json_each(e.value, '$.tarefas') x WHERE geral.doc = 'dados' AND geral.chave = 'preparos' ORDER BY 2, 1, x.key`,
  v_malas: `SELECT ${itemList([["saida", field("$.de", "t.dados")], ["volta", field("$.ate", "t.dados")], ["remedio", untilTheBar("x.key")], ["pessoa", afterSlash("x.key")], ["na_mala", "x.value"]])} FROM malas t JOIN json_each(t.dados, '$.na') x ORDER BY 1, 4, 3`,
  v_levadas_ao_resolvia: columns("levadas_ao_resolvia", [["tarefa", "$.written.summary"], ["tipo", "$.type"], ["prazo", "$.written.dueKey"], ["lista", "$.list"]]),
  v_dias: `SELECT t.id AS "dia", ${nameOfCal("x.key")} AS "calendario", ${itemList(OF_DAY)} FROM dias t JOIN json_each(t.dados) x ORDER BY 1, 2`,
  v_dias_das_pessoas: `SELECT ${itemList([["dia", "t.id"], ["calendario", nameOfCal("c.key")], ["pessoa", "x.key"], ["rotinas", x("$.r")], ["manutencoes", x("$.m")]])} FROM dias t JOIN json_each(t.dados) c JOIN json_each(c.value, '$.pes') x ORDER BY 1, 2, 3`,
  v_meses: `SELECT t.id AS "mes", ${nameOfCal("x.key")} AS "calendario", ${itemList(OF_DAY)} FROM meses t JOIN json_each(t.dados) x ORDER BY 1, 2`,
  v_apagados: columns("apagados", [
    ["calendario", "$.nome"],
    ["evento", "$.series[0].summary"],
    ["comeca", dayTime(field("$.series[0].start"))],
    ["repete", `${field("$.series[0].rrule")} > ''`],
    ["local", "$.series[0].location"],
    ["observacoes", "$.series[0].description"],
    ["apagado_em", when(field("$.em"))],
  ]),
  v_voos: columns("voos", [
    ["voo", "$.codigo"],
    ["dia", "$.data"],
    ["observacao", "$.nota"],
    ["situacao", "$.status.situacao_txt"],
    ["de", "$.status.origem"],
    ["para", "$.status.destino"],
    ["partida", `coalesce(nullif(${field("$.status.partida_real")}, ''), nullif(${field("$.status.partida_est")}, ''), ${field("$.status.partida_prev")})`],
    ["chegada", `coalesce(nullif(${field("$.status.chegada_real")}, ''), nullif(${field("$.status.chegada_est")}, ''), ${field("$.status.chegada_prev")})`],
    ["atraso_minutos", "$.status.atraso_min"],
  ]),
  v_uso_ia: columns("uso_ia_dias", [
    ["dia", "id"],
    ["pedidos", "$.chamadas"],
    ["tokens", "$.tokens"],
    ["segundos", "$.segundos"],
    ["erros", "$.erros"],
    ["sem_limite", "$.cota"],
    ["custo_dolar", "$.custo_usd"],
  ]),
  v_uso_ia_pedidos: columns("uso_ia_pedidos", [
    ["quando", onTheSpot("json_extract(dados, '$.quando')")],
    ["pedido", "$.tipo"],
    ["ia", "$.ia"],
    ["resultado", "$.resultado"],
    ["segundos", "$.segundos"],
    ["tokens", "$.tokens"],
    ["fotos", "$.imagens"],
    ["custo_dolar", "$.custo_usd"],
  ]),
};

/** O banco desta pasta de dados. perdeu(texto): os dados que ficaram de fora quando havia dois (uma versão antiga do app no meio). */
export const appDatabase = (folder, log, lost) => new Database({ pasta: folder, app: "cronologia", docs: DOCS, visoes: VIEW_MODES, versao: VERSION, log, perdeu: lost });
