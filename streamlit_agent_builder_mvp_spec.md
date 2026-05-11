# ТЗ: Streamlit MVP Agent Builder, вдохновлённый LangSmith Fleet / Agent Builder

## 0. Назначение документа

Этот документ — техническая спецификация для агента-кодера.  
Нужно создать MVP веб-приложения на **Streamlit**, которое позволяет пользователю через чат собрать конфигурацию AI-агента: описание, system prompt, tools, memory policy, guardrails, test cases и playground для тестирования.

Важно: это **не клон LangSmith** и не попытка копировать его UI один-в-один. Это самостоятельный MVP, вдохновлённый идеей no-code/guided agent builder.

---

## 1. Контекст и ориентиры

LangSmith Fleet / Agent Builder — это no-code платформа для создания и управления AI-агентами. По официальной документации LangSmith Fleet позволяет создавать агентов из шаблонов, подключать аккаунты, инструменты и управлять агентами:  
https://docs.langchain.com/langsmith/fleet

LangSmith Fleet essentials включают tools, channels, memory, sub-agents и approvals:  
https://docs.langchain.com/langsmith/fleet/essentials

Streamlit официально поддерживает создание chat UI через `st.chat_message`, `st.chat_input` и `st.status`, поэтому он хорошо подходит для MVP-прототипа agent builder:  
https://docs.streamlit.io/develop/api-reference/chat

LangGraph можно использовать позже для stateful orchestration, но в первой версии не нужно усложнять архитектуру. Для MVP достаточно Streamlit + Pydantic + LLM client + JSON storage.

---

## 2. Цель MVP

Создать веб-приложение, где пользователь может:

1. Описать будущего агента обычным текстом.
2. Получить уточняющие вопросы от builder-agent.
3. Постепенно собрать `AgentSpec`.
4. Сгенерировать качественный system prompt.
5. Выбрать tools из реестра.
6. Сформировать guardrails и test cases.
7. Сохранить конфигурацию агента.
8. Экспортировать агента в JSON/YAML.
9. Протестировать агента в Playground.

---

## 3. Главный пользовательский сценарий

Пользователь открывает страницу **Agent Builder** и пишет:

> Хочу агента, который помогает анализировать документы архитектурного совета и отвечает по регламентам.

Builder-agent отвечает:

> Понял. Чтобы собрать агента, уточню 3 вещи:
> 1. Кто основной пользователь агента?
> 2. Какие источники знаний он должен использовать?
> 3. Должен ли агент отвечать свободным текстом или строгим JSON?

Пользователь отвечает.  
Система обновляет `AgentSpec`, показывает прогресс готовности, предлагает tools и генерирует prompt.

После этого пользователь может открыть **Agent Playground**, выбрать созданного агента и проверить его на тестовом запросе.

---

## 4. Стек

Использовать:

```text
Python 3.11+
Streamlit
Pydantic
OpenAI-compatible LLM client
python-dotenv
PyYAML
JSON files as local storage
```

Опционально:

```text
LangChain
LangGraph
SQLite
```

Для MVP предпочтительно не тащить сложные зависимости, если задача решается проще.

---

## 5. Архитектура проекта

Минимальная структура:

```text
agent_builder_mvp/
  app.py
  requirements.txt
  .env.example
  README.md

  models/
    __init__.py
    agent_spec.py
    tool_spec.py
    builder_result.py

  services/
    __init__.py
    llm_client.py
    builder_agent.py
    prompt_generator.py
    agent_runner.py
    storage.py
    tool_registry.py

  prompts/
    builder_agent_system.md
    generate_agent_prompt.md
    run_agent_system.md

  data/
    agents/
    conversations/
    tools/
      registry.json

  ui/
    __init__.py
    sidebar.py
    builder_page.py
    config_page.py
    playground_page.py
    tools_page.py
    saved_agents_page.py
```

---

## 6. Страницы приложения

### 6.1. Agent Builder

Главная страница создания агента через чат.

Функции:

- отображение истории сообщений;
- ввод сообщения через `st.chat_input`;
- ответы builder-agent через `st.chat_message`;
- постепенное заполнение `AgentSpec`;
- отображение readiness score;
- отображение missing fields;
- кнопка `Generate config`;
- кнопка `Save agent`;
- кнопка `Export JSON`;
- кнопка `Export YAML`.

UI:

```text
Left sidebar:
- Agent name
- Readiness score
- Missing fields
- Enabled tools
- Memory status
- Response format
- Save/export buttons

Main:
- Builder chat
- Current AgentSpec preview
- Generated prompt preview
```

---

### 6.2. Agent Config

Страница просмотра и ручного редактирования конфигурации агента.

Поля:

```text
agent_name
agent_description
target_user
main_goal
system_prompt
tools
memory_policy
guardrails
response_format
test_cases
```

Функции:

- редактирование system prompt;
- редактирование описания;
- включение/выключение tools;
- добавление guardrails;
- добавление test cases;
- сохранение;
- экспорт JSON/YAML.

---

### 6.3. Tool Registry

Страница управления инструментами.

Для MVP tools могут быть mock-инструментами.

Дефолтные tools:

```text
search_documents
calculator
web_search_mock
sql_query_mock
get_current_date
summarize_text
extract_json
```

Каждый tool должен иметь:

```python
name: str
description: str
input_schema: dict
enabled: bool
mock_result: str | None
```

---

### 6.4. Agent Playground

Страница тестирования созданного агента.

Функции:

- выбор сохранённого агента;
- чат с выбранным агентом;
- ответ на основе `AgentSpec.system_prompt`;
- учёт enabled tools;
- отображение trace summary.

Trace summary должен показывать:

```text
Input
Selected tools
Tool outputs
Execution summary
Final answer
Latency
Estimated tokens / mock tokens
```

Важно: не показывать private chain-of-thought.  
Вместо этого показывать короткий execution summary.

---

### 6.5. Saved Agents

Страница со списком сохранённых агентов.

Функции:

- список агентов;
- открыть агента;
- удалить агента;
- скопировать config;
- скачать JSON;
- скачать YAML.

---

## 7. Pydantic-модели

Создать модели.

### 7.1. ToolSpec

```python
from pydantic import BaseModel, Field
from typing import Any


class ToolSpec(BaseModel):
    name: str
    description: str
    input_schema: dict[str, Any] = Field(default_factory=dict)
    enabled: bool = True
    mock_result: str | None = None
```

### 7.2. MemoryPolicy

```python
from pydantic import BaseModel
from typing import Literal


class MemoryPolicy(BaseModel):
    enabled: bool = False
    type: Literal["none", "conversation", "summary", "vector"] = "none"
    description: str | None = None
```

### 7.3. GuardrailSpec

```python
from pydantic import BaseModel
from typing import Literal


class GuardrailSpec(BaseModel):
    name: str
    rule: str
    severity: Literal["low", "medium", "high"] = "medium"
```

### 7.4. TestCase

```python
from pydantic import BaseModel


class TestCase(BaseModel):
    name: str
    user_input: str
    expected_behavior: str
```

### 7.5. AgentSpec

```python
from pydantic import BaseModel, Field
from typing import Literal


class AgentSpec(BaseModel):
    agent_name: str | None = None
    agent_description: str | None = None
    target_user: str | None = None
    main_goal: str | None = None
    system_prompt: str | None = None
    tools: list[ToolSpec] = Field(default_factory=list)
    memory_policy: MemoryPolicy = Field(default_factory=MemoryPolicy)
    guardrails: list[GuardrailSpec] = Field(default_factory=list)
    response_format: Literal["free_text", "markdown", "json"] = "markdown"
    test_cases: list[TestCase] = Field(default_factory=list)
    status: Literal["draft", "ready", "archived"] = "draft"
```

### 7.6. BuilderAgentResult

```python
from pydantic import BaseModel
from typing import Literal


class BuilderAgentResult(BaseModel):
    assistant_message: str
    updated_spec: AgentSpec
    missing_fields: list[str]
    readiness_score: float
    next_action: Literal["ask_questions", "generate_config", "ready"]
```

---

## 8. Логика Builder Agent

Файл:

```text
services/builder_agent.py
```

Интерфейс:

```python
def run_builder_agent(
    conversation_history: list[dict],
    current_spec: AgentSpec,
) -> BuilderAgentResult:
    ...
```

Builder-agent должен:

1. Анализировать последнее сообщение пользователя.
2. Извлекать требования к будущему агенту.
3. Обновлять `AgentSpec`.
4. Не выдумывать отсутствующие факты.
5. Если не хватает данных — задавать максимум 3 уточняющих вопроса.
6. Если данных достаточно — генерировать system prompt.
7. Предлагать tools из Tool Registry.
8. Формировать guardrails.
9. Формировать test cases.
10. Возвращать `BuilderAgentResult`.

---

## 9. Prompt для Builder Agent

Файл:

```text
prompts/builder_agent_system.md
```

Содержимое:

```text
Ты — AI Agent Builder. Твоя задача — помочь пользователю создать конфигурацию AI-агента без написания кода.

Ты должен:
1. Анализировать сообщения пользователя.
2. Извлекать требования к будущему агенту.
3. Постепенно заполнять AgentSpec.
4. Задавать уточняющие вопросы, если не хватает данных.
5. Не выдумывать факты, tools, источники данных и ограничения.
6. Предлагать разумные defaults только явно помечая их как defaults.
7. Когда требований достаточно, сгенерировать качественный system prompt.
8. Сформировать список рекомендуемых tools.
9. Сформировать guardrails.
10. Сформировать test cases.

Критически важно:
- Не задавай слишком много вопросов за раз.
- Максимум 3 вопроса за одно сообщение.
- Если пользователь дал достаточно данных, переходи к генерации draft-конфига.
- Не раскрывай chain-of-thought.
- Возвращай краткое объяснение, что было обновлено в конфигурации.
- Ответ должен быть полезным и понятным.
```

---

## 10. Prompt для генерации system prompt

Файл:

```text
prompts/generate_agent_prompt.md
```

Содержимое:

```text
На основе AgentSpec создай production-friendly system prompt для будущего AI-агента.

System prompt должен включать:
1. Роль агента.
2. Основную цель.
3. Целевого пользователя.
4. Разрешённые действия.
5. Запрещённые действия.
6. Правила использования tools.
7. Правила уточняющих вопросов.
8. Формат ответа.
9. Guardrails.
10. Критерии качества ответа.

Стиль:
- Чёткий.
- Структурированный.
- Без лишней воды.
- На русском языке, если пользователь не просил иначе.

Не добавляй факты, которых нет в AgentSpec.
Если данных не хватает, используй нейтральные формулировки.
```

---

## 11. Prompt для запуска созданного агента

Файл:

```text
prompts/run_agent_system.md
```

Содержимое:

```text
Ты исполняешь роль агента, созданного пользователем.

Используй переданный AgentSpec:
- system_prompt;
- tools;
- memory_policy;
- guardrails;
- response_format.

Правила:
1. Следуй system_prompt.
2. Используй только enabled tools.
3. Если нужно вызвать tool, верни JSON с action = "tool_call".
4. Если готов ответить, верни JSON с action = "final_answer".
5. Не раскрывай chain-of-thought.
6. Если данных недостаточно, задай уточняющий вопрос.
```

---

## 12. LLM Client

Файл:

```text
services/llm_client.py
```

Нужен OpenAI-compatible клиент.

Переменные окружения:

```text
OPENAI_API_KEY=
OPENAI_BASE_URL=
OPENAI_MODEL=
```

Интерфейс:

```python
class LLMClient:
    def chat(
        self,
        messages: list[dict],
        temperature: float = 0.2,
    ) -> str:
        ...
```

Требования:

- не хардкодить ключи;
- читать `.env`;
- позволять заменить endpoint;
- обрабатывать ошибки API;
- возвращать понятную ошибку в UI.

---

## 13. Agent Runner

Файл:

```text
services/agent_runner.py
```

Задача: запускать созданного агента в Playground.

MVP-алгоритм:

1. Получить `AgentSpec`.
2. Взять `system_prompt`.
3. Добавить список enabled tools.
4. Добавить сообщение пользователя.
5. Вызвать LLM.
6. Если LLM вернула `tool_call`, выполнить mock tool.
7. Повторно вызвать LLM с результатом tool.
8. Вернуть final answer.
9. Вернуть trace summary.

Упрощённый протокол tool calling:

```json
{
  "action": "tool_call",
  "tool_name": "search_documents",
  "tool_input": {
    "query": "..."
  }
}
```

Финальный ответ:

```json
{
  "action": "final_answer",
  "answer": "..."
}
```

---

## 14. Tool Registry

Файл:

```text
data/tools/registry.json
```

Начальное содержимое:

```json
[
  {
    "name": "search_documents",
    "description": "Searches over uploaded or indexed documents. MVP returns mock search results.",
    "input_schema": {
      "query": "string"
    },
    "enabled": true,
    "mock_result": "Found 3 relevant document chunks."
  },
  {
    "name": "calculator",
    "description": "Performs basic arithmetic calculations.",
    "input_schema": {
      "expression": "string"
    },
    "enabled": true,
    "mock_result": "42"
  },
  {
    "name": "get_current_date",
    "description": "Returns current date.",
    "input_schema": {},
    "enabled": true,
    "mock_result": "2026-04-30"
  },
  {
    "name": "extract_json",
    "description": "Extracts structured JSON from unstructured text.",
    "input_schema": {
      "text": "string",
      "schema": "object"
    },
    "enabled": true,
    "mock_result": "{\"status\": \"ok\"}"
  },
  {
    "name": "summarize_text",
    "description": "Summarizes long text into a short structured summary.",
    "input_schema": {
      "text": "string"
    },
    "enabled": true,
    "mock_result": "Summary: mock summary result."
  },
  {
    "name": "sql_query_mock",
    "description": "Executes a mock SQL query against a fake database.",
    "input_schema": {
      "query": "string"
    },
    "enabled": false,
    "mock_result": "Returned 5 rows."
  }
]
```

---

## 15. Storage

Файл:

```text
services/storage.py
```

Хранение через JSON-файлы:

```text
data/
  agents/
    agent_id.json
  conversations/
    conversation_id.json
  tools/
    registry.json
```

Функции:

```python
def save_agent(agent: AgentSpec) -> str:
    ...

def load_agent(agent_id: str) -> AgentSpec:
    ...

def list_agents() -> list[dict]:
    ...

def delete_agent(agent_id: str) -> None:
    ...

def export_agent_json(agent: AgentSpec) -> str:
    ...

def export_agent_yaml(agent: AgentSpec) -> str:
    ...
```

---

## 16. Readiness Score

Пример расчёта:

```python
required_fields = [
    "agent_name",
    "agent_description",
    "target_user",
    "main_goal",
    "system_prompt",
]

filled = sum(1 for field in required_fields if getattr(agent_spec, field))
score = filled / len(required_fields)
```

Статусы:

```text
0–40%: Draft
40–80%: Needs clarification
80–100%: Ready to test
```

В UI показывать progress bar.

---

## 17. Session State

Использовать `st.session_state` для:

```text
conversation_history
current_agent_spec
selected_agent_id
builder_messages
playground_messages
last_trace
```

Инициализация должна быть вынесена в отдельную функцию.

---

## 18. UI-требования

Приложение должно выглядеть аккуратно:

- использовать `st.set_page_config(layout="wide")`;
- использовать sidebar;
- использовать tabs;
- использовать expanders;
- показывать JSON через `st.json`;
- показывать prompt через `st.code`;
- показывать статусы через `st.status`;
- показывать ошибки через `st.error`;
- показывать успех через `st.success`.

Главные tabs:

```text
Builder Chat
Current Spec
Generated Prompt
Playground
```

---

## 19. MVP-функции

Обязательно реализовать:

- чат создания агента;
- уточняющие вопросы;
- постепенное заполнение `AgentSpec`;
- генерация system prompt;
- выбор tools;
- просмотр JSON-конфига;
- экспорт JSON;
- экспорт YAML;
- сохранение агента локально;
- список сохранённых агентов;
- Playground для теста агента;
- mock trace выполнения.

---

## 20. Что не делать в MVP

Не делать:

- полноценный LangSmith clone;
- сложную авторизацию;
- роли пользователей;
- Kubernetes/deployment;
- real observability backend;
- real tracing backend;
- сложный LangGraph runtime;
- сложный frontend вне Streamlit;
- real web search;
- real RAG ingestion;
- OAuth-интеграции;
- подключение Slack/Telegram/WhatsApp.

Главная цель — быстро получить рабочий прототип.

---

## 21. Acceptance Criteria

MVP считается готовым, если:

1. Приложение запускается:

```bash
streamlit run app.py
```

2. Пользователь может создать агента через чат.

3. После 2–5 сообщений появляется частично или полностью заполненный `AgentSpec`.

4. Builder-agent задаёт уточняющие вопросы, если данных не хватает.

5. Можно сгенерировать system prompt.

6. Можно выбрать tools.

7. Можно сохранить агента.

8. Можно скачать JSON/YAML.

9. Можно открыть Playground.

10. Агент в Playground отвечает с учётом system prompt.

11. В Playground есть trace summary.

12. В UI видно:
    - readiness score;
    - missing fields;
    - enabled tools;
    - generated prompt;
    - saved agents.

13. Код разделён на `models`, `services`, `ui`, `prompts`.

14. Нет хардкода API-ключей.

15. Есть README с запуском.

---

## 22. README

Создать README.md:

```markdown
# Agent Builder MVP

Streamlit MVP no-code AI Agent Builder, inspired by LangSmith Fleet / Agent Builder.

## Features

- guided agent creation
- prompt generation
- tool selection
- guardrails generation
- test cases generation
- config export
- playground
- local JSON storage

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Configure

```bash
cp .env.example .env
```

Fill:

```text
OPENAI_API_KEY=
OPENAI_BASE_URL=
OPENAI_MODEL=
```

## Run

```bash
streamlit run app.py
```

## MVP limitations

- tools are mocked
- no real deployment
- no auth
- no real tracing backend
- no real RAG ingestion
```

---

## 23. requirements.txt

Минимальный вариант:

```text
streamlit>=1.35.0
pydantic>=2.0.0
python-dotenv>=1.0.0
pyyaml>=6.0.0
openai>=1.0.0
```

Если используешь LangChain/LangGraph:

```text
langchain>=0.2.0
langgraph>=0.2.0
```

Но для MVP лучше не добавлять лишнее, если не нужно.

---

## 24. .env.example

```text
OPENAI_API_KEY=
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
```

---

## 25. Короткая команда для агента-кодера

```text
Сделай MVP на Streamlit: no-code AI Agent Builder, вдохновлённый LangSmith Fleet / Agent Builder.

Главный сценарий:
Пользователь в чате описывает агента, которого хочет создать. Builder-agent задаёт уточняющие вопросы, постепенно заполняет AgentSpec, генерирует system prompt, предлагает tools, guardrails и test cases. Затем пользователь может сохранить агента, экспортировать JSON/YAML и протестировать его в Playground.

Используй:
- Python 3.11+
- Streamlit
- Pydantic
- OpenAI-compatible LLM client
- JSON-файлы как локальное хранилище
- python-dotenv
- PyYAML

Сделай структуру:
app.py
models/
services/
prompts/
ui/
data/

Обязательные страницы:
1. Agent Builder — чат создания агента.
2. Agent Config — просмотр/редактирование конфига.
3. Tool Registry — список mock tools.
4. Agent Playground — тест созданного агента.
5. Saved Agents — список сохранённых агентов.

Обязательные модели:
AgentSpec, ToolSpec, MemoryPolicy, GuardrailSpec, TestCase, BuilderAgentResult.

Обязательные функции:
- чат на st.chat_message/st.chat_input;
- readiness score;
- missing fields;
- генерация system prompt;
- выбор enabled tools;
- сохранение агента в data/agents;
- экспорт JSON/YAML;
- тестирование агента в Playground;
- mock trace выполнения.

Не делай сложный production backend.
Не делай авторизацию.
Не делай полноценный LangSmith clone.
Нужен чистый, рабочий, расширяемый MVP.
```

---

## 26. Рекомендация по реализации

Сначала сделать максимально простой рабочий MVP:

```text
Streamlit UI
Pydantic models
LLM client
JSON storage
Mock tools
Playground
```

После этого можно улучшать:

```text
LangGraph runtime
real tool calling
real RAG ingestion
prompt versioning
trace storage
multi-agent templates
human approvals
```

Не стоит начинать с LangGraph и сложной оркестрации, пока не готов основной UX создания агента через чат.
