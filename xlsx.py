"""Gerador mínimo de .xlsx (v0.8.10), só com a biblioteca padrão (zipfile + XML). Uma ou mais abas, cabeçalho do escritório,
linha de títulos com filtro e congelada, colunas de texto, número, moeda (R$) e data. Sem fórmulas, sem macros, sem imagens."""
import datetime as dt
import io
import zipfile
from xml.sax.saxutils import escape

_EPOCA = dt.date(1899, 12, 30)


def _col(n):
    s = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _limpo(t):
    # remove caracteres de controle proibidos em XML
    return "".join(c for c in str(t) if c in "\t\n\r" or ord(c) >= 32)


def _celula(ref, v, tipo, estilo_txt):
    if v is None or v == "":
        return f'<c r="{ref}" s="{estilo_txt}"/>'
    if tipo == "n":
        return f'<c r="{ref}" s="3"><v>{float(v)}</v></c>'
    if tipo == "moeda":
        return f'<c r="{ref}" s="4"><v>{float(v)}</v></c>'
    if tipo == "data":
        try:
            n = (dt.date.fromisoformat(str(v)[:10]) - _EPOCA).days
            return f'<c r="{ref}" s="5"><v>{n}</v></c>'
        except ValueError:
            pass
    return f'<c r="{ref}" s="{estilo_txt}" t="inlineStr"><is><t xml:space="preserve">{escape(_limpo(v))}</t></is></c>'


def gerar(abas):
    """abas: [{nome, cabecalho: [linhas de texto; a 1ª em negrito], titulo, colunas: [{t, w, tipo}], linhas: [[...]]}] -> bytes do .xlsx"""
    estilos = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<numFmts count="2"><numFmt numFmtId="164" formatCode="&quot;R$&quot; #,##0.00"/><numFmt numFmtId="165" formatCode="dd/mm/yyyy"/></numFmts>
<fonts count="4"><font><sz val="10"/><name val="Calibri"/></font><font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font><font><b/><sz val="13"/><color rgb="FF143A31"/><name val="Calibri"/></font><font><i/><sz val="9"/><color rgb="FF5B6578"/><name val="Calibri"/></font></fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF1F5245"/></patternFill></fill></fills>
<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border><border><left/><right/><top/><bottom style="thin"><color rgb="FFB38B3A"/></bottom><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="9">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>
<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/>
<xf numFmtId="4" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyAlignment="1"><alignment vertical="top"/></xf>
<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyAlignment="1"><alignment vertical="top"/></xf>
<xf numFmtId="165" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyAlignment="1"><alignment horizontal="left" vertical="top"/></xf>
<xf numFmtId="0" fontId="3" fillId="0" borderId="0" xfId="0" applyFont="1"/>
<xf numFmtId="0" fontId="2" fillId="0" borderId="1" xfId="0" applyFont="1" applyBorder="1"/>
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>"""
    nomes_usados = set()
    pastas, fol = [], []
    for i, ab in enumerate(abas, 1):
        nome = "".join(c for c in str(ab.get("nome") or f"Planilha{i}") if c not in "[]:*?/\\")[:31] or f"Planilha{i}"
        base, k = nome, 2
        while nome.lower() in nomes_usados:
            nome = f"{base[:28]}_{k}"
            k += 1
        nomes_usados.add(nome.lower())
        cols = ab["colunas"]
        linhas_xml, r = [], 1
        for j, t in enumerate(ab.get("cabecalho") or []):
            linhas_xml.append(f'<row r="{r}">{_celula(f"A{r}", t, "s", 7 if j == 0 else 6)}</row>')
            r += 1
        if ab.get("titulo"):
            linhas_xml.append(f'<row r="{r}">{_celula(f"A{r}", ab["titulo"], "s", 2)}</row>')
            r += 1
        r += 1
        cab_r = r
        linhas_xml.append(f'<row r="{r}" ht="30" customHeight="1">' + "".join(
            f'<c r="{_col(c)}{r}" s="1" t="inlineStr"><is><t>{escape(_limpo(col["t"]))}</t></is></c>' for c, col in enumerate(cols)) + "</row>")
        for lin in ab["linhas"]:
            r += 1
            linhas_xml.append(f'<row r="{r}">' + "".join(_celula(f"{_col(c)}{r}", (lin[c] if c < len(lin) else None), col.get("tipo", "s"), 0)
                                                         for c, col in enumerate(cols)) + "</row>")
        ult = _col(len(cols) - 1)
        larg = "".join(f'<col min="{c + 1}" max="{c + 1}" width="{col.get("w", 16)}" customWidth="1"/>' for c, col in enumerate(cols))
        paineis = f'<sheetViews><sheetView workbookViewId="0"><pane ySplit="{cab_r}" topLeftCell="A{cab_r + 1}" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
        filtro = f'<autoFilter ref="A{cab_r}:{ult}{max(r, cab_r)}"/>' if ab["linhas"] else ""
        orient = f'<pageSetup paperSize="9" orientation="{ab.get("orientacao", "landscape")}" fitToWidth="1" fitToHeight="0"/>'
        fol.append(f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                   f'<sheetPr><pageSetUpPr fitToPage="1"/></sheetPr>{paineis}<cols>{larg}</cols><sheetData>{"".join(linhas_xml)}</sheetData>{filtro}'
                   f'<pageMargins left="0.4" right="0.4" top="0.5" bottom="0.5" header="0.3" footer="0.3"/>{orient}</worksheet>')
        pastas.append(nome)
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
          + "".join(f'<sheet name="{escape(n)}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(pastas, 1)) + "</sheets></workbook>")
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(pastas) + 1))
            + f'<Relationship Id="rId{len(pastas) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')
    tipos = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
             '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
             '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
             + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1, len(pastas) + 1))
             + "</Types>")
    raiz = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", tipos)
        z.writestr("_rels/.rels", raiz)
        z.writestr("xl/workbook.xml", wb)
        z.writestr("xl/_rels/workbook.xml.rels", rels)
        z.writestr("xl/styles.xml", estilos)
        for i, x in enumerate(fol, 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", x)
    return buf.getvalue()
