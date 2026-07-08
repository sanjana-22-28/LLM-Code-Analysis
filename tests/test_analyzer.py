"""Tests for static analyzer and LLM analyzer."""
import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.analyzer.static_analyzer import StaticAnalyzer
from src.analyzer.llm_analyzer import LLMAnalyzer

CLEAN_CODE = '''
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b
'''

BUGGY_CODE = '''
def process(data=[]):
    try:
        for item in data:
            if item > 0:
                if item > 5:
                    if item > 10:
                        if item > 20:
                            pass
    except:
        pass
    x = "unused"
    total = 0
    for line in data:
        total += str(line)

def long_fn(a,b,c,d,e,f,g):
    pass
'''


class TestStaticAnalyzer:
    def setup_method(self):
        self.analyzer = StaticAnalyzer()

    def test_returns_list(self):
        findings = self.analyzer.analyze(CLEAN_CODE)
        assert isinstance(findings, list)

    def test_no_findings_on_clean_code(self):
        findings = self.analyzer.analyze(CLEAN_CODE)
        errors = [f for f in findings if f["severity"] == "ERROR"]
        assert len(errors) == 0

    def test_detects_mutable_default(self):
        findings = self.analyzer.analyze(BUGGY_CODE)
        ids = [f["rule_id"] for f in findings]
        assert "SA003" in ids  # mutable default

    def test_detects_bare_except(self):
        findings = self.analyzer.analyze(BUGGY_CODE)
        ids = [f["rule_id"] for f in findings]
        assert "SA001" in ids  # bare except

    def test_detects_deep_nesting(self):
        findings = self.analyzer.analyze(BUGGY_CODE)
        ids = [f["rule_id"] for f in findings]
        assert "SA005" in ids  # deep nesting

    def test_detects_too_many_params(self):
        findings = self.analyzer.analyze(BUGGY_CODE)
        ids = [f["rule_id"] for f in findings]
        assert "SA007" in ids  # too many params

    def test_findings_have_required_fields(self):
        findings = self.analyzer.analyze(BUGGY_CODE)
        for f in findings:
            assert "rule_id" in f
            assert "severity" in f
            assert "line" in f
            assert "message" in f

    def test_summary_counts(self):
        findings = self.analyzer.analyze(BUGGY_CODE)
        summary = self.analyzer.summary(findings)
        assert summary["total"] == len(findings)
        assert summary["errors"] + summary["warnings"] + summary["info"] == summary["total"]

    def test_syntax_error_returns_finding(self):
        findings = self.analyzer.analyze("def broken(:\n    pass")
        assert len(findings) == 1
        assert findings[0]["severity"] == "ERROR"


class TestLLMAnalyzer:
    def setup_method(self):
        self.analyzer = LLMAnalyzer()

    def test_is_available_returns_bool(self):
        assert isinstance(self.analyzer.is_available(), bool)

    def test_analyze_when_unavailable_returns_info(self):
        """When LLM is not configured, should return a graceful fallback."""
        findings = self.analyzer.analyze(CLEAN_CODE, {})
        assert isinstance(findings, list)
        assert len(findings) >= 1
        # All findings should have required fields
        for f in findings:
            assert "severity" in f
            assert "message" in f
