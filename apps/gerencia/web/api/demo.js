/* O servidor de mentira da demonstração. */
import { addDias } from "../components/date-field.js";
import { semAcento } from "../components/photos.js";
import { iaOn } from "../components/search.js";
import { INDICES_PADRAO } from "../core/constants.js";
import { S } from "../core/state.js";
import { carimbarPagos, mesesFixo, pagosDe, ymHoje } from "../helpers/cash-math.js";
import { addMeses, clone, hoje, iso, uid } from "../helpers/format.js";
import { TABLES_BUNDLED } from "../helpers/investment-tax.js";
import { commonBanks } from "../helpers/known-banks.js";
import { registrarHistorico, totais } from "../helpers/investments-math.js";
import { acharInvSaldo, donoDe } from "../screens/ai-reader.js";
import { origensLote } from "../screens/benefit-cards.js";
import { origemBeneficio, simOrigem } from "../screens/benefits.js";
import { comprasOn, openFinanceOn, regraEmail } from "../screens/bill-emails.js";
import { CHAT_DEMO, chatDemo } from "../screens/chat.js";
import { round2 } from "../screens/entry-form-parts.js";
import { bensDemo, oportDemo, usoCartoesDemo } from "../screens/house-goods.js";
import { promosDemo } from "../screens/promotions.js";
import { lancsContados } from "../screens/settings-data.js";
import { daCasa } from "../shared/house.js";
import { BEN_EXEMPLO, BEN_MEMORIA, MILHAS_EXEMPLO, MILHAS_PAGINA, simBeneficios, simMetas, simMilhas, simProximo } from "./demo-benefits.js";
import { gerarExemplo } from "./demo-data.js";

export function apiDemo() {
  let d = null;
  const espera = ms => new Promise(r => setTimeout(r, ms));
  return {
    async state() { d = d || gerarExemplo(); return Object.assign(clone(d), { usuario: 'Ana', energia_auto: this._en && this._en.ligado ? this._en.fixo : '' }); },
    async previsao() { return null; },
    async refreshTables() { return { changed: [], failed: 0, tables: TABLES_BUNDLED }; },
    // a conta de luz pelo consumo: na prévia, um medidor e um consumo de exemplo (a conta é a do energy_meter.py)
    async energia() {
      const e = this._en = this._en || { ligado: false, fixo: '', sensor: '', preco: 0, extra: 0, onde: '', tarifa: null, ultimo: null, erro: '', hora: { ligado: false, de: '', ini: 0 } };
      e.bandeira = e.ligado ? { mes: ymHoje(), nome: 'amarela', valor: 0.01885 } : null;
      // a luz por horário: uma distribuidora e uma conta de exemplo (a de verdade é a do aneel.py)
      const H = e.hora = e.hora || { ligado: false, de: '', ini: 0 }, pronta = H.ligado && H.de && H.ini && e.sensor && e.preco, kwh = 780, hoje = round2(kwh * e.preco), hora = round2(hoje * (H.ini === 1110 ? 1.06 : 0.93));
      Object.assign(H, { nome: 'Distribuidora Exemplo', lista: H.ligado ? [{ id: 'EXEMPLO', nome: 'Distribuidora Exemplo' }, { id: 'OUTRA', nome: 'Luz da Serra' }] : [], erro: '',
        da_lista: H.de === 'EXEMPLO' ? 1110 : 0, lida: '2026-12-26', fonte: 'https://www.gov.br/aneel/pt-br/centrais-de-conteudos/relatorios-e-indicadores/tarifas-e-informacoes-economico-financeiras', mudou: H.mudou || '',
        conta: pronta ? { meses: 3, kwh, hoje, hora, cara: H.ini === 1110 ? 27 : 16, vale: hora < hoje ? 'sim' : 'nao' } : null });
      return Object.assign({}, e, { fixos: (d ? d.recorrencias : []).filter(r => r.tipo !== 'receita' && !r.fim).map(r => ({ id: r.id, nome: r.descricao })),
        medidores: [{ id: 'sensor.energia_da_casa', nome: 'Energia da casa · Quadro de luz · Lavanderia' }, { id: 'sensor.consumo_geladeira', nome: 'Consumo total · Geladeira · Cozinha' }], disponivel: true, ia: !d || d.ajustes.ia !== false });
    },
    async energiaMudar(c) {
      const e = (await this.energia(), this._en), num = v => Number(String(v).replace(/[^0-9,.]/g, '').replace(',', '.')) || 0;
      if (c.buscar_preco) { if (String(c.onde || '').trim().length < 3) throw new Error('Diga a cidade (ou a distribuidora), como Campinas, SP.'); Object.assign(e, { onde: c.onde.trim(), preco: 0.98, tarifa: { distribuidora: 'Distribuidora Exemplo', bandeira: 'verde', como: '0,76 com os impostos de exemplo', fonte: '' } }); }
      for (const k of ['fixo', 'sensor', 'onde']) if (k in c) e[k] = c[k];
      if ('preco' in c) { const p = num(c.preco); if (c.preco !== '' && !(p >= 0.01 && p <= 10)) throw new Error('O preço do kWh fica entre R$ 0,01 e R$ 10,00.'); e.preco = p; }
      if ('extra' in c) { const x = num(c.extra); if (!(x >= 0 && x <= 200)) throw new Error('O percentual a mais vai de 0 a 200.'); e.extra = x; }
      if (c.hora_conferida || 'hora_ini' in c) e.hora.mudou = '';
      if ('hora' in c) e.hora.ligado = !!c.hora;
      if ('hora_de' in c) Object.assign(e.hora, { de: c.hora_de, propria: false, ini: c.hora_de === 'EXEMPLO' ? 1110 : 0 });
      if ('hora_ini' in c) Object.assign(e.hora, { propria: !!c.hora_ini, ini: +c.hora_ini || (e.hora.de === 'EXEMPLO' ? 1110 : 0) });
      if ('ligado' in c) { if (c.ligado && !(e.fixo && e.sensor && e.preco)) throw new Error('Antes de ligar, escolha o fixo, o medidor e o preço do kWh.'); e.ligado = !!c.ligado; }
      if (e.ligado) {
        const h = new Date(), dias = new Date(h.getFullYear(), h.getMonth() + 1, 0).getDate(), passou = Math.max(1, h.getDate() - 1 + (h.getHours() * 60 + h.getMinutes()) / 1440), kwh = 120;
        const atual = kwh * e.preco * (1 + e.extra / 100);
        e.ultimo = { kwh, atual: Math.round(atual * 100) / 100, projetado: Math.round(atual * dias / passou * 100) / 100, dia: h.getDate(), dias, kwh_projetado: Math.round(kwh * dias / passou * 10) / 10, pago: false };
      }
      return this.energia();
    },
    async pix() { throw new Error('Na prévia, o QR Code não aparece.'); },
    // o câmbio: na prévia, cotações de exemplo, sem buscar nada
    async bancosLista() { return { bancos: commonBanks() }; },
    async cambio() { const data = new Date().toISOString().slice(0, 10); return { moedas: { USD: { valor: 5.04, data }, EUR: { valor: 5.52, data }, GBP: { valor: 6.41, data } }, buscado_em: data }; },
    // as cotações da B3: na prévia, a chave fica na memória da página e nada é buscado
    async cotacoes() { const t = this._brapi || ''; return { tem: !!t, fim: t ? '••••' + t.slice(-4) : '', atualizado_em: this._brapiEm || '', erro: '', papeis: (d ? d.investimentos : []).filter(i => i.ticker && +i.qtd > 0).length }; },
    // a cota dos fundos: na prévia, três fundos inventados e uma cota de exemplo
    async fundos() { const l = (d ? d.investimentos : []).filter(i => i.cnpj && +i.qtd > 0); return { ligado: !!this._fundos, fundos: l.length, sem_cota: [], paradas: [], consulta: 'https://www.gov.br/investidor/pt-br/ferramentas/consulta-a-fundos', dia: l.length ? iso(addDias(hoje(), -3)) : '', atualizado_em: '', erro: '' }; },
    async fundosMudar(c) {
      if ('procurar' in c) {
        const q = semAcento(c.procurar);
        return { itens: ['LUME RENDA FIXA FIF RESP LIMITADA', 'LUME AÇÕES FIF RESP LIMITADA', 'BRISA MULTIMERCADO FIF RESP LIMITADA'].map((nome, k) => ({ cnpj: '0000000000019' + k, subclasse: '', nome })).filter(x => semAcento(x.nome).includes(q) || x.cnpj.startsWith(q)), mais: false };
      }
      if ('ligado' in c) this._fundos = c.ligado;
      for (const i of d.investimentos) if (this._fundos && i.cnpj && +i.qtd > 0) Object.assign(i, { valor: Math.round(i.qtd * 1234.56) / 100, data_valor: iso(addDias(hoje(), -3)), cotacao: { preco: 12.3456, em: iso(addDias(hoje(), -3)) } });
      return this.fundos();
    },
    async cotacoesMudar(c) {
      if (c.apagar) { this._brapi = ''; this._brapiEm = ''; }
      else if (c.atualizar) this._brapiEm = new Date().toISOString();
      else { const t = String(c.token || '').trim(); if (t.length < 8 || /\s/.test(t)) throw new Error('Cole a chave da brapi (o token do painel dela).'); this._brapi = t; }
      return this.cotacoes();
    },  // a conta é do servidor: na prévia, o cartão fica sem a linha
    async save(c) {
      if (c.rev !== d.rev) { const e = new Error('conflito'); e.conflito = true; e.d = clone(d); throw e; }
      const antes = pagosDe(d);
      for (const k of ['bancos', 'investimentos', 'ajustes', 'exemplo', 'lancamentos', 'recorrencias', 'categorias', 'beneficios', 'metas', 'horas', 'cofrinhos', 'financiamentos']) if (k in c) d[k] = c[k];
      carimbarPagos(d, antes);
      if (c.substituir_historico) d.historico = c.historico || [];
      d.rev++; registrarHistorico(d); return clone(d);
    },
    async indices(v) {
      let mudou = false;
      for (const k of ['cdi', 'selic', 'ipca', 'tr']) if (k in v && v[k] !== d.indices[k]) { d.indices[k] = v[k]; mudou = true; }
      if (mudou) Object.assign(d.indices, { auto: false, fonte: 'manual', atualizado_em: new Date().toISOString(), erro: null });
      if ('auto' in v) d.indices.auto = !!v.auto;
      return clone(d);
    },
    async atualizarIndices() {
      await espera(700);
      Object.assign(d.indices, INDICES_PADRAO, { auto: d.indices.auto, fonte: 'bcb', atualizado_em: new Date().toISOString() });
      return clone(d);
    },
    async backup() { await espera(400); return { arquivo: `gerencia-${iso(hoje())}.zip`, pasta: 'share/gerencia' }; },
    async importar() { throw new Error('Na prévia não dá para importar arquivos.'); },
    async versoes() {
      const t = totais(d.investimentos, d).total;
      return [0.3, 2, 26].map((h, i) => ({ nome: 'v' + i, quando: new Date(Date.now() - h * 3600000).toISOString(), motivo: 'auto', lancamentos: lancsContados(d), investimentos: d.investimentos.length, total: t * (1 - i * 0.004) }));
    },
    async novidades() { return { versoes: window.GERENCIA_NOVIDADES || [] }; },  // as do CHANGELOG.md, que o build_preview.py põe na página
    async restaurar() { throw new Error('Na prévia não dá para restaurar versões.'); },
    async foto() { await espera(200); return { arquivo: `demo-${uid()}.jpg` }; },
    async iaStatus() { return { pronta: true, entidades: [{ id: 'ai_task.google_ai_task', nome: 'Google AI Task', imagens: true }], selecionada: '' }; },
    async bens() { return bensDemo(); },
    async usoCartoes() { return usoCartoesDemo(); },
    async bensAtualizar() { return bensDemo(); },
    async dicas() {
      // Na prévia: preços conferidos nas páginas oficiais em 18/10/2026 (no app, o servidor confere de novo a cada 30 dias)
      await espera(250);
      const F = [
        { id: 'nabucasa', nome: 'Home Assistant Cloud', re: /nabu ?casa|home assistant cloud/i, fonte: 'https://www.nabucasa.com/pricing/', dominio: 'nabucasa.com', planos: [{ plano: 'Mensal', moeda: 'USD', mensal: 6.5, anual: 65 }] },
        { id: 'spotify', nome: 'Spotify', re: /spotify/i, fonte: 'https://www.spotify.com/br-pt/premium/', dominio: 'spotify.com', planos: [{ plano: 'Premium Individual', moeda: 'BRL', mensal: 23.9, anual: 239 }, { plano: 'Premium Duo', moeda: 'BRL', mensal: 31.9, anual: 379 }, { plano: 'Premium Família', moeda: 'BRL', mensal: 40.9, anual: 490 }] },
        { id: 'microsoft365', nome: 'Microsoft 365', re: /microsoft ?365|office ?365/i, fonte: 'https://www.microsoft.com/pt-br/microsoft-365/buy/compare-all-microsoft-365-products', dominio: 'microsoft.com', planos: [{ plano: 'Personal', moeda: 'BRL', mensal: 51, anual: 509 }, { plano: 'Family', moeda: 'BRL', mensal: 60, anual: 599 }] },
      ];
      const dolar = 5.04, assinaturas = [], dicas = [];
      const anuais = new Set(d.recorrencias.filter(r => mesesFixo(r) >= 12 && !r.fim).map(r => (F.find(x => x.re.test(r.descricao || '')) || {}).id));
      for (const r of d.recorrencias) {
        if (r.tipo === 'receita' || r.fim) continue;
        const f = F.find(x => x.re.test(r.descricao || ''));
        const n = mesesFixo(r), valor = round2(+r.valor * (n < 12 ? 1 : 12) / n);  // por mês, ou por ano
        if (!f || (n < 12 && anuais.has(f.id))) continue;
        const b = { chave: 'r:' + r.id, rid: r.id, origem: 'fixo', servico: f.id, nome: f.nome, descricao: r.descricao, valor, freq_anual: n >= 12,
          conta: r.conta, cartao: !!r.cartao, categoria: r.categoria, dia: r.dia, fonte: f.fonte, dominio: f.dominio, conferido: '2026-10-18' };
        if (b.freq_anual) { assinaturas.push(Object.assign(b, { status: 'ja_anual', texto: 'Já está no plano anual.' })); continue; }
        const p = f.planos.find(q => { const k = valor / (q.mensal * (q.moeda === 'USD' ? dolar : 1)); return q.moeda === 'USD' ? k >= 0.97 && k <= 1.25 : k >= 0.95 && k <= 1.06; });
        if (!p) { assinaturas.push(Object.assign(b, { status: 'plano_nao_bate', texto: 'O valor que você paga não bate com nenhum plano da página.' })); continue; }
        const pc = 1 - p.anual / (12 * p.mensal), eco = round2(12 * valor * pc);
        if (pc < 0.03 || eco < 10) { assinaturas.push(Object.assign(b, { status: 'sem_vantagem', texto: 'O plano anual custa quase o mesmo que pagar por mês.' })); continue; }
        const x = Object.assign(b, { status: 'ok', texto: 'Dá para economizar no plano anual.', plano: p.plano, moeda: p.moeda, mensal: p.mensal, anual: p.anual, pct: Math.round(pc * 1000) / 10,
          economia_ano: eco, preco_anual: p.moeda === 'BRL' ? p.anual : round2(12 * valor * (1 - pc)), estimado: p.moeda !== 'BRL' });
        assinaturas.push(x);
        dicas.push(Object.assign({ id: 'anual:' + x.chave }, x));
      }
      dicas.sort((a, b) => b.economia_ano - a.economia_ano);
      return { dicas, assinaturas, conferindo: false, catalogo: ['Home Assistant Cloud', 'Claude', 'Spotify', 'Microsoft 365', 'Deezer'], dolar: { valor: dolar, data: '14/10/2026' } };
    },
    async dicasConferir() { await espera(900); return this.dicas(); },
    // oportunidades na prévia: taxas de exemplo do Tesouro Direto (inventadas) e uma página de ofertas de um banco inventado
    async oportunidades() { await espera(200); return oportDemo(); },
    async oportConferir() { await espera(700); return oportDemo(); },
    async oportTestar() { throw new Error('Na prévia o aviso não é enviado.'); },
    // assinaturas em promoção na prévia: serviços e preços inventados
    async promocoes() { await espera(200); return promosDemo(); },
    async promosConferir() { await espera(700); return promosDemo(); },
    // benefícios lidos pela IA na prévia: a IA simulada (igual à do servidor); a página e as imagens viram um exemplo inventado
    async beneficiosLer(c) {
      await espera(600);
      const t = String(c.texto || '').trim(), url = !c.anexo && !c.anexos && /^(https?:\/\/)?(www\.)?[a-z0-9-]+(\.[a-z0-9-]+)+(\/\S*)?$/i.test(t);
      const memoria = !t && !c.anexo && !c.anexos;  // só o banco e o nível: o que a IA "sabe" (um exemplo inventado)
      const fonte = memoria ? BEN_MEMORIA : c.anexo || c.anexos || url ? BEN_EXEMPLO : t, itens = simBeneficios(fonte);
      const prox = String(c.origem || '').startsWith('conta:') ? simProximo(fonte) : null;
      const metas = simMetas(fonte).filter(m => !(prox && m.tipo === 'investido' && m.valor === prox.valor));
      if (!itens.length && !metas.length && !prox) throw new Error('A IA não achou benefícios nem oportunidades aqui.');
      if (!c.origem) for (const x of itens.concat(metas)) {  // Sem De onde vêm, a de cada um pelo nome escrito
        const o = simOrigem([x.nome, x.ganha, x.plano, x.obs, x.trecho].join(' '));
        if (o) Object.assign(x, { origem: o, de: origemBeneficio({ origem: o }).nome });
      }
      return Object.assign({ beneficios: itens, oportunidades: metas, recusados: 0, origem: c.origem || '' }, prox ? { proximo: prox } : {}, memoria ? { memoria: true } : {});
    },
    // O Procurar de todos na prévia: a IA simulada (o beneficiosLer daqui), um por vez, em segundo plano
    async beneficiosLote() { await espera(100); return clone(this._lb || { lote: null, achados: {} }); },
    async beneficiosLoteComecar(c) {
      await espera(100);
      // Nas metas (o Para ganhar mais), os que faltam são os sem oportunidade
      const lb = this._lb = this._lb || { lote: null, achados: {} }, todas = origensLote(c.grupo), tem = new Set((c.grupo === 'metas' ? S.d.metas : S.d.beneficios).map(b => b.origem));
      const lista = c.origens ? todas.filter(([o]) => c.origens.includes(o)) : todas.filter(([o]) => !tem.has(o) && !lb.achados[o]);
      if (!lista.length) throw new Error(c.origens ? 'Escolha pelo menos um.' : ({ cartoes: 'Todos os cartões já têm benefícios.', metas: 'Todos já têm oportunidades.' })[c.grupo] || 'Todos já têm benefícios.');
      if (!(lb.lote && lb.lote.andando)) {
        const l = lb.lote = { grupo: c.grupo, total: lista.length, feitos: 0, achou: 0, sem: 0, falhou: 0, atual: '', andando: true, erro: '' };
        (async () => {
          for (const [o, nome] of lista) {
            if (l.parar) break;
            l.atual = nome;
            try { lb.achados[o] = Object.assign(await this.beneficiosLer({ origem: o }), { nome, em: new Date().toISOString() }); l.achou++; } catch { l.sem++; }
            l.feitos++;
          }
          delete l.parar;
          Object.assign(l, { andando: false, atual: '', fim: new Date().toISOString() });
        })();
      }
      return clone(lb);
    },
    async beneficiosLoteParar() { const lb = this._lb || { lote: null, achados: {} }; if (lb.lote && lb.lote.andando) lb.lote.parar = true; return clone(lb); },
    async beneficiosAchadoTirar(o) { const lb = this._lb = this._lb || { lote: null, achados: {} }; delete lb.achados[o]; return clone(lb); },
    // o que é um benefício, na prévia: a IA simulada (beneficios.explicado_simulado), sem site
    async beneficiosExplicar(c) { await espera(400); return { descricao: `${String(c.nome || '').trim()}: benefício de exemplo, explicado pela IA simulada.` }; },
    // milhas lidas pela IA na prévia: a IA simulada (igual à do servidor, milhas.simulados); a imagem vira um exemplo inventado
    async milhasLer(c) {
      await espera(600);
      const t = String(c.texto || '').trim(), url = !c.anexo && !c.anexos && /^(https?:\/\/)?(www\.)?[a-z0-9-]+(\.[a-z0-9-]+)+(\/\S*)?$/i.test(t);
      const r = simMilhas(c.anexo || c.anexos ? MILHAS_EXEMPLO : url ? MILHAS_PAGINA : t);
      if (!Object.keys(r).length) throw new Error('A IA não achou milhas aqui.');
      if (url) r.url = /^https?:/i.test(t) ? t : 'https://' + t;
      return Object.assign(r, { recusados: 0 });
    },
    // na prévia não há Home Assistant: as pessoas da casa são inventadas e o aviso não sai
    async acesso(corpo) {
      this._ac = Object.assign(this._ac || { todos: false, quem: [] }, corpo || {});
      return { administra: true, todos: this._ac.todos, logins: [['ana', 'Ana', true], ['beto', 'Beto', false], ['tablet', 'Tablet da sala', false]].map(([id, nome, admin]) => ({ id, nome, admin, pode: admin || this._ac.quem.includes(id) })) };
    },
    async avisoPessoas() { return { pessoas: [{ id: 'person.ana', nome: 'Ana', celular: true, eu: true }, { id: 'person.beto', nome: 'Beto', celular: false, eu: false }] }; },
    async avisoTestar() { throw new Error('Na prévia o aviso não é enviado.'); },
    // na prévia as senhas ficam só na memória (inventadas, nunca as de verdade)
    async senhas() { return { senhas: (this._senhas || []).map(x => ({ id: x.id, nome: x.nome, fim: '••••' + (x.senha.length >= 4 ? x.senha.slice(-2) : '') })) }; },
    async senhaNova(nome, senha) { if (!String(senha || '').trim()) throw new Error('Digite a senha.'); (this._senhas = this._senhas || []).push({ id: uid(), nome: nome || 'Senha', senha: String(senha).trim() }); return this.senhas(); },
    async senhaApagar(id) { this._senhas = (this._senhas || []).filter(x => x.id !== id); return this.senhas(); },
    // os sensores do aviso do banco, como o compras_estado do servidor; os testes põem os deles em _sensores
    _noticeSensors() {
      const chosen = S.d.ajustes.compras_sensores || {}, all = this._sensores || [];
      return { sensores: all.filter(x => x.ent in chosen || x.sugestao).map(x => ({ ...x, on: x.ent in chosen, dono: x.pessoa, pessoa: chosen[x.ent] || x.pessoa })), outros: all.filter(x => !(x.ent in chosen) && !x.sugestao), pessoas: ['Ana', 'Beto'] };
    },
    // faturas por e-mail na prévia: sem Home Assistant, a lista fica na memória (vazia; os testes põem e-mails inventados)
    async emails() { const ligado = S.d.ajustes.email === true && iaOn(); return { ligado, conectada: ligado, caixas: ligado ? clone(this._caixas || []) : [], contas: ligado && daCasa().ha ? [{ id: 'imap-previa', nome: 'ana@exemplo.com', ok: true }] : null,
      ...(comprasOn() ? { compras: { ...this._noticeSensors(), nao_entendidos: clone(this._unread || []), aprendidos: clone(this._learned || []) } } : {}), ...(openFinanceOn() ? { bancos: clone(this._of || { tem: false, fim: '', atualizado_em: '', erro: '', trocar: false, bancos: [] }) } : {}), itens: clone((this._emails || []).filter(it => (regraEmail(it.endereco) || {}).acao !== 'nunca')) }; },
    // o Open Finance na prévia: qualquer chave serve, e o banco e as contas são inventados
    async bancosMudar(c) {
      const of = this._of = this._of || { tem: false, fim: '', atualizado_em: '', erro: '', trocar: false, bancos: [] }, cod = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
      if (c.apagar) this._of = null;
      else if ('conta' in c) of.bancos.forEach(b => b.contas.forEach(x => { if (x.id === c.conta) x.on = c.on; }));
      else if ('tirar' in c) of.bancos = of.bancos.filter(b => b.item !== c.tirar);
      else {
        if ('id' in c && !cod.test(String(c.id).trim())) throw new Error('Cole o Client ID do Meu Pluggy.');
        if ('segredo' in c && String(c.segredo).trim().length < 8) throw new Error('Cole o Client Secret do Meu Pluggy.');
        if (c.item && !cod.test(String(c.item).trim())) throw new Error('Cole o itemId da conexão, como está no Meu Pluggy.');
        if ('segredo' in c) Object.assign(of, { tem: true, fim: '••••' + String(c.segredo).trim().slice(-4), trocar: false, erro: '' });
        if (c.item) of.bancos.push({ item: String(c.item).trim(), nome: 'Banco Lua', situacao: 'ok', contas: [{ id: c.item + '1', nome: 'Conta corrente', final: '4321', cartao: false, on: true }, { id: c.item + '2', nome: 'Cartão Lua', final: '1234', cartao: true, on: true }] });
        if (of.bancos.length) of.atualizado_em = new Date().toISOString();
      }
      return this.emails();
    },
    // os avisos do banco na prévia: a resposta fica na memória, e a forma aprendida é a frase sem o que muda
    async bankNotice(c) {
      const x = (this._unread || []).find(n => n.id === c.id);
      if (c.esquecer) this._learned = (this._learned || []).filter(l => l.id !== c.esquecer);
      else if (c.dispensar) this._unread = [];
      else if (x) {
        this._unread = this._unread.filter(n => n !== x);
        this._learned = [{ id: uid(), banco: x.banco, forma: x.texto.replace(/R\$\s*[\d.]+,\d{2}/g, 'R$').replace(/[A-ZÀ-Ú]{2,}(\s+[A-ZÀ-Ú]{2,})*|••••|\d+/g, '…').toLowerCase().replace(/r\$/g, 'R$'), compra: c.resposta === 'compra' }, ...(this._learned || [])];
      }
      return this.emails();
    },
    async emailPdf() { throw new Error('Na prévia não há PDF.'); },
    async emailProcurar() { throw new Error('Na prévia não há caixa de entrada.'); },
    async emailConta(c) {
      if (c.tirar) this._caixas = (this._caixas || []).filter(x => x.id !== c.tirar);
      else {
        if (!/^\S+@\S+\.\S+$/.test(c.email || '')) throw new Error('Escreva o e-mail inteiro, como ana@exemplo.com.');
        if (!c.senha) throw new Error('Cole a senha de app.');
        this._caixas = (this._caixas || []).filter(x => x.nome !== c.email).concat([{ id: uid(), nome: c.email, ok: true, recusada: false, erro: '' }]);
      }
      return this.emails();
    },
    async emailAcao(acao, id) { const it = (this._emails || []).find(x => x.id === id); if (!it) throw new Error('Esse e-mail não está mais aqui.'); it.estado = acao === 'ler' ? 'lendo' : acao === 'feito' ? 'feito' : 'ignorado'; it.erro = ''; if (acao !== 'ler') delete it.resultado; return this.emails(); },
    async emailResto(id, resto) { const it = (this._emails || []).find(x => x.id === id); if (!it || !it.resultado) throw new Error('Esse e-mail não está mais aqui.');
      const r = it.resultado, L = (r.lancamentos || []).filter((_, k) => resto.lancamentos.includes(k)), I = (r.investimentos || []).filter((_, k) => resto.investimentos.includes(k));
      if (!L.length && !I.length) return this.emailAcao('feito', id);
      it.resultado = Object.assign({}, r, { lancamentos: L, investimentos: I }, resto.sem_fixo ? { sem_fixo: true } : {}); return this.emails(); },
    // a conversa com a IA na prévia: guardada na memória, com respostas de exemplo (chatDemo)
    async chat() { return { mensagens: clone(CHAT_DEMO) }; },
    async chatEnviar(c) {
      await espera(500);
      const anexos = (c.anexos || []).map(a => a.nome || 'foto.jpg');
      CHAT_DEMO.push(Object.assign({ id: uid(), papel: 'eu', texto: c.texto, fala: !!c.fala }, anexos.length ? { anexos } : {}), Object.assign({ id: uid(), papel: 'ia' }, chatDemo(c.texto, anexos.length)));
      CHAT_DEMO.splice(0, Math.max(0, CHAT_DEMO.length - 60));
      return { mensagens: clone(CHAT_DEMO) };
    },
    async chatAcao(id, grupo, estado) { const m = CHAT_DEMO.find(x => x.id === id); if (m) m.estado = Object.assign({}, m.estado, { [grupo]: estado }); return { mensagens: clone(CHAT_DEMO) }; },
    async chatLimpar() { CHAT_DEMO.length = 0; return { mensagens: [] }; },
    // a Memória da IA: na prévia, fica na memória da página
    async memoria() { this._mem = this._mem || [{ id: 'm1', texto: 'Padaria é sempre da categoria Alimentação', em: '2026-11-02T09:30:00-0300', app: 'GerencIA', quem: 'Ana' }]; return { lista: clone(this._mem), max: 60 }; },
    async memoriaMudar(c) {
      await this.memoria();
      if (c.acao === 'apagar') this._mem = this._mem.filter(x => x.id !== c.id);
      else {
        const t = String(c.texto || '').replace(/\s+/g, ' ').trim().slice(0, 240);
        if (t.length < 3) throw new Error('Escreva o que é para lembrar.');
        if (!this._mem.some(x => x.texto.toLowerCase() === t.toLowerCase())) this._mem.push({ id: 'm' + Date.now(), texto: t, em: new Date().toISOString(), app: 'GerencIA', quem: 'Ana' });
      }
      return { lista: clone(this._mem), max: 60 };
    },
    async vozStatus() {
      const opcoes = [{ id: 'stt.home_assistant_cloud', nome: 'Home Assistant Cloud', idioma: 'pt-BR', assistentes: ['Home Assistant'], preferido: true },
        { id: 'stt.google_ai_stt', nome: 'Google AI STT', idioma: 'pt-BR', assistentes: ['Gemini'], preferido: false }];
      const sel = opcoes.find(o => o.id === S.d.ajustes.voz_motor);
      return { pronta: true, nome: (sel || opcoes[0]).nome, selecionada: sel ? sel.id : '', opcoes };
    },
    async vozTexto() { await espera(900); return { texto: 'Gastei 45 reais no mercado hoje no cartão do Banco Lua e recebi 150 do João pelo Pix', nome: 'Home Assistant Cloud' }; },
    async iaUso() {
      const dia = k => iso(new Date(hoje().getTime() - (6 - k) * 864e5));
      const rec = [['fala', 'ok', 3.4, 1100, 0], ['caixa', 'ok', 9.2, 2400, 1], ['holerite', 'ok', 7.8, 2100, 1], ['precos', 'ok', 4.1, 1500, 0], ['invest', 'cota', 1.3, 900, 1]]
        .map(([kind, result, seconds, tokens, images], k) => ({ at: new Date(Date.now() - (k * 37 + 6) * 60000).toISOString(), kind, entity: 'ai_task.google_ai_task', result, seconds, tokens, images,
          ...(result === 'ok' ? {} : { error: 'O Home Assistant recusou o pedido: 429 Too Many Requests: limite de uso atingido' }) }));
      return { today: { calls: 5, errors: 0, quota: 1, tokens: 8000, images: 3, kinds: { fala: 1, caixa: 1, holerite: 1, precos: 1, invest: 1 }, entities: {} },
        week: { calls: 16, errors: 1, quota: 1, tokens: 29100, images: 9, kinds: { caixa: 6, precos: 4, fala: 2, holerite: 2, invest: 2 }, entities: { 'ai_task.google_ai_task': 15 } },
        month: { calls: 38, errors: 2, quota: 1, tokens: 71000, images: 22, kinds: {}, entities: { 'ai_task.google_ai_task': 38 } },
        days: [1, 3, 0, 2, 4, 1, 5].map((calls, k) => ({ day: dia(k), calls, errors: k === 3 ? 1 : 0, quota: k === 6 ? 1 : 0 })), recent: rec, sensor: 'sensor.gerencia_ia_hoje' };
    },
    async backups() {
      const b = k => ({ nome: `gerencia-${iso(new Date(hoje().getTime() - k * 864e5))}-2105.zip`, tamanho: 182000 - k * 1500, quando: new Date(Date.now() - k * 864e5 - 3 * 36e5).toISOString() });
      return { disponivel: true, backups: [b(0), b(7), b(14)] };
    },
    async restaurarBackup() { throw new Error('Na prévia não dá para restaurar backups.'); },
    async extrato() {
      await espera(400);
      const dia = n => { const x = new Date(hoje()); x.setDate(x.getDate() - n); return iso(x); };
      const l = (tipo, descricao, valor, n, id_banco) => ({ tipo, descricao, valor, data: dia(n), categoria: '', parcela_atual: 0, parcelas_total: 0, cartao: false, banco: '', situacao: 'feito', confianca: 'alta', id_banco });
      return { lancamentos: [l('receita', 'Pix recebido Beto', 300, 9, 'e1'), l('despesa', 'Mercado Bom Preço', 187.4, 6, 'e2'), l('despesa', 'Farmácia Central', 42.9, 4, 'e3'),
        l('despesa', 'Conta de água', 88.15, 2, 'e4')], investimentos: [] };
    },
    async iaLer(c) {
      await espera(1600);
      if (c.modo === 'holerite') return { holerite: { data: '', creditos: [{ descricao: 'Salário base', valor: 5000 }, { descricao: 'Horas extras', valor: 400 }, { descricao: 'Adicional', valor: 600 }],
        debitos: [{ descricao: 'INSS', valor: 480, tipo: 'imposto' }, { descricao: 'Imposto de renda', valor: 270, tipo: 'imposto' }, { descricao: 'Plano de saúde', valor: 300, tipo: 'saude' }, { descricao: 'Plano odontológico', valor: 50, tipo: 'saude' }],
        total_creditos: 6000, total_debitos: 1100, liquido: 4900 }, entidade: 'simulada' };
      if (c.saldos || (c.so_invest && /\d/.test(c.texto || '') && !/apliquei|investi|aplica[çc]/i.test(c.texto || ''))) {
        // na prévia, cada linha com um valor ("1.500 banco lua", "Banco Lua, valor atualizado, R$ 500") acha o investimento pelo banco ou pelo nome
        const linhas = String(c.texto || '').split(/[\n;]+/).map(x => x.trim()).filter(Boolean);
        let dono = c.pessoa || '';
        for (const l of linhas) { const m = l.match(/\b(?:da|do|de)\s+([a-zà-ú]+)\s*$/i); if (m && !/\d/.test(l) && !dono) dono = donoDe(m[1]); }
        const invs = [];
        for (const linha of linhas) {
          const m = linha.match(/(?:r\$\s*)?(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?)\s*(mil\b)?/i);
          if (!m) continue;
          const nome = (linha.slice(0, m.index) + ' ' + linha.slice(m.index + m[0].length)).replace(/valor atualizado|saldo|atualizado|r\$/gi, '').replace(/[,:;–-]/g, ' ').replace(/\s+/g, ' ').trim();
          if (!nome) continue;
          const parado = /^(dinheiro|em casa|em espécie|cofre)$/i.test(nome);
          const it = { nome: nome[0].toUpperCase() + nome.slice(1), banco: parado ? '' : nome, tipo: parado ? 'dinheiro' : 'outro', valor: +m[1].replace(/\./g, '').replace(',', '.') * (m[2] ? 1000 : 1), aporte: 0, existente: '',
            dono: dono === 'meu' ? '' : dono, indexador: parado ? 'parado' : 'cdi_pct', taxa: parado ? 0 : 100, liquidez: 'diaria', confianca: 'alta' };
          it.existente = parado ? '' : acharInvSaldo(Object.assign({}, it, { banco: nome }), dono);
          const ex = it.existente && d.investimentos.find(i => i.id === it.existente);
          if (ex) Object.assign(it, { nome: ex.nome, tipo: ex.tipo, indexador: ex.indexador, taxa: ex.taxa, liquidez: ex.liquidez });
          invs.push(it);
        }
        return { lancamentos: [], investimentos: invs, entidade: 'simulada' };
      }
      const hj = iso(hoje()), ont = iso(new Date(hoje().getTime() - 86400000));
      const t = (c.texto || '').toLowerCase();
      // na prévia, a IA "lê" pelo texto: palavras de investimento trazem investimentos, de gasto trazem lançamentos
      let inv = /cdb|tesouro|\blc[ia]\b|invest|apliquei|aplica[çc]|% do cdi|caixinha|rende/.test(t), cx = /gast|receb|pagu|pagar|compr|fatura|pix|mercado|boleto|conta de|sal[áa]rio/.test(t);
      if (!inv && !cx) { inv = c.dica === 'invest'; cx = !inv; }
      const lanc = !cx ? [] : /mercado/.test(t) && /jo[aã]o/.test(t) ? [
        { tipo: 'despesa', descricao: 'Mercado', valor: 45, data: hj, categoria: 'c-mercado', parcela_atual: 0, parcelas_total: 0, cartao: true, banco: 'Banco Lua', situacao: 'feito', confianca: 'alta' },
        { tipo: 'receita', descricao: 'Pix do João', valor: 150, data: hj, categoria: 'c-reembolso', parcela_atual: 0, parcelas_total: 0, cartao: false, banco: '', situacao: 'feito', confianca: 'alta' },
      ] : [
        { tipo: 'despesa', descricao: 'iFood', valor: 64.9, data: ont, categoria: 'c-restaurantes', parcela_atual: 0, parcelas_total: 0, cartao: true, banco: 'Banco Lua', situacao: 'feito', confianca: 'alta' },
        { tipo: 'despesa', descricao: 'Posto Exemplo', valor: 210, data: ont, categoria: 'c-transporte', parcela_atual: 0, parcelas_total: 0, cartao: true, banco: 'Banco Lua', situacao: 'feito', confianca: 'alta' },
        { tipo: 'despesa', descricao: 'Loja Exemplo', valor: 189.9, data: iso(addMeses(hoje(), -1)), categoria: 'c-compras', parcela_atual: 2, parcelas_total: 6, cartao: true, banco: 'Banco Lua', situacao: '', confianca: 'media' },
        { tipo: 'despesa', descricao: 'IPVA', valor: 1480, data: iso(addMeses(hoje(), 1)), categoria: 'c-impostos', parcela_atual: 0, parcelas_total: 0, cartao: false, banco: '', situacao: 'pendente', confianca: 'alta' },
        { tipo: 'receita', descricao: 'Pix do João', valor: 150, data: hj, categoria: 'c-reembolso', parcela_atual: 0, parcelas_total: 0, cartao: false, banco: '', situacao: 'feito', confianca: 'alta' },
      ];
      const cdb = d.investimentos.find(i => i.tipo === 'cdb');
      const invs = !inv ? [] : [
        { nome: 'CDB Sol 2028', banco: 'Banco Sol', tipo: 'cdb', valor: 15412.37, aplicado: 15000, data_valor: hj, indexador: 'cdi_pct', taxa: 112, vencimento: '2028-03-13', liquidez: 'vencimento', existente: cdb ? cdb.id : '', confianca: 'alta' },
        { nome: 'LCA Banco Mar 2027', banco: 'Banco Mar', tipo: 'lci', valor: 10250, aplicado: 10000, data_valor: hj, indexador: 'cdi_pct', taxa: 93, vencimento: '2027-09-20', liquidez: 'vencimento', existente: '', confianca: 'media' },
      ];
      if (c.modo === 'invest') return { itens: invs.length ? invs : [{ nome: 'CDB Sol 2028', banco: 'Banco Sol', tipo: 'cdb', valor: 15412.37, aplicado: 15000, data_valor: hj, indexador: 'cdi_pct', taxa: 112, vencimento: '2028-03-13', liquidez: 'vencimento', existente: cdb ? cdb.id : '', confianca: 'alta' }], entidade: 'simulada' };
      return { lancamentos: lanc, investimentos: invs, entidade: 'simulada' };
    },
  };
}
