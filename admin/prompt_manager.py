"""
Prompt Manager - Core logic for managing prompt configurations
"""
import os
import re
import yaml
import shutil
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple


class PromptManager:
    """
    Manages prompt configurations for LLM agents.
    Provides CRUD operations for agents, templates, and configurations.
    """
    
    def __init__(self, prompts_dir: str = None):
        """
        Initialize the prompt manager.
        
        Args:
            prompts_dir: Path to prompts directory (default: ../prompts)
        """
        if prompts_dir is None:
            prompts_dir = Path(__file__).parent.parent / "prompts"
        
        self.prompts_dir = Path(prompts_dir)
        self.agents_dir = self.prompts_dir / "agents"
        self.backups_dir = self.prompts_dir.parent / "backups"
        self.config_path = self.prompts_dir / "prompts.config.yaml"
        
        # Ensure directories exist
        self.agents_dir.mkdir(parents=True, exist_ok=True)
        self.backups_dir.mkdir(parents=True, exist_ok=True)
    
    # =========================================
    # AGENT OPERATIONS
    # =========================================
    
    def list_agents(self) -> List[Dict[str, Any]]:
        """List all available agents with metadata."""
        agents = []
        
        for path in self.agents_dir.glob("*.yaml"):
            try:
                with open(path, 'r') as f:
                    config = yaml.safe_load(f)
                
                agents.append({
                    "name": path.stem,
                    "file": str(path.relative_to(self.prompts_dir)),
                    "description": config.get("description", ""),
                    "version": config.get("version", "1.0"),
                    "templates": list(config.get("templates", {}).keys()),
                    "llm_settings": list(config.get("llm_settings", {}).keys())
                })
            except Exception as e:
                agents.append({
                    "name": path.stem,
                    "file": str(path.relative_to(self.prompts_dir)),
                    "error": str(e)
                })
        
        return sorted(agents, key=lambda x: x["name"])
    
    def get_agent(self, agent_name: str) -> Dict[str, Any]:
        """Get full agent configuration."""
        agent_path = self.agents_dir / f"{agent_name}.yaml"
        
        if not agent_path.exists():
            raise ValueError(f"Agent not found: {agent_name}")
        
        with open(agent_path, 'r') as f:
            return yaml.safe_load(f)
    
    def create_agent(self, agent_name: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a new agent.
        
        Args:
            agent_name: Name of the agent (will be used as filename)
            config: Agent configuration dict
        
        Returns:
            Created agent configuration
        """
        agent_path = self.agents_dir / f"{agent_name}.yaml"
        
        if agent_path.exists():
            raise ValueError(f"Agent already exists: {agent_name}")
        
        # Validate configuration
        self._validate_agent_config(config)
        
        # Add metadata
        config["name"] = agent_name
        if "version" not in config:
            config["version"] = "1.0"
        
        # Save
        with open(agent_path, 'w') as f:
            yaml.dump(config, f, default_flow_style=False, sort_keys=False, allow_unicode=True)
        
        # Update main config
        self._update_main_config_agents()
        
        return config
    
    def update_agent(self, agent_name: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Update an existing agent."""
        agent_path = self.agents_dir / f"{agent_name}.yaml"
        
        if not agent_path.exists():
            raise ValueError(f"Agent not found: {agent_name}")
        
        # Validate configuration
        self._validate_agent_config(config)
        
        # Backup before update
        self._backup_file(agent_path)
        
        # Save
        with open(agent_path, 'w') as f:
            yaml.dump(config, f, default_flow_style=False, sort_keys=False, allow_unicode=True)
        
        return config
    
    def delete_agent(self, agent_name: str) -> bool:
        """Delete an agent."""
        agent_path = self.agents_dir / f"{agent_name}.yaml"
        
        if not agent_path.exists():
            raise ValueError(f"Agent not found: {agent_name}")
        
        # Backup before delete
        self._backup_file(agent_path)
        
        # Delete
        agent_path.unlink()
        
        # Update main config
        self._update_main_config_agents()
        
        return True
    
    # =========================================
    # TEMPLATE OPERATIONS
    # =========================================
    
    def get_template(self, agent_name: str, template_name: str) -> Dict[str, Any]:
        """Get a specific template from an agent."""
        config = self.get_agent(agent_name)
        templates = config.get("templates", {})
        
        if template_name not in templates:
            raise ValueError(f"Template not found: {template_name} in agent {agent_name}")
        
        return templates[template_name]
    
    def add_template(
        self,
        agent_name: str,
        template_name: str,
        template_config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Add a new template to an agent."""
        config = self.get_agent(agent_name)
        
        if "templates" not in config:
            config["templates"] = {}
        
        if template_name in config["templates"]:
            raise ValueError(f"Template already exists: {template_name}")
        
        # Validate template
        self._validate_template_config(template_config)
        
        config["templates"][template_name] = template_config
        
        return self.update_agent(agent_name, config)
    
    def update_template(
        self,
        agent_name: str,
        template_name: str,
        template_config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Update an existing template."""
        config = self.get_agent(agent_name)
        
        if template_name not in config.get("templates", {}):
            raise ValueError(f"Template not found: {template_name}")
        
        # Validate template
        self._validate_template_config(template_config)
        
        config["templates"][template_name] = template_config
        
        return self.update_agent(agent_name, config)
    
    def delete_template(self, agent_name: str, template_name: str) -> Dict[str, Any]:
        """Delete a template from an agent."""
        config = self.get_agent(agent_name)
        
        if template_name not in config.get("templates", {}):
            raise ValueError(f"Template not found: {template_name}")
        
        del config["templates"][template_name]
        
        return self.update_agent(agent_name, config)
    
    # =========================================
    # SYSTEM PROMPT OPERATIONS
    # =========================================
    
    def get_system_prompt(self, agent_name: str) -> str:
        """Get system prompt for an agent."""
        config = self.get_agent(agent_name)
        return config.get("system_prompt", "")
    
    def update_system_prompt(self, agent_name: str, system_prompt: str) -> Dict[str, Any]:
        """Update system prompt for an agent."""
        config = self.get_agent(agent_name)
        config["system_prompt"] = system_prompt
        return self.update_agent(agent_name, config)
    
    # =========================================
    # LLM SETTINGS OPERATIONS
    # =========================================
    
    def get_llm_settings(self, agent_name: str, llm_name: str) -> Dict[str, Any]:
        """Get LLM-specific settings for an agent."""
        config = self.get_agent(agent_name)
        settings = config.get("llm_settings", {})
        return settings.get(llm_name, {})
    
    def update_llm_settings(
        self,
        agent_name: str,
        llm_name: str,
        settings: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Update LLM-specific settings for an agent."""
        config = self.get_agent(agent_name)
        
        if "llm_settings" not in config:
            config["llm_settings"] = {}
        
        config["llm_settings"][llm_name] = settings
        
        return self.update_agent(agent_name, config)
    
    # =========================================
    # PREVIEW & VALIDATION
    # =========================================
    
    def preview_prompt(
        self,
        agent_name: str,
        template_name: str,
        llm_name: str,
        variables: Dict[str, str]
    ) -> Tuple[str, str]:
        """
        Preview a rendered prompt with variables substituted.
        
        Returns:
            Tuple of (rendered_prompt, system_prompt)
        """
        config = self.get_agent(agent_name)
        
        # Get system prompt
        system_prompt = config.get("system_prompt", "")
        
        # Get template
        template_config = config.get("templates", {}).get(template_name, {})
        
        if not template_config:
            raise ValueError(f"Template not found: {template_name}")
        
        # Get LLM-specific override or base
        llm_overrides = template_config.get("llm_overrides", {})
        
        if llm_name in llm_overrides:
            template = llm_overrides[llm_name]
        else:
            template = template_config.get("base", "")
        
        # Substitute variables
        rendered = self._substitute_variables(template, variables)
        system_rendered = self._substitute_variables(system_prompt, variables)
        
        return rendered, system_rendered
    
    def validate_yaml(self, yaml_content: str) -> Tuple[bool, str]:
        """Validate YAML content."""
        try:
            yaml.safe_load(yaml_content)
            return True, "Valid YAML"
        except yaml.YAMLError as e:
            return False, str(e)
    
    def _validate_agent_config(self, config: Dict[str, Any]) -> None:
        """Validate agent configuration structure."""
        # Check required fields
        if "system_prompt" not in config:
            raise ValueError("Missing required field: system_prompt")
        
        if "templates" not in config:
            raise ValueError("Missing required field: templates")
        
        # Validate templates
        for name, template in config.get("templates", {}).items():
            self._validate_template_config(template, name)
    
    def _validate_template_config(self, config: Dict[str, Any], name: str = "template") -> None:
        """Validate template configuration structure."""
        if "base" not in config and "llm_overrides" not in config:
            raise ValueError(f"Template '{name}' must have either 'base' or 'llm_overrides'")
        
        if "response_type" not in config:
            config["response_type"] = "text"  # Default
    
    def _substitute_variables(self, template: str, variables: Dict[str, str]) -> str:
        """Substitute {{variable}} placeholders."""
        result = template
        for key, value in variables.items():
            pattern = r'\{\{\s*' + re.escape(key) + r'\s*\}\}'
            result = re.sub(pattern, str(value), result)
        return result
    
    # =========================================
    # BACKUP & RESTORE
    # =========================================
    
    def create_backup(self, description: str = "") -> str:
        """
        Create a full backup of all prompts.
        
        Returns:
            Backup ID (timestamp-based)
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_id = f"backup_{timestamp}"
        backup_path = self.backups_dir / backup_id
        
        # Copy entire prompts directory
        shutil.copytree(self.prompts_dir, backup_path)
        
        # Save metadata
        metadata = {
            "id": backup_id,
            "created_at": datetime.now().isoformat(),
            "description": description,
            "agents": [a["name"] for a in self.list_agents()]
        }
        
        with open(backup_path / "backup_metadata.yaml", 'w') as f:
            yaml.dump(metadata, f)
        
        return backup_id
    
    def list_backups(self) -> List[Dict[str, Any]]:
        """List all available backups."""
        backups = []
        
        for path in self.backups_dir.iterdir():
            if path.is_dir() and path.name.startswith("backup_"):
                metadata_path = path / "backup_metadata.yaml"
                
                if metadata_path.exists():
                    with open(metadata_path, 'r') as f:
                        metadata = yaml.safe_load(f)
                    backups.append(metadata)
                else:
                    backups.append({
                        "id": path.name,
                        "created_at": "Unknown",
                        "description": ""
                    })
        
        return sorted(backups, key=lambda x: x.get("created_at", ""), reverse=True)
    
    def restore_backup(self, backup_id: str) -> bool:
        """Restore prompts from a backup."""
        backup_path = self.backups_dir / backup_id
        
        if not backup_path.exists():
            raise ValueError(f"Backup not found: {backup_id}")
        
        # Create backup of current state first
        self.create_backup("Auto-backup before restore")
        
        # Clear current agents
        for path in self.agents_dir.glob("*.yaml"):
            path.unlink()
        
        # Restore from backup
        backup_agents = backup_path / "agents"
        if backup_agents.exists():
            for path in backup_agents.glob("*.yaml"):
                shutil.copy(path, self.agents_dir / path.name)
        
        return True
    
    def _backup_file(self, file_path: Path) -> None:
        """Create a quick backup of a single file."""
        if file_path.exists():
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_name = f"{file_path.stem}_{timestamp}{file_path.suffix}"
            backup_path = self.backups_dir / "file_backups"
            backup_path.mkdir(exist_ok=True)
            shutil.copy(file_path, backup_path / backup_name)
    
    def _update_main_config_agents(self) -> None:
        """Update the main config file with current agents list."""
        if not self.config_path.exists():
            return
        
        with open(self.config_path, 'r') as f:
            config = yaml.safe_load(f)
        
        # Update agents list
        agents = []
        for agent in self.list_agents():
            if "error" not in agent:
                agents.append({
                    "name": agent["name"],
                    "file": agent["file"],
                    "description": agent["description"]
                })
        
        config["agents"] = agents
        
        with open(self.config_path, 'w') as f:
            yaml.dump(config, f, default_flow_style=False, sort_keys=False)
    
    # =========================================
    # TEMPLATE SCAFFOLDING
    # =========================================
    
    def get_agent_scaffold(self) -> Dict[str, Any]:
        """Get a scaffold/template for creating a new agent."""
        return {
            "name": "new_agent",
            "description": "Description of what this agent does",
            "version": "1.0",
            "system_prompt": "You are a helpful assistant.\n\nYour role is to:\n1. Help users with their tasks\n2. Provide accurate information\n3. Be concise and clear",
            "templates": {
                "default": {
                    "description": "Default template",
                    "response_type": "text",
                    "base": "{{input}}\n\nPlease provide a helpful response.",
                    "llm_overrides": {
                        "claude": "<input>\n{{input}}\n</input>\n\n<instructions>\nPlease provide a helpful response.\n</instructions>",
                        "gemini": "INPUT: {{input}}\n\nTASK: Please provide a helpful response."
                    }
                }
            },
            "llm_settings": {
                "claude": {
                    "temperature": 0.2,
                    "max_tokens": 2048
                },
                "gemini": {
                    "temperature": 0.25,
                    "max_output_tokens": 2048
                },
                "gpt4": {
                    "temperature": 0.3,
                    "max_tokens": 2048
                }
            }
        }
    
    def get_template_scaffold(self) -> Dict[str, Any]:
        """Get a scaffold for creating a new template."""
        return {
            "description": "Template description",
            "response_type": "text",  # or "json"
            "base": "{{variable1}}\n\nInstructions here.",
            "llm_overrides": {
                "claude": "<context>\n{{variable1}}\n</context>\n\n<instructions>\nInstructions here.\n</instructions>",
                "gemini": "CONTEXT:\n{{variable1}}\n\nTASK: Instructions here."
            }
        }
