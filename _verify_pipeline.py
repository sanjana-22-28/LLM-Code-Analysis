"""Quick end-to-end pipeline verification."""
import sys
sys.path.insert(0, '.')

from src.parser.ast_extractor import ASTExtractor
from src.analyzer.static_analyzer import StaticAnalyzer
from src.defect_predictor.model import DefectPredictor
from src.refactoring.smell_detector import SmellDetector
from src.refactoring.refactor_suggester import RefactoringSuggester
from src.report.report_generator import ReportGenerator

source = open('data/sample_code/buggy_examples.py').read()

ast_data = ASTExtractor(source).extract()
print(f"[OK] AST  — {ast_data['summary']['total_lines']} lines, "
      f"{ast_data['summary']['num_functions']} functions, "
      f"{ast_data['summary']['num_classes']} classes")

static = StaticAnalyzer().analyze(source)
print(f"[OK] Static — {len(static)} findings")

defect = DefectPredictor().predict(source)
print(f"[OK] Defect — risk={defect['risk_level']}  prob={round(defect['probability']*100)}%")

smells = SmellDetector().detect(source)
print(f"[OK] Smells — {len(smells)} detected")

refactor = RefactoringSuggester().suggest(source)
print(f"[OK] Refactor — {len(refactor)} suggestions")

result = {
    'filename': 'buggy.py',
    'static_findings': static,
    'defect_prediction': defect,
    'smells': smells,
    'refactoring': refactor,
    'ast_data': ast_data,
    'llm_findings': [],
    'fn_predictions': [],
}
rep = ReportGenerator().generate(result, 'buggy.py')
print(f"[OK] Report — id={rep['id']}, html={rep['html']}")
print("=== ALL PIPELINE STEPS PASSED ===")
