# Matter Device Atlas

Meeting-oriented browser for Matter 1.5 device types and their direct cluster requirements.

## Run

```sh
npm install
npm run dev
```

Create a production build with `npm run build`.

## Refresh the data

The checked-in dataset is generated from `Matter/Matter-1.5-Device-Library-Specification.pdf`:

```sh
npm run extract
```

The generated dataset includes direct mandatory (`M`), optional (`O`), and conditional cluster
requirements, plus their mandatory, optional, and conditional attributes. Deprecated and
provisional-only entries and composed child-device requirements are intentionally excluded.

Attribute status applies explicit device-type conformance overrides over the cluster baseline,
including inherited device rules and matching the cluster's client/server role. Tooltips identify
whether the status comes from a device rule or the cluster baseline. Feature expressions are
still displayed as conditional; device feature requirements are not yet evaluated automatically.
Run `node --test scripts/device_requirements.test.mjs` to verify override resolution.

Device completion and notes are stored locally in the browser.

The device detail panel's **Open specification** button opens the bundled local Device Library
PDF at the device's physical PDF page. Run `python3 scripts/verify_spec_links.py` to verify targets.

## Specification audit

See `audit/REPORT.md` for findings and unresolved decisions. The current dataset has known
extraction and model-version discrepancies; it is not yet a verified Matter 1.5 checklist.
Run `python3 scripts/audit_spec.py` to regenerate the comparison evidence from the local PDFs.
Automated difference candidates require review, especially wrapped table cells and descriptions.

Hover, keyboard-focus, or tap device names, cluster names, and attribute tags to see
short descriptions. Use the card's + button to open details. Escape dismisses a tooltip.
Descriptions are generated from the documentation resources in `@matter/model` (Matter.js,
Apache-2.0), with inherited cluster/attribute documentation resolved where available.
The deduplicated description file loads on first interaction. Missing source descriptions
are explicitly labeled; attribute IDs, types, and conformance remain visible in tooltips.
