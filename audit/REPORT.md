# Matter 1.5 specification audit — findings and open decisions

Date: 2026-11-08. **Status: NOT signed off.**

The local PDFs, dated November 10, 2025, are the authority. The installed
`@matter/model@0.18.0` is a comparison input, not proof of Matter 1.5 conformance.
Previous claims that all device types or all mandatory attributes were covered
were incorrect. Application data has not been corrected by this audit.

## Reproducible evidence

Run `python3 scripts/audit_spec.py` (requires `pdftotext` and installed npm dependencies).
It does not overwrite the application dataset. It creates:

- `device-evidence.json`: PDF SHA-256 hashes, classification inventory, direct cluster
  tables, direct element tables, relationship-section inventory, cluster differences.
- `model-evidence.json`: installed definitions and documentation resources.
- `attribute-evidence.json`: attribute table comparisons, including candidates requiring review.
- `override-evidence.json`: PDF device attribute rules and current displayed results.
- `description-evidence.json`: normalized wording matches and review candidates.

Numbers below describe the dataset at this audit, not guaranteed full specification coverage:

| Check | Result |
|---|---|
| Device classification inventory | 91 PDF device types; 89 catalog devices |
| Direct cluster rows | 462 device-specific PDF rows plus 4 Base rows |
| Current catalog cluster references | 444, including 4 references not in their device's direct PDF table |
| Direct cluster difference candidates | 22 absent rows, 6 changed conformance expressions, 4 extra rows |
| Direct element rules extracted | 145, including 33 attribute rows |
| Relationship sections inventoried | 56; semantic expansion not yet implemented/audited in full |
| Referenced clusters | 125; attribute tables located for 118 |
| Current unique cluster/attribute pairs | 991 |
| Description entries | 1,205: 89 devices, 125 clusters, 991 attributes |
| Description wording checks | 450 normalized text matches, 727 review candidates, 28 empty |

**Interpretation limits:** layout extraction wraps and sometimes merges table cells.
Attribute name/type candidates are NOT all confirmed errors. For example, model `list`
versus PDF `list[SomeStruct]` is partly information loss; other candidates are extraction
artifacts. The seven clusters without located attribute tables include clusters that
legitimately have no cluster-specific attributes. Model xrefs locate candidate sections;
they do not establish that the mapping is correct. Wording matches do not prove the
correct semantic association, and unmatched wording can be a harmless paraphrase.

## Confirmed findings

### A01 — Two device types are missing; one device has another device's clusters

**Critical.** Device Library §2.7 defines Device Energy Management (`0x050D`).
Its heading omits the suffix `Device Type`. §6.1 defines On/Off Light Switch (`0x0103`)
using lowercase `Device type`. The production section regex misses both.

Consequences:

- Device Energy Management's server Device Energy Management cluster (`0x0098`, M)
  and client Electrical Grid Conditions (`0x00A0`, O) appear under Electrical Sensor.
- Its Device Energy Management Mode (`0x009F`, `ControllableESA, O`) is absent.
- All five direct cluster rows for On/Off Light Switch are absent with its card.

References: Device Library §§2.6.3, 2.7.2–2.7.5, 6.1.2–6.1.4.
Root cause: heading-based extraction and subsection searches extending beyond an
unrecognized device boundary in `scripts/extract_devices.py`.

### A02 — Base Device Type requirements are absent

**High.** Device Library §1.1.7 explicitly applies to each Matter device type:

- Descriptor server (`0x001D`): M.
- Binding server (`0x001E`): `Simple & Client`.
- Fixed Label server (`0x0040`): O.
- User Label server (`0x0041`): O.

§1.1.8 also imposes the Descriptor TagList feature under `Duplicate`.
No Base requirements are expanded into the current cards. Composite cards' statement
that they have no direct requirements does not communicate these inherited requirements.

### A03 — Choice/deprecation expressions are truncated

**High.** The production parser accepts the `O` prefix of longer expressions, then
model enrichment skips already-present ID/role pairs.

| Device / cluster | Local PDF | Current UI |
|---|---|---|
| Root Node / Power Source Configuration | `O, D` | Optional, with no deprecation marker |
| Electrical Sensor / Electrical Power Measurement | `O.a+` | Optional |
| Electrical Sensor / Electrical Energy Measurement | `O.a+` | Optional |
| Cook Surface / Temperature Control | `O.a+` | Optional |
| Cook Surface / Temperature Measurement | `O.a+` | Optional |
| Electrical Energy Tariff / Commodity Tariff | `O.a+` | Optional |

References: Device Library §§2.1.5, 2.6.3, 13.7.4, 14.7.4; Core §7.3.14.
`O.a+` requires at least one eligible member of choice set `a`; it is not an
independent optional choice. Choice sets must retain their table scope.

### A04 — Model-only additions and incompatible revision semantics

**High.** Root Node includes model-derived Groupcast (`0x0065`), absent from its local
§2.1.5 cluster table. Refrigerator includes model-derived Activated Carbon Filter
Monitoring (`0x0072`, `[Rev >= v3]`), absent from its local §13.2.6 direct cluster table.
These are not established local 1.5 requirements and should not silently augment it.

Confirmed attribute examples:

| Cluster / attribute | Local 1.5 PDF | Current generated status |
|---|---|---|
| Basic Information / UniqueID | M | `Rev >= v4, O` |
| Basic Information / SpecificationVersion | M | `Rev >= v3` |
| Basic Information / MaxPathsPerInvoke | M | `Rev >= v3` |
| Basic Information / ProductAppearance | O | `[Rev >= v2]` |
| Level Control / MinLevel | `[!LT]` | `Rev >= v7, O` |
| Level Control / MaxLevel | O | `Rev >= v7, O` |
| Thermostat / ThermostatRunningMode | `[AUTO]` | `TEVT & AUTO, [AUTO]` |

References: Core §11.1.5; Application Cluster §§1.6.6, 4.3.9.
Examples with no matching local attribute-table row include Access Control
AuxiliaryAcl, General Diagnostics DeviceLoadStatus, Smoke CO Alarm Unmounted,
and four Thermostat suggestion attributes. Their installed-model presence is not
evidence that they belong in a 1.5 view.

### A05 — Attribute inheritance loses required fields and types

**Critical.** `effectiveAttributes()` replaces an entire base attribute object when
a derived cluster provides a partial definition, instead of merging inherited fields.

For RVC Run Mode, Application Cluster §7.2.6 says blank cells mean no change.
Mode Base §1.10.6 defines SupportedModes and CurrentMode as M. Both are missing
from the generated RVC Run Mode attribute list. The same pattern affects several
other Mode Base derivations (see the evidence file).

There are 28 displayed attribute references with type `unknown`, across 24 distinct
cluster/attribute pairs. Examples include Bridged Device Basic Information
ProductName/NodeLabel and Laundry Washer Mode SupportedModes/CurrentMode.
Member-level inheritance and attribute type references need resolution.

References: Core §7.10.6 and §9.13.5; Application Cluster §§1.10.6, 7.2.6.

### A06 — Global mandatory attributes are absent

**High.** No generated attribute has an ID in `0xFFF8`–`0xFFFD`.
Core §7.13, Table 93 defines mandatory server attributes:
ClusterRevision, FeatureMap, AttributeList, AcceptedCommandList, GeneratedCommandList.
EventList is deprecated. Even clusters with no cluster-specific attributes still have
global requirements. The current 'No unconditional mandatory or optional attributes'
message is therefore not a complete account of server requirements.

### A07 — Client cluster relationships are misleading

**High.** All 118 client cluster references are enriched with the server attribute
table using the same logic as server references. Core §7.10 distinguishes the server,
which supports attribute data, from the client, which initiates interactions.
Those tables can be useful as remote-server reference information, but must not be
presented as local attributes the client endpoint is required to expose.
Card tags also do not visibly distinguish Client/Server until hover or detail view.

### A08 — Explicit device attribute overrides mostly work; this is not full rule evaluation

Confirmed against local direct element tables:

- Root Node Access Control Extension: ACLExtensionCond.
- Color Temperature Light and Extended Color Light Color Control RemainingTime: M.
- Temperature Sensor and Room Air Conditioner KeypadLockout: O.
- Microwave Oven Operational State CountdownTime: M.
- StartUpMode is absent where the device tables disallow it for Laundry Washer,
  Temperature Controlled Cabinet's Oven Mode, and Laundry Dryer.

References: Device Library §§2.1.6, 4.3.5, 4.4.5, 7.4.5, 13.1.6, 13.3.8,
13.4.5, 13.6.6, 13.11.7.

However required/forbidden features, constraints, commands and events are not applied
to effective status. E.g. Extended Color Light requires XY and ColorTemperature,
but related attributes remain conditional. Level Control's 1–254 device constraints
are absent from the UI. Mandatory features must feed conformance evaluation, while
unknown user-selectable features must stay unresolved rather than assumed true/false.

Device superset relationships are defined in Core §9.2.12. They should not be
confused with unrestricted object inheritance from the npm model.

### A09 — Provisional/deprecated/disallowed policy is inconsistent

The current view deliberately omits eight direct X cluster rows, five P cluster rows,
and one deprecated Bridged Node row from the local device tables. It nonetheless
shows Root Node Power Source Configuration without its D marker (A03).

Local provisional attributes are also displayed without P markers, including:

- Basic Information ConfigurationVersion: local `P, M`.
- Bridged Device Basic Information ConfigurationVersion: local `P, O`.
- General Commissioning IsCommissioningWithoutPower: local `P, O`.
- Joint Fabric Datastore's 14 attributes and Joint Fabric Administrator
  AdministratorFabricIndex: local `P, M`.

References: Core §§11.1.5, 9.13.5, 11.10.6, 11.24.6, 11.25.6; Core §7.3.
Thus the UI statement that provisional/deprecated entries are excluded is not reliable.

### A10 — Composition and cross-endpoint relations remain absent

Examples verified in Device Library:

- Floodlight Camera §16.2.4: at least one On/Off Light+ and exactly one Camera.
- Video Doorbell §16.3.3: exactly one Camera and at least one Doorbell.
- Root Node §2.1.4: Power Source device type under `PowerSourceCond, O`.
- Root Node §2.1.7: Descriptor PartsList full-family composition.
- Camera §16.1.5 asserts Root Node conditions; its §16.1.7 imposes required features.

The audit inventories 56 relationship sections, including component endpoint and
semantic tag requirements. They are not currently represented. Standard Namespaces
has been inventoried as a source, but semantic namespace/tag relationships have NOT
been fully audited because the current dataset does not model them.

### A11 — Descriptions are not yet verified as 1.5 descriptions

All 1,205 description keys were screened. 450 have normalized wording matches in the
local documents; 727 require review and 28 lack source text. Nonmatches include
paraphrases, changed cross-references, possible newer documentation, and truncation.
For example the summary truncator can stop inside `e.g.` rather than a complete sentence.
Matching words somewhere in a document does not verify the device/cluster/attribute
relationship. None of these counts should be advertised as full semantic verification.

### A12 — Display completeness and provenance

- Multi-line chapter names are truncated by category extraction (e.g. the chapter
  ending in 'Actuators').
- Cluster condition expressions appear on cards, but are not included beside the
  cluster name inside the detail panel.
- Types such as `list` lose their element type in tooltips.
- Device/cluster revisions, normative section provenance, inherited-source chains,
  constraints and implementation choices are not recorded in the generated schema.
- Completion checkboxes are meeting progress, not conformance verification.

## Requested navigation feature

Implemented **Open specification** in each device detail panel. It serves the local
Device Library PDF through Vite and opens `#page=<physical PDF page>` in a new tab.
It does not depend on a `file://` path. `python3 scripts/verify_spec_links.py` checked
every current device target against an independent layout extraction. Production
build passes and includes the PDF. Browser PDF-viewer support determines fragment handling.

## Decisions to confirm before remediation

1. **Revision target:** recommend a fixed local Matter 1.5 view using each local
   document's current cluster/device revision. Alternatively, a backward-compatible
   view needs explicit revision selectors; model `Rev >= ...` expressions cannot be
   left unexplained in a supposedly fixed 1.5 checklist.
2. **Special conformance:** recommend retaining P/D/X in the data and displaying them
   in a clearly labeled, collapsible section. Alternatively keep them hidden, with
   a visible excluded-count/scope explanation. This changes the earlier exclusion policy.
3. **Client attributes:** recommend a collapsed 'Remote server attributes — reference'
   section rather than local mandatory/optional implementation requirements.
4. **Common requirements:** recommend collapsed Base requirements and global attributes,
   so completeness does not overwhelm the main device-specific list.

## Remaining audit work / exit criteria

- Correct or resolve the findings above, regenerate from a pinned 1.5 source, and
  rerun comparisons. Do not patch only the generated JSON.
- Manually resolve layout/notation candidates; verify each remaining ID/name/type and
  conformance association, not merely that an entry appears somewhere in a PDF.
- Resolve all inherited attributes, global elements, required features, choice sets,
  device overrides and node/endpoint relations with provenance.
- Review description candidates in their exact normative sections, including inherited
  descriptions and units. Replace inaccurate snippets, keep unavailable ones explicit.
- Inventory commands/events/constraints and semantic tags if the goal is a complete
  implementation checklist; they currently have no representation in the application.
- Add regression checks against PDF-derived fixtures, not only the same npm model.
- Re-audit UI roles, statuses, condition explanations and source links against corrected data.

Until these checks are closed, the audit is an evidence-backed findings report, not
a declaration that all information and relations have been verified.
