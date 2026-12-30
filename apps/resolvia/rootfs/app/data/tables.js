// O que o ResolvIA guarda no banco (/data/resolvia.db, shared/database.js) e como cada coisa aparece num programa de banco de dados. Os itens das
// listas não estão aqui: eles ficam no Home Assistant. Fora do banco ficam as chaves e quem abre (*.key, acesso.json), o que é da ligação com os
// outros apps e com os celulares (correria-uso.json, tela.txt, notebook.json, recados.json, lembretes.json), o que se refaz sozinho (feriados.json,
// sugestao_ia.json), os anexos (fotos/), as Versões anteriores e o voltou.json (que conta do próprio banco).
import { Database, columns } from "../shared/database.js";
import { VERSION } from "../helpers/version.js";

const empty = (v) => !v || typeof v !== "object" || !Object.keys(v).length;
/** A casa em que ninguém mexeu: só com o que o app anota sozinho (os ids das listas, o aviso do dia). */
export const untouched = ({ version, ids, alerts: alertList, owners_adopted: ownersAdopted, prefs, ...tasks }) => empty(prefs && prefs.lists) && empty(prefs && prefs.app) && Object.values(tasks).every(empty);

const DOCS = {
  dados: {
    arquivo: "resolvia.json",
    principal: true,
    listas: { consertos: "consertos" },
    // {todo.x: {o nome da tarefa: valor}}: uma linha por lista (as regras e os anexos, uma por regra e por arquivo)
    mapas: {
      rules: "repeticoes", points: "pontos", rooms: "comodos", equips: "equipamentos", ext: "servico_externo", dues: "prazos", dues_feitas: "prazos_das_concluidas",
      notas: "notas", passos: "passos", chegar: "lugares", photos: "fotos", anexos: "anexos", tempos: "tempos", depois: "adiadas", quem: "quem_faz", nao_faz: "quem_nao_faz", folhas: "como_se_faz",
    },
    nova: untouched,
  },
  apagados: { arquivo: "apagados.json", listas: { itens: "apagados" } },
  historico_dias: { arquivo: "historico_dias.json", mapas: { dias: "dias" } },
  historico_itens: { arquivo: "historico_itens.json", listas: { feitas: "concluidas" }, mapas: { vistos: "vistos" } },
  idades: { arquivo: "idades.json", mapas: { itens: "pendentes_desde" } },
  uso_ia: { arquivo: "uso_ia.json", listas: { ultimas: "uso_ia_pedidos" }, mapas: { dias: "uso_ia_dias" } },
};

const field = (c, src = "dados") => `json_extract(${src}, '${c}')`;
/** Milésimos desde 1970 -> AAAA-MM-DD HH:MM:SS, na hora de quem abre. */
const when = (v) => `strftime('%Y-%m-%d %H:%M:%S', ${v} / 1000, 'unixepoch', 'localtime')`;
const dateTime = (v) => `replace(${v}, 'T', ' ')`;
const yes = (v) => `coalesce(${v}, 0)`;
/** O nome que a casa deu à lista ou, sem ele, o id dela. */
const nameOfList = (id) => `coalesce((SELECT json_extract(l.value, '$.name') FROM geral g JOIN json_each(g.dados, '$.lists') l WHERE g.doc = 'dados' AND g.chave = 'prefs' AND l.key = ${id}), ${id})`;
/** Um valor que pode ser um só ou uma lista: «a, b». */
const several = "CASE x.type WHEN 'array' THEN (SELECT group_concat(y.value, ', ') FROM json_each(x.value) y) ELSE x.value END";

// uma coluna da v_tarefas: [nome, tabela, valor (x: a tarefa)]
const OF_TASK = [
  ["prazo", "prazos", dateTime("x.value")],
  ["pontos", "pontos", "x.value"],
  ["comodos", "comodos", several],
  ["equipamentos", "equipamentos", several],
  ["quem_faz", "quem_faz", "x.value"],
  ["quem_nao_faz", "quem_nao_faz", several],
  ["servico_externo", "servico_externo", "CASE x.type WHEN 'true' THEN 'sim' ELSE x.value END"],
  ["minutos", "tempos", field("$.m", "x.value")],
  ["deixada_para_depois", "adiadas", "x.value"],
  ["lugares", "lugares", several],
  ["folha_do_memoria", "como_se_faz", field("$.titulo", "x.value")],
  ["observacoes", "notas", "x.value"],
  ["passos", "passos", "(SELECT group_concat(CASE json_extract(y.value, '$.f') WHEN 1 THEN '[x] ' ELSE '[ ] ' END || json_extract(y.value, '$.t'), char(10)) FROM json_each(x.value) y)"],
  ["anexos", "fotos", "json_array_length(x.value)"],
];
const TASKS = `WITH c AS (${OF_TASK.map(([, t]) => `SELECT t.id AS lista, x.key AS tarefa FROM ${t} t JOIN json_each(t.dados) x`).join(" UNION ")})
  SELECT ${nameOfList("c.lista")} AS "lista", c.tarefa AS "tarefa", ${OF_TASK.map(([name], n) => `v${n}.v AS "${name}"`).join(", ")}
  FROM c ${OF_TASK.map(([, t, v], n) => `LEFT JOIN (SELECT t.id AS lista, x.key AS tarefa, ${v} AS v FROM ${t} t JOIN json_each(t.dados) x) v${n} ON v${n}.lista = c.lista AND v${n}.tarefa = c.tarefa`).join(" ")}
  ORDER BY 1, 2`;

const VIEW_MODES = {
  v_listas: `SELECT x.key AS "id", ${nameOfList("x.key")} AS "nome", ${field("$.owner", "x.value")} AS "de_quem", ${field("$.color", "x.value")} AS "cor", ${yes(field("$.hidden", "x.value"))} AS "escondida",
    ${yes(field("$.dates_info", "x.value"))} AS "datas_so_informam" FROM geral JOIN json_each(geral.dados, '$.lists') x WHERE geral.doc = 'dados' AND geral.chave = 'prefs' ORDER BY 2`,
  v_tarefas: TASKS,
  v_repeticoes: columns("repeticoes", [
    ["lista", nameOfList(field("$.entity_id", "repeticoes.dados"))],
    ["tarefa", "$.summary"],
    ["observacoes", "$.description"],
    ["a_cada_dias", "$.days"],
    ["tipo", "$.tipo"],
    ["dias_da_semana", "(SELECT group_concat(substr('domsegterquaquisexsáb', y.value * 3 + 1, 3), ', ') FROM json_each(repeticoes.dados, '$.dias') y)"],
    ["dia_do_mes", "$.dia"],
    ["mes", "$.mes"],
    ["a_cada_meses", "$.cada"],
    ["so_dias_uteis", yes(field("$.uteis"))],
    ["concluida_em", when(field("$.completed_at"))],
    ["volta_em", when(field("$.reopen_at"))],
    ["criada_em", when(field("$.created_at"))],
  ]),
  v_consertos: columns("consertos", [
    ["data", "$.data"],
    ["quem", "$.nome"],
    ["telefone", "$.fone"],
    ["o_que", "$.oque"],
    ["valor", "$.valor"],
    ["garantia_ate", "$.garantia"],
    ["equipamentos", "(SELECT group_concat(y.value, ', ') FROM json_each(consertos.dados, '$.itens') y)"],
  ]),
  v_anexos: `SELECT ${nameOfList("t.id")} AS "lista", x.key AS "tarefa", y.value AS "arquivo", (SELECT json_extract(a.dados, '$.nome') FROM anexos a WHERE a.id = y.value) AS "nome",
    (SELECT ${when("json_extract(a.dados, '$.em')")} FROM anexos a WHERE a.id = y.value) AS "anexado_em" FROM fotos t JOIN json_each(t.dados) x JOIN json_each(x.value) y ORDER BY 1, 2`,
  v_concluidas: columns("concluidas", [
    ["quando", when(field("$.em"))],
    ["lista", nameOfList(field("$.l", "concluidas.dados"))],
    ["quem", "$.q"],
    ["repeticao", "$.n"],
    ["no_prazo", "$.ok"],
  ]),
  v_dias: columns(
    "dias",
    [
      ["dia", "dias.id"],
      ["lista", nameOfList("x.key")],
      ["pendentes", field("$.p", "x.value")],
      ["atrasadas", field("$.a", "x.value")],
      ["para_hoje", field("$.h", "x.value")],
      ["criadas", field("$.c", "x.value")],
      ["concluidas", field("$.f", "x.value")],
    ],
    "JOIN json_each(dias.dados, '$.l') x",
  ),
  v_dias_das_pessoas: columns(
    "dias",
    [
      ["dia", "dias.id"],
      ["pessoa", "x.key"],
      ["pendentes", field("$.p", "x.value")],
      ["atrasadas", field("$.a", "x.value")],
      ["concluidas", field("$.f", "x.value")],
    ],
    "JOIN json_each(dias.dados, '$.q') x",
  ),
  v_pendentes_desde: `SELECT ${nameOfList("t.id")} AS "lista", x.key AS "id_no_home_assistant", ${when("x.value")} AS "desde" FROM pendentes_desde t JOIN json_each(t.dados) x ORDER BY 1, 3`,
  v_apagados: columns("apagados", [
    ["lista", "$.nome"],
    ["tarefa", "$.item.summary"],
    ["prazo", dateTime(field("$.item.due"))],
    ["observacoes", "$.item.description"],
    ["apagado_em", when(field("$.em"))],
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
    ["quando", "strftime('%Y-%m-%d %H:%M:%S', json_extract(dados, '$.quando'), 'localtime')"],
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
export const appDatabase = (folder, log, lost) => new Database({ pasta: folder, app: "resolvia", docs: DOCS, visoes: VIEW_MODES, versao: VERSION, log, perdeu: lost });
