/* As listas e os valores fixos da tela. */
import { PALETA, corDoDia } from "../shared/palette.js";
import { S } from "./state.js";

export const DEMO = !!window.GERENCIA_DEMO;
export const noCelular = () => typeof matchMedia === 'function' && matchMedia('(hover: none) and (pointer: coarse)').matches;
export const VERSAO = '1.239.0';

// ordem para sugerir cor a um banco novo
export const CORES_BANCO = ['#62B5FF', '#B99BFF', '#4ED3A6', '#FFA23E', '#FF77A9', '#F2C14E', '#FF8A65', '#3CCBDA', '#FF5A4F', '#8F9BFF', '#8BD45F', '#B5B9C2'];
export const rgbHex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
// as cores das categorias e dos bancos são as da Aparência; uma cor de antes, fora dela, fica guardada e aparece marcada na mais próxima
export const corNaPaleta = h => {
  if (!/^#[0-9a-f]{6}$/i.test(String(h || ''))) return '';
  const c = rgbHex(h), d = x => rgbHex(x).reduce((s, v, i) => s + (v - c[i]) ** 2, 0);
  return PALETA.map(p => p.fill).reduce((m, x) => (d(x) < d(m) ? x : m));
};
export const letraDaCor = h => PALETA.find(c => c.fill === corNaPaleta(h)).ink;
// a cor do dia (a conta é a do calc.cor_do_dia)
export const hexDoDia = d => PALETA.find(c => c.id === corDoDia(d)).fill;
export const BANCOS_COMUNS = ['Nubank', 'Itaú', 'Bradesco', 'Banco do Brasil', 'Caixa', 'Santander', 'Inter', 'BTG Pactual',
  'XP', 'C6 Bank', 'Sicredi', 'Sicoob', 'Mercado Pago', 'PicPay', 'Rico', 'Banrisul', 'Safra', 'Viacredi'];
// O código, o ISPB e o nome como a gente fala dos mais comuns (os mesmos do brasilapi.COMUNS); a lista inteira vem do servidor (BrasilAPI) quando o
// Novo banco abre
export const BANCOS_BR = [['001', '00000000', 'Banco do Brasil'], ['004', '07237373', 'Banco do Nordeste'], ['021', '28127603', 'Banestes'],
  ['033', '90400888', 'Santander'], ['041', '92702067', 'Banrisul'], ['070', '00000208', 'BRB'], ['077', '00416968', 'Inter'],
  ['085', '05463212', 'Ailos'], ['102', '02332886', 'XP Investimentos'], ['104', '00360305', 'Caixa'], ['121', '10664513', 'Agibank'],
  ['133', '10398952', 'Cresol'], ['136', '00315557', 'Unicred'], ['197', '16501555', 'Stone'], ['208', '30306294', 'BTG Pactual'],
  ['212', '92894922', 'Banco Original'], ['237', '60746948', 'Bradesco'], ['260', '18236120', 'Nubank'], ['290', '08561701', 'PagBank'],
  ['323', '10573521', 'Mercado Pago'], ['336', '31872495', 'C6 Bank'], ['341', '60701190', 'Itaú'], ['348', '33264668', 'Banco XP'],
  ['380', '22896431', 'PicPay'], ['403', '37880206', 'Cora'], ['422', '58160789', 'Safra'], ['623', '59285411', 'Banco Pan'],
  ['655', '59588111', 'Banco BV'], ['748', '01181521', 'Sicredi'], ['756', '02038232', 'Sicoob']]
  .map(([codigo, ispb, nome]) => ({ codigo, ispb, nome, oficial: '', comum: true }));

// O ícone de cada escolha em botões (todo botão com texto tem ícone, padrão da família)
export const SEG_IC = { investido: 'wallet', gasto: 'card', plano: 'repeat', mes: 'calendar-days', ano: 'calendar', nunca: 'x', milhas: 'plane', trechos: 'plane',
  contagem: 'list-checks', saldo: 'wallet', vantagem: 'gift', BRL: 'wallet', USD: 'wallet', 6: 'calendar', 12: 'calendar', 24: 'calendar' };
export const TIPO_IC = { cdb: 'bank', lci: 'bank', tesouro: 'bank', poupanca: 'wallet', caixinha: 'package', fundo: 'layers', acoes: 'trend', fii: 'home', ouro: 'zap',
  dinheiro: 'wallet', bens: 'sofa', previdencia: 'clock', outro: 'dots' };
// Os tipos com código na bolsa e cotação (o KINDS do stock_quotes.py)
export const PAPER_KINDS = ['acoes', 'fii'];
export const TIPOS = [
  { id: 'cdb', nome: 'CDB', p: { indexador: 'cdi_pct', taxa: 100, liquidez: 'vencimento' } },
  { id: 'lci', nome: 'LCI/LCA', p: { indexador: 'cdi_pct', taxa: 90, liquidez: 'vencimento' } },
  { id: 'tesouro', nome: 'Tesouro', p: { indexador: 'selic_mais', taxa: 0, liquidez: 'diaria' } },
  { id: 'poupanca', nome: 'Poupança', p: { indexador: 'poupanca', taxa: 0, liquidez: 'diaria' } },
  { id: 'caixinha', nome: 'Caixinha', p: { indexador: 'cdi_pct', taxa: 100, liquidez: 'diaria' } },
  { id: 'fundo', nome: 'Fundo', p: { indexador: 'cdi_pct', taxa: 100, liquidez: 'diaria' } },
  { id: 'acoes', nome: 'Ações', p: { indexador: 'estimado', taxa: 10, liquidez: 'diaria' } },
  { id: 'fii', nome: 'Fundo imobiliário', p: { indexador: 'estimado', taxa: 10, liquidez: 'diaria' } },
  { id: 'ouro', nome: 'Ouro', p: { indexador: 'estimado', taxa: 10, liquidez: 'diaria' } },
  { id: 'dinheiro', nome: 'Dinheiro', p: { indexador: 'parado', taxa: 0, liquidez: 'diaria' } },
  { id: 'bens', nome: 'Bens', p: { indexador: 'deprecia', taxa: 10, liquidez: 'diaria' } },
  { id: 'previdencia', nome: 'Previdência', p: { indexador: 'cdi_pct', taxa: 95, liquidez: 'vencimento' } },
  { id: 'outro', nome: 'Outro', p: { indexador: 'pre', taxa: 12, liquidez: 'vencimento' } },
];

export const IDX = [
  { id: 'cdi_pct', nome: '% do CDI', suf: '% do CDI', ph: '100', taxa: true },
  { id: 'cdi_mais', nome: 'CDI +', pre: 'CDI +', suf: '% a.a.', ph: '1,5', taxa: true },
  { id: 'pre', nome: 'Prefixado', suf: '% a.a.', ph: '13,5', taxa: true },
  { id: 'ipca_mais', nome: 'IPCA +', pre: 'IPCA +', suf: '% a.a.', ph: '7', taxa: true },
  { id: 'selic_mais', nome: 'Selic +', pre: 'Selic +', suf: '% a.a.', ph: '0', taxa: true, zero: true },
  { id: 'poupanca', nome: 'Poupança' },
  { id: 'estimado', nome: 'Estimado', suf: '% a.a.', ph: '10', taxa: true },
  { id: 'parado', nome: 'Sem rendimento' },
  { id: 'deprecia', nome: 'Perde valor', oculto: true },
];
// perda de valor por ano dos bens, por categoria (as mesmas do InventarIA, e Veículos); muda em Configurações › Opções
const BENS_CATS = [['imoveis', 'Imóveis', 0], ['veiculos', 'Veículos', 15], ['eletronicos', 'Eletrônicos', 20], ['moveis', 'Móveis', 10], ['decoracao', 'Decoração e arte', 5],
  ['colecao', 'Colecionáveis', 0], ['cozinha', 'Cozinha e bar', 10], ['texteis', 'Tapetes e têxteis', 15], ['plantas', 'Plantas', 0], ['livros', 'Livros e jogos', 5],
  ['pets', 'Pets', 15], ['saude', 'Saúde', 10], ['vestuario', 'Roupas e calçados', 25], ['utilidades', 'Utilidades', 10], ['outros', 'Outros', 10]];
// As categorias dos bens são as do InventarIA (lá dá para renomear, criar e excluir), mais Imóveis e Veículos;
// sem o InventarIA, as de costume. Categoria nova começa perdendo 10% ao ano.
export function catsBens() {
  const inv = S.bens && S.bens.ok && S.bens.todas && S.bens.todas.length ? S.bens.todas.map(c => [c.id, c.nome, c.taxa]) : null;
  if (!inv) return BENS_CATS;
  const extra = BENS_CATS.filter(([k]) => (k === 'imoveis' || k === 'veiculos') && !inv.some(c => c[0] === k));
  return [...extra, ...inv];
}
export const nomeCatBem = k => (catsBens().find(c => c[0] === k) || BENS_CATS.find(c => c[0] === k) || [k, (S.bens && S.bens.categorias || []).find(c => c.id === k)?.nome || 'Outros'])[1];
export function taxaBem(k) {
  const v = (S.d.ajustes.bens_taxas || {})[k];
  return v != null && v !== '' && !isNaN(+v) ? +v : ((BENS_CATS.find(c => c[0] === k) || [])[2] ?? 10);
}

export const INDICES_PADRAO = { cdi: 13.65, selic: 13.75, ipca: 4.58, tr: 0.17, auto: true, fonte: 'padrao', atualizado_em: null, datas: {}, erro: null };
export const AJUSTES_PADRAO = { tema: 'auto', cor: '#62B5FF', cor_dia: true, corrigir: true, sensores: false, sensores_v: 2, ia_entidade: '', ia_fotos: '', ia_pesquisa: '', voz_motor: '', bens: true, bens_taxas: {}, dicas_fora: [], integracao: true, ia: true, dicas: true, prever_dia: true,
  op_cdi: null, op_pre: null, op_ipca: null, op_aviso: false, op_para: [], op_hora: '10:00', op_dias: 1, op_simular: 10000,
  mes_fecha: 'ultimo', mes_dia: 10, mes_fixo: '', dividir: false, reembolsos: false, pix: {}, financia: false, reserva_meta: 6, ano_inv: '', ano_conta: [], hora_on: false, hora_fixo: '', hora_valor: 0, hora_mes: 160, hora_aviso: false, hora_aviso_hora: '18:00', hora_aviso_dias: [1, 2, 3, 4, 5], hora_aviso_para: [], hora_folgas: [], en_cada: 0, en_aviso: false, en_para: [],
  ben_auto: false, ben_dias: 30, ben_hora: '10:00', ben_para: [], oportunidades: true, graficos_ordem: [], graficos_ocultos: [], agora_ordem: [], agora_ocultos: [], relatorio_ordem: [], relatorio_ocultos: [], backup_auto: true, avisos_vistos: [],
  conta_aviso: false, conta_aviso_para: [], conta_aviso_hora: '09:00', conta_aviso_dias: 1, inv_aviso: false, inv_aviso_para: [] };

/* ------------------------------------------------------------------ util */
export const $ = (s, el = document) => el.querySelector(s);
export const $$ = (s, el = document) => [...el.querySelectorAll(s)];
