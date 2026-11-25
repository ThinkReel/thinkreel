-- SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
-- Copyright (c) 2026 ThinkReel

ALTER TABLE thinkreel_sessions ADD COLUMN content_language VARCHAR(8);
ALTER TABLE thinkreel_projects ADD COLUMN content_language VARCHAR(8) NOT NULL DEFAULT 'zh';
