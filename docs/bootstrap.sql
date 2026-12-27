-- Use only in an empty database with a fresh reviewapp runtime role name.
BEGIN;
CREATE ROLE reviewapp LOGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL,
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE rate_limits (
    key VARCHAR(90) NOT NULL,
    hits INTEGER NOT NULL,
    until TIMESTAMP WITH TIME ZONE NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (key)
);

CREATE INDEX ix_rate_limits_created_at ON rate_limits (created_at);

CREATE INDEX ix_rate_limits_until ON rate_limits (until);

CREATE TABLE roles (
    name VARCHAR(20) NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (name)
);

CREATE INDEX ix_roles_created_at ON roles (created_at);

CREATE TABLE users (
    email VARCHAR(254) NOT NULL,
    name VARCHAR(80) NOT NULL,
    password_hash TEXT NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (email)
);

CREATE INDEX ix_users_created_at ON users (created_at);

CREATE TABLE workspaces (
    name VARCHAR(100) NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id)
);

CREATE INDEX ix_workspaces_created_at ON workspaces (created_at);

CREATE TABLE audit_logs (
    actor UUID NOT NULL,
    action VARCHAR(100) NOT NULL,
    target UUID,
    workspace_id UUID NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(actor) REFERENCES users (id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (workspace_id, id)
);

CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at);

CREATE INDEX ix_audit_logs_workspace_id ON audit_logs (workspace_id);

CREATE TABLE files (
    key VARCHAR(80) NOT NULL,
    media VARCHAR(60) NOT NULL,
    size INTEGER NOT NULL,
    digest VARCHAR(64) NOT NULL,
    actor UUID NOT NULL,
    workspace_id UUID NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(actor) REFERENCES users (id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (key),
    UNIQUE (workspace_id, id)
);

CREATE INDEX ix_files_created_at ON files (created_at);

CREATE INDEX ix_files_workspace_id ON files (workspace_id);

CREATE TABLE investigations (
    title VARCHAR(150) NOT NULL,
    status VARCHAR(30) NOT NULL,
    version INTEGER NOT NULL,
    actor UUID NOT NULL,
    updated TIMESTAMP WITH TIME ZONE NOT NULL,
    workspace_id UUID NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(actor) REFERENCES users (id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (workspace_id, id)
);

CREATE INDEX ix_investigations_created_at ON investigations (created_at);

CREATE INDEX ix_investigations_status ON investigations (status);

CREATE INDEX ix_investigations_workspace_id ON investigations (workspace_id);

CREATE TABLE memberships (
    workspace_id UUID NOT NULL,
    user_id UUID NOT NULL,
    role VARCHAR(20) NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(role) REFERENCES roles (name),
    FOREIGN KEY(user_id) REFERENCES users (id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (workspace_id, user_id)
);

CREATE INDEX ix_memberships_created_at ON memberships (created_at);

CREATE INDEX ix_memberships_user_id ON memberships (user_id);

CREATE INDEX ix_memberships_workspace_id ON memberships (workspace_id);

CREATE TABLE sessions (
    user_id UUID NOT NULL,
    expires TIMESTAMP WITH TIME ZONE NOT NULL,
    revoked BOOLEAN NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_sessions_created_at ON sessions (created_at);

CREATE INDEX ix_sessions_expires ON sessions (expires);

CREATE INDEX ix_sessions_user_id ON sessions (user_id);

CREATE TABLE vendors (
    name VARCHAR(180) NOT NULL,
    normalized VARCHAR(180) NOT NULL,
    workspace_id UUID NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (workspace_id, id),
    UNIQUE (workspace_id, normalized)
);

CREATE INDEX ix_vendors_created_at ON vendors (created_at);

CREATE INDEX ix_vendors_workspace_id ON vendors (workspace_id);

CREATE TABLE chat_conversations (
    actor UUID NOT NULL,
    case_id UUID,
    invoices JSONB NOT NULL,
    workspace_id UUID NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(actor) REFERENCES users (id),
    FOREIGN KEY(workspace_id, case_id) REFERENCES investigations (workspace_id, id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (workspace_id, id)
);

CREATE INDEX ix_chat_conversations_actor ON chat_conversations (actor);

CREATE INDEX ix_chat_conversations_created_at ON chat_conversations (created_at);

CREATE INDEX ix_chat_conversations_workspace_id ON chat_conversations (workspace_id);

CREATE TABLE evidence_files (
    case_id UUID NOT NULL,
    file_id UUID NOT NULL,
    label VARCHAR(160) NOT NULL,
    workspace_id UUID NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(workspace_id, case_id) REFERENCES investigations (workspace_id, id),
    FOREIGN KEY(workspace_id, file_id) REFERENCES files (workspace_id, id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (workspace_id, id)
);

CREATE INDEX ix_evidence_files_case_id ON evidence_files (case_id);

CREATE INDEX ix_evidence_files_created_at ON evidence_files (created_at);

CREATE INDEX ix_evidence_files_workspace_id ON evidence_files (workspace_id);

CREATE TABLE investigation_notes (
    case_id UUID NOT NULL,
    actor UUID NOT NULL,
    kind VARCHAR(32) NOT NULL,
    body TEXT NOT NULL,
    workspace_id UUID NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(actor) REFERENCES users (id),
    FOREIGN KEY(workspace_id, case_id) REFERENCES investigations (workspace_id, id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (workspace_id, id)
);

CREATE INDEX ix_investigation_notes_case_id ON investigation_notes (case_id);

CREATE INDEX ix_investigation_notes_created_at ON investigation_notes (created_at);

CREATE INDEX ix_investigation_notes_workspace_id ON investigation_notes (workspace_id);

CREATE TABLE invoices (
    file_id UUID NOT NULL,
    vendor_id UUID,
    actor UUID NOT NULL,
    request_key VARCHAR(100) NOT NULL,
    number VARCHAR(100),
    currency VARCHAR(3),
    amount NUMERIC(18, 4),
    status VARCHAR(30) NOT NULL,
    error VARCHAR(200),
    revision INTEGER NOT NULL,
    accepted BOOLEAN NOT NULL,
    workspace_id UUID NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(actor) REFERENCES users (id),
    FOREIGN KEY(workspace_id, file_id) REFERENCES files (workspace_id, id),
    FOREIGN KEY(workspace_id, vendor_id) REFERENCES vendors (workspace_id, id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (workspace_id, actor, request_key),
    UNIQUE (workspace_id, id)
);

CREATE INDEX invoice_match ON invoices (workspace_id, vendor_id, number);

CREATE INDEX ix_invoices_created_at ON invoices (created_at);

CREATE INDEX ix_invoices_vendor_id ON invoices (vendor_id);

CREATE INDEX ix_invoices_workspace_id ON invoices (workspace_id);

CREATE TABLE reports (
    case_id UUID NOT NULL,
    file_id UUID NOT NULL,
    version INTEGER NOT NULL,
    workspace_id UUID NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(workspace_id, case_id) REFERENCES investigations (workspace_id, id),
    FOREIGN KEY(workspace_id, file_id) REFERENCES files (workspace_id, id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (workspace_id, id)
);

CREATE INDEX ix_reports_case_id ON reports (case_id);

CREATE INDEX ix_reports_created_at ON reports (created_at);

CREATE INDEX ix_reports_workspace_id ON reports (workspace_id);

CREATE TABLE vendor_baselines (
    vendor_id UUID NOT NULL,
    actor UUID NOT NULL,
    details JSONB NOT NULL,
    workspace_id UUID NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(actor) REFERENCES users (id),
    FOREIGN KEY(workspace_id, vendor_id) REFERENCES vendors (workspace_id, id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (workspace_id, id)
);

CREATE INDEX ix_vendor_baselines_created_at ON vendor_baselines (created_at);

CREATE INDEX ix_vendor_baselines_vendor_id ON vendor_baselines (vendor_id);

CREATE INDEX ix_vendor_baselines_workspace_id ON vendor_baselines (workspace_id);

CREATE TABLE analysis_results (
    invoice_id UUID NOT NULL,
    version INTEGER NOT NULL,
    policy VARCHAR(48) NOT NULL,
    score INTEGER,
    band VARCHAR(12),
    assessment JSONB NOT NULL,
    workspace_id UUID NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    CHECK (score BETWEEN 0 AND 100),
    FOREIGN KEY(workspace_id, invoice_id) REFERENCES invoices (workspace_id, id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (workspace_id, id),
    UNIQUE (workspace_id, invoice_id, version)
);

CREATE INDEX ix_analysis_results_created_at ON analysis_results (created_at);

CREATE INDEX ix_analysis_results_invoice_id ON analysis_results (invoice_id);

CREATE INDEX ix_analysis_results_workspace_id ON analysis_results (workspace_id);

CREATE TABLE chat_messages (
    conversation_id UUID NOT NULL,
    role VARCHAR(16) NOT NULL,
    body TEXT NOT NULL,
    sources JSONB NOT NULL,
    workspace_id UUID NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(workspace_id, conversation_id) REFERENCES chat_conversations (workspace_id, id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (workspace_id, id)
);

CREATE INDEX ix_chat_messages_conversation_id ON chat_messages (conversation_id);

CREATE INDEX ix_chat_messages_created_at ON chat_messages (created_at);

CREATE INDEX ix_chat_messages_workspace_id ON chat_messages (workspace_id);

CREATE TABLE document_chunks (
    invoice_id UUID,
    case_id UUID,
    version INTEGER NOT NULL,
    source VARCHAR(180) NOT NULL,
    body TEXT NOT NULL,
    embedding VECTOR(384) NOT NULL,
    workspace_id UUID NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    CHECK (num_nonnulls(invoice_id,case_id)=1),
    FOREIGN KEY(workspace_id, case_id) REFERENCES investigations (workspace_id, id),
    FOREIGN KEY(workspace_id, invoice_id) REFERENCES invoices (workspace_id, id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (workspace_id, id)
);

CREATE INDEX ix_document_chunks_case_id ON document_chunks (case_id);

CREATE INDEX ix_document_chunks_created_at ON document_chunks (created_at);

CREATE INDEX ix_document_chunks_invoice_id ON document_chunks (invoice_id);

CREATE INDEX ix_document_chunks_workspace_id ON document_chunks (workspace_id);

CREATE TABLE investigation_invoices (
    case_id UUID NOT NULL,
    invoice_id UUID NOT NULL,
    workspace_id UUID NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(workspace_id, case_id) REFERENCES investigations (workspace_id, id),
    FOREIGN KEY(workspace_id, invoice_id) REFERENCES invoices (workspace_id, id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (workspace_id, case_id, invoice_id),
    UNIQUE (workspace_id, id)
);

CREATE INDEX ix_investigation_invoices_case_id ON investigation_invoices (case_id);

CREATE INDEX ix_investigation_invoices_created_at ON investigation_invoices (created_at);

CREATE INDEX ix_investigation_invoices_invoice_id ON investigation_invoices (invoice_id);

CREATE INDEX ix_investigation_invoices_workspace_id ON investigation_invoices (workspace_id);

CREATE TABLE invoice_revisions (
    invoice_id UUID NOT NULL,
    version INTEGER NOT NULL,
    actor UUID NOT NULL,
    fields JSONB NOT NULL,
    reason VARCHAR(500) NOT NULL,
    workspace_id UUID NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(actor) REFERENCES users (id),
    FOREIGN KEY(workspace_id, invoice_id) REFERENCES invoices (workspace_id, id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (workspace_id, id),
    UNIQUE (workspace_id, invoice_id, version)
);

CREATE INDEX ix_invoice_revisions_created_at ON invoice_revisions (created_at);

CREATE INDEX ix_invoice_revisions_invoice_id ON invoice_revisions (invoice_id);

CREATE INDEX ix_invoice_revisions_workspace_id ON invoice_revisions (workspace_id);

CREATE TABLE notifications (
    actor UUID NOT NULL,
    body VARCHAR(220) NOT NULL,
    invoice_id UUID NOT NULL,
    seen BOOLEAN NOT NULL,
    workspace_id UUID NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(actor) REFERENCES users (id),
    FOREIGN KEY(workspace_id, invoice_id) REFERENCES invoices (workspace_id, id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (workspace_id, id)
);

CREATE INDEX ix_notifications_actor ON notifications (actor);

CREATE INDEX ix_notifications_created_at ON notifications (created_at);

CREATE INDEX ix_notifications_workspace_id ON notifications (workspace_id);

CREATE TABLE processing_jobs (
    workspace_id UUID NOT NULL,
    invoice_id UUID NOT NULL,
    version INTEGER NOT NULL,
    attempts INTEGER NOT NULL,
    ready TIMESTAMP WITH TIME ZONE NOT NULL,
    lease UUID,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(workspace_id, invoice_id) REFERENCES invoices (workspace_id, id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (invoice_id, version)
);

CREATE INDEX ix_processing_jobs_created_at ON processing_jobs (created_at);

CREATE INDEX ix_processing_jobs_ready ON processing_jobs (ready);

CREATE TABLE risk_indicators (
    analysis_id UUID NOT NULL,
    code VARCHAR(60) NOT NULL,
    points INTEGER NOT NULL,
    explanation TEXT NOT NULL,
    action TEXT NOT NULL,
    sources JSONB NOT NULL,
    workspace_id UUID NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(workspace_id, analysis_id) REFERENCES analysis_results (workspace_id, id),
    FOREIGN KEY(workspace_id) REFERENCES workspaces (id),
    UNIQUE (workspace_id, id)
);

CREATE INDEX ix_risk_indicators_analysis_id ON risk_indicators (analysis_id);

CREATE INDEX ix_risk_indicators_created_at ON risk_indicators (created_at);

CREATE INDEX ix_risk_indicators_workspace_id ON risk_indicators (workspace_id);

GRANT USAGE ON SCHEMA public TO reviewapp;

GRANT SELECT ON alembic_version TO reviewapp;

GRANT SELECT, INSERT ON analysis_results TO reviewapp;

GRANT SELECT, INSERT ON audit_logs TO reviewapp;

GRANT SELECT, INSERT, UPDATE, DELETE ON chat_conversations TO reviewapp;

GRANT SELECT, INSERT, UPDATE, DELETE ON chat_messages TO reviewapp;

GRANT SELECT, INSERT, UPDATE, DELETE ON document_chunks TO reviewapp;

GRANT SELECT, INSERT, UPDATE, DELETE ON evidence_files TO reviewapp;

GRANT SELECT, INSERT, UPDATE, DELETE ON files TO reviewapp;

GRANT SELECT, INSERT, UPDATE, DELETE ON investigation_invoices TO reviewapp;

GRANT SELECT, INSERT, UPDATE, DELETE ON investigation_notes TO reviewapp;

GRANT SELECT, INSERT, UPDATE, DELETE ON investigations TO reviewapp;

GRANT SELECT, INSERT ON invoice_revisions TO reviewapp;

GRANT SELECT, INSERT, UPDATE, DELETE ON invoices TO reviewapp;

GRANT SELECT, INSERT, UPDATE, DELETE ON memberships TO reviewapp;

GRANT SELECT, INSERT, UPDATE, DELETE ON notifications TO reviewapp;

GRANT SELECT, INSERT, UPDATE, DELETE ON processing_jobs TO reviewapp;

GRANT SELECT, INSERT, UPDATE, DELETE ON rate_limits TO reviewapp;

GRANT SELECT, INSERT, UPDATE, DELETE ON reports TO reviewapp;

GRANT SELECT, INSERT ON risk_indicators TO reviewapp;

GRANT SELECT ON roles TO reviewapp;

GRANT SELECT, INSERT, UPDATE, DELETE ON sessions TO reviewapp;

GRANT SELECT, INSERT, UPDATE, DELETE ON users TO reviewapp;

GRANT SELECT, INSERT ON vendor_baselines TO reviewapp;

GRANT SELECT, INSERT, UPDATE, DELETE ON vendors TO reviewapp;

GRANT SELECT, INSERT, UPDATE, DELETE ON workspaces TO reviewapp;

ALTER TABLE analysis_results ENABLE ROW LEVEL SECURITY;

ALTER TABLE analysis_results FORCE ROW LEVEL SECURITY;

CREATE POLICY workspace_scope ON analysis_results USING (workspace_id = nullif(current_setting('review.scope',true),'')::uuid) WITH CHECK (workspace_id = nullif(current_setting('review.scope',true),'')::uuid);

ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;

ALTER TABLE audit_logs FORCE ROW LEVEL SECURITY;

CREATE POLICY workspace_scope ON audit_logs USING (workspace_id = nullif(current_setting('review.scope',true),'')::uuid) WITH CHECK (workspace_id = nullif(current_setting('review.scope',true),'')::uuid);

ALTER TABLE chat_conversations ENABLE ROW LEVEL SECURITY;

ALTER TABLE chat_conversations FORCE ROW LEVEL SECURITY;

CREATE POLICY workspace_scope ON chat_conversations USING (workspace_id = nullif(current_setting('review.scope',true),'')::uuid) WITH CHECK (workspace_id = nullif(current_setting('review.scope',true),'')::uuid);

ALTER TABLE chat_messages ENABLE ROW LEVEL SECURITY;

ALTER TABLE chat_messages FORCE ROW LEVEL SECURITY;

CREATE POLICY workspace_scope ON chat_messages USING (workspace_id = nullif(current_setting('review.scope',true),'')::uuid) WITH CHECK (workspace_id = nullif(current_setting('review.scope',true),'')::uuid);

ALTER TABLE document_chunks ENABLE ROW LEVEL SECURITY;

ALTER TABLE document_chunks FORCE ROW LEVEL SECURITY;

CREATE POLICY workspace_scope ON document_chunks USING (workspace_id = nullif(current_setting('review.scope',true),'')::uuid) WITH CHECK (workspace_id = nullif(current_setting('review.scope',true),'')::uuid);

ALTER TABLE evidence_files ENABLE ROW LEVEL SECURITY;

ALTER TABLE evidence_files FORCE ROW LEVEL SECURITY;

CREATE POLICY workspace_scope ON evidence_files USING (workspace_id = nullif(current_setting('review.scope',true),'')::uuid) WITH CHECK (workspace_id = nullif(current_setting('review.scope',true),'')::uuid);

ALTER TABLE files ENABLE ROW LEVEL SECURITY;

ALTER TABLE files FORCE ROW LEVEL SECURITY;

CREATE POLICY workspace_scope ON files USING (workspace_id = nullif(current_setting('review.scope',true),'')::uuid) WITH CHECK (workspace_id = nullif(current_setting('review.scope',true),'')::uuid);

ALTER TABLE investigation_invoices ENABLE ROW LEVEL SECURITY;

ALTER TABLE investigation_invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY workspace_scope ON investigation_invoices USING (workspace_id = nullif(current_setting('review.scope',true),'')::uuid) WITH CHECK (workspace_id = nullif(current_setting('review.scope',true),'')::uuid);

ALTER TABLE investigation_notes ENABLE ROW LEVEL SECURITY;

ALTER TABLE investigation_notes FORCE ROW LEVEL SECURITY;

CREATE POLICY workspace_scope ON investigation_notes USING (workspace_id = nullif(current_setting('review.scope',true),'')::uuid) WITH CHECK (workspace_id = nullif(current_setting('review.scope',true),'')::uuid);

ALTER TABLE investigations ENABLE ROW LEVEL SECURITY;

ALTER TABLE investigations FORCE ROW LEVEL SECURITY;

CREATE POLICY workspace_scope ON investigations USING (workspace_id = nullif(current_setting('review.scope',true),'')::uuid) WITH CHECK (workspace_id = nullif(current_setting('review.scope',true),'')::uuid);

ALTER TABLE invoice_revisions ENABLE ROW LEVEL SECURITY;

ALTER TABLE invoice_revisions FORCE ROW LEVEL SECURITY;

CREATE POLICY workspace_scope ON invoice_revisions USING (workspace_id = nullif(current_setting('review.scope',true),'')::uuid) WITH CHECK (workspace_id = nullif(current_setting('review.scope',true),'')::uuid);

ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;

ALTER TABLE invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY workspace_scope ON invoices USING (workspace_id = nullif(current_setting('review.scope',true),'')::uuid) WITH CHECK (workspace_id = nullif(current_setting('review.scope',true),'')::uuid);

ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;

ALTER TABLE notifications FORCE ROW LEVEL SECURITY;

CREATE POLICY workspace_scope ON notifications USING (workspace_id = nullif(current_setting('review.scope',true),'')::uuid) WITH CHECK (workspace_id = nullif(current_setting('review.scope',true),'')::uuid);

ALTER TABLE reports ENABLE ROW LEVEL SECURITY;

ALTER TABLE reports FORCE ROW LEVEL SECURITY;

CREATE POLICY workspace_scope ON reports USING (workspace_id = nullif(current_setting('review.scope',true),'')::uuid) WITH CHECK (workspace_id = nullif(current_setting('review.scope',true),'')::uuid);

ALTER TABLE risk_indicators ENABLE ROW LEVEL SECURITY;

ALTER TABLE risk_indicators FORCE ROW LEVEL SECURITY;

CREATE POLICY workspace_scope ON risk_indicators USING (workspace_id = nullif(current_setting('review.scope',true),'')::uuid) WITH CHECK (workspace_id = nullif(current_setting('review.scope',true),'')::uuid);

ALTER TABLE vendor_baselines ENABLE ROW LEVEL SECURITY;

ALTER TABLE vendor_baselines FORCE ROW LEVEL SECURITY;

CREATE POLICY workspace_scope ON vendor_baselines USING (workspace_id = nullif(current_setting('review.scope',true),'')::uuid) WITH CHECK (workspace_id = nullif(current_setting('review.scope',true),'')::uuid);

ALTER TABLE vendors ENABLE ROW LEVEL SECURITY;

ALTER TABLE vendors FORCE ROW LEVEL SECURITY;

CREATE POLICY workspace_scope ON vendors USING (workspace_id = nullif(current_setting('review.scope',true),'')::uuid) WITH CHECK (workspace_id = nullif(current_setting('review.scope',true),'')::uuid);

INSERT INTO roles (id,name,created_at) SELECT gen_random_uuid(), role, now() FROM unnest(ARRAY['owner','investigator','viewer']) role;

INSERT INTO alembic_version (version_num) VALUES ('0001') RETURNING alembic_version.version_num;

COMMIT;
