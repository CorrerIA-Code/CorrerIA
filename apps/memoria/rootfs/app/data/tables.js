// O que o MemorIA guarda no banco (/data/memoria.db, shared/database.js) e como cada coisa aparece num programa de banco de dados. Fora do banco ficam
// as chaves e quem abre (*.key, acesso.json), o que é da ligação com os outros apps (correria-uso.json, tela.txt, notebook.json), as fotos, as
// gravações, os emojis, as Versões anteriores e o voltou.json (que conta do próprio banco).
import { Database, columns } from "../shared/database.js";
import { VERSION } from "../helpers/version.js";

/** A casa vazia, ou só com os dois blocos de exemplo como nasceram: tudo do mesmo instante, sem ninguém ter mexido. */
export const untouched = ({ blocks, pages }) => !blocks.length || [...blocks, ...pages].every((x) => x.updated === blocks[0].created && x.created === blocks[0].created);

const DOCS = {
  dados: {
    arquivo: "memoria.json",
    principal: true,
    listas: { blocks: "blocos", pages: "folhas", categories: "categorias" },
    mapas: { marks: "marcas_do_agora" },
    nova: (d) => Array.isArray(d.blocks) && Array.isArray(d.pages) && untouched(d),
  },
  apagados: { arquivo: "apagados.json", listas: { itens: "apagados" } },
  folhas_antes: { arquivo: "folhas_antes.json", mapas: { folhas: "folhas_antes" } },
  historico_edicoes: { arquivo: "historico_edicoes.json", mapas: { dias: "escritas", marcas: "usados_no_agora" } },
  historico_checks: { arquivo: "historico_checks.json", mapas: { itens: "itens_de_marcar" } },
  uso_ia: { arquivo: "uso_ia.json", listas: { ultimas: "uso_ia_pedidos" }, mapas: { dias: "uso_ia_dias" } },
};

const field = (c, src = "dados") => `json_extract(${src}, '${c}')`;
/** Milésimos desde 1970 -> AAAA-MM-DD HH:MM:SS, na hora de quem abre. */
const when = (v) => `strftime('%Y-%m-%d %H:%M:%S', ${v} / 1000, 'unixepoch', 'localtime')`;
const yes = (v) => `coalesce(${v}, 0)`;
const row1 = (t) => `trim(substr(${t}, 1, instr(${t} || char(10), char(10)) - 1))`;
const nameOfBlock = (id) => `(SELECT json_extract(b.dados, '$.name') FROM blocos b WHERE b.id = ${id})`;
const fromSheet = (id, whatItIs) => `(SELECT ${whatItIs} FROM folhas f WHERE f.id = ${id})`;
const text = field("$.text");
const [sheet, title] = [(c) => field(c, "f.dados"), (id) => fromSheet(id, row1(field("$.text", "f.dados")))];
const sheetId = "substr(id, 1, instr(id || ':', ':') - 1)";

// A senha do Wi-Fi da visita não aparece em nenhuma.
const VIEW_MODES = {
  v_blocos: columns("blocos", [
    ["id", "id"],
    ["nome", "$.name"],
    ["categoria", `(SELECT json_extract(c.dados, '$.name') FROM categorias c WHERE c.id = ${field("$.category", "blocos.dados")})`],
    ["de_quem", "$.owner"],
    ["periodos", "$.periods"],
    ["horarios", "$.times"],
    ["minutos_no_agora", "$.dur"],
    ["cor", "$.color"],
    ["papel", "$.paper"],
    ["so_uma_pessoa_ve", `${field("$.so")} IS NOT NULL`],
    ["arquivado_em", when(field("$.archived"))],
    ["criado_em", when(field("$.created"))],
    ["mudado_em", when(field("$.updated"))],
  ]),
  v_folhas: columns("folhas", [
    ["id", "id"],
    ["bloco", nameOfBlock(field("$.block", "folhas.dados"))],
    ["titulo", row1(text)],
    ["texto", text],
    ["horarios", "$.times"],
    ["minutos_no_agora", "$.dur"],
    ["criada_em", when(field("$.created"))],
    ["mudada_em", when(field("$.updated"))],
  ]),
  v_categorias: columns("categorias", [["id", "id"], ["nome", "$.name"], ["cor", "$.color"], ["inativa", yes(field("$.inactive"))]]),
  v_marcas_do_agora: columns("marcas_do_agora", [
    ["bloco", fromSheet("marcas_do_agora.id", nameOfBlock(sheet("$.block")))],
    ["folha", title("marcas_do_agora.id")],
    ["horario", "replace(json_extract(dados, '$.at'), 'T', ' ')"],
    ["marcados", "$.lines"],
  ]),
  v_apagados: columns("apagados", [
    ["tipo", "$.tipo"],
    ["bloco", "$.bloco.name"],
    ["folhas", "json_array_length(dados, '$.folhas')"],
    ["apagado_em", when(field("$.em"))],
  ]),
  v_folhas_apagadas: columns(
    "apagados",
    [
      ["bloco", field("$.bloco.name", "apagados.dados")],
      ["titulo", row1(field("$.text", "x.value"))],
      ["texto", field("$.text", "x.value")],
      ["apagada_em", when(field("$.em", "apagados.dados"))],
    ],
    "JOIN json_each(apagados.dados, '$.folhas') x",
  ),
  v_folhas_antes: columns(
    "folhas_antes",
    [
      ["folha", title("folhas_antes.id")],
      ["versao_de", when(field("$.em", "x.value"))],
      ["texto", field("$.text", "x.value")],
    ],
    "JOIN json_each(folhas_antes.dados) x",
  ),
  v_escritas: columns(
    "escritas",
    [
      ["dia", "escritas.id"],
      ["bloco", nameOfBlock("substr(x.key, 1, instr(x.key || '|', '|') - 1)")],
      ["pessoa", "substr(x.key, instr(x.key || '|', '|') + 1)"],
      ["folhas", "x.value"],
    ],
    "JOIN json_each(escritas.dados) x",
  ),
  v_usados_no_agora: columns("usados_no_agora", [["dia", "usados_no_agora.id"], ["bloco", nameOfBlock("x.value")]], "JOIN json_each(usados_no_agora.dados) x"),
  v_itens_de_marcar: columns("itens_de_marcar", [
    ["bloco", nameOfBlock(field("$.b", "itens_de_marcar.dados"))],
    ["folha", title(sheetId.replaceAll("id", "itens_de_marcar.id"))],
    ["aberto_desde", "$.d"],
    ["feito_em", "$.f"],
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
export const appDatabase = (folder, log, lost) => new Database({ pasta: folder, app: "memoria", docs: DOCS, visoes: VIEW_MODES, versao: VERSION, log, perdeu: lost });
