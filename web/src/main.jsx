import React, { useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import {
  ArrowUpRight,
  BookOpen,
  ChevronDown,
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

function Navigation({ onHome, onAbout }) {
  return (
    <nav className="nav">
      <button className="brand-button" onClick={onHome} aria-label="Go to search">
        <Brand />
      </button>
      <div className="nav-right">
        <div className="nav-explore">
          <button className="nav-link" type="button" aria-describedby="explore-status">
            Explore <ChevronDown size={12} aria-hidden="true" />
          </button>
          <div className="explore-menu" id="explore-status">
            <strong>Coming soon</strong>
            <span>Ministry, member, topic, state, and session browsing will be added after the Q&A surface is stable.</span>
          </div>
        </div>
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

  return (
    <div className={hasResult ? 'app has-result' : 'app'}>
      <div className="bg-glow" />
      <Navigation onHome={goHome} onAbout={goAbout} />
      {page === 'about' ? (
        <AboutPage onHome={goHome} />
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
