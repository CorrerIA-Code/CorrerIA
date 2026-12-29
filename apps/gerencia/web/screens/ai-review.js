/* Ler com IA: conferir e aplicar o que foi lido. */
import { campoData, ic } from "../components/date-field.js";
import { DEMO_FOTOS, bancoPorNome, semAcento } from "../components/photos.js";
import { iaOn, linhaChave } from "../components/search.js";
import { FOLHA, fecharFolha, pintarFolha } from "../components/sheet.js";
import { IAS, setIAS } from "../components/voice.js";
import { $, CORES_BANCO, DEMO, IDX, TIPOS } from "../core/constants.js";
import { render } from "../core/render.js";
import { api, persistir } from "../core/save.js";
import { S } from "../core/state.js";
import { contaDe, contas, dataCaixa, ehRec, nomeConta, nomeMes, somaMeses, ymDe } from "../helpers/cash-math.js";
import { NF2, brl, brlFora, corOk, fData, fDataC, hoje, iso, pData, plural, uid } from "../helpers/format.js";
import { bancoDe, idxDe, pessoas, rotuloTaxa, tipoDe, valorHoje } from "../helpers/investments-math.js";
import { bankNames } from "../helpers/known-banks.js";
import { emTexto, html, juntar, live, pedacos, valorVivo } from "../shared/lit.js";
import { abrirIA, conferirRepetidos, darBaixa, iaPegarArquivo, mesmoNome } from "./ai-reader.js";
import { recolhido, semCartao } from "./bank-form.js";
import { ADICIONADO, botaoOutro, depoisDoOutro } from "./benefit-form.js";
import { BLER, benDe, blerPegarArquivo, montarLerBeneficios } from "./benefits-reader.js";
import { diaDe, lancarNoFixo } from "./bill-emails.js";
import { CH, anexarChat, marcarAcaoChat, montarChat } from "./chat.js";
import { MODOS_BEN, round2 } from "./entry-form-parts.js";
import { definirValor, montarFormInv } from "./investment-form.js";
import { campoOpcoes } from "./settings.js";

// Conferir o que a IA leu: lançamentos e investimentos juntos, um botão salva tudo o que estiver marcado
export function revisaoIA() {
  const s = IAS, nl = s.itens.length, ni = s.invs.length;
  const ml = s.itens.filter(i => i.marcado), mi = s.invs.filter(i => i.marcado);
  const achou = [nl ? plural(nl, 'lançamento', 'lançamentos') : '', ni ? plural(ni, 'investimento', 'investimentos') : ''].filter(Boolean).join(' e ');
  const ja = s.extrato ? s.itens.filter(i => i.dup && !i.desconsiderado).length : 0;
  let corpo = juntar(html`<p class="da-intro curta">Achei <b style="color:var(--text)">${s.saldos ? plural(ni, 'saldo', 'saldos') : achou}</b>${ja ? `, ${ja === nl ? (nl > 1 ? 'todos já lançados' : 'já lançado') : plural(ja, 'já lançado', 'já lançados')}` : ''}.${ja && ja === nl ? '' : ' Desmarque o que não quiser.'}</p>`);
  corpo = juntar(corpo, nl ? pedacos([ni ? html`<h3 class="ia-sec">${ic('fluxo', 'ic-s')}Lançamentos</h3>` : '', revisaoCaixa()]) : '');
  corpo = juntar(corpo, ni ? pedacos([nl ? html`<h3 class="ia-sec">${ic('wallet', 'ic-s')}Investimentos</h3>` : '', revisaoInvest()]) : '');
  corpo = juntar(corpo, s.itens.some(i => i.parcelas_total > i.parcela_atual) ? campoOpcoes(linhaChave('iac-futuras', s.futuras, 'Lançar as próximas parcelas', 'Aparecem nas faturas dos próximos meses.', 'iac-futuras')) : '');
  const total = ml.reduce((a, i) => a + (i.tipo === 'receita' ? i.valor : -i.valor), 0);
  const n = ml.length + mi.length;
  const rot = s.saldos ? `Atualizar ${n}` : nl && !ni ? `Adicionar ${n}\u00a0· ${total < 0 ? '−' : ''}${brl(Math.abs(total), 0)}` : `Adicionar ${n}`;
  return { titulo: s.saldos ? 'Conferir os saldos' : nl && ni ? 'Conferir o que a IA leu' : nl ? 'Conferir lançamentos' : 'Conferir investimentos', corpo,
    // O Adicionar e abrir outro também no que a IA leu (grava e volta para a leitura, limpa); não nos saldos (atualiza), na fatura do e-mail (tem o
    // Ignorar) nem no que veio da Conversa. Com ele, o Voltar fica só com a seta, para os dois do mesmo tamanho caberem
    pe: s.email ? html`<button class="btn" data-a="email-ignorar">${ic('x')}Ignorar</button><button class="btn pri" data-a="ia-salvar" ?disabled=${!n}>${ic(s.saldos ? 'check' : 'plus')}${rot}</button>`
      : s.saldos || s.chat ? html`<button class="btn" data-a="ia-voltar">${ic('back')}Voltar</button><button class="btn pri" data-a="ia-salvar" ?disabled=${!n}>${ic(s.saldos ? 'check' : 'plus')}${rot}</button>`
      : html`<button class="btn so-ic" data-a="ia-voltar" aria-label="Voltar" title="Voltar">${ic('back')}</button>${botaoOutro('ia-outro', undefined, !n)}<button class="btn pri" data-a="ia-salvar" ?disabled=${!n}>${ic('plus')}${rot}</button>` };
}
// o lançamento fica pago ou pendente: Automática segue o que a IA viu (conta a pagar, a receber) e, sem isso, a data
function iaPago(it, data) {
  const s = IAS;
  if (s.situacao === 'pago') return true;
  if (s.situacao === 'apagar') return false;
  // compra no cartão segue a fatura (paga quando a fatura vence), não o que a IA achou
  const cartao = iaNoCartao(it);
  if (!cartao && it.situacao === 'feito') return true;
  if (!cartao && it.situacao === 'pendente') return false;
  return dataCaixa({ data, conta: it.conta, cartao }) <= iso(hoje());
}
// no cartão: cada linha escolhe a conta e, se ela tiver cartão, se foi no cartão de crédito; o Lançar todos em muda todas
export const podeCartaoIA = it => it.tipo === 'despesa' || (!!it.cartao && !it.desconsiderado);  // a receita, só o estorno
function iaNoCartao(it) {
  return !!it.noCartao && !!contaDe(it.conta)?.cartao;
}
function opcoesContaIA(it) {
  const v = it.conta ? it.conta + (iaNoCartao(it) ? '|c' : '') : '';
  const op = (val, txt) => html`<option value="${val}" .selected=${live(val === v)}>${txt}</option>`;
  // O tipo primeiro («Crédito · Banco Lua · Ana»): é o que se confere aqui, e num nome comprido era o que o campo cortava
  const nome = (c, tipo) => (tipo ? tipo + ' · ' : '') + nomeConta(c);
  return pedacos([op('', 'Sem conta'), contas().map(c => pedacos([op(c.id, nome(c, c.cartao && it.tipo === 'despesa' ? (c.debito === false ? 'Pix' : 'Débito') : '')), c.cartao ? op(c.id + '|c', nome(c, it.tipo === 'despesa' ? 'Crédito' : 'Estorno')) : '']))]);
}
function revisaoCaixa() {
  const s = IAS;
  // o Lançar todos em fica marcado quando todas as linhas estão na mesma conta
  const todas = [...new Set(s.itens.map(i => i.conta || ''))], uma = todas.length === 1 ? todas[0] : null;
  const conta = uma != null ? contaDe(uma) : null, desp = s.itens.filter(i => i.tipo === 'despesa');
  const todasCartao = desp.length && desp.every(iaNoCartao), nenhumaCartao = desp.every(i => !iaNoCartao(i));
  return html`<div class="campo"><div class="lbl">Lançar todos em</div><div class="chips" style="margin:0">
      <button class="chip${uma === '' ? ' on' : ''}" data-a="iac-conta" data-v="">${ic('x', 'ic-s')}Sem conta</button>
      ${contas().map(k => html`<button class="chip${uma === k.id ? ' on' : ''}" data-a="iac-conta" data-v="${k.id}" style="--c:${corOk(k.cor) || '#B5B9C2'}"><span class="bol"></span>${nomeConta(k)}</button>`)}
      <button class="chip add" data-a="iac-banco-novo">${ic('plus', 'ic-s')}${s.bancoNovo || 'Banco'}</button></div>
      ${s.bancoNovo ? html`<div class="ajuda">${s.bancoNovo} não está nos seus bancos.</div>` : ''}
      ${conta?.cartao && desp.length ? html`<div class="seg mini sob"><button class="${nenhumaCartao ? 'on' : ''}" data-a="iac-cartao" data-v="">${ic('wallet', 'ic-s')}${semCartao(conta)}</button><button class="${todasCartao ? 'on' : ''}" data-a="iac-cartao" data-v="1">${ic('card', 'ic-s')}Cartão de crédito</button></div>` : ''}</div>
    ${s.extrato ? '' : html`<div class="campo"><div class="lbl">Situação</div><div class="seg mini" style="margin:0">
      <button class="${s.situacao === 'auto' ? 'on' : ''}" data-a="iac-sit" data-v="auto">${ic('auto')}Automática</button>
      <button class="${s.situacao === 'pago' ? 'on' : ''}" data-a="iac-sit" data-v="pago">${ic('check')}Tudo pago</button>
      <button class="${s.situacao === 'apagar' ? 'on' : ''}" data-a="iac-sit" data-v="apagar">${ic('clock')}Tudo pendente</button></div>
      ${s.situacao === 'auto' ? html`<div class="ajuda">Contas a pagar e a receber ficam pendentes; o resto, pela data.</div>` : ''}</div>`}
    ${(() => {
    // os pagamentos da própria fatura (Pagamento online, pagamento recebido...) ficam no fim, desmarcados: não são recebimento
    const linha = (it, k) => {
      const cats = S.d.categorias.filter(c => c.tipo === it.tipo);
      return html`<div class="ia-item${it.marcado ? '' : ' off'}">
        <button class="ia-check${it.marcado ? ' on' : ''}" data-a="ia-marca" data-i="${k}" aria-label="${it.marcado ? 'Desmarcar' : 'Marcar'}">${it.marcado ? ic('check', 'ic-s') : ''}</button>
        <div class="ia-item-t"><b>${it.descricao}</b>
          <span>${fDataC(pData(it.data))}${it.parcelas_total ? ` · parcela ${it.parcela_atual}/${it.parcelas_total}` : ''}${iaNoCartao(it) ? ' · na fatura' : iaPago(it, it.data) ? '' : html` · <b class="ia-pend">${it.tipo === 'receita' ? 'a receber' : 'a pagar'}</b>`}${it.dup ? html` · <em>${!it.ja ? 'parece já lançado' : mesmoNome(it.ja, it.descricao) ? 'já lançado' : `já lançado como ${emTexto(it.ja)}`}</em>` : ''}${it.confianca === 'baixa' ? html` · <em>confira</em>` : ''}</span>
          ${it.estava ? html`<button class="ia-fixo" data-a="ia-estava" data-i="${k}">${ic(it.separado ? 'plus' : 'clock', 'ic-s')}${it.separado ? 'Separado de' : ehRec(it) ? 'Estava a receber:' : 'Estava a pagar:'} ${it.estava.descricao}, ${fDataC(pData(it.estava.data))}</button>`
            : it.fixo ? html`<button class="ia-fixo" data-a="ia-fixo" data-i="${k}">${ic('repeat', 'ic-s')}${it.fixo === 'novo' ? `Novo fixo · todo dia ${diaDe(it.data)}` : `Fixo ${emTexto(it.fixoNome)} · ${nomeMes(it.fixoMes, true)}`}</button>`
            : it.tipo === 'despesa' && !it.parcelas_total ? html`<button class="ia-fixar" data-a="ia-fixo" data-i="${k}">${ic('repeat', 'ic-s')}Fixo</button>` : ''}</div>
        <b class="${it.tipo === 'receita' ? 'ent' : 'sai'}">${it.tipo === 'receita' ? '+' : '−'} ${brl(it.valor)}</b>
        <div class="ia-item-x dois">
          ${it.estava && it.estava._partes && !it.separado ? html`<span class="ia-atualiza">Em ${it.estava._partes.length} categorias</span>` : html`<select class="inp ia-cat" data-iai="categoria" data-i="${k}" aria-label="Categoria">${cats.map(c => html`<option value="${c.id}" .selected=${live(c.id === it.categoria)}>${c.nome}</option>`)}</select>`}
          <select class="inp ia-cat" data-iai="contasel" data-i="${k}" aria-label="Conta">${opcoesContaIA(it)}</select></div></div>`;
    };
    const ks = s.itens.map((it, k) => k), fora = ks.filter(k => s.itens[k].desconsiderado);
    // Marcar todos e Desmarcar todos (com muitas linhas, uma por uma não dá): marcar deixa de fora os que parecem já lançados
    // e os pagamentos da fatura, que a pessoa marca um por um se quiser
    const princ = s.itens.filter(i => !i.desconsiderado), marcaveis = princ.filter(i => !i.dup);
    const todos = princ.length > 1 ? html`<div class="btns-2 ia-todos"><button class="btn out" data-a="ia-todos" data-v="1" ?disabled=${marcaveis.every(i => i.marcado)}>${ic('check', 'ic-s')}Marcar todos</button>
      <button class="btn out" data-a="ia-todos" data-v="" ?disabled=${!s.itens.some(i => i.marcado)}>${ic('x', 'ic-s')}Desmarcar todos</button></div>` : '';
    // no extrato, os já lançados vão para o fim, fechados: à vista fica o que é novo
    const jaLa = k => !!s.extrato && s.itens[k].dup, vista = ks.filter(k => !s.itens[k].desconsiderado && !jaLa(k)), rep = ks.filter(k => !s.itens[k].desconsiderado && jaLa(k));
    return pedacos([vista.length ? html`${todos}<div class="ia-itens">${vista.map(k => linha(s.itens[k], k))}</div>` : '', recolhido('ia-rep', 'Já lançados', rep.length, () => html`<div class="ia-itens">${rep.map(k => linha(s.itens[k], k))}</div>`, 'check'), recolhido('ia-fora', 'Pagamentos desconsiderados', fora.length, html`<div class="ajuda topo">${fora.some(k => s.itens[k].tipo === 'despesa') ? 'A fatura já conta pelas compras dela. Marque se quiser lançar também o pagamento.'
        : 'O pagamento da fatura não é recebimento. Marque se quiser lançar.'}</div>
        <div class="ia-itens">${fora.map(k => linha(s.itens[k], k))}</div>`)]);
    })()}`;
}
// salva o que estiver marcado nos dois grupos de uma vez
export async function salvarIA(eOutro) {
  const s = IAS, outro = !!eOutro && !s.saldos && !s.email && !s.chat;
  const ml = s.itens.filter(i => i.marcado), mi = s.invs.filter(i => i.marcado);
  if (!ml.length && !mi.length) return;
  // a imagem lida fica guardada com os investimentos salvos
  if (mi.length && s.arquivo && !s.arquivo.pdf && !s.arquivo.foto) {
    try { const r = await api.foto(s.arquivo.dataUrl); s.arquivo.foto = r.arquivo; if (DEMO) DEMO_FOTOS[r.arquivo] = s.arquivo.dataUrl; } catch { /* salva sem a imagem */ }
  }
  let msg = [ml.length ? plural(ml.length, 'lançamento', 'lançamentos') : '', mi.length ? plural(mi.length, 'investimento', 'investimentos') : ''].filter(Boolean).join(' e ') + (s.extrato ? ' do extrato' : s.celular ? ' do cartão' : ' pela IA');
  if (s.saldos) { const ap = mi.map(difSaldo).filter(x => x && x.dif > 0).reduce((a, x) => a + x.dif, 0); msg = `${plural(mi.length, 'saldo atualizado', 'saldos atualizados')}${ap > 0 ? ` · aportes ${brl(ap, 0)}` : ''}`; }
  persistir(d => {
    conferirRepetidos(d, s, ml, mi);
    if (ml.length) aplicarIACaixa(d, ml);
    if (mi.length) aplicarIAInvest(d, mi);
  }, outro ? ADICIONADO : msg).then(ok => {
    if (!ok) return;
    if (outro && IAS === s) {
      // a leitura de novo, limpa, com o que se repete (a conta, o cartão, a situação, as parcelas e de quem é)
      setIAS(Object.assign({}, s, { etapa: 'entrada', rec: 'off', arquivo: null, texto: '', itens: [], invs: [], erro: '', ouvido: '' }));
      return depoisDoOutro(s.extrato ? '#folhas [data-a="ext-arq"]' : '#ia-txt');
    }
    // A fatura do e-mail fica para conferir até lançar todas as linhas, só com as que ficaram (sem as que parecem já lançadas e os pagamentos da
    // fatura); o Ignorar encerra o resto
    if (s.email) {
      const resto = { lancamentos: s.itens.filter(i => !i.marcado && !i.dup && !i.desconsiderado).map(i => i._k), investimentos: s.invs.filter(i => !i.marcado).map(i => i._k) };
      resto.sem_fixo = !!s.itens.find(i => i.fixo && i.marcado); // o fixo (ou um novo) já lançado: o resto não vai para ele
      if (s.celular || s.extrato) resto.vistas = s.vistas;  // a que entrou com esta janela aberta continua para conferir
      (resto.lancamentos.length || resto.investimentos.length ? api.emailResto(s.email, resto) : api.emailAcao('feito', s.email, s.vistas))
        .then(r => { S.emails = r; render(); }).catch(() => {});
    }
    if (s.chat) { fecharFolha(false, true); marcarAcaoChat(s.chat.id, s.chat.chave); return; } // aberta do chat: volta para a conversa
    fecharFolha();
    if (ml.length) { S.ui.tab = 'caixa'; S.ui.cxModo = 'lista'; } else S.ui.tab = 'investimentos';
    render();
  });
}
export function aplicarIACaixa(d, itens) {
  const s = IAS;
  {
    const antes = S.d;
    for (const it of itens) {
      if (it.estava && !it.separado && darBaixa(d, it)) continue;
      const cartao = iaNoCartao(it);
      const base = { tipo: it.tipo, descricao: it.descricao, valor: it.valor, categoria: it.categoria, conta: it.conta || '', cartao, obs: '' };
      // aplicação nos investimentos vira uma saída do tipo Aporte
      if (it.tipo === 'despesa' && it.categoria === 'c-investimentos') Object.assign(base, { aporte: true, cartao: false });
      const pago = data => iaPago(it, data), doBanco = it.id_banco ? { id_banco: it.id_banco } : {};
      if (it.fixo === 'novo') {
        // o fixo novo, feito da linha: todo mês no dia da data, desde o mês dela
        const r = { id: 'r-' + uid(), tipo: 'despesa', descricao: String(it.descricao).slice(0, 60), valor: it.valor, categoria: it.categoria, conta: it.conta || '', cartao,
          obs: '', dia: diaDe(it.data), inicio: ymDe(it.data), fim: null };
        d.recorrencias.push(r);
        lancarNoFixo(d, Object.assign({}, it, { fixo: r.id }), cartao, pago);
        continue;
      }
      if (it.fixo && d.recorrencias.some(r => r.id === it.fixo)) { lancarNoFixo(d, it, cartao, pago); continue; }
      if (it.parcelas_total && it.parcela_atual) {
        const g = 'g-' + uid();
        const ultimo = s.futuras ? it.parcelas_total : it.parcela_atual;
        for (let p = it.parcela_atual; p <= ultimo; p++) {
          const data = somaMeses(it.data, p - it.parcela_atual);
          d.lancamentos.push(Object.assign({ id: uid() }, base, { data, parcela: `${p}/${it.parcelas_total}`, grupo: g, pago: p === it.parcela_atual ? pago(data) : false }, p === it.parcela_atual ? doBanco : {}));
        }
      } else d.lancamentos.push(Object.assign({ id: uid() }, base, { data: it.data, pago: pago(it.data) }, doBanco));
    }
    S.d = antes;
  }
}
// diferença entre o saldo que a IA leu e o valor de hoje do investimento: o aporte (ou o resgate, se for menos)
function difSaldo(it) {
  const ex = it.existente && S.d.investimentos.find(i => i.id === it.existente);
  if (!ex || !(it.valor > 0) || (it.aporte > 0 && !IAS.saldos)) return null;
  return { ex, antes: round2(valorHoje(ex)), dif: round2(it.valor - valorHoje(ex)) };
}
function opcoesInvSaldo(sel) {
  const meus = S.d.investimentos.filter(i => i.titular !== 'terceiros'), grupos = [['Meus', meus], ...pessoas().map(p => [p, S.d.investimentos.filter(i => i.titular === 'terceiros' && i.terceiro === p)])];
  const op = i => html`<option value="${i.id}" .selected=${live(i.id === sel)}>${i.nome}${bancoDe(i.banco) ? ' · ' + emTexto(bancoDe(i.banco).nome) : ''}</option>`;
  return html`<option value="" .selected=${live(!sel)}>Novo investimento</option>${grupos.filter(g => g[1].length).map(([n, l]) => html`<optgroup label="${n}">${l.map(op)}</optgroup>`)}`;
}
function revisaoInvest() {
  const s = IAS;
  const difs = s.invs.filter(i => i.marcado).map(difSaldo).filter(Boolean);
  const ap = difs.filter(x => x.dif > 0).reduce((a, x) => a + x.dif, 0), rs = difs.filter(x => x.dif < 0).reduce((a, x) => a - x.dif, 0);
  const donoNovo = it => s.pessoa && s.pessoa !== 'meu' ? s.pessoa : s.pessoa === 'meu' ? '' : it.dono || '';
  return html`${difs.length ? html`<div class="ia-saldos-res"><span>Aportes <b class="ent">${brl(ap)}</b></span>${rs > 0.005 ? html`<span>Resgates <b class="sai">${brl(rs)}</b></span>` : ''}</div>`
      : ''}
    <div class="ia-itens">${s.invs.map((it, k) => {
      const ex = it.existente && S.d.investimentos.find(i => i.id === it.existente), df = difSaldo(it);
      const linha = df ? (df.dif > 0.005 ? html`Aporte de <b>${brl(df.dif)}</b>: ${brl(df.antes)} → ${brl(it.valor)}` : df.dif < -0.005 ? html`Resgate de <b>${brl(-df.dif)}</b>: ${brl(df.antes)} → ${brl(it.valor)}` : `Sem mudança: ${brl(it.valor)}`)
        : ex && it.aporte > 0 && !(it.valor > 0) ? `Aplica ${brl(it.aporte)} em ${emTexto(ex.nome)}: ${brl(valorHoje(ex))} → ${brl(valorHoje(ex) + it.aporte)}` : ex ? `Atualiza ${emTexto(ex.nome)}: ${brl(valorHoje(ex))} → ${brl(it.valor)}` : '';
      const direita = df ? html`<b class="${df.dif > 0.005 ? 'ent' : df.dif < -0.005 ? 'sai' : ''}">${df.dif > 0.005 ? '+ ' : df.dif < -0.005 ? '− ' : ''}${brl(Math.abs(df.dif))}</b>` : html`<b>${brl(it.aporte > 0 && !(it.valor > 0) ? it.aporte : it.valor)}</b>`;
      return html`<div class="ia-item${it.marcado ? '' : ' off'}">
        <button class="ia-check${it.marcado ? ' on' : ''}" data-a="ia-marca-inv" data-i="${k}" aria-label="${it.marcado ? 'Desmarcar' : 'Marcar'}">${it.marcado ? ic('check', 'ic-s') : ''}</button>
        <div class="ia-item-t"><b>${s.saldos ? [it.banco, it.banco && semAcento(it.nome) === semAcento(it.banco) ? '' : it.nome].filter(Boolean).join(' · ') || it.nome : it.nome}</b>
          ${s.saldos ? '' : html`<span>${[it.banco, tipoDe(it.tipo).nome, rotuloTaxa(it), it.vencimento ? 'vence ' + fData(pData(it.vencimento)) : ''].filter(Boolean).join(' · ')}</span>`}</div>
        ${direita}
        <div class="ia-item-x">
          <select class="inp ia-cat" data-iav="existente" data-i="${k}" aria-label="Investimento">${opcoesInvSaldo(it.existente)}</select>
          ${linha ? html`<span class="ia-atualiza">${linha}</span>` : html`<span class="ia-atualiza novo">Novo investimento${donoNovo(it) ? ` de ${emTexto(donoNovo(it))}` : ''}${s.saldos || s.soInvest ? `, com ${brl(it.valor)}` : ''}</span>`}
          ${it.dup ? html`<span><em>Já foi salvo em outro aparelho</em></span>` : it.confianca === 'baixa' ? html`<span><em>Confira os números</em></span>` : ''}
          <button class="link" data-a="iai-revisar" data-i="${k}">${ic('edit', 'ic-s')}Revisar antes</button></div></div>`;
    })}</div>`;
}
const donoIA = it => IAS.pessoa && IAS.pessoa !== 'meu' ? IAS.pessoa : IAS.pessoa === 'meu' ? '' : it.dono || '';
export function aplicarIAInvest(d, itens) {
  const s = IAS, hj = iso(hoje());
  const foto = s.arquivo?.foto;
  {
    for (const it of itens) {
      const ex = it.existente && d.investimentos.find(i => i.id === it.existente);
      if (ex) {
        // "apliquei 3 mil no CDB": a IA manda o aporte sem o saldo, e ele soma ao valor de hoje
        const valor = it.aporte > 0 && !(it.valor > 0) ? round2(valorHoje(ex) + it.aporte) : it.valor;
        definirValor(ex, valor, it.aporte > 0 && !(it.valor > 0) ? hj : it.data_valor || hj);
        if (!ex.vencimento && it.vencimento) ex.vencimento = it.vencimento;
        if (foto) ex.fotos = [...(ex.fotos || []), foto];
        continue;
      }
      let b = bancoPorNome(it.banco, d);
      if (!b && it.banco) { b = { id: 'b-' + uid(), nome: it.banco, cor: CORES_BANCO.find(c => !d.bancos.some(x => x.cor === c)) || CORES_BANCO[0], obs: '', contas: [] }; d.bancos.push(b); }
      d.investimentos.push({ id: uid(), nome: it.nome, banco: b?.id || '', tipo: it.tipo, valor: it.valor, data_valor: it.data_valor || hj, ...(it.aplicado_em ? { aplicado_em: it.aplicado_em } : {}),
        indexador: it.indexador, taxa: ['poupanca', 'parado'].includes(it.indexador) ? 0 : it.taxa, liquidez: it.liquidez, vencimento: it.vencimento || null,
        titular: donoIA(it) ? 'terceiros' : 'meu', terceiro: donoIA(it), obs: it.aplicado ? `Valor aplicado: ${brlFora(it.aplicado).replace(/\u00a0/g, ' ')}` : '', fotos: foto ? [foto] : [],
        criado_em: new Date().toISOString(), atualizado_em: new Date().toISOString() });
    }
  }
}
// Revisar antes: corrige o que a IA leu sem sair da conferência (Voltar ou Pronto voltam para a lista)
export function revisarItemInvest(k) {
  IAS.edit = { k, r: Object.assign({}, IAS.invs[k]) };
  IAS.etapa = 'item';
  pintarFolha();
}
export function revisarItemHTML() {
  const r = IAS.edit.r, ex = r.existente && S.d.investimentos.find(i => i.id === r.existente), ix = idxDe(r.indexador);
  const valor = html`<div class="campo"><label for="iae-v">${ex ? 'Saldo de agora' : 'Valor de hoje'}</label><div class="pref grande"><span>R$</span><input id="iae-v" data-iae="valor" inputmode="numeric" .value=${valorVivo(r.valor ? NF2.format(r.valor) : '')} placeholder="0,00"></div>
      ${ex ? html`<div class="ajuda">${ex.nome}: ${brl(valorHoje(ex))} hoje.</div>` : ''}</div>`;
  let corpo = valor;
  if (!ex) corpo = html`<div class="campo"><label for="iae-nome">Nome</label><textarea id="iae-nome" class="inp grow" rows="1" data-iae="nome" autocomplete="off" .value=${valorVivo(r.nome)}></textarea></div>
      ${valor}
      <div class="campo"><label for="iae-banco">Banco</label><input id="iae-banco" class="inp" data-iae="banco" .value=${valorVivo(r.banco)} data-sug="dl-iae-bancos" autocomplete="off">
        <datalist id="dl-iae-bancos">${[...new Set([...S.d.bancos.map(b => b.nome), ...bankNames()])].map(n => html`<option value="${n}">`)}</datalist></div>
      <div class="campos-2"><div class="campo"><label for="iae-tipo">Tipo</label><select id="iae-tipo" class="inp" data-iae="tipo">${TIPOS.map(t => html`<option value="${t.id}" .selected=${live(t.id === r.tipo)}>${t.nome}</option>`)}</select></div>
        <div class="campo"><label for="iae-idx">Rendimento</label><select id="iae-idx" class="inp" data-iae="indexador">${IDX.filter(x => !x.oculto || x.id === r.indexador).map(x => html`<option value="${x.id}" .selected=${live(x.id === r.indexador)}>${x.nome}</option>`)}</select></div></div>
      ${ix.taxa ? html`<div class="campo"><label for="iae-taxa">Taxa (${ix.suf})</label><input id="iae-taxa" class="inp" data-iae="taxa" inputmode="decimal" .value=${valorVivo(r.taxa || r.taxa === 0 ? String(r.taxa).replace('.', ',') : '')} placeholder="${ix.ph}"></div>` : ''}
      <div class="campo"><div class="lbl">Liquidez</div><div class="seg mini" style="margin:0"><button class="${r.liquidez === 'diaria' ? 'on' : ''}" data-a="iae-liq" data-v="diaria">${ic('calendar-days')}Diária</button><button class="${r.liquidez !== 'diaria' ? 'on' : ''}" data-a="iae-liq" data-v="vencimento">${ic('calendar')}No vencimento</button></div></div>
      ${campoData('iae-venc', 'Vencimento', r.vencimento || '', { 'data-iae': 'vencimento' }, { tipo: 'longe', opcional: true })}`;
  return { titulo: ex ? `Revisar ${emTexto(ex.nome)}` : 'Revisar investimento novo', corpo,
    pe: html`<button class="btn" data-a="iae-voltar">${ic('back')}Voltar</button><button class="btn pri" data-a="iae-ok">${ic('check')}Pronto</button>` };
}
document.addEventListener('paste', ev => {
  if (!iaOn()) return;
  // Com a Conversa aberta, as fotos e os PDFs colados vão junto da próxima mensagem (como o clipe); o texto colado continua indo para a caixa
  const fs = [...(ev.clipboardData?.files || [])].filter(x => /^image\//.test(x.type) || x.type === 'application/pdf');
  if (fs.length && CH && FOLHA && FOLHA.montar === montarChat) {
    ev.preventDefault();
    if (CH.rec !== 'on' && CH.rec !== 'starting' && CH.rec !== 'transcrevendo') { CH.fonte = CH.fonte || 'arquivo'; anexarChat(fs); }
    return;
  }
  const f = fs[0];
  if (!f) return;
  if (IAS && IAS.etapa === 'entrada') { ev.preventDefault(); iaPegarArquivo(f); return; }
  if (BLER && BLER.etapa === 'entrada' && FOLHA && FOLHA.montar === montarLerBeneficios) { ev.preventDefault(); blerPegarArquivo(f); return; }
  // com a Nova despesa ou o Novo investimento aberto, colar uma imagem já abre a leitura por IA com ela
  if (!IAS && FOLHA && $('#folhas .imp-campo')) {
    ev.preventDefault();
    if (MODOS_BEN.includes(modoTiles())) { benDe('', modoTiles(), f); return; }
    { const inv = FOLHA.montar === montarFormInv; abrirIA(inv ? 'invest' : 'caixa', 'colado', { soInvest: inv, sobre: true }); }
    iaPegarArquivo(f);
  }
});

// No computador, dá para arrastar a imagem ou o PDF para a janela (Nova despesa, Novo investimento ou Ler com IA). De qual janela são os
// quadrinhos à vista (caixa, invest, ben, milhas, metas)
const modoTiles = () => { const c = FOLHA && $('#folhas .imp-campo'); return c ? c.dataset.modo || '' : ''; };
const blerSolta = () => BLER && BLER.etapa === 'entrada' && FOLHA && FOLHA.montar === montarLerBeneficios;
const podeSoltar = () => iaOn() && FOLHA && ((IAS && IAS.etapa === 'entrada') || blerSolta() || (!IAS && $('#folhas .imp-campo')));
document.addEventListener('dragover', ev => {
  if (podeSoltar() && [...(ev.dataTransfer?.types || [])].includes('Files')) { ev.preventDefault(); ev.dataTransfer.dropEffect = 'copy'; }
});
document.addEventListener('drop', ev => {
  if (!podeSoltar()) return;
  const f = [...(ev.dataTransfer?.files || [])].find(x => /^image\//.test(x.type) || x.type === 'application/pdf');
  if (!f) return;
  ev.preventDefault();
  if (blerSolta()) { blerPegarArquivo(f); return; }
  if (!IAS && MODOS_BEN.includes(modoTiles())) { benDe('', modoTiles(), f); return; }
  if (!IAS) { const inv = FOLHA.montar === montarFormInv; abrirIA(inv ? 'invest' : 'caixa', 'colado', { soInvest: inv, sobre: true }); }
  iaPegarArquivo(f);
});
