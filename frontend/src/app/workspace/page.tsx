"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ChangeEvent, FormEvent, InputHTMLAttributes } from "react";
import Link from "next/link";
import { Icon } from "../../components/ui/icon";
import { api, authApi, clearTokens, ClaraDocument, ClaraUser, getAccessToken, ProcessingJob, saveTokens, uploadFiles, downloadFile } from "../../lib/api";

type AuthMode = "login" | "register";
type WorkspaceMode = "single" | "bulk";
type FileItem = { file: File; path: string };
type BulkFileResult = { id: string; document_id?: string | null; original_name: string; relative_path: string; status: string; operation: string; extracted_characters: number; retry_count: number; result_text: string | null; result_metadata: Record<string, unknown> | null; error_message: string | null };
type PlanOption = { id: string; name: string; words_per_operation: number | null; bulk_processing: boolean; bulk_word_limit?: number | null; price: number | null; currency: string | null; available?: boolean; monthly_enabled?: boolean; annual_enabled?: boolean };
type PlanCatalog = { plans: PlanOption[]; billing_enabled: boolean; monthly_enabled: boolean; annual_enabled: boolean; plus_monthly_enabled?: boolean; plus_annual_enabled?: boolean; message: string };
type SubscriptionSummary = { plan: string; status: string; provider: string | null; current_period_start: string | null; current_period_end: string | null; cancel_at_period_end: boolean; billing_portal_enabled: boolean };
type AccountUsage = { plan: string; operations_completed: number; words_processed: number; words_per_operation: number; billing_period: string; note: string };
type DocumentVersionItem = { id: string; version_number: number; title: string; content: string; character_count: number; created_at: string };
type BulkBatchResult = { id: string; action: string; status: string; total_files: number; completed_files: number; failed_files: number; progress_percent: number; files: BulkFileResult[] };
type DetectorSummary = { label?: string; ai_probability?: number; human_probability?: number; confidence?: string; explanation?: string; model_version?: string };
function asDetectorSummary(metadata: Record<string, unknown> | null): DetectorSummary | null {
  if (!metadata) return null;
  const candidate = metadata.detection && typeof metadata.detection === "object" ? metadata.detection : metadata;
  if (!candidate || typeof candidate !== "object") return null;
  const value = candidate as Record<string, unknown>;
  if (typeof value.label !== "string" && typeof value.ai_probability !== "number") return null;
  return {
    label: typeof value.label === "string" ? value.label : undefined,
    ai_probability: typeof value.ai_probability === "number" ? value.ai_probability : undefined,
    human_probability: typeof value.human_probability === "number" ? value.human_probability : undefined,
    confidence: typeof value.confidence === "string" ? value.confidence : undefined,
    explanation: typeof value.explanation === "string" ? value.explanation : undefined,
    model_version: typeof value.model_version === "string" ? value.model_version : undefined,
  };
}
function explainBulkFailure(message: string | null): string {
  const value = (message || "").toLowerCase();
  if (value.includes("no selectable text") || value.includes("scanned pdf")) return "This PDF appears to be scanned or image-only. Export it with selectable text, or use OCR before uploading.";
  if (value.includes("unsupported file type")) return "This file format is not supported. Use TXT, DOCX, PDF, RTF or Markdown.";
  if (value.includes("exceeds") && value.includes("character")) return "The extracted document is above CLARA's text-size limit. Split it into smaller documents.";
  if (value.includes("25 mb") || value.includes("200 mb") || value.includes("100-page")) return "The file exceeds a processing limit. Reduce its size or split it into smaller files.";
  if (value.includes("claude api rate limit") || value.includes("quota")) return "The AI provider is temporarily rate-limited. Wait before retrying.";
  if (value.includes("timed out")) return "The AI provider took too long to respond. Retry when the service is stable.";
  if (value.includes("authentication") || value.includes("permission failed")) return "The AI provider rejected the server credentials. Contact support; retrying will not fix this configuration issue.";
  if (value.includes("queue unavailable") || value.includes("worker")) return "The background processing worker is unavailable. The file is retained; retry after the worker is running.";
  if (value.includes("no readable text")) return "No readable text could be extracted. Check the file or convert it to a supported text-based format.";
  return "CLARA could not complete this file. Review the technical detail below; if the cause has been corrected, retry the file.";
}

const MAX_FILES = 100;
const MAX_TOTAL_BYTES = 200 * 1024 * 1024;
const MAX_FILE_BYTES = 25 * 1024 * 1024;
const ACCEPTED = new Set(["txt", "docx", "pdf", "rtf", "md", "zip"]);

export default function Home() {
  const [user, setUser] = useState<ClaraUser | null>(null);
  const [accountUsage, setAccountUsage] = useState<AccountUsage | null>(null);
  const [planCatalog, setPlanCatalog] = useState<PlanCatalog | null>(null);
  const [subscription, setSubscription] = useState<SubscriptionSummary | null>(null);
  const [planDialogOpen, setPlanDialogOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settingsTab, setSettingsTab] = useState<"account" | "preferences" | "usage" | "billing" | "security" | "notifications" | "help" | "legal">("account");
  const [preferences, setPreferences] = useState({ autoSave: true, compactWorkspace: false });
  const [browserNotifications, setBrowserNotifications] = useState(false);
  const [notificationMessage, setNotificationMessage] = useState("");
  const [saveStatus, setSaveStatus] = useState<"idle" | "saving" | "saved" | "error">("idle");
  const [lastSavedAt, setLastSavedAt] = useState<Date | null>(null);
  const [showWelcome, setShowWelcome] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const lastAutosavedSnapshot = useRef("");
  const previousJobStatus = useRef<string | null>(null);
  const [billingBusy, setBillingBusy] = useState(false);
  const [authReady, setAuthReady] = useState(false);
  const [authMode, setAuthMode] = useState<AuthMode>("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [authBusy, setAuthBusy] = useState(false);
  const [authError, setAuthError] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  const [mode, setMode] = useState<WorkspaceMode>("single");
  const [selectedTool, setSelectedTool] = useState<"detect" | "humanize" | "rewrite" | "vocabulary">("detect");
  const [documentName, setDocumentName] = useState("Untitled document");
  const [text, setText] = useState("");
  const [documents, setDocuments] = useState<ClaraDocument[]>([]);
  const [documentsTotal, setDocumentsTotal] = useState(0);
  const [documentsHasMore, setDocumentsHasMore] = useState(false);
  const [loadingMoreDocs, setLoadingMoreDocs] = useState(false);
  const [libraryOpen, setLibraryOpen] = useState(false);
  const [versionHistory, setVersionHistory] = useState<DocumentVersionItem[]>([]);
  const [versionsOpen, setVersionsOpen] = useState(false);
  const [versionsBusy, setVersionsBusy] = useState(false);
  const [documentQuery, setDocumentQuery] = useState("");
  const [renamingDocumentId, setRenamingDocumentId] = useState<string | null>(null);
  const [renameDraft, setRenameDraft] = useState("");
  const [resultNotice, setResultNotice] = useState("");
  const [loadingDocs, setLoadingDocs] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [job, setJob] = useState<ProcessingJob | null>(null);
  const [activeDocumentId, setActiveDocumentId] = useState<string | null>(null);
  const [lastOperation, setLastOperation] = useState<"detect" | "humanize" | "rewrite" | "vocabulary" | null>(null);
  const [files, setFiles] = useState<FileItem[]>([]);
  const [bulkAction, setBulkAction] = useState<"detect" | "humanize" | "both">("detect");
  const [bulkBatch, setBulkBatch] = useState<BulkBatchResult | null>(null);
  const [bulkBusy, setBulkBusy] = useState(false);
  const [selectedBulkIds, setSelectedBulkIds] = useState<string[]>([]);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const folderInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    try {
      const stored = localStorage.getItem("clara_workspace_preferences");
      if (stored) setPreferences((current) => ({ ...current, ...JSON.parse(stored) }));
      setBrowserNotifications(localStorage.getItem("clara_browser_notifications") === "true");
    } catch { /* retain safe defaults */ }
  }, []);

  useEffect(() => {
    try { localStorage.setItem("clara_workspace_preferences", JSON.stringify(preferences)); } catch { /* storage may be unavailable */ }
  }, [preferences]);

  useEffect(() => {
    try { localStorage.setItem("clara_browser_notifications", String(browserNotifications)); } catch { /* storage may be unavailable */ }
  }, [browserNotifications]);

  useEffect(() => {
    if (!user || !authReady) return;
    try { setShowWelcome(localStorage.getItem(`clara_welcome_seen_${user.id}`) !== "true"); } catch { setShowWelcome(false); }
  }, [user, authReady]);

  const dismissWelcome = () => {
    setShowWelcome(false);
    try { if (user) localStorage.setItem(`clara_welcome_seen_${user.id}`, "true"); } catch { /* storage may be unavailable */ }
  };

  const saveDraft = useCallback(async () => {
    if (!user || !text.trim()) return;
    setSaveStatus("saving");
    try {
      if (activeDocumentId) {
        await api(`/api/v1/documents/${activeDocumentId}`, { method: "PATCH", body: { title: documentName.trim() || "Untitled document", content: text } });
      } else {
        const created = await api<ClaraDocument>("/api/v1/documents/", { method: "POST", body: { title: documentName.trim() || "Untitled document", content: text } });
        setActiveDocumentId(created.id);
        setDocuments((items) => [created, ...items.filter((item) => item.id !== created.id)]);
        setDocumentsTotal((total) => total + 1);
      }
      lastAutosavedSnapshot.current = `${documentName}\n${text}`;
      setSaveStatus("saved");
      setLastSavedAt(new Date());
    } catch (error) {
      setSaveStatus("error");
      setNotice(error instanceof Error ? error.message : "Draft could not be saved.");
    }
  }, [user, text, activeDocumentId, documentName]);

  useEffect(() => {
    if (!user || !preferences.autoSave || !text.trim()) return;
    const snapshot = `${documentName}\n${text}`;
    if (snapshot === lastAutosavedSnapshot.current) return;
    setSaveStatus("saving");
    const timer = window.setTimeout(() => { void saveDraft(); }, 1100);
    return () => window.clearTimeout(timer);
  }, [user, preferences.autoSave, text, documentName, saveDraft]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
        event.preventDefault();
        if (text.trim()) void saveDraft();
        return;
      }
      if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
        if (text.trim() && !busy) { event.preventDefault(); void runOperation(selectedTool); }
        return;
      }
      if (event.key === "Escape") {
        setSettingsOpen(false); setPlanDialogOpen(false); setLibraryOpen(false); setVersionsOpen(false); setMobileNavOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [text, saveDraft, busy, selectedTool, runOperation]);

  useEffect(() => {
    const current = job?.status || null;
    if (current && current === "completed" && previousJobStatus.current !== "completed" && browserNotifications && typeof window !== "undefined" && "Notification" in window && Notification.permission === "granted") {
      new Notification("CLARA finished processing", { body: "Your document result is ready in your workspace." });
    }
    previousJobStatus.current = current;
  }, [job?.status, browserNotifications]);

  useEffect(() => {
    let alive = true;
    async function restore() {
      if (!getAccessToken()) { if (alive) setAuthReady(true); return; }
      try { const me = await authApi.me(); if (alive) { setUser(me); void api<PlanCatalog>("/api/v1/auth/plans", { auth: false }).then((plans) => { if (alive) setPlanCatalog(plans); }).catch(() => undefined); void api<SubscriptionSummary>("/api/v1/auth/subscription").then((value) => { if (alive) setSubscription(value); }).catch(() => undefined); void api<AccountUsage>("/api/v1/auth/usage").then((usage) => { if (alive) setAccountUsage(usage); }).catch(() => { if (alive) setAccountUsage(null); }); } }
      catch { clearTokens(); }
      finally { if (alive) setAuthReady(true); }
    }
    void restore();
    return () => { alive = false; };
  }, []);

  const loadDocuments = useCallback(async () => {
    setLoadingDocs(true);
    try { const result = await api<{ items: ClaraDocument[]; total: number }>("/api/v1/documents/?limit=100&offset=0"); setDocuments(result.items); setDocumentsTotal(result.total); setDocumentsHasMore(result.items.length < result.total); }
    catch (error) { setNotice(error instanceof Error ? error.message : "Could not load documents."); }
    finally { setLoadingDocs(false); }
  }, []);

  useEffect(() => { if (user) void loadDocuments(); }, [user, loadDocuments]);

  useEffect(() => {
    if (!libraryOpen) return;
    let active = true;
    const timer = window.setTimeout(async () => {
      setLoadingDocs(true);
      try {
        const query = documentQuery.trim();
        const result = await api<{ items: ClaraDocument[]; total: number }>(`/api/v1/documents/?limit=100&offset=0${query ? `&q=${encodeURIComponent(query)}` : ""}`);
        if (active) { setDocuments(result.items); setDocumentsTotal(result.total); setDocumentsHasMore(result.items.length < result.total); }
      } catch (error) { if (active) setNotice(error instanceof Error ? error.message : "Could not search documents."); }
      finally { if (active) setLoadingDocs(false); }
    }, 250);
    return () => { active = false; window.clearTimeout(timer); };
  }, [documentQuery, libraryOpen]);

  async function loadMoreDocuments() {
    if (loadingMoreDocs || !documentsHasMore) return;
    setLoadingMoreDocs(true);
    try {
      const query = documentQuery.trim();
      const result = await api<{ items: ClaraDocument[]; total: number }>(`/api/v1/documents/?limit=100&offset=${documents.length}${query ? `&q=${encodeURIComponent(query)}` : ""}`);
      setDocuments((items) => [...items, ...result.items]); setDocumentsTotal(result.total); setDocumentsHasMore(documents.length + result.items.length < result.total);
    } catch (error) { setNotice(error instanceof Error ? error.message : "Could not load more documents."); }
    finally { setLoadingMoreDocs(false); }
  }


  useEffect(() => {
    if (!bulkBatch || !["queued", "processing"].includes(bulkBatch.status)) return;
    const timer = window.setTimeout(async () => {
      try { const updated = await api<BulkBatchResult>(`/api/v1/bulk/jobs/${bulkBatch.id}`); setBulkBatch(updated); if (!["queued", "processing"].includes(updated.status)) void api<AccountUsage>("/api/v1/auth/usage").then(setAccountUsage).catch(() => undefined); }
      catch (error) { setNotice(error instanceof Error ? error.message : "Could not refresh bulk progress."); }
    }, 1800);
    return () => window.clearTimeout(timer);
  }, [bulkBatch]);

  useEffect(() => {
    if (!job || !["queued", "processing"].includes(job.status)) return;
    const timer = window.setTimeout(async () => {
      try { const updated = await api<ProcessingJob>(`/api/v1/processing/jobs/${job.id}`); setJob(updated); if (!["queued", "processing"].includes(updated.status)) void api<AccountUsage>("/api/v1/auth/usage").then(setAccountUsage).catch(() => undefined); }
      catch (error) { setNotice(error instanceof Error ? error.message : "Could not refresh processing status."); }
    }, 1800);
    return () => window.clearTimeout(timer);
  }, [job]);

  async function startBulkProcessing() {
    if (!files.length || bulkErrors || bulkBusy) return;
    setBulkBusy(true); setNotice(""); setBulkBatch(null); setSelectedBulkIds([]);
    try {
      const form = new FormData();
      form.append("action", bulkAction);
      form.append("relative_paths", JSON.stringify(files.map((item) => item.path)));
      files.forEach((item) => form.append("files", item.file, item.file.name));
      const result = await uploadFiles<BulkBatchResult>("/api/v1/bulk/jobs", form);
      setBulkBatch(result); setFiles([]);
    } catch (error) { setNotice(error instanceof Error ? error.message : "Could not upload this batch."); }
    finally { setBulkBusy(false); }
  }

  async function retryBulkFile(item: BulkFileResult) {
    if (!bulkBatch || bulkBusy) return;
    setBulkBusy(true); setNotice("");
    try {
      const updated = await api<BulkBatchResult>(`/api/v1/bulk/jobs/${bulkBatch.id}/files/${item.id}/retry`, { method: "POST" });
      setBulkBatch(updated);
    } catch (error) { setNotice(error instanceof Error ? error.message : "Could not retry this file."); }
    finally { setBulkBusy(false); }
  }

  function downloadBulkText(filename: string, content: string) {
    const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a"); anchor.href = url; anchor.download = filename; anchor.click();
    URL.revokeObjectURL(url);
  }

  async function humanizeSelectedBulk() {
    if (!bulkBatch || !selectedBulkIds.length || bulkBusy) return;
    setBulkBusy(true); setNotice("");
    try {
      const result = await api<BulkBatchResult>(`/api/v1/bulk/jobs/${bulkBatch.id}/humanize`, { method: "POST", body: { file_ids: selectedBulkIds } });
      setBulkBatch(result); setSelectedBulkIds([]);
    } catch (error) { setNotice(error instanceof Error ? error.message : "Could not start humanization."); }
    finally { setBulkBusy(false); }
  }

  async function submitAuth(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setAuthError(""); setAuthBusy(true);
    try {
      const result = authMode === "login" ? await authApi.login(email.trim(), password) : await authApi.register(email.trim(), password, displayName.trim());
      saveTokens(result); setUser(result.user); setPassword(""); void api<PlanCatalog>("/api/v1/auth/plans", { auth: false }).then(setPlanCatalog).catch(() => undefined); void api<SubscriptionSummary>("/api/v1/auth/subscription").then(setSubscription).catch(() => undefined); void api<AccountUsage>("/api/v1/auth/usage").then(setAccountUsage).catch(() => setAccountUsage(null));
    } catch (error) { setAuthError(error instanceof Error ? error.message : "Authentication failed."); }
    finally { setAuthBusy(false); }
  }

  async function startBillingCheckout(interval: "monthly" | "annual", plan: "pro" | "plus" = "pro") {
    setBillingBusy(true); setNotice("");
    try { const result = await api<{ checkout_url: string }>("/api/v1/auth/billing/checkout", { method: "POST", body: { interval, plan } }); window.location.assign(result.checkout_url); }
    catch (error) { setNotice(error instanceof Error ? error.message : "Could not start checkout."); }
    finally { setBillingBusy(false); }
  }

  async function openBillingPortal() {
    setBillingBusy(true); setNotice("");
    try { const result = await api<{ portal_url: string }>("/api/v1/auth/billing/portal", { method: "POST" }); window.location.assign(result.portal_url); }
    catch (error) { setNotice(error instanceof Error ? error.message : "Could not open subscription management."); }
    finally { setBillingBusy(false); }
  }

  async function signOut() {
    try { await authApi.logout(); } catch { /* Clear local session even if the API is unreachable. */ }
    clearTokens(); setUser(null); setAccountUsage(null); setSubscription(null); setPlanCatalog(null); setPlanDialogOpen(false); setDocuments([]); setDocumentsTotal(0); setJob(null); setText(""); setNotice("");
  }

  async function runOperation(operation: "detect" | "humanize" | "rewrite" | "vocabulary") {
    if (!text.trim()) return;
    if (wordCount > wordLimit) { setNotice(`Your ${user?.plan === "plus" ? "Plus" : user?.plan === "pro" ? "Pro" : "Free"} plan allows ${wordLimit.toLocaleString()} words per operation. This text contains ${wordCount.toLocaleString()} words.`); return; }
    setBusy(true); setNotice(""); setResultNotice(""); setJob(null); setLastOperation(operation);
    try {
      let documentId = activeDocumentId;
      if (documentId) {
        await api(`/api/v1/documents/${documentId}`, { method: "PATCH", body: { title: documentName.trim() || "Untitled document", content: text } });
      } else {
        const created = await api<ClaraDocument>("/api/v1/documents/", { method: "POST", body: { title: documentName.trim() || "Untitled document", content: text } });
        documentId = created.id; setActiveDocumentId(created.id);
      }
      lastAutosavedSnapshot.current = `${documentName}\n${text}`; setSaveStatus("saved"); setLastSavedAt(new Date());
      const createdJob = await api<ProcessingJob>("/api/v1/processing/jobs/", { method: "POST", body: { feature: operation === "detect" ? "ai_detector" : operation === "humanize" ? "ai_remover" : operation === "vocabulary" ? "vocabulary_enhance" : "human_language_rewrite", document_id: documentId, input_text: text } });
      setJob(createdJob); void loadDocuments();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Could not start processing."); }
    finally { setBusy(false); }
  }

  async function openDocument(document: ClaraDocument) {
    try {
      const full = await api<ClaraDocument>(`/api/v1/documents/${document.id}`);
      lastAutosavedSnapshot.current = `${full.title}\n${full.current_text || ""}`; setSaveStatus("saved"); setLastSavedAt(new Date()); setActiveDocumentId(full.id); setDocumentName(full.title); setText(full.current_text || ""); setJob(null); setLastOperation(null); setNotice(""); setLibraryOpen(false); setMode("single");
    } catch (error) { setNotice(error instanceof Error ? error.message : "Could not open document."); }
  }

  async function openVersionHistory() {
    if (!activeDocumentId) { setNotice("Save this document before opening version history."); return; }
    setVersionsBusy(true);
    try { setVersionHistory(await api<DocumentVersionItem[]>(`/api/v1/documents/${activeDocumentId}/versions`)); setVersionsOpen(true); }
    catch (error) { setNotice(error instanceof Error ? error.message : "Could not load version history."); }
    finally { setVersionsBusy(false); }
  }

  async function restoreVersion(version: DocumentVersionItem) {
    if (!activeDocumentId) return;
    if (!window.confirm(`Restore version ${version.version_number}? Your current content will be preserved as a new version.`)) return;
    setVersionsBusy(true);
    try {
      const updated = await api<ClaraDocument>(`/api/v1/documents/${activeDocumentId}/versions/${version.version_number}/restore`, { method: "POST" });
      setDocumentName(updated.title); setText(updated.current_text || ""); setVersionsOpen(false);
      setVersionHistory(await api<DocumentVersionItem[]>(`/api/v1/documents/${activeDocumentId}/versions`));
      setDocuments((items) => items.map((item) => item.id === updated.id ? { ...item, ...updated } : item));
      setNotice(`Restored version ${version.version_number}. Your previous content remains in history.`);
    } catch (error) { setNotice(error instanceof Error ? error.message : "Could not restore this version."); }
    finally { setVersionsBusy(false); }
  }

  async function renameDocument(document: ClaraDocument) {
    const nextTitle = renameDraft.trim();
    if (!nextTitle || nextTitle === document.title) { setRenamingDocumentId(null); setRenameDraft(""); return; }
    try {
      const updated = await api<ClaraDocument>(`/api/v1/documents/${document.id}`, { method: "PATCH", body: { title: nextTitle } });
      setDocuments((items) => items.map((item) => item.id === document.id ? { ...item, ...updated } : item));
      if (activeDocumentId === document.id) setDocumentName(updated.title);
      setRenamingDocumentId(null); setRenameDraft("");
    } catch (error) { setNotice(error instanceof Error ? error.message : "Could not rename document."); }
  }

  async function copyResult() {
    if (!output) return;
    try { await navigator.clipboard.writeText(output); setResultNotice("Copied to clipboard."); }
    catch { setResultNotice("Clipboard access is unavailable in this browser."); }
  }

  function downloadResult() {
    if (!output) return;
    const blob = new Blob([output], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url; anchor.download = `${(documentName || "clara-result").replace(/[^a-z0-9-_]+/gi, "-").replace(/^-|-$/g, "") || "clara-result"}.txt`;
    anchor.click(); URL.revokeObjectURL(url);
  }

  async function deleteDocument(id: string) {
    if (!window.confirm("Delete this document and its saved versions? This cannot be undone.")) return;
    try { await api(`/api/v1/documents/${id}`, { method: "DELETE" }); setDocuments((items) => items.filter((item) => item.id !== id));  setDocumentsTotal((total) => Math.max(0, total - 1)); if (activeDocumentId === id) { setActiveDocumentId(null); setText(""); setDocumentName("Untitled document"); } }
    catch (error) { setNotice(error instanceof Error ? error.message : "Could not delete document."); }
  }

  function addFiles(event: ChangeEvent<HTMLInputElement>) {
    const selected = Array.from(event.target.files || []);
    const mapped = selected.map((file) => ({ file, path: (file as File & { webkitRelativePath?: string }).webkitRelativePath || file.name }));
    setFiles((current) => {
      const combined = [...current, ...mapped];
      const unique = new Map<string, FileItem>();
      combined.forEach((item) => unique.set(`${item.path}:${item.file.size}:${item.file.lastModified}`, item));
      return Array.from(unique.values());
    });
    event.target.value = "";
  }

  const wordLimit = user?.plan === "plus"
    ? (accountUsage?.words_per_operation || planCatalog?.plans.find((plan) => plan.id === "plus")?.words_per_operation || 700)
    : user?.plan === "pro" ? 5000 : 700;
  const wordCount = useMemo(() => text.trim() ? text.trim().split(/\s+/).length : 0, [text]);

  const fileStats = useMemo(() => ({
    count: files.length,
    bytes: files.reduce((sum, item) => sum + item.file.size, 0),
    unsupported: files.filter(({ file }) => !ACCEPTED.has(file.name.split(".").pop()?.toLowerCase() || "")),
    oversized: files.filter(({ file }) => file.size > MAX_FILE_BYTES),
  }), [files]);
  const bulkErrors = fileStats.count > MAX_FILES || fileStats.bytes > MAX_TOTAL_BYTES || fileStats.unsupported.length > 0 || fileStats.oversized.length > 0;

  if (!authReady) return <main className="auth-screen"><div className="auth-card"><span className="wordmark">CLARA<span className="wordmark-period">.</span></span><p className="auth-subtitle">Preparing your workspace…</p></div></main>;
  if (!user) return <main className="auth-screen"><section className="auth-card">
    <Link className="wordmark auth-wordmark" href="/">CLARA<span className="wordmark-period">.</span></Link>
    <p className="eyebrow">WORDS, REIMAGINED</p><h1>{authMode === "login" ? "Welcome back." : "Create your account."}</h1>
    <p className="auth-subtitle">{authMode === "login" ? "Sign in to continue to your writing workspace." : "Create a CLARA account to save and manage your work."}</p>
    <form onSubmit={submitAuth} className="auth-form">
      {authMode === "register" && <label className="auth-field"><span>YOUR NAME</span><input value={displayName} onChange={(e) => setDisplayName(e.target.value)} autoComplete="name" maxLength={120} required placeholder="Your name" /></label>}
      <label className="auth-field"><span>EMAIL ADDRESS</span><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required placeholder="you@example.com" /></label>
      <label className="auth-field"><span>PASSWORD</span><div className="password-wrap"><input type={showPassword ? "text" : "password"} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete={authMode === "login" ? "current-password" : "new-password"} minLength={authMode === "register" ? 12 : 1} maxLength={128} required placeholder={authMode === "register" ? "At least 12 characters" : "Your password"} /><button type="button" onClick={() => setShowPassword((v) => !v)} aria-label={showPassword ? "Hide password" : "Show password"}>{showPassword ? "Hide" : "Show"}</button></div></label>
      {authError && <p className="form-error" role="alert">{authError}</p>}
      <button className="button button-primary auth-submit" type="submit" disabled={authBusy}>{authBusy ? "Please wait…" : authMode === "login" ? "Sign in" : "Create account"}<Icon name="arrow-right" /></button>
    </form>
    <p className="auth-switch">{authMode === "login" ? "New to CLARA?" : "Already have an account?"} <button type="button" onClick={() => { setAuthMode(authMode === "login" ? "register" : "login"); setAuthError(""); }}> {authMode === "login" ? "Create an account" : "Sign in"}</button></p>
    <p className="auth-footnote">Your account is managed by the CLARA API. Registration requires a password of at least 12 characters.</p>
  </section></main>;

  const pending = !!job && ["queued", "processing"].includes(job.status);
  const output = job?.output_text || "";
  const detectorReport = job?.result_metadata && typeof job.result_metadata === "object" ? job.result_metadata as Record<string, unknown> : null;
  const probability = (value: unknown) => typeof value === "number" && Number.isFinite(value) ? `${Math.round(Math.max(0, Math.min(1, value)) * 100)}%` : "—";
  const probabilityWidth = (value: unknown) => typeof value === "number" && Number.isFinite(value) ? `${Math.max(0, Math.min(1, value)) * 100}%` : "0%";
  const filteredDocuments = documents.filter((doc) => { const query = documentQuery.trim().toLowerCase(); return !query || doc.title.toLowerCase().includes(query) || (doc.current_text || "").toLowerCase().includes(query); });

  return <main className={`app-frame clara-workspace${preferences.compactWorkspace ? " compact-workspace" : ""}${mobileNavOpen ? " mobile-nav-open" : ""}`}>
    <aside className="sidebar">
      <Link className="wordmark" href="/" aria-label="CLARA home">CLARA<span className="wordmark-period">.</span></Link>
      <div className="workspace-switch"><span className="workspace-avatar">C</span><span><strong>Personal workspace</strong><small>Private workspace</small></span><Icon name="chevrons-up-down" /></div>
      <div className="nav-group"><p className="nav-label">WORKSPACE</p><button className="nav-item active" type="button"><Icon name="scan-text"/>AI workspace</button><button className="nav-item" type="button" onClick={() => { setLibraryOpen(true); setMobileNavOpen(false); }}><Icon name="files"/>Documents</button></div>
      <div className="sidebar-note"><span className="sidebar-note-mark">01</span><div><strong>One clear workflow</strong><p>Understand your writing. Improve it when you choose.</p></div></div>
      <div className="sidebar-bottom"><button className="sidebar-settings-button" type="button" onClick={() => setSettingsOpen(true)}><Icon name="settings-2"/><span>Settings</span><Icon name="chevron-right"/></button><div className="user-row"><span className="user-avatar">{(user.display_name || user.email).slice(0,1).toUpperCase()}</span><span><strong>{user.display_name || "Your account"}</strong><small>{user.email} · {(user.plan || "free").toUpperCase()}</small></span><button className="text-button signout" onClick={signOut}>Sign out</button></div></div>
    </aside>
    {mobileNavOpen && <button className="mobile-nav-backdrop" type="button" aria-label="Close navigation" onClick={() => setMobileNavOpen(false)} />}

    <section className="main-column">
      <header className="topbar"><div className="breadcrumbs"><button className="mobile-nav-trigger" type="button" aria-label="Open navigation" onClick={() => setMobileNavOpen((open) => !open)}><Icon name="menu"/></button><span>Workspace</span><Icon name="chevron-right"/><strong>{mode === "single" ? "AI workspace" : "Bulk processing"}</strong></div><span className={`save-indicator save-${saveStatus}`} aria-live="polite">{saveStatus==="saving"?"Saving…":saveStatus==="error"?"Save failed":saveStatus==="saved"?`Saved${lastSavedAt?` · ${lastSavedAt.toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"})}`:""}`:"Draft not saved yet"}</span><div className="topbar-actions"><button className="mobile-library-trigger" type="button" onClick={() => { setLibraryOpen(true); setMobileNavOpen(false); }}>Documents</button><button className="mobile-settings-trigger" type="button" onClick={() => { setSettingsOpen(true); setMobileNavOpen(false); }}>Settings</button><button className="mobile-signout-trigger" type="button" onClick={() => void signOut()}>Sign out</button><span className="connection-state"><i/>Signed in</span><span className="avatar-button" aria-label={`Signed in as ${user.email}`} title={user.email}>{(user.display_name || user.email).slice(0,1).toUpperCase()}</span></div></header>
      <div className="page-content unified-content">
        {showWelcome && <section className="welcome-card" aria-label="Welcome to CLARA"><div><span className="welcome-kicker">YOUR WORKSPACE IS READY</span><h2>Welcome to CLARA, {user.display_name || "writer"}.</h2><p>Start with a document, choose one of the four tools, and your drafts will be saved automatically when auto-save is enabled.</p><div className="welcome-steps"><span><b>01</b> Add your text</span><span><b>02</b> Choose a tool</span><span><b>03</b> Review your result</span></div></div><button className="icon-button" type="button" onClick={dismissWelcome} aria-label="Dismiss welcome message"><Icon name="x"/></button></section>}
        <section className="workspace-overview" aria-label="Workspace overview">
          <div className="overview-copy"><p className="eyebrow">YOUR PRIVATE WRITING STUDIO</p><h1>Good writing starts with <span>clarity.</span></h1><p>Choose a tool, work with your text, and keep every result organised in one place.</p></div>
          <div className="overview-stats">
            <article className="overview-stat"><span className="stat-label">CURRENT PLAN</span><strong>{(user.plan || "free").toUpperCase()}</strong><small>{user.plan === "plus" ? "Full Plus workspace" : user.plan === "pro" ? "Full Pro workspace" : "Free workspace"}</small><button className="text-button" type="button" onClick={() => setPlanDialogOpen(true)}>Manage plan</button></article>
            <article className="overview-stat"><span className="stat-label">WORDS / OPERATION</span><strong>{wordLimit.toLocaleString()}</strong><small>Maximum input words</small></article><article className="overview-stat"><span className="stat-label">THIS MONTH</span><strong>{accountUsage ? accountUsage.words_processed.toLocaleString() : "—"}</strong><small>{accountUsage ? `${accountUsage.operations_completed} completed operations · usage estimate` : "Usage unavailable"}</small></article>
            <article className="overview-stat"><span className="stat-label">SAVED DOCUMENTS</span><strong>{documentsTotal.toLocaleString()}</strong><small>In your private library</small></article>
          </div>
        </section>
        <div className="workspace-heading"><div><p className="eyebrow">CLARA / WRITING INTELLIGENCE</p><h1>Your workspace</h1><p className="intro-copy">Your tools, documents and writing workflow.</p></div><button className="button button-secondary" type="button" onClick={() => setLibraryOpen(true)}><Icon name="folder-open"/> Documents</button></div>

        <section className="tool-launcher" aria-label="Choose a writing tool">
          <button type="button" className={`tool-launch-card ${selectedTool === "detect" ? "is-selected" : ""}`} aria-pressed={selectedTool === "detect"} onClick={() => setSelectedTool("detect")}><span className="tool-launch-icon"><Icon name="scan-search"/></span><span className="tool-launch-copy"><strong>AI Detector</strong><small>Review writing-pattern signals</small></span><Icon name="arrow-up-right" /></button>
          <button type="button" className={`tool-launch-card ${selectedTool === "humanize" ? "is-selected" : ""}`} aria-pressed={selectedTool === "humanize"} onClick={() => setSelectedTool("humanize")}><span className="tool-launch-icon"><Icon name="wand-sparkles"/></span><span className="tool-launch-copy"><strong>AI Humanizer</strong><small>Make your writing sound natural</small></span><Icon name="arrow-up-right" /></button>
          <button type="button" className={`tool-launch-card ${selectedTool === "rewrite" ? "is-selected" : ""}`} aria-pressed={selectedTool === "rewrite"} onClick={() => setSelectedTool("rewrite")}><span className="tool-launch-icon"><Icon name="text-search"/></span><span className="tool-launch-copy"><strong>Human Rewrite</strong><small>Improve clarity and expression</small></span><Icon name="arrow-up-right" /></button>
          <button type="button" className={`tool-launch-card ${selectedTool === "vocabulary" ? "is-selected" : ""}`} aria-pressed={selectedTool === "vocabulary"} onClick={() => setSelectedTool("vocabulary")}><span className="tool-launch-icon"><Icon name="book-open"/></span><span className="tool-launch-copy"><strong>Vocabulary Enhancement</strong><small>Improve precision and word choice</small></span><Icon name="arrow-up-right"/></button>
        </section>
        <div className="mode-switch" role="tablist" aria-label="Workspace mode">
          <button type="button" role="tab" aria-selected={mode === "single"} className={mode === "single" ? "mode-tab active" : "mode-tab"} onClick={() => setMode("single")}><Icon name="file-text"/><span><strong>Single document</strong><small>Work with one piece of writing</small></span></button>
          <button type="button" role="tab" aria-selected={mode === "bulk"} className={mode === "bulk" ? "mode-tab active" : "mode-tab"} disabled={user?.plan !== "pro" && user?.plan !== "plus"} onClick={() => { if (user?.plan === "pro" || user?.plan === "plus") setMode("bulk"); }}><Icon name="folders"/><span><strong>Bulk processing</strong><small>Review a collection of files</small></span><span className="mode-new">{user?.plan === "plus" ? "PLUS" : user?.plan === "pro" ? "PRO" : "PAID ONLY"}</span></button>
        </div>

        {mode === "single" ? <section className="single-workspace">
          <div className="workbench-topline"><div><span className="step-marker">01</span><div><h2>{selectedTool === "detect" ? "AI detection" : selectedTool === "humanize" ? "AI humanizer" : selectedTool === "vocabulary" ? "Vocabulary enhancement" : "Human language rewrite"}</h2><p>{selectedTool === "detect" ? "Understand writing-pattern signals before making changes." : selectedTool === "humanize" ? "Create a more natural version while keeping your original text." : selectedTool === "vocabulary" ? "Strengthen word choice and precision without changing your meaning." : "Improve clarity, flow and expression without losing your meaning."}</p></div></div><span className="privacy-label"><Icon name="lock"/> PRIVATE WORKSPACE</span></div>
          <div className="single-grid">
            <section className="source-card">
              <div className="card-heading"><div><span className="micro-label">SOURCE</span><h3>Your writing</h3></div><span className="card-index">01 / INPUT</span></div>
              <label className="document-name-label" htmlFor="doc-name">DOCUMENT NAME</label><input id="doc-name" className="document-input" value={documentName} onChange={(e) => setDocumentName(e.target.value)} maxLength={240}/>
              <div className="source-divider"/>
              <div className="editor-label-row"><label className="micro-label" htmlFor="source-text">PASTE OR WRITE TEXT</label><div className="editor-tools"><button className="text-button" type="button" onClick={() => void openVersionHistory()} disabled={!activeDocumentId || versionsBusy}>{versionsBusy ? "Loading…" : "Version history"}</button><button className="text-button" type="button" onClick={() => { setText(""); setJob(null); setLastOperation(null); setActiveDocumentId(null); }} disabled={!text}>Clear</button></div></div>
              <textarea id="source-text" className="source-editor" value={text} onChange={(e) => { setText(e.target.value); setJob(null); setLastOperation(null); setNotice(""); }} maxLength={200000} placeholder="Paste your writing here. For the most useful assessment, include a complete passage rather than a single sentence." />
              <div className="editor-meta"><span>{text.length.toLocaleString()} characters</span><span>{wordCount.toLocaleString()} / {wordLimit.toLocaleString()} words per operation</span></div>
              <div className="source-actions"><div className="source-action-buttons"><button className="button button-primary detect-button" type="button" disabled={!text.trim() || busy || pending || wordCount > wordLimit} onClick={() => void runOperation(selectedTool)}>{busy ? "Starting…" : pending ? "Processing…" : selectedTool === "detect" ? "Analyse writing" : selectedTool === "humanize" ? "Humanize writing" : selectedTool === "vocabulary" ? "Enhance vocabulary" : "Rewrite text"}<Icon name="arrow-right"/></button><button className="button button-secondary" type="button" disabled={!text.trim() || busy || pending || wordCount > wordLimit} onClick={() => { setText(""); setJob(null); setLastOperation(null); setActiveDocumentId(null); }}>Start fresh</button></div><span className="action-hint">Detection is an estimate, not proof of authorship.</span></div>
              {notice && <p className="inline-notice" role="alert">{notice}</p>}
            </section>

            <aside className="analysis-card">
              <div className="card-heading"><div><span className="micro-label">YOUR RESULT</span><h3>{lastOperation === "detect" || !lastOperation ? "Analysis & insights" : lastOperation === "rewrite" ? "Your rewritten text" : "Your humanized text"}</h3></div><span className="card-index">02 / OUTPUT</span></div>
              {!job ? <div className="analysis-empty"><div className="empty-glyph"><Icon name="scan-search"/></div><h4>Your report starts here.</h4><p>Run detection to review writing-pattern indicators and the passages that may need a closer look.</p><div className="empty-rule"/><span>AWAITING SOURCE TEXT</span></div> : pending ? <div className="analysis-state"><div className="analysis-spinner"/><span className="micro-label">{job.status.toUpperCase()}</span><h4>{lastOperation === "detect" ? "Examining your writing." : lastOperation === "rewrite" ? "Rewriting in human language." : lastOperation === "vocabulary" ? "Enhancing vocabulary." : "Improving your writing."}</h4><p>CLARA is processing your request. This panel will update when the result is ready.</p></div> : job.status === "completed" ? <div className="analysis-complete"><span className="status-line"><i/> PROCESSING COMPLETE</span><h4>{lastOperation === "detect" ? "Assessment received" : lastOperation === "rewrite" ? "Your human-language rewrite" : lastOperation === "vocabulary" ? "Your enhanced vocabulary" : "Your humanized text"}</h4>{lastOperation === "detect" ? <><p className="report-caveat">Signals are uncalibrated language-pattern estimates, not probabilities or proof of authorship. Review the writing in context before drawing conclusions.</p>{detectorReport ? <div className="detector-report"><div className="detector-verdict"><span>ASSESSMENT</span><strong>{typeof detectorReport.label === "string" ? detectorReport.label.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase()) : "Pattern assessment"}</strong><small>Confidence: {typeof detectorReport.confidence === "string" ? detectorReport.confidence : "Not provided"}</small></div><div className="probability-grid"><div><span>AI-pattern signal</span><strong>{probability(detectorReport.ai_probability)}</strong><div className="probability-track"><i style={{ width: probabilityWidth(detectorReport.ai_probability) }}/></div></div><div><span>Human-pattern signal</span><strong>{probability(detectorReport.human_probability)}</strong><div className="probability-track human"><i style={{ width: probabilityWidth(detectorReport.human_probability) }}/></div></div></div>{typeof detectorReport.explanation === "string" && detectorReport.explanation && <div className="detector-explanation"><strong>What this means</strong><p>{detectorReport.explanation}</p></div>}<p className="detector-version">Model version: {typeof detectorReport.model_version === "string" ? detectorReport.model_version : "Not specified"}</p></div> : <p className="report-caveat">The analysis did not return a structured report.</p>}</> : <><div className="result-output">{output || "The job completed without a text output."}</div>{job.result_metadata && typeof job.result_metadata === "object" && "preservation_review" in job.result_metadata && (() => { const review = (job.result_metadata as Record<string, unknown>).preservation_review as Record<string, unknown> | undefined; if (!review) return null; const needsReview = review.review_required !== false || review.meaning_status !== "preserved" || review.factual_status !== "consistent"; return <section className={`preservation-review ${needsReview ? "needs-review" : "review-passed"}`}><strong>{needsReview ? "Review the revised text" : "Automated review found no material change signals"}</strong><p>Meaning: {String(review.meaning_status || "uncertain").replaceAll("_", " ")} · Factual consistency: {String(review.factual_status || "uncertain").replaceAll("_", " ")}</p>{typeof review.notes === "string" && <p>{review.notes}</p>}{Array.isArray(review.changed_facts) && review.changed_facts.length > 0 && <ul>{review.changed_facts.map((item, index) => <li key={index}>{String(item)}</li>)}</ul>}{Array.isArray(review.deterministic_warnings) && review.deterministic_warnings.length > 0 && <ul>{review.deterministic_warnings.map((item, index) => <li key={`warning-${index}`}>{String(item)}</li>)}</ul>}<small>{review.coverage === "partial" ? "Only the first portion was checked because the document is long. " : ""}Advisory second-pass AI review, not a guarantee. Always check important facts against your source.</small></section>; })()}{output && <div className="result-buttons"><button className="button button-secondary" type="button" onClick={() => void copyResult()}><Icon name="copy"/> Copy result</button><button className="button button-secondary" type="button" onClick={downloadResult}><Icon name="download"/> Download .txt</button></div>}{resultNotice && <p className="result-feedback" role="status">{resultNotice}</p>}</>}{lastOperation === "detect" && <div className="humanize-next"><div><strong>Want to improve the writing?</strong><p>Review a rewritten version while keeping your original text.</p></div><button className="button button-primary" type="button" disabled={!text.trim() || busy} onClick={() => void runOperation("humanize")}>Humanize text<Icon name="arrow-right"/></button></div>}{lastOperation !== "detect" && lastOperation !== null && <div className="result-buttons"><button className="button button-secondary" type="button" onClick={() => { if (output) { setText(output); setJob(null); setLastOperation(null); setResultNotice(""); } }}>Use revised text</button><button className="button button-secondary" type="button" onClick={() => void runOperation("detect")}>Run detection again</button></div>}</div> : <div className="analysis-state"><span className="micro-label">PROCESSING FAILED</span><h4>We couldn&apos;t complete this request.</h4><p>{job.error_message || "Please try again."}</p><button className="button button-secondary" onClick={() => setJob(null)}>Try again</button></div>}
            </aside>
          </div>
          <div className="workspace-footnote"><span>CLARA DOES NOT CLAIM CERTAINTY ABOUT AUTHorship.</span><span>WORDS, REIMAGINED.</span></div>
        </section> : <section className="bulk-workspace">
          <div className="workbench-topline"><div><span className="step-marker">02</span><div><h2>Bulk processing</h2><p>Prepare a group of documents for review and processing.</p></div></div><span className="privacy-label"><Icon name="shield-check"/> FILES STAY UNDER YOUR CONTROL</span></div>
          <div className="bulk-layout">
            <section className="bulk-main-card">
              <div className="card-heading"><div><span className="micro-label">COLLECTION</span><h3>Add documents or a folder</h3></div><span className="card-index">01 / UPLOAD</span></div>
              <div className="upload-zone" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); const dropped = Array.from(e.dataTransfer.files).map((file) => ({ file, path: file.name })); setFiles((current) => [...current, ...dropped]); }}>
                <div className="upload-icon"><Icon name="folder-up"/></div><h4>Bring your documents together.</h4><p>Choose individual files, select a folder, or add a ZIP archive.</p>
                <div className="upload-actions"><button className="button button-primary" type="button" onClick={() => fileInputRef.current?.click()}><Icon name="file-plus"/> Choose files</button><button className="button button-secondary" type="button" onClick={() => folderInputRef.current?.click()}><Icon name="folder"/> Choose folder</button></div>
                <input ref={fileInputRef} type="file" multiple accept=".txt,.docx,.pdf,.rtf,.md,.zip" hidden onChange={addFiles}/>
                <input ref={folderInputRef} type="file" multiple hidden {...({ webkitdirectory: "", directory: "" } as InputHTMLAttributes<HTMLInputElement>)} onChange={addFiles}/>
                <span className="upload-spec">TXT · DOCX · PDF · RTF · MD · ZIP</span>
              </div>
              <div className="bulk-limits"><span><Icon name="file-check"/> Up to {MAX_FILES} files</span><span><Icon name="hard-drive"/> 25 MB per file</span><span><Icon name="database"/> 5,000 combined extracted words</span></div>
              {files.length > 0 && <div className="selected-files"><div className="selected-files-heading"><div><strong>{fileStats.count} selected {fileStats.count === 1 ? "file" : "files"}</strong><small>{(fileStats.bytes / (1024 * 1024)).toFixed(1)} MB total</small></div><button className="text-button" type="button" onClick={() => setFiles([])}>Remove all</button></div><div className="file-list">{files.map(({ file, path }, index) => <div className="file-row" key={`${path}:${file.lastModified}:${index}`}><Icon name="file-text"/><span><strong>{path}</strong><small>{(file.size / 1024).toFixed(0)} KB</small></span><button className="icon-button" type="button" aria-label={`Remove ${path}`} onClick={() => setFiles((current) => current.filter((_, i) => i !== index))}><Icon name="x"/></button></div>)}</div></div>}
              {bulkErrors && <div className="bulk-warning" role="alert">{fileStats.count > MAX_FILES ? `The batch exceeds the ${MAX_FILES}-file limit. ` : ""}{fileStats.bytes > MAX_TOTAL_BYTES ? "The batch exceeds 200 MB. " : ""}{fileStats.unsupported.length ? `${fileStats.unsupported.length} unsupported file(s). ` : ""}{fileStats.oversized.length ? `${fileStats.oversized.length} file(s) exceed 25 MB. ` : ""}Remove or replace the affected files to continue.</div>}
            </section>
            <aside className="bulk-options-card"><div className="card-heading"><div><span className="micro-label">PROCESSING</span><h3>Choose an operation</h3></div><span className="card-index">02 / ACTION</span></div>
              <div className="operation-options">
                <button type="button" className={`operation-option ${bulkAction === "detect" ? "selected" : ""}`} onClick={() => setBulkAction("detect")}><span className="operation-radio"/><span><strong>Detect AI patterns</strong><small>Create a report for every document.</small></span><Icon name="scan-search"/></button>
                <button type="button" className={`operation-option ${bulkAction === "humanize" ? "selected" : ""}`} onClick={() => setBulkAction("humanize")}><span className="operation-radio"/><span><strong>Humanize documents</strong><small>Rewrite selected content directly.</small></span><Icon name="wand-sparkles"/></button>
                <button type="button" className={`operation-option ${bulkAction === "both" ? "selected" : ""}`} onClick={() => setBulkAction("both")}><span className="operation-radio"/><span><strong>Detect, then choose</strong><small>Review reports before selecting files to humanize.</small></span><Icon name="workflow"/></button>
              </div>
              <div className="bulk-privacy"><Icon name="info"/><p>Files are uploaded to your authenticated CLARA workspace. Each file receives its own status and result. Scanned PDFs without selectable text will be reported as unsupported until OCR is added.</p></div>
              <button className="button button-primary bulk-start" type="button" disabled={!files.length || bulkErrors || bulkBusy} onClick={() => void startBulkProcessing()}>{bulkBusy ? "Uploading and queueing…" : "Upload and start processing"}<Icon name="arrow-right"/></button>
              <p className="bulk-smallprint">Pro only · 5,000 combined extracted words per batch. File-size safeguards also apply. The server checks extracted text before queueing.</p>
              {notice && <p className="inline-notice" role="alert">{notice}</p>}
            </aside>
          </div>
          {bulkBatch && <section className="bulk-results-card">
            <div className="card-heading"><div><span className="micro-label">BATCH {bulkBatch.id.slice(0,8).toUpperCase()}</span><h3>Processing results</h3></div><strong>{bulkBatch.progress_percent}%</strong></div>
            <div className="bulk-progress-track"><span style={{ width: `${bulkBatch.progress_percent}%` }}/></div>
            <p className="bulk-progress-copy">{bulkBatch.completed_files} completed · {bulkBatch.failed_files} failed · {bulkBatch.total_files} total · {bulkBatch.status.replaceAll("_", " ")}</p>
            <div className="bulk-result-list">{bulkBatch.files.map((item) => <div className="bulk-result-row" key={item.id}>
              <label className="bulk-result-select"><input type="checkbox" checked={selectedBulkIds.includes(item.id)} disabled={item.status !== "completed" || !item.document_id} onChange={(event) => setSelectedBulkIds((current) => event.target.checked ? [...current,item.id] : current.filter((id) => id !== item.id))}/><span><strong>{item.relative_path}</strong><small>{item.extracted_characters ? `${item.extracted_characters.toLocaleString()} characters` : item.status} · {item.status}</small></span></label>
              <span className={`bulk-file-status ${item.status}`}>{item.status}</span>
              {item.error_message && <div className="bulk-file-error-panel"><strong>{explainBulkFailure(item.error_message)}</strong><p className="bulk-file-error">{item.error_message}</p>{item.status === "failed" && <><small>Retry attempts: {item.retry_count}/3</small><button className="text-button" type="button" disabled={bulkBusy || item.retry_count >= 3} onClick={() => void retryBulkFile(item)}>{item.retry_count >= 3 ? "Retry limit reached" : "Retry this file"}</button></>}</div>}
              {item.result_metadata && <details className="bulk-file-detail"><summary>View assessment report</summary>{(() => { const report = asDetectorSummary(item.result_metadata); return report ? <div className="bulk-detector-summary"><div><span>ASSESSMENT</span><strong>{report.label ? report.label.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase()) : "Pattern assessment"}</strong><small>Confidence: {report.confidence || "Not provided"}</small></div><div className="bulk-detector-scores"><span>AI-pattern signal <strong>{typeof report.ai_probability === "number" ? probability(report.ai_probability) : "—"}</strong></span><span>Human-pattern signal <strong>{typeof report.human_probability === "number" ? probability(report.human_probability) : "—"}</strong></span></div>{report.explanation && <p>{report.explanation}</p>}<small>Estimates only, not proof of authorship. {report.model_version ? `Model: ${report.model_version}` : ""}</small><button className="text-button" type="button" onClick={() => downloadBulkText(`${item.original_name.replace(/\.[^.]+$/, "")}-assessment.json`, JSON.stringify(item.result_metadata?.detection || item.result_metadata, null, 2))}>Download assessment JSON</button></div> : <p>Structured assessment details are not available for this file.</p>; })()}</details>}
              {item.result_text && <details className="bulk-file-detail"><summary>Preview result</summary><pre>{item.result_text}</pre><button className="text-button" type="button" onClick={() => downloadBulkText(`${item.original_name.replace(/\.[^.]+$/, "")}-clara-result.txt`, item.result_text || "")}>Download this result</button></details>}{item.result_metadata && typeof item.result_metadata === "object" && "humanization" in item.result_metadata && (() => { const humanization = item.result_metadata.humanization as Record<string, unknown> | null; const review = humanization?.preservation_review as Record<string, unknown> | undefined; if (!review) return null; return <details className="bulk-file-detail"><summary>Meaning and factual review</summary><strong>{String(review.meaning_status || "uncertain").replaceAll("_", " ")} · {String(review.factual_status || "uncertain").replaceAll("_", " ")}</strong>{typeof review.notes === "string" && <p>{review.notes}</p>}{Array.isArray(review.deterministic_warnings) && review.deterministic_warnings.map((warning, index) => <p key={index}>{String(warning)}</p>)}<small>Automated advisory review, not a guarantee.</small></details>; })()}
            </div>)}</div>
            <div className="bulk-result-actions"><button className="button button-secondary" type="button" disabled={!selectedBulkIds.length || bulkBusy} onClick={() => void humanizeSelectedBulk()}>Humanize selected ({selectedBulkIds.length})</button><button className="button button-primary" type="button" disabled={!bulkBatch.files.some((item) => item.result_metadata || item.result_text || (item.status === "failed" && item.error_message))} onClick={() => void downloadFile(`/api/v1/bulk/jobs/${bulkBatch.id}/download`,`clara-batch-${bulkBatch.id}.zip`).catch((e) => setNotice(e.message))}>Download results ZIP</button></div>
          </section>}
        </section>}

        <footer className="page-footer"><span>CLARA <i>·</i> WRITING INTELLIGENCE</span><span>WORDS, REIMAGINED</span></footer>
      </div>
    </section>

    {settingsOpen && <div className="overlay settings-overlay" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setSettingsOpen(false); }}><section className="dialog settings-dialog settings-dialog-expanded" role="dialog" aria-modal="true" aria-labelledby="settings-title"><div className="dialog-header"><div><p className="eyebrow">CLARA ACCOUNT CENTRE</p><h2 id="settings-title">Settings</h2><p className="settings-subtitle">Manage your account, workspace and preferences</p></div><button className="icon-button" type="button" onClick={() => setSettingsOpen(false)} aria-label="Close settings"><Icon name="x"/></button></div>
      <div className="settings-layout"><nav className="settings-nav" aria-label="Settings sections">
        {([["account","user-round","Account"],["preferences","sliders-horizontal","Preferences"],["usage","chart-no-axes-column","Usage"],["billing","credit-card","Plan & Billing"],["security","shield-check","Security"],["notifications","bell","Notifications"],["help","circle-help","Help & Support"],["legal","scale","Legal"]] as const).map(([key,icon,label]) => <button key={key} type="button" className={settingsTab===key?"settings-nav-item active":"settings-nav-item"} onClick={() => setSettingsTab(key)}><Icon name={icon}/><span>{label}</span>{settingsTab===key && <Icon name="chevron-right"/>}</button>)}
      </nav><div className="settings-panel">
        {settingsTab==="account" && <><div className="settings-panel-heading"><div><span className="settings-kicker">PROFILE</span><h3>Account details</h3><p>Your sign-in identity and current account status.</p></div><span className="settings-plan-chip">{(user.plan||"free").toUpperCase()}</span></div><div className="settings-profile-card"><span className="settings-profile-avatar">{(user.display_name||user.email).slice(0,1).toUpperCase()}</span><div><strong>{user.display_name||"CLARA member"}</strong><small>{user.email}</small></div><span className="settings-active-indicator"><i/> Active</span></div><div className="settings-info-grid"><div><span>DISPLAY NAME</span><strong>{user.display_name||"Not provided"}</strong></div><div><span>EMAIL ADDRESS</span><strong>{user.email}</strong></div><div><span>ACCOUNT STATUS</span><strong>{user.status==="active"?"Active":user.status}</strong></div><div><span>MEMBER SINCE</span><strong>{user.created_at?new Date(user.created_at).toLocaleDateString():"Not available"}</strong></div></div><p className="settings-inline-note">Profile editing and email changes are not enabled yet. Your account details are shown read-only until secure profile endpoints are available.</p></>}
        {settingsTab==="preferences" && <><div className="settings-panel-heading"><div><span className="settings-kicker">WORKSPACE</span><h3>Preferences</h3><p>Choose how CLARA behaves while you work. These preferences are saved on this browser.</p></div></div><div className="settings-preference-row"><div><strong>Automatic draft saving</strong><p>Save your document to your account after a short pause in typing.</p></div><button type="button" role="switch" aria-checked={preferences.autoSave} className={preferences.autoSave?"settings-switch on":"settings-switch"} onClick={() => setPreferences((v)=>({...v,autoSave:!v.autoSave}))}><span/></button></div><div className="settings-preference-row"><div><strong>Compact workspace</strong><p>Reduce spacing in the writing workspace to fit more content on screen.</p></div><button type="button" role="switch" aria-checked={preferences.compactWorkspace} className={preferences.compactWorkspace?"settings-switch on":"settings-switch"} onClick={() => setPreferences((v)=>({...v,compactWorkspace:!v.compactWorkspace}))}><span/></button></div><div className="settings-shortcut-card"><strong>Keyboard shortcuts</strong><div><kbd>Ctrl</kbd> + <kbd>S</kbd><span>Save current draft</span></div><div><kbd>Ctrl</kbd> + <kbd>Enter</kbd><span>Run selected writing tool</span></div><div><kbd>Esc</kbd><span>Close the active dialog or menu</span></div><small>On macOS, use Command instead of Ctrl.</small></div></>}
        {settingsTab==="usage" && <><div className="settings-panel-heading"><div><span className="settings-kicker">ACTIVITY</span><h3>Your usage</h3><p>Usage totals for the current calendar month, based on completed operations.</p></div></div><div className="settings-usage-grid"><div><span>ACTIVE PLAN</span><strong>{(accountUsage?.plan||user.plan||"free").toUpperCase()}</strong></div><div><span>COMPLETED OPERATIONS</span><strong>{accountUsage?.operations_completed.toLocaleString()??"—"}</strong></div><div><span>WORDS PROCESSED</span><strong>{accountUsage?.words_processed.toLocaleString()??"—"}</strong></div><div><span>WORD LIMIT / OPERATION</span><strong>{wordLimit.toLocaleString()}</strong></div></div><div className="settings-usage-footnote"><Icon name="info"/><p>{accountUsage?.note||"Usage details are temporarily unavailable. Refresh the workspace to try again."} Word totals are estimates and are not a billing invoice.</p></div><button className="button button-secondary" type="button" onClick={()=>{void api<AccountUsage>("/api/v1/auth/usage").then(setAccountUsage).catch((e)=>setNotice(e instanceof Error?e.message:"Could not refresh usage."));}}>Refresh usage <Icon name="refresh-cw"/></button></>}
        {settingsTab==="billing" && <><div className="settings-panel-heading"><div><span className="settings-kicker">SUBSCRIPTION</span><h3>Plan & billing</h3><p>Review your plan, subscription status and available billing actions.</p></div></div><div className="settings-billing-card"><div><span className="settings-kicker">CURRENT PLAN</span><strong>{(user.plan||"free").toUpperCase()}</strong><small>{wordLimit.toLocaleString()} words per operation</small></div><span className="settings-plan-chip">{subscription?.status?.replaceAll("_"," ").toUpperCase()||"FREE"}</span></div>{subscription?.current_period_end&&<p className="settings-inline-note">Current billing period ends {new Date(subscription.current_period_end).toLocaleDateString()}.{subscription.cancel_at_period_end?" Cancellation is scheduled at period end.":""}</p>}<div className="settings-action-row"><button className="button button-primary" type="button" onClick={()=>{setSettingsOpen(false);setPlanDialogOpen(true);}}>View plans and upgrade <Icon name="arrow-up-right"/></button>{(user.plan==="pro"||user.plan==="plus")&&<button className="button button-secondary" type="button" disabled={billingBusy||!subscription?.billing_portal_enabled} onClick={()=>void openBillingPortal()}>{billingBusy?"Opening…":"Manage subscription"}</button>}</div>{!planCatalog?.billing_enabled&&<p className="settings-inline-note">Online checkout is not configured yet. Paid plans remain unavailable until Paddle Sandbox and production configuration are completed.</p>}</>}
        {settingsTab==="security" && <><div className="settings-panel-heading"><div><span className="settings-kicker">ACCOUNT PROTECTION</span><h3>Security</h3><p>Review your current session and account-protection status.</p></div></div><div className="settings-security-card"><Icon name="shield-check"/><div><strong>This device is signed in</strong><p>Your current session is active. Signing out revokes this session on the server.</p></div><span className="settings-active-indicator"><i/> Active</span></div><div className="settings-security-row"><div><strong>Password management</strong><p>Password change and reset flows are not available in the current account API.</p></div><span className="settings-unavailable">Not available yet</span></div><div className="settings-security-row"><div><strong>Other active sessions</strong><p>Session listing and remote device revocation are not currently exposed.</p></div><span className="settings-unavailable">Not available yet</span></div><div className="settings-security-row"><div><strong>Sign out</strong><p>End this session and return to the sign-in screen.</p></div><button className="button button-secondary" type="button" onClick={()=>void signOut()}>Sign out <Icon name="log-out"/></button></div><p className="settings-inline-note">Security note: enhanced browser token storage and account-security controls remain release work. Do not use a shared or public device for sensitive documents.</p></>}
        {settingsTab==="notifications" && <><div className="settings-panel-heading"><div><span className="settings-kicker">UPDATES</span><h3>Notifications</h3><p>Choose whether this browser can notify you when document processing finishes.</p></div></div><div className="settings-preference-row"><div><strong>Processing completion alerts</strong><p>Show a browser notification when a single-document job completes while CLARA is open.</p></div><button type="button" role="switch" aria-checked={browserNotifications} className={browserNotifications?"settings-switch on":"settings-switch"} onClick={async()=>{if(browserNotifications){setBrowserNotifications(false);setNotificationMessage("Browser alerts are off.");return;}if(!("Notification" in window)){setNotificationMessage("This browser does not support desktop notifications.");return;}const permission=Notification.permission==="granted"?"granted":await Notification.requestPermission();if(permission==="granted"){setBrowserNotifications(true);setNotificationMessage("Browser alerts are enabled on this device.");}else{setNotificationMessage("Permission was not granted. Change notification permission in your browser settings.");}}}><span/></button></div>{notificationMessage&&<p className="settings-inline-note">{notificationMessage}</p>}<p className="settings-inline-note">These are browser-only alerts. Email notifications, marketing preferences and account-wide notification settings are not connected yet.</p></>}
        {settingsTab==="help" && <><div className="settings-panel-heading"><div><span className="settings-kicker">SUPPORT</span><h3>Help & support</h3><p>Quick answers for common workspace questions.</p></div></div><details className="settings-faq" open><summary>Where are my documents saved?</summary><p>Documents are saved to your signed-in CLARA account. Automatic saving can be enabled or disabled in Preferences.</p></details><details className="settings-faq"><summary>Why is a tool unavailable?</summary><p>Some capabilities depend on your plan, backend availability and configured AI provider credentials. CLARA shows an error when a required service is unavailable.</p></details><details className="settings-faq"><summary>How do I manage my subscription?</summary><p>Open Plan & Billing to review your plan. Subscription management becomes available when a Paddle customer portal is configured for your account.</p></details><details className="settings-faq"><summary>What should I do if processing fails?</summary><p>Check the error message, confirm your connection and try again. If the issue continues, keep the document ID and error detail for your support team.</p></details><div className="settings-support-note"><Icon name="life-buoy"/><div><strong>Support contact</strong><p>A verified CLARA support email and ticketing channel have not been configured yet. We will not display a made-up contact address.</p></div></div></>}
        {settingsTab==="legal" && <><div className="settings-panel-heading"><div><span className="settings-kicker">POLICIES</span><h3>Legal & policies</h3><p>Important information about using CLARA.</p></div></div><div className="settings-legal-card"><Icon name="file-lock-2"/><div><strong>Privacy policy</strong><p>The public privacy policy has not yet been approved and published.</p><span className="settings-unavailable">Publication required before launch</span></div></div><div className="settings-legal-card"><Icon name="file-text"/><div><strong>Terms of service</strong><p>The public terms of service have not yet been approved and published.</p><span className="settings-unavailable">Publication required before launch</span></div></div><div className="settings-legal-card"><Icon name="copyright"/><div><strong>AI output and responsible use</strong><p>AI-generated assessments and rewrites can be imperfect. Review important factual, academic and professional content before relying on it.</p></div></div><p className="settings-inline-note">Privacy policy, terms, cookie disclosures and applicable regional notices are release blockers and must be reviewed for CLARA&apos;s launch markets.</p></>}
      </div></div><div className="dialog-footer settings-dialog-footer"><span>CLARA ACCOUNT CENTRE</span><button className="button button-secondary" type="button" onClick={()=>setSettingsOpen(false)}>Close settings</button></div></section></div>}
    {planDialogOpen && <div className="overlay" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setPlanDialogOpen(false); }}><section className="dialog plan-dialog" role="dialog" aria-modal="true" aria-labelledby="plan-dialog-title"><div className="dialog-header"><div><p className="eyebrow">ACCOUNT & SUBSCRIPTION</p><h2 id="plan-dialog-title">Your CLARA plan</h2></div><button className="icon-button" type="button" onClick={() => setPlanDialogOpen(false)} aria-label="Close plan management"><Icon name="x"/></button></div><div className="subscription-status"><span>SUBSCRIPTION STATUS</span><strong>{(subscription?.status || "free").replaceAll("_", " ").toUpperCase()}</strong>{subscription?.current_period_end && <small>Current period ends {new Date(subscription.current_period_end).toLocaleDateString()}</small>}{subscription?.cancel_at_period_end && <small>Cancellation scheduled at period end</small>}</div><div className="plan-usage"><div><span>ACTIVE PLAN</span><strong>{(user.plan || "free").toUpperCase()}</strong></div><div><span>COMPLETED THIS MONTH</span><strong>{accountUsage?.operations_completed ?? "—"}</strong></div><div><span>ESTIMATED WORDS PROCESSED</span><strong>{accountUsage?.words_processed.toLocaleString() ?? "—"}</strong></div></div><div className="plan-options">{(planCatalog?.plans || []).map((plan) => <article className={plan.id === user.plan ? "plan-option current" : "plan-option"} key={plan.id}><div><strong>{plan.name}</strong>{plan.id === user.plan && <span className="current-plan-tag">CURRENT</span>}</div><p>{plan.words_per_operation ? `${plan.words_per_operation.toLocaleString()} words per operation` : "Usage limits are being finalized"}</p><p>{plan.bulk_processing ? (plan.bulk_word_limit ? `Bulk processing included · ${plan.bulk_word_limit.toLocaleString()} combined words per batch` : "Bulk processing included") : "Single-document processing"}</p><small>{plan.price === null ? (planCatalog?.billing_enabled ? "Final price shown in secure checkout" : "Price and checkout not configured") : `${plan.currency || ""} ${plan.price}`}</small>{(plan.id === "pro" || plan.id === "plus") && user.plan !== plan.id && !(user.plan === "plus" && plan.id === "pro") && <div className="plan-checkout-actions"><button className="button button-primary" type="button" disabled={billingBusy || !(plan.id === "pro" ? planCatalog?.monthly_enabled : planCatalog?.plus_monthly_enabled)} onClick={() => void startBillingCheckout("monthly", plan.id as "pro" | "plus")}>{billingBusy ? "Opening…" : "Upgrade monthly"}</button><button className="text-button" type="button" disabled={billingBusy || !(plan.id === "pro" ? planCatalog?.annual_enabled : planCatalog?.plus_annual_enabled)} onClick={() => void startBillingCheckout("annual", plan.id as "pro" | "plus")}>Annual billing</button></div>}</article>)}</div><p className="billing-notice">{planCatalog?.message || "Subscription checkout is not configured yet."}</p>{(user.plan === "pro" || user.plan === "plus") && <button className="button button-secondary" type="button" disabled={billingBusy || !subscription?.billing_portal_enabled} onClick={() => void openBillingPortal()}>{billingBusy ? "Opening…" : "Manage subscription"}</button>}<button className="button button-secondary" type="button" onClick={() => setPlanDialogOpen(false)}>Close</button></section></div>}
    {versionsOpen && <div className="overlay" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget && !versionsBusy) setVersionsOpen(false); }}><section className="dialog version-dialog" role="dialog" aria-modal="true" aria-labelledby="versions-title"><div className="dialog-header"><div><p className="eyebrow">DOCUMENT HISTORY</p><h2 id="versions-title">Previous versions</h2></div><button className="icon-button" type="button" onClick={() => setVersionsOpen(false)} aria-label="Close version history" disabled={versionsBusy}><Icon name="x"/></button></div><p className="version-intro">Restore an earlier snapshot. CLARA preserves your current content as a new version before restoring.</p>{versionHistory.length ? <div className="version-list">{versionHistory.map((version) => <article className="version-row" key={version.id}><div><strong>Version {version.version_number}</strong><small>{new Date(version.created_at).toLocaleString()} · {version.character_count.toLocaleString()} characters</small><p>{version.title}</p><details className="version-preview"><summary>Preview content</summary><pre>{version.content}</pre></details></div><button className="button button-secondary" type="button" disabled={versionsBusy || version.content === text && version.title === documentName} onClick={() => void restoreVersion(version)}>Restore</button></article>)}</div> : <div className="dialog-empty">No saved versions are available yet.</div>}</section></div>}
    {libraryOpen && <div className="overlay" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) setLibraryOpen(false); }}><section className="dialog library-dialog" role="dialog" aria-modal="true" aria-labelledby="library-title"><div className="dialog-header"><div><p className="eyebrow">WORKSPACE</p><h2 id="library-title">Your documents</h2></div><button className="icon-button" onClick={() => setLibraryOpen(false)} aria-label="Close"><Icon name="x"/></button></div>
      {loadingDocs ? <div className="dialog-empty">Loading documents…</div> : (documents.length > 0 || documentQuery.trim()) ? <><label className="library-search"><Icon name="search"/><input value={documentQuery} onChange={(event) => setDocumentQuery(event.target.value)} placeholder="Search your documents" aria-label="Search documents"/></label>{filteredDocuments.length ? <><div className="document-list">{filteredDocuments.map((doc) => <div className="document-row" key={doc.id}>{renamingDocumentId === doc.id ? <form className="document-rename-form" onSubmit={(event) => { event.preventDefault(); void renameDocument(doc); }}><input aria-label="New document title" value={renameDraft} onChange={(event) => setRenameDraft(event.target.value)} maxLength={240} autoFocus/><button className="text-button" type="submit" disabled={!renameDraft.trim()}>Save</button><button className="text-button" type="button" onClick={() => { setRenamingDocumentId(null); setRenameDraft(""); }}>Cancel</button></form> : <><button className="document-open" onClick={() => void openDocument(doc)}><strong>{doc.title}</strong><small>{doc.character_count.toLocaleString()} characters · Updated {new Date(doc.updated_at).toLocaleString()}</small></button><button className="text-button" onClick={() => { setRenamingDocumentId(doc.id); setRenameDraft(doc.title); }}>Rename</button><button className="text-button" onClick={() => void deleteDocument(doc.id)}>Delete</button></>}</div>)}</div>{documentsHasMore && <button className="button button-secondary load-more-documents" type="button" disabled={loadingMoreDocs} onClick={() => void loadMoreDocuments()}>{loadingMoreDocs ? "Loading…" : `Load more documents (${documents.length} of ${documentsTotal})`}</button>}</> : <div className="dialog-empty">No documents match that search.</div>}</> : <div className="dialog-empty"><Icon name="files"/><strong>No saved documents yet.</strong><p>When you run detection or humanization, your source text is saved here automatically.</p></div>}
      <div className="dialog-footer"><button className="button button-secondary" onClick={() => void loadDocuments()}>Refresh</button><button className="button button-primary" onClick={() => setLibraryOpen(false)}>Close</button></div></section></div>}
  </main>;
}
