"""
LLM-Based Code Analyzer using Google Gemini
Sends code + AST metadata to Gemini for deep semantic analysis.
"""
import json
import re
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from typing import List, Dict, Any

try:
    import google.generativeai as genai
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False

from config import GEMINI_API_KEY, GEMINI_MODEL, SEVERITY_ERROR, SEVERITY_WARNING, SEVERITY_INFO


ANALYSIS_PROMPT = """\
You are an expert software engineer and code reviewer specializing in Python.
Analyze the provided code for the following categories:
1. Security vulnerabilities (SQL injection, hardcoded secrets, path traversal, etc.)
2. Logic errors and potential bugs (off-by-one, race conditions, wrong conditionals)
3. Maintainability issues (dead code, over-engineering, poor naming)
4. Performance anti-patterns (O(n²) algorithms, unnecessary re-computation)
5. Code smells (feature envy, god objects, shotgun surgery)

Return ONLY a valid JSON array with this structure (no markdown, no extra text):
[
  {{
    "rule_id": "LLM001",
    "severity": "ERROR|WARNING|INFO",
    "line": <line_number_or_0>,
    "message": "<clear issue description>",
    "suggestion": "<actionable fix>",
    "confidence": <0.0-1.0>
  }}
]

Code to analyze:
```python
{code}
```

AST Summary:
{ast_summary}
"""


class LLMAnalyzer:
    def __init__(self):
        self._available = GENAI_AVAILABLE and bool(GEMINI_API_KEY) and GEMINI_API_KEY != "your_gemini_api_key_here"
        if self._available:
            genai.configure(api_key=GEMINI_API_KEY)
            self._model = genai.GenerativeModel(GEMINI_MODEL)
        else:
            self._model = None

    def is_available(self) -> bool:
        return self._available

    def test_connection(self) -> str:
        if not self._available:
            return "LLM not available: check GOOGLE_GEMINI_API_KEY in .env"
        try:
            resp = self._model.generate_content("Reply with exactly: OK")
            return "LLM connection OK" if "OK" in resp.text else f"Unexpected: {resp.text}"
        except Exception as e:
            return f"Connection error: {e}"

    def analyze(self, source: str, ast_summary: Dict) -> List[Dict[str, Any]]:
        """
        Analyze code with Gemini and return structured findings.
        Falls back to empty list if LLM is unavailable.
        """
        if not self._available:
            return [{
                "rule_id"   : "LLM000",
                "severity"  : SEVERITY_INFO,
                "line"      : 0,
                "message"   : "LLM analysis unavailable. Set GOOGLE_GEMINI_API_KEY in .env to enable.",
                "suggestion": "Get a free API key at https://aistudio.google.com/app/apikey",
                "confidence": 1.0,
                "source"    : "system",
            }]

        summary_str = json.dumps({
            "functions"   : len(ast_summary.get("functions", [])),
            "classes"     : len(ast_summary.get("classes", [])),
            "total_lines" : ast_summary.get("summary", {}).get("total_lines", 0),
            "complexity"  : ast_summary.get("summary", {}),
        }, indent=2)

        prompt = ANALYSIS_PROMPT.format(
            code=source[:8000],  # limit tokens
            ast_summary=summary_str,
        )

        try:
            response = self._model.generate_content(prompt)
            raw = response.text.strip()
            # Strip markdown code fences if present
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)
            findings = json.loads(raw)
            if not isinstance(findings, list):
                findings = []
            for f in findings:
                f["source"] = "llm"
                f.setdefault("confidence", 0.8)
            return findings
        except json.JSONDecodeError as e:
            return [{
                "rule_id"   : "LLM_PARSE_ERR",
                "severity"  : SEVERITY_WARNING,
                "line"      : 0,
                "message"   : f"LLM returned non-JSON response (parse error: {e})",
                "suggestion": "Try re-running the analysis.",
                "confidence": 0.0,
                "source"    : "system",
            }]
        except Exception as e:
            return [{
                "rule_id"   : "LLM_ERROR",
                "severity"  : SEVERITY_WARNING,
                "line"      : 0,
                "message"   : f"LLM analysis failed: {e}",
                "suggestion": "Check API key and network connection.",
                "confidence": 0.0,
                "source"    : "system",
            }]

    def suggest_refactoring(self, code_snippet: str, smell: str) -> Dict:
        """Get a targeted refactoring suggestion for a specific code smell."""
        if not self._available:
            return {"available": False, "message": "LLM unavailable"}

        prompt = f"""\
You are a Python refactoring expert. Given this {smell} code smell, provide:
1. A brief explanation (2 sentences max)
2. The refactored code

Return ONLY valid JSON (no markdown):
{{
  "explanation": "<2-sentence explanation>",
  "refactored_code": "<full refactored python code>",
  "risk_level": "LOW|MEDIUM|HIGH"
}}

Code with {smell}:
```python
{code_snippet[:3000]}
```
"""
        try:
            response = self._model.generate_content(prompt)
            raw = response.text.strip()
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)
            result = json.loads(raw)
            result["available"] = True
            return result
        except Exception as e:
            return {"available": False, "message": str(e)}
