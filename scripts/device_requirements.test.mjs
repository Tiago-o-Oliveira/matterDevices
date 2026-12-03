import { test } from "node:test";
import assert from "node:assert/strict";
import { MatterDefinition } from "@matter/model";
import { attributeRequirements, applyAttributeRequirements } from "./device_requirements.mjs";

const models = new Map(MatterDefinition.children.filter(model => model.tag === "deviceType").map(model => [model.name, model]));

test("Extended Color Light makes RemainingTime mandatory without changing shared cluster data", () => {
  const device = models.get("ExtendedColorLight");
  const cluster = MatterDefinition.children.find(model => model.tag === "cluster" && model.id === 0x300);
  const baseline = cluster.children.find(attribute => attribute.name === "RemainingTime");
  const original = baseline.conformance;
  const rules = attributeRequirements(device, cluster.id, "Server", models);
  const [effective] = applyAttributeRequirements([baseline], rules);
  assert.equal(effective.conformance, "M");
  assert.equal(effective.requirementSource, "device");
  assert.equal(baseline.conformance, original);
  assert.equal(attributeRequirements(device, cluster.id, "Client", models).size, 0);
});

test("inherited rules merge by element, derived rules win, and roles remain separate", () => {
  const base = { name: "Base", children: [{ id: 6, element: "serverCluster", children: [
    { element: "attribute", name: "A", conformance: "M" },
    { element: "attribute", name: "B", conformance: "M" },
  ] }] };
  const child = { name: "Child", type: "Base", children: [
    { id: 6, element: "serverCluster", children: [
      { element: "attribute", name: "A", conformance: "O" },
      { element: "attribute", name: "B", constraint: "1 to 254" },
      { element: "attribute", name: "C", conformance: "X" },
      { element: "attribute", name: "D", conformance: "FEATURE" },
    ] },
    { id: 6, element: "clientCluster", children: [{ element: "attribute", name: "A", conformance: "X" }] },
  ] };
  const index = new Map([[base.name, base], [child.name, child]]);
  const rules = attributeRequirements(child, 6, "Server", index);
  const baseline = ["A", "B", "C", "D", "E"].map(name => ({ name, conformance: "O" }));
  const effective = applyAttributeRequirements(baseline, rules);
  assert.deepEqual(effective.map(attribute => attribute.conformance), ["O", "M", "X", "FEATURE", "O"]);
  assert.equal(effective[4].requirementSource, "cluster");
  assert.equal(rules.get("B").constraint, "1 to 254");
  assert.equal(attributeRequirements(child, 6, "Client", index).get("A").conformance, "X");
  assert.ok(baseline.every(attribute => attribute.conformance === "O"));
});
