import {
  Activity, ArrowRight, Boxes, CircleHelp, Cloud, FlaskConical, GitPullRequest,
  LayoutDashboard, Menu, Plus, Rocket, ServerCog, Shield, ShieldCheck, X,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { api } from './api';
import { Deployments, Governance, Infrastructure, Readiness, RecordPicker, RequestForm, ScenarioDialog } from './details';
import { GuidedDemo } from './guided';
import { capitalize, environments } from './types';
import type { DeploymentRequest, Environment, Page, Workspace } from './types';
import { Empty, EventList, Heading, Overview, RequestTable, Status } from './ui';

const navigation = [
  { name: 'Overview', icon: LayoutDashboard, hash: 'overview' },
  { name: 'Deployment Requests', icon: GitPullRequest, hash: 'requests' },
  { name: 'Readiness Checks', icon: ShieldCheck, hash: 'readiness' },
  { name: 'Infrastructure', icon: ServerCog, hash: 'infrastructure' },
  { name: 'Deployments', icon: Rocket, hash: 'deployments' },
  { name: 'Governance', icon: Shield, hash: 'governance' },
  { name: 'Activity', icon: Activity, hash: 'activity' },
] as const;

const currentPage = (): Page => navigation.find(item => '#' + item.hash === window.location.hash)?.name ?? 'Overview';

export function App() {
  const [page, setPage] = useState<Page>(currentPage);
  const [data, setData] = useState<Workspace>();
  const [selected, setSelected] = useState('');
  const [scenarioDialog, setScenarioDialog] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [form, setForm] = useState<'create' | 'edit' | null>(null);
  const [filter, setFilter] = useState<Environment | 'all'>('all');
  const [menu, setMenu] = useState(false);
  const [requestDetail, setRequestDetail] = useState(false);
  const [auditId, setAuditId] = useState('');
  const record = data?.requests.find(item => item.id === selected) ?? data?.requests[0];
  const auditRecord = data?.requests.find(item => item.id === auditId);

  useEffect(() => {
    function updatePage() { setPage(currentPage()); }
    window.addEventListener('hashchange', updatePage);
    api<Workspace>('/workspace').then(setData).catch(reason => setError((reason as Error).message));
    return () => window.removeEventListener('hashchange', updatePage);
  }, []);

  function navigate(next: Page) {
    window.location.hash = navigation.find(item => item.name === next)!.hash;
    setPage(next); setForm(null); setRequestDetail(false); setMenu(false); setAuditId('');
    window.scrollTo({ top: 0 });
  }

  function open(id: string, next: Page = 'Readiness Checks') {
    setSelected(id);
    navigate(next);
    if (next === 'Deployment Requests') setRequestDetail(true);
  }

  function create() { navigate('Deployment Requests'); setForm('create'); }
  function requests(name: Environment | 'all') { setFilter(name); navigate('Deployment Requests'); }

  async function mutate(path: string, init: RequestInit, after?: (id: string) => void) {
    setBusy(true); setError('');
    try {
      const id = await api<string>(path, init);
      setData(await api<Workspace>('/workspace'));
      after?.(id);
    } catch (reason) {
      setError((reason as Error).message);
    } finally { setBusy(false); }
  }

  function selectScenario(id: string) {
    void mutate('/scenarios/' + id, { method: 'POST' }, requestId => {
      setScenarioDialog(false); open(requestId, id === 'rollback' ? 'Deployments' : 'Readiness Checks');
    });
  }

  function action(name: string) {
    if (record) void mutate('/requests/' + record.id + '/' + name, { method: 'POST' });
  }

  function startDemo(previous?: string) {
    void mutate(previous ? '/demo/' + previous + '/reset' : '/demo', { method: 'POST' }, id => open(id));
  }

  function audit() {
    if (!record) return;
    navigate('Activity');
    setAuditId(record.id);
  }

  async function refresh() {
    setData(await api<Workspace>('/workspace'));
  }

  function save(value: DeploymentRequest) {
    const editing = form === 'edit' && record;
    void mutate(editing ? '/requests/' + record.id : '/requests', {
      method: editing ? 'PUT' : 'POST', body: JSON.stringify(value),
    }, id => open(id, 'Deployment Requests'));
  }

  const contextual = ['Readiness Checks', 'Infrastructure', 'Deployments'].includes(page);
  return <div className="shell">
    <a className="skip-link" href="#main-content" onClick={event => {
      event.preventDefault();
      document.getElementById('main-content')?.focus();
    }}>Skip to main content</a>
    <aside className={'sidebar' + (menu ? ' sidebar-open' : '')}>
      <button className="brand plain" onClick={() => navigate('Overview')}><span className="brand-mark"><Cloud size={22} /></span>
        <span>CloudBridge <em>AI</em><small>AZURE DEPLOYMENT READINESS</small></span></button>
      <div className="sidebar-body">
        <div className="navigation-label">WORKSPACE</div>
        <nav aria-label="Workspace">{navigation.map(({ name, icon: Icon, hash }) => <a key={name} href={'#' + hash} onClick={event => { event.preventDefault(); navigate(name); }}
          className={page === name ? 'active' : ''} aria-current={page === name ? 'page' : undefined}><Icon size={18} />{name}</a>)}</nav>
      </div>
      <div className="sidebar-bottom">
        <div className="mode-tile"><span className="metric-icon teal"><FlaskConical size={16} /></span><div><strong>Simulation mode</strong><small>Local Azure evidence</small></div></div>
        <button className="plain help-link" onClick={() => setScenarioDialog(true)} disabled={!data}><CircleHelp size={17} /> Demo scenarios <ArrowRight size={14} /></button>
      </div>
    </aside>
    <div className="workspace">
      <header className="topbar"><div className="breadcrumb">
        <button className="icon-button menu-toggle" aria-label={menu ? 'Close navigation' : 'Open navigation'} aria-expanded={menu} onClick={() => setMenu(!menu)}>{menu ? <X size={21} /> : <Menu size={21} />}</button>
        <Boxes size={17} /><span>Workspace</span><span className="slash">/</span><strong>{page}</strong></div>
        <span className="simulation"><span /> Local simulation</span>
      </header>
      <main id="main-content" className="content" tabIndex={-1} aria-busy={busy}>
        {error && <div className="notice error" role="alert">{error}<button className="icon-button" aria-label="Dismiss error" onClick={() => setError('')}><X size={16} /></button></div>}
        {!data && !error && <div className="panel"><Empty>Loading workspace…</Empty></div>}
        {!data && error && <button className="secondary" onClick={() => window.location.reload()}>Retry connection</button>}
        {data && page === 'Overview' && <Overview data={data} open={id => open(id)} scenario={() => setScenarioDialog(true)}
          startDemo={() => startDemo()} busy={busy}
          browse={next => next === 'Deployment Requests' ? requests('all') : navigate(next)} create={create} environment={requests} />}
        {data && page === 'Deployment Requests' && (form
          ? <RequestForm key={form + (form === 'edit' ? record?.id : '')} initial={form === 'edit' && record ? record.request : data.defaults}
            defaults={data.defaults} editing={form === 'edit'} back={() => setForm(null)} save={save} busy={busy} />
          : requestDetail && record
            ? <>
              <button className="link-button back" onClick={() => setRequestDetail(false)}>All deployment requests</button>
              <Heading title={record.request.display_name} description="Inspect the saved deployment request and its configuration.">
                {!['Deployment failed', 'Deployed', 'Rolled back'].includes(record.state) && <button className="secondary" onClick={() => setForm('edit')}>Edit request</button>}
                <button className="primary" onClick={() => navigate('Readiness Checks')}><ShieldCheck size={17} /> Open readiness</button>
              </Heading>
              <section className="panel"><div className="panel-title"><h2>Deployment configuration</h2><Status value={record.state} /></div>
                <dl className="evidence-grid panel-content">{Object.entries(record.request).map(([key, value]) => <div key={key}><dt>{capitalize(key.replaceAll('_', ' '))}</dt><dd>{String(value) || '—'}</dd></div>)}</dl></section>
            </>
            : <><Heading title="Deployment requests" description="Submit, inspect, and update saved workload configurations.">
              <button className="secondary" onClick={() => setScenarioDialog(true)}><FlaskConical size={16} /> Demo scenarios</button>
              <button className="primary" onClick={create}><Plus size={17} /> New request</button></Heading>
              <section className="panel"><div className="panel-title"><h2>All requests</h2><label className="inline-filter">Environment <select value={filter} onChange={event => setFilter(event.target.value as Environment | 'all')}>
                <option value="all">All</option>{environments.map(name => <option key={name} value={name}>{capitalize(name)}</option>)}</select></label></div>
                <RequestTable records={data.requests.filter(item => filter === 'all' || item.request.environment === filter)} open={id => open(id, 'Deployment Requests')} /></section></>)}
        {data && contextual && <>
          <Heading title={page === 'Readiness Checks' ? 'Readiness checks' : page}
            description={page === 'Readiness Checks' ? 'Evaluate the saved request against Azure resource evidence and environment policy.'
              : page === 'Infrastructure' ? 'Inspect local resource evidence and prepare portable Azure parameters.'
                : 'Trace simulated rollouts, production reviews, and revision traffic.'}>
            <button className="secondary" onClick={() => setScenarioDialog(true)}><FlaskConical size={16} /> Demo scenarios</button>
          </Heading>
          <RecordPicker records={data.requests} record={record} select={setSelected} />
          {record && page === 'Readiness Checks' && <Readiness key={record.id} record={record} action={action} busy={busy}
            next={() => navigate('Deployments')} resetDemo={() => startDemo(record.id)} />}
          {record && page === 'Infrastructure' && <Infrastructure key={record.id} record={record} refresh={refresh} />}
          {record && page === 'Deployments' && <>
            {record.guided && <GuidedDemo record={record} reset={() => startDemo(record.id)} audit={audit} busy={busy} />}
            <Deployments record={record} action={action} busy={busy} />
          </>}
        </>}
        {data && page === 'Governance' && <><Heading title="Governance" description="Review the example controls used by the readiness engine." /><Governance data={data} /></>}
        {data && page === 'Activity' && <><Heading title="Activity" description="Follow validation runs, configuration updates, and simulated Azure changes." />
          {auditRecord?.guided && <GuidedDemo record={auditRecord} reset={() => startDemo(auditRecord.id)} busy={busy} />}
          <section className="panel"><div className="panel-title"><h2>{auditRecord ? 'Guided demo audit history' : 'Workspace events'}</h2>
            {auditRecord && <button className="secondary" onClick={() => setAuditId('')}>Show all events</button>}</div>
            <EventList events={auditRecord ? data.activity.filter(event => event.request_id === auditRecord.id) : data.activity} open={id => open(id)} /></section></>}
        {data && scenarioDialog && <ScenarioDialog scenarios={data.scenarios} close={() => setScenarioDialog(false)} select={selectScenario} busy={busy} />}
      </main>
    </div>
  </div>;
}
