import { useCallback, useEffect, useMemo, useState } from "react";
import { api, getApiKey, setApiKey } from "./api";
import type { Capabilities, DocumentMeta, OperationResponse, View } from "./types";

const TABS = [
  "overview",
  "summarize",
  "extract",
  "tables",
  "classify",
  "json",
  "ask",
] as const;

type Tab = (typeof TABS)[number];

function formatBytes(value: number): string {
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / (1024 * 1024)).toFixed(1)} MB`;
}

function JsonBlock({ value }: { value: unknown }) {
  return <pre className="json">{JSON.stringify(value, null, 2)}</pre>;
}

export default function App() {
  const [docs, setDocs] = useState<DocumentMeta[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [caps, setCaps] = useState<Capabilities | null>(null);
  const [view, setView] = useState<View>("workspace");
  const [tab, setTab] = useState<Tab>("overview");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [keyDraft, setKeyDraft] = useState(getApiKey());
  const [text, setText] = useState("");
  const [result, setResult] = useState<OperationResponse | null>(null);
  const [question, setQuestion] = useState("What is the amount due and when is it payable?");
  const [instruction, setInstruction] = useState("Extract title, parties, dates, amounts, and key facts.");
  const [leftId, setLeftId] = useState("");
  const [rightId, setRightId] = useState("");
  const [compareResult, setCompareResult] = useState<OperationResponse | null>(null);

  const selected = useMemo(() => docs.find((doc) => doc.id === selectedId) ?? null, [docs, selectedId]);

  const refresh = useCallback(async () => {
    const [capability, listing] = await Promise.all([api.capabilities(), api.listDocuments()]);
    setCaps(capability);
    setDocs(listing.items);
    setSelectedId((current) => current ?? listing.items[0]?.id ?? null);
  }, []);

  useEffect(() => {
    refresh().catch((err: Error) => setError(err.message));
  }, [refresh]);

  async function run<T>(fn: () => Promise<T>): Promise<T | undefined> {
    setBusy(true);
    setError("");
    try {
      return await fn();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed");
      return undefined;
    } finally {
      setBusy(false);
    }
  }

  async function onUpload(files: FileList | null) {
    if (!files?.length) return;
    await run(async () => {
      let last: DocumentMeta | null = null;
      for (const file of Array.from(files)) {
        last = await api.upload(file);
      }
      await refresh();
      if (last) setSelectedId(last.id);
      setTab("overview");
      setResult(null);
    });
  }

  async function loadOverview(id: string) {
    const [detail, payload] = await Promise.all([api.getDocument(id), api.getText(id)]);
    setDocs((current) => current.map((doc) => (doc.id === id ? { ...doc, ...detail } : doc)));
    setText(payload.text);
  }

  useEffect(() => {
    if (!selectedId || view !== "workspace") return;
    loadOverview(selectedId).catch((err: Error) => setError(err.message));
  }, [selectedId, view]);

  async function runOp(kind: Tab) {
    if (!selectedId) return;
    await run(async () => {
      if (kind === "summarize") setResult(await api.summarize(selectedId));
      if (kind === "extract") setResult(await api.extract(selectedId));
      if (kind === "tables") setResult(await api.tables(selectedId));
      if (kind === "classify") setResult(await api.classify(selectedId));
      if (kind === "json") setResult(await api.structured(selectedId, instruction));
      if (kind === "ask") setResult(await api.ask(selectedId, question));
    });
  }

  useEffect(() => {
    if (tab === "overview" || !selectedId) return;
    void runOp(tab);
  }, [tab, selectedId]);

  const tables = (result?.result?.tables as Array<Record<string, unknown>>) || [];

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <h1>Universal Document Intelligence</h1>
          <p>Parse, structure, question, and compare any file your API can reach.</p>
        </div>

        <label className="dropzone">
          <strong>Drop PDFs, DOCX, TXT, CSV, XLSX</strong>
          <span>or click to upload · max {caps?.max_upload_mb ?? 25} MB</span>
          <input type="file" hidden multiple onChange={(event) => onUpload(event.target.files)} />
        </label>

        <div className="nav">
          <button className={view === "workspace" ? "active" : ""} onClick={() => setView("workspace")}>
            Workspace
          </button>
          <button className={view === "compare" ? "active" : ""} onClick={() => setView("compare")}>
            Compare
          </button>
        </div>

        <div className="doc-list">
          {docs.length === 0 && <div className="empty">No documents yet.</div>}
          {docs.map((doc) => (
            <button
              key={doc.id}
              className={doc.id === selectedId ? "doc-item selected" : "doc-item"}
              onClick={() => {
                setSelectedId(doc.id);
                setView("workspace");
                setResult(null);
              }}
            >
              <b>{doc.filename}</b>
              <small>
                {doc.word_count} words · {formatBytes(doc.size_bytes)}
              </small>
            </button>
          ))}
        </div>
      </aside>

      <main className="workspace">
        <div className="topbar">
          <div>
            <p className="eyebrow">Document processing · structured outputs · HTTP API</p>
            <h2>{view === "compare" ? "Compare two documents" : selected?.filename || "Upload a document"}</h2>
            <div className="chip-row">
              <span className={caps?.llm_enabled ? "chip good" : "chip"}>
                {caps?.llm_enabled ? `LLM · ${caps.model}` : "Heuristic engine"}
              </span>
              <span className="chip">{caps?.supported_formats.join(" ") || "loading formats"}</span>
              <a className="chip" href={`${import.meta.env.VITE_API_URL || ""}/docs`} target="_blank" rel="noreferrer">
                OpenAPI
              </a>
            </div>
          </div>
          <div className="settings">
            <input
              value={keyDraft}
              onChange={(event) => setKeyDraft(event.target.value)}
              placeholder="X-API-Key"
            />
            <button
              className="ghost"
              onClick={() => {
                setApiKey(keyDraft);
                refresh().catch((err: Error) => setError(err.message));
              }}
            >
              Save key
            </button>
          </div>
        </div>

        {error && <div className="error">{error}</div>}
        {busy && <div className="empty">Working…</div>}

        {view === "workspace" && selected && (
          <>
            <div className="tabs">
              {TABS.map((item) => (
                <button
                  key={item}
                  className={tab === item ? "primary" : "ghost"}
                  onClick={() => setTab(item)}
                >
                  {item}
                </button>
              ))}
              <button
                className="danger"
                onClick={() =>
                  run(async () => {
                    await api.remove(selected.id);
                    setSelectedId(null);
                    setText("");
                    setResult(null);
                    await refresh();
                  })
                }
              >
                Delete
              </button>
            </div>

            <section className="panel">
              {tab === "overview" && (
                <div className="grid-2">
                  <div>
                    <h3>Extracted text</h3>
                    <div className="excerpt">{text.slice(0, 4000) || "No text extracted."}</div>
                  </div>
                  <div className="kv">
                    <div>
                      <b>Pages</b>
                      {selected.page_count}
                    </div>
                    <div>
                      <b>Language</b>
                      {selected.language}
                    </div>
                    <div>
                      <b>SHA-256</b>
                      {selected.sha256.slice(0, 24)}…
                    </div>
                    <div>
                      <b>Created</b>
                      {new Date(selected.created_at).toLocaleString()}
                    </div>
                  </div>
                </div>
              )}

              {tab === "ask" && (
                <div className="ask-row">
                  <input value={question} onChange={(event) => setQuestion(event.target.value)} />
                  <button className="primary" onClick={() => runOp("ask")}>
                    Ask
                  </button>
                </div>
              )}

              {tab === "json" && (
                <div className="ask-row">
                  <input value={instruction} onChange={(event) => setInstruction(event.target.value)} />
                  <button className="primary" onClick={() => runOp("json")}>
                    Extract JSON
                  </button>
                </div>
              )}

              {tab === "tables" && tables.length > 0 && (
                <div>
                  <h3>{tables.length} table{tables.length === 1 ? "" : "s"}</h3>
                  {tables.map((table, index) => {
                    const headers = (table.headers as string[]) || [];
                    const rows = (table.rows as Array<Record<string, string>>) || [];
                    return (
                      <table key={index}>
                        <thead>
                          <tr>
                            {headers.map((header) => (
                              <th key={header}>{header}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {rows.slice(0, 40).map((row, rowIndex) => (
                            <tr key={rowIndex}>
                              {headers.map((header) => (
                                <td key={header}>{row[header]}</td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    );
                  })}
                </div>
              )}

              {tab !== "overview" && result && <JsonBlock value={result} />}
            </section>
          </>
        )}

        {view === "compare" && (
          <section className="panel">
            <div className="compare-row">
              <select value={leftId} onChange={(event) => setLeftId(event.target.value)}>
                <option value="">Left document</option>
                {docs.map((doc) => (
                  <option key={doc.id} value={doc.id}>
                    {doc.filename}
                  </option>
                ))}
              </select>
              <select value={rightId} onChange={(event) => setRightId(event.target.value)}>
                <option value="">Right document</option>
                {docs.map((doc) => (
                  <option key={doc.id} value={doc.id}>
                    {doc.filename}
                  </option>
                ))}
              </select>
              <button
                className="primary"
                onClick={() =>
                  run(async () => {
                    if (!leftId || !rightId) throw new Error("Choose two documents");
                    setCompareResult(await api.compare(leftId, rightId));
                  })
                }
              >
                Compare
              </button>
            </div>
            {compareResult ? <JsonBlock value={compareResult} /> : <div className="empty">Select two documents to diff meaning, overlap, and risk notes.</div>}
          </section>
        )}
      </main>
    </div>
  );
}
