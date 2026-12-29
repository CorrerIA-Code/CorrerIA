// O que o MemorIA guarda no banco (/data/memoria.db, shared/database.js) e como cada coisa aparece num programa de banco de dados. Fora do banco ficam
// as chaves e quem abre (*.key, acesso.json), o que é da ligação com os outros apps (correria-uso.json, tela.txt, notebook.json), as fotos, as
// gravações, os emojis, as Versões anteriores e o voltou.json (que conta do próprio banco).
import { Banco, colunas } from "../shared/database.js";
import { VERSION } from "../helpers/version.js";

/** A casa vazia, ou só com os dois blocos de exemplo como nasceram: tudo do mesmo instante, sem ninguém ter mexido. */
export const intocada = ({ blocks, pages }) => !blocks.length || [...blocks, ...pages].every((x) => x.updated === blocks[0].created && x.created === blocks[0].created);

const DOCS = {
  dados: {
    arquivo: "memoria.json",
    principal: true,
    listas: { blocks: "blocos", pages: "folhas", categories: "categorias" },
    mapas: { marks: "marcas_do_agora" },
    nova: (d) => Array.isArray(d.blocks) && Array.isArray(d.pages) && intocada(d),
  },
  apagados: { arquivo: "apagados.json", listas: { itens: "apagados" } },
  folhas_antes: { arquivo: "folhas_antes.json", mapas: { folhas: "folhas_antes" } },
  historico_edicoes: { arquivo: "historico_edicoes.json", mapas: { dias: "escritas", marcas: "usados_no_agora" } },
  historico_checks: { arquivo: "historico_checks.json", mapas: { itens: "itens_de_marcar" } },
  uso_ia: { arquivo: "uso_ia.json", listas: { ultimas: "uso_ia_pedidos" }, mapas: { dias: "uso_ia_dias" } },
};

const campo = (c, de = "dados") => `json_extract(${de}, '${c}')`;
/** Milésimos desde 1970 -> AAAA-MM-DD HH:MM:SS, na hora de quem abre. */
const quando = (v) => `strftime('%Y-%m-%d %H:%M:%S', ${v} / 1000, 'unixepoch', 'localtime')`;
const sim = (v) => `coalesce(${v}, 0)`;
const linha1 = (t) => `trim(substr(${t}, 1, instr(${t} || char(10), char(10)) - 1))`;
const nomeDoBloco = (id) => `(SELECT json_extract(b.dados, '$.name') FROM blocos b WHERE b.id = ${id})`;
const daFolha = (id, oQue) => `(SELECT ${oQue} FROM folhas f WHERE f.id = ${id})`;
const texto = campo("$.text");
const [folha, titulo] = [(c) => campo(c, "f.dados"), (id) => daFolha(id, linha1(campo("$.text", "f.dados")))];
const idDaFolha = "substr(id, 1, instr(id || ':', ':') - 1)";

// A senha do Wi-Fi da visita não aparece em nenhuma.
const VISOES = {
  v_blocos: colunas("blocos", [
    ["id", "id"],
    ["nome", "$.name"],
    ["categoria", `(SELECT json_extract(c.dados, '$.name') FROM categorias c WHERE c.id = ${campo("$.category", "blocos.dados")})`],
    ["de_quem", "$.owner"],
    ["periodos", "$.periods"],
    ["horarios", "$.times"],
    ["minutos_no_agora", "$.dur"],
    ["cor", "$.color"],
    ["papel", "$.paper"],
    ["so_uma_pessoa_ve", `${campo("$.so")} IS NOT NULL`],
    ["arquivado_em", quando(campo("$.archived"))],
    ["criado_em", quando(campo("$.created"))],
    ["mudado_em", quando(campo("$.updated"))],
  ]),
  v_folhas: colunas("folhas", [
    ["id", "id"],
    ["bloco", nomeDoBloco(campo("$.block", "folhas.dados"))],
    ["titulo", linha1(texto)],
    ["texto", texto],
    ["horarios", "$.times"],
    ["minutos_no_agora", "$.dur"],
    ["criada_em", quando(campo("$.created"))],
    ["mudada_em", quando(campo("$.updated"))],
  ]),
  v_categorias: colunas("categorias", [["id", "id"], ["nome", "$.name"], ["cor", "$.color"], ["inativa", sim(campo("$.inactive"))]]),
  v_marcas_do_agora: colunas("marcas_do_agora", [
    ["bloco", daFolha("marcas_do_agora.id", nomeDoBloco(folha("$.block")))],
    ["folha", titulo("marcas_do_agora.id")],
    ["horario", "replace(json_extract(dados, '$.at'), 'T', ' ')"],
    ["marcados", "$.lines"],
  ]),
  v_apagados: colunas("apagados", [
    ["tipo", "$.tipo"],
    ["bloco", "$.bloco.name"],
    ["folhas", "json_array_length(dados, '$.folhas')"],
    ["apagado_em", quando(campo("$.em"))],
  ]),
  v_folhas_apagadas: colunas(
    "apagados",
    [
      ["bloco", campo("$.bloco.name", "apagados.dados")],
      ["titulo", linha1(campo("$.text", "x.value"))],
      ["texto", campo("$.text", "x.value")],
      ["apagada_em", quando(campo("$.em", "apagados.dados"))],
    ],
    "JOIN json_each(apagados.dados, '$.folhas') x",
  ),
  v_folhas_antes: colunas(
    "folhas_antes",
    [
      ["folha", titulo("folhas_antes.id")],
      ["versao_de", quando(campo("$.em", "x.value"))],
      ["texto", campo("$.text", "x.value")],
    ],
    "JOIN json_each(folhas_antes.dados) x",
  ),
  v_escritas: colunas(
    "escritas",
    [
      ["dia", "escritas.id"],
      ["bloco", nomeDoBloco("substr(x.key, 1, instr(x.key || '|', '|') - 1)")],
      ["pessoa", "substr(x.key, instr(x.key || '|', '|') + 1)"],
      ["folhas", "x.value"],
    ],
    "JOIN json_each(escritas.dados) x",
  ),
  v_usados_no_agora: colunas("usados_no_agora", [["dia", "usados_no_agora.id"], ["bloco", nomeDoBloco("x.value")]], "JOIN json_each(usados_no_agora.dados) x"),
  v_itens_de_marcar: colunas("itens_de_marcar", [
    ["bloco", nomeDoBloco(campo("$.b", "itens_de_marcar.dados"))],
    ["folha", titulo(idDaFolha.replaceAll("id", "itens_de_marcar.id"))],
    ["aberto_desde", "$.d"],
    ["feito_em", "$.f"],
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
export const bancoDoApp = (pasta, log, perdeu) => new Banco({ pasta, app: "memoria", docs: DOCS, visoes: VISOES, versao: VERSION, log, perdeu });
