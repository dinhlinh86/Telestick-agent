import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
from telestick_agent.catalog import inbound_hook


class AutoReply(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'catalog.json'
        self.settings = {'catalog_path': str(self.path), 'auto_reply_chat_ids': ['123']}
        self.ctx = NS(get_config=lambda k, default=None: self.settings.get(k, default))
        self.event = NS(text='', source=NS(platform='telegram', chat_id='123', user_id='123', chat_type='dm'),
                        raw_message=NS(message_id=7, chat=NS(id=123, type='private'),
                                       from_user=NS(id=123, is_bot=False),
                                       sticker={'file_id': 'full', 'file_unique_id': 'unique'}))
        self.gateway = NS(_is_user_authorized_for_source=lambda source: True)
        self.env = patch.dict('os.environ', {'TELEGRAM_BOT_TOKEN': 'test'})
        self.env.start()
        self.addCleanup(self.env.stop)

    def receive(self):
        return inbound_hook(self.ctx)(event=self.event, gateway=self.gateway)

    def test_raw_message_id_sends_once_and_skips_llm(self):
        with patch('telestick_agent.tools._send', return_value={'ok': True, 'result': {'message_id': 8}}) as send:
            result = self.receive()
            self.assertEqual(result['action'], 'skip')
            self.assertTrue(result['auto_replied'])
            self.assertEqual(self.receive()['action'], 'skip')
            send.assert_called_once_with('test', '123', 'full')

    def test_unauthorized_bot_group_and_identity_mismatch_never_send(self):
        cases = [lambda: setattr(self.gateway, '_is_user_authorized_for_source', lambda s: False),
                 lambda: setattr(self.event.raw_message.from_user, 'is_bot', True),
                 lambda: setattr(self.event.raw_message.chat, 'type', 'group'),
                 lambda: setattr(self.event.raw_message.from_user, 'id', 456),
                 lambda: setattr(self.event.source, 'user_id', '456'),
                 lambda: setattr(self, 'gateway', None)]
        for change in cases:
            with self.subTest(change=change):
                self.setUp()
                change()
                with patch('telestick_agent.tools._send') as send:
                    self.receive()
                    send.assert_not_called()

    def test_corrupt_state_fails_closed(self):
        state = self.path.with_suffix('.autoreplies.json')
        state.write_text('{broken')
        with patch('telestick_agent.tools._send') as send:
            self.assertEqual(self.receive()['action'], 'skip')
            send.assert_not_called()
        self.assertEqual(state.read_text(), '{broken')

    def test_invalid_state_shape_fails_closed(self):
        state = self.path.with_suffix('.autoreplies.json')
        for content in ('[]', '{"other": {}}'):
            state.write_text(content)
            with patch('telestick_agent.tools._send') as send:
                self.assertEqual(self.receive()['action'], 'skip')
                send.assert_not_called()
            self.assertEqual(state.read_text(), content)

    def test_wrong_allowlist_types_do_not_send(self):
        for value in (123, '123', {'123': True}, None, [True]):
            self.settings['auto_reply_chat_ids'] = value
            with patch('telestick_agent.tools._send') as send:
                self.receive()
                send.assert_not_called()

    def test_concurrent_duplicates_and_durable_reservation(self):
        from concurrent.futures import ThreadPoolExecutor
        import os
        def send(*args):
            state = self.path.with_suffix('.autoreplies.json')
            self.assertIn('123:7', json.loads(state.read_text()))
            self.assertEqual(state.stat().st_mode & 0o777, 0o600)
            # Both file and containing directory must be synced before sending.
            self.assertGreaterEqual(sync.call_count, 2)
            return {'ok': True, 'result': {'message_id': 8}}
        with patch('telestick_agent.catalog.os.fsync', wraps=os.fsync) as sync, patch('telestick_agent.tools._send', side_effect=send) as sender:
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(lambda _: self.receive(), range(32)))
            self.assertTrue(all(r['action'] == 'skip' for r in results))
            self.assertEqual(sum(r['auto_replied'] for r in results), 1)
            sender.assert_called_once()

    def test_unknown_outcome_and_api_failure_not_retried(self):
        for outcome in (TimeoutError('secret-url'), {'ok': False}):
            self.event.raw_message.message_id += 1
            with patch('telestick_agent.tools._send', side_effect=[outcome]) as send:
                first, second = self.receive(), self.receive()
                self.assertEqual(first['action'], 'skip')
                self.assertEqual(second['action'], 'skip')
                self.assertFalse(first['auto_replied'])
                self.assertNotIn('secret', str(first))
                send.assert_called_once()

    def test_missing_id_token_and_storage_failure_suppress_fallback(self):
        with patch('telestick_agent.tools._send') as send:
            self.event.raw_message.message_id = None
            self.assertEqual(self.receive()['action'], 'skip')
            self.event.raw_message.message_id = 7
            with patch.dict('os.environ', {'TELEGRAM_BOT_TOKEN': ''}):
                self.assertEqual(self.receive()['action'], 'skip')
            with patch('telestick_agent.catalog.os.open', side_effect=PermissionError):
                self.assertEqual(self.receive()['action'], 'skip')
            send.assert_not_called()

    def test_dict_raw_message_and_redirect_transport(self):
        self.event.raw_message = {'message_id': 9, 'chat': {'id': 123, 'type': 'private'},
                                  'from': {'id': 123, 'is_bot': False},
                                  'sticker': {'file_id': 'full', 'file_unique_id': 'unique'}}
        from telestick_agent.tools import _NoRedirect
        with patch('telestick_agent.tools.build_opener') as build:
            build.return_value.open.side_effect = OSError('secret-url')
            self.assertEqual(self.receive()['action'], 'skip')
            self.assertIsInstance(build.call_args.args[0], _NoRedirect)
            self.receive()
            build.return_value.open.assert_called_once()
