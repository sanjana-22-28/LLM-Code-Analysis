"""
Refactoring Suggester
Combines smell detector results with LLM-powered actionable suggestions.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from typing import List, Dict, Any
from src.refactoring.smell_detector import SmellDetector
from src.analyzer.llm_analyzer import LLMAnalyzer


# Rule-based suggestions (when LLM is unavailable)
RULE_SUGGESTIONS: Dict[str, Dict] = {
    "CS001": {
        "name"       : "Extract Method",
        "explanation": "Break the long method into smaller, single-purpose helper functions. "
                       "Each function should ideally do one thing and fit on one screen.",
        "risk_level" : "LOW",
    },
    "CS002": {
        "name"       : "Extract Class / Single Responsibility",
        "explanation": "Split the large class into multiple cohesive classes, each with a single responsibility.",
        "risk_level" : "MEDIUM",
    },
    "CS003": {
        "name"       : "Introduce Parameter Object",
        "explanation": "Group related parameters into a dataclass or named tuple to reduce the parameter count.",
        "risk_level" : "LOW",
    },
    "CS004": {
        "name"       : "Remove Dead Code",
        "explanation": "Delete unreachable statements after return/raise/break/continue.",
        "risk_level" : "LOW",
    },
    "CS005": {
        "name"       : "Replace Magic Literals with Named Constants",
        "explanation": "Extract repeated literals into module-level constants with descriptive names.",
        "risk_level" : "LOW",
    },
    "CS006": {
        "name"       : "Move Method",
        "explanation": "Move the method to the class it's most interested in, or pass the dependency in.",
        "risk_level" : "MEDIUM",
    },
    "CS007": {
        "name"       : "Decompose God Class",
        "explanation": "Identify clusters of related methods and split them into separate, focused classes.",
        "risk_level" : "HIGH",
    },
    "CS008": {
        "name"       : "Consolidate Duplicated Code",
        "explanation": "Extract repeated logic into a shared helper to reduce shotgun surgery risk.",
        "risk_level" : "MEDIUM",
    },
}


class RefactoringSuggester:
    def __init__(self):
        self.detector = SmellDetector()
        self.llm      = LLMAnalyzer()

    def suggest(self, source: str) -> List[Dict[str, Any]]:
        """Return targeted refactoring suggestions for all detected smells."""
        smells = self.detector.detect(source)
        suggestions = []

        for smell in smells:
            sid = smell["smell_id"]
            rule = RULE_SUGGESTIONS.get(sid, {
                "name": "Refactor", "explanation": "Improve this code area.",
                "risk_level": "MEDIUM"
            })

            # Get the code snippet around the smell location
            lines = source.splitlines()
            start = max(0, smell["line"] - 1)
            end   = min(len(lines), smell["line"] + 20)
            snippet = "\n".join(lines[start:end]) if smell["line"] > 0 else source[:500]

            # Try LLM suggestion; fall back to rule-based
            if self.llm.is_available() and snippet.strip():
                llm_result = self.llm.suggest_refactoring(snippet, smell["name"])
                if llm_result.get("available"):
                    suggestions.append({
                        "smell"           : smell,
                        "refactoring_name": rule["name"],
                        "explanation"     : llm_result.get("explanation", rule["explanation"]),
                        "refactored_code" : llm_result.get("refactored_code", ""),
                        "risk_level"      : llm_result.get("risk_level", rule["risk_level"]),
                        "source"          : "llm",
                    })
                    continue

            suggestions.append({
                "smell"           : smell,
                "refactoring_name": rule["name"],
                "explanation"     : rule["explanation"],
                "refactored_code" : "",
                "risk_level"      : rule["risk_level"],
                "source"          : "rule",
            })

        return suggestions
