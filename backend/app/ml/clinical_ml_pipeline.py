"""Modular Machine Learning pipeline for patient risk stratification, clustering, and evaluation.

Implements supervised learning (Logistic Regression, Random Forest, Gradient Boosting, SVM),
unsupervised learning (K-Means, DBSCAN, PCA), and comprehensive model evaluation.
Clinically assisted: All outputs are decision-support indicators, never autonomous diagnoses.
"""

from __future__ import annotations

import logging
from typing import Any
import numpy as np

from sklearn.cluster import DBSCAN, KMeans
from sklearn.decomposition import PCA
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

logger = logging.getLogger(__name__)


class ClinicalMLPipeline:
    """Supervised risk stratification, unsupervised phenotyping, and model evaluation."""

    FEATURE_NAMES = [
        "age",
        "systolic_bp",
        "diastolic_bp",
        "heart_rate",
        "blood_glucose",
        "bmi",
        "sp_o2",
    ]

    @classmethod
    def get_supported_supervised_algorithms(cls) -> list[str]:
        return [
            "random_forest",
            "gradient_boosting",
            "logistic_regression",
            "decision_tree",
            "svm",
        ]

    @classmethod
    def train_and_evaluate_risk_model(
        cls,
        features: list[list[float]],
        labels: list[int],
        algorithm: str = "random_forest",
        test_size: float = 0.25,
        random_state: int = 42,
    ) -> dict[str, Any]:
        """Train a supervised classification model on clinical feature vectors and evaluate performance.

        Labels: 0 = Low/Normal Risk, 1 = Elevated/High Risk
        """
        x_data = np.array(features, dtype=float)
        y_data = np.array(labels, dtype=int)

        if len(x_data) < 10:
            return {
                "success": False,
                "error": "Insufficient dataset size: minimum 10 samples required for validation split.",
            }

        # Train / Test split
        x_train, x_test, y_train, y_test = train_test_split(
            x_data, y_data, test_size=test_size, random_state=random_state, stratify=y_data if len(set(y_data)) > 1 else None
        )

        scaler = StandardScaler()
        x_train_scaled = scaler.fit_transform(x_train)
        x_test_scaled = scaler.transform(x_test)

        # Select model
        if algorithm == "logistic_regression":
            model = LogisticRegression(random_state=random_state, max_iter=500)
        elif algorithm == "gradient_boosting":
            model = GradientBoostingClassifier(random_state=random_state, n_estimators=50)
        elif algorithm == "decision_tree":
            model = DecisionTreeClassifier(random_state=random_state, max_depth=5)
        elif algorithm == "svm":
            model = SVC(probability=True, random_state=random_state)
        else:  # Default: random_forest
            model = RandomForestClassifier(random_state=random_state, n_estimators=100, max_depth=6)

        model.fit(x_train_scaled, y_train)

        # Predictions
        y_pred = model.predict(x_test_scaled)
        has_proba = hasattr(model, "predict_proba")
        y_proba = model.predict_proba(x_test_scaled)[:, 1] if has_proba else None

        # Metrics
        acc = float(accuracy_score(y_test, y_pred))
        prec = float(precision_score(y_test, y_pred, zero_division=0))
        rec = float(recall_score(y_test, y_pred, zero_division=0))
        f1 = float(f1_score(y_test, y_pred, zero_division=0))
        cm = confusion_matrix(y_test, y_pred).tolist()

        roc_auc = None
        if y_proba is not None and len(np.unique(y_test)) > 1:
            try:
                roc_auc = float(roc_auc_score(y_test, y_proba))
            except Exception:
                roc_auc = None

        # Cross Validation (k=3 or 5 depending on sample size)
        cv_folds = min(5, len(x_data) // 4)
        cv_scores = []
        if cv_folds >= 2:
            try:
                scores = cross_val_score(model, scaler.transform(x_data), y_data, cv=cv_folds, scoring="accuracy")
                cv_scores = [float(s) for s in scores]
            except Exception:
                cv_scores = []

        # Feature Importance
        feature_importances: dict[str, float] = {}
        if hasattr(model, "feature_importances_"):
            for i, feat in enumerate(cls.FEATURE_NAMES[: x_data.shape[1]]):
                feature_importances[feat] = round(float(model.feature_importances_[i]), 4)
        elif hasattr(model, "coef_"):
            for i, feat in enumerate(cls.FEATURE_NAMES[: x_data.shape[1]]):
                feature_importances[feat] = round(float(abs(model.coef_[0][i])), 4)

        return {
            "success": True,
            "algorithm": algorithm,
            "training_samples": len(x_train),
            "testing_samples": len(x_test),
            "metrics": {
                "accuracy": round(acc, 4),
                "precision": round(prec, 4),
                "recall": round(rec, 4),
                "f1_score": round(f1, 4),
                "roc_auc": round(roc_auc, 4) if roc_auc is not None else None,
                "confusion_matrix": cm,
                "cross_validation_mean": round(float(np.mean(cv_scores)), 4) if cv_scores else None,
                "cross_validation_scores": [round(s, 4) for s in cv_scores],
            },
            "feature_importance": feature_importances,
            "clinical_guidance": "Model output serves for clinical decision-support and workflow triage only.",
        }

    @classmethod
    def cluster_patient_cohort(
        cls,
        features: list[list[float]],
        n_clusters: int = 3,
        algorithm: str = "kmeans",
    ) -> dict[str, Any]:
        """Unsupervised clustering (K-Means / DBSCAN) and PCA 2D projection for cohort visualization."""
        x_data = np.array(features, dtype=float)
        if len(x_data) < 3:
            return {
                "success": False,
                "error": "Minimum 3 patient records required for cohort clustering.",
            }

        scaler = StandardScaler()
        x_scaled = scaler.fit_transform(x_data)

        # PCA Projection to 2D
        pca = PCA(n_components=min(2, x_data.shape[1]))
        x_pca = pca.fit_transform(x_scaled)
        explained_variance = [round(float(v), 4) for v in pca.explained_variance_ratio_]

        if algorithm == "dbscan":
            clustering = DBSCAN(eps=1.5, min_samples=2)
            cluster_labels = clustering.fit_predict(x_scaled).tolist()
            actual_clusters = len(set(cluster_labels)) - (1 if -1 in cluster_labels else 0)
        else:
            k = min(n_clusters, len(x_data))
            clustering = KMeans(n_clusters=k, random_state=42, n_init=10)
            cluster_labels = clustering.fit_predict(x_scaled).tolist()
            actual_clusters = k

        # Coordinates for plotting in dashboard
        points = []
        for i in range(len(x_data)):
            points.append({
                "patient_index": i,
                "x": round(float(x_pca[i][0]), 4),
                "y": round(float(x_pca[i][1]), 4) if x_pca.shape[1] > 1 else 0.0,
                "cluster": int(cluster_labels[i]),
            })

        return {
            "success": True,
            "algorithm": algorithm,
            "total_patients": len(x_data),
            "clusters_identified": actual_clusters,
            "pca_explained_variance_ratio": explained_variance,
            "patient_points": points,
            "interpretation": f"Cohort categorized into {actual_clusters} physiological clusters via {algorithm.upper()}.",
        }
