/* Esperar a IA ler: as fotos e a mensagem da lista, o encarte e os prints de cupons. */
import { arr } from "../core/boot.js";
import { getJson, noHA } from "./server.js";

var READ_TRIES = 120;  // de 1,5 em 1,5 segundo, 3 minutos sem novidade
/* `on`: isCurrent(), se a leitura ainda é a da tela (a caixa fechou, ou começou outra: a resposta se perde); part(n, de), a parte que ela lê agora; ready(resposta);
   failure(frase). Uma mensagem comprida ou muitas fotos vão em partes: a cada parte lida, a espera recomeça */
export function awaitReading(id, on){
  var tries = 0, done = 0;
  var again = function(){ setTimeout(ask, 1500); };
  var ask = function(){
    if (!on.isCurrent()) return;
    getJson('api/ler-lista?id=' + encodeURIComponent(id)).then(function(j){
      if (!on.isCurrent()) return;
      var parts = arr(j.partes), now = Number(parts[0]) || 0;
      if (j.status === 'lendo' && (tries < READ_TRIES || now > done)){
        tries = now > done ? 0 : tries + 1; done = now;
        if (parts[1] > 1 && on.part) on.part(now + 1, parts[1]);
        again(); return;
      }
      if (j.status === 'pronto') on.ready(j); else on.failure(j.erro || 'A leitura demorou demais. Tente de novo.');
    }).catch(function(){ if (!on.isCurrent()) return; if (tries++ < READ_TRIES) again(); else on.failure(noHA()); });
  };
  again();
}
