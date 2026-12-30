# -*- coding: utf-8 -*-
"""Uma planilha do Excel (.xlsx) de uma aba, só com a biblioteca padrão, como a do EconomIA: o cabeçalho em
negrito, parado no alto, e as datas como datas (o Excel ordena e filtra por elas)."""
import io
import re
import zipfile
from datetime import date
from xml.sax.saxutils import escape

KIND = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
DAY_ZERO = date(1899, 12, 30)  # o dia 0 do Excel
OUT_MARK = re.compile("[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f\\ufffe\\uffff]")  # o que o XML não aceita
HDR = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
DOC = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PAC = "http://schemas.openxmlformats.org/package/2006"
SHEET = "application/vnd.openxmlformats-officedocument.spreadsheetml."


def _cell(ref, v, header):
    if v is None or v == "":
        return ""
    if isinstance(v, date):
        return f'<c r="{ref}" s="2"><v>{(v - DAY_ZERO).days}</v></c>'
    return f'<c r="{ref}" t="inlineStr"{' s="1"' if header else ""}><is><t xml:space="preserve">{escape(OUT_MARK.sub("", str(v)))}</t></is></c>'


def xlsx(tab, header, rows, widths):
    """Os bytes da planilha: aba: o nome dela; cabecalho: os nomes das colunas (até 26); linhas: listas de textos, datas ou None."""
    body = "".join(f'<row r="{n}">{"".join(_cell(f"{chr(65 + c)}{n}", v, n == 1) for c, v in enumerate(row))}</row>' for n, row in enumerate([header, *rows], 1))
    cols = "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths, 1))
    parts = {
        "[Content_Types].xml": f'{HDR}<Types xmlns="{PAC}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                               f'<Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="{SHEET}sheet.main+xml"/>'
                               f'<Override PartName="/xl/worksheets/sheet1.xml" ContentType="{SHEET}worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="{SHEET}styles+xml"/></Types>',
        "_rels/.rels": f'{HDR}<Relationships xmlns="{PAC}/relationships"><Relationship Id="rId1" Type="{DOC}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'{HDR}<workbook {NS} xmlns:r="{DOC}"><sheets><sheet name="{escape(tab)}" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": f'{HDR}<Relationships xmlns="{PAC}/relationships"><Relationship Id="rId1" Type="{DOC}/worksheet" Target="worksheets/sheet1.xml"/>'
                                      f'<Relationship Id="rId2" Type="{DOC}/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": f'{HDR}<styleSheet {NS}><numFmts count="1"><numFmt numFmtId="164" formatCode="dd/mm/yyyy"/></numFmts>'
                         '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
                         '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
                         '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
                         '<cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
                         '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs></styleSheet>',
        "xl/worksheets/sheet1.xml": f'{HDR}<worksheet {NS}><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
                                    f'<cols>{cols}</cols><sheetData>{body}</sheetData></worksheet>',
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, txt in parts.items():
            z.writestr(name, txt)
    return buf.getvalue()
