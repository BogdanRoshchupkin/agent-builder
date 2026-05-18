# Decision Log

## agent_type
- Timestamp: 2026-05-18T10:47:05.370317Z
- Value: `text2sql`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: sql-agent

## text2sql_config.business_glossary.sql
- Timestamp: 2026-05-18T10:47:05.370354Z
- Value: `agent`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: sql-agent

## agent_name
- Timestamp: 2026-05-18T10:47:05.370363Z
- Value: `sql-agent`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: sql-agent

## agent_type
- Timestamp: 2026-05-18T10:47:11.804639Z
- Value: `text2sql`
- Reason: Команда ЦПЭР требует SQL-запросов для анализа данных, что соответствует разрешенному типу agent_type: text2sql
- Source message: для команды цпэр

## text2sql_config.department
- Timestamp: 2026-05-18T10:47:11.804657Z
- Value: `цпэр`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: для команды цпэр

## agent_type
- Timestamp: 2026-05-18T10:47:29.098562Z
- Value: `text2sql`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: postgres

## text2sql_config.database.dialect
- Timestamp: 2026-05-18T10:47:29.098596Z
- Value: `postgres`
- Reason: Пользователь предоставил 'postgres', что соответствует разрешенному типу dialect для text2sql.
- Source message: postgres

## agent_type
- Timestamp: 2026-05-18T10:47:54.098294Z
- Value: `text2sql`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: разрешена схема production а таблицы customers, goods, services

## text2sql_config.database.allowed_schemas
- Timestamp: 2026-05-18T10:47:54.098320Z
- Value: `['production']`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: разрешена схема production а таблицы customers, goods, services

## text2sql_config.database.allowed_tables
- Timestamp: 2026-05-18T10:47:54.098328Z
- Value: `['production.customers', 'production.goods', 'production.services']`
- Reason: Добавлено поле для указания разрешенных таблиц в контексте схемы production, чтобы агент мог безопасно выполнять запросы только по этим таблицам.
- Source message: разрешена схема production а таблицы customers, goods, services

## agent_type
- Timestamp: 2026-05-18T10:48:02.052262Z
- Value: `knowledge_base`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: deny

## text2sql_config.security.pii_policy
- Timestamp: 2026-05-18T10:48:02.052281Z
- Value: `deny`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: deny

## agent_type
- Timestamp: 2026-05-18T10:48:40.392072Z
- Value: `text2sql`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: только те что есть в бд

## skipped_fields
- Timestamp: 2026-05-18T10:48:53.796709Z
- Value: `['text2sql_config.database.forbidden_tables']`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: нет
