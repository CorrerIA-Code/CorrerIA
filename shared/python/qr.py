"""O QR Code (a etiqueta e o Cobrar pelo Pix), sem biblioteca de fora: matrix(texto) devolve os quadradinhos (True = escuro), sem a margem.

O texto vai em bytes (UTF-8), com a correção de nível M (lê com até 15% da etiqueta riscada), no menor tamanho que cabe, da versão 1
(21 x 21) à 40. Quem desenha deixa 4 quadradinhos de margem clara em volta. O desenho segue a ISO/IEC 18004."""

# a correção de erro do nível M, por versão: os bytes de correção de cada bloco e quantos blocos
_CORRECTION = (10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26, 26, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28)
_BLOCKS = (1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16, 17, 17, 18, 20, 21, 23, 25, 26, 28, 29, 31, 33, 35, 37, 38, 40, 43, 45, 47, 49)
_MASKS = (lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0, lambda x, y: (x + y) % 3 == 0,
             lambda x, y: (x // 3 + y // 2) % 2 == 0, lambda x, y: x * y % 2 + x * y % 3 == 0, lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
             lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0)

_EXP, _LOG = [1] * 255, [0] * 256
for _i in range(1, 255):
    _EXP[_i] = _EXP[_i - 1] * 2 ^ (0x11D if _EXP[_i - 1] & 0x80 else 0)
    _LOG[_EXP[_i]] = _i


def _times(a, b):
    return _EXP[(_LOG[a] + _LOG[b]) % 255] if a and b else 0


def correction(data, how_many):
    """Os bytes de correção (Reed-Solomon) de um bloco."""
    generator = [1]
    for i in range(how_many):  # (x - 1)(x - 2)(x - 4)…, do maior grau para o menor
        generator = [a ^ _times(b, _EXP[i]) for a, b in zip([*generator, 0], [0, *generator])]
    rest = [0] * how_many
    for d in data:
        f = d ^ rest[0]
        rest = [a ^ _times(g, f) for a, g in zip([*rest[1:], 0], generator[1:])]
    return rest


def alignments(version):
    """Onde ficam os quadros pequenos de alinhamento (o centro, nas linhas e nas colunas)."""
    if version == 1:
        return []
    n = version // 7 + 2
    step = 26 if version == 32 else (version * 4 + n * 2 + 1) // (n * 2 - 2) * 2
    return [6, *[version * 4 + 10 - i * step for i in range(n - 1)][::-1]]


def _bytes_of_the(version):
    """Quantos bytes cabem na versão, os dados e a correção."""
    free_list = (16 * version + 128) * version + 64
    if version >= 2:
        n = version // 7 + 2
        free_list -= (25 * n - 10) * n - 55 + (36 if version >= 7 else 0)
    return free_list // 8


def _data_of(version):
    return _bytes_of_the(version) - _CORRECTION[version - 1] * _BLOCKS[version - 1]


def _encodes(text):
    """(versão, os bytes na ordem em que entram no desenho)."""
    b = text.encode("utf-8")
    for version in range(1, 41):
        account = 8 if version < 10 else 16
        if 4 + account + 8 * len(b) <= 8 * _data_of(version):
            break
    else:
        raise ValueError("o texto não cabe num QR Code")
    fits = 8 * _data_of(version)
    bits = "0100" + format(len(b), f"0{account}b") + "".join(format(c, "08b") for c in b)
    bits += "0" * min(4, fits - len(bits))
    bits += "0" * (-len(bits) % 8)
    data = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    data += [0xEC, 0x11] * ((fits // 8 - len(data) + 1) // 2)
    data = data[:fits // 8]
    # os blocos, os mais curtos primeiro; entram no desenho um byte de cada
    n, c = _BLOCKS[version - 1], _CORRECTION[version - 1]
    short, long_items = divmod(len(data), n)
    blocks, i = [], 0
    for k in range(n):
        t = short + (k >= n - long_items)
        blocks.append(data[i:i + t])
        i += t
    final = [x[j] for j in range(short + 1) for x in blocks if j < len(x)]
    fixed = [correction(x, c) for x in blocks]
    return version, final + [x[j] for j in range(c) for x in fixed]


def _bch(value, generator, bits):
    r = value << bits
    while r.bit_length() > bits:
        r ^= generator << (r.bit_length() - generator.bit_length())
    return value << bits | r


def fmt_kind(mask):
    """Os 15 bits do formato (o nível M é 00), já com a máscara fixa da norma."""
    return _bch(mask, 0x537, 10) ^ 0x5412


def _frame(version):
    """O desenho fixo: os três cantos, os alinhamentos, as linhas de contagem e a versão. None = lugar dos dados."""
    t = version * 4 + 17
    m = [[None] * t for _ in range(t)]
    for cx, cy in ((3, 3), (t - 4, 3), (3, t - 4)):
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                if 0 <= cx + dx < t and 0 <= cy + dy < t:
                    m[cy + dy][cx + dx] = max(abs(dx), abs(dy)) not in (2, 4)
    for i in range(8, t - 8):
        m[6][i] = m[i][6] = i % 2 == 0
    pos = alignments(version)
    for cy in pos:
        for cx in pos:
            if (cx, cy) in ((6, 6), (6, t - 7), (t - 7, 6)):
                continue
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    m[cy + dy][cx + dx] = max(abs(dx), abs(dy)) != 1
    if version >= 7:
        v = _bch(version, 0x1F25, 12)
        for i in range(18):
            m[i // 3][t - 11 + i % 3] = m[t - 11 + i % 3][i // 3] = bool(v >> i & 1)
    _put_format(m, 0)  # guarda o lugar
    return m


def _put_format(m, mask):
    t, f = len(m), fmt_kind(mask)
    for i in range(15):
        b = bool(f >> i & 1)
        # em volta do canto de cima, pulando a linha de contagem; e de novo, metade em cada um dos outros cantos
        x, y = (8, i + (i > 5)) if i < 8 else (15 - i - (i > 8), 8)
        m[y][x] = b
        if i < 8:
            m[8][t - 1 - i] = b
        else:
            m[t - 15 + i][8] = b
    m[t - 8][8] = True


def places(frame):
    """Os (x, y) dos dados, na ordem: duas colunas por vez, da direita para a esquerda, subindo e descendo."""
    t = len(frame)
    for n, right in enumerate(x - (x <= 6) for x in range(t - 1, 0, -2)):
        for v in range(t):
            y = v if n % 2 else t - 1 - v
            for x in (right, right - 1):
                if frame[y][x] is None:
                    yield x, y


def _penalty(m):
    """Quanto o desenho atrapalha a leitura (as quatro regras da norma): fica a máscara de menor castigo."""
    t, total = len(m), 0
    for rows in (m, list(zip(*m))):
        for lin in rows:
            s = "".join("1" if c else "0" for c in lin)
            for is_equal in s.replace("01", "0 1").replace("10", "1 0").split(" "):
                total += len(is_equal) - 2 if len(is_equal) >= 5 else 0
            border = "0000" + s + "0000"
            total += 40 * sum(border.startswith(p, i) for p in ("00001011101", "10111010000") for i in range(t - 2))
    total += 3 * sum(m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1] for y in range(t - 1) for x in range(t - 1))
    dark_tones = sum(map(sum, m))
    return total + 10 * (abs(dark_tones * 20 - t * t * 10) // (t * t))


def matrix(text):
    """Os quadradinhos do QR Code do texto: uma lista de linhas, True = escuro."""
    version, data = _encodes(text)
    frame = _frame(version)
    where = list(places(frame))
    bits = [c >> k & 1 for c in data for k in range(7, -1, -1)]
    bits += [0] * (len(where) - len(bits))
    best = None
    for n, mask in enumerate(_MASKS):
        m = [list(lin) for lin in frame]
        for (x, y), b in zip(where, bits):
            m[y][x] = bool(b) != mask(x, y)
        _put_format(m, n)
        c = _penalty(m)
        if best is None or c < best[0]:
            best = (c, m)
    return best[1]


def bands(m):
    """[(x, y, largura)] das tiras escuras, linha por linha: menos retângulos para desenhar no PDF."""
    out = []
    for y, lin in enumerate(m):
        x = 0
        while x < len(lin):
            until = x
            while until < len(lin) and lin[until]:
                until += 1
            if until > x:
                out.append((x, y, until - x))
            x = until + 1
    return out
