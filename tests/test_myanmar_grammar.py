"""Myanmar-only output and sentence correction without camera dependencies."""
import unittest

import numpy as np

from sign_app.msl77_live import Msl77Live
from sign_app.myanmar_grammar import compose_clinic_sentence, correct_myanmar


class MyanmarGrammarTests(unittest.TestCase):
    def test_i_sick_exact_sentence(self):
        self.assertEqual(correct_myanmar(["I", "Sick"]), "ကျွန်ုပ်နေမကောင်းပါ")

    def test_model_labels_and_subject_reordering(self):
        self.assertEqual(correct_myanmar(["နေမကောင်း  (Sick)", "ကျွန်ုပ်  (I)"]),
                         "ကျွန်ုပ်နေမကောင်းပါ")

    def test_headache(self):
        self.assertEqual(correct_myanmar(["I", "Headache"]), "ကျွန်ုပ်ခေါင်းကိုက်ပါ")

    def test_polite_request(self):
        self.assertEqual(correct_myanmar(["Help", "Please"]), "ကျေးဇူးပြု၍ ကူညီပါ")

    def test_help_uses_object_particle(self):
        self.assertEqual(correct_myanmar(["I", "Help"]), "ကျွန်ုပ်ကိုကူညီပါ")

    def test_medicine_request(self):
        self.assertEqual(correct_myanmar(["Please", "Medicine"]), "ကျေးဇူးပြု၍ ဆေးပေးပါ")

    def test_no_english_fallback(self):
        self.assertEqual(correct_myanmar(["unknown", "arbitrary English"]), "")

    def test_repeats_and_empty_input(self):
        self.assertEqual(correct_myanmar(["I", "Sick", "Sick"]), "ကျွန်ုပ်နေမကောင်းပါ")
        self.assertEqual(correct_myanmar([]), "")


class ClinicSentenceTests(unittest.TestCase):
    def test_clinic_phrases(self):
        samples = [
            (["i", "headache"], "ကျွန်တော် ခေါင်းကိုက်ပါသည်။"),
            (["i", "stomach_ache"], "ကျွန်တော် အစာအိမ်နာပါသည်။"),
            (["i", "cough"], "ကျွန်တော် ချောင်းဆိုးပါသည်။"),
            (["fever", "dont_have"], "အဖျားမရှိပါ။"),
            (["medicine", "drink", "finished"], "ဆေးသောက်ပြီးပါသည်။"),
            (["medicine", "how", "drink"], "ဆေး ဘယ်လိုသောက်ရမလဲ။"),
            (["mingalarbar", "i", "headache"], "မင်္ဂလာပါ။ ကျွန်တော် ခေါင်းကိုက်ပါသည်။"),
            (["ကျွန်ုပ်  (I)", "ခေါင်းကိုက်  (Headache)"], "ကျွန်တော် ခေါင်းကိုက်ပါသည်။"),
        ]
        for labels, expected in samples:
            with self.subTest(labels=labels):
                self.assertEqual(compose_clinic_sentence(labels), expected)

    def test_unmatched_sequences_retain_the_gestures(self):
        self.assertEqual(compose_clinic_sentence([]), "")
        self.assertEqual(compose_clinic_sentence(["i"]), "ကျွန်တော်")
        self.assertEqual(compose_clinic_sentence(["medicine", "drink"]), "ဆေး သောက်")
        self.assertEqual(compose_clinic_sentence(["tomorrow", "doctor", "go"]), "မနက်ဖြန် ဆရာဝန် သွား")

    def test_meet_changes_only_at_the_end_of_the_sentence(self):
        self.assertEqual(compose_clinic_sentence(["meet"]), "တွေ့မည်")
        self.assertEqual(compose_clinic_sentence(["tomorrow", "doctor", "meet"]), "မနက်ဖြန် ဆရာဝန် တွေ့မည်")
        self.assertEqual(compose_clinic_sentence(["doctor", "meet", "tomorrow"]), "ဆရာဝန် တွေ့ မနက်ဖြန်")

    def test_live_session_formats_review_and_preserves_sign_ids(self):
        predictions = iter([[("i", .95)], [("headache", .95)]])

        class Model:
            def classify(self, *_sample, top_k):
                return next(predictions)

        now = 0.0
        live = Msl77Live(Model(), clock=lambda: now)
        features = np.zeros(165, dtype=np.float32)
        for _ in range(8):
            live.step(features, left=False, right=True)
        now = 5.0
        self.assertEqual(live.check_idle()["myanmar"], "ကျွန်တော်")
        for _ in range(8):
            live.step(features, left=False, right=True)
        result = live.complete()
        self.assertTrue(result["completed"])
        self.assertEqual(result["signs"], ["i", "headache"])
        self.assertEqual(result["latest"], "ခေါင်းကိုက်")
        self.assertEqual(result["myanmar"], "ကျွန်တော် ခေါင်းကိုက်ပါသည်။")
        undone = live.undo_last()
        self.assertEqual(undone["signs"], ["i"])
        self.assertEqual(undone["latest"], "ကျွန်တော်")
        self.assertEqual(undone["myanmar"], "ကျွန်တော်")
        self.assertTrue(undone["completed"])
        empty = live.undo_last()
        self.assertEqual(empty["myanmar"], "")
        self.assertFalse(empty["can_undo"])
        self.assertEqual(live.undo_last(), empty)
        self.assertEqual(live.reset()["myanmar"], "")


if __name__ == "__main__":
    unittest.main()
