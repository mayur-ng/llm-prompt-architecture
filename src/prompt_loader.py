"""
Prompt Loader - Loads and assembles prompts from agent-centric YAML configurations
Each agent has its own YAML file with base templates + LLM-specific overrides
"""
import os
import re
import yaml
from pathlib import Path
from typing import Dict, Any, Tuple, Optional, List


class PromptLoader:
    """
    Loads prompts from agent-centric YAML configuration files.
    
    Structure:
    - prompts/agents/debate_facilitator.yaml
    - prompts/agents/english_feedback.yaml
    
    Each agent file contains:
    - Shared system prompt
    - Templates with base + llm_overrides
    - LLM-specific settings
    """
    
    def __init__(self, config_path: str = "prompts/prompts.config.yaml"):
        self.base_path = Path(config_path).parent
        self.agents_path = self.base_path / "agents"
        
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        # Cache for loaded agent configs
        self._agent_configs: Dict[str, Dict] = {}
        
        # Cache for response format
        self._response_format: Optional[Dict] = None
    
    def get_provider_config(self, llm_name: str = None, environment: str = "development") -> dict:
        """Get configuration for specified LLM or default based on environment"""
        if llm_name is None:
            env_config = self.config.get("environments", {}).get(environment, {})
            llm_name = env_config.get("default_llm", self.config.get("default_llm", "claude"))
        
        return self.config["providers"].get(llm_name, {})
    
    def load_agent_config(self, agent_name: str) -> Dict[str, Any]:
        """Load and cache agent YAML configuration"""
        if agent_name not in self._agent_configs:
            agent_path = self.agents_path / f"{agent_name}.yaml"
            
            if not agent_path.exists():
                raise ValueError(f"Agent config not found: {agent_path}")
            
            with open(agent_path, 'r') as f:
                self._agent_configs[agent_name] = yaml.safe_load(f)
        
        return self._agent_configs[agent_name]
    
    def load_response_format(self) -> Dict[str, Any]:
        """Load response format configuration"""
        if self._response_format is None:
            response_path = self.base_path / "base" / "response-format.yaml"
            if response_path.exists():
                with open(response_path, 'r') as f:
                    self._response_format = yaml.safe_load(f)
            else:
                self._response_format = {}
        
        return self._response_format
    
    def get_response_schema(self, agent_name: str, template_name: str) -> str:
        """Get response schema as formatted string for prompt injection"""
        agent_config = self.load_agent_config(agent_name)
        
        templates = agent_config.get("templates", {})
        template = templates.get(template_name, {})
        schema = template.get("response_schema", {})
        
        if not schema:
            # Fallback to response-format.yaml
            response_format = self.load_response_format()
            agent_format = response_format.get(agent_name, {})
            responses = agent_format.get("responses", {})
            template_format = responses.get(template_name, {})
            schema = template_format.get("schema", {})
        
        if not schema:
            return "No schema defined"
        
        return yaml.dump(schema, default_flow_style=False)
    
    def get_agent_response_format(self, llm_name: str, agent_name: str, template_name: str = None) -> Optional[Dict]:
        """Get response format configuration for an agent template"""
        agent_config = self.load_agent_config(agent_name)
        
        if template_name:
            templates = agent_config.get("templates", {})
            template = templates.get(template_name, {})
            response_type = template.get("response_type", "text")
            return {"type": response_type}
        
        return None
    
    def build_agent_prompt(
        self,
        llm_name: str,
        agent_name: str,
        template_name: str,
        variables: Dict[str, str]
    ) -> Tuple[str, str]:
        """
        Build a complete prompt for a specific agent and template.
        
        Args:
            llm_name: Name of the LLM (claude, gpt4, gemini)
            agent_name: Name of the agent (debate_facilitator, english_feedback)
            template_name: Name of the prompt template
            variables: Variables to substitute in the template
        
        Returns:
            Tuple of (prompt, system_prompt)
        """
        # Load agent config
        agent_config = self.load_agent_config(agent_name)
        
        # Get system prompt
        system_prompt = agent_config.get("system_prompt", "")
        
        # Get template
        templates = agent_config.get("templates", {})
        template_config = templates.get(template_name, {})
        
        if not template_config:
            raise ValueError(f"Template '{template_name}' not found for agent '{agent_name}'")
        
        # Get LLM-specific override or fall back to base
        llm_overrides = template_config.get("llm_overrides", {})
        
        if llm_name in llm_overrides:
            template = llm_overrides[llm_name]
        else:
            template = template_config.get("base", "")
        
        # Substitute variables using {{variable}} pattern
        prompt = self._substitute_variables(template, variables)
        system_prompt = self._substitute_variables(system_prompt, variables)
        
        return prompt, system_prompt
    
    def _substitute_variables(self, template: str, variables: Dict[str, str]) -> str:
        """Substitute {{variable}} placeholders with values"""
        result = template
        
        for key, value in variables.items():
            # Handle both {{key}} and {{ key }} patterns
            pattern = r'\{\{\s*' + re.escape(key) + r'\s*\}\}'
            result = re.sub(pattern, str(value), result)
        
        return result
    
    def get_llm_settings(self, agent_name: str, llm_name: str) -> Dict[str, Any]:
        """Get LLM-specific settings for an agent"""
        agent_config = self.load_agent_config(agent_name)
        llm_settings = agent_config.get("llm_settings", {})
        return llm_settings.get(llm_name, {})
    
    def get_model_settings(self, agent_name: str, llm_name: str) -> Dict[str, Any]:
        """Get model parameters (temperature, max_tokens, etc.)"""
        settings = self.get_llm_settings(agent_name, llm_name)
        # Filter out non-model settings
        model_keys = ["temperature", "max_tokens", "max_output_tokens", "top_k", "top_p"]
        return {k: v for k, v in settings.items() if k in model_keys}
    
    def list_agents(self) -> List[str]:
        """List available agents"""
        if not self.agents_path.exists():
            return []
        
        agents = []
        for path in self.agents_path.glob("*.yaml"):
            agents.append(path.stem)
        return sorted(agents)
    
    def list_templates(self, agent_name: str) -> List[str]:
        """List available templates for an agent"""
        agent_config = self.load_agent_config(agent_name)
        return list(agent_config.get("templates", {}).keys())
    
    def get_quirks(self, agent_name: str, llm_name: str) -> List[Dict]:
        """Get known quirks and mitigations for an LLM within an agent"""
        settings = self.get_llm_settings(agent_name, llm_name)
        return settings.get("quirks", [])
    
    def get_template_info(self, agent_name: str, template_name: str) -> Dict[str, Any]:
        """Get template metadata (description, response_type, etc.)"""
        agent_config = self.load_agent_config(agent_name)
        templates = agent_config.get("templates", {})
        template = templates.get(template_name, {})
        
        return {
            "description": template.get("description", ""),
            "response_type": template.get("response_type", "text"),
            "has_schema": "response_schema" in template,
            "llm_overrides": list(template.get("llm_overrides", {}).keys())
        }


# =========================================
# USAGE EXAMPLES
# =========================================

if __name__ == "__main__":
    loader = PromptLoader()
    
    print("=" * 60)
    print("AVAILABLE AGENTS & TEMPLATES")
    print("=" * 60)
    
    for agent in loader.list_agents():
        templates = loader.list_templates(agent)
        print(f"\n📦 {agent}:")
        for template in templates:
            info = loader.get_template_info(agent, template)
            overrides = ", ".join(info["llm_overrides"]) or "none"
            print(f"   • {template} ({info['response_type']}) - overrides: {overrides}")
    
    print("\n" + "=" * 60)
    print("BUILD PROMPT EXAMPLE - Claude")
    print("=" * 60)
    
    prompt, system_prompt = loader.build_agent_prompt(
        llm_name="claude",
        agent_name="debate_facilitator",
        template_name="facilitate_turn",
        variables={
            "topic": "Climate Change",
            "speaker_name": "Alex",
            "turn_number": "2",
            "current_round": "1",
            "total_rounds": "3",
            "previous_statements": "- Sam: We need renewable energy.\n- Jordan: Cost is a concern.",
            "mcp_tools": "None"
        }
    )
    
    print(f"\n📋 SYSTEM PROMPT (first 200 chars):\n{system_prompt[:200]}...")
    print(f"\n📝 USER PROMPT (Claude-optimized with XML tags):\n{prompt}")
    
    print("\n" + "=" * 60)
    print("BUILD PROMPT EXAMPLE - Gemini (same template)")
    print("=" * 60)
    
    prompt, _ = loader.build_agent_prompt(
        llm_name="gemini",
        agent_name="debate_facilitator",
        template_name="facilitate_turn",
        variables={
            "topic": "Climate Change",
            "speaker_name": "Alex",
            "turn_number": "2",
            "current_round": "1",
            "total_rounds": "3",
            "previous_statements": "- Sam: We need renewable energy.\n- Jordan: Cost is a concern.",
            "mcp_tools": "None"
        }
    )
    print(f"\n📝 USER PROMPT (Gemini-optimized with labeled sections):\n{prompt}")
    
    print("\n" + "=" * 60)
    print("LLM SETTINGS PER AGENT")
    print("=" * 60)
    
    for agent in loader.list_agents():
        print(f"\n📦 {agent}:")
        for llm in ["claude", "gemini", "gpt4"]:
            settings = loader.get_model_settings(agent, llm)
            print(f"   {llm}: {settings}")
