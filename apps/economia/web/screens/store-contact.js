/* A janela em que a casa corrige o telefone e o horário de uma loja. O botão dela é o contactButton, da components/store-calls.js. */
import { toast } from "../api/server.js";
import { fieldIcon } from "../components/item-fields.js";
import { bIc } from "../components/title-icons.js";
import { closeDialog, DLG, openDialog, photoJn } from "../components/window.js";
import { $ } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { save } from "../core/save.js";
import { state } from "../core/state.js";
import { DAY_TITLES, HOLIDAY, hoursTxt, readHours, WEEK_DAYS } from "../helpers/opening-hours.js";
import { discountKey } from "../helpers/price-math.js";
import { contactOf, houseContact, wholePhone } from "../helpers/store-contact.js";
import { refuse } from "../shared/refuse-field.js";
import * as icons from "../shared/icon-set.js";
import { draw, html } from "../shared/lit.js";

function sameWeek(h){ return WEEK_DAYS.every(function(d){ return h[d] === h.seg; }); }
function hourField(key, title, value){
  return html`<div class="hours-row"><label for="${'contact-' + key}">${title}</label><input class="field" id="${'contact-' + key}" data-day="${key}" maxlength="40" autocomplete="off" placeholder="Ex.: 8h às 20h" .value=${hoursTxt(value)}></div>`;
}
function hoursFields(h, each){
  return html`${each ? WEEK_DAYS.map(function(d){ return hourField(d, DAY_TITLES[d], h[d]); }) : hourField('week', 'Segunda a sexta', h.seg)}${['sab', 'dom', HOLIDAY].map(function(d){ return hourField(d, DAY_TITLES[d], h[d]); })}`;
}
function typedHours(){
  var out = {}, wrong = null;
  [].forEach.call($('contact-hours').querySelectorAll('[data-day]'), function(inp){
    var v = inp.value.trim(), h = v ? readHours(v) : null;
    if (v && h === null && !wrong) wrong = inp;
    if (h !== null) (inp.dataset.day === 'week' ? WEEK_DAYS : [inp.dataset.day]).forEach(function(d){ out[d] = h; });
  });
  return {h:out, wrong:wrong};
}
function openContact(id, name){
  var c = contactOf(id), mine = houseContact(id);
  openDialog('Telefone e horário', 'h-lojas', html`<form class="window-form" id="contact-form" novalidate><p class="hint">${name}${c.fone || c.conferir ? ': o que você escrever vale no lugar do que veio do mapa.' : ''}</p><div
    class="window-field"><label class="window-heading" for="contact-phone">${fieldIcon(icons.PHONE)}Telefone</label><input class="field" id="contact-phone" type="tel" inputmode="tel" maxlength="40" autocomplete="off" placeholder="Com o DDD" .value=${c.fone}></div><div
    class="window-field"><label class="window-heading" for="contact-chat">${fieldIcon(icons.MESSAGE_CIRCLE)}WhatsApp, se for outro</label><input class="field" id="contact-chat" type="tel" inputmode="tel" maxlength="40" autocomplete="off" placeholder="Com o DDD" .value=${c.zap}></div><div
    class="window-field"><span class="window-heading">${fieldIcon(icons.CLOCK)}Horário</span><div id="contact-hours" class="hours-rows"></div><p class="hint">Escreva «fechada» no dia em que não abre, e «24 horas» quando não fecha.</p><button
    type="button" class="link" id="contact-each">Um horário em cada dia</button></div><div
    class="row-form window-actions"><button type="submit" class="btn">${bIc('check')}Salvar</button></div></form>`, function(e){
    if (!e.target.closest('#contact-each')) return;
    draw(hoursFields(typedHours().h, true), $('contact-hours')); $('contact-each').hidden = true;
  });
  draw(hoursFields(c.horas, !sameWeek(c.horas)), $('contact-hours')); $('contact-each').hidden = !sameWeek(c.horas);
  DLG.foto = photoJn(); DLG.salvar = function(){ $('contact-form').requestSubmit(); };
  $('contact-form').addEventListener('submit', function(e){ e.preventDefault(); saveContact(id, name, c, mine); });
}
function saveContact(id, name, before, mine){
  var wrong = function(inp, t){ toast(t); refuse(inp); };
  var phone = $('contact-phone').value.trim(), chat = $('contact-chat').value.trim(), typed = typedHours();
  if (phone && phone.replace(/\D/g, '').length < 8) return wrong($('contact-phone'), 'Esse telefone parece incompleto.');
  if (chat && !wholePhone(chat)) return wrong($('contact-chat'), 'Ponha o WhatsApp com o DDD.');
  if (typed.wrong) return wrong(typed.wrong, 'Não entendi esse horário. Escreva como «8h às 20h» ou «8h às 12h e 13h30 às 18h».');
  // só o que é diferente do mapa fica guardado: o que ele corrigir depois continua chegando
  var row = {}, isHours = JSON.stringify(Object.entries(typed.h).sort()) !== JSON.stringify(Object.entries(before.horas).sort());
  if (phone && (phone !== before.fone || mine.fone)) row.fone = phone;
  if (chat && (chat !== before.zap || mine.zap)) row.zap = chat;
  if (Object.keys(typed.h).length && (isHours || mine.horas)) row.horas = typed.h;
  var all = Object.assign({}, state.lojas.contato); delete all[id]; delete all[discountKey(name)]; if (Object.keys(row).length) all[id] = row;
  state.lojas.contato = all; DLG.foto = null; closeDialog(); save('Telefone e horário de ' + name + ' guardados'); everything();
}
document.addEventListener('click', function(e){ var b = e.target.closest('[data-contact]'); if (b) openContact(b.dataset.contact, b.dataset.name); });
