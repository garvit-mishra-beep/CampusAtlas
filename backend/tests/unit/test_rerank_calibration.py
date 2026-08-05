"""Calibration is pure, bounded, order-preserving (brief §5)."""

from __future__ import annotations

from app.reranking import calibration


def test_sigmoid_is_bounded_and_centered() -> None:
    assert calibration.sigmoid(0.0) == 0.5
    assert 0.0 < calibration.sigmoid(-10.0) < 0.01
    assert 0.99 < calibration.sigmoid(10.0) < 1.0
    # Saturates to the closed bounds for large magnitudes (float rounding).
    assert 0.0 <= calibration.sigmoid(-50.0) <= 1.0
    assert 0.0 <= calibration.sigmoid(50.0) <= 1.0


def test_sigmoid_is_monotonic() -> None:
    xs = [-5.0, -1.0, 0.0, 1.0, 5.0]
    ys = [calibration.sigmoid(x) for x in xs]
    assert ys == sorted(ys)


def test_calibrate_preserves_order() -> None:
    raw = [-2.0, 3.0, 0.0, 1.5]
    calibrated = calibration.calibrate(raw)
    # ranking by calibrated score matches ranking by raw score
    assert [i for i, _ in sorted(enumerate(calibrated), key=lambda p: -p[1])] == [
        i for i, _ in sorted(enumerate(raw), key=lambda p: -p[1])
    ]
    assert all(0.0 <= c <= 1.0 for c in calibrated)


def test_confidence_is_zero_at_boundary_and_one_at_extremes() -> None:
    assert calibration.confidence(0.5) == 0.0
    assert calibration.confidence(1.0) == 1.0
    assert calibration.confidence(0.0) == 1.0
    assert 0.0 < calibration.confidence(0.75) < 1.0
