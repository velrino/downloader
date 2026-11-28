import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException

import app


class VideoLinks(unittest.TestCase):
    def test_supported_links_identify_one_video(self):
        for link in (
            "https://www.youtube.com/watch?v=abcdefghijk&list=123",
            "https://youtu.be/abcdefghijk?t=12",
            "https://m.youtube.com/shorts/abcdefghijk",
            "https://youtube.com/live/abcdefghijk",
        ):
            with self.subTest(link=link):
                self.assertEqual(app.video_id(link), "abcdefghijk")

    def test_other_sources_and_playlists_are_rejected(self):
        for link in (
            "https://example.com/watch?v=abcdefghijk",
            "https://youtube.com/playlist?list=123",
            "https://youtu.be/abc",
            "https://youtube.com:8080/watch?v=abcdefghijk",
        ):
            with self.subTest(link=link), self.assertRaises(HTTPException):
                app.video_id(link)


class FailedDownload(unittest.IsolatedAsyncioTestCase):
    async def test_failure_releases_slot_and_removes_partial_files(self):
        created = []

        async def fail(directory, *args):
            created.append(directory)
            (directory / "media.part").write_bytes(b"partial")
            raise HTTPException(422, "unavailable")

        with patch.object(app, "prepare", side_effect=fail), patch.object(app.shutil, "which", return_value="/bin/tool"):
            with self.assertRaises(HTTPException):
                await app.download(app.Download(url="https://youtu.be/abcdefghijk", format="mp4"), Mock(headers={}))
        self.assertFalse(app.slot.locked())
        self.assertFalse(created[0].exists())
