#!/usr/bin/env python3
"""Independent, read-only dataset audit against local PDF layout extraction.

Produces evidence and candidate differences, not automatic corrections. Wrapped
PDF cells and model notation aliases need review before interpreting differences.
"""
import json
import re
import subprocess
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "audit"
OUT.mkdir(exist_ok=True)

def clean(value):
    return re.sub(r"\s+", " ", value.replace("\u00ad\n", "").replace("\u00ad", "")).strip()

def canonical(value):
    return re.sub(r"[\s/\-]", "", clean(value)).lower()

def read_pdf(name):
    pdf = ROOT / "Matter" / f"Matter-1.5-{name}.pdf"
    text = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], text=True)
    lines = text.splitlines()
    headings = []
    for i, line in enumerate(lines):
        m = re.match(r"^(\d+(?:\.\d+)+)\.\s+(.+?)\s*$", line)
        if m and not re.search(r"\.\s+\.", m[2]):
            headings.append({"section": m[1], "title": m[2], "line": i})
    for j, heading in enumerate(headings):
        heading["end"] = headings[j+1]["line"] if j+1 < len(headings) else len(lines)
        chapter = next((i for i in range(heading["line"]+1, heading["end"]) if lines[i].startswith("Chapter ")), None)
        if chapter is not None:
            heading["end"] = chapter
    return {"file": pdf.name, "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(), "lines": lines, "headings": headings}

def rows(lines, columns):
    """Extract only column-aligned rows; keep page headers out of wrapped cells."""
    result = []
    current = None
    for line in lines:
        if line.startswith("Chapter "):
            break
        if "Cluster ID" in line and "Element" in line:
            columns = [("id", 0), ("cluster", line.index("Cluster", 1)), ("element", line.index("Element")), ("name", line.index("Name")), ("constraint", line.index("Constraint")), ("access", line.index("Access")), ("conformance", line.index("Confor"))]
            continue
        if line.strip().replace(" ", "") in ["Namemance", "mance", "Name"]:
            continue
        if re.match(r"^0x[0-9A-Fa-f]{4,8}\b", line):
            current = {key: [] for key, _ in columns}
            result.append(current)
        elif not current or not line.strip() or line[:columns[1][1]].strip():
            continue
        if "Copyright" in line or "Conformance" in line or "Confor" in line or "Page " in line:
            continue
        for i, (key, start) in enumerate(columns):
            end = columns[i+1][1] if i+1 < len(columns) else len(line)
            part = line[start:end].strip()
            if part:
                current[key].append(part)
    return [{key: clean("\n".join(value)) for key, value in row.items()} for row in result]

def cluster_table(lines, header):
    result = []
    current = None
    name_start = header.index("Cluster Name") if "Cluster Name" in header else header.index("Cluster", 1)
    conf_start = header.index("Conformance")
    role_start = header.index("Client/Server")
    for line in lines:
        if "Client/Server" in line and "Conformance" in line:
            name_start = line.index("Cluster Name") if "Cluster Name" in line else line.index("Cluster", 1)
            conf_start = line.index("Conformance")
            role_start = line.index("Client/Server")
            continue
        match = re.match(r"^(0x[\da-fA-F]{4})\s+(.+)\s+(Client|Server)\b", line[:conf_start], re.I)
        if match:
            current = {"id": match[1], "name": match[2], "role": match[3].title(), "conformance": line[conf_start:].strip()}
            result.append(current)
        elif current and line.strip() and not line[:name_start].strip() and "Copyright" not in line and "Page " not in line:
            current["name"] += "\n" + line[name_start:role_start].strip()
            current["conformance"] += "\n" + line[conf_start:].strip()
    return [{k: clean(v) for k, v in row.items()} for row in result]

docs = {name: read_pdf(name) for name in ["Device-Library-Specification", "Application-Cluster-Specification", "Core-Specification", "Standard-Namespaces"]}
doc = docs["Device-Library-Specification"]
devices = json.loads((ROOT / "src/data/devices.json").read_text())
device_sections = {d["section"]: d for d in devices}
source_devices = []
for heading in doc["headings"]:
    if heading["title"] != "Classification":
        continue
    owner = ".".join(heading["section"].split(".")[:2])
    title = next(h["title"] for h in doc["headings"] if h["section"] == owner)
    ids = re.findall(r"^0x[0-9A-Fa-f]{4}\b", "\n".join(doc["lines"][heading["line"]+1:heading["end"]]), re.M)
    source_devices.extend({"section": owner, "id": value, "name": re.sub(r" Device Type$", "", title, flags=re.I)} for value in ids)
source_by_section = {d["section"]: d for d in source_devices}
cluster_rows = []
element_rows = []
relation_sections = []
for heading in doc["headings"]:
    section, title = heading["section"], heading["title"]
    owner = ".".join(section.split(".")[:2])
    device = source_by_section.get(owner)
    lines = doc["lines"][heading["line"]+1:heading["end"]]
    if title == "Cluster Requirements":
        header = next((line for line in lines if "Client/Server" in line and "Conformance" in line), None)
        if not header:
            continue
        columns = [("id", 0), ("name", header.index("Cluster Name") if "Cluster Name" in header else header.index("Cluster", 1)), ("role", header.index("Client/Server"))]
        if "Quality" in header:
            columns.append(("quality", header.index("Quality")))
        columns.append(("conformance", header.index("Conformance")))
        for row in cluster_table(lines, header):
            row.update(section=section, device=device["name"] if device else "Base Device Type", device_id=device["id"] if device else None)
            cluster_rows.append(row)
    if title == "Element Requirements":
        header = next((line for line in lines if "Cluster ID" in line and "Element" in line), None)
        if not header:
            continue
        columns = [("id", 0), ("cluster", header.index("Cluster", 1)), ("element", header.index("Element")), ("name", header.index("Name")), ("constraint", header.index("Constraint")), ("access", header.index("Access")), ("conformance", header.index("Confor"))]
        for row in rows(lines, columns):
            if row["name"].startswith("CurrentLevel 1 to"):
                row["name"] = "CurrentLevel"
                row["constraint"] = "1 to " + row["constraint"]
            row.update(section=section, device=device["name"] if device else "Base Device Type", device_id=device["id"] if device else None)
            element_rows.append(row)
    if any(word in title for word in ["Device Type Requirements", "Endpoint Composition", "Condition Requirements", "Component Device", "Semantic Tag Requirements"]):
        relation_sections.append({"section": section, "title": title, "device": device["name"] if device else None})

differences = []
for source in cluster_rows:
    if not source["device_id"]:
        continue
    device = next((d for d in devices if d["id"] == source["device_id"]), None)
    match = next((c for c in device["clusters"] if c["id"].lower() == source["id"].lower() and c["role"] == source["role"]), None) if device else None
    actual = match.get("condition", {"required": "M", "optional": "O"}.get(match["status"], "")) if match else None
    if actual is None or canonical(actual) != canonical(source["conformance"]):
        differences.append({"kind": "missing" if match is None else "conformance", **source, "displayed": actual})
    if match and canonical(match["name"]) != canonical(source["name"]):
        differences.append({"kind": "name", **source, "displayed": match["name"]})
for device in devices:
    for cluster in device["clusters"]:
        if not any(s["device_id"] == device["id"] and s["id"].lower() == cluster["id"].lower() and s["role"] == cluster["role"] for s in cluster_rows):
            differences.append({"kind": "extra", "device": device["name"], "section": device["section"], "id": cluster["id"], "name": cluster["name"], "role": cluster["role"], "displayed": cluster.get("condition", cluster["status"])})

evidence = {"sources": [{"file": d["file"], "sha256": d["sha256"]} for d in docs.values()], "source_devices": source_devices, "clusters": cluster_rows, "elements": element_rows, "relations": relation_sections, "cluster_differences": differences}
(OUT / "device-evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")
print(f"PDF classification rows: {len(source_devices)}; catalog devices: {len(devices)}")
print(f"Direct PDF cluster rows (including Base): {len(cluster_rows)}; element rules: {len(element_rows)}; relationship sections: {len(relation_sections)}")
print(f"Cluster comparison candidates: {len(differences)}")
print("Full cluster evidence: audit/device-evidence.json")

# Attribute tables are independently extracted from both normative documents.
# Model xrefs locate candidate sections, but are not treated as evidence themselves.
model_path = OUT / "model-evidence.json"
subprocess.run(["node", str(ROOT / "scripts/audit_model.mjs"), str(model_path)], check=True)
model = json.loads(model_path.read_text())
cluster_models = {c["name"]: c for c in model["definitions"] if c["tag"] == "cluster"}
by_id = {c["id"]: c for c in cluster_models.values() if "id" in c}

identity_results = []
for cid in sorted({int(c["id"], 16) for d in devices for c in d["clusters"]}):
    cluster = by_id[cid]
    resource_owner = cluster
    visited = set()
    ref = None
    while resource_owner and resource_owner["name"] not in visited:
        visited.add(resource_owner["name"])
        ref = model["resources"].get(f'cluster:{resource_owner["name"]}', {}).get("xref")
        if ref:
            break
        resource_owner = cluster_models.get(resource_owner.get("type"))
    matches = []
    if ref:
        label, section = ref.split("§")
        document = docs[{"cluster": "Application-Cluster-Specification", "core": "Core-Specification"}[label]]
        for heading in document["headings"]:
            if heading["section"].startswith(section + ".") and heading["title"] in ["Cluster ID", "Cluster IDs", "Cluster Identifiers"]:
                body = "\n".join(document["lines"][heading["line"]+1:heading["end"]])
                if cid in [int(value, 16) for value in re.findall(r"^\s*(0x[0-9A-Fa-f]+)\b", body, re.M)]:
                    matches.append(f'{label}§{heading["section"]}')
    identity_results.append({"id": f"0x{cid:04X}", "name": cluster["name"], "model_reference": ref, "pdf_id_tables": matches})
(OUT / "cluster-identity-evidence.json").write_text(json.dumps(identity_results, indent=2) + "\n")
print("Cluster IDs verified in local ID tables:", sum(bool(c["pdf_id_tables"]) for c in identity_results), "/", len(identity_results))

def attribute_table(lines):
    columns = None
    result = []
    current = None
    for line in lines:
        if re.match(r"^\s*ID\s+Name\s+Type\s+", line) and "Confor" in line and "Acce" in line:
            columns = [(key, line.index(label)) for key, label in [("id", "ID"), ("name", "Name"), ("type", "Type"), ("constraint", "Con"), ("quality", "Qual"), ("fallback", "Fall" if "Fall" in line else "Default"), ("access", "Acce"), ("confor", "Confor")] if label in line]
            continue
        if not columns or re.search(r"Copyright|Page \d|Matter Specification|Matter Application", line):
            continue
        token = re.match(r"^(0x[0-9A-Fa-f]+|\d+)\s", line)
        if current and len("".join(current["id"])) == 4 and "".join(current["id"]).startswith("0x") and re.match(r"^[0-9A-Fa-f]{2}\s", line):
            current["id"].append(line.split()[0])
        elif re.match(r"^(?:0x[0-9A-Fa-f]+|\d+)\s", line):
            current = {key: [] for key, _ in columns}
            current["id"] = [token[1]]
            result.append(current)
        elif line[:columns[1][1]].strip():
            current = None
            continue
        elif not current or not line.strip() or line.strip() in ["mance", "strai ity      back ss", "nt"]:
            continue
        for i, (key, start) in enumerate(columns):
            if key == "id":
                continue
            end = columns[i+1][1] if i+1 < len(columns) else len(line)
            current.setdefault(key, []).append(line[start:end].strip())
    output = [{key: clean("\n".join(value)) for key, value in row.items()} for row in result]
    for row in output:
        row["id"] = row["id"].replace(" ", "")
    return output

table_index = {}
for label, name in [("cluster", "Application-Cluster-Specification"), ("core", "Core-Specification")]:
    document = docs[name]
    for heading in document["headings"]:
        if heading["title"] in ["Attributes", "Attribute List", "Attributes List"]:
            table = attribute_table(document["lines"][heading["line"]+1:heading["end"]])
            table_index[f'{label}§{heading["section"]}'] = table

# Independently recover column positions from PDF coordinates to avoid proportional
# font/layout drift. Keep raw coordinate evidence for review and page references.
from audit_pdf_tables import extract as coordinate_extract
coordinate_tables = {}
for name, label in [("Application-Cluster-Specification", "cluster"), ("Core-Specification", "core")]:
    coordinate_tables.update(coordinate_extract(name, label))
(OUT / "coordinate-tables.json").write_text(json.dumps(coordinate_tables, indent=2) + "\n")
for section, table in coordinate_tables.items():
    table_index[section] = [{**row, "confor": row.get("conformance", "")} for row in table["rows"]]

def source_attributes(cluster, visited=None):
    visited = set() if visited is None else visited
    if not cluster or cluster["name"] in visited:
        return {}, []
    visited.add(cluster["name"])
    values, refs = source_attributes(cluster_models.get(cluster.get("type")), visited)
    ref = model["resources"].get(f'cluster:{cluster["name"]}', {}).get("xref")
    if ref:
        for section, table in table_index.items():
            if section.startswith(ref + ".") and section.count(".") == ref.count(".") + 1:
                refs.append(section)
                variants = {}
                for row in table:
                    row = {**row, "section": section}
                    aid = int(row["id"], 16 if row["id"].startswith("0x") else 10)
                    variants.setdefault(aid, []).append(row)
                    values[aid] = {**values.get(aid, {}), **{key: value for key, value in row.items() if value}}
                for aid, alternatives in variants.items():
                    if len(alternatives) > 1:
                        values[aid]["variants"] = alternatives
    return values, refs

attribute_results = []
for cid in sorted({int(c["id"], 16) for d in devices for c in d["clusters"]}):
    cluster = by_id[cid]
    source, refs = source_attributes(cluster)
    shown = {}
    for device in devices:
        for c in device["clusters"]:
            if int(c["id"], 16) == cid:
                for field, status in [("mandatoryAttributes", "M"), ("optionalAttributes", "O"), ("conditionalAttributes", None)]:
                    for a in c[field]:
                        # Audit baseline independently; device overrides are compared below.
                        shown[int(a["id"], 16)] = {**a, "conformance": a.get("condition", status)}
    issues = []
    for aid, a in shown.items():
        s = source.get(aid)
        if not s:
            issues.append({"kind": "unmatched_attribute", "attribute": a})
            continue
        if canonical(a["name"]) != canonical(s["name"]):
            issues.append({"kind": "name", "attribute": a, "source": s})
        if a.get("requirementSource") != "device" and canonical(a["conformance"] or "") != canonical(s.get("confor", "")):
            issues.append({"kind": "conformance", "attribute": a, "source": s})
        if canonical(a["type"]) != canonical(s.get("type", "")):
            issues.append({"kind": "type", "attribute": a, "source": s})
    for aid, s in source.items():
        if aid not in shown:
            issues.append({"kind": "not_displayed", "source": s})
    attribute_results.append({"id": f"0x{cid:04X}", "name": cluster["name"], "pdf_tables": refs, "source_count": len(source), "displayed_count": len(shown), "candidates": issues})
(OUT / "attribute-evidence.json").write_text(json.dumps(attribute_results, indent=2) + "\n")

override_results = []
for rule in element_rows:
    if rule["element"] != "Attribute":
        continue
    device = next((d for d in devices if d["id"] == rule["device_id"]), None)
    matches = []
    if device:
        for c in device["clusters"]:
            if c["id"].lower() != rule["id"].lower():
                continue
            for field, status in [("mandatoryAttributes", "M"), ("optionalAttributes", "O"), ("conditionalAttributes", None)]:
                for attribute in c[field]:
                    if canonical(attribute["name"]) == canonical(rule["name"]):
                        matches.append({"role": c["role"], "conformance": attribute.get("condition", status), "source": attribute.get("requirementSource")})
    override_results.append({"pdf": rule, "displayed": matches})
(OUT / "override-evidence.json").write_text(json.dumps(override_results, indent=2) + "\n")

descriptions = json.loads((ROOT / "src/data/descriptions.json").read_text())
def words(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())
device_text = words("\n".join(doc["lines"]))
other_text = {label: words("\n".join(docs[label]["lines"])) for label in ["Application-Cluster-Specification", "Core-Specification"]}
description_results = []
for key, value in descriptions.items():
    snippet = re.sub(r"^Based on [^:]+: ", "", value).rstrip("…")
    text = words(snippet)
    corpora = {"Device-Library-Specification": device_text} if key.startswith("d/") else other_text
    found = [name for name, corpus in corpora.items() if text and text in corpus]
    description_results.append({"key": key, "status": "wording_match" if found else "missing_description" if not text else "needs_review", "documents": found, "text": value})
(OUT / "description-evidence.json").write_text(json.dumps(description_results, indent=2) + "\n")
from collections import Counter
print("Attribute table coverage:", sum(bool(c["pdf_tables"]) for c in attribute_results), "/", len(attribute_results))
print("Attribute candidate counts:", dict(Counter(i["kind"] for c in attribute_results for i in c["candidates"])))
print("Device attribute override rows:", len(override_results))
print("Description wording checks:", dict(Counter(d["status"] for d in description_results)))
