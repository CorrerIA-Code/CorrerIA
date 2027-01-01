/* A entrada da tela, que o tools/build_web.mjs junta num arquivo só. A ordem conta: primeiro o que os outros usam já ao carregar (o endereço da
   janela, as cores, os ícones, o estado), depois quem ouve a página, na ordem em que os cliques e as teclas passam por eles, e por fim o que abre
   o app. */
import "./shared/icon-set.js";
import "./shared/window-mode.js";
import "./shared/tab-edges.js";
import "./shared/palette.js";
import "./helpers/format.js";
import "./core/theme.js";
import "./core/constants.js";
import "./core/state.js";
import "./api/server.js";
import "./components/dialog.js";
import "./components/suggestions.js";
import "./components/side-state.js";
import "./components/nav.js";
import "./components/folds.js";
import "./components/item-row.js";
import "./components/attachments.js";
import "./screens/search.js";
import "./components/selection.js";
import "./screens/charts.js";
import "./components/mosaic.js";
import "./components/search-box.js";
import "./screens/settings.js";
import "./screens/phone-apps.js";
import "./components/photos.js";
import "./screens/chat.js";
import "./components/drag.js";
import "./screens/backups.js";
import "./core/events-click.js";
import "./core/events-input.js";
import "./core/sync.js";
import "./core/start.js";
import "./shared/phone-keyboard.js";
import "./shared/calm-keyboard.js";
import "./shared/pasted-files.js";
