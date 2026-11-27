-- SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
-- Copyright (c) 2026 ThinkReel

CREATE TABLE IF NOT EXISTS thinkreel_session_projects (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    link_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL,
    revision BIGINT NOT NULL,
    session_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL,
    project_id VARCHAR(200) COLLATE utf8mb4_bin NOT NULL,
    created_at VARCHAR(40) NOT NULL,
    CONSTRAINT ck_session_projects_revision CHECK (revision >= 0),
    CONSTRAINT uq_session_projects_pair UNIQUE (session_id, project_id),
    CONSTRAINT uq_session_projects_identity UNIQUE (link_id),
    FOREIGN KEY (session_id) REFERENCES thinkreel_sessions(session_id) ON DELETE CASCADE,
    FOREIGN KEY (project_id) REFERENCES thinkreel_projects(project_id) ON DELETE CASCADE,
    INDEX ix_session_projects_session (session_id, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='会话内历史项目关联';
