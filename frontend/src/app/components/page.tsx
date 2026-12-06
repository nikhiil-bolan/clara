"use client";

import { useState } from "react";
import Link from "next/link";
import { Button } from "../../components/ui/button";
import { TextField } from "../../components/ui/text-field";
import { TextArea } from "../../components/ui/text-area";
import { Surface } from "../../components/ui/surface";
import { Badge } from "../../components/ui/badge";
import { Tabs } from "../../components/ui/tabs";
import { Icon } from "../../components/ui/icon";

export default function ComponentsPage() {
  const [tab, setTab] = useState("overview");
  const [email, setEmail] = useState("");
  const [sampleText, setSampleText] = useState("");
  const [dialogOpen, setDialogOpen] = useState(false);
  const validEmail = email.length === 0 || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);

  return (
    <main className="cl-showcase">
      <header className="cl-showcase__top">
        <Link href="/" className="cl-showcase__brand">CLARA<span>.</span></Link>
        <div className="cl-showcase__crumb"><span>Foundation</span><Icon name="chevron-right"/><strong>Components</strong></div>
        <Badge tone="outline">INTERNAL UI LIBRARY</Badge>
      </header>
      <div className="cl-showcase__content">
        <div className="cl-showcase__intro">
          <p className="eyebrow">FOUNDATION / COMPONENT LIBRARY</p>
          <h1>Small parts.<br/><span>One consistent system.</span></h1>
          <p>Reusable interface elements for CLARA. Each component has a defined role, predictable states and accessible defaults.</p>
        </div>

        <Tabs
          ariaLabel="Component categories"
          value={tab}
          onChange={setTab}
          items={[
            { id: "overview", label: "Overview" },
            { id: "forms", label: "Form controls" },
            { id: "feedback", label: "Feedback" },
          ]}
        />

        {tab === "overview" && <>
          <Surface title="Buttons" description="Use one primary action per working area. Secondary actions should remain visually quieter.">
            <div className="cl-component-row">
              <Button>Continue <Icon name="arrow-right" size={15}/></Button>
              <Button variant="secondary">Secondary</Button>
              <Button variant="quiet">Quiet action</Button>
              <Button variant="danger">Delete</Button>
              <Button disabled>Disabled</Button>
            </div>
            <div className="cl-component-row">
              <Button size="sm">Small</Button><Button size="md">Medium</Button><Button size="lg">Large</Button>
            </div>
          </Surface>
          <Surface title="Status labels" description="Neutral labels communicate state without adding unnecessary colour.">
            <div className="cl-component-row">
              <Badge>Draft</Badge><Badge tone="dark">Selected</Badge><Badge tone="outline">Not connected</Badge>
            </div>
          </Surface>
          <Surface title="Content surface" description="A restrained container for related information, not a card for every individual element.">
            <div className="cl-example-line"><span className="cl-example-icon"><Icon name="files"/></span><span><strong>Quarterly research notes</strong><small>Edited just now · 1,240 words</small></span><Badge>Draft</Badge></div>
          </Surface>
        </>}

        {tab === "forms" && <>
          <Surface title="Text input" description="Labels stay visible. Hints explain expected input; validation appears beside the relevant field.">
            <div className="cl-form-grid">
              <TextField label="Email address" name="email" placeholder="name@example.com" value={email} onChange={(e) => setEmail(e.target.value)} error={!validEmail ? "Enter a valid email address." : undefined} hint={validEmail ? "Used for account access and notifications." : undefined}/>
              <TextField label="Document title" name="title" placeholder="Untitled document" defaultValue="Research notes"/>
            </div>
            <TextArea label="Writing sample" name="sample" placeholder="Write or paste a short passage…" rows={5} value={sampleText} onChange={(e) => setSampleText(e.target.value)} hint={`${sampleText.length} characters`}/>
          </Surface>
        </>}

        {tab === "feedback" && <>
          <Surface title="Dialog" description="Dialogs are reserved for decisions that need the user's attention.">
            <div className="cl-component-row"><Button variant="secondary" onClick={() => setDialogOpen(true)}>Open example dialog</Button></div>
          </Surface>
          <Surface title="Empty and loading states" description="Explain what is missing and what the user can do next. Never fabricate activity or results.">
            <div className="cl-empty-example"><Icon name="file-search"/><strong>No analysis yet</strong><p>Add text to the editor to begin. Results and supporting details will appear here.</p></div>
          </Surface>
        </>}

        <footer className="cl-showcase__footer"><span>CLARA / COMPONENT LIBRARY</span><span>MONOCHROME SYSTEM · FOUNDATION</span></footer>
      </div>

      {dialogOpen && <div className="cl-dialog-backdrop" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) setDialogOpen(false); }}>
        <section className="cl-dialog" role="dialog" aria-modal="true" aria-labelledby="example-dialog-title">
          <div className="cl-dialog__head"><div><p className="eyebrow">CONFIRMATION</p><h2 id="example-dialog-title">Example dialog</h2></div><button className="cl-icon-close" onClick={() => setDialogOpen(false)} aria-label="Close dialog"><Icon name="x"/></button></div>
          <p>This is a demonstration of the shared dialog treatment. No data will be changed.</p>
          <div className="cl-dialog__actions"><Button variant="secondary" onClick={() => setDialogOpen(false)}>Cancel</Button><Button onClick={() => setDialogOpen(false)}>Understood</Button></div>
        </section>
      </div>}
    </main>
  );
}
