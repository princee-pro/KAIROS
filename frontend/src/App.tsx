import {
  Activity,
  ArrowUpRight,
  BarChart3,
  BookOpenCheck,
  Check,
  ChevronDown,
  CircleGauge,
  Database,
  FileCheck2,
  Fingerprint,
  FlaskConical,
  Gauge,
  Menu,
  Play,
  Radar,
  RefreshCw,
  ShieldCheck,
  ShieldX,
  SlidersHorizontal,
  TimerReset,
  TriangleAlert,
  X,
  Zap,
} from "lucide-react";
import { useMemo, useState } from "react";
import simulationResults from "./data/simulation-results.json";
import walkForwardResults from "./data/walk-forward-results.json";

type View = "overview" | "quality" | "replay" | "risk" | "research" | "gates";

const navigation: Array<{
  id: View;
  label: string;
  icon: typeof CircleGauge;
}> = [
  { id: "overview", label: "Overview", icon: CircleGauge },
  { id: "quality", label: "Data quality", icon: Database },
  { id: "replay", label: "Replay audit", icon: TimerReset },
  { id: "risk", label: "Simulator", icon: ShieldCheck },
  { id: "research", label: "Walk-forward", icon: FlaskConical },
  { id: "gates", label: "Research gates", icon: BookOpenCheck },
];

const quoteSeries = [
  1.0864, 1.0868, 1.0862, 1.0871, 1.0877, 1.0872, 1.0884, 1.0889, 1.0881, 1.0887,
  1.0895, 1.0892, 1.0901, 1.0907, 1.0903, 1.0914, 1.091, 1.0917, 1.0922, 1.0918,
  1.0926, 1.0932, 1.0929, 1.0936,
];

const replayRows = [
  { index: "0001", type: "MARKET_QUOTE", time: "10:00:00.003", source: "golden-synthetic", hash: "3b7fab…fe71e" },
  { index: "0002", type: "MARKET_QUOTE", time: "10:00:01.003", source: "golden-synthetic", hash: "f130eb…56e09" },
  { index: "0003", type: "MARKET_QUOTE", time: "10:00:02.003", source: "golden-synthetic", hash: "0e234c…0e0541" },
];

const qualityChecks = [
  { label: "Schema validity", detail: "All records match versioned contracts", value: "3 / 3", status: "pass" },
  { label: "Timestamp order", detail: "Point-in-time availability preserved", value: "3 / 3", status: "pass" },
  { label: "Duplicate events", detail: "No repeated event identifiers", value: "0", status: "pass" },
  { label: "Sequence continuity", detail: "Source sequence 1 → 2 → 3", value: "Continuous", status: "pass" },
  { label: "Quote freshness", detail: "Maximum permitted age: 5 seconds", value: "2 ms", status: "pass" },
  { label: "Independent feed agreement", detail: "Second source not configured", value: "Pending", status: "pending" },
];

const gates = [
  { title: "Contracts & replay", subtitle: "Checkpoint 0.1", progress: 100, state: "Passed" },
  { title: "Raw data & quality", subtitle: "Checkpoint 0.2", progress: 100, state: "Passed" },
  { title: "Cost-aware simulator", subtitle: "Checkpoint 0.3", progress: 100, state: "Passed" },
  { title: "Walk-forward framework", subtitle: "Checkpoint 0.4", progress: 100, state: "Passed" },
  { title: "Paper production", subtitle: "Checkpoint 0.5", progress: 0, state: "Locked" },
];

function Sparkline({ data }: { data: number[] }) {
  const points = useMemo(() => {
    const minimum = Math.min(...data);
    const maximum = Math.max(...data);
    const range = maximum - minimum || 1;
    return data
      .map((value, index) => {
        const x = (index / (data.length - 1)) * 100;
        const y = 86 - ((value - minimum) / range) * 70;
        return `${x},${y}`;
      })
      .join(" ");
  }, [data]);

  return (
    <div className="chart-wrap" aria-label="Synthetic EUR/USD replay price chart">
      <svg className="chart" viewBox="0 0 100 100" preserveAspectRatio="none" role="img">
        <defs>
          <linearGradient id="chartFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#5de3ad" stopOpacity="0.27" />
            <stop offset="100%" stopColor="#5de3ad" stopOpacity="0" />
          </linearGradient>
        </defs>
        <line x1="0" y1="25" x2="100" y2="25" className="chart-grid" />
        <line x1="0" y1="50" x2="100" y2="50" className="chart-grid" />
        <line x1="0" y1="75" x2="100" y2="75" className="chart-grid" />
        <polygon points={`0,100 ${points} 100,100`} fill="url(#chartFill)" />
        <polyline points={points} className="chart-line" />
      </svg>
      <div className="chart-marker" aria-hidden="true" />
      <div className="chart-axis">
        <span>09:00</span><span>10:00</span><span>11:00</span><span>12:00</span><span>13:00</span>
      </div>
    </div>
  );
}

function StatusPill({ children, tone = "green" }: { children: React.ReactNode; tone?: "green" | "amber" | "red" | "slate" }) {
  return <span className={`pill pill-${tone}`}>{children}</span>;
}

function PageHeader({ eyebrow, title, description }: { eyebrow: string; title: string; description: string }) {
  return (
    <div className="page-heading">
      <div>
        <span className="eyebrow">{eyebrow}</span>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      <div className="heading-actions">
        <StatusPill tone="slate"><FlaskConical size={13} /> Synthetic replay</StatusPill>
        <button className="button button-secondary" type="button"><RefreshCw size={15} /> Refresh view</button>
      </div>
    </div>
  );
}

function MetricCard({ icon: Icon, label, value, note, tone = "green" }: { icon: typeof Activity; label: string; value: string; note: string; tone?: "green" | "amber" | "slate" }) {
  return (
    <article className="metric-card">
      <div className={`metric-icon metric-icon-${tone}`}><Icon size={18} /></div>
      <div className="metric-label">{label}</div>
      <strong>{value}</strong>
      <span>{note}</span>
    </article>
  );
}

function Overview() {
  return (
    <>
      <PageHeader eyebrow="Foundation 0.4" title="Research overview" description="Causal evidence, realistic costs, and sealed evaluation before models, signals, or capital." />
      <section className="metric-grid" aria-label="System metrics">
        <MetricCard icon={Fingerprint} label="Data integrity" value="Verified" note="Hash chain intact" />
        <MetricCard icon={TimerReset} label="Replay events" value="3" note="Golden fixture" tone="slate" />
        <MetricCard icon={Radar} label="Walk-forward" value="Verified" note="5 synthetic folds" />
        <MetricCard icon={ShieldX} label="Live execution" value="Disabled" note="No broker connection" tone="slate" />
      </section>

      <section className="dashboard-grid">
        <article className="panel market-panel">
          <div className="panel-heading">
            <div>
              <div className="pair-title"><span className="flag-pair">€</span><span>EUR / USD</span><StatusPill tone="slate">SYNTHETIC</StatusPill></div>
              <div className="price-line"><strong>1.0936</strong><span className="positive"><ArrowUpRight size={15} /> 0.66%</span></div>
            </div>
            <button className="timeframe" type="button">1m <ChevronDown size={14} /></button>
          </div>
          <Sparkline data={quoteSeries} />
          <div className="quote-strip">
            <div><span>Bid</span><strong>1.0935</strong></div>
            <div><span>Ask</span><strong>1.0937</strong></div>
            <div><span>Spread</span><strong>0.2 pips</strong></div>
            <div><span>Source</span><strong>Fixture</strong></div>
          </div>
        </article>

        <article className="panel decision-panel">
          <div className="panel-heading compact"><div><span className="eyebrow">Decision boundary</span><h2>System posture</h2></div><ShieldCheck size={20} className="soft-green" /></div>
          <div className="posture-orbit"><div><Radar size={28} /><strong>NO TRADE</strong><span>Research only</span></div></div>
          <div className="decision-reasons">
            <div><Check size={14} /><span>Contracts valid</span></div>
            <div><Check size={14} /><span>Replay deterministic</span></div>
            <div className="muted"><X size={14} /><span>No validated edge</span></div>
            <div className="muted"><X size={14} /><span>No execution authority</span></div>
          </div>
          <p className="guardrail-note"><TriangleAlert size={15} /> KAIROS cannot submit, modify, or cancel orders.</p>
        </article>

        <article className="panel replay-panel">
          <div className="panel-heading compact"><div><span className="eyebrow">Deterministic replay</span><h2>Latest audit chain</h2></div><StatusPill>Passed</StatusPill></div>
          <div className="replay-timeline">
            {replayRows.map((row, index) => (
              <div className="timeline-row" key={row.index}>
                <div className="timeline-node">{index + 1}</div>
                <div><strong>{row.type}</strong><span>{row.time} UTC</span></div>
                <code>{row.hash}</code>
              </div>
            ))}
          </div>
          <button className="text-button" type="button">Open replay audit <ArrowUpRight size={14} /></button>
        </article>

        <article className="panel gate-panel">
          <div className="panel-heading compact"><div><span className="eyebrow">Evidence gates</span><h2>Development progress</h2></div><span className="completion">80%</span></div>
          <div className="big-progress"><span style={{ width: "80%" }} /></div>
          <div className="mini-gates">
            {gates.slice(0, 4).map((gate) => (
              <div key={gate.title}><div className={`gate-dot ${gate.progress === 100 ? "complete" : gate.progress > 0 ? "active" : ""}`} /> <span>{gate.title}</span><strong>{gate.state}</strong></div>
            ))}
          </div>
          <p>The framework passes. Model promotion stays blocked until licensed point-in-time data produces robust after-cost evidence.</p>
        </article>
      </section>
    </>
  );
}

function QualityView() {
  return (
    <>
      <PageHeader eyebrow="Input safety" title="Data quality" description="Fail-closed checks decide whether a dataset is safe for research." />
      <section className="quality-hero panel">
        <div className="quality-score"><div><strong>96</strong><span>/100</span></div><p>Fixture confidence</p></div>
        <div className="quality-copy"><StatusPill>Core checks passed</StatusPill><h2>Golden replay data is structurally trustworthy</h2><p>One production-level requirement remains pending: agreement with an independent market-data source.</p></div>
        <div className="quality-stats"><div><span>Records</span><strong>3</strong></div><div><span>Errors</span><strong>0</strong></div><div><span>Warnings</span><strong>1</strong></div></div>
      </section>
      <section className="panel check-list">
        <div className="panel-heading compact"><div><span className="eyebrow">Validation policy v1</span><h2>Quality checks</h2></div><FileCheck2 size={20} className="soft-green" /></div>
        {qualityChecks.map((check) => (
          <div className="check-row" key={check.label}>
            <span className={`check-icon ${check.status}`} >{check.status === "pass" ? <Check size={15} /> : <TriangleAlert size={15} />}</span>
            <div><strong>{check.label}</strong><span>{check.detail}</span></div>
            <b>{check.value}</b>
          </div>
        ))}
      </section>
    </>
  );
}

function ReplayView() {
  return (
    <>
      <PageHeader eyebrow="Auditability" title="Replay audit" description="The same evidence must always produce the same order and final hash." />
      <section className="metric-grid three">
        <MetricCard icon={Play} label="Replay status" value="Complete" note="3 of 3 events" />
        <MetricCard icon={Fingerprint} label="Final chain" value="0e234c…0e0541" note="SHA-256" tone="slate" />
        <MetricCard icon={Zap} label="Clock regressions" value="0" note="Monotonic UTC" />
      </section>
      <section className="panel audit-table-panel">
        <div className="panel-heading compact"><div><span className="eyebrow">Golden fixture</span><h2>Canonical event order</h2></div><StatusPill tone="slate">Read only</StatusPill></div>
        <div className="audit-table" role="table" aria-label="Canonical replay events">
          <div className="audit-row audit-head" role="row"><span>#</span><span>Event</span><span>Available time</span><span>Source</span><span>Chain hash</span></div>
          {replayRows.map((row) => <div className="audit-row" role="row" key={row.index}><span>{row.index}</span><strong>{row.type}</strong><span>{row.time} UTC</span><span>{row.source}</span><code>{row.hash}</code></div>)}
        </div>
        <div className="hash-proof"><Fingerprint size={20} /><div><strong>Tamper-evident chain verified</strong><span>Editing, deleting, duplicating, or reordering a stored record invalidates verification.</span></div></div>
      </section>
    </>
  );
}

function SimulatorView() {
  const [risk, setRisk] = useState(0.25);
  const [stop, setStop] = useState(12);
  const [selectedStrategy, setSelectedStrategy] = useState("MEAN_REVERSION");
  const units = Math.round((10000 * (risk / 100)) / (stop * 0.92));
  const selectedResult = simulationResults.results.find(
    (result) => result.strategy === selectedStrategy,
  ) ?? simulationResults.results[0]!;
  const money = (value: number) => value === 0 ? "$0.00" : `${value > 0 ? "+" : "−"}$${Math.abs(value).toFixed(2)}`;
  return (
    <>
      <PageHeader eyebrow="Checkpoint 0.3" title="Cost-aware simulator" description="Compare transparent strategies after identical spreads, slippage, commission, financing, latency, and risk rules." />
      <section className="metric-grid">
        <MetricCard icon={Database} label="Golden quotes" value={String(simulationResults.quoteCount)} note="Quality-gated synthetic" tone="slate" />
        <MetricCard icon={BarChart3} label="Baselines" value="4" note="Including no-trade" />
        <MetricCard icon={Fingerprint} label="Audit status" value="Pinned" note={`${selectedResult.auditSha256.slice(0, 8)}…`} tone="slate" />
        <MetricCard icon={ShieldX} label="Execution" value="Disabled" note="Simulation only" tone="slate" />
      </section>
      <section className="simulator-grid">
        <article className="panel baseline-panel">
          <div className="panel-heading compact"><div><span className="eyebrow">Golden scenario</span><h2>After-cost baseline comparison</h2></div><StatusPill tone="slate">8 synthetic quotes</StatusPill></div>
          <div className="baseline-table">
            <div className="baseline-row baseline-head"><span>Strategy</span><span>Orders</span><span>Gross P&amp;L</span><span>Costs</span><span>Net P&amp;L</span></div>
            {simulationResults.results.map((result) => (
              <button className={`baseline-row ${selectedStrategy === result.strategy ? "selected" : ""}`} type="button" key={result.strategy} onClick={() => setSelectedStrategy(result.strategy)}>
                <strong>{result.strategy.replace("_", " ")}</strong><span>{result.orders}</span><span>{money(result.grossPnlUsd)}</span><span>−${result.totalCostsUsd.toFixed(2)}</span><b className={result.netPnlUsd > 0 ? "positive" : result.netPnlUsd < 0 ? "negative" : "neutral"}>{money(result.netPnlUsd)}</b>
              </button>
            ))}
          </div>
          <p className="scenario-note"><TriangleAlert size={14} /> An eight-quote synthetic result validates accounting and reproducibility. It does not establish a tradable edge.</p>
        </article>
        <article className="panel cost-panel">
          <span className="eyebrow">Selected run</span><h2>{selectedResult.strategy.replace("_", " ")}</h2>
          <div className={`sim-pnl ${selectedResult.netPnlUsd > 0 ? "positive" : selectedResult.netPnlUsd < 0 ? "negative" : "neutral"}`}>{money(selectedResult.netPnlUsd)}<span>net P&amp;L</span></div>
          <div className="cost-lines">
            <div><span>Spread</span><strong>${selectedResult.spreadUsd.toFixed(2)}</strong></div>
            <div><span>Slippage</span><strong>${selectedResult.slippageUsd.toFixed(2)}</strong></div>
            <div><span>Commission</span><strong>${selectedResult.commissionUsd.toFixed(2)}</strong></div>
            <div><span>Financing</span><strong>${selectedResult.financingUsd.toFixed(2)}</strong></div>
          </div>
          <div className="audit-chip"><Fingerprint size={14} /><code>{selectedResult.auditSha256.slice(0, 12)}…{selectedResult.auditSha256.slice(-6)}</code></div>
        </article>
      </section>
      <div className="notice"><FlaskConical size={18} /><div><strong>Educational simulation</strong><span>Inputs here are local UI state. They are not connected to a broker, account, signal, or execution service.</span></div></div>
      <section className="risk-grid">
        <article className="panel controls-panel">
          <div className="panel-heading compact"><div><span className="eyebrow">Illustrative inputs</span><h2>Risk assumptions</h2></div><SlidersHorizontal size={20} /></div>
          <label><span><b>Example account</b><output>$10,000</output></span><input value="Fixed for sandbox" disabled /></label>
          <label><span><b>Risk per idea</b><output>{risk.toFixed(2)}%</output></span><input type="range" min="0.05" max="1" step="0.05" value={risk} onChange={(event) => setRisk(Number(event.target.value))} /></label>
          <label><span><b>Stop distance</b><output>{stop} pips</output></span><input type="range" min="5" max="50" step="1" value={stop} onChange={(event) => setStop(Number(event.target.value))} /></label>
          <div className="risk-warning"><TriangleAlert size={16} /> The verified engine models spread, slippage, commission, financing, rejection, latency, and gaps. These sliders remain an isolated sizing illustration.</div>
        </article>
        <article className="panel output-panel">
          <span className="eyebrow">Illustrative output</span><p>Maximum risk budget</p><strong className="large-number">${(10000 * risk / 100).toFixed(2)}</strong>
          <div className="output-divider" />
          <div className="output-row"><span>Approximate units</span><strong>{units.toLocaleString()}</strong></div>
          <div className="output-row"><span>Execution authority</span><StatusPill tone="red">None</StatusPill></div>
          <div className="output-row"><span>Validated strategy</span><StatusPill tone="amber">None</StatusPill></div>
          <button className="button button-locked" type="button" disabled><ShieldX size={16} /> Trading locked</button>
        </article>
      </section>
    </>
  );
}

function ResearchView() {
  const money = (value: number) => `${value >= 0 ? "+" : "−"}$${Math.abs(value).toFixed(2)}`;
  return (
    <>
      <PageHeader eyebrow="Checkpoint 0.4" title="Walk-forward research" description="Nested chronological evaluation with purging, embargo, train-only preprocessing, calibration, adverse costs, and an untouched final holdout." />
      <div className="notice"><TriangleAlert size={18} /><div><strong>Framework proof, not market evidence</strong><span>These results come from 48 synthetic quotes. Every fold lost money after costs, so no strategy or model is promoted.</span></div></div>
      <section className="metric-grid">
        <MetricCard icon={TimerReset} label="Outer folds" value={String(walkForwardResults.foldCount)} note="Chronological and purged" />
        <MetricCard icon={Database} label="Development rows" value={String(walkForwardResults.developmentSampleCount)} note="Synthetic only" tone="slate" />
        <MetricCard icon={Fingerprint} label="Final holdout" value={walkForwardResults.holdoutStatus} note={`${walkForwardResults.holdoutSampleCount} untouched rows`} tone="amber" />
        <MetricCard icon={ShieldX} label="Promotion" value="Blocked" note="No validated edge" tone="slate" />
      </section>
      <section className="panel walk-panel">
        <div className="panel-heading compact"><div><span className="eyebrow">Engine-generated fixture</span><h2>Out-of-sample fold evidence</h2></div><StatusPill tone="slate">SYNTHETIC</StatusPill></div>
        <div className="walk-table" role="table" aria-label="Walk-forward fold results">
          <div className="walk-row walk-head" role="row"><span>Fold</span><span>Train / test</span><span>Selected candidate</span><span>Inner Brier</span><span>Base net</span><span>Adverse net</span><span>Calibration error</span></div>
          {walkForwardResults.folds.map((fold) => (
            <div className="walk-row" role="row" key={fold.fold}>
              <strong>0{fold.fold}</strong><span>{fold.trainCount} / {fold.testCount}</span><code>{fold.candidate.replace("_SCORE", "")}</code><span>{fold.innerBrier.toFixed(4)}</span><b className={fold.baseNetPnlUsd >= 0 ? "positive" : "negative"}>{money(fold.baseNetPnlUsd)}</b><b className={fold.adverseNetPnlUsd >= 0 ? "positive" : "negative"}>{money(fold.adverseNetPnlUsd)}</b><span>{fold.calibrationError.toFixed(4)}</span>
            </div>
          ))}
        </div>
        <div className="research-proof">
          <div><Fingerprint size={17} /><span><strong>Report hash</strong><code>{walkForwardResults.reportSha256.slice(0, 16)}…{walkForwardResults.reportSha256.slice(-8)}</code></span></div>
          <div><ShieldCheck size={17} /><span><strong>Leakage controls</strong><small>Purged · embargoed · nested · train-only</small></span></div>
          <div><ShieldX size={17} /><span><strong>Data gate</strong><small>Licensed history not present</small></span></div>
        </div>
      </section>
      <div className="stop-rule"><ShieldX size={22} /><div><strong>Promotion correctly blocked</strong><p>Synthetic mechanics cannot establish a market edge. The sealed holdout was not opened, the promotion policy is not approved, and every displayed candidate fold is negative after base and adverse costs.</p></div></div>
    </>
  );
}

function GatesView() {
  return (
    <>
      <PageHeader eyebrow="Proof before promotion" title="Research gates" description="KAIROS advances only when the evidence required by each checkpoint passes." />
      <section className="gate-list">
        {gates.map((gate, index) => (
          <article className={`panel gate-card ${gate.state.toLowerCase()}`} key={gate.title}>
            <div className="gate-index">0.{index + 1}</div>
            <div className="gate-content"><span>{gate.subtitle}</span><h2>{gate.title}</h2><div className="big-progress"><span style={{ width: `${gate.progress}%` }} /></div></div>
            <div className="gate-state"><StatusPill tone={gate.state === "Passed" ? "green" : gate.state === "Verifying" ? "amber" : "slate"}>{gate.state}</StatusPill><strong>{gate.progress}%</strong></div>
          </article>
        ))}
      </section>
      <div className="stop-rule"><ShieldCheck size={22} /><div><strong>The KAIROS stop rule</strong><p>If walk-forward evidence cannot demonstrate a robust positive edge after realistic costs, the strategy is rejected. The system does not lower the standard to manufacture a winning result.</p></div></div>
    </>
  );
}

const viewContent: Record<View, React.ReactNode> = {
  overview: <Overview />,
  quality: <QualityView />,
  replay: <ReplayView />,
  risk: <SimulatorView />,
  research: <ResearchView />,
  gates: <GatesView />,
};

export default function App() {
  const [activeView, setActiveView] = useState<View>("overview");
  const [menuOpen, setMenuOpen] = useState(false);

  const selectView = (view: View) => {
    setActiveView(view);
    setMenuOpen(false);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  return (
    <div className="app-shell">
      <aside className={`sidebar ${menuOpen ? "sidebar-open" : ""}`}>
        <div className="brand"><div className="brand-mark"><Gauge size={21} /></div><div><strong>KAIROS</strong><span>Research Console</span></div></div>
        <nav aria-label="Primary navigation">
          <span className="nav-label">Workspace</span>
          {navigation.map(({ id, label, icon: Icon }) => (
            <button className={activeView === id ? "active" : ""} type="button" key={id} onClick={() => selectView(id)}><Icon size={17} /><span>{label}</span>{id === "quality" && <i>1</i>}</button>
          ))}
        </nav>
        <div className="sidebar-footer">
          <div className="safety-card"><ShieldX size={18} /><div><strong>Execution disabled</strong><span>Foundation mode</span></div></div>
          <div className="version"><span>Local workspace</span><code>v0.4.0</code></div>
        </div>
      </aside>
      {menuOpen && <button className="scrim" type="button" onClick={() => setMenuOpen(false)} aria-label="Close menu" />}
      <div className="main-shell">
        <header className="topbar">
          <button className="menu-button" type="button" onClick={() => setMenuOpen(!menuOpen)} aria-label="Open navigation">{menuOpen ? <X /> : <Menu />}</button>
          <div className="environment"><span className="status-dot" /> Research sandbox <span>/</span> EUR_USD</div>
          <div className="topbar-right"><span><Activity size={14} /> Local</span><StatusPill tone="slate">NO LIVE DATA</StatusPill><div className="avatar">K</div></div>
        </header>
        <main>{viewContent[activeView]}</main>
        <footer><span>KAIROS Research Console</span><span>Evidence over confidence · Capital protection before prediction</span></footer>
      </div>
    </div>
  );
}
