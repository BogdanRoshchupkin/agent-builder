# Project Status

## 1. Что это за проект

Это Streamlit MVP для no-code / guided AI Agent Builder, вдохновлённый LangSmith Fleet / Agent Builder. Пользователь через чат описывает желаемого агента, система собирает `AgentSpec`, предлагает tools, генерирует system prompt, позволяет сохранить конфиг и протестировать агента в playground.

Базовая спецификация лежит в [streamlit_agent_builder_mvp_spec.md](/Users/bogdanroshchupkin/Downloads/langsmith_mvp/streamlit_agent_builder_mvp_spec.md), но текущее состояние проекта уже частично ушло дальше исходного ТЗ:

- вместо OpenAI-ориентированного рантайма подключён `ollama`;
- добавлен выбор моделей `kimi-k2.6:cloud`, `deepseek-v4-pro:cloud`, `glm-5.1:cloud`;
- сделана проверка реального запуска Streamlit из локального `myenv`;
- протестирован доступ к локальному `ollama` и списку моделей.

## 2. Текущая стадия проекта

Проект находится на стадии `working MVP / integration hardening`.

Что это значит:

- базовая архитектура уже собрана;
- UI поднимается и отвечает;
- core-сценарий "собрать агента -> сохранить -> протестировать" реализован;
- но качество бизнес-логики builder-а и глубина runtime-поведения пока ещё MVP-уровня, а не production-уровня.

На сегодня, 2 мая 2026 года, проект уже не является пустым прототипом. Это работающее приложение с локальным хранением конфигов, playground и живым вызовом `ollama` в раннере агента.

## 3. Что уже реализовано

### 3.1. Архитектура и структура

Реализованы все основные директории из ТЗ:

- `models/`
- `services/`
- `ui/`
- `prompts/`
- `data/`
- `app.py`
- `README.md`
- `requirements.txt`
- `.env.example`

### 3.2. Доменные модели

В проекте реализованы:

- `ToolSpec`
- `MemoryPolicy`
- `GuardrailSpec`
- `TestCase`
- `AgentSpec`
- `BuilderAgentResult`
- `ModelConfig` для Ollama-конфигурации

Дополнительно сделана миграция legacy-поля:

- старое поле `model_config` автоматически маппится в `llm_config`, чтобы не ломать уже сохранённые конфиги.

### 3.3. Builder flow

Есть рабочий guided-builder:

- пользователь пишет в chat UI;
- `run_builder_agent(...)` анализирует последнее сообщение;
- частично извлекает поля для `AgentSpec`;
- назначает рекомендации по tools;
- считает readiness score;
- генерирует guardrails;
- генерирует test cases;
- при достаточности данных генерирует system prompt.

Текущее поведение builder-а не LLM-native, а эвристическое. Это важно:

- сейчас это deterministic heuristic parser;
- prompts в `prompts/` существуют и задокументированы;
- но builder не использует их напрямую как runtime prompt-chain.

### 3.4. Prompt generation

Есть отдельный генератор system prompt:

- [services/prompt_generator.py](/Users/bogdanroshchupkin/Downloads/langsmith_mvp/services/prompt_generator.py)

Он строит структурированный prompt из:

- роли;
- цели;
- target user;
- enabled tools;
- memory policy;
- response format;
- guardrails.

### 3.5. Tool registry

Есть реестр mock-tools:

- [data/tools/registry.json](/Users/bogdanroshchupkin/Downloads/langsmith_mvp/data/tools/registry.json)

Поддерживаются:

- `search_documents`
- `calculator`
- `web_search_mock`
- `sql_query_mock`
- `get_current_date`
- `summarize_text`
- `extract_json`

Есть UI-страница редактирования реестра.

### 3.6. Storage

Локальное хранение через JSON реализовано:

- save
- load
- list
- delete
- export JSON
- export YAML

Фактическое состояние данных:

- в `data/agents/` уже есть минимум один сохранённый агент;
- директория `data/conversations/` создаётся, но conversation storage как отдельная фича ещё не доведена до полноценного использования.

### 3.7. UI и страницы

Собраны основные страницы:

- Builder
- Config
- Tools
- Playground
- Saved Agents

В UI уже есть:

- tabs;
- sidebar snapshot;
- progress по readiness;
- JSON preview;
- prompt preview;
- export buttons;
- сохранение локальных агентов.

### 3.8. Палитра и визуальная тема

Палитра зафиксирована:

- в `.streamlit/config.toml`;
- в CSS design tokens внутри [app.py](/Users/bogdanroshchupkin/Downloads/langsmith_mvp/app.py).

То есть дизайн уже не случайный, а осмысленно закреплён в коде.

### 3.9. Ollama integration

Текущее фактическое направление проекта:

- runtime больше не ориентирован на OpenAI API;
- live LLM вызовы идут в локальный `ollama` endpoint;
- модели задаются через `llm_config`;
- список доступных моделей можно задавать через `.env`.

Текущие дефолтные модели:

- `kimi-k2.6:cloud`
- `deepseek-v4-pro:cloud`
- `glm-5.1:cloud`

Во время self-check подтверждено, что локальный `ollama list` возвращает эти модели.

## 4. Что фактически проверено self-check

### 4.1. Проверка импорта и компиляции

Проверено:

- модульные импорты проходят;
- `compileall` проходит без синтаксических ошибок.

### 4.2. Проверка Streamlit runtime

Проверено:

- приложение поднимается из `myenv`;
- ранее найденный конфликт с Pydantic field name исправлен;
- Streamlit реально стартует и отвечает `HTTP 200`.

### 4.3. Проверка builder flow

Проверено:

- `run_builder_agent(...)` возвращает readiness, missing fields, next action;
- генерируется prompt;
- назначаются tools.

Во время self-check был найден и исправлен дефект:

- парсинг `target_user` и `main_goal` был слишком грубым;
- теперь добавлены более узкие эвристики для выделения `для ...` и `главная цель — ...`.

### 4.4. Проверка playground runner

Проверено:

- `run_agent(...)` возвращает ответ и trace summary;
- trace содержит:
  - `Input`
  - `Selected tools`
  - `Tool outputs`
  - `Execution summary`
  - `Final answer`
  - `Latency`
  - `Estimated tokens / mock tokens`

Во время self-check был найден и исправлен дефект:

- calculator на естественном запросе вроде `Посчитай 2+2` сваливался в мок `42`;
- теперь добавлено выделение математического выражения из пользовательского текста.

## 5. Что уже известно как ограничение

### 5.1. Builder пока эвристический

Это главное архитектурное ограничение текущей версии.

Сейчас:

- prompts существуют;
- LLM client существует;
- но builder-agent не работает как настоящий LLM orchestration flow.

Следствие:

- качество извлечения требований ограничено регулярками и эвристикой;
- сложные пользовательские формулировки будут разбираться нестабильно;
- readiness score может выглядеть "слишком оптимистичным".

### 5.2. Playground не реализует полноценный tool-calling протокол из ТЗ

Сейчас:

- есть live ответ через `ollama`;
- есть mock tool hints;
- есть trace;
- но нет полноценного цикла:
  1. модель вернула structured tool_call,
  2. система исполнила tool,
  3. вернула tool result обратно в модель,
  4. получила final answer по протоколу.

Это ещё не finished agent runtime.

### 5.3. Tools частично глобальны, частично пер-agent

Есть тонкость данных:

- registry хранит дефолтные флаги tools;
- сохранённый агент хранит свою копию tool-списка;
- изменения registry не всегда означают синхронное обновление уже сохранённых агентов.

Это нормально для MVP, но требует явного решения дальше:

- либо registry = source of truth;
- либо агент хранит независимую snapshot-конфигурацию tools.

### 5.4. README уже не полностью отражает реальный workflow

README рабочий, но недостаточно подробный для текущего состояния.

Не хватает:

- более точного описания страниц;
- описания `llm_config`;
- описания saved agent schema;
- описания ограничений builder heuristic mode;
- списка реально проверенных сценариев.

## 6. Где мы сейчас находимся по смыслу

Если говорить по-продуктовому, то сейчас проект находится между этапами:

1. `MVP assembled`
2. `MVP validated locally`
3. `Preparing for higher-quality runtime and experiments`

То есть "каркас" уже есть, запуск уже есть, следующий шаг не в создании структуры, а в повышении качества поведения.

## 7. Что сейчас делаем

На текущем этапе основная работа должна идти не в слепое расширение фич, а в:

- stabilizing behavior;
- improving extraction quality;
- improving agent runtime realism;
- documenting experimental protocol;
- separating MVP-ready parts from future-roadmap parts.

Именно поэтому текущая актуализация фокусируется на self-check, прозрачности состояния и фиксации next steps.

## 8. План следующих работ

### 8.1. Ближайший practical plan

1. Сделать builder-agent более надёжным:
- усилить extraction логики;
- добавить structured parse output;
- уменьшить ложноположительное заполнение полей.

2. Довести playground до настоящего tool-calling loop:
- structured JSON action parsing;
- tool execution layer;
- second-pass model call;
- trace with explicit tool call steps.

3. Навести порядок в storage-модели:
- решить, conversation storage реально нужен или нет;
- если нужен, начать сохранять builder/playground диалоги;
- добавить metadata saved agents.

4. Усилить UX:
- добавить status / diagnostics по доступности `ollama`;
- добавить явное отображение active model, endpoint и runtime mode;
- показать, был ли ответ live или fallback mock.

5. Довести документацию:
- обновить README под фактический runtime;
- добавить developer notes;
- зафиксировать known issues.

## 9. План экспериментов

Ниже эксперименты, которые логично делать дальше. Это не абстрактный backlog, а практический исследовательский план по повышению качества MVP.

### Experiment 1. Heuristic Builder Baseline

Цель:

- измерить, насколько текущий heuristic builder вообще пригоден без LLM.

Что делаем:

- берём 10–20 типовых запросов пользователей;
- запускаем builder;
- проверяем, насколько правильно он извлёк:
  - `agent_description`
  - `target_user`
  - `main_goal`
  - `response_format`
  - recommended tools

Что считаем успехом:

- не менее 70–80% полей извлекаются корректно на базовых сценариях;
- не возникает критичных ложных интерпретаций.

Почему это важно:

- это baseline, относительно которого будет видно, нужен ли полноценный LLM-builder сразу.

### Experiment 2. Ollama Builder Upgrade

Цель:

- заменить или дополнить heuristic builder реальным LLM parsing через `ollama`.

Что делаем:

- создаём режим `heuristic` vs `ollama-assisted`;
- отправляем в модель conversation + schema expectations;
- просим structured JSON output для `AgentSpec`.

Что сравниваем:

- качество извлечения;
- число уточняющих вопросов;
- стабильность response format;
- latency и стоимость по времени.

Риск:

- локальные или cloud-модели могут вести себя неодинаково;
- придётся проектировать строгую валидацию LLM output.

### Experiment 3. True Tool Calling in Playground

Цель:

- превратить playground из semi-mock в настоящий controlled runtime.

Что делаем:

- вводим протокол:
  - `action = tool_call`
  - `tool_name`
  - `tool_input`
  - `action = final_answer`
- реализуем parser ответа модели;
- делаем повторный запрос после tool result.

Что считаем успехом:

- агент умеет реально выбирать `calculator`, `get_current_date`, `search_documents` и использовать outputs осмысленно.

Почему это важно:

- именно это приблизит проект к Agent Builder, а не просто к prompt editor.

### Experiment 4. Tool Registry Semantics

Цель:

- определить правильную модель связи между registry и saved agents.

Варианты:

- snapshot-per-agent;
- global tools as source of truth;
- hybrid model.

Что проверяем:

- как меняется поведение уже сохранённых агентов после редактирования registry;
- что понятнее пользователю.

Почему это важно:

- сейчас тут есть потенциальная логическая неоднозначность.

### Experiment 5. Prompt Quality Evaluation

Цель:

- проверить, насколько generated system prompt реально улучшает ответы агента.

Что делаем:

- сравниваем ответы:
  - без generated prompt;
  - с generated prompt;
  - с вручную доработанным prompt.

Критерии:

- полезность;
- соблюдение роли;
- корректное использование tools;
- соблюдение response format;
- число hallucinations.

### Experiment 6. Diagnostics and Runtime Transparency

Цель:

- сделать поведение системы понятным пользователю.

Что делаем:

- показываем:
  - live model mode / fallback mode;
  - active ollama model;
  - endpoint;
  - tool used / not used;
  - runtime errors в явном виде.

Почему это важно:

- сейчас часть отказов маскируется fallback-логикой, и это удобно для MVP, но плохо для отладки.

## 10. Приоритеты следующего спринта

Если собирать следующий спринт прагматично, то приоритет должен быть такой:

1. `ollama diagnostics + runtime transparency`
2. `structured tool calling loop`
3. `builder extraction quality`
4. `README / docs hardening`
5. `conversation persistence`

## 11. Краткий честный вывод

Сейчас проект уже находится в рабочем MVP-состоянии, но это ещё не "умный no-code agent platform", а хорошо собранный прототип с:

- рабочим Streamlit UI;
- локальным JSON storage;
- Ollama model selection;
- частично живым agent runtime;
- эвристическим builder-agent;
- mock-first tool layer.

Самая сильная сторона текущей версии:

- проект реально запускается и проходит базовый end-to-end путь.

Самое слабое место текущей версии:

- интеллект builder flow и глубина agent runtime пока заметно проще, чем обещает продуктовая идея.

Следующий лучший шаг:

- не распыляться на новые страницы, а превратить текущие builder/playground в более честный, прозрачный и управляемый runtime.
