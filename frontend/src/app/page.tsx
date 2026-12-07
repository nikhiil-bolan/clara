"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";

type Choice = "accepted" | "rejected";
type GuestFeature = "ai_detector" | "ai_remover" | "human_language_rewrite" | "vocabulary_enhance";
type GuestResult = {
  output_text: string | null;
  result_metadata: Record<string, unknown>;
  notice: string;
};

const featureNames: Record<GuestFeature, string> = {
  ai_detector: "AI Detector",
  ai_remover: "AI Humanizer",
  human_language_rewrite: "Human Language Rewrite",
  vocabulary_enhance: "Vocabulary Enhancement",
};

function readableLabel(value: string) {
  return value.replace(/[_-]+/g, " ").replace(/([a-z])([A-Z])/g, "$1 $2").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function readableValue(value: unknown): string {
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "number") return Number.isInteger(value) ? String(value) : value.toFixed(1);
  if (typeof value === "string") return value.length > 110 ? value.slice(0, 107) + "…" : value;
  if (value === null || value === undefined) return "—";
  return JSON.stringify(value) ?? String(value);
}

export default function Home() {
  const [choice, setChoice] = useState<Choice | null>(null);
  const [settings, setSettings] = useState(false);
  const [text, setText] = useState("");
  const [feature, setFeature] = useState<GuestFeature>("ai_detector");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<GuestResult | null>(null);
  const [error, setError] = useState("");
  const words = useMemo(() => text.trim() ? text.trim().split(/\s+/).length : 0, [text]);
  const metadata = useMemo(() => Object.entries(result?.result_metadata ?? {}).filter(([, value]) => value !== null && value !== undefined).slice(0, 4), [result]);

  useEffect(() => {
    const match = document.cookie.match(/(?:^|; )clara_consent=(accepted|rejected)(?:;|$)/);
    if (match) setChoice(match[1] as Choice);
  }, []);

  async function runGuest() {
    setError("");
    setResult(null);
    setBusy(true);
    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000"}/api/v1/processing/jobs/guest`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ feature, input_text: text }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "The operation could not be completed.");
      setResult(data);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to reach CLARA. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  function save(value: Choice) {
    document.cookie = `clara_consent=${value}; Path=/; Max-Age=31536000; SameSite=Lax${location.protocol === "https:" ? "; Secure" : ""}`;
    setChoice(value);
    setSettings(false);
  }

  return (
    <main className="clara-marketing">
      <div className="announcement-bar"><span className="announcement-dot" /> A more thoughtful way to work with words <span className="announcement-separator">·</span> Meet CLARA</div>
      <header className="marketing-nav">
        <Link className="marketing-brand" href="/" aria-label="CLARA home">clara<span>.</span></Link>
        <nav aria-label="Main navigation">
          <a href="#tools">Tools <span>⌄</span></a>
          <a href="#how-it-works">How it works</a>
          <a href="#plans">Pricing</a>
          <a href="#faq">FAQs</a>
        </nav>
        <div className="marketing-nav-actions">
          <Link href="/workspace" className="nav-login">Log in</Link>
          <Link href="/workspace" className="nav-primary">Get started free <span>↗</span></Link>
        </div>
      </header>

      <section className="marketing-hero">
        <div className="hero-copy">
          <div className="eyebrow-pill"><span /> WRITING, REFINED BY INTELLIGENCE</div>
          <h1>Your words.<br /><span>Just more</span> <em>you.</em></h1>
          <p className="hero-description">Understand your writing, make AI-assisted text sound natural, and bring clarity to every sentence—with tools designed to keep your meaning intact.</p>
          <div className="hero-actions">
            <Link href="/workspace" className="hero-primary">Start writing for free <span>→</span></Link>
            <a href="#how-it-works" className="hero-secondary"><span className="play-icon">▶</span> See how CLARA works</a>
          </div>
          <div className="hero-proof">
            <div className="proof-avatars"><span>C</span><span>W</span><span>✳</span></div>
            <p><strong>One focused workspace.</strong><br />Detection, rewriting and better language.</p>
          </div>
        </div>
        <div className="hero-product" aria-label="CLARA writing workspace preview">
          <div className="product-window">
            <div className="window-top"><div className="window-brand"><span className="window-mark">c.</span><strong>CLARA</strong><small>WORKSPACE</small></div><div className="window-controls"><i /><i /><i /></div></div>
            <div className="window-body">
              <div className="window-sidebar"><span className="sidebar-active">✳</span><span>⌕</span><span>↝</span><span>Aa</span><span className="sidebar-spacer" /><span>⚙</span></div>
              <div className="window-editor">
                <div className="editor-heading"><div><small>YOUR WORKSPACE</small><strong>Make your writing clearer.</strong></div><span className="editor-status"><i /> Ready</span></div>
                <div className="editor-sample"><small>UNTITLED DOCUMENT</small><p>Good writing starts with a clear idea. The right words help that idea travel further, without losing what made it yours.</p><div className="sample-line long" /><div className="sample-line" /><div className="sample-line short" /></div>
                <div className="preview-tools"><span><b>01</b> Detect</span><span><b>02</b> Humanize</span><span><b>03</b> Rewrite</span></div>
                <div className="preview-footer"><span>✳ &nbsp;CLARA assistant</span><span>Ready to refine ↗</span></div>
              </div>
            </div>
          </div>
          <div className="floating-note note-top"><span className="note-icon">✳</span><div><strong>Keep your voice</strong><small>Meaning stays in focus</small></div></div>
          <div className="floating-note note-bottom"><span className="note-check">✓</span><div><strong>One clear workflow</strong><small>From insight to improvement</small></div></div>
          <div className="hero-glow" />
        </div>
      </section>

      <div className="capability-strip"><span>MADE FOR BETTER WRITING</span><i /> AI DETECTION <i /> HUMANIZATION <i /> HUMAN LANGUAGE REWRITE <i /> VOCABULARY ENHANCEMENT</div>

      <section className="live-demo-section" id="how-it-works">
        <div className="section-intro">
          <div className="section-eyebrow">TRY CLARA / NO ACCOUNT NEEDED</div>
          <h2>See what your words<br /><em>can become.</em></h2>
          <p>Start with a piece of writing. Choose what you want to do. CLARA will take it from there.</p>
          <div className="demo-points"><span><b>01</b> Paste your text</span><span><b>02</b> Choose a tool</span><span><b>03</b> Review your result</span></div>
        </div>
        <div className="live-demo-card">
          <div className="demo-card-heading"><div><span className="demo-spark">✳</span><div><strong>Try the CLARA workspace</strong><small>A quick preview, right here on the page</small></div></div><span className="free-tag">FREE PREVIEW</span></div>
          <div className="demo-tool-tabs" role="group" aria-label="Choose a writing tool">
            {(["ai_detector", "ai_remover", "human_language_rewrite", "vocabulary_enhance"] as GuestFeature[]).map((item, index) => (
              <button key={item} type="button" aria-pressed={feature === item} className={feature === item ? "demo-tab selected" : "demo-tab"} onClick={() => { setFeature(item); setResult(null); setError(""); }}><span>{["⌕", "↝", "Aa", "Aa"][index]}</span>{featureNames[item]}</button>
            ))}
          </div>
          <label className="demo-input-label" htmlFor="guest-writing">YOUR TEXT <span>{words} / 250 WORDS</span></label>
          <textarea id="guest-writing" value={text} onChange={(event) => { setText(event.target.value); setResult(null); }} placeholder="Paste a paragraph here to get started…" />
          <div className="demo-card-footer"><span><i /> Your text is processed securely</span><button type="button" className="run-demo-button" disabled={busy || !text.trim() || words > 250} onClick={runGuest}>{busy ? "Working…" : "Run " + (feature === "ai_detector" ? "detection" : feature === "ai_remover" ? "humanizer" : feature === "vocabulary_enhance" ? "vocabulary enhancement" : "rewrite")} <span>→</span></button></div>
          {error && <p role="alert" className="demo-error">{error}</p>}
          {result && <div className="demo-result" aria-live="polite"><div className="result-heading"><strong>{feature === "ai_detector" ? "Your detection assessment" : feature === "vocabulary_enhance" ? "Your vocabulary suggestions" : "Your revised writing"}</strong><span>COMPLETE</span></div>{result.output_text && <textarea aria-label="CLARA result" readOnly value={result.output_text} />}{metadata.length > 0 && <div className="result-metrics">{metadata.map(([key, value]) => <div key={key}><small>{readableLabel(key)}</small><strong>{readableValue(value)}</strong></div>)}</div>}<p>{result.notice}</p></div>}
          <p className="demo-disclaimer">Guest preview: up to 250 words per operation. <Link href="/workspace">Create a free account</Link> for a 700-word limit.</p>
        </div>
      </section>

      <section className="tools-section" id="tools">
        <div className="tools-heading"><div><div className="section-eyebrow">THE CLARA TOOLKIT</div><h2>Everything your writing needs.<br /><em>Nothing it doesn&apos;t.</em></h2></div><p>One considered set of tools to understand, improve and refine your writing—without losing the idea behind it.</p></div>
        <div className="tool-showcase-grid">
          <article className="tool-showcase tool-detector"><div className="tool-card-topline"><span>01 / ANALYSE</span><span>↗</span></div><div className="tool-illustration detector-illustration"><div className="scan-document"><small>TEXT ANALYSIS</small><div /><div /><div /><div /><div className="highlight-line" /><div /></div><div className="scan-bubble">✳ &nbsp;Signals found</div></div><h3>AI Detector</h3><p>Explore writing patterns with an assessment that gives you context—not a claim of certainty.</p><Link href="/workspace">Explore detector <span>→</span></Link></article>
          <article className="tool-showcase tool-humanizer"><div className="tool-card-topline"><span>02 / REFINE</span><span>↗</span></div><div className="tool-illustration humanizer-illustration"><div className="rewrite-paper"><small>BEFORE</small><p>It is important to note that…</p><div className="rewrite-arrow">↓</div><small>AFTER</small><p className="natural-copy">Here&apos;s what matters…</p></div><span className="humanizer-star">✳</span></div><h3>AI Humanizer</h3><p>Turn stiff, mechanical passages into natural language while keeping the meaning you intended.</p><Link href="/workspace">Explore humanizer <span>→</span></Link></article>
          <article className="tool-showcase tool-rewrite"><div className="tool-card-topline"><span>03 / REWRITE</span><span>↗</span></div><div className="tool-illustration rewrite-illustration"><div className="rewrite-word">Aa<span>↗</span></div><div className="word-chips"><i>Clarity</i><i>Flow</i><i>Voice</i></div><div className="rewrite-lines"><b /><b /><b /></div></div><h3>Human Language Rewrite</h3><p>Improve flow, clarity and readability with writing that feels direct, natural and considered.</p><Link href="/workspace">Explore rewrite <span>→</span></Link></article>
        </div>
        <div className="vocabulary-banner"><div className="vocabulary-icon">Aa</div><div><small>AVAILABLE IN YOUR CLARA WORKSPACE</small><strong>Vocabulary Enhancement</strong><p>Find sharper words, discover alternatives and express your ideas with greater precision.</p></div><span className="coming-badge">NOW AVAILABLE</span></div>
      </section>

      <section className="manifesto-section"><div className="manifesto-mark">“</div><p>Better writing isn&apos;t about sounding like someone else. It&apos;s about making <em>your meaning</em> easier to understand.</p><span>THE CLARA PRINCIPLE</span></section>

      <section className="pricing-section" id="plans">
        <div className="pricing-heading"><div className="section-eyebrow">SIMPLE, TRANSPARENT PLANS</div><h2>Room to write.<br /><em>At every stage.</em></h2><p>Start free. Move up when your work needs more room.</p></div>
        <div className="pricing-grid">
          <article className="pricing-card"><div className="pricing-card-top"><span>01 / GET STARTED</span><span className="plan-status">AVAILABLE</span></div><h3>Free</h3><p className="pricing-description">Everything you need to begin working with CLARA.</p><div className="price-value">₹0 <small>/ forever</small></div><Link className="plan-button plan-button-light" href="/workspace">Get started free <span>→</span></Link><div className="plan-divider" /><small className="included-label">INCLUDED</small><ul><li>700 words per operation</li><li>AI Detector</li><li>AI Humanizer</li><li>Human Language Rewrite</li><li>Vocabulary Enhancement</li><li>Personal workspace and history</li><li>Bulk processing not included</li></ul></article>
          <article className="pricing-card pricing-pro"><div className="pricing-card-top"><span>02 / FOR MORE WORK</span><span className="plan-status plan-status-soon">NOT AVAILABLE YET</span></div><h3>Pro</h3><p className="pricing-description">More capacity and batch workflows for focused work.</p><div className="price-value">Pricing to be announced</div><Link className="plan-button plan-button-dark" href="/workspace">View upgrade options <span>→</span></Link><div className="plan-divider" /><small className="included-label">PLANNED BENEFITS</small><ul><li>5,000 words per operation</li><li>AI Detector and Humanizer</li><li>Human Language Rewrite</li><li>Vocabulary Enhancement</li><li>Bulk processing up to 5,000 combined words</li><li>Multiple files per batch</li><li>Priority access to new tools</li></ul></article>
          <article className="pricing-card pricing-plus"><div className="pricing-card-top"><span>03 / FOR POWER USERS</span><span className="plan-status plan-status-soon">PLANNED TIER</span></div><h3>Plus</h3><p className="pricing-description">A higher-capacity plan for demanding writing workflows.</p><div className="price-value">Pricing to be announced</div><Link className="plan-button plan-button-light" href="/workspace">View plan details <span>→</span></Link><div className="plan-divider" /><small className="included-label">PLANNED DIRECTION</small><ul><li>Higher limits than Pro</li><li>Expanded workflow capacity</li><li>All core writing tools</li><li>Designed for heavier usage</li><li>Plan details announced before launch</li></ul></article>
        </div>
        <p className="pricing-footnote">Each word allowance applies per operation. Pro bulk processing is capped at 5,000 combined extracted words. Pro and Plus purchases are not enabled yet. Pro pricing, Plus entitlements and both plans’ billing configuration must be finalized before checkout opens.</p>
      </section>

      <section className="faq-section" id="faq"><div className="faq-heading"><div className="section-eyebrow">A FEW GOOD QUESTIONS</div><h2>Good to know.<br /><em>Before you begin.</em></h2><p>Still have a question? Start in your CLARA workspace.</p><Link href="/workspace">Open CLARA ↗</Link></div><div className="faq-list"><details><summary>What can I do with CLARA? <span>＋</span></summary><p>CLARA brings AI detection, AI humanization and human-language rewriting into one workspace. Vocabulary Enhancement helps refine word choice while preserving your meaning and tone.</p></details><details><summary>How do the word limits work? <span>＋</span></summary><p>Word limits apply to each operation. Guest previews support up to 250 words, Free accounts support 700 words, and Pro accounts support up to 5,000 words per operation.</p></details><details><summary>Can I process multiple files at once? <span>＋</span></summary><p>Bulk processing is available to Pro accounts, with a limit of 5,000 combined extracted words per batch.</p></details><details><summary>Does an AI detection result prove who wrote something? <span>＋</span></summary><p>No. AI detection is an estimate based on patterns in text. It cannot conclusively establish authorship and should be interpreted with context.</p></details><details><summary>Are paid plans available now? <span>＋</span></summary><p>Not yet. Pro and Plus are being prepared. Their pricing and final feature details will be published before subscriptions open.</p></details></div></section>

      <section className="final-cta"><div className="final-cta-orb" /><div className="section-eyebrow">YOUR NEXT DRAFT STARTS HERE</div><h2>Make room for<br /><em>better writing.</em></h2><p>Bring your words. Keep your voice. Let CLARA help with the rest.</p><Link href="/workspace" className="final-cta-button">Start using CLARA free <span>→</span></Link><small>NO CREDIT CARD REQUIRED TO GET STARTED</small></section>

      <footer className="marketing-footer"><div className="footer-main"><div><Link className="marketing-brand footer-brand" href="/">clara<span>.</span></Link><p>Writing intelligence, with intention.</p></div><div className="footer-links"><div><small>PRODUCT</small><a href="#tools">AI Detector</a><a href="#tools">AI Humanizer</a><a href="#tools">Human Language Rewrite</a><a href="#plans">Pricing</a></div><div><small>CLARA</small><a href="#how-it-works">How it works</a><a href="#faq">FAQs</a><Link href="/workspace">Workspace</Link><button type="button" onClick={() => setSettings(true)}>Cookie settings</button></div></div></div><div className="footer-bottom"><span>© {new Date().getFullYear()} CLARA. All rights reserved.</span><span>Made for words that matter.</span></div></footer>

      {choice === null && <aside className="cookie-banner" role="dialog" aria-label="Cookie preferences"><div><small>YOUR PRIVACY, YOUR CHOICE</small><h3>Cookies, on your terms.</h3><p>Essential storage supports core functionality. Optional analytics remain off unless you allow them. You can change your choice at any time.</p></div><div><button type="button" onClick={() => save("rejected")}>Reject optional</button><button type="button" className="cookie-accept" onClick={() => save("accepted")}>Accept all</button></div></aside>}
      {settings && <div className="cookie-overlay"><section role="dialog" aria-modal="true"><button type="button" className="cookie-x" onClick={() => setSettings(false)}>×</button><small>PRIVACY SETTINGS</small><h3>Your cookie choice</h3><p><b>Essential storage</b> — always active for core functionality.</p><p><b>Optional analytics</b> — not activated unless you choose to allow them.</p><button type="button" onClick={() => save("rejected")}>Reject optional</button><button type="button" className="cookie-accept" onClick={() => save("accepted")}>Accept all</button></section></div>}
    </main>
  );
}
