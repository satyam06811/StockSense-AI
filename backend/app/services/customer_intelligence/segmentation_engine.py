"""K-Means customer segmentation with Silhouette evaluation and centroid interpretation."""

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import (
    calinski_harabasz_score,
    davies_bouldin_score,
    silhouette_score,
)
from sklearn.preprocessing import StandardScaler

SEGMENT_DESCRIPTIONS: Dict[str, str] = {
    "Champions": "Most recent, frequent, and highest-spending customers driving core revenue.",
    "Loyal Customers": "Consistent repeat buyers with strong order frequency and dependable spend.",
    "Potential Loyalists": "Recent shoppers with moderate frequency or spend ready for retention offers.",
    "New Customers": "Recently acquired buyers with low order frequency so far.",
    "At Risk": "Previously active or high-spend customers who have not purchased recently.",
    "Lost Customers": "Least recent buyers with lowest purchase frequency and lowest spend.",
}


def _evaluate_k_candidates(
    X_scaled: np.ndarray, k_values: List[int]
) -> List[Dict[str, Any]]:
    """Run KMeans across candidate k values and compute clustering quality metrics."""
    n_samples = len(X_scaled)
    candidates: List[Dict[str, Any]] = []

    for k in k_values:
        model = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = model.fit_predict(X_scaled)
        n_unique_labels = len(set(labels))

        sil: Optional[float] = None
        ch: Optional[float] = None
        db: Optional[float] = None
        if 2 <= n_unique_labels <= n_samples - 1:
            sil = round(float(silhouette_score(X_scaled, labels)), 4)
            ch = round(float(calinski_harabasz_score(X_scaled, labels)), 2)
            db = round(float(davies_bouldin_score(X_scaled, labels)), 4)

        candidates.append(
            {
                "k": int(k),
                "labels": labels,
                "silhouette_score": sil,
                "calinski_harabasz_score": ch,
                "davies_bouldin_score": db,
                "inertia": round(float(model.inertia_), 2),
            }
        )
    return candidates


def _assign_business_labels_from_centroids(
    df: pd.DataFrame,
) -> Tuple[Dict[int, Dict[str, Any]], List[Dict[str, Any]]]:
    """Interpret each cluster's actual RFM centroids before assigning business labels."""
    pop_r_med = float(df["recency_days"].median())
    pop_f_med = float(df["frequency"].median())
    pop_m_med = float(df["monetary"].median())

    cluster_stats: List[Dict[str, Any]] = []
    for cid, grp in df.groupby("cluster_id"):
        avg_r = float(grp["recency_days"].mean())
        avg_f = float(grp["frequency"].mean())
        avg_m = float(grp["monetary"].mean())
        avg_r_sc = float(grp["r_score"].mean())
        avg_f_sc = float(grp["f_score"].mean())
        avg_m_sc = float(grp["m_score"].mean())
        composite = avg_r_sc + avg_f_sc + avg_m_sc

        cluster_stats.append(
            {
                "cluster_id": int(cid),
                "customer_count": int(len(grp)),
                "total_revenue": round(float(grp["monetary"].sum()), 2),
                "avg_recency_days": round(avg_r, 1),
                "avg_frequency": round(avg_f, 2),
                "avg_monetary": round(avg_m, 2),
                "avg_r_score": round(avg_r_sc, 2),
                "avg_f_score": round(avg_f_sc, 2),
                "avg_m_score": round(avg_m_sc, 2),
                "composite_score": composite,
            }
        )

    # Sort best -> worst by composite RFM score (ties broken by monetary then -recency)
    cluster_stats.sort(
        key=lambda c: (c["composite_score"], c["avg_monetary"], -c["avg_recency_days"]),
        reverse=True,
    )

    used_labels = set()
    total_customers = max(1, int(len(df)))
    total_revenue = max(0.01, float(df["monetary"].sum()))

    for idx, stat in enumerate(cluster_stats):
        avg_r = stat["avg_recency_days"]
        avg_f = stat["avg_frequency"]
        avg_m = stat["avg_monetary"]
        is_recent = avg_r <= pop_r_med or stat["avg_r_score"] >= 3.2
        is_repeat = avg_f > 1.25 and (avg_f >= pop_f_med or stat["avg_f_score"] >= 3.0)
        is_high_spend = avg_m >= pop_m_med or stat["avg_m_score"] >= 3.2

        # Determine ordered preference list strictly from interpreted centroid profile
        if idx == 0 and is_recent and (is_repeat or is_high_spend):
            preferences = ["Champions", "Loyal Customers", "Potential Loyalists"]
        elif is_recent and is_repeat and is_high_spend:
            preferences = ["Loyal Customers", "Champions", "Potential Loyalists"]
        elif not is_recent and (is_repeat or is_high_spend):
            preferences = ["At Risk", "Lost Customers", "Potential Loyalists"]
        elif is_recent and avg_f <= 1.35:
            preferences = ["New Customers", "Potential Loyalists", "Loyal Customers"]
        elif is_recent:
            preferences = ["Potential Loyalists", "Loyal Customers", "New Customers"]
        elif idx == len(cluster_stats) - 1:
            preferences = ["Lost Customers", "At Risk", "Potential Loyalists"]
        else:
            preferences = ["At Risk", "Lost Customers", "Potential Loyalists"]

        chosen_label = next(
            (lbl for lbl in preferences if lbl not in used_labels),
            preferences[0],
        )
        used_labels.add(chosen_label)

        rationale = (
            f"Interpreted cluster {stat['cluster_id']} centroid: "
            f"avg Recency {avg_r:.1f}d (vs median {pop_r_med:.1f}d), "
            f"avg Frequency {avg_f:.2f} orders (vs median {pop_f_med:.2f}), "
            f"avg Monetary ${avg_m:,.2f} (vs median ${pop_m_med:,.2f})."
        )

        stat["segment_name"] = chosen_label
        stat["description"] = SEGMENT_DESCRIPTIONS[chosen_label]
        stat["interpretation_rationale"] = rationale
        stat["customer_share_pct"] = round(
            (stat["customer_count"] / total_customers) * 100.0, 2
        )
        stat["revenue_share_pct"] = round(
            (stat["total_revenue"] / total_revenue) * 100.0, 2
        )

    label_map = {stat["cluster_id"]: stat for stat in cluster_stats}
    return label_map, cluster_stats


def segment_customers_kmeans(
    rfm_df: pd.DataFrame, requested_k: Optional[int] = None
) -> Tuple[pd.DataFrame, Dict[str, Any], List[Dict[str, Any]]]:
    """Run K-Means on scaled log-RFM features, evaluate, and interpret segments."""
    if rfm_df.empty:
        return (
            rfm_df,
            {
                "method": "K-Means (log1p + StandardScaler)",
                "selected_k": 0,
                "silhouette_score": None,
                "calinski_harabasz_score": None,
                "davies_bouldin_score": None,
                "inertia": None,
                "evaluation_note": "No identified customers available for clustering.",
                "candidates": [],
            },
            [],
        )

    df = rfm_df.copy()
    X_raw = df[["recency_days", "frequency", "monetary"]].to_numpy(dtype=float)
    X_log = np.column_stack(
        [
            np.log1p(np.maximum(0.0, X_raw[:, 0])),
            np.log1p(np.maximum(0.0, X_raw[:, 1])),
            np.log1p(np.maximum(0.0, X_raw[:, 2])),
        ]
    )
    X_scaled = StandardScaler().fit_transform(X_log)
    n_samples = len(df)
    n_distinct = len(np.unique(np.round(X_scaled, decimals=6), axis=0))

    # Handle ultra-small datasets safely without crashing scikit-learn
    if n_samples < 3 or n_distinct < 2:
        df["cluster_id"] = 0
        label_map, segment_summaries = _assign_business_labels_from_centroids(df)
        df["segment_name"] = df["cluster_id"].map(
            lambda cid: label_map[cid]["segment_name"]
        )
        evaluation = {
            "method": "K-Means (log1p + StandardScaler)",
            "selected_k": 1,
            "silhouette_score": None,
            "calinski_harabasz_score": None,
            "davies_bouldin_score": None,
            "inertia": 0.0,
            "evaluation_note": (
                "Fewer than 3 distinct customer RFM profiles; grouped into 1 baseline segment. "
                "Silhouette score requires >= 3 samples and 2 <= k < n_samples."
            ),
            "candidates": [],
        }
        return df, evaluation, segment_summaries

    max_valid_k = min(6, n_distinct, n_samples - 1)

    if requested_k is not None:
        chosen_k = max(2, min(requested_k, max_valid_k))
        candidates = _evaluate_k_candidates(X_scaled, [chosen_k])
        best_candidate = candidates[0]
        note = (
            f"Evaluated requested k={chosen_k} via Silhouette Score."
            if chosen_k == requested_k
            else f"Requested k={requested_k} clamped to max valid k={chosen_k} for {n_distinct} distinct profiles."
        )
    else:
        min_k = 3 if max_valid_k >= 3 else 2
        k_range = list(range(min_k, max_valid_k + 1))
        candidates = _evaluate_k_candidates(X_scaled, k_range)
        best_candidate = max(
            candidates,
            key=lambda c: (
                c["silhouette_score"] if c["silhouette_score"] is not None else -1.0,
                -c["k"],
            ),
        )
        note = (
            f"Auto-selected k={best_candidate['k']} maximizing Silhouette Score "
            f"({best_candidate['silhouette_score']}) across k={k_range}."
        )

    df["cluster_id"] = best_candidate["labels"]
    label_map, segment_summaries = _assign_business_labels_from_centroids(df)
    df["segment_name"] = df["cluster_id"].map(
        lambda cid: label_map[cid]["segment_name"]
    )

    clean_candidates = [
        {
            "k": c["k"],
            "silhouette_score": c["silhouette_score"],
            "calinski_harabasz_score": c["calinski_harabasz_score"],
            "davies_bouldin_score": c["davies_bouldin_score"],
            "inertia": c["inertia"],
        }
        for c in candidates
    ]

    evaluation = {
        "method": "K-Means (log1p + StandardScaler)",
        "selected_k": best_candidate["k"],
        "silhouette_score": best_candidate["silhouette_score"],
        "calinski_harabasz_score": best_candidate["calinski_harabasz_score"],
        "davies_bouldin_score": best_candidate["davies_bouldin_score"],
        "inertia": best_candidate["inertia"],
        "evaluation_note": note,
        "candidates": clean_candidates,
    }

    return df, evaluation, segment_summaries
