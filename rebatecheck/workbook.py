"""Conservative reader for one flat XLSX worksheet. Never evaluate cell formulas.

Read stored numbers as decimal text. Only the mapped money column can consume
numeric cells. This avoids both float rounding and losing formatted ID zeroes.
"""
import io
import re
import struct
import zipfile
import zlib
from xml.etree import ElementTree as ET

from .inputs import MAX_FILE, MAX_ROWS

S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
MAX_XML = 20 * 1024 * 1024
SHEET = "xl/worksheets/sheet1.xml"


class Number(str):
    """Raw numeric cell with a supported number format."""


class OtherNumber(str):
    """Date-like or unfamiliar format. Allowed only in ignored columns."""


def document(archive, path):
    raw = archive.read(path)
    text = raw.decode("utf-8-sig")
    if "\0" in text or "<!" in text or text.count("<") > 1300000:
        raise ValueError("Unsupported XML declarations or worksheet complexity")
    return ET.fromstring(text)


def plain(node):
    if node is None or len(node) != 1 or node[0].tag != S+"t" or len(node[0]):
        raise ValueError("Use plain text cells without rich formatting")
    value = node[0].text or ""
    if len(value) > 1024 or re.search(r"_[xX][0-9a-fA-F]{4}_", value):
        raise ValueError("Unsupported escaped or long spreadsheet text")
    return value


def index(value, limit):
    if not re.fullmatch("[0-9]{1,8}", value) or int(value) >= limit:
        raise ValueError("Invalid spreadsheet index")
    return int(value)


def read_cell(cell, shared, formats):
    if cell.find(S+"f") is not None:
        raise ValueError("Formulas are unsupported. Export verified values only")
    kind = cell.get("t", "n")
    if kind not in ("s", "inlineStr", "n"):
        raise ValueError("Unsupported spreadsheet cell type")
    if not len(cell):
        return ""
    if len(cell) != 1:
        raise ValueError("Unexpected cell contents")
    if kind == "inlineStr":
        return plain(cell.find(S+"is"))
    if cell[0].tag != S+"v" or len(cell[0]):
        raise ValueError("Invalid spreadsheet value")
    value = cell[0].text or ""
    if kind == "s":
        return shared[index(value, len(shared))]
    if not value:
        return ""
    code = formats[index(cell.get("s", "0"), len(formats))]
    return Number(value) if code in ("0", "1", "2", "3", "4") else OtherNumber(value)


def grid(archive):
    names = archive.namelist()
    if (len(names) > 96 or len(set(n.casefold() for n in names)) != len(names)
            or sum(i.file_size for i in archive.infolist()) > MAX_XML
            or any(i.flag_bits & 1 or i.compress_type not in (0, 8)
                   for i in archive.infolist())):
        raise ValueError("Workbook must be unencrypted and at most 20 MiB expanded")
    if any(n.lower().endswith(".bin") or n.startswith(("xl/externalLinks/", "xl/embeddings/"))
           for n in names):
        raise ValueError("Remove macros and linked content")
    if [n for n in names if re.fullmatch(r"xl/worksheets/[^/]+\.xml", n)] != [SHEET]:
        raise ValueError("Export exactly one worksheet per file")
    if b"macroenabled" in archive.read("[Content_Types].xml").lower():
        raise ValueError("Macro-enabled workbooks are unsupported")
    for name in names:
        if name.endswith(".rels"):
            links = document(archive, name)
            if any(x.get("TargetMode", "Internal") != "Internal" for x in links):
                raise ValueError("External workbook links are unsupported")
    book = document(archive, "xl/workbook.xml")
    sheets = book.findall(S+"sheets/"+S+"sheet")
    if len(sheets) != 1 or sheets[0].get("state", "visible") != "visible":
        raise ValueError("Use one visible worksheet")
    rels = document(archive, "xl/_rels/workbook.xml.rels")
    targets = [i.get("Target") for i in rels if i.get("Id") == sheets[0].get(R+"id")]
    if targets not in (["worksheets/sheet1.xml"], ["/"+SHEET]):
        raise ValueError("Unexpected worksheet relationship")
    formats = ["0"]
    if "xl/styles.xml" in names:
        styles = document(archive, "xl/styles.xml")
        formats = [x.get("numFmtId", "0") for x in styles.findall(S+"cellXfs/"+S+"xf")]
    shared = []
    if "xl/sharedStrings.xml" in names:
        strings = document(archive, "xl/sharedStrings.xml")
        if any(i.tag != S+"si" for i in strings):
            raise ValueError("Unsupported shared strings")
        shared = [plain(i) for i in strings]
    sheet = document(archive, SHEET)
    data = sheet.findall(S+"sheetData")
    if (sheet.tag != S+"worksheet" or len(data) != 1 or sheet.find(S+"mergeCells") is not None
            or any(f.get("zeroHeight", "0") not in ("0", "false") for f in sheet.iter(S+"sheetFormatPr"))
            or any(c.get("hidden", "0") not in ("0", "false") for c in sheet.iter(S+"col"))):
        raise ValueError("Use a flat worksheet without hidden columns or merged cells")
    width = None
    previous = 0
    budget = MAX_FILE
    for row in data[0]:
        number = index(row.get("r", ""), MAX_ROWS+2)
        if (row.tag != S+"row" or number <= previous or row.get("hidden", "0") not in ("0", "false")
                or (previous == 0 and number != 1)):
            raise ValueError("Use visible, ordered rows with a header in row 1")
        previous = number
        cells = []
        for cell in row:
            match = re.fullmatch(r"([A-Z]{1,2})([1-9][0-9]{0,4})", cell.get("r", ""))
            if cell.tag != S+"c" or not match or int(match[2]) != number:
                raise ValueError("Invalid cell reference")
            col = 0
            for char in match[1]:
                col = col*26 + ord(char) - 64
            if col <= len(cells) or col > (80 if width is None else width):
                raise ValueError("Unexpected column or duplicate cell")
            cells.extend([""]*(col-len(cells)-1))
            value = read_cell(cell, shared, formats)
            budget -= len(value.encode("utf-8"))+1
            if budget < 0:
                raise ValueError("Decoded workbook values exceed 5 MiB")
            cells.append(value)
        if width is None:
            width = len(cells)
            if any(type(x) is not str for x in cells):
                raise ValueError("Column headers must be text")
        elif not cells:
            continue
        yield number, cells + [""]*(width-len(cells))


def rows(blob):
    if not 0 < len(blob) <= MAX_FILE:
        raise ValueError("Expected a workbook up to 5 MiB")
    try:
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            yield from grid(archive)
    except (zipfile.BadZipFile, ET.ParseError, UnicodeError, KeyError, EOFError, OSError,
            NotImplementedError, zlib.error, OverflowError, struct.error, LookupError) as exc:
        raise ValueError("Invalid or unsupported XLSX file") from exc
