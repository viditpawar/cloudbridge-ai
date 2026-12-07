import { ArrowLeft, ArrowRight, Braces, Check, ChevronDown, CircleAlert, Download, FlaskConical, Play, RotateCcw, ShieldCheck, Upload } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { api } from './api';
import { GuidedDemo } from './guided';
import { Topology } from './topology';
import { capitalize, environments } from './types';
import type { DeploymentRequest, Finding, RecordItem, Scenario, Workspace } from './types';
import { Empty, Heading, Status } from './ui';

export function ScenarioDialog({ scenarios, close, select, busy }: {
  scenarios: Scenario[]; close: () => void; select: (id: string) => void; busy: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => { dialog.current?.showModal(); }, []);
  return <dialog ref={dialog} onCancel={close} aria-labelledby="scenarios-title">
    <div className="dialog-head"><div><span className="badge neutral"><FlaskConical size={13} /> Local fixtures</span>
      <h2 id="scenarios-title">Demo scenarios</h2><p>Load a fresh local request with deterministic Azure resource evidence.</p></div>
      <button className="secondary" onClick={close}>Close</button></div>
    <div className="scenarios">{scenarios.map(scenario => <button className="scenario" key={scenario.id} disabled={busy} onClick={() => select(scenario.id)}>
      <div><strong>{scenario.name}</strong><small>{scenario.explanation}</small></div><ArrowRight size={17} />
    </button>)}</div>
  </dialog>;
}

export function RecordPicker({ records, record, select }: { records: RecordItem[]; record?: RecordItem; select: (id: string) => void }) {
  return <label className="record-picker"><span>Deployment request</span><select value={record?.id ?? ''} onChange={event => select(event.target.value)}>
    <option value="" disabled>Select a request</option>{records.map((item, index) => <option key={item.id} value={item.id}>
      {item.request.display_name} · {capitalize(item.request.environment)} · {item.state} ({index + 1})
    </option>)}
  </select></label>;
}

export function RequestForm({ initial, defaults, editing, back, save, busy }: {
  initial: DeploymentRequest; defaults: DeploymentRequest; editing: boolean; back: () => void; save: (value: DeploymentRequest) => void; busy: boolean;
}) {
  const [draft, setDraft] = useState(initial);
  const [invalid, setInvalid] = useState('');
  function update<K extends keyof DeploymentRequest>(key: K, value: DeploymentRequest[K]) {
    setDraft(current => {
      if (key !== 'environment' || editing) return { ...current, [key]: value };
      const name = value as DeploymentRequest['environment'];
      const suffix = name.slice(0, 3);
      return { ...current, environment: name, registry: defaults.registry.replace(/dev\.azurecr\.io$/, suffix + '.azurecr.io'),
        identity: defaults.identity.replace(/-dev$/, '-' + suffix), min_replicas: name === 'production' ? 2 : 1 };
    });
    setInvalid('');
  }
  const field = (key: keyof DeploymentRequest, label: string, pattern?: string, required = true) =>
    <label>{label}<input value={String(draft[key])} required={required} maxLength={key === 'repository' ? 160 : key === 'reference' ? 128 : 120}
      pattern={pattern} onChange={event => update(key, event.target.value)} /></label>;
  const numeric = (key: 'cpu' | 'memory_gib' | 'min_replicas' | 'max_replicas', label: string, min: number, max: number, step: number) =>
    <label>{label}<input required type="number" value={Number.isNaN(draft[key]) ? '' : draft[key]} min={min} max={max} step={step}
      onChange={event => update(key, event.target.valueAsNumber)} /></label>;
  const select = (key: 'environment' | 'region' | 'ingress' | 'classification' | 'ai_dependency', label: string, options: readonly string[]) =>
    <label>{label}<select value={draft[key]} onChange={event => update(key, event.target.value as DeploymentRequest[typeof key])}>
      {options.map(option => <option value={option} key={option}>{capitalize(option)}</option>)}</select></label>;
  return <>
    <button className="link-button back" onClick={back}><ArrowLeft size={16} /> Deployment requests</button>
    <Heading title={editing ? 'Edit deployment request' : 'New deployment request'} description="Describe the workload and its Azure deployment requirements." />
    <form className="request-form" onSubmit={event => {
      event.preventDefault();
      if (draft.min_replicas > draft.max_replicas) { setInvalid('Maximum replicas must be at least the minimum.'); return; }
      save(draft);
    }}>
      <fieldset className="panel form-panel"><legend>Workload and ownership</legend><div className="fields">
        {field('display_name', 'Display name')}{field('app_name', 'Azure application name', '[a-z][a-z0-9]*(?:-[a-z0-9]+)*')}
        {field('team', 'Engineering team')}{field('owner', 'Business owner')}{field('cost_center', 'Cost center', undefined, false)}
        {select('classification', 'Data classification', ['public', 'internal', 'restricted'])}
      </div></fieldset>
      <fieldset className="panel form-panel"><legend>Azure target and image</legend><div className="fields">
        {select('environment', 'Environment', environments)}{select('region', 'Azure region', ['eastus2', 'centralus', 'westus3'])}
        {field('registry', 'ACR login server', '[a-z0-9]{5,50}\\.azurecr\\.io')}{field('identity', 'Managed identity', '[a-z][a-z0-9]*(?:-[a-z0-9]+)*')}
        {field('repository', 'Image repository')}{field('reference', 'Image tag or SHA-256 digest')}
      </div></fieldset>
      <fieldset className="panel form-panel"><legend>Runtime requirements</legend><div className="fields">
        {numeric('cpu', 'CPU (vCPU)', 0.25, 4, 0.25)}{numeric('memory_gib', 'Memory (GiB)', 0.5, 8, 0.5)}
        {numeric('min_replicas', 'Minimum replicas', 0, 10, 1)}{numeric('max_replicas', 'Maximum replicas', 1, 30, 1)}
        {select('ingress', 'Ingress', ['internal', 'external', 'disabled'])}{select('ai_dependency', 'AI service dependency', ['none', 'Azure AI Foundry'])}
        <label className="checkbox"><input type="checkbox" checked={draft.monitoring_required} onChange={event => update('monitoring_required', event.target.checked)} /> Require monitoring</label>
      </div></fieldset>
      {invalid && <p className="notice error" role="alert">{invalid}</p>}
      <div className="form-actions"><button className="secondary" type="button" onClick={back}>Cancel</button><button className="primary" disabled={busy}>Save request</button></div>
    </form>
  </>;
}

function FindingRow({ finding, review }: { finding: Finding; review?: () => void }) {
  return <details className="finding" open={finding.status === 'Failed' || finding.status === 'Unknown' ? true : undefined}>
    <summary><span className="rule-id">{finding.id}</span><strong>{finding.name}</strong><Status value={finding.status} /><ChevronDown size={16} /></summary>
    <div className="finding-body"><p>{finding.explanation}</p>
      <dl className="evidence-grid">{Object.entries(finding.evidence).map(([key, value]) => <div key={key}><dt>{capitalize(key.replaceAll('_', ' '))}</dt><dd>{value}</dd></div>)}</dl>
      <p><strong>Remediation</strong> {finding.remediation}</p>
      <p className="muted">{capitalize(finding.source)} · {finding.evidence_source} · {finding.privileged_approval ? 'Cloud Engineering approval required' : 'Workload team can prepare the change'}</p>
      {review && <button className="secondary" onClick={review}><Braces size={16} /> Review proposed Bicep change</button>}
    </div>
  </details>;
}

export function Readiness({ record, action, busy, next, resetDemo }: {
  record: RecordItem; action: (name: string) => void; busy: boolean; next: () => void; resetDemo: () => void;
}) {
  const [showProposal, setShowProposal] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);
  const topology = useRef<HTMLDivElement>(null);
  const report = record.report;
  const heading = report?.outcome === 'ready' ? 'Configuration ready'
    : report?.outcome === 'blocked' ? 'Deployment blocked'
      : report?.outcome === 'review' ? 'Cloud Engineering review required'
        : record.state === 'Needs revalidation' ? 'Simulated change applied' : 'Ready to validate';
  const proposal = record.proposal;
  const reviewProposal = proposal ? () => setShowProposal(true) : undefined;
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => { if (showProposal) dialog.current?.showModal(); }, [showProposal]);
  return <>
    {record.guided && <GuidedDemo record={record} selected={selected === 'pull'} reset={resetDemo} busy={busy}
      inspect={() => {
        setSelected('pull');
        topology.current?.scrollIntoView({ block: 'nearest' });
      }} review={reviewProposal} />}
    <section className={'panel validation-banner ' + (report?.outcome || 'pending')}>
      <div className="validation-icon">{report?.outcome === 'ready' ? <ShieldCheck size={24} /> : <CircleAlert size={24} />}</div>
      <div><h2>{heading}</h2>
        <p>{record.request.display_name} · {capitalize(record.request.environment)} · Simulated Azure evidence</p>
        {report && <p>{report.passed} passed · {report.blocking} blocking · {report.warnings} warnings</p>}
      </div>
      <div className="heading-actions"><button className="primary" disabled={busy} onClick={() => action('validate')}><Play size={16} />{report ? 'Run again' : 'Run readiness checks'}</button>
        {report && report.outcome !== 'blocked' && <button className="secondary" onClick={next}>View deployment <ArrowRight size={16} /></button>}</div>
    </section>
    <div className="readiness-topology" ref={topology}>
      <Topology record={record} selected={selected} select={setSelected} review={reviewProposal} />
    </div>
    {report ? <section className="panel finding-panel"><div className="panel-title"><div><h2>Validation results</h2>
      <p>Configuration readiness uses local resource evidence. Runtime health is checked separately.</p></div></div>
      {report.findings.map(finding => <FindingRow key={finding.id + finding.status} finding={finding}
        review={finding.id === 'ACR-002' ? reviewProposal : undefined} />)}
    </section> : <section className="panel"><Empty>{record.state === 'Needs revalidation' ? 'Run readiness checks again to verify the simulated change.' : 'Run readiness checks to evaluate this deployment request.'}</Empty></section>}
    {showProposal && proposal && <dialog ref={dialog} onCancel={() => setShowProposal(false)} aria-labelledby="proposal-title">
      <div className="dialog-head"><div><span className="badge gold"><span /> Privileged change</span><h2 id="proposal-title">Registry pull remediation</h2>
        <p>{proposal.role} · {proposal.repository ?? 'Registry-wide pull'}</p></div><button className="secondary" onClick={() => setShowProposal(false)}>Close</button></div>
      <div className="dialog-content"><dl className="evidence-grid">
        <div><dt>Managed identity</dt><dd>{proposal.identity}</dd></div><div><dt>Principal ID</dt><dd>{proposal.principal}</dd></div>
        <div><dt>Registry</dt><dd>{proposal.registry}</dd></div><div><dt>Authorization scope</dt><dd>{proposal.scope}</dd></div>
        <div><dt>Review owner</dt><dd>Central Cloud Engineering</dd></div><div><dt>Expected result</dt><dd>{proposal.expected_outcome}</dd></div>
      </dl><h3>Proposed Bicep change</h3><pre>{proposal.bicep}</pre><p className="notice"><FlaskConical size={17} /> Applying this change updates the local Azure snapshot for this request.</p>
      <div className="form-actions"><button className="primary" disabled={busy} onClick={() => { setShowProposal(false); action('remediate'); }}>Apply simulated change</button></div></div>
    </dialog>}
  </>;
}

function downloadJson(body: string, filename: string) {
  const url = URL.createObjectURL(new Blob([body], { type: 'application/json' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function Infrastructure({ record, refresh }: { record: RecordItem; refresh: () => Promise<void> }) {
  const [parameters, setParameters] = useState('');
  const [message, setMessage] = useState('');
  const [snapshotStatus, setSnapshotStatus] = useState<{ message: string; error: boolean }>();
  const [snapshotBusy, setSnapshotBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const locked = ['Deployment failed', 'Deployed', 'Rolled back'].includes(record.state);
  async function generate() {
    try {
      setParameters(JSON.stringify(await api('/requests/' + record.id + '/parameters'), null, 2));
      setMessage('');
    } catch (error) {
      setMessage((error as Error).message);
    }
  }
  async function snapshot(file?: File) {
    setSnapshotStatus(undefined);
    setSnapshotBusy(true);
    const path = '/requests/' + record.id + '/snapshot';
    try {
      if (file) {
        if (file.size > 128 * 1024) throw new Error('Snapshot files must be at most 128 KiB.');
        await api(path, { method: 'PUT', body: await file.text() });
        await refresh();
        setSnapshotStatus({ message: 'Synthetic snapshot imported. Run readiness checks to evaluate the new evidence.', error: false });
      } else {
        downloadJson(JSON.stringify(await api(path), null, 2), record.request.app_name + '.snapshot.json');
      }
    } catch (error) {
      setSnapshotStatus({ message: (error as Error).message, error: true });
    } finally {
      setSnapshotBusy(false);
    }
  }
  return <div className="stack">
    <section className="panel"><div className="panel-title"><div><h2>Azure resource evidence</h2><p>{record.evidence.description} · Simulation</p></div><FlaskConical size={18} /></div>
      <dl className="evidence-grid panel-content"><div><dt>Container Registry</dt><dd>{record.evidence.registry_login ?? 'Unknown'}</dd></div>
        <div><dt>Permission mode</dt><dd>{record.evidence.registry_mode ?? 'Unknown'}</dd></div>
        <div><dt>User-assigned identity</dt><dd>{record.evidence.identity?.resource_id ?? 'Unavailable'}</dd></div>
        <div><dt>Log Analytics</dt><dd>{record.evidence.workspace ?? 'Unavailable'}</dd></div></dl></section>
    <section className="panel drift-panel"><div className="panel-title"><div><h2>Desired vs. observed configuration</h2>
      <p>Request settings compared with the independent Azure snapshot.</p></div>
      <div className="heading-actions"><button className="secondary" disabled={snapshotBusy} onClick={() => void snapshot()}><Download size={16} /> Export snapshot</button>
        <button className="secondary" disabled={snapshotBusy || locked} onClick={() => input.current?.click()}><Upload size={16} /> Import snapshot</button>
        <input type="file" ref={input} aria-label="Synthetic snapshot JSON" accept=".json,application/json" hidden onChange={event => {
          const file = event.currentTarget.files?.[0];
          event.currentTarget.value = '';
          if (file) void snapshot(file);
        }} />
      </div></div>
      {snapshotStatus && <div className="snapshot-feedback"><p className={'notice' + (snapshotStatus.error ? ' error' : '')}
        role={snapshotStatus.error ? 'alert' : 'status'}>{snapshotStatus.message}</p></div>}
      <div className="table-scroll"><table><thead><tr><th>Setting</th><th>Desired</th><th>Observed</th><th>Status</th></tr></thead>
        <tbody>{record.comparison.map(row => <tr key={row.id}><th scope="row">{row.label}</th><td>{row.desired}</td>
          <td>{row.observed}</td><td><Status value={row.status} /></td></tr>)}</tbody></table></div>
    </section>
    <section className="panel"><div className="panel-title"><div><h2>Application deployment parameters</h2><p>Generate ARM parameter JSON for the repository’s Azure Bicep template.</p></div>
      <button className="secondary" onClick={generate}><Braces size={16} /> Generate parameters</button></div>
      {message && <p className="notice error" role="alert">{message}</p>}
      {parameters && <div className="panel-content"><pre>{parameters}</pre><button className="secondary" onClick={() =>
        downloadJson(parameters, record.request.app_name + '.parameters.json')}><Download size={16} /> Download JSON</button></div>}
    </section>
  </div>;
}

export function Deployments({ record, action, busy }: { record: RecordItem; action: (name: string) => void; busy: boolean }) {
  const previous = record.revisions.find(revision => revision.health === 'Healthy');
  const failed = record.revisions.find(revision => revision.health === 'Unhealthy');
  return <div className="stack">
    <section className="panel"><div className="panel-title"><div><h2>{record.request.display_name}</h2><p>{capitalize(record.request.environment)} · Simulated deployment lifecycle</p></div><Status value={record.state} /></div>
      <div className="panel-content">
        {record.state === 'Awaiting approval' && <div className="notice"><ShieldCheck size={18} /><span>Central Cloud Engineering review is required. Use the simulated approval to continue the demo.</span>
          <button className="secondary" disabled={busy} onClick={() => action('approve')}>Record demo approval</button></div>}
        {record.state === 'Ready for simulation' && <button className="primary" disabled={busy} onClick={() => action('deploy')}><Play size={16} /> Simulate deployment</button>}
        {record.state === 'Deployment failed' && previous && <div className="notice error"><CircleAlert size={18} />
          <span>{failed?.name} failed health checks. Restore 100% of traffic to {previous.name} and record the rollback.</span>
          <button className="secondary" disabled={busy} onClick={() => action('rollback')}><RotateCcw size={16} /> Simulate rollback</button></div>}
        <ol className="timeline">{record.timeline.map((stage, index) => <li key={index}><Check size={14} />{stage}</li>)}</ol>
      </div>
    </section>
    <section className="panel"><div className="panel-title"><div><h2>Application revisions</h2><p>Local revision health and traffic allocation.</p></div></div>
      {record.revisions.length ? <div className="table-scroll"><table><thead><tr><th>Revision</th><th>Health</th><th>Traffic</th></tr></thead>
        <tbody>{record.revisions.map(revision => <tr key={revision.name}><td><code>{revision.name}</code></td><td><Status value={revision.health} /></td><td>{revision.traffic}%</td></tr>)}</tbody></table></div>
        : <Empty>Deployment simulation has not created a revision for this request.</Empty>}
    </section>
  </div>;
}

export function Governance({ data }: { data: Workspace }) {
  return <div className="stack">
    <section className="panel"><div className="panel-title"><div><h2>Environment policies</h2><p>Example Azure Container Apps deployment policies.</p></div></div>
      <div className="table-scroll"><table><thead><tr><th>Environment</th><th>Replica bounds</th><th>CPU per replica</th><th>Image reference</th><th>Approval</th></tr></thead>
        <tbody>{environments.map(name => <tr key={name}><td>{capitalize(name)}</td><td>{data.policies[name].min_replicas}–{data.policies[name].max_replicas}</td>
          <td>{data.policies[name].max_cpu} vCPU max</td><td>{data.policies[name].immutable_image ? 'SHA-256 digest' : 'Tag or digest'}</td>
          <td>{data.policies[name].requires_review ? 'Cloud Engineering' : 'Standard review'}</td></tr>)}</tbody></table></div></section>
    <section className="panel"><div className="panel-title"><div><h2>Security and operational controls</h2></div></div>
      <ul className="policy-list"><li>Tag Azure resources with environment, team, business owner, data classification, and cost center.</li>
        <li>Use managed identity and the least-privilege ACR role for the registry permission mode.</li>
        <li>Restrict internal and sensitive data to private exposure. Review private routing and DNS for restricted and production workloads.</li>
        <li>Use managed secret references, separate environments, and route required logs to an approved workspace.</li>
        <li>Record production approvals, revision changes, and rollbacks before transferring operational ownership.</li></ul></section>
    <section className="panel"><div className="panel-title"><div><h2>Example responsibility matrix</h2></div></div><div className="table-scroll">
      <table><thead><tr><th>Role</th><th>Responsibility</th></tr></thead><tbody>{Object.entries(data.responsibilities).map(([owner, task]) => <tr key={owner}><td>{owner}</td><td>{task}</td></tr>)}</tbody></table></div></section>
  </div>;
}
