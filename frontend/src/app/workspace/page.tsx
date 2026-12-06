"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import { api, ApiError, clearTokens, getAccessToken, saveTokens } from "../../lib/api";

type User = { id?: string; email: string; display_name?: string; plan?: "free" | "pro" };
type Doc = { id: string; title: string; current_text?: string; character_count?: number };
type Job = {
  id: string; document_id: string; feature: string; status: string; input_text: string;
  output_text?: string | null; result_metadata?: Record<string, any> | null; error_message?: string | null;
};
const FEATURES = [
  { id: "ai_detector", number: "01", title: "AI Detector", short: "Check writing", description: "Explore whether a passage shows patterns commonly associated with AI-generated writing.", action: "Analyse text", icon: "◉" },
  { id: "ai_remover", number: "02", title: "AI Remover", short: "Refine naturally", description: "Make the writing feel more natural while preserving its meaning and important details.", action: "Humanise text", icon: "✳" },
  { id: "human_language_rewrite", number: "03", title: "Rewrite in Human Language", short: "Say it clearly", description: "Express the same ideas in clear, natural and readable language.", action: "Rewrite text", icon: "↗" },
] as const;
type FeatureId = (typeof FEATURES)[number]["id"];
const ACTIVE_STATUSES = ["queued", "running", "processing", "pending"];
const errorMessage = (e: unknown) => e instanceof ApiError || e instanceof Error ? e.message : "Something went wrong. Please try again.";

export default function Home() {
  const [ready, setReady] = useState(false);
  const [token, setToken] = useState("");
  const [user, setUser] = useState<User | null>(null);
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [docs, setDocs] = useState<Doc[]>([]);
  const [showLibrary, setShowLibrary] = useState(false);
  const [feature, setFeature] = useState<FeatureId>("ai_detector");
  const [title, setTitle] = useState("Untitled document");
  const [input, setInput] = useState("");
  const [job, setJob] = useState<Job | null>(null);
  const [models, setModels] = useState<any>(null);

  const selected = useMemo(() => FEATURES.find((item) => item.id === feature)!, [feature]);
  const wordLimit = user?.plan === "pro" ? 5000 : 700;
  const wordCount = useMemo(() => input.trim() ? input.trim().split(/\\s+/).length : 0, [input]);

  useEffect(() => {
    const stored = getAccessToken();
    if (stored) setToken(stored);
    setReady(true);
  }, []);

  useEffect(() => {
    const requestedTool = new URLSearchParams(window.location.search).get("tool");
    if (FEATURES.some((item) => item.id === requestedTool)) setFeature(requestedTool as FeatureId);
  }, []);

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    api<User>("/api/v1/auth/me", { token })
      .then((value) => { if (!cancelled) setUser(value); })
      .catch(() => { if (!cancelled) { clearTokens(); setToken(""); setUser(null); } });
    return () => { cancelled = true; };
  }, [token]);

  useEffect(() => {
    if (!token || !user) return;
    let cancelled = false;
    api<{ items: Doc[] }>("/api/v1/documents?limit=50", { token })
      .then((value) => { if (!cancelled) setDocs(value.items || []); })
      .catch((e) => { if (!cancelled) setError(errorMessage(e)); });
    api("/api/v1/models/status", { token })
      .then((value) => { if (!cancelled) setModels(value); })
      .catch(() => { if (!cancelled) setModels(null); });
    return () => { cancelled = true; };
  }, [token, user]);

  useEffect(() => {
    if (!token || !job || !ACTIVE_STATUSES.includes(job.status)) return;
    let cancelled = false;
    let timer: number | undefined;
    const poll = async () => {
      try {
        const latest = await api<Job>(`/api/v1/processing/jobs/${job.id}`, { token });
        if (cancelled) return;
        setJob(latest);
        if (ACTIVE_STATUSES.includes(latest.status)) timer = window.setTimeout(poll, 1800);
      } catch (e) {
        if (!cancelled) setError(errorMessage(e));
      }
    };
    timer = window.setTimeout(poll, 1500);
    return () => { cancelled = true; if (timer) window.clearTimeout(timer); };
  }, [token, job?.id, job?.status]);

  async function authenticate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      const endpoint = mode === "login" ? "/api/v1/auth/login" : "/api/v1/auth/register";
      const body = mode === "login" ? { email, password } : { email, password, display_name: name };
      const result = await api<{ access_token: string; refresh_token: string; user: User }>(endpoint, { method: "POST", body });
      saveTokens(result.access_token, result.refresh_token); setToken(result.access_token); setUser(result.user);
    } catch (e) { setError(errorMessage(e)); }
    finally { setBusy(false); }
  }

  async function signOut() {
    try {
      const refresh = localStorage.getItem("clara_refresh_token");
      if (refresh) await api("/api/v1/auth/logout", { method: "POST", body: { refresh_token: refresh }, token });
    } catch { /* Clear the local session even if the server is unavailable. */ }
    clearTokens(); setToken(""); setUser(null); setDocs([]); setJob(null); setInput(""); setError("");
  }

  async function runFeature(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!input.trim()) { setError("Add some text before starting."); return; }
    if (wordCount > wordLimit) { setError(`Your ${user?.plan === "pro" ? "Pro" : "Free"} plan allows ${wordLimit.toLocaleString()} words per operation. This text contains ${wordCount.toLocaleString()} words.`); return; }
    setBusy(true); setError(""); setNotice(""); setJob(null);
    try {
      const document = await api<Doc>("/api/v1/documents", {
        method: "POST", token, body: { title: title.trim() || "Untitled document", content: input },
      });
      const created = await api<Job>("/api/v1/processing/jobs", {
        method: "POST", token, body: { feature, document_id: document.id, input_text: input },
      });
      setJob(created); setDocs((current) => [document, ...current.filter((item) => item.id !== document.id)]);
    } catch (e) { setError(errorMessage(e)); }
    finally { setBusy(false); }
  }

  async function copyResult() {
    if (!job?.output_text) return;
    try { await navigator.clipboard.writeText(job.output_text); setNotice("Result copied to clipboard."); }
    catch { setError("Clipboard access was blocked by your browser. Select and copy the result instead."); }
  }

  function chooseFeature(id: FeatureId) {
    setFeature(id); setJob(null); setError(""); setNotice("");
  }

  function openDocument(document: Doc) {
    setTitle(document.title); setInput(document.current_text || ""); setJob(null); setFeature("ai_detector"); setShowLibrary(false); setError("");
  }

  if (!ready) return <main className="loading-screen"><span className="brand-mark">CLARA<span>.</span></span><span className="loading-line" /></main>;

  if (!user) return (
    <main className="auth-page">
      <section className="auth-card">
        <a className="brand-mark" href="/">CLARA<span>.</span></a>
        <div className="auth-overline">A MORE THOUGHTFUL WRITING SPACE</div>
        <h1>{mode === "login" ? <>Good writing<br /><em>starts here.</em></> : <>Make space for<br /><em>better words.</em></>}</h1>
        <p className="auth-copy">{mode === "login" ? "Sign in to return to your private writing studio." : "Create your account and bring all three writing tools into one workspace."}</p>
        <form className="auth-form" onSubmit={authenticate}>
          {mode === "register" && <label>Your name<input value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" required placeholder="How should we address you?" /></label>}
          <label>Email address<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required placeholder="you@example.com" /></label>
          <label>Password<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete={mode === "login" ? "current-password" : "new-password"} minLength={12} required placeholder="At least 12 characters" /></label>
          {error && <p className="inline-error" role="alert">{error}</p>}
          <button className="button button-dark auth-submit" disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Sign in" : "Create account"}<span>↗</span></button>
        </form>
        <p className="auth-toggle">{mode === "login" ? "New to CLARA?" : "Already have an account?"}<button onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }}>{mode === "login" ? "Create an account" : "Sign in"}</button></p>
        <div className="auth-legal">YOUR WORKSPACE · YOUR WORDS · YOUR CONTROL</div>
      </section>
      <aside className="auth-art" aria-label="CLARA writing philosophy">
        <div className="art-top"><span>CL / WRITING INTELLIGENCE</span><span>EST. FOR CLEARER WORDS</span></div>
        <div className="art-statement">Make it<br />sound like<br /><em>you.</em></div>
        <div className="art-bottom"><span>DETECT</span><i>—</i><span>REFINE</span><i>—</i><span>REWRITE</span></div>
        <div className="art-orbit orbit-one"/><div className="art-orbit orbit-two"/>
      </aside>
    </main>
  );

  const isActive = !!job && ACTIVE_STATUSES.includes(job.status);
  const isCompleted = job?.status === "completed";
  const detector = feature === "ai_detector";
  const generationStatus = models?.services?.generation?.status || models?.provider?.status || "Not checked";

  return (
    <main className="studio-page">
      <header className="studio-header">
        <a className="brand-mark" href="/">CLARA<span>.</span></a>
        <div className="header-center"><span className="header-pulse"/> YOUR PRIVATE WRITING STUDIO</div>
        <div className="header-actions">
          <button className={`library-button ${showLibrary ? "is-open" : ""}`} onClick={() => setShowLibrary((value) => !value)} aria-expanded={showLibrary}><span>▤</span> My documents <small>{docs.length}</small></button>
          <div className="account-menu"><span className="account-avatar">{(user.display_name || user.email).slice(0, 1).toUpperCase()}</span><span className="account-name">{user.display_name || user.email}</span><button className="signout-button" onClick={signOut} aria-label="Sign out" title="Sign out">↗</button></div>
        </div>
      </header>

      {showLibrary && <section className="library-drawer" aria-label="Saved documents"><div className="drawer-heading"><div><span className="eyebrow">YOUR LIBRARY</span><h2>Recent documents</h2></div><button onClick={() => setShowLibrary(false)} aria-label="Close documents">×</button></div>{docs.length === 0 ? <p className="drawer-empty">Your saved documents will appear here after you run a tool.</p> : <div className="drawer-list">{docs.map((document) => <button key={document.id} className="drawer-document" onClick={() => openDocument(document)}><span className="document-glyph">▤</span><span><strong>{document.title}</strong><small>{(document.character_count ?? 0).toLocaleString()} characters</small></span><span className="drawer-arrow">↗</span></button>)}</div>}</section>}

      <section className="studio-main">
        <div className="welcome-row"><div><div className="eyebrow"><span className="eyebrow-rule"/> THE CLARA WORKSPACE</div><h1>Words, with <em>clarity.</em></h1><p className="welcome-copy">One space for every stage of your writing. Choose a tool, bring your text, and stay right here.</p></div><div className="welcome-index"><span>01 — 03</span><small>THREE TOOLS<br />ONE WORKSPACE</small></div></div>

        <nav className="tool-switcher" aria-label="Choose a CLARA tool">{FEATURES.map((item) => <button key={item.id} className={`tool-option ${feature === item.id ? "is-selected" : ""}`} onClick={() => chooseFeature(item.id)} aria-pressed={feature === item.id}><span className="tool-number">{item.number}</span><span className="tool-symbol">{item.icon}</span><span className="tool-copy"><strong>{item.title}</strong><small>{item.short}</small></span><span className="tool-chevron">↗</span></button>)}</nav>

        <div className="workspace-heading"><div><span className="eyebrow">YOUR WRITING DESK / {selected.number}</span><h2>{selected.title}</h2><p>{selected.description}</p></div><span className="workspace-stamp">CLARA<br />STUDIO</span></div>

        {error && <div className="notice notice-error" role="alert"><span>!</span>{error}<button onClick={() => setError("")} aria-label="Dismiss error">×</button></div>}
        {notice && <div className="notice notice-success" role="status">{notice}<button onClick={() => setNotice("")} aria-label="Dismiss message">×</button></div>}

        <div className="work-grid">
          <section className="input-card">
            <div className="card-topline"><label htmlFor="document-title">01 / DOCUMENT</label><span>PRIVATE WORKSPACE</span></div>
            <form className="input-form" onSubmit={runFeature}>
            <label className="document-title-label" htmlFor="document-title">Document name</label>
            <input id="document-title" className="document-title-input" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} placeholder="Give your writing a name" />
            <div className="editor-divider"/>
            <div className="editor-label-row"><label htmlFor="writing-input">02 / YOUR TEXT</label><span>UP TO {wordLimit.toLocaleString()} WORDS / OPERATION</span></div>
            <textarea id="writing-input" className="writing-area" value={input} onChange={(e) => { setInput(e.target.value); if (job) setJob(null); }} placeholder="Paste your text here, or start writing…" maxLength={30000} />
            <div className="editor-bottom"><span>{wordCount.toLocaleString()} / {wordLimit.toLocaleString()} words · {input.length.toLocaleString()} characters</span><button className="clear-button" type="button" onClick={() => { setInput(""); setJob(null); setError(""); setNotice(""); }} disabled={!input}>Clear text</button></div>
            <button type="submit" className="button button-dark run-button" disabled={busy || !input.trim() || wordCount > wordLimit}><span>{busy ? "Starting your request…" : selected.action}</span><span className="button-arrow">↗</span></button>
            </form>
            <p className="privacy-caption"><span>◇</span> Your text is processed for this request. Review every result before using it.</p>
          </section>

          <aside className="result-card" aria-live="polite">
            <div className="result-card-header"><div><span className="eyebrow">03 / YOUR RESULT</span><h3>{detector ? "Analysis" : "The revised text"}</h3></div><span className={`result-indicator ${isCompleted ? "is-done" : isActive ? "is-working" : ""}`}/></div>
            {!job && <div className="result-placeholder"><div className="placeholder-mark">{detector ? "◉" : "✳"}</div><h4>Your result<br /><em>will appear here.</em></h4><p>{detector ? "Your assessment will appear here with clear context and appropriate uncertainty." : "Your refined writing will appear here, ready for you to review and copy."}</p><div className="placeholder-foot"><span>WAITING FOR TEXT</span><span>CL / 0{FEATURES.findIndex((item) => item.id === feature) + 1}</span></div></div>}
            {job && <div className="result-body">
              <div className="job-state-row"><span className="state-label">PROCESSING STATUS</span><strong className={`job-state state-${job.status}`}>{job.status.replaceAll("_", " ")}</strong></div>
              {isActive && <div className="progress-note"><span className="progress-track"><i/></span><p>CLARA is working on your text. This panel will update automatically.</p></div>}
              {isCompleted && detector && <div className="detector-assessment"><span className="assessment-label">ASSESSMENT</span><h4>{String(job.result_metadata?.label || "Assessment complete")}</h4><div className="assessment-stats"><div><strong>{typeof job.result_metadata?.ai_probability === "number" ? `${Math.round(job.result_metadata.ai_probability * 100)}%` : "—"}</strong><span>AI-associated signal</span></div><div><strong>{typeof job.result_metadata?.human_probability === "number" ? `${Math.round(job.result_metadata.human_probability * 100)}%` : "—"}</strong><span>Human-associated signal</span></div></div>{typeof job.result_metadata?.confidence === "string" && <p className="assessment-confidence">Assessment confidence: <strong>{job.result_metadata.confidence}</strong></p>}{typeof job.result_metadata?.explanation === "string" && <p className="assessment-explanation">{job.result_metadata.explanation}</p>}<p className="detector-caveat">This is a heuristic assessment of writing patterns, not proof of authorship. The displayed scores are not calibrated probabilities and can be wrong, especially for short, edited, translated or formulaic text.</p></div>}
              {isCompleted && job.output_text && <div className="output-section"><div className="output-heading"><span>{detector ? "ANALYSIS NOTES" : "YOUR RESULT"}</span><button onClick={copyResult}>Copy text ↗</button></div><div className="output-text">{job.output_text}</div></div>}
              {job.status === "failed" && <div className="failed-state"><span>!</span><h4>This request could not be completed.</h4><p>{job.error_message || "No result was produced. Please try again."}</p><button className="text-action" onClick={() => setJob(null)}>Try again ↗</button></div>}
              {isCompleted && !job.output_text && !detector && <p className="no-output">The job completed, but no rewritten text was returned. Please try again.</p>}
            </div>}
            <div className="service-foot"><span>AI SERVICE</span><strong>{generationStatus}</strong><small>Connection status only — not a measure of model accuracy.</small></div>
          </aside>
        </div>

        <footer className="studio-footer"><span>CLARA<span className="footer-dot">.</span> WORDS, REIMAGINED.</span><span>THREE TOOLS. ONE CLEARER VOICE.</span><span>MADE FOR YOUR WORDS</span></footer>
      </section>
    </main>
  );
}
