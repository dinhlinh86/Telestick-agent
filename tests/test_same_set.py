import unittest
from telestick_agent.responses import choose_response


def sticker(emoji, name='A', uid='incoming'):
    return dict(emoji=emoji, set_name=name, file_id='file-'+uid, file_unique_id=uid)


class SameSet(unittest.TestCase):
    def test_broad_semantics(self):
        from telestick_agent.responses import RESPONSES, normalize
        self.assertGreaterEqual(len(RESPONSES), 200)
        self.assertGreaterEqual(len({t for v in RESPONSES.values() for t in v}), 40)
        for incoming, response in [('😭', '🫂'), ('👋', '👋'), ('😴', '🌙'), ('😘', '❤️'), ('🥳', '🎉'), ('👍', '💪')]:
            own = sticker(response, uid='reply')
            self.assertEqual(choose_response(sticker(incoming), {'own': own}), own)
        self.assertEqual(normalize('👩🏽‍💻'), '👩‍💻')

    def test_only_incoming_set_and_missing_target_echo(self):
        inbound = sticker('❤️')
        other = sticker('😽', 'STJCKERS_11_CaleGerdali', 'other')
        self.assertEqual(choose_response(inbound, {'other': other}), inbound)
        own = sticker('😽', 'A', 'own')
        self.assertEqual(choose_response(inbound, {'other': other, 'own': own}), own)
        inbound['set_name'] = None
        self.assertEqual(choose_response(inbound, {'other': other}), inbound)
