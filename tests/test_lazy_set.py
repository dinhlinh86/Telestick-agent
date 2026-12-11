import json
from unittest.mock import patch
import test_autoreply
from test_same_set import sticker


class LazySet(__import__('unittest').TestCase):
    receive = test_autoreply.AutoReply.receive

    def setUp(self):
        test_autoreply.AutoReply.setUp(self)
        offline = patch('telestick_agent.tools._api', return_value={'ok': False})
        offline.start()
        self.addCleanup(offline.stop)
        self.event.raw_message.sticker.update(emoji='😭', set_name='NewPack')
        self.reply = sticker('🫂', 'NewPack', 'reply')
        self.api = {'ok': True, 'result': {'name': 'NewPack', 'stickers': [self.reply]}}

    def test_new_set_fetched_after_reservation_and_cached(self):
        def fetch(*args):
            self.assertIn('123:7', json.loads(self.path.with_suffix('.autoreplies.json').read_text()))
            return self.api
        with patch('telestick_agent.tools._api', side_effect=fetch) as api, patch('telestick_agent.tools._send', return_value={'ok': True}) as send:
            self.receive()
            send.assert_called_once_with('test', '123', 'file-reply')
            self.event.raw_message.message_id += 1
            self.receive()
            api.assert_called_once_with('test', 'getStickerSet', {'name': 'NewPack'})

    def test_partial_catalog_loads_full(self):
        self.path.write_text(json.dumps({'partial': sticker('😃', 'NewPack', 'partial')}))
        with patch('telestick_agent.tools._api', return_value=self.api) as api, patch('telestick_agent.tools._send', return_value={'ok': True}) as send:
            self.receive()
            api.assert_called_once()
            send.assert_called_once_with('test', '123', 'file-reply')

    def test_failure_backoff_echo_once(self):
        for failure in [TimeoutError(), {'ok': False, 'error_code': 429, 'parameters': {'retry_after': 3600}}]:
            self.setUp()
            with patch('telestick_agent.tools._api', side_effect=[failure]) as api, patch('telestick_agent.tools._send', return_value={'ok': True}) as send:
                self.receive(); self.receive()
                send.assert_called_once_with('test', '123', 'full')
                self.event.raw_message.message_id += 1
                self.receive()
                self.assertEqual(send.call_count, 2)
                api.assert_called_once()

    def test_full_metadata_but_missing_catalog_refetches(self):
        with patch('telestick_agent.tools._api', return_value=self.api) as api, patch('telestick_agent.tools._send', return_value={'ok': True}):
            self.receive()
            self.path.write_text('{}')
            self.event.raw_message.message_id += 1
            self.receive()
            self.assertEqual(api.call_count, 2)

    def test_concurrent_duplicates_one_lookup_and_send(self):
        from concurrent.futures import ThreadPoolExecutor
        with patch('telestick_agent.tools._api', return_value=self.api) as api, patch('telestick_agent.tools._send', return_value={'ok': True}) as send:
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(lambda _: self.receive(), range(32)))
            self.assertTrue(all(r['action'] == 'skip' for r in results))
            api.assert_called_once(); send.assert_called_once()

    def test_corrupt_metadata_preserved_echo_and_catalog_preserved(self):
        state = self.path.with_suffix('.sets.json')
        state.write_text('{broken')
        self.path.write_text('{}')
        with patch('telestick_agent.tools._api') as api, patch('telestick_agent.tools._send', return_value={'ok': True}) as send:
            self.receive()
            api.assert_not_called()
            send.assert_called_once_with('test', '123', 'full')
        self.assertEqual(state.read_text(), '{broken')
        self.assertEqual(self.path.read_text(), '{}')

    def test_ttl_refresh_and_redirect_refusal(self):
        from telestick_agent.tools import _NoRedirect
        with patch('telestick_agent.tools._api', return_value=self.api) as api, patch('telestick_agent.tools._send', return_value={'ok': True}):
            self.receive()
            state = self.path.with_suffix('.sets.json')
            data = json.loads(state.read_text()); data['NewPack']['next_attempt'] = 0
            state.write_text(json.dumps(data))
            self.event.raw_message.message_id += 1
            self.receive()
            self.assertEqual(api.call_count, 2)
        self.assertIsNone(_NoRedirect().redirect_request(None, None, None, None, None, None))

    def test_auth_before_lookup(self):
        self.gateway._is_user_authorized_for_source = lambda s: False
        with patch('telestick_agent.tools._api') as api, patch('telestick_agent.tools._send') as send:
            self.receive()
            api.assert_not_called(); send.assert_not_called()
