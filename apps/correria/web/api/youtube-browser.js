/* O tocador do YouTube pelo script oficial dele (https://developers.google.com/youtube/iframe_api_reference), preso ao quadro que a Tela cheia abriu: o vídeo da vez, o
   lugar na fila, a Próxima e o erro. Sem o script, o vídeo toca do mesmo jeito; só não há a Próxima daqui nem o título do seguinte. */
const SCRIPT = 'https://www.youtube.com/iframe_api', WAIT = 20000, PLAYING = 1;
let loading = null;
function loadScript() {
  if (window.YT && window.YT.Player) return Promise.resolve();
  if (loading) return loading;
  loading = new Promise((resolve, reject) => {
    window.onYouTubeIframeAPIReady = resolve;
    const script = document.createElement('script');
    script.src = SCRIPT;
    script.onerror = () => { script.remove(); reject(new Error('blocked')); };
    document.head.append(script);
    setTimeout(() => reject(new Error('blocked')), WAIT);
  }).catch(err => { loading = null; throw err; });
  return loading;
}

const videoIn = url => { try { return new URL(url).searchParams.get('v') || ''; } catch { return ''; } };

/* onVideo({ id, index, total, playing }), a cada mudança; onError(o número do YouTube). Devolve o tocador, ou null quando o script não veio ou o quadro já saiu */
export async function attachPlayer(frame, { onVideo, onError }) {
  try { await loadScript(); } catch { return null; }
  if (!frame.isConnected) return null;
  const report = ({ target }) => onVideo({
    id: videoIn(target.getVideoUrl()), index: target.getPlaylistIndex(), total: (target.getPlaylist() || []).length, playing: target.getPlayerState() === PLAYING,
  });
  return new window.YT.Player(frame, { events: { onReady: report, onStateChange: report, onError: ev => onError(ev.data) } });
}
