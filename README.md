# Agent Builder MVP

Streamlit-приложение для сборки конфигов под фиксированные AI runtime-агенты.

Главная идея проекта:

```text
Fixed Agent Runtime + Generated Config = Custom Department Agent
```

Builder не генерирует новый код агента. Он через guided chat собирает требования, валидирует typed config и отдаёт ревьюируемый JSON/YAML/package для уже существующих runtime:

- `Text2SQL`: агент для вопросов к базам данных.
- `KnowledgeBase`: агент для ответов по документам и источникам знаний.

## Что Уже Есть

- Чат-сборщик агента с LLM structured extraction через Ollama.
- Fallback на локальные эвристики, если модель не ответила или вернула плохой JSON.
- Typed Pydantic config для `text2sql` и `knowledge_base`.
- Readiness/gating: builder показывает, какие поля ещё блокируют готовность.
- Автосохранение агента после завершения интервью.
- Карточки сохранённых агентов с README-summary.
- Перезаписываемая safe memory рядом с агентом.
- Playground для теста агента через Ollama.
- Для Text2SQL playground показывает SQL, который агент предложил бы отправить в БД.
- SQL в playground не исполняется против базы, только генерируется для ревью.
- Export JSON/YAML/package.
- Git publish: package можно закоммитить в репозиторий.
- SQLite FTS5 session recall для будущего поиска по сессиям/решениям.

## Быстрый Старт

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Запустите Ollama:

```bash
ollama serve
```

Проверьте модели:

```bash
ollama list
```

Запустите приложение:

```bash
python -m streamlit run app.py
```

Откройте Streamlit URL из терминала, обычно:

```text
http://localhost:8501
```

## Переменные Окружения

Пример `.env.example`:

```text
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen3.5:2b
OLLAMA_MODEL_CATALOG=qwen3.5:2b,qwen3.5:9b

AGENT_CONFIG_REPO_PATH=/Users/bogdanroshchupkin/Downloads/langsmith_mvp
AGENT_CONFIG_EXPORT_DIR=agent_packages
AGENT_CONFIG_AUTO_COMMIT=true
AGENT_CONFIG_GIT_PUSH=true
```

`OLLAMA_MODEL` задаёт дефолтную модель. Для MVP обычно удобнее `qwen3.5:2b`, потому что она быстрее. `qwen3.5:9b` можно оставить как более тяжёлый вариант.

`AGENT_CONFIG_REPO_PATH` указывает Git-репозиторий, куда будут складываться agent packages.

`AGENT_CONFIG_AUTO_COMMIT=true` включает автокоммит package после готовности агента.

`AGENT_CONFIG_GIT_PUSH=true` включает `git push origin HEAD` после commit.

Важно: не храните GitHub password в `.env`, README или коде. Для push используйте SSH, Git credential helper или GitHub token, настроенный вне приложения.

## Как Пользоваться

1. Откройте страницу `Сборка агента`.
2. Выберите тип агента: `Text2SQL` или `KnowledgeBase`.
3. Опишите требования обычным текстом.
4. Builder будет задавать по одному уточняющему вопросу.
5. После заполнения обязательных полей агент станет `ready`.
6. Ready-агент автоматически сохраняется в `data/agents`.
7. Перейдите в `Песочница`, чтобы протестировать текущий или сохранённый агент.
8. Перейдите в `Сохранённые агенты`, чтобы открыть README, memory, скачать package или сделать Git commit.

## Text2SQL Flow

Для Text2SQL builder собирает:

- название агента;
- отдел или команду;
- SQL dialect;
- разрешённые схемы и таблицы;
- запрещённые таблицы, если есть;
- PII policy: `deny`, `mask`, `allow`, `needs_review`;
- optional business glossary.

Если optional-поля не нужны, можно ответить:

```text
нет
```

или:

```text
нету
```

Такие поля попадут в `skipped_fields` и не будут зацикливать интервью.

Пример ответа про таблицы:

```text
разрешена схема production, таблицы customers, goods, services
```

Builder сохранит:

```text
production.customers
production.goods
production.services
```

## KnowledgeBase Flow

Для KnowledgeBase builder собирает:

- название агента;
- источники знаний;
- allowlist источников;
- retrieval mode: `keyword`, `semantic`, `hybrid`;
- chunking config;
- citation policy;
- fallback policy.

Этот runtime пока MVP-level: ingestion документов и полноценный RAG backend не реализованы.

## Песочница

Playground вызывает выбранную Ollama-модель и показывает trace.

Для Text2SQL важно:

- песочница не подключается к реальной базе данных;
- SQL не исполняется;
- модель генерирует SQL-кандидат;
- SQL показывается отдельным блоком, чтобы его можно было скопировать и дать feedback.

Пример результата:

```sql
SELECT * FROM production.customers LIMIT 10;
```

Trace содержит:

- вход пользователя;
- модель;
- endpoint;
- режим LLM;
- ошибку, если Ollama не ответила;
- SQL запрос;
- финальный ответ;
- задержку.

Если Ollama не отвечает, UI показывает ошибку и fallback-ответ.

## Сохранённые Агенты

После завершения интервью ready-агент сохраняется автоматически.

Файлы сохраняются в:

```text
data/agents/<agent_id>.json
data/agent_notes/<agent_id>.README.md
data/agent_notes/<agent_id>.memory.md
```

В карточке агента можно:

- открыть README summary;
- редактировать safe memory;
- перезаписать memory из текущего конфига;
- скачать JSON;
- скачать YAML;
- скачать package zip;
- сделать Git commit package;
- удалить агента.

Safe memory не меняет код и runtime. Это markdown-память вокруг конкретного сохранённого агента.

## Export Package

Package имеет workspace-style структуру:

```text
agent_packages/<agent-name>-<short-id>/
  config.yaml
  prompts/system_prompt.md
  glossary.yaml
  decision_log.md
  README.md
  memory.md
```

Это основной артефакт для ревью и будущего деплоя.

## Git Publish

Кнопка `Commit` на странице `Сохранённые агенты` делает:

```bash
git add agent_packages/<agent-name>-<short-id>
git commit -m "chore(agent-config): publish <agent-name> (<type>, <short-id>)"
```

Если `AGENT_CONFIG_GIT_PUSH=true`, после commit выполняется:

```bash
git push origin HEAD
```

GitHub credentials приложение не хранит. Настройте авторизацию Git заранее:

- SSH key;
- Git credential helper;
- GitHub token вне проекта.

## Builder Modes

По умолчанию:

```text
BUILDER_MODE=llm_structured
```

В этом режиме builder:

1. отправляет последнее сообщение пользователя в Ollama;
2. просит вернуть JSON patch;
3. валидирует patch через Pydantic;
4. применяет patch к `AgentSpec`;
5. считает readiness;
6. задаёт следующий вопрос.

Fallback:

```text
BUILDER_MODE=heuristic
```

В этом режиме builder использует только локальные regex/keyword правила.

Если LLM вернула плохой JSON, приложение не падает: оно показывает диагностику и использует fallback.

## Структура Проекта

```text
app.py                    # Streamlit entrypoint
models/                   # Pydantic models
services/                 # builder, runner, storage, git publish, LLM client
ui/                       # Streamlit pages
blueprints/               # interview/config recipes
prompts/                  # prompt templates
data/agents/              # saved agent configs
data/agent_notes/         # README + memory per agent
data/sessions/            # config versions and summaries
data/templates/           # reusable config templates
agent_packages/           # Git-published review/deploy packages
```

## Что Не Делает MVP

- Не исполняет SQL в реальной базе.
- Не подключает настоящий dev stand автоматически.
- Не делает production deploy.
- Не делает полноценный RAG ingestion.
- Не реализует auth/roles/approval workflow.
- Не хранит и не должен хранить GitHub passwords.

## Troubleshooting

Если Streamlit запускается не из того Python:

```bash
which python
python -m streamlit --version
```

Если Ollama не отвечает:

```bash
ollama serve
ollama list
```

Если Git commit не работает, проверьте:

```bash
git status
git config user.name
git config user.email
git remote -v
```

Если включён push, проверьте, что Git авторизация настроена вне приложения.
