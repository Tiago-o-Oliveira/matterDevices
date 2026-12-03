// Device rules refine the cluster baseline. Resolve base device types first so
// the selected device can override individual elements without losing siblings.
export function attributeRequirements(device, clusterId, role, devicesByName, visited = new Set()) {
  if (!device || visited.has(device.name)) return new Map();
  visited.add(device.name);
  const result = attributeRequirements(devicesByName.get(device.type), clusterId, role, devicesByName, visited);
  const element = role === "Server" ? "serverCluster" : "clientCluster";
  for (const cluster of device.children ?? []) {
    if (cluster.element !== element || cluster.id !== clusterId) continue;
    for (const requirement of cluster.children ?? []) {
      if (requirement.element !== "attribute") continue;
      result.set(requirement.name, { ...result.get(requirement.name), ...requirement });
    }
  }
  return result;
}

export function applyAttributeRequirements(attributes, requirements) {
  return attributes.map(attribute => {
    const override = requirements.get(attribute.name);
    if (!override?.conformance) return { ...attribute, requirementSource: "cluster" };
    return { ...attribute, conformance: override.conformance, requirementSource: "device" };
  });
}
