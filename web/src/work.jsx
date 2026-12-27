import React, { useEffect, useState } from "react";
import {
  Check,
  Download,
  FileText,
  FilePlus2,
  Paperclip,
  MessageCircle,
  Send,
  Bot,
  ArrowLeft,
  PenLine,
  ShieldCheck,
  Search,
  ChevronRight,
} from "lucide-react";
import {
  useApp,
  api,
  useData,
  Async,
  fmt,
  time,
  go,
  label,
  Panel,
  Title,
  Table,
  Empty,
  Badge,
  Action,
  download,
  Upload,
  Modal,
  Pager,
} from "./core";
function Preview({ id, count }) {
  const [page, set] = useState(1),
    [img, show] = useState("");
  useEffect(() => {
    let live = true,
      url;
    show("");
    api("/invoices/" + id + "/preview?page=" + page, { raw: true })
      .then((blob) => {
        if (live) {
          url = URL.createObjectURL(blob);
          show(url);
        }
      })
      .catch(() => live && show("error"));
    return () => {
      live = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, [id, page]);
  return (
    <Panel
      title="Original document"
      action={<small>Private · preview access logged</small>}
    >
      <div className="preview">
        {img && img !== "error" ? (
          <img alt={"Invoice page " + page} src={img} />
        ) : img === "error" ? (
          "Preview unavailable"
        ) : (
          "Rendering preview…"
        )}
      </div>
      <div className="pager">
        <button disabled={page === 1} onClick={() => set(page - 1)}>
          Previous
        </button>{" "}
        Page {page} of {count}
        <button disabled={page >= count} onClick={() => set(page + 1)}>
          Next
        </button>
      </div>
    </Panel>
  );
}
const names = [
  "vendor",
  "number",
  "currency",
  "total",
  "subtotal",
  "tax",
  "discount",
  "shipping",
  "date",
  "due",
  "email",
  "vendor_id",
  "payment_method",
  "account_suffix",
];
function Edit({ item, close }) {
  const { notify, refresh } = useApp();
  const [busy, set] = useState(false);
  return (
    <Modal close={close} title="Confirm invoice fields">
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          set(true);
          let data = Object.fromEntries(new FormData(e.target));
          let { reason, ...fields } = data;
          for (const key in fields)
            if (
              item.fields[key] === fields[key] &&
              item.status !== "needs_review"
            )
              delete fields[key];
          try {
            await api("/invoices/" + item.id + "/revisions", {
              method: "POST",
              body: { version: item.revision, fields, reason },
            });
            close();
            refresh();
            notify("New analysis queued");
          } catch (err) {
            notify(err.message, true);
          } finally {
            set(false);
          }
        }}
      >
        <p>
          Check the original page before confirming. Enter dates as YYYY-MM-DD.
        </p>
        <div className="formgrid">
          {names
            .filter((x) => x !== "account_suffix")
            .concat(["account"])
            .map((x) => (
              <label key={x}>
                {x === "account" ? "New account, if changed" : label(x)}
                <input
                  name={x}
                  type={x === "account" ? "password" : "text"}
                  autoComplete="off"
                  defaultValue={item.fields[x] || ""}
                  maxLength={90}
                  required={["vendor", "total", "currency"].includes(x)}
                />
              </label>
            ))}
        </div>
        <label>
          Reason for review
          <input name="reason" required minLength={3} />
        </label>
        <button disabled={busy} className="primary">
          Confirm and reanalyze
        </button>
      </form>
    </Modal>
  );
}
export function Invoice({ id }) {
  const { refresh, notify, canWrite, user } = useApp();
  const [edit, set] = useState(false),
    [ref, confirm] = useState(false);
  const [poll, watch] = useState(true);
  const state = useData("/invoices/" + id, poll ? 2200 : 0);
  useEffect(() => {
    if (state.data) watch(["queued", "processing"].includes(state.data.status));
  }, [state.data]);
  return (
    <>
      <a href="#invoices">
        <ArrowLeft />
        Invoices
      </a>
      <Async state={state}>
        {(i) => (
          <>
            <Title
              title={i.fields.number || "Invoice " + id.slice(0, 8)}
              sub={
                (i.vendor || "Awaiting review") +
                " · Uploaded " +
                fmt(i.created_at) +
                " · Revision " +
                i.revision
              }
            >
              {canWrite && (
                <>
                  <button onClick={() => go("new?invoice=" + id)}>
                    <FilePlus2 />
                    Open case
                  </button>
                  <button
                    disabled={poll}
                    className="primary"
                    onClick={() => go("assistant?invoice=" + id)}
                  >
                    <MessageCircle />
                    Ask assistant
                  </button>
                </>
              )}
            </Title>
            {poll && (
              <div className="callout" role="status">
                Processing your document. This page will update automatically.
              </div>
            )}
            {i.error && (
              <div className="callout">
                {i.error}
                {canWrite && (
                  <Action
                    onClick={async () => {
                      await api("/invoices/" + id + "/retry", {
                        method: "POST",
                      });
                      refresh();
                    }}
                  >
                    Retry
                  </Action>
                )}
              </div>
            )}
            {i.status === "needs_review" && (
              <div className="callout">
                Confirm the scanned or missing fields before the system assigns
                a risk score.
              </div>
            )}
            <div className="columns">
              <div className="stack">
                <Panel
                  title="Review priority"
                  action={<Badge value={i.band || i.status} />}
                >
                  <div className="pad">
                    <div className="score">
                      {i.score ?? "—"}
                      <small>/ 100</small>
                    </div>
                    <p>
                      Rule-based priority for review. This does not establish
                      fraud or payment safety.
                    </p>
                  </div>
                  {i.indicators.map((h) => (
                    <div className="finding" key={h.code}>
                      <div className="between">
                        <b>{label(h.code)}</b>
                        <strong>+{h.points}</strong>
                      </div>
                      <p>{h.explanation}</p>
                      <p>
                        <b>Next step</b> · {h.action}
                      </p>
                      <small>
                        {h.code === "repeat_number" && h.sources[1] ? (
                          <>
                            {h.sources[0]} ·{" "}
                            <a href={"#invoices/" + h.sources[1]}>
                              View earlier invoice
                            </a>
                          </>
                        ) : (
                          h.sources.join(" · ")
                        )}
                      </small>
                    </div>
                  ))}
                  {i.score === 0 && (
                    <div className="finding">
                      No weighted indicators were found. Review missing context
                      independently.
                    </div>
                  )}
                </Panel>
                <Panel title="AI assessment" action={<Bot />}>
                  <div className="pad">
                    {i.assessment.claims?.map((x, n) => (
                      <p key={n}>
                        {x.text} <small>[{x.source}]</small>
                      </p>
                    )) || (
                      <p>
                        {label(i.assessment.status || "Pending")}. Rule results
                        remain available independently.
                      </p>
                    )}
                  </div>
                </Panel>
                <Panel
                  title="Extracted details"
                  action={
                    canWrite &&
                    i.fields.pages && (
                      <button onClick={() => set(true)}>
                        <PenLine />
                        Review
                      </button>
                    )
                  }
                >
                  <dl>
                    {names.map((k) => (
                      <div key={k}>
                        <dt>{label(k)}</dt>
                        <dd>
                          {i.fields[k] || "—"}{" "}
                          {i.fields.sources?.[k] && (
                            <small>
                              {i.fields.sources[k] === "reviewed"
                                ? "Reviewed"
                                : "p. " + i.fields.sources[k]}
                            </small>
                          )}
                        </dd>
                      </div>
                    ))}
                  </dl>
                  {i.vendor_id && (
                    <div className="pad stack">
                      <a href={"#vendors/" + i.vendor_id}>
                        Vendor history <ChevronRight />
                      </a>
                      {user.role === "owner" && i.status === "analyzed" && (
                        <button
                          disabled={i.accepted}
                          onClick={() => confirm(true)}
                        >
                          <ShieldCheck />
                          {i.accepted
                            ? "Recorded as reference"
                            : "Set vendor reference"}
                        </button>
                      )}
                    </div>
                  )}
                </Panel>
                {i.history.length > 1 && (
                  <Panel title="Score history">
                    <div className="pad">
                      {i.history.map((h) => (
                        <p key={h.version}>
                          Revision {h.version} · {h.band || "Unscored"}{" "}
                          {h.score ?? ""} · {fmt(h.created_at)}
                        </p>
                      ))}
                    </div>
                  </Panel>
                )}
              </div>
              {canWrite && (
                <div className="stack">
                  <Preview id={id} count={i.fields.pages || 1} />
                  <Action
                    onClick={() =>
                      download(i.file_id, "invoice-" + id.slice(0, 8))
                    }
                  >
                    <Download />
                    Download original
                  </Action>
                </div>
              )}
            </div>
            {edit && <Edit item={i} close={() => set(false)} />}
            {ref && (
              <Modal
                title="Set a trusted reference"
                close={() => confirm(false)}
              >
                <p>
                  Future invoices will be compared with these account and vendor
                  details. Confirm only after checking them through an
                  independent channel.
                </p>
                <Action
                  className="primary"
                  onClick={async () => {
                    await api("/invoices/" + id + "/baseline", {
                      method: "POST",
                    });
                    confirm(false);
                    refresh();
                    notify("Reference confirmed");
                  }}
                >
                  Confirm reference
                </Action>
              </Modal>
            )}
          </>
        )}
      </Async>
    </>
  );
}
function Choose({ ids, set, max }) {
  const [q, search] = useState(""),
    [offset, move] = useState(0);
  const rows = useData(
    "/invoices?limit=10&offset=" + offset + "&q=" + encodeURIComponent(q),
  );
  return (
    <>
      <div className="filters">
        <label className="search">
          <Search />
          <input
            placeholder="Find an invoice"
            value={q}
            onChange={(e) => {
              search(e.target.value);
              move(0);
            }}
          />
        </label>
        <b>
          {ids.length} / {max}
        </b>
      </div>
      <Async state={rows}>
        {(list) => (
          <>
            {list.length ? (
              list.map((x) => (
                <label key={x.id} className="choice">
                  <input
                    type="checkbox"
                    checked={ids.includes(x.id)}
                    disabled={!ids.includes(x.id) && ids.length >= max}
                    onChange={(e) =>
                      set(
                        e.target.checked
                          ? [...ids, x.id]
                          : ids.filter((i) => i !== x.id),
                      )
                    }
                  />
                  <b>{x.number?.toUpperCase() || x.id.slice(0, 8)}</b>
                  {x.vendor}
                  <span className="grow" />
                  <Badge value={x.band || x.status} />
                </label>
              ))
            ) : (
              <Empty>No matching invoices.</Empty>
            )}
            <Pager
              count={list.length}
              offset={offset}
              change={move}
              size={10}
            />
          </>
        )}
      </Async>
    </>
  );
}
export function NewCase({ initial }) {
  const [ids, set] = useState(initial ? [initial] : []),
    [title, rename] = useState("");
  const { refresh } = useApp();
  return (
    <>
      <Title
        title="Open an investigation"
        sub="Add a title and link one or more invoices."
      />
      <Panel title="Case details">
        <div className="pad">
          <label>
            Case title
            <input
              maxLength={150}
              value={title}
              onChange={(e) => rename(e.target.value)}
              placeholder="Review vendor account change"
            />
          </label>
        </div>
        <Choose ids={ids} set={set} max={12} />
        <div className="pad">
          <Action
            className="primary"
            disabled={title.trim().length < 3 || !ids.length}
            onClick={async () => {
              const k = await api("/investigations", {
                method: "POST",
                body: { title, invoices: ids },
              });
              refresh();
              go("cases/" + k.id);
            }}
          >
            Open investigation
          </Action>
        </div>
      </Panel>
    </>
  );
}
export function CasePage({ id }) {
  const { user, refresh, canWrite } = useApp();
  const url = "/investigations/" + id;
  const state = useData(url);
  const [note, set] = useState(""),
    [evidence, attach] = useState(false),
    [transition, next] = useState("");
  return (
    <>
      <a href="#cases">
        <ArrowLeft />
        Investigations
      </a>
      <Async state={state}>
        {(k) => (
          <>
            <Title
              title={k.title}
              sub={"Opened " + fmt(k.created_at) + " · Revision " + k.version}
            >
              {canWrite && (
                <>
                  <button onClick={() => go("assistant?case=" + id)}>
                    <Bot />
                    Ask assistant
                  </button>
                  <Action
                    className="primary"
                    onClick={async () => {
                      const r = await api(url + "/reports", { method: "POST" });
                      refresh();
                      await download(r.file_id, "report-" + id.slice(0, 8));
                    }}
                  >
                    <Download />
                    Export PDF
                  </Action>
                </>
              )}
            </Title>
            <Panel title="Linked invoices" action={<Badge value={k.status} />}>
              <Table rows={k.invoices} />
            </Panel>
            <div className="columns">
              <Panel title="Case timeline">
                {canWrite && (
                  <div className="pad stack">
                    <textarea
                      maxLength={3000}
                      value={note}
                      onChange={(e) => set(e.target.value)}
                      placeholder="Document your findings or a reason for a status change"
                      aria-label="Case note"
                    />
                    <div className="row wrap">
                      <select
                        aria-label="Next status"
                        value={transition}
                        onChange={(e) => next(e.target.value)}
                      >
                        <option value="">Add a note</option>
                        {{
                          open: ["investigating"],
                          investigating: ["waiting", "closed"],
                          waiting: ["investigating"],
                          closed:
                            user.role === "owner" ? ["investigating"] : [],
                        }[k.status].map((x) => (
                          <option key={x} value={x}>
                            Move to {x}
                          </option>
                        ))}
                      </select>
                      <Action
                        className="primary"
                        disabled={!note.trim()}
                        onClick={async () => {
                          await api(url + (transition ? "" : "/notes"), {
                            method: transition ? "PATCH" : "POST",
                            body: transition
                              ? {
                                  status: transition,
                                  version: k.version,
                                  reason: note,
                                }
                              : { body: note },
                          });
                          set("");
                          next("");
                          refresh();
                        }}
                      >
                        {transition ? "Update status" : "Save note"}
                      </Action>
                    </div>
                  </div>
                )}
                {k.notes.map((n) => (
                  <div className="finding" key={n.id}>
                    <b>{n.kind}</b>
                    <p>{n.body}</p>
                    <small>
                      {n.name} · {fmt(n.created_at)} · {time(n.created_at)}
                    </small>
                  </div>
                ))}
              </Panel>
              <div className="stack">
                <Panel
                  title="Evidence"
                  action={
                    canWrite && (
                      <button onClick={() => attach(true)}>
                        <Paperclip />
                        Attach
                      </button>
                    )
                  }
                >
                  {!k.evidence.length && <Empty>No files attached</Empty>}
                  {k.evidence.map((e) => (
                    <div className="pad" key={e.file_id}>
                      <Action
                        disabled={!canWrite}
                        onClick={() => download(e.file_id, "evidence")}
                      >
                        <FileText />
                        {e.label}
                      </Action>
                    </div>
                  ))}
                </Panel>
                <Panel title="Report history">
                  {k.reports.length ? (
                    k.reports.map((r) => (
                      <div className="pad" key={r.file_id}>
                        <Action
                          disabled={!canWrite}
                          onClick={() => download(r.file_id, "case-report")}
                        >
                          <Download />
                          Revision {r.version} · {fmt(r.created_at)}
                        </Action>
                      </div>
                    ))
                  ) : (
                    <Empty>No reports yet</Empty>
                  )}
                </Panel>
              </div>
            </div>
            {evidence && <Upload close={() => attach(false)} cid={id} />}
          </>
        )}
      </Async>
    </>
  );
}

export function Assistant({ params }) {
  const [ids, set] = useState(
      params.has("invoice") ? [params.get("invoice")] : [],
    ),
    cid = params.get("case");
  const [question, ask] = useState(""),
    [busy, wait] = useState(false),
    [tid, thread] = useState(null);
  const { notify, refresh } = useApp();
  const messages = useData(tid ? "/conversations/" + tid : null),
    threads = useData("/conversations");
  async function submit(e) {
    e.preventDefault();
    if (!question.trim() || busy) return;
    wait(true);
    try {
      let data = await api("/conversations", {
        method: "POST",
        body: { question, case_id: cid, invoices: ids, conversation_id: tid },
      });
      thread(data.id);
      refresh();
      ask("");
    } catch (e) {
      notify(e.message, true);
    } finally {
      wait(false);
    }
  }
  return (
    <>
      <Title
        title="Investigation assistant"
        sub="Answers use only the selected records. No external bank or identity checks."
      >
        <button
          onClick={() => {
            thread(null);
            set([]);
            ask("");
            go("assistant");
          }}
        >
          New chat
        </button>
      </Title>
      <div className="chatgrid">
        <div className="stack">
          {!tid && !cid && (
            <Panel title="Select up to two invoices">
              <Choose ids={ids} set={set} max={2} />
            </Panel>
          )}
          {cid && !tid && (
            <Panel title="Case context">
              <div className="pad">
                <a href={"#cases/" + cid}>Case {cid.slice(0, 8)}</a>
              </div>
            </Panel>
          )}
          <Panel title="Private conversations">
            <Async state={threads}>
              {(rows) =>
                rows.length ? (
                  rows.map((t) => (
                    <button
                      key={t.id}
                      className="thread"
                      disabled={busy || t.id === tid}
                      onClick={() => thread(t.id)}
                    >
                      <MessageCircle />
                      {t.case_id
                        ? "Case " + t.case_id.slice(0, 8)
                        : t.invoices.length + " invoice(s)"}{" "}
                      · {fmt(t.created_at)} {time(t.created_at)}
                    </button>
                  ))
                ) : (
                  <Empty>No chats yet</Empty>
                )
              }
            </Async>
          </Panel>
        </div>
        <Panel
          title={
            tid ? "Conversation " + tid.slice(0, 8) : "Ask about your evidence"
          }
          cls="chat"
        >
          <div className="bubbles">
            {tid ? (
              <Async state={messages}>
                {(rows) =>
                  rows.map((m, index) => (
                    <div className={"message " + m.role} key={index}>
                      {m.body}
                      {m.sources.map((s, j) => (
                        <small key={j}>
                          [{j + 1}]{" "}
                          {s.invoice_id ? (
                            <a href={"#invoices/" + s.invoice_id}>{s.source}</a>
                          ) : (
                            s.source
                          )}
                        </small>
                      ))}
                    </div>
                  ))
                }
              </Async>
            ) : (
              <div className="stack">
                <Bot size={32} />
                <b>Start with a question</b>
                {[
                  "Why was this invoice flagged?",
                  "Compare these invoices",
                  "Explain the payment risk",
                  "Summarize this investigation",
                ].map((q) => (
                  <button key={q} onClick={() => ask(q)}>
                    {q}
                  </button>
                ))}
              </div>
            )}
            {busy && <p role="status">Checking evidence…</p>}
          </div>
          <form onSubmit={submit} className="row pad">
            <input
              value={question}
              maxLength={500}
              onChange={(e) => ask(e.target.value)}
              placeholder="Ask about the selected records"
              aria-label="Question"
            />
            <button
              className="primary"
              aria-label="Send question"
              disabled={
                busy ||
                (!tid && !ids.length && !cid) ||
                question.trim().length < 2
              }
            >
              <Send />
            </button>
          </form>
        </Panel>
      </div>
    </>
  );
}
