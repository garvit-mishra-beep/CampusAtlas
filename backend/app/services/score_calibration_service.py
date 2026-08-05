"""ScoreCalibrationService — raw logits → calibrated scores + confidence (brief §5).

The one consumer of raw model scores. It applies the pure calibration functions
(`app.reranking.calibration`) so the rest of the system only ever sees bounded,
comparable [0, 1] scores and a confidence — never the raw logit. Keeping this in
a service (not baked into the provider) is what makes calibration testable and
model-independent.
"""

from __future__ import annotations

from app.reranking import calibration


class ScoreCalibrationService:
    def calibrate(self, raw_scores: list[float]) -> list[tuple[float, float]]:
        """Return one (calibrated_score, confidence) pair per raw score, in order."""
        calibrated = calibration.calibrate(raw_scores)
        return [(score, calibration.confidence(score)) for score in calibrated]
