"""Integration checks for the published site and the existing edition format."""

import hashlib
import json
import os
import subprocess
import sys
import unittest
from collections import Counter
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import urlopen
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SITE = 'https://gasanv398.github.io/AutoDigest-Web/'
BASE = urlsplit(SITE).path
ENV = {
    **os.environ,
    'SITE_URL': SITE,
    'SITE_BASE_PATH': BASE.rstrip('/'),
    'GOOGLE_SITE_VERIFICATION': '',
    'YANDEX_SITE_VERIFICATION': '',
    'CLOUDFLARE_WEB_ANALYTICS_TOKEN': '',
}


class Page(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.links, self.resources, self.canonicals, self.ids = [], [], [], set()
        self.meta = {}
        self.headings = Counter()
        self.title = ''
        self.in_title = False
        self.feed_rows = []
        self.feed(source)

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if 'id' in attrs:
            if attrs['id'] in self.ids:
                raise ValueError(f'Duplicate HTML ID: {attrs["id"]}')
            self.ids.add(attrs['id'])
        if tag in {'h1', 'h2', 'h3'}:
            self.headings[tag] += 1
        if tag == 'title':
            self.in_title = True
        if tag == 'meta':
            self.meta[attrs.get('name', attrs.get('property'))] = attrs.get('content')
        if tag == 'a' and 'href' in attrs:
            self.links.append(attrs['href'])
        if tag == 'link':
            (self.canonicals if attrs['rel'] == 'canonical' else self.resources).append(attrs['href'])
        if 'src' in attrs:
            self.resources.append(attrs['src'])
        if tag == 'article' and 'data-id' in attrs:
            self.feed_rows.append(attrs['data-id'])

    def handle_endtag(self, tag):
        if tag == 'title':
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def build(repo, **env):
    return subprocess.run(
        [sys.executable, 'scripts/build.py'], cwd=repo, env={**ENV, **env},
        capture_output=True, text=True, check=False,
    )


def json_file(path):
    return json.loads(path.read_text(encoding='utf-8'))


def snapshot(directory):
    return {
        str(path.relative_to(directory)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in directory.rglob('*') if path.is_file()
    }


class Publication(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)
        self.repo = self.work / 'repo'
        for directory in ('scripts', 'content', 'static', 'analysis'):
            if (ROOT / directory).exists():
                copytree(ROOT / directory, self.repo / directory)
        self.dist = self.repo / 'dist'
        self.assert_build()

    def assert_build(self, **env):
        result = build(self.repo, **env)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_source_counts_use_only_card_links(self):
        story = {
            'id': '1234567890abcdef', 'title': 'Тест источников', 'date': '2099-12-01',
            'section': 'Инструменты', 'availability': 'Открытый доступ', 'notes': [],
            'body': ['См. также https://mentioned.example/ в тексте.'],
            'links': ['https://cited.example/release', 'https://www.cited.example/docs',
                      'https://second.example/details'],
        }
        for day, entries in [('01', [story]), ('02', [{'ref': story['id']}])]:
            date = f'2099-12-{day}'
            issue = dict(start=date, end=date, note='', news=entries)
            (self.repo / 'content' / f'{date}_{date}.json').write_text(json.dumps(issue))
        self.assert_build()
        directory = self.dist / 'sources'
        index = (directory / 'index.html').read_text()
        for host in ('cited.example', 'second.example'):
            self.assertIn(f'{host}<small>1</small>', index)
            self.assertEqual(Page((directory / host / 'index.html').read_text()).feed_rows, [story['id']])
        self.assertNotIn('mentioned.example', index)
        self.assertFalse((directory / 'mentioned.example').exists())

    def test_archive_through_http(self):
        copied = self.work / 'http' / BASE.strip('/')
        copytree(self.dist, copied)

        def handler(*args, **kwargs):
            return QuietHandler(*args, directory=copied.parent, **kwargs)

        server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
        runner = Thread(target=server.serve_forever)
        runner.start()
        self.addCleanup(server.server_close)
        self.addCleanup(runner.join)
        self.addCleanup(server.shutdown)
        local = f'http://127.0.0.1:{server.server_port}'

        def get(url):
            parts = urlsplit(url)
            with urlopen(local + parts.path, timeout=5) as response:
                self.assertEqual(response.status, 200, url)
                return response.read()

        index = json.loads(get(SITE + 'data/index.json'))
        unique = json.loads(get(index['news_url']))
        stories = {record['id']: record for record in unique['news']}
        self.assertEqual(len(stories), len(unique['news']))
        self.assertEqual(len(stories), index['unique_news_count'])
        self.assertEqual(set(stories), {p.name for p in (self.dist / 'news').iterdir()})
        published_issues = {path.stem: json_file(path) for path in (self.repo / 'content').glob('*.json')}
        self.assertEqual(index['issue_count'], len(published_issues))
        self.assertEqual({issue['id'] for issue in index['issues']}, published_issues.keys())

        for issue in index['issues']:
            key = issue['id']
            edition = json.loads(get(issue['json_url']))
            reference = published_issues[key]
            self.assertEqual(edition['note'], reference['note'])
            self.assertEqual((edition['start'], edition['end']), (reference['start'], reference['end']))
            self.assertEqual(issue['news_count'], len(edition['news']))
            issue_ids = [record['id'] for record in edition['news']]
            self.assertEqual(Page(get(issue['url']).decode()).feed_rows, issue_ids)
            self.assertEqual(len(issue_ids), len(set(issue_ids)))
            for record in edition['news']:
                self.assertEqual(record, stories[record['id']])
                self.assertIn(key, record['issue_ids'])
            markdown = get(issue['markdown_url']).decode()
            self.assertIn('Охват источников', markdown)
            self.assertIn(edition['url'], markdown)
            # Compare the public fields against the original file, including references.
            originals = [
                [record['ref']] if set(record) == {'ref'} else [
                    record[field] for field in ('title', 'section', 'date', 'body', 'availability', 'notes', 'links')
                ]
                for record in reference['news']
            ]
            public = [
                [record[field] for field in ('title', 'section', 'date', 'body', 'availability', 'notes', 'links')]
                for record in edition['news']
            ]
            for record in originals:
                if len(record) == 1:
                    self.assertIn(record[0], issue_ids)
                else:
                    self.assertIn(record, public)

        sitemap = ET.fromstring(get(SITE + 'sitemap.xml'))
        urls = [node.text for node in sitemap.findall('{*}url/{*}loc')]
        self.assertEqual(len(urls), len(set(urls)))
        generated = {
            SITE + path.parent.relative_to(self.dist).as_posix() + '/'
            if path.parent != self.dist else SITE
            for path in self.dist.rglob('index.html')
        }
        self.assertEqual(set(urls), generated)
        pages = {url: Page(get(url).decode()) for url in urls}
        self.assertEqual(len(pages), len({page.title for page in pages.values()}))
        self.assertEqual(len(pages), len({page.meta['description'] for page in pages.values()}))
        self.assertEqual(set(pages[SITE].feed_rows), stories.keys())

        discovered, resources = set(), set()
        pending = [SITE]
        while pending:
            url = pending.pop()
            if url in discovered:
                continue
            page = pages[url]
            discovered.add(url)
            self.assertEqual(page.canonicals, [url])
            self.assertEqual(page.meta['og:url'], url)
            self.assertEqual(page.headings['h1'], 1)
            self.assertTrue(page.title and page.meta['description'])
            self.assertTrue(page.meta['og:title'] and page.meta['og:description'])
            for path in [*page.links, *page.resources, page.meta['og:image']]:
                target = urlsplit(urljoin(url, path))
                if target.netloc != urlsplit(SITE).netloc:
                    continue
                self.assertTrue(target.path.startswith(BASE), target.geturl())
                plain = target._replace(query='', fragment='').geturl()
                if plain in pages:
                    if target.fragment:
                        self.assertIn(unquote(target.fragment), pages[plain].ids, target.geturl())
                    pending.append(plain)
                else:
                    resources.add(plain)
        self.assertEqual(discovered, pages.keys())
        for resource in sorted(resources):
            self.assertTrue(get(resource), resource)
        self.assertIn(SITE + 'data/index.json', get(SITE + 'llms.txt').decode())
        feed = ET.fromstring(get(SITE + 'rss.xml'))
        items = feed.findall('channel/item')
        self.assertEqual(len(items), min(50, len(stories)))
        self.assertEqual(len(items), len({item.findtext('guid') for item in items}))
        for item in items:
            key = item.findtext('guid').removeprefix('urn:autodigest:news:')
            self.assertEqual(item.findtext('link'), stories[key]['url'])

    def test_edition_with_old_format_and_reference(self):
        old_catalog = json_file(self.dist / 'data/news.json')
        key = old_catalog['news'][0]['id']
        before = snapshot(self.dist)
        self.assert_build()
        self.assertEqual(before, snapshot(self.dist))
        edition = {
            'start': '2099-12-07', 'end': '2099-12-07', 'note': 'Неполный охват.',
            'news': [{
                'title': 'Проверка формата выпуска & XML', 'section': 'Новая рубрика',
                'date': '2026-09-10', 'body': ['Абзац <проверки> & пример.', 'Ещё один абзац.'],
                'notes': ['Условия проверки.'], 'availability': 'Тестовый пример.',
                'links': ['https://example.com/?a=1&b=2'],
            }, {'ref': key}, {'ref': key}],
        }
        path = self.repo / 'content' / '2099-12-07_2099-12-07.json'
        path.write_text(json.dumps(edition, ensure_ascii=False), encoding='utf-8')
        self.assert_build()
        current = json_file(self.dist / 'data/news.json')
        self.assertEqual(current['unique_news_count'], old_catalog['unique_news_count'] + 1)
        self.assertEqual(
            {item['id'] for item in old_catalog['news']} - {item['id'] for item in current['news']}, set(),
        )
        index = json_file(self.dist / 'data/index.json')
        self.assertEqual(index['issues'][0]['news_count'], 2)
        reference = json_file(self.dist / 'data/issues' / path.name)
        item = reference['news'][0]
        self.assertEqual(reference['news'][1]['id'], key)
        self.assertEqual(item['body'], edition['news'][0]['body'])
        rss = ET.parse(self.dist / 'rss.xml')
        self.assertEqual(rss.findtext('channel/item/guid'), f'urn:autodigest:news:{item["id"]}')
        self.assertEqual(rss.findtext('channel/item/description'), item['body'][0])
        sitemap = (self.dist / 'sitemap.xml').read_text(encoding='utf-8')
        self.assertIn(index['issues'][0]['url'], sitemap)
        self.assertIn(item['url'], sitemap)
        markdown = (self.dist / 'data/issues' / path.with_suffix('.md').name).read_text(encoding='utf-8')
        self.assertIn(item['title'], markdown)

        after = snapshot(self.dist)
        self.assert_build()
        self.assertEqual(after, snapshot(self.dist))
        edition['news'][0]['id'] = key
        path.write_text(json.dumps(edition), encoding='utf-8')
        result = build(self.repo)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Conflicting records', result.stderr)
        self.assertEqual(after, snapshot(self.dist))
        edition['news'][0]['id'] = 'incorrect'
        path.write_text(json.dumps(edition), encoding='utf-8')
        self.assertIn('Invalid story ID', build(self.repo).stderr)
        edition['news'][0].pop('id')
        edition['news'][0]['body'] = 'Строка вместо списка'
        path.write_text(json.dumps(edition), encoding='utf-8')
        self.assertIn('Expected an array', build(self.repo).stderr)
        self.assertEqual(after, snapshot(self.dist))

    def test_analysis_and_owner_configuration(self):
        article = self.repo / 'analysis' / 'fixture-only'
        (article / 'images').mkdir(parents=True)
        (article / 'images' / 'cover.webp').write_bytes((ROOT / 'static/art/hero.webp').read_bytes())
        metadata = {
            'title': 'Проверка ‹аналитики›', 'description': 'Проверка разметки.',
            'published': '2026-12-07', 'updated': '2026-12-08',
            'image': 'images/cover.webp',
        }
        (article / 'article.md').write_text(f'''---
{json.dumps(metadata, ensure_ascii=False)}
---
## Проверка

[Первоисточник](https://example.com/) · [Архив](/archive/)

| Возможность | Значение |
| --- | --- |
| Пример | 1 |

### Выводы

- Пункт списка.

![Обложка](images/cover.webp)

## Проверка

<script>void(0)</script>
''', encoding='utf-8')
        self.assert_build(
            GOOGLE_SITE_VERIFICATION='fixture-google',
            YANDEX_SITE_VERIFICATION='fixture-yandex',
            CLOUDFLARE_WEB_ANALYTICS_TOKEN='0' * 32,
        )
        route = 'analysis/fixture-only/'
        html = (self.dist / route / 'index.html').read_text(encoding='utf-8')
        page = Page(html)
        self.assertIn('section-проверка', page.ids)
        self.assertIn('section-проверка-2', page.ids)
        self.assertIn('#section-выводы', page.links)
        self.assertIn(f'{BASE}archive/', page.links)
        self.assertIn(f'{BASE}{route}images/cover.webp', page.resources)
        self.assertIn('<table>', html)
        self.assertIn('<ul>', html)
        self.assertNotIn('<script>void(0)</script>', html)
        self.assertTrue((self.dist / route / 'images/cover.webp').is_file())
        self.assertIn(SITE + route, (self.dist / 'sitemap.xml').read_text(encoding='utf-8'))
        home = Page((self.dist / 'index.html').read_text(encoding='utf-8'))
        self.assertEqual(home.meta['google-site-verification'], 'fixture-google')
        self.assertEqual(home.meta['yandex-verification'], 'fixture-yandex')
        self.assertIn('https://static.cloudflareinsights.com/beacon.min.js', home.resources)
        self.assert_build()
        home = Page((self.dist / 'index.html').read_text(encoding='utf-8'))
        self.assertNotIn('google-site-verification', home.meta)
        self.assertNotIn('yandex-verification', home.meta)
        self.assertNotIn('https://static.cloudflareinsights.com/beacon.min.js', home.resources)
        result = build(self.repo, CLOUDFLARE_WEB_ANALYTICS_TOKEN='invalid')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Ignoring invalid CLOUDFLARE_WEB_ANALYTICS_TOKEN', result.stderr)
        home = Page((self.dist / 'index.html').read_text(encoding='utf-8'))
        self.assertNotIn('https://static.cloudflareinsights.com/beacon.min.js', home.resources)


if __name__ == '__main__':
    unittest.main()
