/* Salvar as mudanças: juntar com o que outra pessoa mudou, a fila e o Desfazer. */
import { apiDemo } from "../api/demo.js";
import { apiServer, failedMsg } from "../api/server.js";
import { paintSide, renderNav } from "../components/nav.js";
import { TOP_SHEET, renderSheet } from "../components/sheet.js";
import { clone, uid } from "../helpers/format.js";
import { applyHours } from "../screens/salary-hours.js";
import { scheduleTips } from "../screens/saving-tips.js";
import { toast } from "../shared/toast.js";
import { DEMO } from "./constants.js";
import { render } from "./render.js";
import { JAN } from "./start.js";
import { S, normalize } from "./state.js";

export const api = DEMO ? apiDemo() : apiServer;

/** Traz os dados de agora quando a tela pede sozinha (voltou ao app, outro aparelho mudou). Com uma janela aberta, ou com uma gravação feita enquanto
    vinham, ficam de fora: a janela mostra a cópia de antes, e é a revisão de antes que faz o Salvar juntar as duas mudanças. Diz se trocou.
    isBlank: a janela aberta é a de criar, que não mostra cópia de nada? */
export function freshState(isBlank = () => false) {
  const before = S.d;
  return api.state().then(d => {
    if ((TOP_SHEET && !isBlank()) || S.d !== before) return false;
    S.d = normalize(d);
    render();
    return true;
  });
}

export let queue = Promise.resolve();
/* Desfazer um Apagar: o que a ação tirou volta para o mesmo lugar, o que ela mudou volta como era e o que ela criou
   (a linha que pula um mês de um fixo) sai. O que outro aparelho mudou depois fica. */
export const LISTS_UNDO = ['lancamentos', 'recorrencias', 'investimentos', 'bancos', 'beneficios', 'metas', 'categorias', 'horas', 'cofrinhos', 'financiamentos'];
const photography = d => Object.fromEntries(LISTS_UNDO.map(k => [k, clone(d[k] || [])]));
function undoFor(d, before, after) {
  const isEqual = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  for (const k of LISTS_UNDO) {
    const byId = l => new Map(l.filter(x => x && x.id != null).map(x => [x.id, x]));
    const A = byId(before[k]), D = byId(after[k]);
    d[k] = (d[k] || []).filter(x => !(x && x.id != null && D.has(x.id) && !A.has(x.id) && isEqual(x, D.get(x.id))));
    before[k].forEach((x, i) => {
      if (!x || x.id == null) return;
      const j = d[k].findIndex(y => y.id === x.id);
      if (j < 0) { if (!D.has(x.id)) d[k].splice(Math.min(i, d[k].length), 0, clone(x)); }
      else if (!isEqual(x, D.get(x.id)) && isEqual(d[k][j], D.get(x.id))) d[k][j] = clone(x);
    });
  }
}

/* Outro aparelho gravou enquanto a pessoa preenchia. A mudança dela é refeita sobre os dados de lá (refeito) e, no que ela não mudou aqui (meu igual
   ao antes), fica o do outro: a janela de editar grava o cadastro inteiro, como estava ao abrir. No mesmo campo, vale o de quem salvou por último;
   uma soma (o Aplicar mais) soma nos dois. */
const DATA_FIELDS = ['bancos', 'investimentos', 'ajustes', 'exemplo', 'lancamentos', 'recorrencias', 'categorias', 'beneficios', 'metas', 'horas', 'cofrinhos', 'financiamentos'];
const sameDatum = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const withFields = x => !!x && typeof x === 'object' && !Array.isArray(x);
const withIds = l => Array.isArray(l) && l.every(x => withFields(x) && x.id != null);
const byId = l => new Map(l.map(x => [x.id, x]));
function mergeDatum(before, myOne, dele, redone, top) {
  const q = [before, myOne, dele, redone];
  if (q.every(withIds)) {
    const [A, M, D, R] = q.map(byId);
    // o que o outro tirou de dentro do que a janela gravou inteiro (uma conta do banco), sem mudança daqui, continua fora
    const hasLeft = x => !top && !D.has(x.id) && A.has(x.id) && M.has(x.id) && sameDatum(A.get(x.id), M.get(x.id));
    const out = redone.filter(x => !hasLeft(x)).map(x => A.has(x.id) && M.has(x.id) && D.has(x.id) ? mergeDatum(A.get(x.id), M.get(x.id), D.get(x.id), x) : x);
    // e o que ele criou lá dentro (mais uma conta no mesmo banco) continua
    if (!top) out.push(...dele.filter(x => !A.has(x.id) && !R.has(x.id)));
    // o outro apagou justamente o que a pessoa acabou de mudar: volta, com a mudança
    const iChanged = myOne.filter(x => A.has(x.id) && !sameDatum(A.get(x.id), x));
    if (iChanged.length === 1 && !D.has(iChanged[0].id) && !R.has(iChanged[0].id)) out.splice(Math.min(myOne.indexOf(iChanged[0]), out.length), 0, iChanged[0]);
    return out;
  }
  if (sameDatum(redone, dele)) return dele;
  if (q.every(withFields)) {
    const out = {};
    for (const k of new Set([...Object.keys(dele), ...Object.keys(redone)])) {
      const v = mergeDatum(before[k], myOne[k], dele[k], redone[k]);
      if (v !== undefined) out[k] = v;
    }
    return out;
  }
  return sameDatum(before, myOne) || (typeof myOne !== 'number' && sameDatum(myOne, dele)) ? dele : redone;
}
function mergeChange(before, myOne, dele, redone) {
  if (redone._zerar || redone._hist) return redone;
  // o mesmo fixo do mesmo mês lançado nos dois aparelhos (os dois tocaram em Paguei): fica um só. Se o outro tinha apagado só este mês (pulado), o
  // Paguei daqui vale: o mês volta, pago
  const D = byId(dele.lancamentos), ofMonth = x => x.recorrencia && x.competencia ? x.recorrencia + '|' + x.competencia : '';
  const la = new Map(dele.lancamentos.filter(ofMonth).map(x => [ofMonth(x), x.id]));
  for (const x of redone.lancamentos.filter(x => !D.has(x.id) && la.has(ofMonth(x)))) {
    const id = la.get(ofMonth(x));
    redone.lancamentos = redone.lancamentos.filter(y => y !== x).map(y => y.id === id ? Object.assign({}, y, x, { id, pulado: x.pulado }) : y);
  }
  for (const k of DATA_FIELDS) redone[k] = mergeDatum(before[k], myOne[k], dele[k], redone[k], true);
  return redone;
}

/* A gravação que ficou sem resposta (a rede do celular caiu depois de o servidor gravar). A pessoa lê «Tente de novo» e toca de novo: sem isto, a
   despesa entrava duas vezes e a transferência saía em dobro. Cada gravação leva um número (pedido), e o servidor guarda os dos últimos; antes da
   seguinte, a tela pergunta se o que ficou sem resposta está lá. Está e é a mesma mudança: é ela, e nada é gravado de novo. Está e é outra: a tela
   mostra a de antes, e a pessoa confere. */
let LOST = null;  // {id, antes, depois, folha}
const CHANGED_THERE = 'Os dados mudaram em outro aparelho. Confira e tente de novo.', BEFORE_SAVE = 'A mudança de antes foi salva. Confira e tente de novo.';
// dentro de um mut: a mudança não cabe nos dados de agora (o outro aparelho já fez, ou tirou o que ela mudava). A frase vai no aviso;
// com fecha, a janela fecha; sem, ela continua, desenhada com os dados de agora
export const INV_GONE = 'Esse investimento foi apagado em outro aparelho.';
export const refuse = (sentence = CHANGED_THERE, closes = false) => { throw Object.assign(new Error(sentence), { recusa: true, fecha: closes }); };
function sameChange(before, a, b) {  // os ids novos e a hora do relógio mudam a cada vez: não contam
  const text = d => JSON.stringify(DATA_FIELDS.map(k => d[k] ?? null)), stale = text(before);
  const without = d => {
    let t = text(d).replace(/"\d{4}-\d\d-\d\dT\d\d:\d\d[^"]*"/g, '"agora"');
    const newOnes = [...new Set([...t.matchAll(/"(?:id|grupo)":"([^"]+)"/g)].map(m => m[1]))].filter(x => !stale.includes(`"${x}"`));
    newOnes.forEach((x, n) => { t = t.split(x).join('novo ' + n); });
    return t;
  };
  return without(a) === without(b);
}
/* A janela que está gravando: até a resposta, outro toque no pé dela (Adicionar, Paguei, Aplicar) não vale. Ela só fecha depois de gravar, e dois
   toques seguidos lançavam, pagavam ou transferiam duas vezes. */
let FOOT = null, SAVING = null;
/* E os botões fora do pé que fazem a coisa a cada toque: o Usei 1, o Confirmar da Conversa, o Não vai voltar e o Acertado. Dois toques seguidos usavam o
   benefício duas vezes, ou trocavam o aviso com o Desfazer por um erro que não existiu. */
const ONE_BY_ONE = ['ben-usar', 'ch-ok', 'reemb-nao', 'acerto-ok'];
const buttonOf = el => el && ONE_BY_ONE.includes(el.dataset.a) ? JSON.stringify([el.dataset.a, el.dataset.id, el.dataset.v, el.dataset.g]) : '';
let TAPPED = '', RUNNING = '';
document.addEventListener('click', ev => {
  FOOT = ev.target.closest && ev.target.closest('.dialog-footer') ? TOP_SHEET : null;
  TAPPED = buttonOf(ev.target.closest && ev.target.closest('[data-a]'));
  if ((FOOT && FOOT === SAVING) || (TAPPED && TAPPED === RUNNING)) { ev.stopImmediatePropagation(); ev.preventDefault(); }
}, true);
/* Grava a mudança (mut) e mostra ok. Com desfazer, o aviso ganha o Desfazer (para os Apagar): true volta as listas como estavam; uma função é a
   mudança contrária. calado: o que o app grava sozinho não avisa nada, nem o erro, e só mexe no número do Agora. O mut pode rodar mais de uma vez
   (outro aparelho gravou antes): o que ele soma sai dos dados que recebe, e não de uma conta feita fora dele, e o recusar dele para tudo. */
export function persist(mut, ok, undo, silenced = false) {
  const sheet = silenced ? null : FOOT, button = silenced ? '' : TAPPED;
  if (sheet) SAVING = sheet;
  if (button) RUNNING = button;
  queue = queue.catch(() => {}).then(async () => {
    const doChange = d => { const n = clone(d); mut(n); if (!n._zerar) applyHours(n); return n; };  // As horas no salário (o servidor faz o mesmo ao gravar)
    const stop = (sentence, dele, closes = false) => {
      if (dele) { S.d = dele; render(); if (TOP_SHEET && !closes && !silenced) renderSheet(); }
      if (!silenced) toast(sentence);
      return closes;
    };
    const sight = S.d;
    let base = sight, newItem, wasSaved, lost = silenced ? null : LOST;
    // a gravação sem resposta está nos dados do servidor? 'feita': é esta mesma mudança; 'outra': a pessoa confere antes
    const find = dele => {
      const p = lost;
      if (!p || !dele.pedidos.includes(p.id)) return '';
      const vi = sight.pedidos.includes(p.id);  // a tela já mostrava a de antes: noutra janela, é uma mudança nova
      LOST = lost = null;
      if (vi && p.folha !== TOP_SHEET) return '';
      try { if (sameChange(p.antes, doChange(p.antes), p.depois)) { base = p.antes; wasSaved = dele; return 'feita'; } } catch { /* não cabe nos dados de antes: é outra */ }
      return vi ? '' : 'outra';
    };
    if (lost) {
      let dele;
      try { dele = normalize(await api.state()); } catch (e) { return stop(failedMsg('Não consegui salvar.', e)); }
      if (find(dele) === 'outra') return stop(BEFORE_SAVE, dele);
    }
    if (!wasSaved) try { newItem = doChange(base); } catch (e) { if (!e.recusa) throw e; return stop(e.message, null, e.fecha); }
    for (let occasion = 1; !wasSaved; occasion++) {
      const id = uid(), body = { rev: base.rev, pedido: id };
      for (const k of DATA_FIELDS) body[k] = newItem[k];
      if (newItem._hist) { body.substituir_historico = true; body.historico = newItem._hist; }
      if (newItem._zerar) body.zerar = true;  // Começar do zero: uma cópia em Versões anteriores antes, sem esperar os 10 minutos
      try { wasSaved = await api.save(body); }
      catch (e) {
        if (!e.conflito) {
          if (!silenced) LOST = { id, antes: clone(base), depois: clone(newItem), folha: TOP_SHEET };
          return stop(failedMsg('Não consegui salvar.', e));
        }
        const dele = normalize(e.d), which = find(dele);
        if (which === 'feita') break;
        if (which === 'outra') return stop(BEFORE_SAVE, dele);
        const before = base, myOne = newItem;
        base = S.d = dele;
        try { newItem = occasion < 4 && mergeChange(before, myOne, base, doChange(base)); }
        catch (e2) { if (e2.recusa) return stop(e2.message, base, e2.fecha); newItem = null; }
        if (!newItem) return stop(CHANGED_THERE, base);
        if (!newItem._zerar) applyHours(newItem);
      }
    }
    if (!silenced) LOST = null;
    // a resposta perdida: só há Desfazer se ninguém gravou depois dela
    const photo = undo === true && (newItem || wasSaved.rev === base.rev + 1) ? photography(base) : null;
    S.d = normalize(wasSaved);
    if (silenced && base === sight) { renderNav(); paintSide(); return true; }
    if (JAN.aberta) JAN.salvou = true;  // A janela do CorrerIA avisa salvo ao fechar
    render();
    if (ok && photo) {
      const after = photography(S.d);
      toast(ok, { rotulo: 'Desfazer', fazer: () => persist(d => undoFor(d, photo, after), 'Desfeito') });
    } else if (ok) toast(typeof ok === 'function' ? ok() : ok, typeof undo === 'function' ? { rotulo: 'Desfazer', fazer: () => persist(undo, 'Desfeito') } : null);
    scheduleTips();
    return true;
  });
  if (sheet || button) queue.catch(() => {}).then(() => { if (SAVING === sheet) SAVING = null; if (RUNNING === button) RUNNING = ''; });
  return queue;
}
