import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowRight,
  AtSign,
  Activity,
  LayoutDashboard,
  Files,
  FolderOpen,
  Landmark,
  MessageSquareText,
  UsersRound,
  LogOut,
  Sun,
  Moon,
  Menu,
  Bell,
  X,
  Search,
  ChevronsUpDown,
  ChevronRight,
  ShieldCheck,
  LockKeyhole,
  Check,
  FileCheck2,
  ArrowUpRight,
  TriangleAlert,
  ScanLine,
  LoaderCircle,
} from "lucide-react";
import "@fontsource-variable/inter";
import "@fontsource-variable/manrope";
import "./style.css";
import {
  Brand,
  isDemo,
  Session,
  useApp,
  credentials,
  api,
  Async,
  useData,
  go,
  fmt,
  time,
  initials,
  Title,
  Panel,
  Action,
  Upload,
  Modal,
  Empty,
  Pager,
} from "./core";
import { Dashboard, Listing, Vendor, Feed } from "./overview";
import { Invoice, NewCase, CasePage, Assistant } from "./work";
function Auth({ onLogin, expired }) {
  const [register, mode] = useState(false),
    [err, error] = useState(""),
    [busy, set] = useState(false);
  async function submit(e) {
    e.preventDefault();
    set(true);
    error("");
    try {
      const body = Object.fromEntries(new FormData(e.target));
      const data = await api("/auth/" + (register ? "register" : "login"), {
        body,
        method: "POST",
      });
      onLogin(data);
    } catch (e) {
      error(e.message);
    } finally {
      set(false);
    }
  }
  return (
    <div className="auth">
      <div className="splash">
        <Brand />
        <div className="intro">
          <div className="art" aria-hidden="true">
            <div className="paper">
              <div>
                <FileCheck2 />
                <b>Invoice review</b>
                <span />
              </div>
              <hr />
              <i />
              <i />
              <i />
              <i />
              <div className="beam" />
            </div>
            <div className="seal">
              <ShieldCheck strokeWidth={1.45} />
            </div>
            <div className="tinyCard">
              <ScanLine />
              Document analysis
            </div>
          </div>
          <h1>Follow the evidence.</h1>
          <p>
            Review suspicious invoices, trace payment changes and keep every
            investigation in one place.
          </p>
        </div>
        <div className="signature">
          Scam &amp; Invoice Investigation Workspace
        </div>
      </div>
      <main>
        <form onSubmit={submit} className="login">
          <div className="mobileBrand">
            <Brand />
          </div>
          <div className="tile">
            <LockKeyhole size={22} />
          </div>
          <h1>{register ? "Create your workspace" : "Welcome back"}</h1>
          <p>
            {register
              ? "Start a private workspace for your invoice reviews."
              : "Sign in to your investigation workspace."}
          </p>
          {isDemo && (
            <div className="demo-note">
              <strong>Public demo</strong>
              <div>
                Use a fictional name, an example.org email and a unique test
                password. Use sample documents only.
              </div>
            </div>
          )}
          {register && (
            <label>
              Full name
              <input
                name="name"
                required
                autoComplete="name"
                maxLength={80}
                placeholder="Your name"
              />
            </label>
          )}
          <label>
            Email address
            <input
              name="email"
              required
              type="email"
              autoComplete="email"
              maxLength={254}
              placeholder="you@company.com"
            />
          </label>
          <label>
            Password
            <input
              name="password"
              type="password"
              autoComplete={register ? "new-password" : "current-password"}
              minLength={12}
              required
              maxLength={128}
              placeholder={
                register ? "At least 12 characters" : "Enter your password"
              }
            />
          </label>
          {(err || expired) && (
            <div role="alert" className="err">
              {err || "Your session expired. Please sign in again."}
            </div>
          )}
          <button disabled={busy} className="primary full">
            {busy ? (
              <LoaderCircle className="spin" />
            ) : register ? (
              "Create account"
            ) : (
              "Sign in"
            )}
            <ArrowRight />
          </button>
          <div className="switch">
            {register ? "Already have an account?" : "New to InvoiceGuard?"}{" "}
            <button
              type="button"
              className="link"
              onClick={() => {
                mode(!register);
                error("");
              }}
            >
              {register ? "Sign in" : "Create account"}
            </button>
          </div>
        </form>
      </main>
    </div>
  );
}
function Team() {
  const { refresh, notify } = useApp();
  const list = useData("/members");
  const [email, set] = useState(""),
    [role, choose] = useState("viewer");
  return (
    <>
      <Title
        title="Workspace members"
        sub="Grant or revoke access for registered accounts."
      />
      <Panel title="Manage access">
        <div className="filters">
          <input
            aria-label="Member email"
            type="email"
            placeholder="Account email"
            value={email}
            onChange={(e) => set(e.target.value)}
          />
          <select
            aria-label="Member role"
            value={role}
            onChange={(e) => choose(e.target.value)}
          >
            <option value="viewer">Viewer</option>
            <option value="investigator">Investigator</option>
          </select>
          <Action
            disabled={!email.includes("@")}
            className="primary"
            onClick={async () => {
              await api("/members", { method: "POST", body: { role, email } });
              refresh();
              set("");
              notify("Access updated");
            }}
          >
            Save access
          </Action>
        </div>
        <Async state={list}>
          {(rows) =>
            rows.map((m) => (
              <div className="feed" key={m.id}>
                <span className="avatar">{initials(m.name)}</span>
                <div>
                  <b>{m.name}</b>
                  <small>{m.email}</small>
                </div>
                <span className="muted">{m.role}</span>
                {m.role !== "owner" && (
                  <Action
                    onClick={async () => {
                      if (
                        window.confirm("Revoke access for " + m.email + "?")
                      ) {
                        await api("/members/" + m.id, { method: "DELETE" });
                        refresh();
                      }
                    }}
                  >
                    Remove
                  </Action>
                )}
              </div>
            ))
          }
        </Async>
      </Panel>
    </>
  );
}
function Notifications({ close }) {
  const { refresh } = useApp();
  let notes = useData("/notifications");
  return (
    <Modal title="Notifications" close={close}>
      <Async state={notes}>
        {(rows) =>
          rows.length ? (
            rows.map((n) => (
              <Action
                className="thread"
                key={n.id}
                onClick={async () => {
                  if (!n.seen)
                    await api("/notifications/" + n.id, { method: "PATCH" });
                  refresh();
                  close();
                  go("invoices/" + n.invoice_id);
                }}
              >
                {!n.seen && <i className="dot" />}
                {n.body} · {fmt(n.created_at)}
              </Action>
            ))
          ) : (
            <Empty>You’re all caught up.</Empty>
          )
        }
      </Async>
    </Modal>
  );
}
function Audit() {
  const [offset, move] = useState(0),
    state = useData("/audit?offset=" + offset);
  return (
    <>
      <Title title="Audit log" sub="Workspace activity, most recent first." />
      <Panel>
        <Async state={state}>
          {(rows) => (
            <>
              <Feed rows={rows} />
              <Pager count={rows.length} offset={offset} change={move} />
            </>
          )}
        </Async>
      </Panel>
    </>
  );
}
const navigation = [
  ["overview", "Overview", LayoutDashboard],
  ["invoices", "Invoices", Files],
  ["cases", "Investigations", FolderOpen],
  ["vendors", "Vendors", Landmark],
  ["assistant", "AI assistant", MessageSquareText],
  ["audit", "Audit log", Activity],
  ["members", "Members", UsersRound],
];
function Workspace({ user, logout, switchTo, dark, theme }) {
  const [path, route] = useState(location.hash.slice(1) || "overview"),
    [up, show] = useState(false),
    [menu, toggle] = useState(false),
    [alerts, bell] = useState(false);
  const [tick, bump] = useState(0),
    [toast, tell] = useState(null);
  const search = useRef(),
    timer = useRef();
  const [part, query] = path.split("?"),
    [type, id] = part.split("/"),
    params = new URLSearchParams(query);
  const canWrite = user.role !== "viewer";
  const nav = navigation.filter(([key]) =>
    ["audit", "members"].includes(key)
      ? user.role === "owner"
      : key === "assistant"
        ? canWrite
        : true,
  );
  const current = nav.find(
    ([key]) => key === (type === "new" ? "cases" : type),
  );
  function notify(text, error = false) {
    tell({ text, error });
    clearTimeout(timer.current);
    timer.current = setTimeout(() => tell(null), 4200);
  }
  const context = {
    user,
    canWrite,
    tick,
    notify,
    refresh: () => bump((x) => x + 1),
    upload: () => show(true),
  };
  useEffect(() => {
    const change = () => {
      route(location.hash.slice(1) || "overview");
      toggle(false);
      bump((x) => x + 1);
      window.scrollTo(0, 0);
    };
    const keys = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "k") {
        e.preventDefault();
        search.current.focus();
      }
      if (e.key === "Escape") toggle(false);
    };
    window.addEventListener("hashchange", change);
    window.addEventListener("keydown", keys);
    return () => {
      removeEventListener("hashchange", change);
      removeEventListener("keydown", keys);
      clearTimeout(timer.current);
    };
  }, []);
  let page =
    type === "overview" ? (
      <Dashboard />
    ) : ["invoices", "vendors", "cases"].includes(type) ? (
      !id ? (
        <Listing type={type} params={params} />
      ) : type === "invoices" ? (
        <Invoice id={id} />
      ) : type === "cases" ? (
        <CasePage id={id} />
      ) : (
        <Vendor id={id} />
      )
    ) : type === "new" ? (
      <NewCase initial={params.get("invoice")} />
    ) : type === "assistant" ? (
      <Assistant params={params} />
    ) : type === "members" ? (
      <Team />
    ) : (
      <Audit />
    );
  return (
    <Session.Provider value={context}>
      <Shell
        {...{
          menu,
          toggle,
          nav,
          current,
          path,
          page,
          search,
          dark,
          theme,
          alerts,
          bell,
          logout,
          switchTo,
        }}
      />
      {up && <Upload close={() => show(false)} />}
      {alerts && <Notifications close={() => bell(false)} />}
      {toast && (
        <div className={"toast " + (toast.error ? "error" : "")} role="status">
          {toast.error ? <TriangleAlert /> : <Check />}
          {toast.text}
        </div>
      )}
    </Session.Provider>
  );
}
function Shell({
  menu,
  toggle,
  nav,
  current,
  path,
  page,
  search,
  dark,
  theme,
  alerts,
  bell,
  logout,
  switchTo,
}) {
  const ctx = useApp(),
    { user } = ctx;
  const dash = useData("/dashboard", 25000);
  return (
    <div className="app">
      {menu && (
        <button
          className="scrim"
          aria-label="Close menu"
          onClick={() => toggle(false)}
        />
      )}
      <aside className={menu ? "visible" : ""}>
        <a href="#overview">
          <Brand />
        </a>
        <label className="workspace">
          <span className="avatar">{initials(user.name)}</span>
          <span>
            <b>
              {user.workspaces.find((w) => w.id === user.workspace_id)?.name}
            </b>
            <small>{user.role}</small>
          </span>
          <ChevronsUpDown />
          <select
            aria-label="Switch workspace"
            value={user.workspace_id}
            onChange={(e) => switchTo(e.target.value)}
          >
            {user.workspaces.map((w) => (
              <option key={w.id} value={w.id}>
                {w.name}
              </option>
            ))}
          </select>
        </label>
        <nav>
          {nav.map(([key, name, Icon], i) => (
            <React.Fragment key={key}>
              {[0, 5].includes(i) && (
                <small>{i ? "Administration" : "Workspace"}</small>
              )}
              <a
                href={"#" + key}
                aria-current={current?.[0] === key ? "page" : undefined}
                onClick={() => toggle(false)}
              >
                <Icon />
                {name}
              </a>
            </React.Fragment>
          ))}
        </nav>
        <div className="grow" />
        <div className="profile">
          <span className="avatar">{initials(user.name)}</span>
          <div>
            <b>{user.name}</b>
            <small>{user.email}</small>
          </div>
          <Action
            aria-label="Sign out"
            title="Sign out"
            className="icon"
            onClick={logout}
          >
            <LogOut />
          </Action>
        </div>
      </aside>
      <main>
        <header>
          <button
            className="icon hamburger"
            aria-label="Open menu"
            onClick={() => toggle(true)}
          >
            <Menu />
          </button>
          <span className="crumb">
            Workspace <ChevronRight />
            {current?.[1] || "Access"}
          </span>
          <span className="grow" />
          <form
            className="search"
            onSubmit={(e) => {
              e.preventDefault();
              go("invoices?q=" + encodeURIComponent(search.current.value));
              search.current.value = "";
            }}
          >
            <Search />
            <input
              placeholder="Search invoices…"
              ref={search}
              aria-label="Search invoices"
            />
            <kbd>Ctrl K</kbd>
          </form>
          <button
            aria-label="Toggle theme"
            className="icon"
            onClick={() => theme(!dark)}
          >
            {dark ? <Sun /> : <Moon />}
          </button>
          <button
            aria-label="Notifications"
            className="icon"
            onClick={() => bell(true)}
          >
            <Bell />
            {dash.data?.unread > 0 && <i />}
          </button>
        </header>
        <Session.Provider value={{ ...ctx, dash }}>
          <div className="content" key={path}>
            {current ? (
              page
            ) : (
              <Empty>
                Page unavailable for your role.{" "}
                <a href="#overview">Back to overview</a>
              </Empty>
            )}
          </div>
        </Session.Provider>
      </main>
    </div>
  );
}
function App() {
  const [session, set] = useState(null),
    [expired, expire] = useState(false),
    [dark, theme] = useState(localStorage.getItem("mode") === "dark");
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.setItem("mode", dark ? "dark" : "light");
  }, [dark]);
  useEffect(() => {
    function invalid() {
      credentials();
      set(null);
      expire(true);
    }
    window.addEventListener("expired", invalid);
    let timer;
    if (session)
      timer = setTimeout(
        invalid,
        Math.max(0, new Date(session.expires_at) - Date.now()),
      );
    return () => {
      window.removeEventListener("expired", invalid);
      clearTimeout(timer);
    };
  }, [session]);
  function enter(data) {
    credentials(data.token, data.user.workspace_id);
    expire(false);
    set(data);
  }
  async function logout() {
    await api("/auth/logout", { method: "POST" });
    credentials();
    set(null);
    go("overview");
  }
  async function switchTo(wid) {
    const membership = session.user.workspaces.find((w) => w.id === wid);
    if (membership) {
      go("overview");
      enter({
        ...session,
        user: { ...session.user, workspace_id: wid, role: membership.role },
      });
    }
  }
  return session ? (
    <Workspace
      key={session.user.workspace_id}
      {...{ user: session.user, logout, switchTo, dark, theme }}
    />
  ) : (
    <Auth onLogin={enter} expired={expired} />
  );
}
createRoot(document.getElementById("root")).render(<App />);
