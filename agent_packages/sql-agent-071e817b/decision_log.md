# Decision Log

## agent_type
- Timestamp: 2026-05-18T12:52:57.731817Z
- Value: `text2sql`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: хочу работать со своими схемами и таблицами

## agent_type
- Timestamp: 2026-05-18T12:53:50.559609Z
- Value: `text2sql`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: sql-agent

## text2sql_config.business_glossary.sql
- Timestamp: 2026-05-18T12:53:50.559621Z
- Value: `agent`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: sql-agent

## agent_name
- Timestamp: 2026-05-18T12:53:50.559623Z
- Value: `sql-agent`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: sql-agent

## text2sql_config.department
- Timestamp: 2026-05-18T12:54:13.181805Z
- Value: `ЦПЭР отдел`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: ЦПЭР отдел

## agent_type
- Timestamp: 2026-05-18T12:54:28.597253Z
- Value: `text2sql`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: postgres

## text2sql_config.database.dialect
- Timestamp: 2026-05-18T12:54:28.597270Z
- Value: `postgres`
- Reason: Пользователь ввел 'postgres', что соответствует разрешенному типу dialect для text2sql_config
- Source message: postgres

## agent_type
- Timestamp: 2026-05-18T12:55:29.953717Z
- Value: `text2sql`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: разрешена схема production а таблицы customers, goods, services

## text2sql_config.database.allowed_schemas
- Timestamp: 2026-05-18T12:55:29.953753Z
- Value: `['production']`
- Reason: Добавлена разрешенная схема 'production' согласно запросу.
- Source message: разрешена схема production а таблицы customers, goods, services

## text2sql_config.database.allowed_tables
- Timestamp: 2026-05-18T12:55:29.953759Z
- Value: `['production.customers', 'production.goods', 'production.services']`
- Reason: Добавлены разрешенные таблицы 'customers', 'goods', 'services' согласно запросу.
- Source message: разрешена схема production а таблицы customers, goods, services

## text2sql_config.security.pii_policy
- Timestamp: 2026-05-18T12:55:50.254006Z
- Value: `deny`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: deny

## skipped_fields
- Timestamp: 2026-05-18T12:56:05.572409Z
- Value: `['text2sql_config.database.forbidden_tables']`
- Reason: Извлечено из сообщения пользователя или structured builder patch.
- Source message: нет
