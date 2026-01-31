"""
Prompt Admin Server - Flask-based web API for prompt management
"""
import os
from flask import Flask, request, jsonify, render_template, send_from_directory
from functools import wraps

from prompt_manager import PromptManager

app = Flask(__name__, static_folder='static', template_folder='templates')
app.config['JSON_SORT_KEYS'] = False

# Initialize prompt manager
manager = PromptManager()

# Simple API key auth (for production, use proper auth)
API_KEY = os.environ.get("PROMPT_ADMIN_API_KEY", "dev-key-change-me")


def require_api_key(f):
    """Simple API key authentication decorator."""
    @wraps(f)
    def decorated(*args, **kwargs):
        key = request.headers.get("X-API-Key") or request.args.get("api_key")
        if key != API_KEY:
            return jsonify({"error": "Unauthorized"}), 401
        return f(*args, **kwargs)
    return decorated


# =========================================
# WEB UI ROUTES
# =========================================

@app.route('/')
def index():
    """Admin dashboard."""
    return render_template('index.html')


@app.route('/agents/<agent_name>')
def agent_detail(agent_name):
    """Agent detail page."""
    return render_template('agent_detail.html', agent_name=agent_name)


@app.route('/agents/<agent_name>/templates/<template_name>')
def template_editor(agent_name, template_name):
    """Template editor page."""
    return render_template('template_editor.html', agent_name=agent_name, template_name=template_name)


# =========================================
# API ROUTES - AGENTS
# =========================================

@app.route('/api/agents', methods=['GET'])
@require_api_key
def list_agents():
    """List all agents."""
    try:
        agents = manager.list_agents()
        return jsonify({"agents": agents})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/agents/<agent_name>', methods=['GET'])
@require_api_key
def get_agent(agent_name):
    """Get agent details."""
    try:
        agent = manager.get_agent(agent_name)
        return jsonify(agent)
    except ValueError as e:
        return jsonify({"error": str(e)}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/agents', methods=['POST'])
@require_api_key
def create_agent():
    """Create a new agent."""
    try:
        data = request.get_json()
        agent_name = data.pop('name', None)
        
        if not agent_name:
            return jsonify({"error": "Agent name is required"}), 400
        
        agent = manager.create_agent(agent_name, data)
        return jsonify({"message": "Agent created", "agent": agent}), 201
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/agents/<agent_name>', methods=['PUT'])
@require_api_key
def update_agent(agent_name):
    """Update an agent."""
    try:
        data = request.get_json()
        agent = manager.update_agent(agent_name, data)
        return jsonify({"message": "Agent updated", "agent": agent})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/agents/<agent_name>', methods=['DELETE'])
@require_api_key
def delete_agent(agent_name):
    """Delete an agent."""
    try:
        manager.delete_agent(agent_name)
        return jsonify({"message": f"Agent '{agent_name}' deleted"})
    except ValueError as e:
        return jsonify({"error": str(e)}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =========================================
# API ROUTES - TEMPLATES
# =========================================

@app.route('/api/agents/<agent_name>/templates', methods=['GET'])
@require_api_key
def list_templates(agent_name):
    """List templates for an agent."""
    try:
        agent = manager.get_agent(agent_name)
        templates = agent.get("templates", {})
        return jsonify({"templates": list(templates.keys())})
    except ValueError as e:
        return jsonify({"error": str(e)}), 404


@app.route('/api/agents/<agent_name>/templates/<template_name>', methods=['GET'])
@require_api_key
def get_template(agent_name, template_name):
    """Get a specific template."""
    try:
        template = manager.get_template(agent_name, template_name)
        return jsonify(template)
    except ValueError as e:
        return jsonify({"error": str(e)}), 404


@app.route('/api/agents/<agent_name>/templates', methods=['POST'])
@require_api_key
def add_template(agent_name):
    """Add a new template to an agent."""
    try:
        data = request.get_json()
        template_name = data.pop('name', None)
        
        if not template_name:
            return jsonify({"error": "Template name is required"}), 400
        
        agent = manager.add_template(agent_name, template_name, data)
        return jsonify({"message": "Template added", "agent": agent}), 201
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route('/api/agents/<agent_name>/templates/<template_name>', methods=['PUT'])
@require_api_key
def update_template(agent_name, template_name):
    """Update a template."""
    try:
        data = request.get_json()
        agent = manager.update_template(agent_name, template_name, data)
        return jsonify({"message": "Template updated", "agent": agent})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route('/api/agents/<agent_name>/templates/<template_name>', methods=['DELETE'])
@require_api_key
def delete_template(agent_name, template_name):
    """Delete a template."""
    try:
        agent = manager.delete_template(agent_name, template_name)
        return jsonify({"message": "Template deleted", "agent": agent})
    except ValueError as e:
        return jsonify({"error": str(e)}), 404


# =========================================
# API ROUTES - SYSTEM PROMPT
# =========================================

@app.route('/api/agents/<agent_name>/system-prompt', methods=['GET'])
@require_api_key
def get_system_prompt(agent_name):
    """Get system prompt for an agent."""
    try:
        prompt = manager.get_system_prompt(agent_name)
        return jsonify({"system_prompt": prompt})
    except ValueError as e:
        return jsonify({"error": str(e)}), 404


@app.route('/api/agents/<agent_name>/system-prompt', methods=['PUT'])
@require_api_key
def update_system_prompt(agent_name):
    """Update system prompt for an agent."""
    try:
        data = request.get_json()
        system_prompt = data.get('system_prompt', '')
        agent = manager.update_system_prompt(agent_name, system_prompt)
        return jsonify({"message": "System prompt updated", "agent": agent})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


# =========================================
# API ROUTES - LLM SETTINGS
# =========================================

@app.route('/api/agents/<agent_name>/llm-settings/<llm_name>', methods=['GET'])
@require_api_key
def get_llm_settings(agent_name, llm_name):
    """Get LLM settings for an agent."""
    try:
        settings = manager.get_llm_settings(agent_name, llm_name)
        return jsonify(settings)
    except ValueError as e:
        return jsonify({"error": str(e)}), 404


@app.route('/api/agents/<agent_name>/llm-settings/<llm_name>', methods=['PUT'])
@require_api_key
def update_llm_settings(agent_name, llm_name):
    """Update LLM settings for an agent."""
    try:
        data = request.get_json()
        agent = manager.update_llm_settings(agent_name, llm_name, data)
        return jsonify({"message": "LLM settings updated", "agent": agent})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


# =========================================
# API ROUTES - PREVIEW & VALIDATION
# =========================================

@app.route('/api/preview', methods=['POST'])
@require_api_key
def preview_prompt():
    """Preview a rendered prompt."""
    try:
        data = request.get_json()
        
        agent_name = data.get('agent_name')
        template_name = data.get('template_name')
        llm_name = data.get('llm_name', 'claude')
        variables = data.get('variables', {})
        
        if not agent_name or not template_name:
            return jsonify({"error": "agent_name and template_name are required"}), 400
        
        prompt, system_prompt = manager.preview_prompt(
            agent_name, template_name, llm_name, variables
        )
        
        return jsonify({
            "prompt": prompt,
            "system_prompt": system_prompt,
            "llm_name": llm_name
        })
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route('/api/validate', methods=['POST'])
@require_api_key
def validate_yaml():
    """Validate YAML content."""
    try:
        data = request.get_json()
        yaml_content = data.get('yaml', '')
        
        is_valid, message = manager.validate_yaml(yaml_content)
        
        return jsonify({
            "valid": is_valid,
            "message": message
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =========================================
# API ROUTES - BACKUPS
# =========================================

@app.route('/api/backups', methods=['GET'])
@require_api_key
def list_backups():
    """List all backups."""
    try:
        backups = manager.list_backups()
        return jsonify({"backups": backups})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/backup', methods=['POST'])
@require_api_key
def create_backup():
    """Create a new backup."""
    try:
        data = request.get_json() or {}
        description = data.get('description', '')
        
        backup_id = manager.create_backup(description)
        
        return jsonify({
            "message": "Backup created",
            "backup_id": backup_id
        }), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/restore/<backup_id>', methods=['POST'])
@require_api_key
def restore_backup(backup_id):
    """Restore from a backup."""
    try:
        manager.restore_backup(backup_id)
        return jsonify({"message": f"Restored from backup: {backup_id}"})
    except ValueError as e:
        return jsonify({"error": str(e)}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =========================================
# API ROUTES - SCAFFOLDS
# =========================================

@app.route('/api/scaffold/agent', methods=['GET'])
@require_api_key
def get_agent_scaffold():
    """Get agent scaffold/template."""
    scaffold = manager.get_agent_scaffold()
    return jsonify(scaffold)


@app.route('/api/scaffold/template', methods=['GET'])
@require_api_key
def get_template_scaffold():
    """Get template scaffold."""
    scaffold = manager.get_template_scaffold()
    return jsonify(scaffold)


# =========================================
# ERROR HANDLERS
# =========================================

@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Not found"}), 404


@app.errorhandler(500)
def server_error(e):
    return jsonify({"error": "Internal server error"}), 500


# =========================================
# MAIN
# =========================================

if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Prompt Admin Server')
    parser.add_argument('--host', default='0.0.0.0', help='Host to bind to')
    parser.add_argument('--port', type=int, default=5000, help='Port to listen on')
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    
    args = parser.parse_args()
    
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║                    Prompt Admin Server                        ║
╠══════════════════════════════════════════════════════════════╣
║  URL:     http://{args.host}:{args.port}                              
║  API Key: {API_KEY[:10]}... (set PROMPT_ADMIN_API_KEY env var)     
║  Debug:   {args.debug}                                              
╚══════════════════════════════════════════════════════════════╝
    """)
    
    app.run(host=args.host, port=args.port, debug=args.debug)
