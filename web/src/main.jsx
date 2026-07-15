import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import indiaMap from '@svg-maps/india';
import {
  ArrowUpRight,
  BookOpen,
  Clock,
  ExternalLink,
  Landmark,
  Loader2,
  MessageSquareOff,
  Search,
  ShieldCheck,
} from 'lucide-react';
import './styles.css';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'https://krishww-thelivu-api.hf.space';
const COVERAGE = 'Lok Sabha 13-16 · 1999-2019';
const EXPLORE_METRIC = { key: 'total_questions', label: 'Questions' };

function Brand() {
  return (
    <div className="brand" aria-label="Thelivu">
      <div className="brand-line">
        <span className="brand-tamil">தெளிவு</span>
        <span className="brand-dot">·</span>
        <span className="brand-english">Thelivu</span>
      </div>
      <div className="brand-meaning">
        <span>the-li-vu</span>
        <span>·</span>
        <span>clarity, understanding, evidence</span>
      </div>
    </div>
  );
}

function Navigation({ onHome, onExplore, onAbout }) {
  return (
    <nav className="nav">
      <button className="brand-button" onClick={onHome} aria-label="Go to search">
        <Brand />
      </button>
      <div className="nav-right">
        <button className="nav-link" type="button" onClick={onExplore}>
          Explore
        </button>
        <span className="nav-sep" aria-hidden="true" />
        <button className="nav-link" type="button" onClick={onAbout}>About</button>
      </div>
    </nav>
  );
}

function SearchForm({ initialValue = '', compact = false, onSubmit, loading }) {
  const [value, setValue] = useState(initialValue);
  const isLit = value.trim().length > 0;

  function handleSubmit(event) {
    event.preventDefault();
    const query = value.trim();
    if (!query || loading) return;
    onSubmit(query);
  }

  return (
    <form className={compact ? 'search-form compact' : 'search-form'} onSubmit={handleSubmit}>
      {!compact && (
        <div className="tube-wrap" aria-hidden="true">
          <div className="tube">
            <div className={isLit ? 'tube-bar on' : 'tube-bar'} />
            <div className={isLit ? 'tube-glow on' : 'tube-glow'} />
          </div>
        </div>
      )}
      <div className="search-box">
        <Search className="search-icon" size={20} aria-hidden="true" />
        <input
          className="search-input"
          value={value}
          onChange={(event) => setValue(event.target.value)}
          placeholder="Ask Parliament."
          autoComplete="off"
        />
        <button className="search-button" type="submit" disabled={!value.trim() || loading} aria-label="Search parliamentary records">
          {loading ? <Loader2 className="spin" size={18} /> : <ArrowUpRight size={18} />}
          <span>{loading ? 'Asking' : 'Ask'}</span>
        </button>
      </div>
    </form>
  );
}

function Landing({ onSubmit, loading }) {
  return (
    <main className="landing">
      <div className="landing-center">
        <SearchForm onSubmit={onSubmit} loading={loading} />
        <div className="coverage-row">
          <span>{COVERAGE}</span>
          <span>Official parliamentary record</span>
        </div>
      </div>
    </main>
  );
}

function AboutPage({ onHome }) {
  return (
    <main className="about-page">
      <div className="about-inner">
        <header className="about-copy">
          <span className="section-kicker">About Thelivu</span>
          <h1>Ask focused questions against parliamentary Q&A records.</h1>
          <p>
            Thelivu answers from retrieved Lok Sabha question-and-answer records in the current corpus.
            It is built for evidence-backed lookup and synthesis, not open-ended chat.
          </p>
          <button className="about-search-link" type="button" onClick={onHome}>
            <Search size={15} aria-hidden="true" />
            Back to search
          </button>
        </header>

        <section className="about-doc" aria-label="About Thelivu">
          <article className="about-block">
            <h2>What it covers</h2>
            <p>
              The current corpus covers Lok Sabha 13-16, roughly 1999-2019. Answers are generated
              from retrieved parliamentary Q&A records, and each answer shows the cited records used.
            </p>
          </article>
          <article className="about-block">
            <h2>How to use it</h2>
            <p>Ask direct, standalone questions about policy areas, ministries, MPs, schemes, states, or parliamentary discussions.</p>
            <div className="doc-examples">
              <span>What did Parliament discuss about air pollution?</span>
              <span>How did coal policy change over time?</span>
              <span>What did MPs ask about climate change and agriculture?</span>
              <span>What about LTTE issues with respect to Tamil Nadu?</span>
            </div>
          </article>
          <article className="about-block">
            <h2>What it is not</h2>
            <div className="about-inline">
              <MessageSquareOff size={18} aria-hidden="true" />
              <p>
                This version is not conversational. Each search is handled independently; the app does not remember
                previous questions as chat context.
              </p>
            </div>
          </article>
          <article className="about-block">
            <h2>How to read sources</h2>
            <p>
              Source cards are the records used for the answer, not every matching record in the corpus.
              Cards marked Official source include a live Sansad eLibrary link where available.
            </p>
          </article>
          <article className="about-block">
            <h2>Upcoming</h2>
            <div className="upcoming-grid">
              <div>
                <BookOpen size={18} aria-hidden="true" />
                <span>Expanded corpus, including LS17 and beyond.</span>
              </div>
              <div>
                <Landmark size={18} aria-hidden="true" />
                <span>Explore pages for ministries, members, topics, states, and sessions.</span>
              </div>
              <div>
                <ExternalLink size={18} aria-hidden="true" />
                <span>All-matching-record views with filters and pagination.</span>
              </div>
              <div>
                <MessageSquareOff size={18} aria-hidden="true" />
                <span>Possible conversational workflows once source grounding is strong enough.</span>
              </div>
            </div>
          </article>
        </section>

        <aside className="about-side">
          <div className="about-item">
            <BookOpen size={18} aria-hidden="true" />
            <h2>Current coverage</h2>
            <p>Lok Sabha 13-16, covering records from 1999-2019. Source cards show the exact records used for each answer.</p>
          </div>
          <div className="about-item">
            <MessageSquareOff size={18} aria-hidden="true" />
            <h2>Not conversational</h2>
            <p>Each search is treated as a standalone question. Follow-up memory and chat-style context are not part of this version.</p>
          </div>
          <div className="about-item">
            <Landmark size={18} aria-hidden="true" />
            <h2>Upcoming</h2>
            <p>Expanded corpus coverage, Explore pages, all-matching-record views, better filters, and possible conversational workflows.</p>
          </div>
        </aside>
      </div>
    </main>
  );
}

function normaliseMapState(name) {
  const aliases = {
    'Andaman and Nicobar Islands': 'Andaman & Nicobar Islands',
    'Dadra and Nagar Haveli': 'Dadra & Nagar Haveli',
    'Daman and Diu': 'Daman & Diu',
    'Jammu and Kashmir': 'Jammu & Kashmir',
  };
  return aliases[name] || name;
}

function formatNumber(value) {
  return new Intl.NumberFormat('en-IN').format(value || 0);
}

function InfoTip({ text }) {
  return (
    <span className="info-tip" tabIndex="0" aria-label={text}>
      i
      <span role="tooltip">{text}</span>
    </span>
  );
}

function metricValue(state, metric) {
  return state?.[metric] || 0;
}

function stateColor(value, max) {
  if (!value || !max) return 'rgba(32, 74, 103, 0.92)';
  const intensity = Math.max(0.22, Math.min(1, value / max));
  const light = 34 + Math.round(intensity * 36);
  const saturation = 62 + Math.round(intensity * 20);
  return `hsl(204 ${saturation}% ${light}%)`;
}

function BarList({ items, labelKey = 'name', valueKey = 'count', maxItems = 3, compact = false }) {
  const visible = items.slice(0, maxItems);
  const max = Math.max(...visible.map((item) => item[valueKey] || 0), 1);
  return (
    <div className={compact ? 'explore-bars compact' : 'explore-bars'}>
      {visible.map((item) => {
        const label = item[labelKey] || item.ministry || item.mp_name;
        const sub = item.party ? ` · ${item.party}` : item.lift ? ` · ${item.lift}x` : '';
        return (
          <div className="explore-bar-row" key={`${label}-${item[valueKey]}-${sub}`}>
            <div className="explore-bar-label">
              <span>{label}</span>
              <small>{formatNumber(item[valueKey])}{sub}</small>
            </div>
            <div className="explore-bar-track">
              <div
                className="explore-bar-fill"
                style={{ width: `${((item[valueKey] || 0) / max) * 100}%` }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

function LokSabhaBars({ values = {} }) {
  const sessions = ['13', '14', '15', '16'];
  const max = Math.max(...sessions.map((ls) => values[ls] || 0), 1);
  return (
    <div className="ls-bars">
      {sessions.map((ls) => (
        <div className="ls-bar" key={ls}>
          <div className="ls-bar-track">
            <div
              className="ls-bar-fill"
              style={{ height: `${((values[ls] || 0) / max) * 100}%` }}
            />
          </div>
          <span>LS{ls}</span>
          <strong>{formatNumber(values[ls] || 0)}</strong>
        </div>
      ))}
    </div>
  );
}

function YearSparkline({ values = {}, maxYears = 12 }) {
  const years = Object.keys(values).filter((year) => year !== 'unknown').sort();
  const visibleYears = years.slice(-maxYears);
  const max = Math.max(...visibleYears.map((year) => values[year] || 0), 1);
  const peakYear = visibleYears.reduce((peak, year) => (
    (values[year] || 0) > (values[peak] || 0) ? year : peak
  ), visibleYears[0] || '');
  return (
    <div className="year-pulse">
      <div className="year-pulse-meta">
        <span>{visibleYears[0]}</span>
        <strong>{peakYear ? `${peakYear} peak · ${formatNumber(values[peakYear])}` : 'No yearly data'}</strong>
        <span>{visibleYears[visibleYears.length - 1]}</span>
      </div>
      <div className="year-sparkline" aria-label="Questions by year">
        {visibleYears.map((year) => (
          <span
            key={year}
            title={`${year}: ${formatNumber(values[year])}`}
            style={{ height: `${Math.max(8, ((values[year] || 0) / max) * 100)}%` }}
          />
        ))}
      </div>
    </div>
  );
}

function ActiveMps({ items = [], totalQuestions = 0 }) {
  return (
    <div className="active-mps">
      {items.slice(0, 3).map((item, index) => {
        const share = totalQuestions ? Math.round((item.count / totalQuestions) * 1000) / 10 : 0;
        return (
          <div className="active-mp-card" key={`${item.mp_name}-${item.party}-${item.count}`}>
            <span className="mp-rank">{index + 1}</span>
            <div>
              <strong>{item.mp_name}</strong>
              <span>{item.party || 'Party unavailable'}</span>
            </div>
            <em>{formatNumber(item.count)} q · {share}%</em>
          </div>
        );
      })}
    </div>
  );
}

function mergeCountLists(states, key, labelKey) {
  const counts = new Map();
  states.forEach((state) => {
    (state[key] || []).forEach((item) => {
      const label = item[labelKey] || item.name;
      if (!label) return;
      const current = counts.get(label) || { ...item, [labelKey]: label, count: 0 };
      current.count += item.count || 0;
      counts.set(label, current);
    });
  });
  return Array.from(counts.values()).sort((a, b) => b.count - a.count);
}

function buildOverallStats(states = []) {
  if (!states.length) return null;
  const byLokSabha = {};
  const byYear = {};
  const sourceCoverage = {};
  states.forEach((state) => {
    Object.entries(state.by_lok_sabha || {}).forEach(([key, value]) => {
      byLokSabha[key] = (byLokSabha[key] || 0) + value;
    });
    Object.entries(state.by_year || {}).forEach(([key, value]) => {
      byYear[key] = (byYear[key] || 0) + value;
    });
    Object.entries(state.source_coverage || {}).forEach(([key, value]) => {
      sourceCoverage[key] = (sourceCoverage[key] || 0) + value;
    });
  });

  const totalQuestions = states.reduce((sum, state) => sum + (state.total_questions || 0), 0);
  return {
    state: 'All India',
    isOverall: true,
    total_questions: totalQuestions,
    starred_count: states.reduce((sum, state) => sum + (state.starred_count || 0), 0),
    unstarred_count: states.reduce((sum, state) => sum + (state.unstarred_count || 0), 0),
    unique_mps: states.reduce((sum, state) => sum + (state.unique_mps || 0), 0),
    unique_ministries: Math.max(...states.map((state) => state.unique_ministries || 0), 0),
    by_lok_sabha: byLokSabha,
    by_year: byYear,
    top_ministries: mergeCountLists(states, 'top_ministries', 'ministry'),
    top_mps: [],
    top_parties: mergeCountLists(states, 'top_parties', 'name'),
    source_coverage: sourceCoverage,
    over_indexed_ministries: mergeCountLists(states, 'over_indexed_ministries', 'ministry'),
  };
}

function StatePanel({ state }) {
  if (!state) {
    return (
      <aside className="state-panel empty">
        <span className="section-kicker">Select a state</span>
        <h2>Click the map to focus parliamentary attention by state.</h2>
        <p>The selected state will stay sharp while the rest of India fades back.</p>
      </aside>
    );
  }

  const official = state.source_coverage?.matched || 0;
  const sourceCoverage = state.total_questions ? Math.round((official / state.total_questions) * 1000) / 10 : 0;
  const starredShare = state.total_questions ? Math.round((state.starred_count / state.total_questions) * 100) : 0;

  return (
    <aside
      className="state-panel"
      key={state.state}
    >
      <span className="section-kicker">{state.isOverall ? 'Overall view' : 'State focus'}</span>
      <h2>{state.state}</h2>
      <div className="stat-grid">
        <div>
          <strong>{formatNumber(state.total_questions)}</strong>
          <span>questions</span>
        </div>
        <div>
          <strong>{formatNumber(state.isOverall ? 37 : state.unique_mps)}</strong>
          <span>{state.isOverall ? 'state buckets' : 'MPs'}</span>
        </div>
        <div>
          <strong>{formatNumber(state.unique_ministries)}</strong>
          <span>ministries</span>
        </div>
        <div>
          <strong>{sourceCoverage}%</strong>
          <span>
            official links
            <InfoTip text="Share of this state's records with a matched live Sansad eLibrary source URL." />
          </span>
        </div>
      </div>

      <div className="compact-insights">
        <section className="panel-section split-card">
          <h3>
            Type
            <InfoTip text="Starred questions are selected for oral answer in the House and can have supplementaries. Unstarred questions receive written answers." />
          </h3>
          <div className="split-meter">
            <span style={{ width: `${starredShare}%` }} />
          </div>
          <div className="split-labels">
            <span>{starredShare}% starred</span>
            <span>{formatNumber(state.unstarred_count)} written</span>
          </div>
        </section>

        <section className="panel-section pulse-card">
          <h3>
            Recent pulse
            <InfoTip text="Compact year-by-year view for recent years in the current corpus." />
          </h3>
          <YearSparkline values={state.by_year} />
        </section>
      </div>

      <section className="panel-section ls-compact-section">
        <h3>
          Lok Sabha terms
          <InfoTip text="Question counts grouped by Lok Sabha term: LS13 through LS16 in the current corpus." />
        </h3>
        <LokSabhaBars values={state.by_lok_sabha} />
      </section>

      <div className="rank-grid">
        <section className="panel-section">
          <h3>
            Top ministries
            <InfoTip text={state.isOverall ? 'Ministries most frequently questioned across the state-attributed corpus.' : 'Ministries most frequently questioned by MPs from this state.'} />
          </h3>
          <BarList items={state.top_ministries} labelKey="ministry" compact />
        </section>

        <section className="panel-section">
          <h3>
            Distinctive
            <InfoTip text={state.isOverall ? 'Ministries that stand out in aggregated state rows. Treat this as a broad signal, not a state comparison.' : 'Ministries that appear more often for this state than their national share of the corpus. Example: 1.5x means 50% higher than national average.'} />
          </h3>
          <BarList items={state.over_indexed_ministries} labelKey="ministry" compact />
        </section>

        <section className="panel-section wide">
          <h3>
            {state.isOverall ? 'Top parties' : 'Active MPs'}
            <InfoTip text={state.isOverall ? 'Parties with the highest number of question records across the state-attributed corpus.' : "MPs from this state with the highest number of question records in the current corpus. The percent is their share of this state's question count."} />
          </h3>
          {state.isOverall ? (
            <BarList items={state.top_parties} labelKey="name" maxItems={3} compact />
          ) : (
            <ActiveMps items={state.top_mps} totalQuestions={state.total_questions} />
          )}
        </section>
      </div>
    </aside>
  );
}

function MapLegend({ maxMetric }) {
  const label = EXPLORE_METRIC.label;
  return (
    <div className="map-legend" aria-label={`${label} color legend`}>
      <div>
        <span>Low</span>
        <span>Questions</span>
        <span>{formatNumber(maxMetric)}</span>
      </div>
      <div className="legend-ramp" />
    </div>
  );
}

function ExplorePage() {
  const [stats, setStats] = useState(null);
  const [selectedState, setSelectedState] = useState('Tamil Nadu');
  const [hoveredState, setHoveredState] = useState('');
  const metric = EXPLORE_METRIC.key;

  useEffect(() => {
    let active = true;
    fetch('/explore/state_stats.json')
      .then((response) => response.json())
      .then((payload) => {
        if (active) setStats(payload);
      })
      .catch(() => {
        if (active) setStats({ states: [] });
      });
    return () => {
      active = false;
    };
  }, []);

  const statsByState = useMemo(() => {
    const pairs = (stats?.states || []).map((state) => [state.state, state]);
    return new Map(pairs);
  }, [stats]);

  const maxMetric = useMemo(
    () => Math.max(...(stats?.states || []).map((state) => metricValue(state, metric)), 1),
    [stats, metric],
  );
  const overallStats = useMemo(() => buildOverallStats(stats?.states || []), [stats]);
  const selected = statsByState.get(selectedState);
  const hovered = statsByState.get(hoveredState);
  const panelState = selected || overallStats;

  return (
    <main className="explore-page">
      <header className="explore-hero">
        <div>
          <span className="section-kicker">Explore · Where</span>
          <h1>Where did parliamentary questions come from?</h1>
          <p>State-level parliamentary attention across Lok Sabha 13-16. Click a state to focus it.</p>
        </div>
      </header>

      <div className="explore-layout">
        <section className={selectedState ? 'map-stage has-selection' : 'map-stage'}>
          <div className="map-tooltip">
            <strong>{hovered?.state || selected?.state || 'India'}</strong>
            <span>{formatNumber(metricValue(hovered || selected || overallStats, metric))} questions</span>
          </div>
          <MapLegend maxMetric={maxMetric} />
          <svg className="india-map" viewBox={indiaMap.viewBox} role="img" aria-label="India state question map">
            {indiaMap.locations.map((location) => {
              const stateName = normaliseMapState(location.name);
              const state = statsByState.get(stateName);
              const isSelected = selectedState === stateName;
              return (
                <path
                  key={location.id}
                  d={location.path}
                  className={isSelected ? 'state-path selected' : 'state-path'}
                  fill={stateColor(metricValue(state, metric), maxMetric)}
                  onMouseEnter={() => setHoveredState(stateName)}
                  onMouseLeave={() => setHoveredState('')}
                  onClick={() => setSelectedState(isSelected ? '' : stateName)}
                >
                  <title>{stateName}</title>
                </path>
              );
            })}
          </svg>
          <div className="map-note">
            Multi-state questions count once for each represented state.
          </div>
        </section>
        <StatePanel state={panelState} />
      </div>
    </main>
  );
}

function StatusStrip({ result }) {
  if (!result) return null;
  const guard = result.guardrails || {};
  const retrieval = result.retrieval || {};
  const citedRecords = result.sources?.length || retrieval.chunks || 0;
  const seconds = typeof result.latency_ms === 'number' ? (result.latency_ms / 1000).toFixed(1) : null;
  const isLimited = guard.status === 'low_confidence' || guard.status === 'no_data';
  const answerLabel = guard.status === 'blocked'
    ? 'Outside current corpus'
    : citedRecords > 0
      ? `Answered from ${citedRecords} cited ${citedRecords === 1 ? 'record' : 'records'}`
      : 'No cited records';

  return (
    <div className={isLimited ? 'status-strip warn' : 'status-strip'}>
      <div className="status-item">
        <ShieldCheck size={15} aria-hidden="true" />
        <span>{answerLabel}</span>
      </div>
      {seconds && guard.status !== 'blocked' && (
        <div className="status-item subtle">
          <Clock size={15} aria-hidden="true" />
          <span>{seconds}s</span>
        </div>
      )}
      <div className="status-item subtle">
        <BookOpen size={15} aria-hidden="true" />
        <span>Current corpus only</span>
      </div>
      <div className="status-coverage">{COVERAGE}</div>
    </div>
  );
}

function AnswerText({ answer }) {
  const paragraphs = useMemo(
    () => (answer || '').split(/\n{2,}/).map((part) => part.trim()).filter(Boolean),
    [answer],
  );

  return (
    <section className="answer-panel" aria-live="polite">
      {paragraphs.length ? paragraphs.map((paragraph, index) => (
        <p key={index}>{paragraph}</p>
      )) : <p className="muted">No answer returned.</p>}
    </section>
  );
}

function SourceCard({ source }) {
  const linked = Boolean(source.source_url);
  return (
    <article className="source-card">
      <div className="source-top">
        <span className="source-index">[{source.index}]</span>
        <span className={linked ? 'source-status matched' : 'source-status'}>
          {linked ? 'Official source' : 'Record only'}
        </span>
      </div>
      <h3>{source.title || 'Untitled record'}</h3>
      <div className="source-meta">
        <span>{source.ministry}</span>
        <span>{source.date}</span>
        <span>LS{source.lok_sabha_number}</span>
        <span>{source.question_type}</span>
      </div>
      <div className="source-asked">
        <span>{source.mp_name}</span>
        <span>{[source.party, source.state].filter(Boolean).join(' · ')}</span>
      </div>
      {source.excerpt && <p className="source-excerpt">{source.excerpt}</p>}
      {linked && (
        <a className="source-link" href={source.source_url} target="_blank" rel="noreferrer">
          <ExternalLink size={15} aria-hidden="true" />
          <span>Open Sansad record</span>
        </a>
      )}
    </article>
  );
}

function SourcesPanel({ sources = [] }) {
  return (
    <aside className="sources-panel">
      <div className="sources-head">
        <Landmark size={18} aria-hidden="true" />
        <h2>Sources</h2>
      </div>
      {sources.length > 0 && (
        <p className="sources-note">
          These are the cited records used for this answer, not all matching records in the corpus.
        </p>
      )}
      {sources.length ? (
        <div className="sources-list">
          {sources.map((source) => <SourceCard key={`${source.index}-${source.title}`} source={source} />)}
        </div>
      ) : (
        <div className="empty-sources">No source records returned.</div>
      )}
    </aside>
  );
}

function Workspace({ query, result, loading, error, onSubmit, onHome }) {
  return (
    <main className="workspace">
      <div className="workspace-top">
        <button className="mini-brand" onClick={onHome} type="button">Thelivu</button>
        <SearchForm initialValue={query} compact onSubmit={onSubmit} loading={loading} />
      </div>

      {error && <div className="error-box">{error}</div>}

      {result && (
        <>
          <StatusStrip result={result} />
          <div className="workspace-grid">
            <AnswerText answer={result.answer} />
            <SourcesPanel sources={result.sources} />
          </div>
        </>
      )}

      {loading && !result && (
        <div className="loading-panel">
          <Loader2 className="spin" size={22} />
          <span>Searching parliamentary records</span>
        </div>
      )}
    </main>
  );
}

function Footer() {
  return (
    <footer className="footer">
      <span>Built on the official parliamentary record</span>
      <span>{COVERAGE}</span>
    </footer>
  );
}

function App() {
  const [query, setQuery] = useState('');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [page, setPage] = useState('search');
  const hasResult = Boolean(result) || loading || error;

  async function submitQuery(nextQuery) {
    setPage('search');
    setQuery(nextQuery);
    setLoading(true);
    setError('');
    try {
      const response = await fetch(`${API_BASE_URL}/query`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: nextQuery }),
      });
      if (!response.ok) {
        throw new Error(`API returned ${response.status}`);
      }
      const payload = await response.json();
      setResult(payload);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Request failed');
    } finally {
      setLoading(false);
    }
  }

  function goHome() {
    setResult(null);
    setError('');
    setQuery('');
    setPage('search');
  }

  function goAbout() {
    setPage('about');
    setResult(null);
    setError('');
  }

  function goExplore() {
    setPage('explore');
    setResult(null);
    setError('');
  }

  return (
    <div className={hasResult ? 'app has-result' : 'app'}>
      <div className="bg-glow" />
      <Navigation onHome={goHome} onExplore={goExplore} onAbout={goAbout} />
      {page === 'about' ? (
        <AboutPage onHome={goHome} />
      ) : page === 'explore' ? (
        <ExplorePage />
      ) : hasResult ? (
        <Workspace query={query} result={result} loading={loading} error={error} onSubmit={submitQuery} onHome={goHome} />
      ) : (
        <Landing onSubmit={submitQuery} loading={loading} />
      )}
      <Footer />
    </div>
  );
}

createRoot(document.getElementById('root')).render(<App />);
