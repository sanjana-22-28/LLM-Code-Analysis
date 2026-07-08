"""
Defect Prediction Model
Random Forest + Gradient Boosting ensemble trained on synthetic metrics.
"""
import os
import sys
import json
import numpy as np
import joblib
from typing import Dict, List, Tuple

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from config import MODEL_PATH, SCALER_PATH, RISK_THRESHOLDS
from src.defect_predictor.feature_extractor import FeatureExtractor

try:
    from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier, VotingClassifier
    from sklearn.preprocessing import StandardScaler
    from sklearn.calibration import CalibratedClassifierCV
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False


def get_risk_level(probability: float) -> str:
    if probability >= RISK_THRESHOLDS["HIGH"]:
        return "CRITICAL"
    elif probability >= RISK_THRESHOLDS["MEDIUM"]:
        return "HIGH"
    elif probability >= RISK_THRESHOLDS["LOW"]:
        return "MEDIUM"
    return "LOW"


RISK_COLORS = {
    "LOW"     : "#22c55e",
    "MEDIUM"  : "#f59e0b",
    "HIGH"    : "#ef4444",
    "CRITICAL": "#7c3aed",
}


class DefectPredictor:
    """Predicts defect probability for a Python source file."""

    def __init__(self):
        self.extractor = FeatureExtractor()
        self.model     = None
        self.scaler    = None
        self._load_or_train()

    # ── Model lifecycle ───────────────────────────────────────────────────

    def _load_or_train(self):
        """Load pre-trained model or train a new one on synthetic data."""
        if os.path.exists(MODEL_PATH) and os.path.exists(SCALER_PATH):
            try:
                self.model  = joblib.load(MODEL_PATH)
                self.scaler = joblib.load(SCALER_PATH)
                return
            except Exception:
                pass
        # Fall back to training on synthetic data
        self._train_on_synthetic()

    def _train_on_synthetic(self):
        """Generate synthetic training data based on domain knowledge and train."""
        if not SKLEARN_AVAILABLE:
            return

        rng = np.random.RandomState(42)
        n = 2000

        # Generate realistic feature vectors
        # Features order matches FeatureExtractor.FEATURE_NAMES
        locs         = rng.randint(10, 500, n).astype(float)
        slocs        = (locs * rng.uniform(0.6, 0.9, n)).astype(float)
        comments     = (locs * rng.uniform(0, 0.3, n)).astype(float)
        blank        = (locs * rng.uniform(0.1, 0.3, n)).astype(float)
        comment_ratio = comments / np.maximum(locs, 1)
        avg_cc        = rng.uniform(1, 15, n)
        max_cc        = avg_cc + rng.uniform(0, 10, n)
        num_fns       = rng.randint(1, 20, n).astype(float)
        num_cls       = rng.randint(0, 5, n).astype(float)
        avg_fn_len    = rng.uniform(5, 80, n)
        max_fn_len    = avg_fn_len + rng.uniform(0, 50, n)
        num_imports   = rng.randint(0, 20, n).astype(float)
        num_globals   = rng.randint(0, 10, n).astype(float)
        avg_params    = rng.uniform(0, 8, n)
        max_params    = avg_params + rng.uniform(0, 5, n)
        avg_nest      = rng.uniform(0, 5, n)
        max_nest      = avg_nest + rng.uniform(0, 3, n)
        h_volume      = rng.uniform(100, 5000, n)
        h_diff        = rng.uniform(1, 30, n)
        h_effort      = h_volume * h_diff
        mi            = rng.uniform(20, 100, n)
        num_try       = rng.randint(0, 10, n).astype(float)
        num_assert    = rng.randint(0, 15, n).astype(float)
        has_hints     = rng.randint(0, 2, n).astype(float)
        coupling      = rng.randint(0, 15, n).astype(float)

        X = np.column_stack([
            locs, slocs, comments, blank, comment_ratio,
            avg_cc, max_cc, num_fns, num_cls,
            avg_fn_len, max_fn_len, num_imports, num_globals,
            avg_params, max_params, avg_nest, max_nest,
            h_volume, h_diff, h_effort, mi,
            num_try, num_assert, has_hints, coupling,
        ])

        # Label: defect-prone if multiple risk factors coincide
        risk_score = (
            (avg_cc > 8).astype(float) * 2 +
            (max_cc > 15).astype(float) * 2 +
            (avg_fn_len > 50).astype(float) * 1.5 +
            (max_nest > 4).astype(float) * 1.5 +
            (comment_ratio < 0.05).astype(float) +
            (avg_params > 5).astype(float) +
            (num_globals > 3).astype(float) +
            rng.uniform(0, 1, n)  # noise
        )
        y = (risk_score > 4).astype(int)

        # Train ensemble
        self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X)

        rf = RandomForestClassifier(n_estimators=200, max_depth=10,
                                    min_samples_leaf=5, random_state=42)
        gb = GradientBoostingClassifier(n_estimators=100, max_depth=4,
                                        learning_rate=0.1, random_state=42)
        self.model = VotingClassifier(
            estimators=[("rf", rf), ("gb", gb)],
            voting="soft"
        )
        self.model.fit(X_scaled, y)

        # Save
        os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
        joblib.dump(self.model,  MODEL_PATH)
        joblib.dump(self.scaler, SCALER_PATH)

    # ── Prediction ────────────────────────────────────────────────────────

    def predict(self, source: str) -> Dict:
        """Return defect prediction for the given source code."""
        features = self.extractor.extract(source)
        feature_vector = self.extractor.get_feature_vector(source)

        if self.model is None or not SKLEARN_AVAILABLE:
            # Heuristic fallback
            cc  = features.get("avg_complexity", 1)
            nest = features.get("max_nesting", 0)
            prob = min(1.0, (cc / 15) * 0.6 + (nest / 8) * 0.4)
            risk = get_risk_level(prob)
            return self._build_result(prob, risk, features, feature_vector)

        try:
            X = np.array(feature_vector).reshape(1, -1)
            X_scaled = self.scaler.transform(X)
            prob = float(self.model.predict_proba(X_scaled)[0][1])
            risk = get_risk_level(prob)
            return self._build_result(prob, risk, features, feature_vector)
        except Exception as e:
            return {"error": str(e), "probability": 0.5, "risk_level": "MEDIUM"}

    def predict_per_function(self, source: str, ast_data: Dict) -> List[Dict]:
        """Predict defect probability for each function individually."""
        import ast as ast_module
        results = []
        try:
            tree = ast_module.parse(source)
        except SyntaxError:
            return []

        lines = source.splitlines()
        for node in ast_module.walk(tree):
            if isinstance(node, (ast_module.FunctionDef, ast_module.AsyncFunctionDef)):
                fn_lines = lines[node.lineno - 1: (node.end_lineno or node.lineno)]
                fn_source = "\n".join(fn_lines)
                p = self.predict(fn_source)
                p["function_name"] = node.name
                p["line_start"]    = node.lineno
                p["line_end"]      = node.end_lineno
                results.append(p)
        return results

    def _build_result(self, prob: float, risk: str,
                       features: Dict, feature_vector: List[float]) -> Dict:
        top_contributors = self._top_risk_factors(features)
        return {
            "probability"       : round(prob, 4),
            "risk_level"        : risk,
            "risk_color"        : RISK_COLORS[risk],
            "top_risk_factors"  : top_contributors,
            "features"          : features,
            "feature_names"     : FeatureExtractor.FEATURE_NAMES,
        }

    def _top_risk_factors(self, features: Dict) -> List[Dict]:
        """Identify up to 5 most concerning features."""
        factors = []
        checks = [
            ("avg_complexity",      10, "High average cyclomatic complexity"),
            ("max_complexity",      15, "Extremely high max complexity"),
            ("max_nesting",          4, "Deep code nesting"),
            ("avg_function_length", 50, "Long functions on average"),
            ("max_params",           6, "Too many function parameters"),
            ("num_globals",          3, "Excessive global variables"),
            ("comment_ratio",      0.05, "Very low comment density"),   # inverted
            ("coupling",            10, "High module coupling"),
        ]
        for key, threshold, label in checks:
            val = features.get(key, 0)
            if key == "comment_ratio":
                if val < threshold:
                    factors.append({"factor": label, "value": round(val, 3),
                                    "threshold": threshold, "exceeded": True})
            else:
                if val > threshold:
                    factors.append({"factor": label, "value": round(val, 2),
                                    "threshold": threshold, "exceeded": True})
        return factors[:5]
