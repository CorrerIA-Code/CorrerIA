/* Gravar a voz e o Falar. */
// ===== Falar: o add-on manda o áudio para o assistente de voz preferido; o texto passa pela mesma leitura por IA de uma mensagem colada.
var VOZ_ST = null, GRAV = null, gravT = null, gravNivel = 0, vozRec = 'off';
function vozPronta(){ return iaOn() && !!(VOZ_ST && VOZ_ST.pronta); }
function pintaVoz(){
  var ok = vozPronta();
  [].forEach.call(document.querySelectorAll('.so-voz'), function(el){ el.hidden = !ok; });
  if (CHAT) pintaEnvio();  // na Conversa, o microfone divide o botão com o Enviar
  // O cartão Falar com os textos dos outros apps (Pronto para ouvir · Transcreve com…, Automático: nome, Como configurar)
  var el = $('vozSt'), v = VOZ_ST, sel = $('iaVoz'), ops = arr(v && v.opcoes);
  // a escolha como o servidor entende (uma de antes, de um assistente, vira o motor dele: voz.py, igual ao do GerencIA)
  var escolhida = (v && v.selecionada) || estado.ia.voz || '';
  if (!ops.some(function(o){ return o.id === escolhida; })) escolhida = '';  // a que sumiu do Home Assistant: vale o automático
  sel.innerHTML = '<option value="">Automático' + (!escolhida && v && v.pronta && v.nome ? ': ' + esc(v.nome) : '') + '</option>'
    + ops.map(function(o){ return '<option value="' + esc(o.id) + '">' + esc(o.nome) + '</option>'; }).join('');
  sel.value = escolhida;
  $('vozLinha').hidden = !ops.length;
  // O Gemini do CorrerIA (ou o ChatGPT): para onde o áudio vai
  $('vozFora').textContent = {'correria.gemini':'O áudio vai para o Google. No nível grátis, o Google usa o áudio para melhorar os produtos dele.', 'correria.chatgpt':'O áudio vai para a OpenAI.'}[escolhida] || '';
  $('vozFora').hidden = !$('vozFora').textContent;
  $('vozComo').hidden = !v || !!v.pronta || !!v.fora;  // sem a resposta do Home Assistant, os passos não ajudam
  el.className = 'ia-st' + (v && v.pronta ? ' ok' : v && v.pronta === false ? ' erro' : '');
  var st = !v ? ['Verificando…', ''] : v.pronta
    ? ['Pronto para ouvir', 'Transcreve com ' + esc(v.nome || 'a fala para texto do Home Assistant') + '.' + (v.escolha_sumiu ? ' O escolhido não foi encontrado: usando o automático.' : '')]
    : ['Sem fala para texto', daCasa().ha ? esc(v.motivo || '') : 'Veja abaixo como ligar.'];
  el.innerHTML = '<span><b>' + st[0] + '</b>' + (st[1] ? ' · ' + st[1] : '') + '</span>';
}
