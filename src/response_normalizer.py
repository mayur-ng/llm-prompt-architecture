"""
Response Normalizer - Ensures consistent response format across different LLMs
"""
import json
import re
import logging
from typing import Optional, Any
from dataclasses import dataclass
from enum import Enum

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Intent(Enum):
    INQUIRY = "inquiry"
    COMPLAINT = "complaint"
    REQUEST = "request"
    FEEDBACK = "feedback"
    ESCALATION = "escalation"


@dataclass
class Action:
    type: str
    priority: Optional[str] = None
    metadata: Optional[dict] = None


@dataclass
class NormalizedResponse:
    """Standard response format that all LLM responses are normalized to"""
    intent: str
    response: str
    confidence: float
    action: Action
    suggested_followups: list[str]
    raw_response: str  # Keep original for debugging
    parse_warnings: list[str]  # Track any issues during normalization


class ResponseNormalizer:
    """
    Normalizes LLM responses to a consistent format.
    Handles common parsing issues and format variations.
    """
    
    def __init__(self, strict_mode: bool = False):
        self.strict_mode = strict_mode
        self.warnings = []
    
    def normalize(self, raw_response: str, llm_name: str) -> NormalizedResponse:
        """Main entry point - normalize response based on LLM source"""
        self.warnings = []
        
        # Step 1: Extract JSON from response
        json_str = self._extract_json(raw_response, llm_name)
        
        # Step 2: Repair common JSON issues
        json_str = self._repair_json(json_str, llm_name)
        
        # Step 3: Parse JSON
        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON after repair: {e}")
            return self._create_fallback_response(raw_response, str(e))
        
        # Step 4: Validate and normalize fields
        return self._normalize_fields(data, raw_response)
    
    def _extract_json(self, raw: str, llm_name: str) -> str:
        """Extract JSON object from potentially wrapped response"""
        
        # Remove markdown code blocks (common with GPT-4)
        patterns = [
            r'```json\s*([\s\S]*?)\s*```',  # ```json ... ```
            r'```\s*([\s\S]*?)\s*```',       # ``` ... ```
        ]
        
        for pattern in patterns:
            match = re.search(pattern, raw)
            if match:
                self.warnings.append(f"Removed markdown wrapper from {llm_name} response")
                return match.group(1).strip()
        
        # Remove common preambles (Claude/Gemini)
        preambles = [
            r"^Here(?:'s| is) the (?:JSON|response)[:\s]*",
            r"^Based on .*?, here(?:'s| is)[:\s]*",
            r"^I'll respond with[:\s]*",
        ]
        
        cleaned = raw.strip()
        for pattern in preambles:
            cleaned = re.sub(pattern, '', cleaned, flags=re.IGNORECASE)
        
        if cleaned != raw.strip():
            self.warnings.append(f"Removed preamble text from {llm_name} response")
        
        # Find JSON object boundaries
        start = cleaned.find('{')
        end = cleaned.rfind('}')
        
        if start != -1 and end != -1 and end > start:
            return cleaned[start:end + 1]
        
        return cleaned
    
    def _repair_json(self, json_str: str, llm_name: str) -> str:
        """Fix common JSON formatting issues"""
        original = json_str
        
        # Fix: Single quotes to double quotes (Gemini issue)
        if "'" in json_str and '"' not in json_str:
            json_str = json_str.replace("'", '"')
            self.warnings.append("Replaced single quotes with double quotes")
        
        # Fix: Trailing commas in arrays/objects
        json_str = re.sub(r',\s*([}\]])', r'\1', json_str)
        if json_str != original:
            self.warnings.append("Removed trailing commas")
        
        # Fix: Unescaped newlines in strings
        json_str = re.sub(r'(?<!\\)\n(?=.*")', '\\n', json_str)
        
        # Fix: Missing quotes around keys
        json_str = re.sub(r'(\{|\,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*:', r'\1"\2":', json_str)
        
        return json_str
    
    def _normalize_fields(self, data: dict, raw: str) -> NormalizedResponse:
        """Ensure all fields match expected format and types"""
        
        # Normalize intent
        intent = data.get("intent", "inquiry").lower()
        valid_intents = [i.value for i in Intent]
        if intent not in valid_intents:
            self.warnings.append(f"Unknown intent '{intent}', defaulting to 'inquiry'")
            intent = "inquiry"
        
        # Normalize confidence (ensure 0-1 range)
        confidence = data.get("confidence", 0.5)
        if isinstance(confidence, str):
            confidence = float(confidence)
        if confidence > 1:
            confidence = confidence / 100  # Handle percentage format
            self.warnings.append("Converted confidence from percentage to decimal")
        confidence = max(0, min(1, confidence))
        
        # Normalize action
        action_data = data.get("action", {"type": "none"})
        if isinstance(action_data, str):
            action_data = {"type": action_data}
        action = Action(
            type=action_data.get("type", "none"),
            priority=action_data.get("priority"),
            metadata=action_data.get("metadata")
        )
        
        # Normalize response text (truncate if needed)
        response_text = data.get("response", "")
        if len(response_text) > 500:
            response_text = response_text[:497] + "..."
            self.warnings.append("Truncated response to 500 characters")
        
        # Normalize followups
        followups = data.get("suggested_followups", [])
        if isinstance(followups, str):
            followups = [followups]
        followups = followups[:3]  # Max 3 followups
        
        return NormalizedResponse(
            intent=intent,
            response=response_text,
            confidence=confidence,
            action=action,
            suggested_followups=followups,
            raw_response=raw,
            parse_warnings=self.warnings.copy()
        )
    
    def _create_fallback_response(self, raw: str, error: str) -> NormalizedResponse:
        """Create fallback response when parsing completely fails"""
        return NormalizedResponse(
            intent="escalation",
            response="I apologize, but I'm having trouble processing your request. Let me connect you with a human agent.",
            confidence=0.0,
            action=Action(type="escalate", priority="high"),
            suggested_followups=[],
            raw_response=raw,
            parse_warnings=[f"Complete parse failure: {error}"]
        )


# Usage Example
if __name__ == "__main__":
    normalizer = ResponseNormalizer()
    
    # Example 1: Clean response
    clean_response = '{"intent": "inquiry", "response": "Your order is on the way!", "confidence": 0.95, "action": {"type": "none"}, "suggested_followups": ["Track your order"]}'
    result = normalizer.normalize(clean_response, "claude")
    print(f"Clean: {result.intent}, warnings: {result.parse_warnings}")
    
    # Example 2: GPT-4 with markdown wrapper
    gpt4_response = '''```json
    {"intent": "complaint", "response": "I'm sorry to hear that.", "confidence": 0.88, "action": {"type": "create_ticket", "priority": "high"}}
    ```'''
    result = normalizer.normalize(gpt4_response, "gpt4")
    print(f"GPT-4: {result.intent}, warnings: {result.parse_warnings}")
    
    # Example 3: Gemini with issues
    gemini_response = "Here's the response: {'intent': 'request', 'response': 'Done!', 'confidence': 92, 'action': {'type': 'none',}}"
    result = normalizer.normalize(gemini_response, "gemini")
    print(f"Gemini: {result.intent}, confidence: {result.confidence}, warnings: {result.parse_warnings}")
