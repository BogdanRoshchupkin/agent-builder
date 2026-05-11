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
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=kimi-k2.6:cloud
OLLAMA_MODEL_CATALOG=kimi-k2.6:cloud,deepseek-v4-pro:cloud,glm-5.1:cloud,qwen3:14b,ibm/granite4.1:8b
```

## Run

```bash
ollama serve
python -m streamlit run app.py
```

If you use Ollama Cloud models, make sure they are available in your local `ollama` instance and visible in `ollama list`.

## Troubleshooting

If `streamlit` starts from another Python installation, check:

```bash
which python
python -m streamlit --version
```

The project should be launched with the same interpreter that installed the dependencies.

## MVP limitations

- tools are mocked
- no real deployment
- no auth
- no real tracing backend
- no real RAG ingestion
