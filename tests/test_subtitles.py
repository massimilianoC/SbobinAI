import unittest

from audio_transcript.adapters.exporters import subtitle_documents
from audio_transcript.application.subtitles import DENSITIES, split_cues
from audio_transcript.domain.models import Segment

TEXT = (
    "Buongiorno a tutti, oggi parliamo del nuovo sito. La consegna è prevista per la fine di "
    "febbraio, mentre le bozze grafiche arrivano entro venerdì. Ci rivediamo martedì mattina."
)


class SubtitleDensityTests(unittest.TestCase):
    def test_no_word_is_lost_and_times_stay_ordered_inside_the_chunk(self):
        segments = [Segment(3.0, 15.5, TEXT), Segment(16.0, 17.0, "Va bene.")]
        for name, density in DENSITIES.items():
            with self.subTest(name):
                cues = split_cues(segments, name)
                self.assertEqual(
                    " ".join(cue.text for cue in cues).split(), (TEXT + " Va bene.").split()
                )
                first = [cue for cue in cues if cue.start < 16]
                self.assertEqual((first[0].start, first[-1].end), (3.0, 15.5))
                for before, after in zip(cues, cues[1:], strict=False):
                    self.assertLessEqual(before.end, after.start)
                for cue in first:
                    self.assertEqual(cue.timing_source, "estimated")
                    self.assertLessEqual(len(cue.text), density.line_chars * density.lines)
                    self.assertLessEqual(cue.text.count("\n"), density.lines - 1)
                self.assertEqual(cues[-1], segments[-1])  # short cues are not touched

    def test_dense_makes_more_cues_and_prefers_sentence_ends(self):
        segment = [Segment(0.0, 12.0, TEXT)]
        standard, dense = split_cues(segment, "standard"), split_cues(segment, "dense")
        self.assertGreater(len(dense), len(standard))
        self.assertTrue(standard[0].text.endswith("sito."))

    def test_slow_speech_is_split_by_time_as_well(self):
        cues = split_cues([Segment(0.0, 15.0, "uno due tre quattro cinque sei")], "dense")
        self.assertGreaterEqual(len(cues), 4)

    def test_awkward_input_never_breaks(self):
        long_word = Segment(0.0, 10.0, "x" * 200)
        self.assertEqual(split_cues([long_word], "standard")[0].text, "x" * 200)
        tiny = Segment(0.0, 0.002, TEXT)
        self.assertEqual(split_cues([tiny], "dense"), [tiny])

    def test_estimated_times_are_declared_in_the_vtt(self):
        srt, vtt = subtitle_documents([Segment(0.0, 1.0, "a < b")], "estimated")
        self.assertIn("NOTE estimated", vtt)
        self.assertIn("a &lt; b", vtt)
        self.assertIn("a < b", srt)


if __name__ == "__main__":
    unittest.main()
