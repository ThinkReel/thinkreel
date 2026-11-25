-- SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
-- Copyright (c) 2026 ThinkReel

ALTER TABLE thinkreel_sessions ADD COLUMN content_language VARCHAR(8) COMMENT '创作语言 zh/en；空值使用默认设置';
ALTER TABLE thinkreel_projects ADD COLUMN content_language VARCHAR(8) NOT NULL DEFAULT 'zh' COMMENT '项目创作语言 zh/en';
