// O que o ResolvIA guarda no banco (/data/resolvia.db, shared/database.js) e como cada coisa aparece num programa de banco de dados. Os itens das
// listas não estão aqui: eles ficam no Home Assistant. Fora do banco ficam as chaves e quem abre (*.key, acesso.json), o que é da ligação com os
// outros apps e com os celulares (correria-uso.json, tela.txt, notebook.json, recados.json, lembretes.json), o que se refaz sozinho (feriados.json,
// sugestao_ia.json), os anexos (fotos/), as Versões anteriores e o voltou.json (que conta do próprio banco).
import { Banco, colunas } from "../shared/database.js";
import { VERSION } from "../helpers/version.js";

const vazio = (v) => !v || typeof v !== "object" || !Object.keys(v).length;
/** A casa em que ninguém mexeu: só com o que o app anota sozinho (os ids das listas, o aviso do dia). */
export const intocada = ({ version, ids, alerts, owners_adopted, prefs, ...tarefas }) => vazio(prefs && prefs.lists) && vazio(prefs && prefs.app) && Object.values(tarefas).every(vazio);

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
    nova: intocada,
  },
  apagados: { arquivo: "apagados.json", listas: { itens: "apagados" } },
  historico_dias: { arquivo: "historico_dias.json", mapas: { dias: "dias" } },
  historico_itens: { arquivo: "historico_itens.json", listas: { feitas: "concluidas" }, mapas: { vistos: "vistos" } },
  idades: { arquivo: "idades.json", mapas: { itens: "pendentes_desde" } },
  uso_ia: { arquivo: "uso_ia.json", listas: { ultimas: "uso_ia_pedidos" }, mapas: { dias: "uso_ia_dias" } },
};

const campo = (c, de = "dados") => `json_extract(${de}, '${c}')`;
/** Milésimos desde 1970 -> AAAA-MM-DD HH:MM:SS, na hora de quem abre. */
const quando = (v) => `strftime('%Y-%m-%d %H:%M:%S', ${v} / 1000, 'unixepoch', 'localtime')`;
const dataHora = (v) => `replace(${v}, 'T', ' ')`;
const sim = (v) => `coalesce(${v}, 0)`;
/** O nome que a casa deu à lista ou, sem ele, o id dela. */
const nomeDaLista = (id) => `coalesce((SELECT json_extract(l.value, '$.name') FROM geral g JOIN json_each(g.dados, '$.lists') l WHERE g.doc = 'dados' AND g.chave = 'prefs' AND l.key = ${id}), ${id})`;
/** Um valor que pode ser um só ou uma lista: «a, b». */
const varios = "CASE x.type WHEN 'array' THEN (SELECT group_concat(y.value, ', ') FROM json_each(x.value) y) ELSE x.value END";

// uma coluna da v_tarefas: [nome, tabela, valor (x: a tarefa)]
const DA_TAREFA = [
  ["prazo", "prazos", dataHora("x.value")],
  ["pontos", "pontos", "x.value"],
  ["comodos", "comodos", varios],
  ["equipamentos", "equipamentos", varios],
  ["quem_faz", "quem_faz", "x.value"],
  ["quem_nao_faz", "quem_nao_faz", varios],
  ["servico_externo", "servico_externo", "CASE x.type WHEN 'true' THEN 'sim' ELSE x.value END"],
  ["minutos", "tempos", campo("$.m", "x.value")],
  ["deixada_para_depois", "adiadas", "x.value"],
  ["lugares", "lugares", varios],
  ["folha_do_memoria", "como_se_faz", campo("$.titulo", "x.value")],
  ["observacoes", "notas", "x.value"],
  ["passos", "passos", "(SELECT group_concat(CASE json_extract(y.value, '$.f') WHEN 1 THEN '[x] ' ELSE '[ ] ' END || json_extract(y.value, '$.t'), char(10)) FROM json_each(x.value) y)"],
  ["anexos", "fotos", "json_array_length(x.value)"],
];
const TAREFAS = `WITH c AS (${DA_TAREFA.map(([, t]) => `SELECT t.id AS lista, x.key AS tarefa FROM ${t} t JOIN json_each(t.dados) x`).join(" UNION ")})
  SELECT ${nomeDaLista("c.lista")} AS "lista", c.tarefa AS "tarefa", ${DA_TAREFA.map(([nome], n) => `v${n}.v AS "${nome}"`).join(", ")}
  FROM c ${DA_TAREFA.map(([, t, v], n) => `LEFT JOIN (SELECT t.id AS lista, x.key AS tarefa, ${v} AS v FROM ${t} t JOIN json_each(t.dados) x) v${n} ON v${n}.lista = c.lista AND v${n}.tarefa = c.tarefa`).join(" ")}
  ORDER BY 1, 2`;

const VISOES = {
  v_listas: `SELECT x.key AS "id", ${nomeDaLista("x.key")} AS "nome", ${campo("$.owner", "x.value")} AS "de_quem", ${campo("$.color", "x.value")} AS "cor", ${sim(campo("$.hidden", "x.value"))} AS "escondida",
    ${sim(campo("$.dates_info", "x.value"))} AS "datas_so_informam" FROM geral JOIN json_each(geral.dados, '$.lists') x WHERE geral.doc = 'dados' AND geral.chave = 'prefs' ORDER BY 2`,
  v_tarefas: TAREFAS,
  v_repeticoes: colunas("repeticoes", [
    ["lista", nomeDaLista(campo("$.entity_id", "repeticoes.dados"))],
    ["tarefa", "$.summary"],
    ["observacoes", "$.description"],
    ["a_cada_dias", "$.days"],
    ["tipo", "$.tipo"],
    ["dias_da_semana", "(SELECT group_concat(substr('domsegterquaquisexsáb', y.value * 3 + 1, 3), ', ') FROM json_each(repeticoes.dados, '$.dias') y)"],
    ["dia_do_mes", "$.dia"],
    ["mes", "$.mes"],
    ["a_cada_meses", "$.cada"],
    ["so_dias_uteis", sim(campo("$.uteis"))],
    ["concluida_em", quando(campo("$.completed_at"))],
    ["volta_em", quando(campo("$.reopen_at"))],
    ["criada_em", quando(campo("$.created_at"))],
  ]),
  v_consertos: colunas("consertos", [
    ["data", "$.data"],
    ["quem", "$.nome"],
    ["telefone", "$.fone"],
    ["o_que", "$.oque"],
    ["valor", "$.valor"],
    ["garantia_ate", "$.garantia"],
    ["equipamentos", "(SELECT group_concat(y.value, ', ') FROM json_each(consertos.dados, '$.itens') y)"],
  ]),
  v_anexos: `SELECT ${nomeDaLista("t.id")} AS "lista", x.key AS "tarefa", y.value AS "arquivo", (SELECT json_extract(a.dados, '$.nome') FROM anexos a WHERE a.id = y.value) AS "nome",
    (SELECT ${quando("json_extract(a.dados, '$.em')")} FROM anexos a WHERE a.id = y.value) AS "anexado_em" FROM fotos t JOIN json_each(t.dados) x JOIN json_each(x.value) y ORDER BY 1, 2`,
  v_concluidas: colunas("concluidas", [
    ["quando", quando(campo("$.em"))],
    ["lista", nomeDaLista(campo("$.l", "concluidas.dados"))],
    ["quem", "$.q"],
    ["repeticao", "$.n"],
    ["no_prazo", "$.ok"],
  ]),
  v_dias: colunas(
    "dias",
    [
      ["dia", "dias.id"],
      ["lista", nomeDaLista("x.key")],
      ["pendentes", campo("$.p", "x.value")],
      ["atrasadas", campo("$.a", "x.value")],
      ["para_hoje", campo("$.h", "x.value")],
      ["criadas", campo("$.c", "x.value")],
      ["concluidas", campo("$.f", "x.value")],
    ],
    "JOIN json_each(dias.dados, '$.l') x",
  ),
  v_dias_das_pessoas: colunas(
    "dias",
    [
      ["dia", "dias.id"],
      ["pessoa", "x.key"],
      ["pendentes", campo("$.p", "x.value")],
      ["atrasadas", campo("$.a", "x.value")],
      ["concluidas", campo("$.f", "x.value")],
    ],
    "JOIN json_each(dias.dados, '$.q') x",
  ),
  v_pendentes_desde: `SELECT ${nomeDaLista("t.id")} AS "lista", x.key AS "id_no_home_assistant", ${quando("x.value")} AS "desde" FROM pendentes_desde t JOIN json_each(t.dados) x ORDER BY 1, 3`,
  v_apagados: colunas("apagados", [
    ["lista", "$.nome"],
    ["tarefa", "$.item.summary"],
    ["prazo", dataHora(campo("$.item.due"))],
    ["observacoes", "$.item.description"],
    ["apagado_em", quando(campo("$.em"))],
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
export const bancoDoApp = (pasta, log, perdeu) => new Banco({ pasta, app: "resolvia", docs: DOCS, visoes: VISOES, versao: VERSION, log, perdeu });
