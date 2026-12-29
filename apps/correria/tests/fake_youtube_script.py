"""O script oficial do tocador do YouTube, de mentira: o YT.Player com os métodos e os eventos da documentação. A fila é a do playlist= do endereço e, como no YouTube de
verdade, começa pelo primeiro dela. O teste muda e lê o tocador por window.__player."""
SCRIPT = """window.YT = { Player: class {
  constructor(frame, { events }) {
    Object.assign(this, { frame, events, called: [], state: -1, index: 0, ids: [], gone: false });
    const at = new URL(frame.src), queue = at.searchParams.get('playlist');
    this.ids = queue ? queue.split(',') : at.pathname.endsWith('/videoseries') ? [] : [at.pathname.split('/').pop()];
    this.hasQueue = !!queue;
    window.__player = this;
    setTimeout(() => {
      if (this.gone) return;
      events.onReady({ target: this });
      if (this.ids[0] === 'ErroErro150') this.fail(150); else this.play();
    }, 0);
  }
  play() { this.state = 1; this.events.onStateChange({ target: this, data: 1 }); }
  fail(code) { this.events.onError({ target: this, data: code }); }
  getVideoUrl() { return 'https://www.youtube.com/watch?' + new URLSearchParams({ ...(this.hasQueue ? { list: 'TLGG' } : {}), v: this.ids[this.index] || '' }); }
  getPlaylist() { return this.hasQueue ? this.ids : null; }
  getPlaylistIndex() { return this.hasQueue ? this.index : -1; }
  getPlayerState() { return this.state; }
  nextVideo() { this.called.push('nextVideo'); if (this.index < this.ids.length - 1) { this.index++; this.play(); } }
  destroy() { this.gone = true; this.frame.remove(); }
} };
window.onYouTubeIframeAPIReady();"""


def serve(page):
    """Põe o script de mentira no lugar do oficial, nesta página."""
    page.route("https://www.youtube.com/iframe_api", lambda r: r.fulfill(body=SCRIPT, content_type="text/javascript"))
