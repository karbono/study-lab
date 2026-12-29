"""Unit tests for private chunked video uploads and playback validation."""
import base64
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
for path in (ROOT/"core", ROOT/"core"/"importer", ROOT/"core"/"ai"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import recordings


class RecordingsValidation(unittest.TestCase):
    def test_start_accepts_videos_and_matching_subtitles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            res = recordings.start(root, [
                {"name": "Linux.mp4", "size": 1000},
                {"name": "Linux.es.srt", "size": 120},
                {"name": "Terminal.webm", "size": 500},
                {"name": "Terminal.en_US.vtt", "size": 80},
            ], set())
            self.assertEqual(len(res["batch"]), 32)
            self.assertEqual(res["block"], recordings.BLOCK)
            self.assertTrue((recordings.folder(root, res["batch"]) / "files.json").is_file())

    def test_start_rejects_bad_types_orphans_duplicates_and_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cases = (
                [{"name": "notes.pdf", "size": 100}],
                [{"name": "playlist.m3u8", "size": 100}],
                [{"name": "Linux.srt", "size": 100}],
                [{"name": "Linux.mp4", "size": 100}, {"name": "Other.vtt", "size": 50}],
                [{"name": "Linux.mp4", "size": 100}, {"name": "linux.mkv", "size": 100}],
                [{"name": "Linux.mp4", "size": 100}, {"name": "Linux.srt", "size": 50}, {"name": "Linux.es.vtt", "size": 50}],
                [{"name": "../evil.mp4", "size": 100}],
                [{"name": ".hidden.mp4", "size": 100}],
                [{"name": "Linux.mp4", "size": 0}],
                [],
            )
            for files in cases:
                with self.subTest(files=files), self.assertRaises(ValueError):
                    recordings.start(root, files, set())

    def test_start_has_no_artificial_count_or_size_cap_beyond_free_space(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            many = [{"name": f"v{i}.mp4", "size": 1} for i in range(120)]
            with patch.object(recordings.shutil, "disk_usage", return_value=type("U", (), {"free": 100 * 1024**3})()):
                res = recordings.start(root, many + [{"name": "v0.srt", "size": 10_000_000}], set())
                self.assertEqual(len(res["batch"]), 32)
                big = recordings.start(root, [{"name": "huge.mp4", "size": 10 * 1024**3}], set())
                self.assertEqual(len(big["batch"]), 32)
                with self.assertRaisesRegex(ValueError, "Video limit"):
                    recordings.start(root, [{"name": "v0.mp4", "size": 100}, {"name": "v0.srt", "size": recordings.MAX_SUBTITLE + 1}], set())
            with patch.object(recordings.shutil, "disk_usage", return_value=type("U", (), {"free": 100})()):
                with self.assertRaisesRegex(ValueError, "Video space"):
                    recordings.start(root, [{"name": "huge.mp4", "size": 1000}], set())

    def test_playback_names_allow_indices_above_999_only_inside_course(self):
        for name in ("000.mp4", "1000.vtt", "12345.webm"):
            self.assertTrue(recordings.MEDIA.fullmatch(name))
        for name in ("../000.mp4", "000.json", "1.vtt", "000.mp4/"):
            self.assertFalse(recordings.MEDIA.fullmatch(name))

    def test_part_uploads_exact_chunks_and_rejects_bad_offsets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = b"0123456789abcdef"
            batch = recordings.start(root, [{"name": "clip.mp4", "size": len(payload)}], set())["batch"]
            with self.assertRaises(ValueError):
                recordings.part(root, {"batch": batch, "index": 0, "offset": 4,
                                       "data": base64.b64encode(payload[4:]).decode()})
            with self.assertRaises(ValueError):
                recordings.part(root, {"batch": batch, "index": 0, "offset": 0,
                                       "data": base64.b64encode(b"short").decode()})
            res = recordings.part(root, {"batch": batch, "index": 0, "offset": 0,
                                         "data": base64.b64encode(payload).decode()})
            self.assertEqual(res["offset"], len(payload))
            self.assertEqual((recordings.folder(root, batch) / "0.part").read_bytes(), payload)

    def test_probe_handles_missing_disposition_and_forces_container_format(self):
        seen = []
        def fake_check_output(cmd, **kwargs):
            seen.append(cmd)
            return json.dumps({
                "streams": [
                    {"codec_type": "video", "codec_name": "h264", "width": 1280, "height": 720},
                    {"codec_type": "audio", "codec_name": "aac"},
                ],
                "format": {"duration": "12.2"},
            }).encode()
        with patch.object(recordings.subprocess, "check_output", side_effect=fake_check_output):
            codec, audio, seconds, args = recordings.probe(Path("/tmp/x.part"), ".mp4")
        self.assertEqual((codec, audio, seconds), ("h264", "aac", 13))
        self.assertIn("-protocol_whitelist", args)
        self.assertIn("file", args)
        self.assertEqual(args[args.index("-f") + 1], "mov")

    def test_prepare_links_compatible_converts_srt_and_skips_pix_fmt_on_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            v1 = b"compatible-mp4"
            srt = b"1\n00:00:01,000 --> 00:00:04,500\nHola mundo\n"
            v2 = b"h264-mkv-needs-remux"
            batch = recordings.start(root, [
                {"name": "Uno.mp4", "size": len(v1)},
                {"name": "Uno.srt", "size": len(srt)},
                {"name": "Dos.mkv", "size": len(v2)},
            ], set())["batch"]
            for i, data in enumerate((v1, srt, v2)):
                recordings.part(root, {"batch": batch, "index": i, "offset": 0,
                                       "data": base64.b64encode(data).decode()})

            calls = []
            def fake_run(cmd, **kwargs):
                calls.append(cmd)
                Path(cmd[-1]).write_bytes(b"remuxed")

            def fake_probe(src, ext):
                return ("h264", "aac" if src.name == "0.part" else "opus", 10, ["-f", "mov", "-i", str(src)])

            with patch.object(recordings, "probe", side_effect=fake_probe), \
                 patch.object(recordings.subprocess, "run", side_effect=fake_run):
                rows = recordings.prepare(root, batch, "es", False)

            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["file"], "000.mp4")
            self.assertEqual(rows[0]["track"], "000.vtt")
            vtt = (recordings.folder(root, batch) / "000.vtt").read_text()
            self.assertTrue(vtt.startswith("WEBVTT\n\n"))
            self.assertIn("00:00:01.000 --> 00:00:04.500", vtt)
            self.assertEqual(rows[1]["file"], "002.mp4")
            self.assertEqual(len(calls), 1)
            self.assertIn("copy", calls[0])
            self.assertNotIn("-pix_fmt", calls[0])

            course = root / "course"
            course.mkdir()
            recordings.attach(root, batch, rows, course)
            index = json.loads((course / ".recordings" / "index.json").read_text())
            self.assertEqual(len(index), 2)
            self.assertTrue((course / ".recordings" / "000.mp4").is_file())
            self.assertTrue((course / ".recordings" / "000.vtt").is_file())
            self.assertNotEqual(
                (recordings.folder(root, batch) / "000.vtt").stat().st_ino,
                (course / ".recordings" / "000.vtt").stat().st_ino,
            )


if __name__ == "__main__":
    unittest.main()
