// A lista das ferramentas do MemorIA pelo que está ligado: o que uma chave desligada tira, das ferramentas aos campos e às frases.
import { INSTRUCTIONS, OWNER_FIELD, TOOLS } from "./tools.js";

/**
 * O que está ligado em Mais › Configurações, com os ids do recursos do correria.json (o contrato da família): categorias (Opções › Usar categorias),
 * responsaveis (Opções › Controle por pessoa),
 * comodos e equipamentos (Integrações › InventarIA), bens (Bens do InventarIA, que só vale com os cômodos ou os equipamentos) e ia (Integrações ›
 * Usar IA).
 */
export function featuresOf(app, { notebook = false, compras: purchases = false, cardapio: mealPlan = false } = {}) {
  const a = app && typeof app === "object" ? app : {};
  const rooms = a.rooms_on === true;
  const equipmentList = a.equips_on === true;
  // Notebook, o CorrerIA ligado aqui e conectado ao Gemini Notebook (o estado.json dele)
  return { categorias: a.cats_off !== true, responsaveis: a.owners_off !== true, comodos: rooms, equipamentos: equipmentList, bens: a.bens_on === true && (rooms || equipmentList), ia: a.ai_off !== true, receita: a.receita_on === true, notebook: notebook === true, compras: purchases === true, cardapio: mealPlan === true };
}
const EVERYTHING = { categorias: true, responsaveis: true, comodos: true, equipamentos: true, bens: true, ia: true, receita: true, notebook: true, compras: true, cardapio: true };
// o que cada chave desligada tira da lista: as ferramentas, os campos das outras e as frases que falam dela
// ("inventario": os cômodos e os equipamentos desligados)
export const ONLY_WITH = { nova_categoria: "categorias", editar_categoria: "categorias", ler_arquivo: "ia", receita_do_link: "receita", mandar_ao_notebook: "notebook", por_na_lista: "compras", cardapio: "cardapio", mudar_cardapio: "cardapio" };
const FIELD_OF = { categoria: "categorias", comodos: "comodos", comodo: "comodos", equipamentos: "equipamentos", equipamento: "equipamentos", gemini_notebook: "notebook", gemini_notebook_sozinho: "notebook", so_eu_vejo: "responsaveis" };
/** [o recurso, a ferramenta ("": as instruções), o trecho, o que fica no lugar] */
export const SENTENCES = [
  ["categorias", "", "Um bloco pode ter categoria e abrir sozinho", "Um bloco pode abrir sozinho"],
  ["categorias", "resumo", "Visão geral: as categorias, os blocos (categoria, de quem é,", "Visão geral: os blocos (de quem é,"],
  ["categorias", "buscar", "limitar a um bloco ou a uma categoria", "limitar a um bloco"],
  ["categorias", "ler_bloco", "um arquivado): a categoria, de quem é,", "um arquivado): de quem é,"],
  ["categorias", "editar_bloco", "o nome, a categoria (vazio tira a categoria), de quem é", "o nome, de quem é"],
  ["categorias", "alterar_blocos", "a categoria e/ou de quem é", "de quem é"],
  ["responsaveis", "", " Um bloco pode ser de uma pessoa da casa (de; sem dono, é de todos): só ela o vê no Agora.", ""],
  ["responsaveis", "resumo", "de quem é, quando abrem sozinhos", "quando abrem sozinhos"],
  ["responsaveis", "resumo", " (os dela e os de todos, como o Agora do MemorIA)", " (como o Agora do MemorIA)"],
  ["responsaveis", "ler_bloco", "de quem é, quando abre sozinho", "quando abre sozinho"],
  ["responsaveis", "editar_bloco", ", de quem é (vazio ou Todos: de todos)", ""],
  ["responsaveis", "alterar_blocos", " e/ou de quem é", ""],
  ["inventario", "resumo", " Com a ligação com o InventarIA, cada bloco diz os cômodos e os equipamentos dele, e comodo ou equipamento deixam só os desse.", ""],
  ["inventario", "editar_bloco", " Com a ligação com o InventarIA, comodos e equipamentos (a lista toda; vazia tira).", ""],
];

/**
 * What GET /api/integracao/ferramentas answers: only what is on (on: featuresOf(app); the ResolvIA's toolList). A tool
 * called anyway still says what is off (callTool).
 */
export function listTools(on = EVERYTHING) {
  const off = (id) => (id === "inventario" ? !on.comodos && !on.equipamentos : on[id] === false);
  const text = (name, s) => SENTENCES.reduce((t, [id, n, src, to]) => (n === name && off(id) ? t.replace(src, to) : t), s);
  const tools = TOOLS.filter((f) => !(ONLY_WITH[f.nome] && off(ONLY_WITH[f.nome])) && !(f.nome === "alterar_blocos" && off("categorias") && off("responsaveis"))).map((f) => {
    const properties = Object.fromEntries(Object.entries(f.entrada.properties).filter(([k, v]) => !(FIELD_OF[k] && off(FIELD_OF[k])) && !(v === OWNER_FIELD && off("responsaveis"))));
    const inputData = { ...f.entrada, properties, required: f.entrada.required.filter((k) => k in properties) };
    return { ...f, descricao: text(f.nome, f.descricao), entrada: inputData, apaga: f.apaga === true };
  });
  return { instrucoes: text("", INSTRUCTIONS), ferramentas: tools };
}
