// Export model evidence without changing the application dataset.
import fs from "node:fs";
import { MatterDefinition, ResourceBundle } from "@matter/model";
const resources = {};
const add = ResourceBundle.default.add;
ResourceBundle.default.add = function (resource) {
  resources[`${resource.tag}:${resource.name}`] = resource;
  return add.call(this, resource);
};
await import("@matter/model/resources");
ResourceBundle.default.add = add;
fs.writeFileSync(process.argv[2], JSON.stringify({ definitions: MatterDefinition.children, resources }, null, 2));
