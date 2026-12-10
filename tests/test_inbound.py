import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from telestick_agent import register

class Context:
    def __init__(self, path):
        self.path, self.hooks, self.tools, self.skills = path, {}, {}, []
    def get_config(self, key, default=None):
        return {'catalog_path': str(self.path), 'catalog_chat_ids': ['123']}.get(key, default)
    def register_tool(self, **kw): self.tools[kw['name']] = kw
    def register_skill(self, *a, **kw): self.skills.append(a)
    def register_hook(self, name, callback): self.hooks[name] = callback

class InboundTest(unittest.TestCase):
    def test_registration_config_and_skill(self):
        with tempfile.TemporaryDirectory() as td:
            ctx = Context(Path(td)/'catalog.json')
            register(ctx)
            self.assertEqual(len(ctx.tools), 4)
            self.assertEqual(len(ctx.skills), 1)
            result = json.loads(ctx.tools['telegram_list_stickers']['handler']({}))
            self.assertEqual(result['total'], 0)

    def test_inbound_metadata_and_safe_upsert(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/'catalog.json'
            ctx = Context(path)
            register(ctx)
            self.assertIn('pre_gateway_dispatch', ctx.hooks)
            sticker = NS(file_id='full', file_unique_id='unique', set_name='Cats', emoji='😽', type='regular', is_animated=True, is_video=False)
            event = NS(text='[animated sticker]', source=NS(platform=NS(value='telegram'), chat_id='123'), raw_message=NS(sticker=sticker))
            result = ctx.hooks['pre_gateway_dispatch'](event=event)
            self.assertEqual(result['action'], 'rewrite')
            self.assertIn('"set_name": "Cats"', result['text'])
            self.assertIn('"file_id": "full"', result['text'])
            self.assertEqual(json.loads(path.read_text())['unique']['file_id'], 'full')
            sticker.file_id = 'refreshed'
            ctx.hooks['pre_gateway_dispatch'](event=event)
            self.assertEqual(len(json.loads(path.read_text())), 1)
            self.assertEqual(json.loads(path.read_text())['unique']['file_id'], 'refreshed')
            event.source.chat_id = 'untrusted'
            sticker.file_unique_id = 'other'
            ctx.hooks['pre_gateway_dispatch'](event=event)
            self.assertEqual(len(json.loads(path.read_text())), 1)
