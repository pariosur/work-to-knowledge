"""The panel reads a synthetic store into the page's data and refuses cross-site posts."""
import importlib.util
import json
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import http.server

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('panel', ROOT / 'scripts/panel.py')
panel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(panel)

JOURNAL = """# Pricing page test
Task ID: pricing-test
Status: done
Topic: conversion
Summary: Show the plans before visitors leave
Why: Visitors leave before seeing the plans.
Next: none

## Events
- e1 | 2026-01-05T10:00:00Z | key decision: Show annual price first ([Default effect](../concepts/default-effect.md))
- e2 | 2026-01-06T09:00:00Z | learned: Most visitors arrive on mobile | [analytics export](https://example.com/report)
- e3 | 2026-01-06T11:00:00Z | evidence: test reached its sample size
- e4 | 2026-01-06T12:00:00Z | concept: visitors kept the preselected plan ([Default effect](../concepts/default-effect.md))
"""


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        store = base / 'notes'
        for d in ('journals', 'debriefs', 'concepts', 'cases'):
            (store / d).mkdir(parents=True)
        (store / 'journals/pricing-test.md').write_text(JOURNAL)
        (store / 'concepts/default-effect.md').write_text('# Default effect\nConcept ID: default-effect\nAliases: defaults\n\nPeople tend to keep the preselected option. More text.\n')
        (store / 'debriefs/abc.md').write_text('# Lesson\nEpisode ID: abc\nJournal: [Task](../journals/pricing-test.md)\n')
        case = {'task': 'pricing-test', 'title': 'Annual first', 'clue': 'A pricing page.', 'steps': [
            {'type': 'choice', 'q': 'Which?', 'options': ['a', 'b'], 'answer': 1, 'why': 'b'},
            {'type': 'number', 'q': 'How many?', 'answer': 3, 'why': 'three'}]}
        (store / 'cases/pricing-test.json').write_text(json.dumps(case))
        (store / 'cases/broken.json').write_text(json.dumps({**case, 'steps': case['steps'][:1]}))
        (base / 'tax.json').write_text(json.dumps({'P': {'conversion': {'k': 'Conversion', 't': 'More visitors buy.'}}}))
        self.config = base / 'config.json'
        self.config.write_text(json.dumps({'version': 1, 'enabled': True, 'store': './notes', 'panel': {'taxonomy': 'tax.json'}}))

    def tearDown(self):
        self.tmp.cleanup()

    def test_store_becomes_page_data(self):
        d = panel.build(panel.load(self.config))
        t, = d['T']
        self.assertEqual((t['id'], t['what'], t['p'], t['date'], t['live']), ('pricing-test', 'Pricing page test', 'conversion', '2026-01-06', False))
        self.assertEqual(t['d'], [{'w': 'Show annual price first', 'c': 'Default effect', 'dom': [], 'key': True}])
        self.assertEqual(t['notes'], ['Most visitors arrive on mobile'])
        self.assertEqual(t['pc'], ['Default effect'])
        self.assertEqual(t['sum'], 'Show the plans before visitors leave')
        self.assertEqual(t['nm'][0]['src'], 'https://example.com/report')
        self.assertEqual(t['deb'], 'abc.md')
        self.assertEqual(d['C'], {'Default effect': 'People tend to keep the preselected option.'})
        self.assertEqual(d['P']['conversion']['k'], 'Conversion')
        self.assertEqual([c['title'] for c in d['K']], ['Annual first'])
        self.assertFalse(d['ask'])

    def test_posts_need_a_loopback_origin(self):
        panel.Handler.cfg = panel.load(self.config)
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), panel.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        port = server.server_address[1]

        def post(origin, host=f'127.0.0.1:{port}'):
            req = urllib.request.Request(f'http://127.0.0.1:{port}/log', b'{"ev":"x"}', {'Origin': origin, 'Host': host})
            try:
                return urllib.request.urlopen(req).status
            except urllib.error.HTTPError as e:
                return e.code
        try:
            self.assertEqual(post(f'http://127.0.0.1:{port}'), 204)
            self.assertEqual(post(f'http://localhost:{port}', f'localhost:{port}'), 204)
            self.assertEqual(post('https://evil.example'), 403)
            self.assertEqual(post(f'http://evil.example:{port}', f'evil.example:{port}'), 403)
            with urllib.request.urlopen(f'http://127.0.0.1:{port}/debrief?name=../journals/pricing-test.md') as r:
                self.fail('served a file outside debriefs')
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 404)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    unittest.main()
