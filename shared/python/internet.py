"""Abrir uma página da internet sem deixar o pedido entrar na rede da casa. O endereço vem da pessoa, da IA, de uma loja ou de um
redirecionamento: só abre o que é da internet (nada do roteador, do Home Assistant, de 127.0.0.1 ou de 169.254…), cada redirecionamento é
conferido de novo, e a conexão vai nos IPs conferidos (um DNS que muda de resposta não leva o pedido para a casa). Só http e https."""
import http.client
import ipaddress
import socket
import urllib.error
import urllib.parse
import urllib.request

LOCAL_TEST_NETWORK = False  # só nos testes: as páginas de mentira ficam em 127.0.0.1


class BlockedAddress(urllib.error.URLError):
    pass


_NAT64 = ipaddress.ip_network("64:ff9b::/96")


def is_public(ip):
    """O IP é da internet? O IPv4 que vai dentro de um IPv6 (mapeado, 6to4, Teredo, NAT64) é conferido também: por ele se chega ao roteador."""
    ip = ipaddress.ip_address(str(ip).split("%")[0])
    if not ip.is_global or ip.is_multicast:
        return False
    if ip.version == 4:
        return True
    inner = ip.ipv4_mapped or ip.sixtofour or (ip.teredo or (None, None))[1] or (ipaddress.ip_address(int(ip) & 0xFFFFFFFF) if ip in _NAT64 else None)
    return inner is None or is_public(inner)


def checked_ips(host, port):
    """Os IPs da internet para abrir este nome, na ordem do DNS: todos os endereços dele têm de ser da internet."""
    try:
        ips = list(dict.fromkeys(i[4][0] for i in socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)))
    except (OSError, UnicodeError, ValueError):
        raise BlockedAddress(f"não achei o endereço de {host}") from None
    if not ips or not all(is_public(i) for i in ips):
        raise BlockedAddress(f"{host} não é um endereço da internet")
    return ips


def _request_ips(req):
    """Os IPs conferidos do pedido (None nos testes, com as páginas de mentira, ou passando por um proxy, que abre ele mesmo)."""
    sp = urllib.parse.urlsplit(req.full_url)
    try:
        port = sp.port or (443 if sp.scheme == "https" else 80)
    except ValueError:
        raise BlockedAddress("endereço inválido") from None
    if sp.scheme not in ("http", "https") or not sp.hostname:
        raise BlockedAddress("só http e https")
    if LOCAL_TEST_NETWORK:
        return None
    ips = checked_ips(sp.hostname, port)
    proxied = getattr(req, "_tunnel_host", None) or req.selector.lower().startswith(("http://", "https://"))
    return None if proxied else ips


def _enable(ips, port, *r):
    """Um endereço de cada vez, como o socket.create_connection faz com os de um nome: o primeiro pode ser IPv6, numa casa sem ele."""
    for ip in ips[:-1]:
        try:
            return socket.create_connection((ip, port), *r)
        except OSError:
            continue
    return socket.create_connection((ips[-1], port), *r)


def _connection_on_ips(base, ips):
    class Connection(base):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            if ips:  # o nome continua no Host e no certificado; só o IP é o conferido
                self._create_connection = lambda end, *r: _enable(ips, end[1], *r)
    return Connection


class _Http(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_connection_on_ips(http.client.HTTPConnection, _request_ips(req)), req)


class _Https(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_connection_on_ips(http.client.HTTPSConnection, _request_ips(req)), req, context=self._context)


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme.lower() not in ("http", "https"):
            raise BlockedAddress("a página mandou para um endereço que não é http nem https")
        return super().redirect_request(req, fp, code, msg, headers, newurl)  # o IP do novo endereço é conferido ao abrir


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Não segue o desvio: quem pede recebe o 3xx. Para o pedido que leva uma chave, um código ou os cookies de uma conta, que não podem ir a outro endereço."""

    def redirect_request(self, *a, **k):  # noqa: ARG002
        return None


class _SoWeb(urllib.request.BaseHandler):
    handler_order = 100  # antes dos de sempre: um endereço file, ftp ou data não abre

    def _refusal(self, req):
        raise BlockedAddress("só http e https")
    file_open = ftp_open = data_open = _refusal


def opener(cookies=None):
    hs = [_SoWeb(), _Http(), _Https(), _Redirects()]
    if cookies is not None:
        hs.append(urllib.request.HTTPCookieProcessor(cookies))
    return urllib.request.build_opener(*hs)


_opener = opener()


def open_(req, timeout=25):
    """Abre o pedido (um endereço ou um urllib.request.Request) só se ele e cada redirecionamento forem da internet."""
    return _opener.open(req, timeout=timeout)
