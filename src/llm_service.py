"""
LLM Service - Unified interface for multiple LLM providers
Supports multiple agents: debate_facilitator, english_feedback
"""
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, Union
import logging

from prompt_loader import PromptLoader
from response_normalizer import ResponseNormalizer, NormalizedResponse

logger = logging.getLogger(__name__)


class LLMProvider(ABC):
    """Abstract base class for LLM providers"""
    
    @abstractmethod
    def generate(self, prompt: str, system_prompt: str = "", **kwargs) -> str:
        pass


class OpenAIProvider(LLMProvider):
    def __init__(self, api_key: str, model: str = "gpt-4-turbo"):
        self.api_key = api_key
        self.model = model
        # In production: self.client = OpenAI(api_key=api_key)
    
    def generate(self, prompt: str, system_prompt: str = "", **kwargs) -> str:
        logger.info(f"Calling OpenAI {self.model}")
        # In production: self.client.chat.completions.create(...)
        # Simulated responses based on context
        if "CEFR" in system_prompt or "English" in system_prompt:
            return '{"cefr_level": "B2", "grammar_score": 0.82, "vocabulary_score": 0.78, "fluency_score": 0.85, "analysis": "Good communication skills with room for improvement.", "suggestions": ["Use more varied vocabulary", "Work on complex sentence structures"]}'
        return "That's an interesting perspective! What do others think about this point?"


class AnthropicProvider(LLMProvider):
    def __init__(self, api_key: str, model: str = "claude-3-opus"):
        self.api_key = api_key
        self.model = model
    
    def generate(self, prompt: str, system_prompt: str = "", **kwargs) -> str:
        logger.info(f"Calling Anthropic {self.model}")
        if "CEFR" in system_prompt or "English" in system_prompt:
            return '{"cefr_level": "B1", "grammar_score": 0.75, "vocabulary_score": 0.70, "fluency_score": 0.72, "analysis": "Solid foundation with clear expression.", "suggestions": ["Expand vocabulary range", "Practice more complex grammar"]}'
        return "Building on what was shared, could you elaborate on how this connects to your experience?"


class GeminiProvider(LLMProvider):
    def __init__(self, api_key: str, model: str = "gemini-pro"):
        self.api_key = api_key
        self.model = model
    
    def generate(self, prompt: str, system_prompt: str = "", **kwargs) -> str:
        logger.info(f"Calling Google {self.model}")
        if "CEFR" in system_prompt or "English" in system_prompt:
            return '{"cefr_level": "B2", "grammar_score": 0.80, "vocabulary_score": 0.76, "fluency_score": 0.82, "analysis": "Strong communicator with good clarity.", "suggestions": ["Focus on reducing filler words", "Use more descriptive language"]}'
        return "Great point! How might this perspective apply in different contexts?"


class LLMService:
    """
    Unified LLM service that:
    1. Loads appropriate prompts per LLM and agent
    2. Routes to correct provider
    3. Handles both text and JSON response formats
    """
    
    PROVIDER_MAP = {
        "gpt4": OpenAIProvider,
        "claude": AnthropicProvider,
        "gemini": GeminiProvider,
    }
    
    def __init__(self, config_path: str = "prompts/prompts.config.yaml", environment: str = "development"):
        self.prompt_loader = PromptLoader(config_path)
        self.normalizer = ResponseNormalizer()
        self.environment = environment
        self._providers: Dict[str, LLMProvider] = {}
    
    def _get_provider(self, llm_name: str) -> LLMProvider:
        """Get or create provider instance"""
        if llm_name not in self._providers:
            config = self.prompt_loader.get_provider_config(llm_name)
            provider_class = self.PROVIDER_MAP[llm_name]
            self._providers[llm_name] = provider_class(
                api_key=config.get("api_key", ""),
                model=config.get("model", "")
            )
        return self._providers[llm_name]
    
    def _get_default_llm(self) -> str:
        """Get default LLM based on environment"""
        env_config = self.prompt_loader.config.get("environments", {}).get(self.environment, {})
        return env_config.get("default_llm", self.prompt_loader.config.get("default_llm", "claude"))

    # =========================================
    # DEBATE FACILITATOR AGENT
    # =========================================
    
    def facilitate_turn(
        self,
        topic: str,
        speaker_name: str,
        turn_number: int = 1,
        current_round: int = 1,
        total_rounds: int = 3,
        previous_statements: str = "",
        mcp_tools: str = "",
        llm_name: Optional[str] = None
    ) -> str:
        """
        Generate a speaking prompt for the current participant.
        
        Args:
            topic: Discussion topic
            speaker_name: Name of current speaker
            turn_number: Current turn number
            current_round: Current round number
            total_rounds: Total number of rounds
            previous_statements: Previous contributions in the discussion
            mcp_tools: Available MCP tools (optional)
            llm_name: Specific LLM to use
        
        Returns:
            Speaking prompt text
        """
        llm_name = llm_name or self._get_default_llm()
        
        prompt, system_prompt = self.prompt_loader.build_agent_prompt(
            llm_name=llm_name,
            agent_name="debate_facilitator",
            template_name="facilitate_turn",
            variables={
                "topic": topic,
                "speaker_name": speaker_name,
                "turn_number": str(turn_number),
                "current_round": str(current_round),
                "total_rounds": str(total_rounds),
                "previous_statements": previous_statements or "None yet - this is the beginning of the discussion.",
                "mcp_tools": mcp_tools or "None"
            }
        )
        
        provider = self._get_provider(llm_name)
        return provider.generate(prompt, system_prompt=system_prompt)
    
    def suggest_direction(
        self,
        statements: str,
        llm_name: Optional[str] = None
    ) -> str:
        """Suggest direction for the discussion based on recent statements."""
        llm_name = llm_name or self._get_default_llm()
        
        prompt, system_prompt = self.prompt_loader.build_agent_prompt(
            llm_name=llm_name,
            agent_name="debate_facilitator",
            template_name="suggest_direction",
            variables={"statements": statements}
        )
        
        provider = self._get_provider(llm_name)
        return provider.generate(prompt, system_prompt=system_prompt)
    
    def generate_opening(
        self,
        topic: str,
        participant_count: int = 3,
        llm_name: Optional[str] = None
    ) -> str:
        """Generate opening prompt for a discussion."""
        llm_name = llm_name or self._get_default_llm()
        
        prompt, system_prompt = self.prompt_loader.build_agent_prompt(
            llm_name=llm_name,
            agent_name="debate_facilitator",
            template_name="generate_opening",
            variables={
                "topic": topic,
                "participant_count": str(participant_count)
            }
        )
        
        provider = self._get_provider(llm_name)
        return provider.generate(prompt, system_prompt=system_prompt)
    
    def provide_encouragement(
        self,
        participant_name: str,
        topic: str,
        llm_name: Optional[str] = None
    ) -> str:
        """Provide encouragement to a participant."""
        llm_name = llm_name or self._get_default_llm()
        
        prompt, system_prompt = self.prompt_loader.build_agent_prompt(
            llm_name=llm_name,
            agent_name="debate_facilitator",
            template_name="provide_encouragement",
            variables={
                "participant_name": participant_name,
                "topic": topic
            }
        )
        
        provider = self._get_provider(llm_name)
        return provider.generate(prompt, system_prompt=system_prompt)
    
    def summarize_discussion(
        self,
        topic: str,
        statements: str,
        participant_count: int = 3,
        llm_name: Optional[str] = None
    ) -> str:
        """Summarize the roundtable discussion."""
        llm_name = llm_name or self._get_default_llm()
        
        prompt, system_prompt = self.prompt_loader.build_agent_prompt(
            llm_name=llm_name,
            agent_name="debate_facilitator",
            template_name="summarize_discussion",
            variables={
                "topic": topic,
                "statements": statements,
                "participant_count": str(participant_count)
            }
        )
        
        provider = self._get_provider(llm_name)
        return provider.generate(prompt, system_prompt=system_prompt)

    # =========================================
    # ENGLISH FEEDBACK AGENT
    # =========================================
    
    def analyze_english(
        self,
        text: str,
        topic: str = "general discussion",
        speaker_info: str = "",
        mcp_tools: str = "",
        llm_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Analyze English proficiency and provide CEFR-based feedback.
        
        Args:
            text: Text to analyze
            topic: Discussion topic
            speaker_info: Information about the speaker(s)
            mcp_tools: Available MCP tools
            llm_name: Specific LLM to use
        
        Returns:
            Dict with cefr_level, scores, analysis, and suggestions
        """
        llm_name = llm_name or self._get_default_llm()
        
        # Get response schema from response format
        response_schema = self.prompt_loader.get_response_schema("english_feedback", "analyze")
        
        prompt, system_prompt = self.prompt_loader.build_agent_prompt(
            llm_name=llm_name,
            agent_name="english_feedback",
            template_name="analyze",
            variables={
                "text": text,
                "topic": topic,
                "speaker_info": speaker_info or "Not provided",
                "mcp_tools": mcp_tools or "None",
                "response_schema": response_schema
            }
        )
        
        provider = self._get_provider(llm_name)
        raw_response = provider.generate(prompt, system_prompt=system_prompt)
        
        # Parse JSON response
        return self._parse_english_feedback(raw_response, llm_name)
    
    def _parse_english_feedback(self, raw_response: str, llm_name: str) -> Dict[str, Any]:
        """Parse English feedback response from LLM."""
        import json
        import re
        
        # Extract JSON from response
        json_str = raw_response.strip()
        
        # Remove markdown wrappers
        for pattern in [r'```json\s*([\s\S]*?)\s*```', r'```\s*([\s\S]*?)\s*```']:
            match = re.search(pattern, json_str)
            if match:
                json_str = match.group(1).strip()
                break
        
        # Find JSON boundaries
        start = json_str.find('{')
        end = json_str.rfind('}')
        if start != -1 and end != -1:
            json_str = json_str[start:end + 1]
        
        try:
            data = json.loads(json_str)
            return {
                "cefr_level": data.get("cefr_level"),
                "grammar_score": float(data.get("grammar_score", 0)),
                "vocabulary_score": float(data.get("vocabulary_score", 0)),
                "fluency_score": float(data.get("fluency_score", 0)),
                "analysis": data.get("analysis", ""),
                "suggestions": data.get("suggestions", []),
                "raw_response": raw_response,
                "parse_success": True
            }
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"Failed to parse English feedback from {llm_name}: {e}")
            return {
                "cefr_level": None,
                "grammar_score": None,
                "vocabulary_score": None,
                "fluency_score": None,
                "analysis": raw_response,
                "suggestions": [],
                "raw_response": raw_response,
                "parse_success": False,
                "parse_error": str(e)
            }

    # =========================================
    # GENERIC AGENT METHOD
    # =========================================
    
    def call_agent(
        self,
        agent_name: str,
        template_name: str,
        variables: Dict[str, str],
        llm_name: Optional[str] = None
    ) -> Union[str, Dict[str, Any]]:
        """
        Generic method to call any agent with any template.
        
        Args:
            agent_name: Name of the agent (e.g., 'debate_facilitator', 'english_feedback')
            template_name: Name of the prompt template
            variables: Variables to substitute in the template
            llm_name: Specific LLM to use
        
        Returns:
            Response (string for text, dict for JSON)
        """
        llm_name = llm_name or self._get_default_llm()
        
        prompt, system_prompt = self.prompt_loader.build_agent_prompt(
            llm_name=llm_name,
            agent_name=agent_name,
            template_name=template_name,
            variables=variables
        )
        
        provider = self._get_provider(llm_name)
        response = provider.generate(prompt, system_prompt=system_prompt)
        
        # Check if response format is JSON
        response_format = self.prompt_loader.get_agent_response_format(llm_name, agent_name)
        if response_format and response_format.get("type") == "json":
            return self._parse_json_response(response, llm_name)
        
        return response
    
    def _parse_json_response(self, raw_response: str, llm_name: str) -> Dict[str, Any]:
        """Parse generic JSON response."""
        import json
        import re
        
        json_str = raw_response.strip()
        
        # Remove markdown wrappers
        for pattern in [r'```json\s*([\s\S]*?)\s*```', r'```\s*([\s\S]*?)\s*```']:
            match = re.search(pattern, json_str)
            if match:
                json_str = match.group(1).strip()
                break
        
        start = json_str.find('{')
        end = json_str.rfind('}')
        if start != -1 and end != -1:
            json_str = json_str[start:end + 1]
        
        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse JSON from {llm_name}: {e}")
            return {"raw_response": raw_response, "parse_error": str(e)}


# =========================================
# USAGE EXAMPLES
# =========================================

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    service = LLMService()
    
    print("=" * 60)
    print("DEBATE FACILITATOR EXAMPLES")
    print("=" * 60)
    
    # Generate opening
    opening = service.generate_opening(
        topic="The impact of AI on education",
        participant_count=4,
        llm_name="claude"
    )
    print(f"\n📢 Opening Prompt:\n{opening}")
    
    # Facilitate a turn
    prompt = service.facilitate_turn(
        topic="The impact of AI on education",
        speaker_name="Alex",
        turn_number=2,
        current_round=1,
        total_rounds=3,
        previous_statements="- Sam: AI can personalize learning for each student.\n- Jordan: But we risk losing human connection in education.",
        llm_name="claude"
    )
    print(f"\n🎯 Speaking Prompt for Alex:\n{prompt}")
    
    # Suggest direction
    direction = service.suggest_direction(
        statements="- AI personalization benefits\n- Human connection concerns\n- Cost of implementation",
        llm_name="claude"
    )
    print(f"\n🧭 Suggested Direction:\n{direction}")
    
    # Summarize
    summary = service.summarize_discussion(
        topic="The impact of AI on education",
        statements="- Sam: AI can personalize learning.\n- Jordan: Human connection is at risk.\n- Alex: We need balanced approach.",
        participant_count=3,
        llm_name="claude"
    )
    print(f"\n📝 Summary:\n{summary}")
    
    print("\n" + "=" * 60)
    print("ENGLISH FEEDBACK EXAMPLES")
    print("=" * 60)
    
    # Analyze English
    result = service.analyze_english(
        text="I think that AI is very important for the future. It can help many peoples to learn more better. In my opinion, we should use it careful.",
        topic="AI in Education",
        speaker_info="User A - Student",
        llm_name="claude"
    )
    print(f"\n📊 English Analysis:")
    print(f"   CEFR Level: {result.get('cefr_level')}")
    print(f"   Grammar: {result.get('grammar_score')}")
    print(f"   Vocabulary: {result.get('vocabulary_score')}")
    print(f"   Fluency: {result.get('fluency_score')}")
    print(f"   Suggestions: {result.get('suggestions')}")
    
    print("\n" + "=" * 60)
    print("GENERIC AGENT CALL EXAMPLE")
    print("=" * 60)
    
    # Using generic call_agent method
    response = service.call_agent(
        agent_name="debate_facilitator",
        template_name="provide_encouragement",
        variables={
            "participant_name": "Riley",
            "topic": "climate change solutions"
        },
        llm_name="gemini"
    )
    print(f"\n💪 Encouragement:\n{response}")
