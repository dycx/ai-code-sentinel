# AI Code Sentinel

A multi-agent code review system that uses AI to automatically analyze pull requests, detect security vulnerabilities, identify performance bottlenecks, and enforce coding standards.

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│  GitHub App  │────▶│ Orchestrator │────▶│   Report    │
│  Webhook     │     │    Agent     │     │  Generator  │
└─────────────┘     └──────┬───────┘     └─────────────┘
                           │
              ┌────────────┼────────────┐
              ▼            ▼            ▼
        ┌──────────┐ ┌──────────┐ ┌──────────┐
        │ Security │ │  Perf    │ │  Style   │
        │ Analyzer │ │ Profiler │ │ Checker  │
        └──────────┘ └──────────┘ └──────────┘
```

## Features

- **Multi-Agent Pipeline**: Orchestrator agent delegates to specialized sub-agents
- **Security Analysis**: Detects OWASP Top 10 vulnerabilities, hardcoded secrets, SQL injection patterns
- **Performance Profiling**: Identifies N+1 queries, memory leaks, inefficient algorithms
- **Style Enforcement**: Customizable rules beyond traditional linters
- **GitHub Integration**: Automatic PR comments with inline suggestions
- **Cost Tracking**: Token usage dashboard per review

## Quick Start

```bash
pip install -r requirements.txt
cp .env.example .env
# Configure your API keys in .env
python -m sentinel serve --port 8080
```

## Configuration

```yaml
# sentinel.yaml
agents:
  orchestrator:
    model: mimo-v2.5-pro
    max_tokens: 4096
  security:
    model: mimo-v2.5-pro
    temperature: 0.1
  performance:
    model: mimo-v2.5-pro
    temperature: 0.2
  style:
    model: mimo-v2.5-lite
    temperature: 0.3

github:
  app_id: ${GITHUB_APP_ID}
  private_key: ${GITHUB_PRIVATE_KEY}
  webhook_secret: ${GITHUB_WEBHOOK_SECRET}

limits:
  max_files_per_review: 50
  max_tokens_per_review: 100000
  daily_review_limit: 200
```

## Token Usage

Average token consumption per review:
- Small PR (< 100 LOC): ~8,000 tokens
- Medium PR (100-500 LOC): ~25,000 tokens
- Large PR (500+ LOC): ~60,000 tokens

Monthly estimate for a 20-person team: ~15M tokens

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/webhook` | POST | GitHub webhook handler |
| `/health` | GET | Health check |
| `/usage` | GET | Token usage statistics |

## License

MIT
