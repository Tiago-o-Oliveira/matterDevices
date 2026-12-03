#!/usr/bin/env python3
"""Extract direct M/O cluster requirements from the Matter 1.5 Device Library."""

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "Matter" / "Matter-1.5-Device-Library-Specification.pdf"
OUTPUT = ROOT / "src" / "data" / "devices.json"

SECTION_RE = re.compile(r"^\f?(\d+\.\d+)\.\s+(.+? Device Type)\s*$", re.MULTILINE)
CHAPTER_RE = re.compile(r"^\f?Chapter (\d+)\.\s+(.+?)\s*$", re.MULTILINE)
ROW_RE = re.compile(r"^(0x[0-9A-Fa-f]{4})\s+", re.MULTILINE)


def clean(value: str) -> str:
    value = value.replace("\u00ad\n", "").replace("\u00ad", "")
    value = re.sub(r"-\n(?=[a-z])", "", value)
    return re.sub(r"\s+", " ", value).strip()


def category_for(text: str, position: int) -> str:
    chapters = list(CHAPTER_RE.finditer(text, 0, position))
    if not chapters:
        return "Foundation"
    category = clean(chapters[-1].group(2))
    return re.sub(r"\s+Device Types?$", "", category)


def primary_subsection(section_number: str, body: str, title: str) -> str | None:
    heading = re.compile(
        rf"^\f?{re.escape(section_number)}\.(?:\d+\.)+\s+{re.escape(title)}[ \t]*$",
        re.MULTILINE,
    )
    match = heading.search(body)
    if not match:
        return None
    next_heading = re.search(
        rf"^\f?{re.escape(section_number)}\.\d+(?:\.\d+)*\.\s+",
        body[match.end():],
        re.MULTILINE,
    )
    end = match.end() + next_heading.start() if next_heading else len(body)
    return body[match.end():end]


def parse_device_id(section_number: str, body: str) -> str | None:
    classification = primary_subsection(section_number, body, "Classification")
    if not classification:
        return None
    match = ROW_RE.search(classification)
    return match.group(1).upper().replace("X", "x") if match else None


def parse_clusters(table: str | None) -> list[dict[str, str]]:
    if not table:
        return []
    header = re.search(
        r"(?:Cluster ID\s+Cluster Name|ID\s+Cluster)\s+Client/Server.*?Conformance",
        table,
    )
    if not header:
        return []
    rows = list(ROW_RE.finditer(table, header.end()))
    clusters = []
    for index, row in enumerate(rows):
        end = rows[index + 1].start() if index + 1 < len(rows) else len(table)
        value = clean(table[row.start():end])
        parsed = re.match(
            r"(0x[0-9A-Fa-f]{4})\s+(.+?)\s+(Client|Server)(?:\s+(?:I|Scene|Diagnostics))?\s+(M|O)\b",
            value,
            re.IGNORECASE,
        )
        if not parsed:
            continue
        cluster_id, name, role, conformance = parsed.groups()
        clusters.append({
            "id": cluster_id.upper().replace("X", "x"),
            "name": name,
            "role": role.title(),
            "status": "required" if conformance.upper() == "M" else "optional",
        })
    return clusters


def main() -> None:
    result = subprocess.run(
        ["pdftotext", "-raw", str(PDF), "-"],
        check=True,
        capture_output=True,
        text=True,
    )
    text = result.stdout
    sections = list(SECTION_RE.finditer(text))
    devices = []
    for index, section in enumerate(sections):
        end = sections[index + 1].start() if index + 1 < len(sections) else len(text)
        body = text[section.end():end]
        number, heading = section.groups()
        device_id = parse_device_id(number, body)
        if not device_id:
            continue
        devices.append({
            "id": device_id,
            "name": clean(re.sub(r" Device Type$", "", heading)),
            "category": category_for(text, section.start()),
            "section": number,
            "pdfPage": text.count("\f", 0, section.end()) + 1,
            "clusters": parse_clusters(primary_subsection(number, body, "Cluster Requirements")),
        })

    OUTPUT.write_text(json.dumps(devices, indent=2) + "\n", encoding="utf-8")
    print(f"Extracted {len(devices)} device types to {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
