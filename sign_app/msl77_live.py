"""Live recognition with the trained 79-sign MSL model (models/msl77_model.pt).

The camera stream is cut into rounds of RECORD_SECONDS (5 s, the same length
as every training sample). Each round is preprocessed exactly like
build_dataset.py (short hand dropouts filled, nearest-frame resampling to 60
frames on the 5-second grid). A steady sign can be confirmed before the
deadline, while other signs use the full round.
A round in which no hand is seen ends the sentence.

The WebSocket protocol (snapshot fields) matches sign_app.live.LiveTranslator,
so the React client works with either model.
"""
from __future__ import annotations

import threading
import time
from pathlib import Path

import numpy as np

from build_dataset import MAX_GAP, fill_gaps, resample
from msl77_signs import MODEL_PATH, RECORD_SECONDS, TARGET_FRAMES
from sign_app.myanmar_grammar import compose_clinic_sentence, myanmar_word
from sign_app.static_confirmation import StaticConfirmation

# A round needs hands in at least this share of frames to count as a sign.
MIN_HAND_RATIO = 0.25
# Below this softmax probability the round is shown as "not sure" and not added.
MIN_CONFIDENCE = 0.40
MAX_SIGNS = 7
EARLY_STATIC_SIGNS = {"i", "fever", "fine"}
EARLY_CONFIDENCE = .88


class Msl77Model:
    """Thin wrapper around train_model.load_model / predict (loaded once, thread-safe)."""

    def __init__(self, path: Path = MODEL_PATH) -> None:
        import torch
        from train_model import load_model, predict

        torch.set_num_threads(max(1, min(4, torch.get_num_threads())))
        self.path = Path(path)
        self.model, self.ck = load_model(self.path)
        self._predict = predict
        self._lock = threading.Lock()
        self.labels: list[str] = list(self.ck["labels"])
        self.metrics: dict = dict(self.ck.get("metrics", {}))

    def classify(self, features: np.ndarray, hand_mask: np.ndarray, top_k: int = 3) -> list[tuple[str, float]]:
        with self._lock:
            ranked = self._predict(self.model, self.ck, features, hand_mask, top_k=top_k)
        return [(sign_id, conf) for sign_id, _my, conf in ranked]


def prepare_round(frames: list[tuple[float, np.ndarray, bool, bool]]) -> tuple[np.ndarray, np.ndarray] | None:
    """(t, features, left, right) frames of one round -> (60, 165) features + (60, 2) mask."""
    if len(frames) < 8:
        return None
    t = np.array([f[0] for f in frames], dtype=np.float64)
    feat = np.stack([f[1] for f in frames]).astype(np.float32)
    lp = np.array([f[2] for f in frames], dtype=bool)
    rp = np.array([f[3] for f in frames], dtype=bool)
    feat = fill_gaps(feat, lp, slice(0, 63), MAX_GAP)
    feat = fill_gaps(feat, rp, slice(63, 126), MAX_GAP)
    return resample(feat, np.stack([lp, rp], axis=1).astype(np.float32), t, TARGET_FRAMES)


class Msl77Live:
    def __init__(self, model: Msl77Model, clock=time.monotonic) -> None:
        self.model = model
        self.clock = clock
        self.reset()

    def reset(self) -> dict:
        self.window_started = self.clock()
        self.frames: list[tuple[float, np.ndarray, bool, bool]] = []
        self.sign_number = 1
        self.completed = False
        self.labels: list[str] = []
        self.latest = ""
        self.confidence = 0.0
        self.top: list[dict] = []
        self.early = StaticConfirmation(EARLY_STATIC_SIGNS, EARLY_CONFIDENCE)
        return self.snapshot(hands=False)

    @property
    def sentence(self) -> str:
        return compose_clinic_sentence(self.labels)

    def _rank_round(self) -> list[tuple[str, float]]:
        if not self.frames or np.mean([left or right for _, _, left, right in self.frames]) < MIN_HAND_RATIO:
            return []
        sample = prepare_round(self.frames)
        return self.model.classify(*sample, top_k=3) if sample is not None else []

    def _apply_prediction(self, ranked: list[tuple[str, float]]) -> None:
        self.top = [{"id": sign_id, "text": myanmar_word(sign_id), "confidence": round(conf, 3)} for sign_id, conf in ranked]
        sign_id, conf = ranked[0]
        self.confidence = conf
        if conf >= MIN_CONFIDENCE:
            self.labels = (self.labels + [sign_id])[-MAX_SIGNS:]
            self.latest = myanmar_word(sign_id)
        else:
            self.latest = "?"

    def commit_round(self) -> bool:
        """Classify the finished round. False when it held no usable signing."""
        ranked = self._rank_round()
        self.frames.clear()
        if ranked:
            self._apply_prediction(ranked)
        return bool(ranked)

    def complete(self) -> dict:
        if not self.completed:
            self.commit_round()
        self.completed = True
        return self.snapshot(hands=False)

    def undo_last(self) -> dict:
        if self.labels:
            self.labels.pop()
            self.frames.clear()
            self.early.start_round()
            self.window_started = self.clock()
            self.sign_number = len(self.labels) + 1
            self.latest = myanmar_word(self.labels[-1]) if self.labels else ""
            self.confidence = 0.0
            self.top = []
        return self.snapshot(hands=False)

    def check_idle(self) -> dict:
        if not self.completed and self.clock() - self.window_started >= RECORD_SECONDS:
            if self.commit_round():
                self.sign_number += 1
            elif self.labels:
                # A round with no hands after at least one sign ends the sentence.
                self.completed = True
            self.window_started = self.clock()
            self.early.start_round()
        return self.snapshot(hands=False)

    def step(self, features: np.ndarray, left: bool, right: bool) -> dict:
        self.check_idle()
        if self.completed:
            return self.snapshot(hands=False)
        now = self.clock()
        features = np.asarray(features, dtype=np.float32)
        waiting = self.early.held is not None
        if self.early.observe(now, features, (left, right)):
            if waiting:
                self.window_started = now
            elapsed = now - self.window_started
            self.frames.append((elapsed, features, left, right))
            if self.early.ready(now, elapsed):
                ranked = self._rank_round()
                if ranked and self.early.confirm(*ranked[0]):
                    self._apply_prediction(ranked)
                    self.frames.clear()
                    self.sign_number += 1
                    self.window_started = now
                elif not ranked:
                    self.early.candidate = None
        return self.snapshot(hands=left or right)

    def snapshot(self, hands: bool) -> dict:
        return {
            "sentence": self.sentence,
            "grammar": self.sentence,
            "myanmar": self.sentence,
            "latest": self.latest,
            "confidence": self.confidence,
            "top": self.top,
            "signs": list(self.labels),
            "can_undo": bool(self.labels),
            "waiting_for_next_pose": self.early.held is not None and not self.completed,
            "hands": hands,
            "buffered": len(self.frames),
            "completed": self.completed,
            "sign_remaining": 0.0 if self.completed else max(0.0, RECORD_SECONDS - (self.clock() - self.window_started)),
            "sign_number": self.sign_number,
        }
