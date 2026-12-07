export type Environment = 'development' | 'staging' | 'production';
export type FindingStatus = 'Passed' | 'Failed' | 'Warning' | 'Unknown' | 'Not applicable';
export type Page = 'Overview' | 'Deployment Requests' | 'Readiness Checks' | 'Infrastructure' | 'Deployments' | 'Governance' | 'Activity';

export interface DeploymentRequest {
  app_name: string; display_name: string; team: string; environment: Environment;
  region: string; registry: string; repository: string; reference: string; identity: string;
  cpu: number; memory_gib: number; min_replicas: number; max_replicas: number;
  ingress: 'internal' | 'external' | 'disabled';
  classification: 'public' | 'internal' | 'restricted';
  owner: string; cost_center: string; monitoring_required: boolean; ai_dependency: string;
}

export interface Finding {
  id: string; name: string; category: string; status: FindingStatus; severity: string;
  evidence: Record<string, string>; explanation: string; remediation: string;
  privileged_approval: boolean; source: string; evidence_source: string;
  diagnostic_code: string | null;
}

export interface Report {
  outcome: 'ready' | 'blocked' | 'review';
  passed: number; blocking: number; warnings: number; findings: Finding[];
}

export interface Proposal {
  role: string; principal: string; identity: string; registry: string; scope: string;
  repository: string | null; privileged_approval: boolean; expected_outcome: string; bicep: string;
}

interface TopologyNode {
  id: 'github' | 'oidc' | 'aca' | 'identity' | 'acr';
  label: string;
  detail: string;
  status: FindingStatus;
  rule_ids: string[];
}

interface TopologyLink {
  id: string;
  from: TopologyNode['id'];
  to: TopologyNode['id'];
  label: string;
  status: FindingStatus;
  rule_ids: string[];
}

export interface RecordItem {
  id: string; scenario: string | null; request: DeploymentRequest; report: Report | null;
  state: string; timeline: string[]; proposal: Proposal | null;
  evidence: { description: string; registry_mode: string | null; registry_login: string | null; workspace: string | null; registry_id: string | null; identity: { resource_id: string; principal_id: string } | null };
  topology: { nodes: TopologyNode[]; links: TopologyLink[] };
  comparison: { id: string; label: string; desired: string; observed: string; status: 'Matches' | 'Drift' | 'Unknown' }[];
  guided: boolean;
  revisions: { name: string; health: string; traffic: number }[];
}

export interface Scenario { id: string; name: string; explanation: string; environment: Environment }
export interface EventItem { action: string; detail: string; request_id: string; time: string; simulated: boolean }
export interface Policy { min_replicas: number; max_replicas: number; max_cpu: number; requires_review: boolean; immutable_image: boolean }
export interface Workspace {
  requests: RecordItem[]; activity: EventItem[]; scenarios: Scenario[];
  defaults: DeploymentRequest; policies: Record<Environment, Policy>; responsibilities: Record<string, string>;
}

export const environments: Environment[] = ['development', 'staging', 'production'];
export const capitalize = (value: string) => value.charAt(0).toUpperCase() + value.slice(1);
