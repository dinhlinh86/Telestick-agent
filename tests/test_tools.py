import json
import unittest
from pathlib import Path
from unittest.mock import patch

from telestick_agent.tools import send_sticker


class TestTools(unittest.TestCase):
    def test_exact_id_never_falls_back_to_emoji(self):
        with patch.dict('os.environ', {'TELEGRAM_BOT_TOKEN': 'test'}), patch('telestick_agent.tools._load_catalog', return_value=[{'file_id': 'wrong', 'file_unique_id': 'other', 'emoji': 'x'}]), patch('telestick_agent.tools._send') as send:
            result = json.loads(send_sticker({'file_unique_id': 'missing', 'emoji': 'x', 'chat_id': '123'}))
            self.assertFalse(result['success'])
            send.assert_not_called()

    def test_send_by_emoji(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            catalog = Path(td) / "stickers.json"
            catalog.write_text(json.dumps({"u1": {"file_unique_id": "u1", "file_id": "full-id", "emoji": "😽"}}))
            with patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": "test-token"}):
                class Response:
                    def __enter__(self): return self
                    def __exit__(self, *_): return False
                    def read(self): return b'{"ok": true, "result": {"message_id": 7}}'
                with patch("telestick_agent.tools.urlopen", return_value=Response()) as opened:
                    result = json.loads(send_sticker({"emoji": "😽", "chat_id": "123"}, catalog_path=str(catalog)))
            self.assertTrue(result["success"])
            self.assertEqual(result["message_id"], 7)
            request = opened.call_args.args[0]
            self.assertIn("sticker=full-id", request.data.decode())


if __name__ == "__main__":
    unittest.main()
