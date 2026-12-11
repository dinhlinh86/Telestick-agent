"""Offline transport tests; fixture IDs are deliberately synthetic."""
import json
from unittest.mock import patch
import unittest
import test_autoreply


class Mapping(unittest.TestCase):
    receive = test_autoreply.AutoReply.receive

    def setUp(self):
        test_autoreply.AutoReply.setUp(self)
        offline = patch('telestick_agent.tools._api', return_value={'ok': False})
        offline.start()
        self.addCleanup(offline.stop)
        self.event.raw_message.sticker.update(emoji='❤️', set_name='STJCKERS_11_CaleGerdali')
        self.path.write_text(json.dumps({
            e: {'file_id': 'fixture-' + e, 'file_unique_id': 'unique-' + e,
                'emoji': e, 'set_name': 'STJCKERS_11_CaleGerdali'}
            for e in ('😽', '🤝', '🙈', '😃', '🎊', '👏')
        }))

    def test_mapped_response_is_not_echo(self):
        with patch('telestick_agent.tools._send', return_value={'ok': True}) as send:
            result = self.receive()
            self.assertEqual(result['action'], 'skip')
            self.assertTrue(result['auto_replied'])
            self.assertIn(send.call_args.args[2], ('fixture-😽', 'fixture-🤝'))

    def test_unavailable_target_echoes_once(self):
        self.path.write_text('{}')
        with patch('telestick_agent.tools._send', return_value={'ok': True}) as send:
            result = self.receive()
            self.assertEqual(result['action'], 'skip')
            self.receive()
            send.assert_called_once_with('test', '123', 'full')

    def test_rotation_survives_new_hook_and_duplicate(self):
        with patch('telestick_agent.tools._send', return_value={'ok': True}) as send:
            self.receive()
            first = send.call_args.args[2]
            self.receive()
            self.assertEqual(send.call_count, 1)
            self.event.raw_message.message_id += 1
            self.receive()
            self.assertNotEqual(send.call_args.args[2], first)

    def test_normalization_and_broad_coverage(self):
        from telestick_agent.responses import normalize, RESPONSES
        self.assertEqual(normalize('👍🏽'), normalize('👍'))
        self.assertEqual(normalize('❤️'), normalize('❤'))
        self.assertGreaterEqual(len(RESPONSES), 180)
        self.assertLessEqual(len(RESPONSES), 200)

    def test_unknown_echo_and_same_sticker_exclusion(self):
        self.event.raw_message.sticker['emoji'] = '🛸'
        with patch('telestick_agent.tools._send', return_value={'ok': True}) as send:
            self.receive()
            send.assert_called_once_with('test', '123', 'full')
        self.event.raw_message.message_id += 1
        self.event.raw_message.sticker.update(emoji='❤️', file_unique_id='unique-😽', file_id='fixture-😽')
        with patch('telestick_agent.tools._send', return_value={'ok': True}) as send:
            self.receive()
            send.assert_called_once_with('test', '123', 'fixture-🤝')

    def test_mapped_concurrent_duplicate_suppression(self):
        from concurrent.futures import ThreadPoolExecutor
        with patch('telestick_agent.tools._send', return_value={'ok': True}) as send:
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(lambda _: self.receive(), range(32)))
            self.assertTrue(all(r['action'] == 'skip' for r in results))
            self.assertEqual(sum(r['auto_replied'] for r in results), 1)
            send.assert_called_once()

    def test_actual_catalog_all_canonical_inputs(self):
        import os
        from pathlib import Path
        from telestick_agent.responses import RESPONSES, GROUPS, choose_response, normalize, SET_NAME
        path = os.environ.get('TELESTICK_VERIFY_CATALOG')
        if not path:
            self.skipTest('Set TELESTICK_VERIFY_CATALOG for read-only real catalog coverage')
        catalog = json.loads(Path(path).read_text())
        self.assertGreaterEqual(len(RESPONSES), 200)
        for emoji, targets in RESPONSES.items():
            with self.subTest(emoji=emoji):
                record = {'emoji': emoji, 'set_name': SET_NAME, 'file_id': 'synthetic-inbound', 'file_unique_id': 'synthetic-inbound'}
                available = [x for x in catalog.values() if x.get('set_name') == SET_NAME and normalize(x.get('emoji')) in targets]
                first = choose_response(record, catalog)
                if available:
                    self.assertIn(first, available)
                    self.assertEqual(first['set_name'], SET_NAME)
                else:
                    self.assertEqual(first, record)

    def test_real_gateway_dispatch_boundary_drops_consumed_event(self):
        # Execute the actual core method AST without importing the full gateway.
        import ast
        import asyncio
        import logging
        import os
        import sys
        import types
        from pathlib import Path
        from types import SimpleNamespace as NS
        path = os.environ.get('TELESTICK_VERIFY_GATEWAY')
        if not path:
            self.skipTest('Set TELESTICK_VERIFY_GATEWAY to verify local core boundary')
        tree = ast.parse(Path(path).read_text())
        method = next(n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef)
                      and n.name == '_hm_pre_gateway_dispatch_hook')
        scope = {'logger': logging.getLogger(__name__)}
        module = ast.Module(body=[ast.ImportFrom(module='__future__', names=[ast.alias(name='annotations')], level=0), method], type_ignores=[])
        exec(compile(ast.fix_missing_locations(module), path, 'exec'), scope)
        ingress = types.ModuleType('gateway.session_ingress')
        ingress.executing_admission = NS(get=lambda: False)
        lifecycle = types.ModuleType('hermes_cli.lifecycle')
        async def invoke(*args, **kwargs):
            return [self.receive()]
        lifecycle.ainvoke_hook = invoke
        self.event.source.platform = NS(value='telegram')
        with patch.dict(sys.modules, {'gateway.session_ingress': ingress, 'hermes_cli.lifecycle': lifecycle}), patch('telestick_agent.tools._send', return_value={'ok': True}) as send:
            for _ in range(2):
                result = asyncio.run(scope['_hm_pre_gateway_dispatch_hook'](self.gateway, self.event, self.event.source))
                self.assertIsNone(result)
            send.assert_called_once()
