"""
XGBoost Training Pipeline

Trains a binary classifier on the synthetic dataset following
the architecture defined in claude.md:
  - 200 trees, max_depth=6, learning_rate=0.05
  - Temporal split: 70/15/15
  - Evaluation: AUC-ROC, FP reduction rate, recall on true matches
"""

import csv
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from modules.feature_builder import FEATURE_NAMES

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "models")


def load_dataset(filepath: str = ""):
    """Load synthetic dataset and extract features + labels."""
    if not filepath:
        filepath = os.path.join(DATA_DIR, "synthetic_ows_alerts.csv")

    X, y = [], []
    with open(filepath, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            features = [float(row[name]) for name in FEATURE_NAMES]
            X.append(features)
            y.append(int(row["label"]))

    return np.array(X), np.array(y)


def train():
    """Full training pipeline."""
    try:
        from xgboost import XGBClassifier
        from sklearn.metrics import (
            roc_auc_score, classification_report, precision_recall_curve,
        )
        import joblib
    except ImportError as e:
        print(f"Missing dependency: {e}")
        print("Install with: pip install xgboost scikit-learn joblib")
        sys.exit(1)

    print("=" * 60)
    print("  GEO AGENT -- XGBoost Training Pipeline")
    print("=" * 60)

    # Load data
    print("\n[1/6] Loading dataset...")
    X, y = load_dataset()
    print(f"  Samples: {len(X)}  |  Features: {X.shape[1]}")
    print(f"  Class distribution: FP={sum(y == 0)}, TP={sum(y == 1)}")

    # Temporal split: 70/15/15 (simulated by index order)
    print("\n[2/6] Splitting dataset (70/15/15 temporal)...")
    n = len(X)
    train_end = int(n * 0.70)
    val_end = int(n * 0.85)

    X_train, y_train = X[:train_end], y[:train_end]
    X_val, y_val = X[train_end:val_end], y[train_end:val_end]
    X_test, y_test = X[val_end:], y[val_end:]

    print(f"  Train: {len(X_train)}  |  Val: {len(X_val)}  |  Test: {len(X_test)}")

    # Class balance weight
    neg_count = sum(y_train == 0)
    pos_count = sum(y_train == 1)
    scale_pos_weight = neg_count / max(pos_count, 1)
    print(f"  scale_pos_weight: {scale_pos_weight:.2f}")

    # Train XGBoost per claude.md section 4
    print("\n[3/6] Training XGBoost (200 trees, max_depth=6, lr=0.05)...")
    model = XGBClassifier(
        n_estimators=200,
        max_depth=6,
        learning_rate=0.05,
        objective="binary:logistic",
        subsample=0.80,
        colsample_bytree=0.80,
        scale_pos_weight=scale_pos_weight,
        eval_metric="auc",
        use_label_encoder=False,
        random_state=42,
        verbosity=0,
    )

    model.fit(
        X_train, y_train,
        eval_set=[(X_val, y_val)],
        verbose=False,
    )
    print("  Training complete.")

    # Evaluate
    print("\n[4/6] Evaluating model...")

    # Validation metrics
    val_probs = model.predict_proba(X_val)[:, 1]
    val_auc = roc_auc_score(y_val, val_probs)
    print(f"  Validation AUC-ROC: {val_auc:.4f}")

    # Test metrics (out-of-time)
    test_probs = model.predict_proba(X_test)[:, 1]
    test_auc = roc_auc_score(y_test, test_probs)
    print(f"  Test AUC-ROC:       {test_auc:.4f}")

    # Apply decision threshold at 0.30
    test_preds = (test_probs >= 0.30).astype(int)
    print(f"\n  Classification Report (threshold=0.30):")
    print(classification_report(y_test, test_preds, target_names=["FP (0)", "TP (1)"]))

    # FP reduction rate
    fp_mask = y_test == 0
    if fp_mask.sum() > 0:
        fp_suppressed = (test_probs[fp_mask] < 0.30).sum()
        fp_reduction_rate = fp_suppressed / fp_mask.sum()
        print(f"  FP Reduction Rate: {fp_reduction_rate:.1%} ({fp_suppressed}/{fp_mask.sum()} FPs auto-suppressed)")

    # Recall on true matches
    tp_mask = y_test == 1
    if tp_mask.sum() > 0:
        tp_recalled = (test_probs[tp_mask] >= 0.30).sum()
        tp_recall = tp_recalled / tp_mask.sum()
        print(f"  True Match Recall: {tp_recall:.1%} ({tp_recalled}/{tp_mask.sum()} TPs not suppressed)")

    # Feature importance
    print("\n[5/6] Feature importance (gain):")
    importances = model.feature_importances_
    sorted_idx = np.argsort(importances)[::-1]
    for i in sorted_idx:
        bar = "#" * int(importances[i] * 50)
        print(f"    {FEATURE_NAMES[i]:30s} {importances[i]:.4f}  {bar}")

    # Save model
    print("\n[6/6] Saving model...")
    os.makedirs(MODEL_DIR, exist_ok=True)
    model_path = os.path.join(MODEL_DIR, "xgboost_geo_model.pkl")
    joblib.dump(model, model_path)
    print(f"  Model saved: {model_path}")

    # Also save native XGBoost JSON format — avoids null-byte errors when
    # SHAP's TreeExplainer inspects the booster on Windows.
    json_path = os.path.join(MODEL_DIR, "xgboost_geo_model.json")
    model.get_booster().save_model(json_path)
    print(f"  Booster JSON saved: {json_path}")

    print("\n" + "=" * 60)
    print("  Training pipeline complete.")
    print("=" * 60)

    return model


if __name__ == "__main__":
    train()
