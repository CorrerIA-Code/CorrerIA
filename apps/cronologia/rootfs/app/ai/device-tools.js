// Pelo CorrerIA: o aparelho que marca a rotina, ou que diz a hora de fazer (o mesmo que o Opções › Aparelho da rotina, screens/routines/device-ui.js).
import { ENABLE_W, MAX_W, MODES, VERB, sentenceFrom } from "../services/device-rules.js";
import { foldText, parseKind } from "../services/kinds.js";

export const deviceTools = (obj) => [
  {
    nome: "aparelho_da_rotina",
    titulo: "O aparelho que marca a rotina",
    grava: true,
    descricao:
      "Liga uma rotina a um aparelho do Home Assistant: o robô terminou e ela aparece feita (modo marca), ou a lavadora terminou e ela aparece para fazer, com o aviso no celular (modo lembra). Sem aparelho, só lista os que servem; com aparelho que diz o estado por palavras, terminou aceita as que querem dizer que acabou (sem elas, a resposta lista as que ele já teve). tirar true desfaz.",
    entrada: obj(
      {
        rotina: { type: "string", description: "O id da rotina, de cronologia_cadastros." },
        aparelho: { type: "string", description: "O id ou o nome do aparelho." },
        quando: { type: "string", enum: Object.keys(VERB), description: "O que o aparelho faz. Sem isto, terminou." },
        modo: { type: "string", enum: MODES, description: "marca: a rotina aparece feita. lembra: a rotina só aparece no dia em que isso acontece. Sem isto, marca." },
        terminou: { type: "array", items: { type: "string" }, maxItems: 5, description: "Os estados do aparelho que querem dizer que terminou, quando o CronologIA não os conhece." },
        ligado_a_partir_de: { type: "number", description: `Só na tomada que mede: a partir de quantos watts o aparelho está trabalhando. Sem isto, ${ENABLE_W}.` },
        tirar: { type: "boolean" },
      },
      ["rotina"],
    ),
  },
];

const rows = (devices) => devices.flatMap((a) => a.opcoes.map((o) => ({ ...o, aparelho: [a.nome, o.nome].filter(Boolean).join(" · ") })));
const PAGE = 60;
/** Os da lista; com mais, diz quantos faltam e como pedir. */
const names = (l) => l.slice(0, PAGE).map((o) => `${o.aparelho} (${o.id}, ${o.faz})`).join("; ") + (l.length > PAGE ? `; e mais ${l.length - PAGE} (mande quando, ou o nome do aparelho)` : "");

/** A resposta da ferramenta. find(id): a rotina da agenda, {raw}; fail: o erro que volta para a IA. */
export async function routineDevice(a, { devices, find, fail }) {
  const { raw } = await find(a.rotina);
  const k = parseKind(raw.description);
  if (!k || k.kind !== "rotina") throw fail("rotina: o id de uma rotina da casa, de cronologia_cadastros.");
  if (a.tirar === true) {
    devices.guarda(raw, null);
    return `«${raw.summary}»: sem aparelho.`;
  }
  const [correct, otherItems] = [rows(await devices.lista()), rows(await devices.lista(true))];
  const wants = String(a.aparelho || "").trim();
  if (!wants) return `Dizem quando terminam, abrem ou desligam: ${names(correct.filter((o) => !a.quando || o.faz === a.quando)) || "nenhum"}. Dizem o estado com palavras que o CronologIA não conhece (mande terminou): ${names(otherItems) || "nenhum"}.`;
  const does = a.quando || "terminou";
  const finds = (l) => l.find((o) => o.id === wants && o.faz === does) || l.find((o) => foldText(o.aparelho) === foldText(wants) && o.faz === does);
  const o = finds(correct) || finds(otherItems);
  if (!o) throw fail(`«${wants.slice(0, 120)}» não diz quando ${VERB[does]}. Sem aparelho, esta ferramenta lista os que servem.`);
  let states = [];
  if (o.palavras && (a.terminou !== undefined || !correct.includes(o))) {
    const teve = (await devices.estados(o.id)).map((x) => x.estado);
    states = (Array.isArray(a.terminou) ? a.terminou : []).map((x) => teve.find((y) => foldText(y) === foldText(x))).filter(Boolean);
    if (!states.length) throw fail(teve.length ? `terminou: diga qual destes estados de ${o.aparelho} quer dizer que acabou: ${teve.join(", ")}.` : `${o.aparelho}: nenhum estado encontrado. Use o aparelho uma vez antes.`);
  }
  const watts = a.ligado_a_partir_de;
  if (watts !== undefined && (!("watts" in o) || !(watts > 0 && watts <= MAX_W))) throw fail(`ligado_a_partir_de: os watts, até ${MAX_W}, e só na tomada que mede.`);
  const choice = { id: o.id, faz: does, modo: a.modo || "marca", aparelho: o.aparelho, ...(states.length ? { estados: states } : {}), ...(watts ? { ligado: watts } : {}) };
  devices.guarda(raw, choice);
  return `«${raw.summary}»: ${sentenceFrom(choice)}${states.length ? ` Terminou é: ${states.join(", ")}.` : ""}`;
}
