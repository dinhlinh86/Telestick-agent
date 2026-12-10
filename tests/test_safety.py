import json
import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
from telestick_agent.catalog import upsert, load
from telestick_agent.tools import send_sticker_batch, _NoRedirect

def write_one(args):
    path, n = args
    upsert(Path(path), [{'file_unique_id':str(n), 'file_id':f'full-{n}'}])

class Safety(unittest.TestCase):
    def test_concurrent_atomic_upserts(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/'catalog.json'
            with ProcessPoolExecutor(max_workers=4) as pool:
                list(pool.map(write_one, [(str(path),n) for n in range(16)]))
            self.assertEqual(len(load(path)),16)
            self.assertEqual(path.stat().st_mode & 0o777,0o600)

    def test_corrupt_catalog_preserved(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/'catalog.json'
            path.write_text('{broken')
            with self.assertRaises(ValueError):
                upsert(path,[{'file_id':'full','file_unique_id':'u'}])
            self.assertEqual(path.read_text(),'{broken')

    def test_batch_partial_failure_and_set_filter(self):
        rows = [{'file_id':str(n),'set_name':s} for n,s in enumerate(['A','B','B','B'])]
        with patch.dict('os.environ',{'TELEGRAM_BOT_TOKEN':'test'}), patch('telestick_agent.tools._load_catalog',return_value=rows), patch('telestick_agent.tools._send',side_effect=[{'ok':True,'result':{'message_id':1}},OSError('secret-url')]) as send:
            result = json.loads(send_sticker_batch({'chat_id':'123','set_name':'B'}))
            self.assertFalse(result['success'])
            self.assertEqual(len(result['sent']),1)
            self.assertEqual(send.call_args_list[0].args[2],'1')
            self.assertNotIn('secret',json.dumps(result))

    def test_redirects_refused(self):
        self.assertIsNone(_NoRedirect().redirect_request(None,None,302,'',{},'https://evil.invalid'))
