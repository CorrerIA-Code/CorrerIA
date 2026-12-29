/* Os bancos mais comuns, da tabela do servidor (services/known_banks.py): os nomes que o Novo banco sugere, o código de cada um e a página de ofertas. */
import { semAcento } from "../components/photos.js";
import { banksTable } from "./outside-rules.js";

export const bankNames = () => banksTable().sugestoes;
export const commonBanks = () => banksTable().bancos.map(({ codigo, ispb, nome }) => ({ codigo, ispb, nome, oficial: '', comum: true }));
/* a página de ofertas do banco com este nome (igual ao rate_opportunities.py: pagina_pronta) */
export function paginaPronta(nome) {
  const n = semAcento(nome).replace(/[^a-z0-9]+/g, ' ').trim().replace(/^banco /, '');
  const bank = banksTable().bancos.find(b => (b.apelidos || []).some(a => n === a || n.startsWith(a + ' ')));
  return bank ? bank.ofertas : '';
}
