import json
import unittest

from tube_extract.media import normalize_url, parse_json3, parse_srt, render_srt, render_txt, safe_filename, select_track, subtitle_tracks, tidy_cues


class MediaTests(unittest.TestCase):
    def test_youtube_url_variants(self):
        for value in ['https://youtu.be/dQw4w9WgXcQ?si=abc', 'https://www.youtube.com/shorts/dQw4w9WgXcQ',
                      'https://m.youtube.com/watch?v=dQw4w9WgXcQ&list=ignored', 'youtube.com/live/dQw4w9WgXcQ',
                      'https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ']:
            with self.subTest(value=value):
                self.assertEqual(normalize_url(value), 'https://www.youtube.com/watch?v=dQw4w9WgXcQ')

    def test_reject_external_or_non_video_urls(self):
        for value in ['https://127.0.0.1/private', 'https://youtube.com.evil.test/watch?v=dQw4w9WgXcQ',
                      'https://youtube.com@evil.test/watch?v=dQw4w9WgXcQ', 'https://youtube.com/playlist?list=test',
                      'https://youtube.com:444/watch?v=dQw4w9WgXcQ', 'https://youtube.com/watch?v=oops',
                      'file:///etc/passwd', '', 'https://youtube.com/watch?v=dQw4w9WgXcQ;rm -rf']:
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_url(value)

    def test_filename_utf8_bytes_and_path_characters(self):
        value = safe_filename('../실제/제목: "hello"\x00' + '한' * 100)
        self.assertLessEqual(len(value.encode()), 150)
        self.assertNotIn('/', value)
        self.assertNotIn(':', value)
        self.assertFalse(value.startswith('.'))
        self.assertEqual(safe_filename('...'), 'YouTube 영상')

    def test_json3_rolling_duplicate_and_html(self):
        events = [dict(tStartMs=0, dDurationMs=3000, segs=[{'utf8': '안녕 &amp; hello'}]),
                  dict(tStartMs=1000, dDurationMs=3000, segs=[{'utf8': '안녕 &amp; hello world'}]),
                  dict(tStartMs=4500, dDurationMs=1000, segs=[{'utf8': '\n'}])]
        cues = parse_json3(json.dumps({'events': events}))
        self.assertEqual(cues, [{'start': 0, 'end': 4, 'text': '안녕 & hello world'}])

    def test_rolling_suffix_overlap(self):
        cues = tidy_cues([{'start': 0, 'end': 3, 'text': 'one two'}, {'start': 2, 'end': 4, 'text': 'two three'}])
        self.assertEqual([c['text'] for c in cues], ['one two', 'three'])
        self.assertEqual(cues[0]['end'], 2)

    def test_actual_repeated_speech_without_overlap_is_kept(self):
        cues = tidy_cues([{'start': 0, 'end': 1, 'text': '네'}, {'start': 1, 'end': 2, 'text': '네'}])
        self.assertEqual(len(cues), 2)

    def test_srt_round_trip_and_txt_paragraphs(self):
        cues = [{'start': 0.012, 'end': 1.234, 'text': '첫 문장입니다.'}, {'start': 5.5, 'end': 7, 'text': 'Second sentence.'}]
        srt = render_srt(cues)
        self.assertIn('00:00:00,012 --> 00:00:01,234', srt)
        self.assertEqual(parse_srt(srt), cues)
        text = render_txt(cues)
        self.assertEqual(text, '첫 문장입니다.\n\nSecond sentence.\n')
        self.assertNotIn('-->', text)

    def test_language_priority_and_translation_marker(self):
        info = {'subtitles': {'en': [{'name': 'English'}], 'live_chat': [{'name': 'Live'}]},
                'automatic_captions': {'ko': [{'name': 'Korean', 'url': 'https://x.test/?tlang=ko'}], 'en': [{'name': 'English'}]}}
        tracks = subtitle_tracks(info)
        self.assertEqual(tracks[0]['id'], 'auto:ko')
        self.assertTrue(tracks[0]['translated'])
        self.assertEqual(select_track(tracks, 'manual:en')['source'], 'manual')
        self.assertIsNone(select_track([], 'preferred'))
        self.assertEqual(len(tracks), 3)


if __name__ == '__main__':
    unittest.main()
