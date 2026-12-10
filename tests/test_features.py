import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from telestick_agent import tools

class Features(unittest.TestCase):
    def test_profile_path(self):
        with patch.dict(os.environ, {'HERMES_HOME': '/profile-test'}, clear=True):
            self.assertEqual(str(tools._catalog_path({}, {})), '/profile-test/data/telegram-stickers.json')

    def test_exact_send_and_set_filter(self):
        with patch.dict(os.environ, {'TELEGRAM_BOT_TOKEN': 'test'}, clear=True), patch.object(tools, '_send', return_value={'ok': True}) as send:
            self.assertTrue(json.loads(tools.send_sticker({'file_id': 'full', 'chat_id': '123'}))['success'])
            send.assert_called_once_with('test', '123', 'full')
            send.reset_mock()
            with patch.object(tools, '_load_catalog', return_value=[{'file_id':'a','emoji':'x','set_name':'A'}, {'file_id':'b','emoji':'x','set_name':'B'}]):
                self.assertTrue(json.loads(tools.send_sticker({'emoji':'x','set_name':'B','chat_id':'123'}))['success'])
                send.assert_called_once_with('test','123','b')

    def test_no_implicit_destination(self):
        with patch.dict(os.environ, {'TELEGRAM_BOT_TOKEN':'test','TELEGRAM_HOME_CHANNEL':'123'}), patch.object(tools, '_send') as send:
            self.assertFalse(json.loads(tools.send_sticker({'file_id':'full'}))['success'])
            send.assert_not_called()

    def test_lookup_set_and_list(self):
        self.assertTrue(hasattr(tools, 'lookup_set'))
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/'stickers.json'
            record = {'file_id':'full','file_unique_id':'u','set_name':'Cats','emoji':'x'}
            with patch.dict(os.environ, {'TELEGRAM_BOT_TOKEN':'test'}), patch.object(tools, '_api', return_value={'ok':True,'result':{'name':'Cats','stickers':[record]}}) as api:
                result = json.loads(tools.lookup_set({'set_name':'Cats'}, catalog_path=str(path)))
                self.assertTrue(result['success'])
                self.assertEqual(result['count'], 1)
                api.assert_called_once_with('test','getStickerSet',{'name':'Cats'})
                listed = json.loads(tools.list_stickers({'set_name':'Cats'}, catalog_path=str(path)))
                self.assertEqual(listed['stickers'][0]['file_id'],'full')
