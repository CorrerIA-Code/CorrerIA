"""Um backup como o que o Home Assistant baixa (o tarfile do Python é o que ele usa), com o GerencIA e a pasta share: python backup_de_mentira.py <arquivo>"""
import io
import json
import sys
import tarfile


def pedaco(fora, nome, coisas):
    m = io.BytesIO()
    with tarfile.open(fileobj=m, mode="w:gz") as t:
        for n, d in coisas:
            i = tarfile.TarInfo(n)
            i.type, i.mode, i.size = (tarfile.DIRTYPE, 0o755, 0) if d is None else (tarfile.REGTYPE, 0o600, len(d))
            t.addfile(i, io.BytesIO(d or b""))
    i = tarfile.TarInfo(nome)
    i.size = m.tell()
    m.seek(0)
    fora.addfile(i, m)


with tarfile.open(sys.argv[1], "w") as f:
    pedaco(f, "./a1b2c3d4_gerencia.tar.gz", [(".", None), ("./addon.json", b"{}"), ("data", None), ("data/options.json", b"{}"), ("data/veio-do-backup.json", b'{"da": "Ana"}')])
    pedaco(f, "./share.tar.gz", [(".", None), ("./gerencia", None)])
    d = json.dumps({"addons": [{"slug": "a1b2c3d4_gerencia", "version": "1.0.0"}]}).encode()
    i = tarfile.TarInfo("./backup.json")
    i.size = len(d)
    f.addfile(i, io.BytesIO(d))
