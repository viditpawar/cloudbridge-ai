import { Activity, ArrowRight, Box, Check, CircleAlert, Clock3, FlaskConical, Inbox, Layers3, Plus, Server, ShieldCheck } from 'lucide-react';
import type { ReactNode } from 'react';
import { capitalize, environments } from './types';
import type { Environment, EventItem, RecordItem, Workspace } from './types';

export function Status({ value }: { value: string }) {
  const tone = ['Passed', 'Ready for simulation', 'Healthy', 'Deployed', 'Rolled back', 'ready'].includes(value) ? 'green'
    : ['Blocked', 'Failed', 'Unhealthy', 'Deployment failed', 'blocked'].includes(value) ? 'red'
      : ['Awaiting approval', 'Unknown', 'Warning', 'Needs revalidation', 'review'].includes(value) ? 'gold' : 'neutral';
  return <span className={'badge ' + tone}><span />{capitalize(value)}</span>;
}

export function Heading({ title, description, children }: { title: string; description: string; children?: ReactNode }) {
  return <div className="page-heading"><div><h1>{title}</h1><p>{description}</p></div><div className="heading-actions">{children}</div></div>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty"><Inbox size={25} /><p>{children}</p></div>;
}

export function EventList({ events, open }: { events: EventItem[]; open: (id: string) => void }) {
  if (!events.length) return <Empty>No activity recorded.</Empty>;
  return <ul className="events">{events.map((event, index) => (
    <li key={event.time + index}>
      <span className={'event-icon ' + (event.simulated ? 'purple' : 'teal')}>{event.simulated ? <FlaskConical size={15} /> : <Activity size={15} />}</span>
      <button className="plain event-content" onClick={() => open(event.request_id)}><strong>{event.action}</strong><small>{event.detail}</small></button>
      <time dateTime={event.time}>{new Date(event.time).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}</time>
    </li>
  ))}</ul>;
}

export function RequestTable({ records, open }: { records: RecordItem[]; open: (id: string) => void }) {
  if (!records.length) return <Empty>No deployment requests match this filter.</Empty>;
  return <div className="table-scroll"><table><thead><tr><th>Application</th><th>Environment</th><th>Status</th><th><span className="sr-only">Open request</span></th></tr></thead>
    <tbody>{records.map(record => <tr key={record.id}><td><div className="app-cell"><span className="app-icon"><Box size={17} /></span><div><strong>{record.request.display_name}</strong><small>{record.request.team}</small></div></div></td>
      <td><span className={'env-tag ' + record.request.environment}>{capitalize(record.request.environment)}</span></td><td><Status value={record.state} /></td>
      <td><button className="icon-button" aria-label={'Open ' + record.request.display_name + ' · ' + record.state} onClick={() => open(record.id)}><ArrowRight size={17} /></button></td></tr>)}</tbody></table></div>;
}

export function Overview({ data, open, scenario, browse, create, environment }: {
  data: Workspace; open: (id: string) => void; scenario: () => void; browse: (page: 'Deployment Requests' | 'Activity') => void;
  create: () => void; environment: (name: Environment) => void;
}) {
  const findings = data.requests.flatMap(record => record.report?.findings ?? []);
  const governanceFindings = findings.filter(item => item.category === 'Governance' && ['Failed', 'Unknown'].includes(item.status)).length;
  const metrics = [
    { label: 'Environments', value: environments.length, detail: 'Configured Azure environments', icon: Layers3, tone: 'blue' },
    { label: 'Deployment requests', value: data.requests.length, detail: 'Across all environments', icon: Box, tone: 'purple' },
    { label: 'Ready configurations', value: data.requests.filter(record => record.report?.outcome === 'ready').length, detail: 'Passed readiness validation', icon: ShieldCheck, tone: 'teal' },
    { label: 'Blocking checks', value: data.requests.reduce((total, record) => total + (record.report?.blocking ?? 0), 0),
      detail: governanceFindings + (governanceFindings === 1 ? ' governance finding' : ' governance findings'), icon: CircleAlert, tone: 'amber' },
  ];
  return <>
    <Heading title="Deployment overview" description="Validate Azure infrastructure and resolve deployment blockers before rollout.">
      <button className="secondary" onClick={scenario}><FlaskConical size={16} /> Demo scenarios</button>
      <button className="primary" onClick={create}><Plus size={17} /> New request</button>
    </Heading>
    <section className="hero" aria-labelledby="hero-title">
      <div className="hero-copy"><div className="hero-label"><FlaskConical size={14} /> DEMO SCENARIO</div>
        <h2 id="hero-title">Troubleshoot a blocked image pull</h2>
        <p>Inspect a private registry authorization failure, review a scoped Bicep change, and revalidate the simulated deployment.</p>
        <button className="hero-button" onClick={scenario}>Explore scenarios <ArrowRight size={17} /></button>
      </div>
      <div className="hero-flow" aria-hidden="true">
        <div className="flow-node"><Box size={22} /><span>Container App</span></div><div className="flow-line" />
        <div className="flow-node identity-node"><ShieldCheck size={22} /><span>Managed identity</span></div><div className="flow-line blocked-line"><CircleAlert size={15} /></div>
        <div className="flow-node registry-node"><Server size={22} /><span>Private ACR</span></div>
      </div>
    </section>
    <div className="metrics">{metrics.map(({ label, value, detail, icon: Icon, tone }) => <div className="metric panel" key={label}>
      <div className="metric-head"><span>{label}</span><span className={'metric-icon ' + tone}><Icon size={17} /></span></div><strong>{value}</strong><small>{detail}</small>
    </div>)}</div>
    <div className="overview-grid">
      <section className="panel requests-panel"><div className="panel-title"><div><h2>Recent deployment requests</h2><p>Readiness and rollout status by workload.</p></div>
        <button className="link-button" onClick={() => browse('Deployment Requests')}>View all <ArrowRight size={15} /></button></div>
        <RequestTable records={data.requests.slice(0, 4)} open={open} />
      </section>
      <section className="panel"><div className="panel-title"><div><h2>Recent activity</h2><p>Validation and simulation events.</p></div><Clock3 size={17} className="muted" /></div>
        <EventList events={data.activity.slice(0, 4)} open={open} />
        <div className="panel-footer"><button className="link-button" onClick={() => browse('Activity')}>View activity log <ArrowRight size={15} /></button></div>
      </section>
    </div>
    <section className="environment-section"><div className="section-title"><h2>Environments</h2><span>Azure Container Apps</span></div>
      <div className="environment-grid">{environments.map(name => {
        const records = data.requests.filter(record => record.request.environment === name);
        const ready = records.filter(record => record.report?.outcome === 'ready').length;
        return <button className="panel environment-card" key={name} onClick={() => environment(name)}>
          <div><span className={'env-tag ' + name}>{capitalize(name)}</span><ArrowRight size={17} /></div>
          <strong>{records.length} {records.length === 1 ? 'request' : 'requests'}</strong>
          <small><Check size={14} /> {ready} ready · {data.policies[name].requires_review ? 'Approval required' : 'Standard review'}</small>
        </button>;
      })}</div>
    </section>
  </>;
}
