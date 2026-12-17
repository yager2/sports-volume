"""Store calculated values in the workbook's formula cells.

openpyxl writes formulas without results, so phone previews (iPhone Files,
Gmail, Google Drive preview) and other readers that don't calculate show those
cells empty. This asks LibreOffice to calculate a copy of the workbook, then
writes each result next to its formula in the original file; formatting,
charts and the formulas themselves are left exactly as they were.

    python -m tracker.fill_values state_gaming_tracker.xlsx
"""
import html
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

import openpyxl

CELL = re.compile(r'<c r="([A-Z]+[0-9]+)"([^>]*)><f>(.*?)</f>(?:<v\s*/>|<v>[^<]*</v>)?</c>', re.S)


def _soffice():
    for name in ("soffice", "libreoffice"):
        p = shutil.which(name)
        if p:
            return p
    return None


def _calculated_copy(path, tmp):
    exe = _soffice()
    if not exe:
        raise RuntimeError("LibreOffice (soffice) not installed")
    profile = "file://" + os.path.join(tmp, "profile")
    subprocess.run([exe, f"-env:UserInstallation={profile}", "--headless", "--calc",
                    "--convert-to", "xlsx:Calc MS Excel 2007 XML", "--outdir", os.path.join(tmp, "out"), path],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
    out = os.path.join(tmp, "out", os.path.basename(path))
    if not os.path.exists(out):
        raise RuntimeError("LibreOffice produced no file")
    return out


def _sheet_files(z):
    """sheet name -> path of its XML inside the zip"""
    wb = z.read("xl/workbook.xml").decode()
    rels = z.read("xl/_rels/workbook.xml.rels").decode()
    target = {m.group(1): m.group(2) for m in re.finditer(r'<Relationship[^>]*Id="([^"]+)"[^>]*Target="([^"]+)"', rels)}
    target.update({m.group(2): m.group(1) for m in re.finditer(r'<Relationship[^>]*Target="([^"]+)"[^>]*Id="([^"]+)"', rels)})
    out = {}
    for m in re.finditer(r'<sheet [^>]*name="([^"]+)"[^>]*r:id="([^"]+)"', wb):
        t = target[m.group(2)]
        out[html.unescape(m.group(1))] = t.lstrip("/") if t.startswith("/") else posixpath.join("xl", t)
    return out


def _cell_xml(ref, attrs, formula, v):
    attrs = re.sub(r'\s+t="[^"]*"', "", attrs)
    if v is None:
        return f'<c r="{ref}"{attrs} t="str"><f>{formula}</f><v></v></c>'
    if isinstance(v, bool):
        return f'<c r="{ref}"{attrs} t="b"><f>{formula}</f><v>{int(v)}</v></c>'
    if isinstance(v, (int, float)):
        return f'<c r="{ref}"{attrs}><f>{formula}</f><v>{repr(float(v)) if isinstance(v, float) else v}</v></c>'
    s = str(v)
    if s.startswith("#") and s.upper() in ("#DIV/0!", "#N/A", "#NAME?", "#NULL!", "#NUM!", "#REF!", "#VALUE!"):
        return f'<c r="{ref}"{attrs} t="e"><f>{formula}</f><v>{s}</v></c>'
    return f'<c r="{ref}"{attrs} t="str"><f>{formula}</f><v>{html.escape(s, quote=False)}</v></c>'


def fill(path):
    """Returns (formula cells filled, formula errors found)."""
    with tempfile.TemporaryDirectory() as tmp:
        calc = openpyxl.load_workbook(_calculated_copy(os.path.abspath(path), tmp), data_only=True)
        filled = errors = 0
        src = zipfile.ZipFile(path)
        sheets = {v: k for k, v in _sheet_files(src).items()}
        new = os.path.join(tmp, "new.xlsx")
        with zipfile.ZipFile(new, "w", zipfile.ZIP_DEFLATED) as dst:
            for item in src.infolist():
                data = src.read(item.filename)
                name = sheets.get(item.filename)
                if name and name in calc.sheetnames and b"<f>" in data:
                    ws = calc[name]

                    def sub(m):
                        nonlocal filled, errors
                        v = ws[m.group(1)].value
                        filled += 1
                        if isinstance(v, str) and v.startswith("#"):
                            errors += 1
                        return _cell_xml(m.group(1), m.group(2), m.group(3), v)
                    data = CELL.sub(sub, data.decode("utf-8")).encode("utf-8")
                dst.writestr(item, data)
        src.close()
        shutil.move(new, path)
    return filled, errors


if __name__ == "__main__":
    print(fill(sys.argv[1] if len(sys.argv) > 1 else "state_gaming_tracker.xlsx"))
