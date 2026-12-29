// O que o CronologIA guarda no banco (/data/cronologia.db, shared/database.js) e como cada coisa aparece num programa de banco de dados. Os eventos não
// estão aqui: eles ficam nos calendários do Home Assistant. Fora do banco ficam as chaves e quem abre (*.key, segredos.json, acesso.json), o que é
// da ligação com os outros apps e com os celulares (correria-uso.json, tela.txt, recados.json, lembretes.json), o que se refaz sozinho
// (feriados.json), os anexos com o índice deles (anexos/, que troca de lugar inteira e vai nas Versões anteriores), as Versões anteriores e o
// voltou.json (que conta do próprio banco).
import { Banco, colunas } from "../shared/database.js";
import { TIPOS as DOCUMENTOS } from "../services/document-rules.js";
import { paraLer } from "../services/vaccine-rules.js";
import { VERSION } from "../helpers/version.js";

const semNada = (v) => !v || (typeof v === "object" && Object.values(v).every(semNada));
// o que o app anota sozinho, só de ler os calendários e as listas
const SOZINHO = new Set(["version", "sent", "mirror", "ids", "kind_cals", "longe", "trocas", "caminho", "uma_vez", "gente", "medidas_cel"]);
/** A casa em que ninguém mexeu: sem nenhuma marcação e com os ajustes como nasceram (o aviso dos remédios desligado; server.js). */
export const intocada = ({ app, score, ...resto }) => {
  const { de_antes, alerts, ...ajustes } = app || {};
  const { current, ...placar } = score || {};
  return semNada(ajustes) && (!alerts || (!alerts.meds && (alerts.late ?? 30) === 30 && semNada(alerts.caregivers))) && semNada(placar) && Object.entries(resto).every(([k, v]) => SOZINHO.has(k) || semNada(v));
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
    nova: intocada,
  },
  apagados: { arquivo: "apagados.json", listas: { itens: "apagados" } },
  historico: { arquivo: "historico.json", mapas: { dias: "dias", meses: "meses" } },
  voos: { arquivo: "voos.json", listas: { voos: "voos" } },
  uso_ia: { arquivo: "uso_ia.json", listas: { ultimas: "uso_ia_pedidos" }, mapas: { dias: "uso_ia_dias" } },
};

const campo = (c, de = "dados") => `json_extract(${de}, '${c}')`;
const x = (c) => campo(c, "x.value");
/** Milésimos desde 1970 -> AAAA-MM-DD HH:MM:SS, na hora de quem abre. */
const quando = (v) => `strftime('%Y-%m-%d %H:%M:%S', ${v} / 1000, 'unixepoch', 'localtime')`;
/** O mesmo, de 2026-12-25T11:00:00.000Z. */
const naHora = (v) => `strftime('%Y-%m-%d %H:%M:%S', ${v}, 'localtime')`;
const sim = (v) => `coalesce(${v}, 0)`;
/** O dia, ou o dia e a hora, de um evento: 2026-12-25, 2026-12-25T08:00:00-03:00 ou 20261225T080000. */
const diaHora = (v) => `CASE WHEN ${v} GLOB '????-??-??*' THEN replace(substr(${v}, 1, 16), 'T', ' ') WHEN ${v} GLOB '????????T????*' THEN
    substr(${v}, 1, 4) || '-' || substr(${v}, 5, 2) || '-' || substr(${v}, 7, 2) || ' ' || substr(${v}, 10, 2) || ':' || substr(${v}, 12, 2)
    WHEN ${v} GLOB '????????' THEN substr(${v}, 1, 4) || '-' || substr(${v}, 5, 2) || '-' || substr(${v}, 7, 2) END`;
const ateABarra = (v) => `substr(${v}, 1, instr(${v} || '|', '|') - 1)`;
const depoisDaBarra = (v) => `substr(${v}, instr(${v} || '|', '|') + 1)`;
/** O último pedaço da chave de uma marcação: o começo da vez dela. */
const fimDaChave = (v) => `substr(${v}, length(rtrim(${v}, replace(${v}, '|', ''))) + 1)`;
/** O nome que a casa deu ao calendário ou, sem ele, o id dele. */
const nomeDoCal = (id) => `coalesce((SELECT json_extract(c.dados, '$.name') FROM calendarios c WHERE c.id = ${id}), ${id})`;
const linhas = (c, de) => `(SELECT group_concat(y.value, char(10)) FROM json_each(${de}, '${c}') y)`;
/** Uma linha por item de uma parte dos dados que não tem tabela (o placar, as pessoas, os preparativos). */
const daGeral = (chave, caminho) => `FROM geral JOIN json_each(geral.dados, '${caminho}') x WHERE geral.doc = 'dados' AND geral.chave = '${chave}'`;
const lista = (campos) => campos.map(([nome, v]) => `${v} AS "${nome}"`).join(", ");
const texto = (s) => `'${s.replaceAll("'", "''")}'`;
const nomeDe = (v, pares) => `CASE ${v} ${pares.map(([id, nome]) => `WHEN ${texto(id)} THEN ${texto(nome)}`).join(" ")} ELSE ${v} END`;

// o nome de cada marcação que deu pontos (o calendário é que tem os nomes; a dose de um remédio fica sem ele); o CAST deixa o SQLite
// achar pela chave (sem ele, uma casa com um ano de pontos esperava 4 segundos)
const NOMES = `WITH nomes AS MATERIALIZED (SELECT CAST(${x("$.key")} AS TEXT) AS chave, max(${x("$.title")}) AS nome ${daGeral("score", "$.entries")} GROUP BY 1)`;
const DO_DIA = [
  ["esperadas", x("$.e")],
  ["feitas", x("$.f")],
  ["doses_na_hora", x("$.d.t")],
  ["doses_atrasadas", x("$.d.a")],
  ["minutos_de_atraso", x("$.d.min")],
  ["doses_sem_marcar", x("$.d.p")],
];

const VISOES = {
  v_calendarios: colunas("calendarios", [["id", "id"], ["nome", "$.name"], ["cor", "$.color"], ["escondido", sim(campo("$.hidden"))]]),
  v_marcacoes: `${NOMES} SELECT ${lista([
    ["marcado_em", naHora(campo("$.at", "m.dados"))],
    ["o_que", `coalesce(${campo("$.moved.summary", "m.dados")}, n.nome, ${ateABarra(campo("$.tirou.chave", "m.dados"))})`],
    ["calendario", nomeDoCal(ateABarra("m.id"))],
    ["para_quando", diaHora(fimDaChave("m.id"))],
    ["tipo", campo("$.kind", "m.dados")],
    ["quem", campo("$.by", "m.dados")],
    ["pulada", sim(campo("$.skipped", "m.dados"))],
    ["quanto", `coalesce(${campo("$.part.frac", "m.dados")}, ${campo("$.frac", "m.dados")}, 1)`],
  ])} FROM marcacoes m LEFT JOIN nomes n ON n.chave = m.id ORDER BY m.ordem`,
  v_feitas_em_parte: `${NOMES} SELECT ${lista([
    ["o_que", `(SELECT n.nome FROM nomes n WHERE n.chave = ${x("$.entry")})`],
    ["quanto", x("$.frac")],
    ["quem", x("$.by")],
    ["pontos", x("$.points")],
    ["feita_em", naHora(x("$.at"))],
  ])} FROM feitas_em_parte p JOIN json_each(p.dados, '$.list') x ORDER BY p.ordem, x.key`,
  v_pontos: `SELECT ${lista([["quando", naHora(x("$.at"))], ["quem", x("$.who")], ["pontos", x("$.points")], ["o_que", x("$.title")], ["tipo", x("$.kind")]])} ${daGeral("score", "$.entries")} ORDER BY x.key`,
  v_extrato: `SELECT ${lista([["quando", naHora(x("$.at"))], ["o_que_houve", x("$.type")], ["quem", x("$.who")], ["pontos", x("$.points")], ["o_que", x("$.title")], ["de_quem_era", x("$.from")], ["anotado_por", x("$.by")], ["por_onde", x("$.via")]])}
    ${daGeral("score", "$.log")} ORDER BY x.key`,
  v_placares: `SELECT ${lista([["de", x("$.start")], ["ate", x("$.end")], ["pessoa", "p.key"], ["pontos", "p.value"], ["venceu", `p.key = coalesce(${x("$.winner")}, '')`], ["premio", x("$.reward")], ["entregue", sim(x("$.delivered"))]])}
    FROM geral JOIN json_each(geral.dados, '$.history') x JOIN json_each(x.value, '$.totals') p WHERE geral.doc = 'dados' AND geral.chave = 'score' ORDER BY x.key, p.value DESC`,
  v_remedios_em_casa: colunas("remedios_em_casa", [["remedio", "$.nome"], ["pessoa", "$.quem"], ["tem", "$.tem"], ["sai_por_dose", "$.sai"], ["contado_em", naHora(campo("$.em"))]]),
  v_sobre_os_remedios: colunas("sobre_os_remedios", [
    ["remedio", "$.nome"],
    ["pessoa", "$.quem"],
    ["para_que_serve", "$.resumo"],
    ["como_tomar", linhas("$.como_tomar", "sobre_os_remedios.dados")],
    ["efeitos_colaterais", linhas("$.efeitos_colaterais", "sobre_os_remedios.dados")],
    ["cuidados", linhas("$.cuidados", "sobre_os_remedios.dados")],
    ["nao_misturar", linhas("$.interacoes", "sobre_os_remedios.dados")],
    ["guardado_em", naHora(campo("$.em"))],
  ]),
  v_medidas: `SELECT ${lista([["pessoa", "t.id"], ["quando", naHora(x("$.em"))], ["tipo", x("$.t")], ["valor", x("$.v")], ["minima", x("$.w")], ["do_celular", `coalesce(${x("$.de")}, '') = 'cel'`]])} FROM medidas t JOIN json_each(t.dados) x ORDER BY t.ordem, x.key`,
  v_pessoas: `SELECT ${lista([["nome", "x.key"], ["pet", sim(x("$.pet"))], ["nascimento", x("$.nasc")], ["quem_cuida", x("$.care")], ["alergias", `(SELECT group_concat(y.value, ', ') FROM json_each(x.value, '$.alergias') y)`], ["outras_alergias", x("$.alergia_outra")]])}
    ${daGeral("app", "$.people")} ORDER BY x.id`,
  v_vacinas: `SELECT p.key AS "pessoa", ${nomeDe("x.key", paraLer())} AS "vacina", ${nomeDe("coalesce(d.value, x.value)", [["sim", "tomada, sem o dia"], ["nao", "não precisa"]])} AS "quando"
    FROM geral JOIN json_each(geral.dados, '$.people') p JOIN json_each(p.value, '$.vac') x LEFT JOIN json_each(CASE x.type WHEN 'array' THEN x.value ELSE '[]' END) d WHERE geral.doc = 'dados' AND geral.chave = 'app'
    UNION ALL SELECT p.key, ${x("$.nome")}, ${nomeDe("d.value", [["sim", "tomada, sem o dia"]])}
    FROM geral JOIN json_each(geral.dados, '$.people') p JOIN json_each(p.value, '$.vacx') x LEFT JOIN json_each(x.value, '$.datas') d WHERE geral.doc = 'dados' AND geral.chave = 'app' ORDER BY 1, 2, 3`,
  v_documentos: `SELECT p.key AS "pessoa", coalesce(${x("$.nome")}, ${nomeDe(x("$.t"), Object.entries(DOCUMENTOS).map(([id, t]) => [id, t.nome]))}) AS "documento", nullif(${x("$.vence")}, '') AS "vence"
    FROM geral JOIN json_each(geral.dados, '$.people') p JOIN json_each(p.value, '$.docs') x WHERE geral.doc = 'dados' AND geral.chave = 'app' ORDER BY 1, 3`,
  v_carros: colunas("carros", [["carro", "$.nome"], ["km_por_mes", "$.por_mes"], ["km", "$.leituras[#-1].km"], ["lido_em", "$.leituras[#-1].em"]]),
  v_carros_km: `SELECT ${lista([["carro", campo("$.nome", "t.dados")], ["dia", x("$.em")], ["km", x("$.km")]])} FROM carros t JOIN json_each(t.dados, '$.leituras') x ORDER BY t.ordem, x.key`,
  v_contagens: colunas("contagens", [["compromisso", "$.nome"], ["dia", "$.data"], ["calendario", nomeDoCal(ateABarra("contagens.id"))]]),
  v_revezam: colunas("revezam", [["rotina", "$.rotina"], ["de_quem_e_a_vez", "$.nome"], ["desde", naHora(campo("$.em"))]]),
  v_preparativos: `SELECT ${lista([["compromisso", campo("$.nome", "e.value")], ["dia", campo("$.data", "e.value")], ["tarefa", x("$.nome")], ["prazo", x("$.prazo")], ["feita", sim(x("$.feita"))]])}
    FROM geral JOIN json_each(geral.dados, '$.feitos') e JOIN json_each(e.value, '$.tarefas') x WHERE geral.doc = 'dados' AND geral.chave = 'preparos' ORDER BY 2, 1, x.key`,
  v_malas: `SELECT ${lista([["saida", campo("$.de", "t.dados")], ["volta", campo("$.ate", "t.dados")], ["remedio", ateABarra("x.key")], ["pessoa", depoisDaBarra("x.key")], ["na_mala", "x.value"]])} FROM malas t JOIN json_each(t.dados, '$.na') x ORDER BY 1, 4, 3`,
  v_levadas_ao_resolvia: colunas("levadas_ao_resolvia", [["tarefa", "$.written.summary"], ["tipo", "$.type"], ["prazo", "$.written.dueKey"], ["lista", "$.list"]]),
  v_dias: `SELECT t.id AS "dia", ${nomeDoCal("x.key")} AS "calendario", ${lista(DO_DIA)} FROM dias t JOIN json_each(t.dados) x ORDER BY 1, 2`,
  v_dias_das_pessoas: `SELECT ${lista([["dia", "t.id"], ["calendario", nomeDoCal("c.key")], ["pessoa", "x.key"], ["rotinas", x("$.r")], ["manutencoes", x("$.m")]])} FROM dias t JOIN json_each(t.dados) c JOIN json_each(c.value, '$.pes') x ORDER BY 1, 2, 3`,
  v_meses: `SELECT t.id AS "mes", ${nomeDoCal("x.key")} AS "calendario", ${lista(DO_DIA)} FROM meses t JOIN json_each(t.dados) x ORDER BY 1, 2`,
  v_apagados: colunas("apagados", [
    ["calendario", "$.nome"],
    ["evento", "$.series[0].summary"],
    ["comeca", diaHora(campo("$.series[0].start"))],
    ["repete", `${campo("$.series[0].rrule")} > ''`],
    ["local", "$.series[0].location"],
    ["observacoes", "$.series[0].description"],
    ["apagado_em", quando(campo("$.em"))],
  ]),
  v_voos: colunas("voos", [
    ["voo", "$.codigo"],
    ["dia", "$.data"],
    ["observacao", "$.nota"],
    ["situacao", "$.status.situacao_txt"],
    ["de", "$.status.origem"],
    ["para", "$.status.destino"],
    ["partida", `coalesce(nullif(${campo("$.status.partida_real")}, ''), nullif(${campo("$.status.partida_est")}, ''), ${campo("$.status.partida_prev")})`],
    ["chegada", `coalesce(nullif(${campo("$.status.chegada_real")}, ''), nullif(${campo("$.status.chegada_est")}, ''), ${campo("$.status.chegada_prev")})`],
    ["atraso_minutos", "$.status.atraso_min"],
  ]),
  v_uso_ia: colunas("uso_ia_dias", [
    ["dia", "id"],
    ["pedidos", "$.chamadas"],
    ["tokens", "$.tokens"],
    ["segundos", "$.segundos"],
    ["erros", "$.erros"],
    ["sem_limite", "$.cota"],
    ["custo_dolar", "$.custo_usd"],
  ]),
  v_uso_ia_pedidos: colunas("uso_ia_pedidos", [
    ["quando", naHora("json_extract(dados, '$.quando')")],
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
export const bancoDoApp = (pasta, log, perdeu) => new Banco({ pasta, app: "cronologia", docs: DOCS, visoes: VISOES, versao: VERSION, log, perdeu });
