#!/usr/bin/env node

import fs from "node:fs";
import { MatterDefinition, ResourceBundle } from "@matter/model";
import { attributeRequirements, applyAttributeRequirements } from "./device_requirements.mjs";

const resources = new Map();
const addResource = ResourceBundle.default.add;
ResourceBundle.default.add = function (resource) {
  resources.set(`${resource.tag}:${resource.name}`, resource);
  return addResource.call(this, resource);
};
await import("@matter/model/resources");
ResourceBundle.default.add = addResource;

function summary(resource) {
  const text = (resource?.details ?? resource?.description ?? "")
    .split(/\n#{1,6}\s/)[0].replace(/\s+/g, " ").trim();
  if (text.length <= 360) return text;
  const prefix = text.slice(0, 360);
  const sentence = prefix.lastIndexOf(". ");
  return sentence > 80 ? prefix.slice(0, sentence + 1) : prefix.slice(0, prefix.lastIndexOf(" ")) + "…";
}

const dataPath = new URL("../src/data/devices.json", import.meta.url);
const devices = JSON.parse(fs.readFileSync(dataPath, "utf8"));
const clusters = MatterDefinition.children.filter((element) => element.tag === "cluster");
const clustersByName = new Map(clusters.map((cluster) => [cluster.name, cluster]));
const clustersById = new Map(
  clusters
    .filter((cluster) => cluster.id !== undefined)
    .map((cluster) => [formatId(cluster.id), cluster]),
);
const deviceTypesById = new Map(
  MatterDefinition.children
    .filter((element) => element.tag === "deviceType" && element.id !== undefined)
    .map((deviceType) => [formatId(deviceType.id), deviceType]),
);
const knownClusterNames = new Map(
  devices.flatMap((device) => device.clusters.map((cluster) => [cluster.id, cluster.name])),
);
const deviceTypesByName = new Map([...deviceTypesById.values()].map(device => [device.name, device]));

function formatId(id) {
  return `0x${id.toString(16).toUpperCase().padStart(4, "0")}`;
}

function effectiveAttributes(cluster, visited = new Set()) {
  if (visited.has(cluster.name)) return new Map();
  visited.add(cluster.name);

  const inherited = cluster.type ? clustersByName.get(cluster.type) : undefined;
  const attributes = inherited
    ? effectiveAttributes(inherited, visited)
    : new Map();

  for (const child of cluster.children ?? []) {
    if (child.tag === "attribute") attributes.set(child.name, child);
  }
  return attributes;
}

function isConditional(conformance) {
  if (!conformance || ["M", "O", "X"].includes(conformance)) return false;
  // Deprecated and provisional requirements need separate UI semantics.
  if (/(^|,\s*)D(,|$)/.test(conformance) || /^P(?:,|$)/.test(conformance)) return false;
  return true;
}

for (const device of devices) {
  const deviceType = deviceTypesById.get(device.id);
  if (!deviceType) continue;
  const existing = new Set(device.clusters.map((cluster) => `${cluster.id}:${cluster.role}`));

  for (const requirement of deviceType.children ?? []) {
    if (!["serverCluster", "clientCluster"].includes(requirement.element)) continue;
    if (!isConditional(requirement.conformance)) continue;

    const id = formatId(requirement.id);
    const role = requirement.element === "serverCluster" ? "Server" : "Client";
    if (existing.has(`${id}:${role}`)) continue;
    device.clusters.push({
      id,
      name: knownClusterNames.get(id) ?? requirement.name.replace(/([a-z0-9])([A-Z])/g, "$1 $2"),
      role,
      status: "conditional",
      condition: requirement.conformance,
    });
    existing.add(`${id}:${role}`);
  }
}

let enrichedClusters = 0;
const missingClusters = new Set();

for (const device of devices) {
  for (const requirement of device.clusters) {
    const cluster = clustersById.get(requirement.id);
    if (!cluster) {
      missingClusters.add(requirement.id);
      requirement.mandatoryAttributes = [];
      requirement.optionalAttributes = [];
      requirement.conditionalAttributes = [];
      continue;
    }

    const overrides = attributeRequirements(deviceTypesById.get(device.id), cluster.id, requirement.role, deviceTypesByName);
    const attributes = applyAttributeRequirements([...effectiveAttributes(cluster).values()], overrides);
    const serializeAttributes = (conformance) => attributes
      .filter((attribute) => attribute.conformance === conformance)
      .map((attribute) => ({
        id: formatId(attribute.id),
        name: attribute.name,
        type: attribute.type ?? "unknown",
        requirementSource: attribute.requirementSource,
      }))
      .sort((left, right) => left.id.localeCompare(right.id));

    requirement.mandatoryAttributes = serializeAttributes("M");
    requirement.optionalAttributes = serializeAttributes("O");
    requirement.conditionalAttributes = attributes
      .filter((attribute) => isConditional(attribute.conformance))
      .map((attribute) => ({
        id: formatId(attribute.id),
        name: attribute.name,
        type: attribute.type ?? "unknown",
        condition: attribute.conformance,
        requirementSource: attribute.requirementSource,
      }))
      .sort((left, right) => left.id.localeCompare(right.id));
    enrichedClusters += 1;
  }
}

if (missingClusters.size) {
  throw new Error(`Missing cluster definitions: ${[...missingClusters].join(", ")}`);
}

fs.writeFileSync(dataPath, `${JSON.stringify(devices, null, 2)}\n`);
const descriptions = {};
for (const device of devices) {
  const model = deviceTypesById.get(device.id);
  descriptions[`d/${device.id}`] = summary(resources.get(`deviceType:${model?.name}`));
  for (const requirement of device.clusters) {
    const cluster = clustersById.get(requirement.id);
    descriptions[`c/${requirement.id}`] = summary(resources.get(`cluster:${cluster.name}`));
    let base = clustersByName.get(cluster.type);
    const bases = new Set();
    while (!descriptions[`c/${requirement.id}`] && base && !bases.has(base.name)) {
      bases.add(base.name);
      const inherited = summary(resources.get(`cluster:${base.name}`));
      if (inherited) descriptions[`c/${requirement.id}`] = `Based on ${base.name}: ${inherited}`;
      base = clustersByName.get(base.type);
    }
    for (const attribute of [...requirement.mandatoryAttributes, ...requirement.optionalAttributes, ...requirement.conditionalAttributes]) {
      let current = cluster;
      let description = "";
      const visited = new Set();
      while (current && !description && !visited.has(current.name)) {
        visited.add(current.name);
        const resource = resources.get(`cluster:${current.name}`);
        description = summary(resource?.children?.find(child => child.tag === "attribute" && child.name === attribute.name));
        current = clustersByName.get(current.type);
      }
      descriptions[`a/${requirement.id}/${attribute.id}`] = description;
    }
  }
}
fs.writeFileSync(new URL("../src/data/descriptions.json", import.meta.url), `${JSON.stringify(descriptions, null, 2)}\n`);
console.log(`Descriptions available for ${Object.values(descriptions).filter(Boolean).length} of ${Object.keys(descriptions).length} entries`);
console.log(`Added conditional clusters and attribute conformance to ${enrichedClusters} cluster requirements`);
