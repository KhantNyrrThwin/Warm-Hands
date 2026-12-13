"""Confirm a steady, high-confidence sign before the round deadline."""

from __future__ import annotations

import numpy as np

EARLIEST_CHECK = 2.1
MIN_STILL_SECONDS = .9
MIN_STILL_FRAMES = 5
CHECK_INTERVAL = .35
MAX_FRAME_GAP = .45
STILL_DISTANCE = .10
RELEASE_DISTANCE = .19
RELEASE_SECONDS = .18

Pose = tuple[np.ndarray, tuple[bool, bool]]


def _distance(a: Pose, b: Pose) -> float:
    if a[1] != b[1]:
        return float("inf")
    visible = np.asarray(a[1], dtype=bool)
    if not visible.any():
        return 0.0
    delta = a[0][visible] - b[0][visible]
    return float(np.sqrt(np.mean(np.sum(delta ** 2, axis=-1), axis=-1)).max())


class StaticConfirmation:
    def __init__(self, signs: set[str], min_confidence: float) -> None:
        self.signs = signs
        self.min_confidence = min_confidence
        self.held: Pose | None = None
        self.start_round()

    def start_round(self) -> None:
        self.anchor: Pose | None = None
        self.pose: Pose | None = None
        self.still_since = 0.0
        self.still_frames = 0
        self.last_frame_at: float | None = None
        self.release_started: float | None = None
        self.next_check = 0.0
        self.candidate: str | None = None

    def observe(self, now: float, features: np.ndarray, visible: tuple[bool, bool]) -> bool:
        """Return whether this frame belongs to the new round."""
        # Ignore estimated depth here. Its jitter is larger than the observed 2D hold.
        pose: Pose = (features[:126].reshape(2, 21, 3)[..., :2], visible)
        if self.held is not None:
            if self.last_frame_at is None or now - self.last_frame_at > MAX_FRAME_GAP:
                self.release_started = None
            self.last_frame_at = now
            if _distance(self.held, pose) < RELEASE_DISTANCE:
                self.release_started = None
                return False
            if self.release_started is None:
                self.release_started = now
            if now - self.release_started < RELEASE_SECONDS:
                return False
            self.held = None
            self.start_round()
        if not any(visible):
            self.start_round()
            return True
        if (self.anchor is None or self.last_frame_at is None
                or now - self.last_frame_at > MAX_FRAME_GAP
                or _distance(self.anchor, pose) > STILL_DISTANCE):
            self.anchor = pose
            self.still_since = now
            self.still_frames = 0
            self.candidate = None
        self.pose = pose
        self.last_frame_at = now
        self.still_frames += 1
        return True

    def ready(self, now: float, elapsed: float) -> bool:
        if (elapsed < EARLIEST_CHECK or self.still_frames < MIN_STILL_FRAMES
                or now - self.still_since < MIN_STILL_SECONDS or now < self.next_check):
            return False
        self.next_check = now + CHECK_INTERVAL
        return True

    def confirm(self, sign: str, confidence: float) -> bool:
        if sign not in self.signs or confidence < self.min_confidence:
            self.candidate = None
            return False
        if self.candidate != sign:
            self.candidate = sign
            return False
        self.held = self.pose
        self.start_round()
        return True
