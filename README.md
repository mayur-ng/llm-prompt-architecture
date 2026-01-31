# Prompt Admin Tool

## What, Why & How

**What:** This project provides a comprehensive admin tool for managing LLM prompt configurations, templates, and agent settings via both a web dashboard and CLI, without requiring code changes.

**Why:** During development and testing, prompts often need to be updated as requirements evolve. Different LLMs may require prompt tweaks, and switching LLMs in production is sometimes necessary. This tool enables flexible, code-free management of prompts and LLM settings, streamlining adaptation and deployment.

**How:** The system stores prompt and agent configurations in YAML files, offering CRUD operations, preview, validation, and backup/restore features through a web UI and CLI. It abstracts prompt management from the application code, allowing seamless updates and LLM switching with minimal operational overhead.

Server-side administration for LLM prompt management.

## Features

- 🌐 **Web UI** - Browser-based admin dashboard
- 🖥️ **CLI** - Command-line interface with rich formatting
- 📝 **CRUD Operations** - Create, Read, Update, Delete agents and templates
- 🔍 **Preview** - Test prompts with variables before deployment
- 💾 **Backup/Restore** - Full backup and restore capabilities
- ✅ **Validation** - YAML syntax validation

## Future Enhancements

- **Prompt Versioning:** Planned support for managing multiple versions of prompts, enabling rollback, comparison, and controlled deployment of prompt updates.

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Option 1: Run web admin (default: http://localhost:5000)
python server.py --debug

# Option 2: Use CLI
python cli.py --help
```

## Web Admin

Access the web UI at `http://localhost:5000` after starting the server.

**Authentication:**
Set the `PROMPT_ADMIN_API_KEY` environment variable for production:
```bash
export PROMPT_ADMIN_API_KEY="your-secure-key"
python server.py
```

Default key for development: `dev-key-change-me`

## CLI Commands

```bash
# List all agents
python cli.py list

# Show agent details
python cli.py show debate_facilitator
python cli.py show debate_facilitator --raw  # Show raw YAML

# Create a new agent
python cli.py create my_new_agent --description "My agent"
python cli.py create my_new_agent --from-scaffold  # Use scaffold template

# Delete an agent
python cli.py delete my_agent
python cli.py delete my_agent --force  # Skip confirmation

# List templates for an agent
python cli.py templates debate_facilitator

# Add a template
python cli.py add-template debate_facilitator new_template --base "Your prompt here"
python cli.py add-template debate_facilitator new_template --interactive  # Multi-line input

# Show a specific template
python cli.py show-template debate_facilitator facilitate_turn
python cli.py show-template debate_facilitator facilitate_turn --llm claude

# Preview a rendered prompt
python cli.py preview debate_facilitator facilitate_turn --llm claude
python cli.py preview debate_facilitator facilitate_turn --vars topic="AI" -v speaker="Alice"

# Backup & Restore
python cli.py backup --description "Before major changes"
python cli.py backups  # List all backups
python cli.py restore backup_20240115_143022
python cli.py restore backup_20240115_143022 --force  # Skip confirmation

# Validate agent configuration
python cli.py validate debate_facilitator

# Open agent in editor
python cli.py edit debate_facilitator  # Uses $EDITOR

# Show scaffolds/templates
python cli.py scaffold --type agent
python cli.py scaffold --type template
```

## API Endpoints

All endpoints require `X-API-Key` header or `api_key` query parameter.

### Agents

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/agents` | List all agents |
| GET | `/api/agents/{name}` | Get agent details |
| POST | `/api/agents` | Create new agent |
| PUT | `/api/agents/{name}` | Update agent |
| DELETE | `/api/agents/{name}` | Delete agent |

### Templates

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/agents/{name}/templates` | List templates |
| GET | `/api/agents/{name}/templates/{template}` | Get template |
| POST | `/api/agents/{name}/templates` | Add template |
| PUT | `/api/agents/{name}/templates/{template}` | Update template |
| DELETE | `/api/agents/{name}/templates/{template}` | Delete template |

### System Prompt & Settings

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/agents/{name}/system-prompt` | Get system prompt |
| PUT | `/api/agents/{name}/system-prompt` | Update system prompt |
| GET | `/api/agents/{name}/llm-settings/{llm}` | Get LLM settings |
| PUT | `/api/agents/{name}/llm-settings/{llm}` | Update LLM settings |

### Preview & Validation

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/preview` | Preview rendered prompt |
| POST | `/api/validate` | Validate YAML content |

### Backups

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/backups` | List all backups |
| POST | `/api/backup` | Create new backup |
| POST | `/api/restore/{backup_id}` | Restore from backup |

### Scaffolds

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/scaffold/agent` | Get agent scaffold |
| GET | `/api/scaffold/template` | Get template scaffold |

## API Examples

```bash
# List agents
curl -H "X-API-Key: dev-key-change-me" http://localhost:5000/api/agents

# Get agent details
curl -H "X-API-Key: dev-key-change-me" http://localhost:5000/api/agents/debate_facilitator

# Create agent
curl -X POST -H "X-API-Key: dev-key-change-me" -H "Content-Type: application/json" \
  -d '{"name": "my_agent", "description": "Test", "system_prompt": "You are helpful.", "templates": {}}' \
  http://localhost:5000/api/agents

# Preview prompt
curl -X POST -H "X-API-Key: dev-key-change-me" -H "Content-Type: application/json" \
  -d '{"agent_name": "debate_facilitator", "template_name": "facilitate_turn", "llm_name": "claude", "variables": {"topic": "AI"}}' \
  http://localhost:5000/api/preview

# Create backup
curl -X POST -H "X-API-Key: dev-key-change-me" -H "Content-Type: application/json" \
  -d '{"description": "Manual backup"}' \
  http://localhost:5000/api/backup
```

## Directory Structure

```
admin/
├── cli.py              # Command-line interface
├── server.py           # Flask web server
├── prompt_manager.py   # Core business logic
├── requirements.txt    # Python dependencies
├── README.md           # This file
└── templates/
    └── index.html      # Web UI (SPA)
```

## Security Notes

For production deployment:
1. Change the API key (`PROMPT_ADMIN_API_KEY`)
2. Use HTTPS (reverse proxy with nginx/caddy)
3. Restrict access to admin network
4. Enable proper authentication (OAuth, etc.)
5. Run with a production WSGI server (gunicorn, uwsgi)
