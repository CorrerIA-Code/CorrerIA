/* Os bancos mais comuns, da tabela do servidor (services/known_banks.py): os nomes que o Novo banco sugere, o código de cada um e a página de ofertas. */
import { noAccent } from "../components/photos.js";
import { banksTable } from "./outside-rules.js";

export const bankNames = () => banksTable().sugestoes;
export const commonBanks = () => banksTable().bancos.map(({ codigo: code, ispb, nome: name }) => ({ codigo: code, ispb, nome: name, oficial: '', comum: true }));
/* a página de ofertas do banco com este nome (igual ao rate_opportunities.py: pagina_pronta) */
export function readyPage(name) {
  const n = noAccent(name).replace(/[^a-z0-9]+/g, ' ').trim().replace(/^banco /, '');
  const bank = banksTable().bancos.find(b => (b.apelidos || []).some(a => n === a || n.startsWith(a + ' ')));
  return bank ? bank.ofertas : '';
}
