export type ClusterStatus = "required" | "optional" | "conditional";

export interface ClusterRequirement {
  id: string;
  name: string;
  role: "Client" | "Server";
  status: ClusterStatus;
  condition?: string;
  mandatoryAttributes: ClusterAttribute[];
  optionalAttributes: ClusterAttribute[];
  conditionalAttributes: ClusterAttribute[];
}

export interface ClusterAttribute {
  id: string;
  name: string;
  type: string;
  condition?: string;
  requirementSource: "device" | "cluster";
}

export interface DeviceType {
  id: string;
  name: string;
  category: string;
  section: string;
  pdfPage: number;
  clusters: ClusterRequirement[];
}
