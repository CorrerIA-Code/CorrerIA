/* O provedor de um e-mail, da tabela do servidor (services/mail_servers.py): por onde se lê, que senha ele aceita e onde se cria a de app. */
import { mailTable } from "./outside-rules.js";

const matches = (domain, pattern) => domain === pattern || (pattern.endsWith('.*') && domain.startsWith(pattern.slice(0, -1)) && /^[a-z]{2,3}(\.[a-z]{2})?$/.test(domain.slice(pattern.length - 1)));

export const isWholeEmail = email => /@.+\../.test(email || '');
/* null: a pessoa escreve o servidor */
export function providerOf(email) {
  const domain = String(email || '').split('@').pop().trim().toLowerCase();
  return mailTable().provedores.find(p => p.dominios.some(d => matches(domain, d))) || null;
}
/* Um que aceita a senha de app, para dar de exemplo */
export const appPasswordProvider = except => mailTable().provedores.find(p => p.senha === 'app' && p.nome !== except) || null;
export const refusesPassword = p => !!p && p.senha === 'nao';
/* Igual ao no_password_text do servidor */
export function noPasswordText(p) {
  const other = appPasswordProvider(p.nome);
  return `O ${p.nome} não deixa o GerencIA entrar com senha. Encaminhe as faturas para um e-mail de outro provedor${other ? `, como o ${other.nome},` : ''} e ligue esse e-mail aqui.`;
}
