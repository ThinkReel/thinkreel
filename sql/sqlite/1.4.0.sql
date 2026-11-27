-- SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
-- Copyright (c) 2026 ThinkReel

CREATE TABLE IF NOT EXISTS thinkreel_session_projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    link_id VARCHAR(200) NOT NULL,
    revision BIGINT NOT NULL CHECK (revision >= 0),
    session_id VARCHAR(200) NOT NULL,
    project_id VARCHAR(200) NOT NULL,
    created_at VARCHAR(40) NOT NULL,
    CONSTRAINT uq_session_projects_pair UNIQUE (session_id, project_id),
    CONSTRAINT uq_session_projects_identity UNIQUE (link_id),
    FOREIGN KEY(session_id) REFERENCES thinkreel_sessions(session_id) ON DELETE CASCADE,
    FOREIGN KEY(project_id) REFERENCES thinkreel_projects(project_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_session_projects_session ON thinkreel_session_projects (session_id, created_at);
