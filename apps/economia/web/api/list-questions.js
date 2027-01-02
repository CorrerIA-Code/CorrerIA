/* O que a lista pergunta a outro módulo ou a uma tabela: o que a casa já tem, as fotos, as alergias e os genéricos. */
import { $ } from "../core/boot.js";
import { save } from "../core/save.js";
import { MODE } from "../core/state.js";
import { sendJson } from "./server.js";

var FRESH = 300000;
/* Uma pergunta só por vez, só com a chave dela ligada, e a resposta vale cinco minutos, ou até o que se pergunta mudar. O `q`: isOn(); body(), o que vai; changes(), o que pede
   outra pergunta ao mudar (sem ele, o próprio body); sentence, '' quando uma recusa do servidor é falta de resposta (sem ela, a recusa traz o aviso); read(j), o que se guarda;
   show(was, before, now), o que muda na tela, com a resposta de antes e os textos do que se perguntou antes e agora, e 'later' quando ela mesma já marcou a próxima; isMissing(j), quando a resposta veio pela metade;
   render(), a opção; whom, o que não deu para fazer, na frase da falha; unknown, o que vale enquanto nada respondeu */
export function listQuestion(route, q){
  var at = 0, isAsking = false, last = '', me = {data:null, isWaiting:false, ask:ask, expires:function(){ at = 0; }, forgets:function(){ me.data = null; last = ''; }};
  function about(body){ return JSON.stringify(q.changes ? q.changes() : body); }
  function keep(data, now){ var before = last; isAsking = false; at = Date.now(); last = now; me.data = data; return before; }
  function ask(already, more){
    if (MODE !== 'addon' || !q.isOn() || isAsking || me.isWaiting && !already) return;
    var body = q.body(), now = about(body);
    if (!already && me.data && now === last && Date.now() - at < FRESH) return;
    isAsking = true;
    sendJson(route, Object.assign({}, body, more), q.sentence).then(function(j){
      var was = me.data, before = keep(q.read(j || {}), now);
      if (q.show(was, before, now) !== 'later' && (q.isMissing && q.isMissing(j || {}) || about(q.body()) !== now)) ask(true);
    }).catch(function(){  // o que já se sabia fica, e a opção diz que não deu para perguntar, e não que não há nada
      keep(unanswered(q, me.data), now); q.render();
    });
  }
  return me;
}
export function unanswered(q, before){ return Object.assign(q.read({}), before || q.unknown, {aviso:'Não consegui ' + q.whom + ' agora. Tento de novo em alguns minutos.'}); }
/* A chave que liga uma pergunta. A pergunta, só depois de gravar: o servidor não responde com a chave desligada */
export function questionSwitch(id, question, label, store, redraw, more){
  $(id).addEventListener('change', function(){
    var on = this.checked;
    store(on); question.forgets(); question.isWaiting = on;
    var p = save(label + (on ? ': ligado' : ': desligado'));
    redraw();
    if (on && p && p.then) p.then(function(){ question.isWaiting = false; question.ask(true, more); });
  });
}
