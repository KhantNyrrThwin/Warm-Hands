"""Live sign-to-text, matching Sign-Language-Translator's camera loop.

Every 10 frames of both hands are classified. A sign is appended when its
confidence is at least 0.9 and it is not the same as the previous sign.
The sentence stays at 7 signs. Grammar correction runs when a new sign
is added.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
import numpy as np
import time

from sign_app.myanmar_grammar import correct_myanmar, gloss_key
from sign_app.phrase import split_gloss
from sign_app.static_confirmation import StaticConfirmation

WINDOW = 10
FRAME_MS = 120
MIN_CONFIDENCE = 0.9
MAX_SIGNS = 7
SIGN_SECONDS = 5.0
EARLY_STATIC_SIGNS = {"i", "sick"}
EARLY_CONFIDENCE = .95


class LiveTranslator:
    def __init__(
        self,
        classifier,
        clock=time.monotonic,
        *,
        accepts_label: Callable[[str], bool] | None = None,
        format_sentence: Callable[[Sequence[str]], str] = correct_myanmar,
    ) -> None:
        self.classifier = classifier
        self.accepts_label = accepts_label
        self.format_sentence = format_sentence
        self.clock = clock
        self.reset()

    def reset(self) -> dict:
        self.window_started = self.clock()
        self.candidates = []
        self.sign_number = 1
        self.completed = False
        self.keypoints: list[np.ndarray] = []
        self.labels: list[str] = []
        self.last_prediction = ""
        self.grammar = ""
        self.confidence = 0.0
        self.latest = ""
        self.early = StaticConfirmation(EARLY_STATIC_SIGNS, EARLY_CONFIDENCE)
        return self.snapshot(hands=False)

    def _append_sign(self, label: str) -> None:
        self.labels.append(label)
        self.labels = self.labels[-MAX_SIGNS:]
        self.latest = split_gloss(label)[0].replace("_", " ")
        self.grammar = self.format_sentence(self.labels)

    def commit_window(self):
        if not self.candidates:
            return False
        scores = {}
        for label, confidence in self.candidates:
            scores[label] = scores.get(label, 0.0) + confidence
        self._append_sign(max(scores, key=scores.get))
        return True

    def complete(self) -> dict:
        if not self.completed:
            self.commit_window()
        self.completed = True
        self.keypoints = []
        self.candidates = []
        return self.snapshot(hands=False)

    def undo_last(self) -> dict:
        if self.labels:
            self.labels.pop()
            self.keypoints.clear()
            self.candidates.clear()
            self.early.start_round()
            self.window_started = self.clock()
            self.sign_number = len(self.labels) + 1
            self.last_prediction = ""
            self.latest = split_gloss(self.labels[-1])[0].replace("_", " ") if self.labels else ""
            self.grammar = self.format_sentence(self.labels)
            self.confidence = 0.0
        return self.snapshot(hands=False)

    def check_idle(self) -> dict:
        if not self.completed and self.clock() - self.window_started >= SIGN_SECONDS:
            if not self.commit_window():
                self.completed = True
            self.candidates = []
            self.keypoints = []
            self.window_started = self.clock()
            self.early.start_round()
            self.sign_number += 1
        return self.snapshot(hands=False)

    def step_features(self, features: np.ndarray, hands_present: bool) -> dict:
        self.check_idle()
        if self.completed:
            return self.snapshot(hands=False)
        now = self.clock()
        features = np.asarray(features, dtype=np.float32)
        visible = (
            hands_present and bool(np.any(features[:63])),
            hands_present and bool(np.any(features[63:126])),
        )
        waiting = self.early.held is not None
        if not self.early.observe(now, features, visible):
            return self.snapshot(hands=hands_present)
        if waiting:
            self.window_started = now
        if not hands_present:
            self.keypoints = []
            self.last_prediction = ""
            return self.snapshot(hands=False)
        self.keypoints.append(features)
        if len(self.keypoints) >= WINDOW:
            sequence = np.stack(self.keypoints[:WINDOW])
            self.keypoints = []
            ranked = self.classifier.predict(sequence, top_k=1)
            if ranked:
                label, confidence = ranked[0]
                self.confidence = float(confidence)
                if confidence >= MIN_CONFIDENCE and (self.accepts_label is None or self.accepts_label(label)):
                    self.candidates.append((label, float(confidence)))
                    if self.early.ready(now, now - self.window_started) and self.early.confirm(gloss_key(label), confidence):
                        self._append_sign(label)
                        self.candidates.clear()
                        self.sign_number += 1
                        self.window_started = now
                else:
                    self.early.candidate = None
            else:
                self.early.candidate = None
        return self.snapshot(hands=True)

    def snapshot(self, hands: bool) -> dict:
        return {
            "sentence": self.grammar,
            "grammar": self.grammar,
            "myanmar": self.grammar,
            "latest": self.latest,
            "confidence": self.confidence,
            "can_undo": bool(self.labels),
            "waiting_for_next_pose": self.early.held is not None and not self.completed,
            "hands": hands,
            "buffered": len(self.keypoints),
            "completed": self.completed,
            "sign_remaining": 0.0 if self.completed else max(0.0, SIGN_SECONDS - (self.clock() - self.window_started)),
            "sign_number": self.sign_number,
        }
