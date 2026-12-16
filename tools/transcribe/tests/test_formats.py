import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import transcribe as t  # noqa: E402

SEGS = [
    {"start": 0.0, "end": 1.5, "text": " 안녕하세요 "},
    {"start": 61.25, "end": 63.0, "text": "오늘은 추천템이에요"},
    {"start": 70.0, "end": 70.0, "text": ""},
]


class FormatTest(unittest.TestCase):
    def test_srt(self):
        self.assertEqual(
            t.to_srt(SEGS),
            "1\n00:00:00,000 --> 00:00:01,500\n안녕하세요\n\n"
            "2\n00:01:01,250 --> 00:01:03,000\n오늘은 추천템이에요\n",
        )

    def test_vtt(self):
        out = t.to_vtt(SEGS)
        self.assertTrue(out.startswith("WEBVTT\n\n00:00:00.000 --> 00:00:01.500\n안녕하세요\n"))
        self.assertIn("00:01:01.250 --> 00:01:03.000\n오늘은 추천템이에요", out)

    def test_txt(self):
        self.assertEqual(t.to_txt(SEGS, "제목", "https://youtu.be/x"),
                         "[자막] 제목\nhttps://youtu.be/x\n[00:00] 안녕하세요\n[01:01] 오늘은 추천템이에요\n")

    def test_split_long(self):
        seg = {"start": 0, "end": 3, "text": "가나다 라마바 사아자 차카타",
               "words": [{"word": w, "start": i, "end": i + 0.5}
                         for i, w in enumerate(["가나다", "라마바", "사아자", "차카타"])]}
        out = t.split_long([seg], 7)
        self.assertEqual([s["text"] for s in out], ["가나다 라마바", "사아자 차카타"])
        self.assertEqual((out[1]["start"], out[1]["end"]), (2, 3.5))

    def test_video_id(self):
        self.assertEqual(t.video_id("https://youtube.com/shorts/abcdefghijk?x=1"), "abcdefghijk")

    def test_parse_time_and_shift(self):
        self.assertEqual(t.parse_time("00:01:30.5"), 90.5)
        self.assertEqual(t.parse_time("90"), 90.0)
        out = t.shift([{"start": 1, "end": 2, "text": "a", "words": [{"word": "a", "start": 1, "end": 2}]}], 90)
        self.assertEqual((out[0]["start"], out[0]["words"][0]["end"]), (91, 92))


if __name__ == "__main__":
    unittest.main()
