"""Extract attribute tables by PDF word coordinates, avoiding layout column drift."""
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NS = "{http://www.w3.org/1999/xhtml}"

def normalize(parts):
    return re.sub(r"\s+", " ", "\n".join(parts).replace("\u00ad\n", "").replace("\u00ad", "")).strip()

def extract(name, label):
    process = subprocess.Popen(["pdftotext", "-bbox-layout", str(ROOT / "Matter" / f"Matter-1.5-{name}.pdf"), "-"], stdout=subprocess.PIPE)
    tables = {}
    heading = None
    columns = None
    current = None
    header_pending = False
    page_number = 0
    for _, page in ET.iterparse(process.stdout, events=["end"]):
        if page.tag != NS + "page":
            continue
        page_number += 1
        words = sorted([(float(w.attrib["yMin"]), float(w.attrib["xMin"]), w.text or "") for w in page.iter(NS + "word") if 35 <= float(w.attrib["yMin"]) < 795], key=lambda w: (w[0], w[1]))
        lines = []
        for word in words:
            if not lines or abs(lines[-1][0][0] - word[0]) > 2:
                lines.append([word])
            else:
                lines[-1].append(word)
        for line in lines:
            line.sort(key=lambda w: w[1])
            text = " ".join(w[2] for w in line)
            match = re.match(r"^(\d+(?:\.\d+)+)\.\s+(.+)$", text)
            if match and not re.search(r"\.\s+\.", text):
                section, title = match.groups()
                heading = f"{label}§{section}" if title in ["Attributes", "Attribute List", "Attributes List", "Global Elements"] else None
                if heading:
                    tables.setdefault(heading, {"title": title, "page": page_number, "rows": []})
                columns = current = None
                continue
            if not heading:
                continue
            tokens = [word[2].replace("\u00ad", "") for word in line]
            if text.startswith("Table "):
                current = columns = None
                continue
            if header_pending and set(tokens) <= {"mance", "strai", "nt", "ity", "back", "ss", "straint"}:
                continue
            if tokens[0] == "ID" and "Name" in tokens and "Type" in tokens and any(token.startswith("Confor") for token in tokens):
                columns = []
                header_pending = True
                for _, x, token in line:
                    token = token.replace("\u00ad", "")
                    key = next((key for key, prefix in [("id", "ID"), ("name", "Name"), ("element", "Element"), ("type", "Type"), ("conformance", "Confor"), ("constraint", "Con"), ("quality", "Qual"), ("fallback", "Fall"), ("fallback", "Default"), ("access", "Acce")] if token.startswith(prefix)), None)
                    if key:
                        columns.append((key, x))
                continue
            if not columns:
                continue
            first = line[0][2]
            row_id = re.fullmatch(r"(?:0x[0-9A-Fa-f]+|\d+)", first) and abs(line[0][1] - columns[0][1]) < 3
            wrapped_id = current and len("".join(current["cells"]["id"])) == 4 and "".join(current["cells"]["id"]).startswith("0x") and re.fullmatch(r"[0-9A-Fa-f]{2}", first) and row_id
            if row_id and not wrapped_id:
                header_pending = False
                current = {"page": page_number, "cells": {key: [] for key, _ in columns}}
                current["cells"]["id"] = [first]
                tables[heading]["rows"].append(current)
            elif wrapped_id:
                current["cells"]["id"].append(first)
            elif line[0][1] < columns[1][1] - 2:
                # Narrative text at the left margin ends the table.
                current = None
            if not current:
                continue
            cells = {}
            for _, x, text in line:
                key = next((key for key, start in reversed(columns) if x >= start - 2), None)
                if key and key != "id":
                    cells.setdefault(key, []).append(text)
            for key, parts in cells.items():
                current["cells"].setdefault(key, []).append(" ".join(parts))
        page.clear()
    if process.wait() != 0:
        raise RuntimeError(f"PDF conversion failed: {name}")
    for table in tables.values():
        table["rows"] = [{"page": row["page"], **{key: normalize(parts) for key, parts in row["cells"].items()}} for row in table["rows"]]
        for row in table["rows"]:
            row["id"] = row["id"].replace(" ", "")
        if table["title"] == "Global Elements":
            table["rows"] = [row for row in table["rows"] if row.get("element") == "attribute"]
    return tables

if __name__ == "__main__":
    tables = {}
    for name, label in [("Application-Cluster-Specification", "cluster"), ("Core-Specification", "core")]:
        tables.update(extract(name, label))
    (ROOT / "audit/coordinate-tables.json").write_text(json.dumps(tables, indent=2) + "\n")
    print(f"Extracted {sum(len(t['rows']) for t in tables.values())} rows from {len(tables)} attribute/global sections using word coordinates.")
