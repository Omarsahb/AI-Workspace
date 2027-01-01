# WB AI

A local-first AI assistant in the spirit of Ollama, written in Python. Run local models, plug in cloud AI APIs (OpenAI, Anthropic, OpenAI-compatible endpoints like Groq/OpenRouter), manage skills and plugins, and keep a media library (images, videos, audio, documents). ships as a single executable via PyInstaller.

## Features
- Local GGUF inference via `llama-cpp-python` (offline stub fallback when not installed).
- Cloud providers: OpenAI, Anthropic, any OpenAI-compatible endpoint.
- Skills: markdown prompt fragments applied per conversation.
- Plugins: manifest-based extensions.
- Media library: import images/videos/audio/documents, served over HTTP.
- Web chat UI at `http://127.0.0.1:11435/`.
- Ollama-compatible `/api/tags` endpoint.

## Directory layout
```
WB AI/
  models/      # manifests + blobs
  skills/      # installed skill markdown
  plugins/     # installed plugins
  library/     # images/videos/audio/documents
  data/        # config.yaml, wbai.db, logs
```

## Setup
```bash
cd "WB AI"
pip install -r requirements.txt
python -m wb_ai.cli init
python -m wb_ai.cli serve --open
```

## Build executable
```bash
cd "WB AI"
python scripts/build_exe.py            # single file
python scripts/build_exe.py --onedir   # folder distribution
```

## API
- `GET /api/health`
- `GET /api/models`, `POST /api/models`, `POST /api/models/{id}/load`, `DELETE /api/models/{id}`
- `POST /api/chat` `{ model, message, conversation_id, skill_ids, plugin_ids, system_prompt }`
- `GET/POST/DELETE /api/skills`
- `GET /api/plugins`, `POST /api/plugins/{id}/toggle`
- `GET/POST/DELETE /api/library`, `POST /api/library/scan`
- `GET /api/tags` (Ollama compatible)
- `GET /api/conversations`, `GET /api/conversations/{id}`

## Configuring cloud providers
Edit `data/config.yaml`:
```yaml
providers:
  local:
    kind: local
  openai:
    kind: openai
    api_key: sk-...
    base_url: https://api.openai.com/v1
    models: [gpt-4o-mini]
  anthropic:
    kind: anthropic
    api_key: sk-ant-...
    models: [claude-sonnet-4-5]
  groq:
    kind: openai
    api_key: gsk-...
    base_url: https://api.groq.com/openai/v1
    models: [llama-3.3-70b-versatile]
```
