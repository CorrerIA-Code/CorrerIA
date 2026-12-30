"""O código do Pix copia e cola: a conferência do fim dele e os campos (o manual do Banco Central, no formato EMV)."""
import re


def checksum(text):
    """O CRC do fim do código (CCITT, começa em FFFF), em quatro letras ou números. Ele conta tudo o que vem antes, também o «6304»."""
    r = 0xFFFF
    for b in text.encode("utf-8"):
        r ^= b << 8
        for _ in range(8):
            r = ((r << 1) ^ 0x1021 if r & 0x8000 else r << 1) & 0xFFFF
    return f"{r:04X}"


def fields(text):
    """{campo: valor}: dois números do campo, dois do tamanho e o valor. Para no que não entende: o valor (54) vem antes do nome (59), que alguns bancos
    contam em bytes, e o checksum já disse que o código está inteiro."""
    out, i = {}, 0
    while re.match(r"[0-9]{4}", text[i:i + 4]):
        n = int(text[i + 2:i + 4])
        out[text[i:i + 2]] = text[i + 4:i + 4 + n]
        i += 4 + n
    return out
