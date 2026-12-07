import { ArrowRight, Compass, RotateCcw } from 'lucide-react';
import type { RecordItem } from './types';

const stages = ['Validate', 'Inspect and fix', 'Revalidate', 'Deploy and audit'];

export function GuidedDemo({ record, selected, reset, inspect, review, audit, busy }: {
  record: RecordItem; selected?: boolean; reset: () => void; inspect?: () => void;
  review?: () => void; audit?: () => void; busy: boolean;
}) {
  const phase = record.state === 'Needs revalidation' ? 2
    : record.report?.outcome === 'ready' ? 3 : record.report ? 1 : 0;
  const text = [
    'Run readiness checks for Healthcare Policy Assistant.',
    'Follow the failed managed identity-to-registry connection and review its Bicep change.',
    'Run readiness checks again to confirm whether the simulated grant resolved ACR-002.',
    record.state === 'Deployed'
      ? 'Inspect the simulated revision and the evidence trail for this run.'
      : 'Open the deployment and simulate a release of the corrected configuration.',
  ][phase];

  return <section className="panel guide" aria-label="Guided Demo">
    <div className="guide-head"><div><span className="guide-icon"><Compass size={19} /></span>
      <div><h2>Guided Demo</h2><small>Private image pull · About 3 minutes</small></div></div>
      <button className="secondary" disabled={busy} onClick={reset}><RotateCcw size={14} /> Reset demo</button>
    </div>
    <ol className="guide-steps">{stages.map((stage, index) =>
      <li key={stage} className={index === phase ? 'guide-current' : index < phase ? 'guide-done' : ''}
        aria-current={index === phase ? 'step' : undefined}><span aria-hidden="true">{index + 1}</span>{stage}</li>)}</ol>
    <div className="guide-next"><p>{text}</p>
      {phase === 1 && !selected && inspect && <button className="secondary" onClick={inspect}>Inspect failed connection <ArrowRight size={15} /></button>}
      {phase === 1 && selected && review && <button className="secondary" onClick={review}>Review scoped change <ArrowRight size={15} /></button>}
      {phase === 3 && record.state === 'Deployed' && audit && <button className="secondary" onClick={audit}>View demo audit history <ArrowRight size={15} /></button>}
    </div>
  </section>;
}
