#!/usr/bin/env python3
"""Read-only learning panel for a Work to Knowledge store.

  python3 scripts/panel.py CONFIG [--port 8765]

Serves on 127.0.0.1 only and never writes notes. On a remote machine, run it there
and forward the port from your laptop: ssh -N -L 8765:localhost:8765 HOST
"""
import argparse
import datetime
import functools
import http.server
import json
import re
import shutil
import subprocess
import threading
import time
import urllib.parse
import uuid
from pathlib import Path

PAGE = Path(__file__).resolve().parents[1] / 'assets' / 'panel.html'
DONE = {'done', 'closed', 'complete', 'completed', 'abandoned', 'cancelled'}
LINK = re.compile(r'\[([^\]]+)\]\(([^)\s]+)\)')
EVENT = re.compile(r'^- *([^|]+?) *\| *([^|]+?) *\| *([a-z][a-z ]*?) *: *(.+)$')
META = re.compile(r'^[A-Z][A-Za-z ]+: ')


def resolve(value, base):
    p = Path(value).expanduser()
    return (p if p.is_absolute() else Path(base) / p).resolve()


def field(lines, name):
    return next((l.split(':', 1)[1].strip() for l in lines if l.lower().startswith(name.lower() + ':')), None)


def concepts(store):
    """Concept file name -> (title, first sentence of its definition)."""
    out = {}
    for f in sorted((store / 'concepts').glob('*.md')):
        lines = f.read_text(encoding='utf-8').splitlines()
        title = next((l[2:].strip() for l in lines if l.startswith('# ')), f.stem)
        para = next((l.strip() for l in lines if l.strip() and not l.startswith(('#', '---')) and not META.match(l)), '')
        bold = re.match(r'\*\*(.+?)\*\*', para)
        out[f.name] = (title, bold.group(1) if bold else re.split(r'(?<=[.!?])\s', para, maxsplit=1)[0])
    return out


def journal(f, cs):
    lines = f.read_text(encoding='utf-8').splitlines()
    tid = field(lines, 'Task ID') or f.stem
    decisions, notes, days, pcs = [], [], [], []
    for l in lines:
        m = EVENT.match(l)
        if not m:
            continue
        _, ts, kind, text = m.groups()
        days.append(ts[:10])
        src = None
        if kind == 'learned' and '|' in text:
            text, src = (x.strip() for x in text.rsplit('|', 1))
            src = (LINK.findall(src) or [(None, src)])[0][1]
        linked = [cs.get(Path(urllib.parse.unquote(d)).name, (label, ''))[0] for label, d in LINK.findall(text) if 'concepts/' in d]
        text = LINK.sub(r'\1', re.sub(r'\s*\(\[[^\]]+\]\([^)]*concepts/[^)]*\)\)', '', text))
        if kind in ('decision', 'key decision'):
            decisions.append({'w': text, 'c': linked[0] if linked else None, 'dom': [], 'key': kind == 'key decision'})
        elif kind == 'learned':
            notes.append((text, src))
        elif kind == 'concept':
            pcs += [c for c in linked if c not in pcs]
    day = max(days) if days else datetime.date.fromtimestamp(f.stat().st_mtime).isoformat()
    return {'id': tid, 'n': tid, 'date': day, 'p': field(lines, 'Topic') or 'unsorted',
            'what': next((l[2:].strip() for l in lines if l.startswith('# ')), tid), 'why': field(lines, 'Why') or '', 'sum': field(lines, 'Summary') or '',
            'live': (field(lines, 'Status') or '').lower() not in DONE, 'd': decisions, 'pc': pcs, 'file': f.name,
            'notes': [w for w, _ in notes], 'retired': [],
            'nm': [{'ref': f'{tid}#{i + 1}', 'src': s, 'status': 'reported'} for i, (_, s) in enumerate(notes)]}


def case_ok(c):
    """Practice cases are optional JSON files in cases/. Skip any the page could not draw."""
    steps = c.get('steps') if isinstance(c, dict) else None
    if not isinstance(steps, list) or not 2 <= len(steps) <= 3 or not all(isinstance(c.get(k), str) for k in ('title', 'clue')):
        return False
    for s in steps:
        if not isinstance(s, dict):
            return False
        t, a = s.get('type'), s.get('answer')
        if not isinstance(s.get('q'), str) or not isinstance(s.get('why'), str):
            return False
        if t == 'number':
            ok = isinstance(a, (int, float))
        else:
            items = s.get('options' if t == 'choice' else 'code' if t == 'line' else None)
            ok = isinstance(items, list) and all(isinstance(x, str) for x in items) and a in range(len(items))
        if not ok:
            return False
    return True


def build(cfg):
    """The page's data, read from the store on every request."""
    store, cs = cfg['store'], concepts(cfg['store'])
    T = sorted((journal(f, cs) for f in (store / 'journals').glob('*.md')), key=lambda t: t['date'])
    for f in sorted((store / 'debriefs').glob('*.md'), key=lambda f: f.stat().st_mtime):
        j = field(f.read_text(encoding='utf-8').splitlines(), 'Journal') or ''
        dest = Path(urllib.parse.unquote((LINK.findall(j) or [('', j)])[0][1])).name
        for t in T:
            if t['file'] == dest:
                t['deb'] = f.name
    tax = cfg['taxonomy']
    P = dict(tax.get('P', {}))
    for t in T:
        P.setdefault(t['p'], {'k': 'Unsorted' if t['p'] == 'unsorted' else t['p'], 't': ''})
    ids = {t['id'] for t in T}
    K = []
    for f in sorted((store / 'cases').glob('*.json')):
        try:
            c = json.loads(f.read_text(encoding='utf-8'))
        except ValueError:
            continue
        if case_ok(c) and c.get('task') in ids:
            K.append({'date': next(t['date'] for t in T if t['id'] == c['task']), **c})
    used = {d['c'] for t in T for d in t['d'] if d['c']} | {c for t in T for c in t['pc']}
    return {'T': T, 'P': P, 'S': tax.get('S', {}), 'A': tax.get('A', {}), 'D': {}, 'K': K,
            'C': {title: d for title, d in cs.values() if d and title in used}, 'ask': cfg['ask'] is not None}


ROLE = """You answer questions inside a Work to Knowledge learning panel. The reader directs agents and uses the panel to learn from their work.
The notes are in {store}: journals/, debriefs/, concepts/ and sources/. Code you may read: {repos}. Read code with `git -C <repo> show <ref>:<path>`, `git -C <repo> grep`, `log` or `diff` only, and never chain commands.
You can only read. You cannot edit files, push or create tickets.
Before you say how something behaves, read the code or note it comes from. Say which parts you checked and which come only from a journal or debrief.
Answer in plain words, the answer first, in two to five short paragraphs."""


class Handler(http.server.BaseHTTPRequestHandler):
    cfg = None
    seen = 0
    asking = threading.Lock()
    session = {}

    def send(self, body, kind='application/json'):
        self.send_response(200)
        self.send_header('Content-Type', kind + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        """Refuse cross-site posts and DNS rebinding: the page must come from this server under a loopback name."""
        host = self.headers.get('Host', '')
        return host.rsplit(':', 1)[0] in ('localhost', '127.0.0.1') and self.headers.get('Origin') == 'http://' + host

    def record(self, entry):
        if self.cfg['usage_log']:
            entry['at'] = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
            with open(self.cfg['usage_log'], 'a', encoding='utf-8') as f:
                f.write(json.dumps(entry) + '\n')

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path in ('/', '/index.html'):
            return self.send(PAGE.read_bytes(), 'text/html')
        if u.path == '/trail-data.json':
            Handler.seen = time.time()
            return self.send(json.dumps(build(self.cfg)).encode())
        if u.path == '/alive':
            return self.send(str(int(time.time() - Handler.seen)).encode(), 'text/plain')
        if u.path == '/debrief':
            folder = self.cfg['store'] / 'debriefs'
            name = Path(urllib.parse.parse_qs(u.query).get('name', [''])[0]).name
            f = (folder / name).resolve()
            if name.endswith('.md') and f.parent == folder.resolve() and f.is_file():
                return self.send(f.read_bytes(), 'text/plain')
        self.send_error(404)

    def do_POST(self):
        if not self.local():
            return self.send_error(403)
        try:
            body = json.loads(self.rfile.read(min(int(self.headers.get('Content-Length', 0)), 8000)))
        except ValueError:
            return self.send_error(400)
        if self.path == '/log':
            self.record({str(k)[:20]: str(v)[:200] for k, v in list(body.items())[:4]})
            self.send_response(204)
            return self.end_headers()
        if self.path == '/ask' and self.cfg['ask']:
            return self.ask(str(body.get('q', '')).strip()[:2000], str(body.get('ctx', ''))[:3000])
        self.send_error(404)

    def ask(self, q, ctx):
        """Stream a read-only Claude Code answer. The first question of a day starts a conversation, later ones resume it."""
        if not q:
            return self.send_error(400)
        if not Handler.asking.acquire(blocking=False):
            return self.send_error(409)
        a, proc, answer = self.cfg['ask'], None, []
        try:
            day = datetime.date.today().isoformat()
            new = Handler.session.get('day') != day
            if new:
                Handler.session = {'day': day, 'id': str(uuid.uuid4())}
            repos = [str(Path(r).resolve()) for r in a['repos']]
            allow = ['Read', 'Grep', 'Glob'] + [f'Bash(git -C {r} {v}:*)' for r in repos for v in ('show', 'grep', 'log', 'diff')]
            store = str(self.cfg['store'])
            cmd = ['claude', '-p', (f'On screen now:\n{ctx}\n\n' if ctx else '') + f'Question: {q}', '--model', a['model'],
                   '--tools', 'Read,Grep,Glob,Bash', '--allowedTools', *allow, '--strict-mcp-config', '--setting-sources', '',
                   '--add-dir', store, *repos, '--append-system-prompt', ROLE.format(store=store, repos=', '.join(repos) or 'none'),
                   '--output-format', 'stream-json', '--verbose', '--include-partial-messages',
                   '--session-id' if new else '--resume', Handler.session['id']]
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()

            def out(t):
                self.wfile.write(t.encode())
                self.wfile.flush()
            proc = subprocess.Popen(cmd, cwd=store, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for line in proc.stdout:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                ev = d.get('event') or {}
                if d.get('type') == 'stream_event' and ev.get('type') == 'content_block_delta' and ev['delta'].get('type') == 'text_delta':
                    answer.append(ev['delta']['text'])
                    out(ev['delta']['text'])
                elif d.get('type') == 'stream_event' and ev.get('type') == 'content_block_start' and ev['content_block'].get('type') == 'text' and answer:
                    answer.append('\n\n')
                    out('\n\n')
                elif d.get('type') == 'assistant':
                    for blk in d.get('message', {}).get('content', []):
                        if blk.get('type') == 'tool_use':
                            i = blk.get('input', {})
                            what = i.get('file_path') or i.get('pattern') or i.get('command') or ''
                            out(f"\x01{blk.get('name')} {Path(what).name if blk.get('name') == 'Read' else what[:80]}\n")
                elif d.get('type') == 'result' and d.get('is_error') and not answer:
                    out('No answer: ' + str(d.get('result'))[:300])
            proc.wait()
            if not answer and proc.returncode:
                out('The answer stopped early. Try again.')
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            if proc and proc.poll() is None:
                proc.terminate()
            Handler.asking.release()
            self.record({'ev': 'ask', 'ctx': ctx, 'q': q, 'a': ''.join(answer)})

    def log_message(self, *args):
        pass


def load(path):
    path = Path(path).resolve()
    c = json.loads(path.read_text(encoding='utf-8'))
    p = c.get('panel') or {}
    tax = resolve(p['taxonomy'], path.parent) if p.get('taxonomy') else None
    ask = p.get('ask') or {}
    if ask.get('enabled') and not shutil.which('claude'):
        print('panel: ask is enabled but claude is not on PATH, so the chat box stays hidden')
    return {'store': resolve(c['store'], path.parent),
            'taxonomy': json.loads(tax.read_text(encoding='utf-8')) if tax else {},
            'usage_log': resolve(p['usage_log'], path.parent) if p.get('usage_log') else None,
            'ask': {'model': ask.get('model', 'sonnet'), 'repos': [str(resolve(r, path.parent)) for r in ask.get('repos', [])]}
            if ask.get('enabled') and shutil.which('claude') else None}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('config')
    ap.add_argument('--port', type=int, default=8765)
    args = ap.parse_args()
    Handler.cfg = load(args.config)
    if not (Handler.cfg['store'] / 'journals').is_dir():
        raise SystemExit(f"panel: no journals folder in {Handler.cfg['store']}")
    print(f'panel: http://127.0.0.1:{args.port}/')
    http.server.ThreadingHTTPServer(('127.0.0.1', args.port), Handler).serve_forever()


if __name__ == '__main__':
    main()
