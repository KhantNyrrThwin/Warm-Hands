"""Five-second sign windows without a camera."""
import unittest
import numpy as np
from sign_app.live import WINDOW, LiveTranslator
from sign_app.myanmar_grammar import correct_myanmar
from sign_app.msl77_live import Msl77Live

class Classifier:
    def predict(self, seq, top_k=1):
        return [("I" if float(np.mean(seq)) > 0.5 else "Sick", 0.96)]

class LiveTranslatorTests(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.live = LiveTranslator(Classifier(), clock=lambda: self.now)

    def sign(self, value):
        for _ in range(WINDOW):
            result = self.live.step_features(np.full(165, value, np.float32), True)
        return result

    def test_sign_is_committed_only_at_five_seconds(self):
        self.sign(0.9)
        self.now = 4.99
        self.assertEqual(self.live.check_idle()["sentence"], "")
        self.now = 5.0
        result = self.live.check_idle()
        self.assertEqual(result["sentence"], correct_myanmar(["I"]))
        self.assertEqual(result["sign_number"], 2)
        self.assertEqual(result["sign_remaining"], 5.0)
        self.assertFalse(result["completed"])

    def test_two_windows_build_sentence_then_empty_window_finishes(self):
        self.sign(0.9)
        self.now = 5.0
        self.live.check_idle()
        self.sign(0.1)
        self.now = 10.0
        result = self.live.check_idle()
        self.assertEqual(result["myanmar"], correct_myanmar(["I", "Sick"]))
        self.now = 15.0
        self.assertTrue(self.live.check_idle()["completed"])
        self.assertEqual(self.sign(0.9)["myanmar"], result["myanmar"])

    def test_majority_selects_one_sign_per_round(self):
        self.sign(0.9)
        self.sign(0.1)
        self.sign(0.1)
        self.now = 5.0
        self.live.check_idle()
        self.assertEqual(self.live.labels, ["Sick"])

    def test_manual_complete_commits_current_round_once(self):
        self.sign(0.9)
        self.live.complete()
        self.live.complete()
        self.assertEqual(self.live.labels, ["I"])
        self.assertTrue(self.live.check_idle()["completed"])

    def test_empty_round_and_reset(self):
        self.now = 5.0
        self.assertTrue(self.live.check_idle()["completed"])
        reset = self.live.reset()
        self.assertFalse(reset["completed"])
        self.assertEqual(reset["sign_remaining"], 5.0)
        self.assertEqual(reset["sign_number"], 1)

    def test_undo_last_drops_pending_frames_and_updates_review(self):
        self.sign(0.9)
        self.now = 5.0
        self.live.check_idle()
        self.sign(0.1)
        self.now = 10.0
        self.live.check_idle()

        self.sign(0.1)
        result = self.live.undo_last()
        self.assertEqual(self.live.labels, ["I"])
        self.assertEqual(result["myanmar"], correct_myanmar(["I"]))
        self.assertEqual(result["sign_remaining"], 5.0)
        self.assertEqual(result["sign_number"], 2)
        self.assertTrue(result["can_undo"])
        self.assertFalse(result["completed"])

        self.live.complete()
        self.assertEqual(self.live.labels, ["I"])
        result = self.live.undo_last()
        self.assertEqual(result["myanmar"], "")
        self.assertEqual(result["latest"], "")
        self.assertFalse(result["can_undo"])
        self.assertTrue(result["completed"])

    def test_legacy_static_sign_can_advance_before_deadline(self):
        for index in range(30):
            self.now = index * .12
            result = self.live.step_features(np.full(165, .9, np.float32), True)
        self.assertEqual(self.live.labels, ["I"])
        self.assertEqual(result["sign_number"], 2)
        self.assertEqual(result["sign_remaining"], 5.0)
        self.assertTrue(result["waiting_for_next_pose"])


class Msl77StaticRoundTests(unittest.TestCase):
    class Model:
        def __init__(self, sign, confidence=.98):
            self.sign = sign
            self.confidence = confidence

        def classify(self, _features, _mask, top_k):
            return [(self.sign, self.confidence)]

    def feed(self, live, first, count, positions):
        for index in range(count):
            self.now = first + index * .12
            pose = np.full(165, positions[index % len(positions)], dtype=np.float32)
            update = live.step(pose, False, True)
        return update

    def test_confirms_a_still_sign_and_gives_next_sign_five_seconds(self):
        self.now = 0.0
        model = self.Model("i")
        live = Msl77Live(model, clock=lambda: self.now)
        update = self.feed(live, 0., 24, [.2])
        self.assertEqual(update["signs"], ["i"])
        self.assertEqual(update["myanmar"], "ကျွန်တော်")
        self.assertEqual(update["sign_number"], 2)
        self.assertTrue(update["waiting_for_next_pose"])
        self.assertEqual(update["buffered"], 0)

        update = self.feed(live, 3., 5, [.2])
        self.assertEqual(update["signs"], ["i"])
        self.assertEqual(update["buffered"], 0)

        model.sign = "kachin"
        update = self.feed(live, 3.6, 3, [.6])
        self.assertFalse(update["waiting_for_next_pose"])
        self.assertEqual(update["sign_remaining"], 5.0)
        round_start = self.now
        update = self.feed(live, round_start + .12, 40, [.6])
        self.assertEqual(update["signs"], ["i"])
        self.now = round_start + 5.001
        self.assertEqual(live.check_idle()["signs"], ["i", "kachin"])

    def test_motion_sign_or_uncertain_pose_uses_the_full_round(self):
        cases = [
            ("kachin", .99, [.2]),
            ("asthma", .99, [.2]),
            ("i", .75, [.2]),
            ("i", .99, [.2, .6]),
        ]
        for sign, confidence, poses in cases:
            with self.subTest(sign=sign, confidence=confidence, poses=poses):
                self.now = 0.0
                live = Msl77Live(self.Model(sign, confidence), clock=lambda: self.now)
                update = self.feed(live, 0., 42, poses)
                self.assertFalse(update["signs"])
                self.now = 5.0
                self.assertEqual(live.check_idle()["signs"], [sign])

if __name__ == "__main__":
    unittest.main()
