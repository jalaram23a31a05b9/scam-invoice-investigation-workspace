import React, { useState } from "react";
import {
  FileText,
  ShieldAlert,
  ShieldX,
  Clock3,
  Upload,
  Plus,
  ArrowUpRight,
  ArrowRight,
  Search,
  ChevronRight,
  Landmark,
} from "lucide-react";
import {
  useApp,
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
  Pager,
  initials,
} from "./core";
export const levels = ["Low", "Medium", "High", "Critical"];
export const colors = ["#25a389", "#edb84b", "#ec8555", "#da5368"];
export function Summary({ data }) {
  return (
    <div className="metrics">
      {[
        [FileText, "Invoices analyzed", "analyzed", "invoices"],
        [
          ShieldAlert,
          "Suspicious invoices",
          "suspicious",
          "invoices?flagged=1",
        ],
        [ShieldX, "High-risk cases", "high", "cases?high=1"],
        [Clock3, "Pending cases", "pending", "cases?pending=1"],
      ].map(([Icon, name, key, path], i) => (
        <a key={name} className={"metric m" + i} href={"#" + path}>
          <div className="row">
            <span className="tile">
              <Icon />
            </span>
            {name}
          </div>
          <div>
            {data[key]}
            <ArrowUpRight />
          </div>
        </a>
      ))}
    </div>
  );
}
function Charts({ data }) {
  let sum = 0;
  const stops = levels
    .map((l, i) => {
      let start = sum;
      sum += (data.bands[l] / (data.analyzed || 1)) * 100;
      return colors[i] + " " + start + "% " + sum + "%";
    })
    .join(",");
  let max = Math.max(4, ...data.months.flatMap((m) => [m.opened, m.closed]));
  max = Math.ceil(max / 4) * 4;
  return (
    <div className="charts">
      <Panel
        title="Investigation activity"
        action={<span className="muted">Last 6 months · UTC</span>}
      >
        <div className="keys">
          <span>
            <i />
            Opened
          </span>
          <span>
            <i />
            Closed
          </span>
        </div>
        <div className="plot">
          {[0, 1, 2, 3, 4].map((i) => (
            <div className="gridline" style={{ bottom: 25 * i + "%" }} key={i}>
              <small>{(max * i) / 4}</small>
            </div>
          ))}
          {data.months.map((m) => (
            <div
              className="month"
              key={m.month}
              title={
                m.month + ": " + m.opened + " opened, " + m.closed + " closed"
              }
            >
              <div style={{ height: (m.opened / max) * 100 + "%" }}>
                <span>{m.opened || ""}</span>
              </div>
              <div style={{ height: (m.closed / max) * 100 + "%" }}>
                <span>{m.closed || ""}</span>
              </div>
              <small>
                {new Date(m.month + "-02").toLocaleString("en", {
                  month: "short",
                })}
              </small>
              <span className="sr">
                {m.opened} opened, {m.closed} closed
              </span>
            </div>
          ))}
        </div>
      </Panel>
      <Panel title="Risk distribution">
        <div className="distribution">
          <div
            className="ring"
            style={{
              background: sum ? "conic-gradient(" + stops + ")" : "var(--line)",
            }}
          >
            <div>
              <b>{data.analyzed}</b>Invoices
            </div>
          </div>
          <div className="legend">
            {levels.map((l, i) => (
              <div key={l}>
                <i style={{ background: colors[i] }} />
                {l}
                <b>{data.bands[l]}</b>
                <small>
                  {Number(
                    ((data.bands[l] / (data.analyzed || 1)) * 100).toFixed(1),
                  )}
                  %
                </small>
              </div>
            ))}
          </div>
        </div>
      </Panel>
    </div>
  );
}
export function Feed({ rows }) {
  return rows.length ? (
    rows.map((r) => (
      <div key={r.id} className="feed">
        <span className="avatar">{initials(r.name)}</span>
        <div>
          <b>{r.action}</b>
          <small>{r.name}</small>
        </div>
        <small>
          {fmt(r.created_at)} · {time(r.created_at)}
        </small>
      </div>
    ))
  ) : (
    <Empty>No recent activity</Empty>
  );
}
export function Dashboard() {
  const { dash, upload, canWrite } = useApp();
  const list = useData("/invoices?limit=5", 12000);
  return (
    <>
      <Title
        title="Overview"
        sub="Monitor invoice risk and track investigations."
      >
        {canWrite && (
          <button className="primary" onClick={upload}>
            <Upload />
            Upload invoice
          </button>
        )}
      </Title>
      <Async state={dash}>
        {(d) => (
          <>
            <Summary data={d} />
            <Charts data={d} />
            <Panel
              title="Recent invoices"
              action={
                <a href="#invoices">
                  View all <ArrowRight />
                </a>
              }
            >
              <Async state={list}>{(rows) => <Table rows={rows} />}</Async>
            </Panel>
            <Panel title="Recent activity">
              <Feed rows={d.recent} />
            </Panel>
          </>
        )}
      </Async>
    </>
  );
}
export function Listing({ type, params }) {
  const [q, setQ] = useState(params.get("q") || ""),
    [filter, setFilter] = useState(
      params.has("flagged")
        ? "Suspicious"
        : params.has("high")
          ? "High risk"
          : params.has("pending")
            ? "Pending"
            : "",
    ),
    [offset, move] = useState(0);
  const { upload, canWrite } = useApp();
  let invoices = type === "invoices",
    vendors = type === "vendors";
  const query = new URLSearchParams({ q, offset, limit: 25 });
  if (filter === "Suspicious") query.set("flagged", "true");
  else if (filter === "Pending") query.set("pending", "true");
  else if (filter === "High risk") query.set("high", "true");
  else if (filter) query.set(invoices ? "band" : "status", filter);
  const resource = useData(
    "/" + (type === "cases" ? "investigations" : type) + "?" + query,
    invoices ? 10000 : 0,
  );
  return (
    <>
      <Title
        title={type === "cases" ? "Investigations" : label(type)}
        sub={
          invoices
            ? "Review uploaded documents and their risk indicators."
            : vendors
              ? "Compare vendor references and invoice history."
              : "Organize evidence, decisions and follow-up."
        }
      >
        {canWrite && !vendors && (
          <button
            className="primary"
            onClick={invoices ? upload : () => go("new")}
          >
            <Plus />
            {invoices ? "Upload invoice" : "New case"}
          </button>
        )}
      </Title>
      <Panel>
        <div className="filters">
          <label className="search">
            <Search />
            <input
              value={q}
              onChange={(e) => {
                setQ(e.target.value);
                move(0);
              }}
              placeholder={
                invoices ? "Search invoice or vendor" : "Search " + type
              }
              aria-label={"Search " + type}
            />
          </label>
          {!vendors && (
            <select
              aria-label="Filter"
              value={filter}
              onChange={(e) => {
                setFilter(e.target.value);
                move(0);
              }}
            >
              <option value="">
                All {invoices ? "risk levels" : "statuses"}
              </option>
              {(invoices
                ? [...levels, "Unscored", "Suspicious"]
                : [
                    "open",
                    "investigating",
                    "waiting",
                    "closed",
                    "Pending",
                    "High risk",
                  ]
              ).map((x) => (
                <option value={x} key={x}>
                  {label(x)}
                </option>
              ))}
            </select>
          )}
        </div>
        <Async state={resource}>
          {(rows) => (
            <>
              {invoices ? (
                <Table rows={rows} />
              ) : !rows.length ? (
                <Empty>No {type} to display.</Empty>
              ) : (
                rows.map((r) => (
                  <a className="item" href={"#" + type + "/" + r.id} key={r.id}>
                    <span className="tile">
                      {vendors ? <Landmark /> : <FileText />}
                    </span>
                    <div>
                      <b>{r.name || r.title}</b>
                      <small>
                        {r.count} invoice(s) · {fmt(r.updated || r.last_seen)}
                      </small>
                    </div>
                    <span className="grow" />
                    {vendors ? (
                      <span>{r.flagged} flagged</span>
                    ) : (
                      <>
                        <span>Peak score {r.highest ?? "—"}</span>
                        <Badge value={r.status} />
                      </>
                    )}
                    <ChevronRight />
                  </a>
                ))
              )}
              <Pager count={rows.length} offset={offset} change={move} />
            </>
          )}
        </Async>
      </Panel>
    </>
  );
}
export function Vendor({ id }) {
  const [offset, set] = useState(0);
  const v = useData("/vendors/" + id),
    rows = useData("/invoices?vendor_id=" + id + "&offset=" + offset);
  return (
    <>
      <a href="#vendors">← Vendors</a>
      <Async state={v}>
        {(x) => (
          <Title
            title={x.name}
            sub={
              x.reference
                ? "Reference confirmed " +
                  fmt(x.reference.date) +
                  " · Account ending " +
                  (x.reference.account_suffix || "unknown")
                : "No approved payment reference."
            }
          >
            {x.reference && (
              <a href={"#invoices/" + x.reference.invoice}>
                Reference invoice <ArrowRight />
              </a>
            )}
          </Title>
        )}
      </Async>
      <Panel title="Invoice history">
        <Async state={rows}>
          {(r) => (
            <>
              <Table rows={r} />
              <Pager count={r.length} change={set} offset={offset} />
            </>
          )}
        </Async>
      </Panel>
    </>
  );
}
