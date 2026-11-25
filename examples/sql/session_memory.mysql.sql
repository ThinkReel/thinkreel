-- 只用于人工查询，不属于初始化清单；替换 local / SESSION_ID。
-- Manual queries only, outside the initialization manifest; replace local / SESSION_ID.
SELECT session_id, user_id, name, updated_at
FROM thinkreel_sessions WHERE user_id = 'local' ORDER BY updated_at DESC, session_id DESC LIMIT 20;

SELECT message_id, message_index, JSON_UNQUOTE(JSON_EXTRACT(content_inline, '$')) AS content, blob_id
FROM thinkreel_messages WHERE session_id = 'SESSION_ID' ORDER BY message_index LIMIT 100;

SELECT memory_id, memory_type, importance, JSON_UNQUOTE(JSON_EXTRACT(content_inline, '$')) AS content, blob_id
FROM thinkreel_memories WHERE user_id = 'local' ORDER BY created_at DESC, memory_id DESC LIMIT 10;
