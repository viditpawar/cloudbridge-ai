import { ArrowDown, ArrowRight, Boxes, Braces, Cloud, GitBranch, KeyRound, ShieldCheck } from 'lucide-react';
import { Fragment, useId } from 'react';
import type { FindingStatus, RecordItem } from './types';
import { Status } from './ui';

const icons = { github: GitBranch, oidc: KeyRound, aca: Cloud, identity: ShieldCheck, acr: Boxes };
const tone: Record<FindingStatus, string> = {
  Passed: 'passed', Failed: 'failed', Warning: 'warning', Unknown: 'unknown', 'Not applicable': 'neutral',
};

export function Topology({ record, selected, select, review }: {
  record: RecordItem; selected: string | null; select: (id: string) => void; review?: () => void;
}) {
  const heading = useId();
  const details = useId();
  const { nodes, links } = record.topology;
  const chosen = [...links, ...nodes].find(item => item.id === selected);
  const findings = record.report?.findings.filter(finding => chosen?.rule_ids.includes(finding.id)) ?? [];
  const access = links.find(link => link.id === 'access');

  function relationship(link: (typeof links)[number], alternate = false) {
    return <button className={'topology-link ' + tone[link.status] + (alternate ? ' topology-extra' : '')}
      aria-pressed={link.id === selected}
      aria-controls={link.id === selected ? details : undefined} type="button" onClick={() => select(link.id)}>
      <span className="edge-line" aria-hidden="true"><ArrowRight size={13} className="edge-right" /><ArrowDown size={13} className="edge-down" /></span>
      <span className="edge-label">{link.label}</span>
      <Status value={link.status} />
    </button>;
  }

  return <section className="panel topology-panel" aria-labelledby={heading}>
    <div className="panel-title"><div><h2 id={heading}>Infrastructure topology</h2>
      <p>Inspect a resource or connection to see the simulated evidence behind its status.</p></div>
      <span className="badge neutral"><span /> Simulated evidence</span></div>
    <div className="topology-body">
      <div className="topology-chain" aria-label="Azure release and image pull dependencies">
        {nodes.map(node => {
          const link = links.find(item => item.id !== 'access' && item.from === node.id);
          const Icon = icons[node.id] ?? Cloud;
          return <Fragment key={node.id}>
            <button className={'topology-node ' + tone[node.status]} aria-pressed={node.id === selected}
              aria-controls={node.id === selected ? details : undefined} type="button" onClick={() => select(node.id)}>
              <span className="topology-icon"><Icon size={20} /></span>
              <span className="topology-node-text"><strong>{node.label}</strong><small>{node.detail}</small></span>
              <Status value={node.status} />
            </button>
            {link && relationship(link)}
          </Fragment>;
        })}
      </div>
      {access && relationship(access, true)}
      {chosen && <div className="topology-inspector" id={details} role="region" aria-label={chosen.label + ' evidence'}>
        <div className="topology-inspector-head"><div><h3>{chosen.label}</h3>
          {'from' in chosen && <p>{nodes.find(node => node.id === chosen.from)?.label} → {nodes.find(node => node.id === chosen.to)?.label}</p>}
        </div><Status value={chosen.status} /></div>
        {findings.length ? findings.map(finding => <div key={finding.id} className="topology-finding">
          <p><code>{finding.id}</code> <strong>{finding.name}</strong></p>
          <p>{finding.explanation}</p>
          <dl className="evidence-grid">{Object.entries(finding.evidence).map(([key, value]) =>
            <div key={key}><dt>{key.replaceAll('_', ' ')}</dt><dd>{value}</dd></div>)}</dl>
          {['Failed', 'Unknown', 'Warning'].includes(finding.status) && <>
            <p><strong>Next step</strong> {finding.remediation}</p><small>{finding.evidence_source}</small>
          </>}
        </div>) : <p className="muted">Run readiness checks to evaluate this relationship.</p>}
        {chosen.id === 'pull' && review && <button className="secondary" onClick={review}><Braces size={16} /> Review Bicep</button>}
      </div>}
    </div>
  </section>;
}
