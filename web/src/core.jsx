import React, {
  useEffect,
  useState,
  createContext,
  useContext,
  useRef,
} from "react";
import {
  LoaderCircle,
  Inbox,
  ArrowLeft,
  ArrowRight,
  X,
  UploadCloud,
  ChevronRight,
  FileText,
} from "lucide-react";
export const isDemo = import.meta.env.VITE_DEMO === "true";
export const Session = createContext();
export const useApp = () => useContext(Session);
export const base = (import.meta.env.VITE_API_URL || "") + "/api/v1";
let auth = {};
export function credentials(token, wid) {
  auth = token ? { Authorization: "Bearer " + token, "X-Workspace": wid } : {};
}
export async function api(
  path,
  { method = "GET", body, headers = {}, raw = false, ...options } = {},
) {
  let form = body instanceof FormData;
  let res;
  try {
    res = await fetch(base + path, {
      method,
      headers: {
        ...auth,
        ...(body && !form ? { "Content-Type": "application/json" } : {}),
        ...headers,
      },
      body: form ? body : JSON.stringify(body),
      ...options,
    });
  } catch (e) {
    if (e.name === "AbortError") throw e;
    throw Error("The API is unreachable. Check your connection and retry.");
  }
  if (res.status === 401 && auth.Authorization)
    window.dispatchEvent(new Event("expired"));
  if (!res.ok) {
    let data = await res.json().catch(() => ({}));
    throw Error(data.detail || "Request failed (" + res.status + ")");
  }
  return raw ? res.blob() : res.json();
}
export function useData(path, interval = 0) {
  const { tick } = useApp();
  const [state, set] = useState({}),
    [reload, bump] = useState(0);
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    let timer;
    async function load() {
      try {
        const data = await api(path, { signal: controller.signal });
        if (!controller.signal.aborted) set({ path, data });
      } catch (e) {
        if (!controller.signal.aborted) set({ path, error: e.message });
      }
      if (interval && !controller.signal.aborted)
        timer = setTimeout(load, interval);
    }
    load();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [path, tick, interval, reload]);
  const result = state.path === path ? state : {};
  return { ...result, retry: () => bump(reload + 1) };
}
export const go = (path) => {
  location.hash = path;
};
export function Async({ state, children }) {
  if (state.error)
    return (
      <div className="empty" role="alert">
        {state.error}
        <button onClick={state.retry}>Try again</button>
      </div>
    );
  if (state.data === undefined)
    return (
      <div className="empty" role="status">
        <LoaderCircle className="spin" />
        Loading…
      </div>
    );
  return children(state.data);
}
export function Brand() {
  return (
    <div className="brand">
      <img src="/mark.svg" alt="" />
      <span>
        Invoice<span>Guard</span>
      </span>
    </div>
  );
}
export function Title({ title, sub, children }) {
  return (
    <div className="title">
      <div>
        <h1>{title}</h1>
        <p>{sub}</p>
      </div>
      <div className="row wrap">{children}</div>
    </div>
  );
}
export function Empty({ children }) {
  return (
    <div className="empty">
      <Inbox size={29} />
      {children}
    </div>
  );
}
export const fmt = (d) =>
  d
    ? new Date(d).toLocaleDateString("en-GB", {
        month: "short",
        day: "numeric",
        year: "numeric",
      })
    : "—";
export const time = (d) =>
  new Date(d).toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
  });
export const money = (v, c) =>
  v == null
    ? "—"
    : new Intl.NumberFormat(c === "INR" ? "en-IN" : "en-US", {
        style: "currency",
        currency: c || "INR",
        maximumFractionDigits: 2,
      }).format(v);
export const initials = (s) =>
  s
    ?.trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0])
    .join("")
    .toUpperCase() || "?";
export const label = (s) =>
  (s || "").replaceAll("_", " ").replace(/^./, (s) => s.toUpperCase());
export function Badge({ value }) {
  return (
    <span className={"badge " + value}>
      <i />
      {label(value)}
    </span>
  );
}
export function Panel({ title, action, children, cls = "" }) {
  return (
    <section className={"panel " + cls}>
      {title && (
        <div className="panelTitle">
          <h2>{title}</h2>
          {action}
        </div>
      )}
      {children}
    </section>
  );
}
export function Action({ onClick, children, disabled, ...props }) {
  const [busy, setBusy] = useState(false);
  const { notify } = useApp();
  return (
    <button
      {...props}
      disabled={disabled || busy}
      onClick={async (e) => {
        setBusy(true);
        try {
          await onClick(e);
        } catch (error) {
          notify(error.message, true);
        } finally {
          setBusy(false);
        }
      }}
    >
      {busy ? <LoaderCircle className="spin" size={16} /> : null}
      {children}
    </button>
  );
}
export function Modal({ title, close, children }) {
  const ref = useRef();
  useEffect(() => {
    const dlg = ref.current;
    dlg.showModal();
    return () => dlg.close();
  }, []);
  return (
    <dialog aria-label={title} ref={ref} onCancel={close}>
      <div className="panelTitle">
        <h2>{title}</h2>
        <button className="icon" aria-label="Close" onClick={close}>
          <X />
        </button>
      </div>
      <div className="pad">{children}</div>
    </dialog>
  );
}
export function Pager({ offset, change, count, size = 25 }) {
  return (
    <div className="pager">
      <span>
        {count ? offset + 1 : 0}–{offset + count}
      </span>
      <button disabled={!offset} onClick={() => change(offset - size)}>
        <ArrowLeft />
        Previous
      </button>
      <button disabled={count < size} onClick={() => change(offset + size)}>
        Next
        <ArrowRight />
      </button>
    </div>
  );
}
export async function download(id, name) {
  const blob = await api("/files/" + id + "/download", { raw: true });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name + "." + blob.type.split("/")[1];
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
export function Upload({ close, cid }) {
  const { refresh, notify } = useApp();
  const [file, set] = useState(null),
    [err, error] = useState(""),
    [busy, lock] = useState(false),
    [drag, over] = useState(false);
  const key = useRef();
  function choose(f) {
    error("");
    if (!f) return;
    if (
      f.size > 10 * 1024 * 1024 ||
      !["image/jpeg", "image/png", "application/pdf"].includes(f.type)
    ) {
      set(null);
      error("Select a PDF, JPG or PNG up to 10 MiB.");
      return;
    }
    set(f);
    key.current = crypto.randomUUID();
  }
  async function submit(e) {
    e.preventDefault();
    lock(true);
    error("");
    try {
      let data = new FormData();
      data.append("file", file);
      const response = await api(
        cid ? "/investigations/" + cid + "/evidence" : "/invoices",
        {
          method: "POST",
          body: data,
          headers: { "Idempotency-Key": key.current },
        },
      );
      notify(cid ? "Evidence attached" : "Invoice queued for analysis");
      refresh();
      close();
      if (!cid) go("invoices/" + response.id);
    } catch (e) {
      error(e.message);
    } finally {
      lock(false);
    }
  }
  return (
    <Modal
      title={cid ? "Attach evidence" : "Upload invoice"}
      close={() => !busy && close()}
    >
      <form onSubmit={submit}>
        <label
          className={"drop " + (drag ? "over" : "")}
          onDragOver={(e) => {
            e.preventDefault();
            over(true);
          }}
          onDragLeave={() => over(false)}
          onDrop={(e) => {
            e.preventDefault();
            over(false);
            choose(e.dataTransfer.files[0]);
          }}
        >
          <UploadCloud size={34} />
          <b>{file ? file.name : "Drop a file or click to browse"}</b>
          <span>PDF, JPG or PNG · 10 MiB max · Up to 10 pages</span>
          <input
            type="file"
            accept=".pdf,.jpg,.jpeg,.png"
            aria-label="Select document"
            onChange={(e) => choose(e.target.files[0])}
          />
        </label>
        {isDemo ? (
          <div className="demo-note">
            <strong>Demo workspace · Use fictional documents only.</strong>
            <p>
              Never upload real invoices, personal details or payment
              information.
            </p>
            {!cid && (
              <div>
                <a href="/examples/sample-1.pdf" download>
                  Reference PDF
                </a>
                {" · "}
                <a href="/examples/sample-8.pdf" download>
                  Changed payment PDF
                </a>
                <p>
                  Upload the reference first and set it as the vendor reference.
                  Then upload the second PDF to compare.
                </p>
              </div>
            )}
          </div>
        ) : (
          <p>
            Only upload documents you have permission to review. Use synthetic
            data in a demo.
          </p>
        )}
        {err && (
          <p className="err" role="alert">
            {err}
          </p>
        )}
        <button className="primary full" disabled={!file || busy}>
          {busy ? "Validating…" : cid ? "Attach file" : "Upload & analyze"}
        </button>
      </form>
    </Modal>
  );
}
export function Table({ rows }) {
  if (!rows.length) return <Empty>No matching invoices yet.</Empty>;
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {[
              "Invoice",
              "Vendor",
              "Uploaded",
              "Amount",
              "Risk score",
              "Risk level",
              "",
            ].map((x) => (
              <th key={x}>{x}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((i) => (
            <tr key={i.id} onClick={() => go("invoices/" + i.id)}>
              <td>
                <a href={"#invoices/" + i.id}>
                  <FileText />
                  {i.number?.toUpperCase() || i.id.slice(0, 8)}
                </a>
              </td>
              <td>{i.vendor || "Under review"}</td>
              <td>{fmt(i.created_at)}</td>
              <td>{money(i.amount, i.currency)}</td>
              <td>
                {i.score != null ? (
                  <div className={"meter " + i.band}>
                    <i>
                      <em style={{ width: i.score + "%" }} />
                    </i>
                    {i.score}
                  </div>
                ) : (
                  "—"
                )}
              </td>
              <td>
                <Badge value={i.band || i.status} />
              </td>
              <td>
                <ChevronRight size={15} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
