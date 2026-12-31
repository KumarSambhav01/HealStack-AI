from dataclasses import dataclass
from typing import Dict, List, Optional

METRICS = ["cpu_usage", "memory_usage", "disk_usage"]

# With fewer past readings it is impossible to say what is normal.
MIN_HISTORY = 30

# Isolation Forest scores run from 0 to 1. About 0.5 or less is ordinary.
# On simulated laptop data, this flags under 1 reading in 100.
SCORE_THRESHOLD = 0.65

# The forest only knows "different", not "different enough to matter": on a
# quiet computer it would report 6% CPU after hours of 2%. So a metric also
# has to be this many percentage points above its usual value. Unusually low
# usage is never a problem, so it does not count.
MIN_DIFFERENCE = 10


@dataclass(frozen=True)
class DetectedAnomaly:
    metric_type: str
    metric_value: float
    typical_value: float
    score: float


class AnomalyDetector:
    """
    Learns what is normal from past readings and judges new ones against it.
    """

    @staticmethod
    def detect(
        history: List[Dict[str, float]],
        new: List[Dict[str, float]]
    ) -> List[Optional[DetectedAnomaly]]:
        """Returns one entry per new reading: the anomaly, or None."""
        if len(history) < MIN_HISTORY or not new:
            return [None] * len(new)

        # Loaded only when needed: together they take 100 MB of memory, which
        # a site without its own server to watch can save.
        import pandas as pd
        from sklearn.ensemble import IsolationForest

        past = pd.DataFrame(history, columns=METRICS)
        current = pd.DataFrame(new, columns=METRICS)

        model = IsolationForest(random_state=42).fit(past)
        scores = -model.score_samples(current)

        typical = past.median()
        differences = current - typical

        # A forest can't look beyond what it has seen: to it, 97% memory is
        # the same as the highest value so far, even if that was 82%. So a
        # value far above everything in the past always counts.
        beyond = current - past.max()

        results = []

        for position, score in enumerate(scores):
            # The metric that is furthest above normal explains the anomaly.
            metric = differences.iloc[position].idxmax()
            is_unusual = score >= SCORE_THRESHOLD

            if beyond.iloc[position].max() >= MIN_DIFFERENCE:
                metric = beyond.iloc[position].idxmax()
                is_unusual = True

            if (
                not is_unusual
                or differences.iloc[position][metric] < MIN_DIFFERENCE
            ):
                results.append(None)
                continue

            results.append(DetectedAnomaly(
                metric_type=metric,
                metric_value=float(current.iloc[position][metric]),
                typical_value=float(typical[metric]),
                score=round(float(score), 3)
            ))

        return results
