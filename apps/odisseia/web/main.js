/* A entrada da tela, que o tools/build_web.mjs junta num arquivo só. A ordem conta: primeiro o que os outros usam já ao carregar (os ícones, o
   estado), depois quem ouve a página, na ordem em que os cliques e as teclas passam por eles, e por fim o que abre o app. */
import "./shared/icon-set.js";
import "./components/icons.js";
import "./core/state.js";
import "./components/side-state.js";
import "./components/header.js";
import "./core/theme.js";
import "./screens/charts.js";
import "./components/drag-row.js";
import "./screens/draw-title.js";
import "./components/nav.js";
import "./core/navigation.js";
import "./screens/chat.js";
import "./components/photos.js";
import "./core/events.js";
import "./core/start.js";
import "./shared/phone-keyboard.js";
import "./shared/calm-keyboard.js";
import "./shared/pasted-files.js";
