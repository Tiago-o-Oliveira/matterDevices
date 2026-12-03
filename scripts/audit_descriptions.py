"""Check tooltip wording in its associated local normative section, not globally."""
import json
import re
import subprocess
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "audit"
model = json.loads((OUT / "model-evidence.json").read_text())
devices = json.loads((ROOT / "src/data/devices.json").read_text())
descriptions = json.loads((ROOT / "src/data/descriptions.json").read_text())
clusters = {c["name"]: c for c in model["definitions"] if c["tag"] == "cluster"}
by_id = {c["id"]: c for c in clusters.values() if "id" in c}
device_by_id = {int(d["id"], 16): d for d in devices}
attributes = {}
for device in devices:
    for cluster in device["clusters"]:
        for attribute in cluster["mandatoryAttributes"] + cluster["optionalAttributes"] + cluster["conditionalAttributes"]:
            attributes[f'a/{cluster["id"]}/{attribute["id"]}'] = attribute

def words(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())

def normalize_prose(text):
    text = re.sub(r"(?im)^.*(?:Copyright ©|Connectivity Standards Alliance Document|^Page \d).*$", "", text)
    text = re.sub(r"\s+", " ", text.replace("\u00ad", ""))
    # Common mechanically shortened phrasing used by the package documentation.
    text = re.sub(r"\bThis attribute (?:SHALL |shall )?(?:indicates?|represents?)\b", "Indicates", text)
    text = re.sub(r"\bThis attribute (?:SHALL |shall )be null\b", "Null", text)
    text = re.sub(r">\s*\[!NOTE\]\s*>?", "", text)
    text = re.sub(r"\bNOTE\b:?", "", text)
    return words(text)

documents = {}
for label, name in [("device", "Device-Library-Specification"), ("cluster", "Application-Cluster-Specification"), ("core", "Core-Specification")]:
    text = subprocess.check_output(["pdftotext", "-layout", str(ROOT / "Matter" / f"Matter-1.5-{name}.pdf"), "-"], text=True)
    matches = [m for m in re.finditer(r"^\f?(\d+(?:\.\d+)+)\.\s+([^\n]+)", text, re.M) if not re.search(r"\.\s+\.", m[2])]
    sections = {}
    for i, match in enumerate(matches):
        next_section = matches[i+1].start() if i+1 < len(matches) else len(text)
        end = next((m.start() for m in matches[i+1:] if not m[1].startswith(match[1] + ".")), len(text))
        sections[match[1]] = {"title": match[2].strip(), "page": text.count("\f", 0, match.end()) + 1, "text": text[match.end():next_section], "full": text[match.end():end]}
    documents[label] = sections

results = []
for key, description in descriptions.items():
    parts = key.split("/")
    resource = None
    expected_name = None
    cluster_reference = None
    if parts[0] == "d":
        device = device_by_id[int(parts[1], 16)]
        reference = "device§" + device["section"]
        expected_name = device["name"]
    else:
        cluster = by_id[int(parts[1], 16)]
        visited = set()
        reference = None
        while cluster and cluster["name"] not in visited:
            visited.add(cluster["name"])
            cr = model["resources"].get("cluster:" + cluster["name"], {})
            cluster_reference = cr.get("xref")
            if parts[0] == "c":
                candidate = cr
                expected_name = cluster["name"]
            else:
                expected_name = attributes[key]["name"]
                candidate = next((r for r in cr.get("children", []) if r["tag"] == "attribute" and r["name"] == expected_name), {})
            if candidate.get("details") or candidate.get("description"):
                resource = candidate
                reference = candidate.get("xref")
                break
            cluster = clusters.get(cluster.get("type"))
    snippet = re.sub(r"^Based on [^:]+: ", "", description).rstrip("…")
    source = None
    if reference and "§" in reference:
        doc, number = reference.split("§")
        source = documents.get(doc, {}).get(number)
    original_reference = reference
    # Locate shifted subsection numbers by name, but only within the resource's
    # owning cluster. Record the original xref rather than hiding model drift.
    if parts[0] == "a" and cluster_reference and (not source or words(expected_name) not in words(source["title"])):
        doc, cluster_section = cluster_reference.split("§")
        candidates = [(number, section) for number, section in documents.get(doc, {}).items() if number.startswith(cluster_section + ".") and words(expected_name) in words(section["title"]) and ("Attribute" in section["title"] or words(section["title"]) == words(expected_name))]
        exact = [(number, section) for number, section in candidates if words(section["title"]) == words(expected_name + " Attribute")]
        candidates = exact or candidates
        if len(candidates) == 1:
            number, source = candidates[0]
            reference = f"{doc}§{number}"
    # The local OTA Requestor descriptions have unnumbered headings, unlike the
    # installed model's numbered xrefs. Preserve the actual parent section.
    if key.startswith("a/0x002A/"):
        parent = documents["core"]["11.20.7.5"]
        headings = list(re.finditer(r"^([A-Za-z]+) Attribute\s*$", parent["text"], re.M))
        for i, heading in enumerate(headings):
            if words(heading[1]) == words(expected_name):
                end = headings[i+1].start() if i+1 < len(headings) else len(parent["text"])
                body = parent["text"][heading.end():end]
                source = {**parent, "title": heading[1] + " Attribute (unnumbered)", "text": body, "full": body}
                reference = "core§11.20.7.5"
    status = "missing_description" if not description else "missing_local_section" if not source else "review_wording"
    title_matches = False
    if source:
        title_matches = words(expected_name or "") in words(source["title"])
        if key in ["c/0x0405", "c/0x0052"]:
            # Verified against local Cluster ID tables §§2.6.3 and 8.7.3.
            title_matches = True
        if not title_matches:
            status = "review_reference"
        elif description:
            if words(snippet) in words(source["full"]):
                status = "exact_section_wording"
            elif normalize_prose(snippet) in normalize_prose(source["full"]):
                status = "normalized_section_wording"
    results.append({"key": key, "reference": reference, "model_reference": original_reference, "source_title": source["title"] if source else None, "pdf_page": source["page"] if source else None, "expected_name": expected_name, "status": status, "description": description, "local_excerpt": re.sub(r"\s+", " ", source["text"]).strip()[:900] if source else None})
(OUT / "description-section-evidence.json").write_text(json.dumps(results, indent=2) + "\n")
print("Section-specific description checks:", dict(Counter(r["status"] for r in results)))
