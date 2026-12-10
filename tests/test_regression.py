"""Regression coverage for v1.1 metadata and catalog-only operations."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

from telestick_agent.catalog import inbound_hook
from telestick_agent import tools


class RegressionTests(unittest.TestCase):
    def test_video_metadata_without_allowlist_never_writes(self):
        ctx = NS(get_config=lambda key, default=None: default)
        event = NS(text='sticker', source=NS(platform='telegram', chat_id='123'),
                   raw_message={'sticker': {'file_id': 'full', 'file_unique_id': 'unique',
                                           'is_video': True, 'is_animated': False}})
        with patch('telestick_agent.catalog.upsert') as save:
            result = inbound_hook(ctx)(event=event)
        save.assert_not_called()
        record = json.loads(result['text'].split('\n')[-1])
        self.assertTrue(record['is_video'])
        self.assertFalse(record['catalog_saved'])

    def test_storage_failure_preserves_metadata(self):
        ctx = NS(get_config=lambda key, default=None: ['123'] if key == 'catalog_chat_ids' else default)
        event = NS(text='', source=NS(platform='telegram', chat_id='123'),
                   raw_message={'sticker': {'file_id': 'full', 'file_unique_id': 'unique'}})
        with patch('telestick_agent.catalog.upsert', side_effect=OSError('private detail')):
            result = inbound_hook(ctx)(event=event)
        self.assertEqual(result['action'], 'rewrite')
        self.assertIn('"catalog_saved": false', result['text'])
        self.assertNotIn('private detail', result['text'])

    def test_nontelegram_event_ignored(self):
        ctx = NS(get_config=lambda key, default=None: default)
        self.assertIsNone(inbound_hook(ctx)(event=NS(source=NS(platform='discord'))))

    def test_pagination_and_unique_id_filter(self):
        entries = [{'file_id': str(i), 'file_unique_id': str(i), 'set_name': 'Cats'} for i in range(4)]
        with patch.object(tools, '_load_catalog', return_value=entries):
            result = json.loads(tools.list_stickers({'set_name': 'Cats', 'offset': 1, 'limit': 2}))
            self.assertEqual(result['total'], 4)
            self.assertEqual([x['file_id'] for x in result['stickers']], ['1', '2'])
            result = json.loads(tools.list_stickers({'file_unique_id': '3'}))
            self.assertEqual(result['total'], 1)

    def test_empty_catalog_list_requires_no_credentials(self):
        with tempfile.TemporaryDirectory() as td, patch.dict('os.environ', {}, clear=True):
            result = json.loads(tools.list_stickers({}, catalog_path=str(Path(td) / 'catalog.json')))
        self.assertTrue(result['success'])
        self.assertEqual(result['total'], 0)
