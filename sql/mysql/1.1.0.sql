ALTER TABLE thinkreel_sessions ADD COLUMN delivery JSON NULL COMMENT '后期交付配置：字幕语言；历史空值使用中文字幕';
ALTER TABLE thinkreel_projects ADD COLUMN delivery JSON NULL COMMENT '后期交付配置：字幕语言；历史空值使用中文字幕';
