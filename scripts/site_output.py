"""Write static pages with consistent deployment URLs and metadata."""

import html
import json
import os
import re
import sys
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

DEFAULT_URL = 'https://gasanv398.github.io/AutoDigest-Web'
SOCIAL_IMAGE = 'art/social.jpg'
RSS = 'rss.xml'
SITEMAP_NS = 'http://www.sitemaps.org/schemas/sitemap/0.9'

esc = html.escape


def env_value(name, pattern):
    value = os.environ.get(name, '').strip()
    if value and not re.fullmatch(pattern, value):
        print(f'Ignoring invalid {name}', file=sys.stderr)
        return ''
    return value


def validate_base_path(path):
    if path and (
        not re.fullmatch(r'(?:/[A-Za-z0-9._~-]+)+', path)
        or any(part in {'.', '..'} for part in path.split('/'))
    ):
        raise ValueError(f'Invalid site path: {path!r}')
    return path


def meta(name, value, attribute='name'):
    return f'<meta {attribute}="{name}" content="{esc(value)}">'


def brand():
    return '<span class="logo" aria-hidden="true"><i></i><i></i><i></i></span><b>AutoDigest</b>'


def icon(name):
    paths = {
        'search': '<circle cx="10" cy="10" r="6"/><path d="m15 15 5 5"/>',
        'filter': '<path d="M3 7h18M3 17h18"/><circle cx="9" cy="7" r="2.5"/><circle cx="15" cy="17" r="2.5"/>',
        'archive': '<path d="M4 8h16v12H4zM3 4h18v4H3zM9 12h6"/>',
        'book': '<path d="M4 4c4-1 6 0 8 2 2-2 4-3 8-2v14c-4-1-6 0-8 2-2-2-4-3-8-2zM12 6v14"/>',
        'rss': '<circle cx="5" cy="19" r="1.5"/><path d="M4 11a9 9 0 0 1 9 9M4 4a16 16 0 0 1 16 16"/>',
    }
    return (
        '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{paths[name]}</svg>'
    )


class Site:
    def __init__(self, output):
        self.output = output
        self.pages = set()
        configured_url = os.environ.get('SITE_URL', '').rstrip('/')
        self.url = configured_url or DEFAULT_URL
        url = urlsplit(self.url)
        if (
            url.scheme not in {'http', 'https'}
            or not url.hostname
            or url.username
            or url.password
            or url.query
            or url.fragment
            or any(character.isspace() for character in self.url)
        ):
            raise ValueError('SITE_URL must be an absolute site URL')
        public_path = validate_base_path(url.path)
        self.base_path = validate_base_path(
            os.environ.get('SITE_BASE_PATH', public_path if configured_url else '').rstrip('/')
        )
        if configured_url and public_path != self.base_path:
            raise ValueError('SITE_URL and SITE_BASE_PATH specify different paths')
        self.google = env_value('GOOGLE_SITE_VERIFICATION', r'[A-Za-z0-9_-]{1,200}')
        self.yandex = env_value('YANDEX_SITE_VERIFICATION', r'[A-Za-z0-9_-]{1,200}')
        self.analytics = env_value('CLOUDFLARE_WEB_ANALYTICS_TOKEN', r'[a-fA-F0-9]{32}')

    def path(self, route=''):
        return f'{self.base_path}/{route}'

    def absolute(self, route=''):
        return f'{self.url}/{route}'

    def write(self, route, content):
        path = self.output / route
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')

    def write_json(self, route, value):
        self.write(route, json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n')

    def write_xml(self, route, root):
        ET.indent(root, space='  ')
        self.write(route, ET.tostring(root, encoding='unicode', xml_declaration=True) + '\n')

    def write_sitemap(self):
        root = ET.Element('urlset', xmlns=SITEMAP_NS)
        for route in sorted(self.pages):
            ET.SubElement(ET.SubElement(root, 'url'), 'loc').text = self.absolute(route)
        self.write_xml('sitemap.xml', root)

    def crumbs(self, label, parent=None):
        links = f'<li><a href="{self.path()}">Главная</a></li>'
        if parent:
            title, route = parent
            links += f'<li><a href="{self.path(route)}">{esc(title)}</a></li>'
        return (
            f'<nav class="crumb" aria-label="Хлебные крошки"><ol>{links}'
            f'<li aria-current="page">{esc(label)}</li></ol></nav>'
        )

    def share(self, route, label):
        url = esc(self.absolute(route))
        return f'''<div class="share" data-share>
  <a class="permalink" href="{url}">Постоянная ссылка</a>
  <button type="button" data-copy hidden>Копировать ссылку</button>
  <button type="button" data-native-share data-title="{esc(label)}" hidden>Поделиться</button>
  <input type="text" data-share-url value="{url}" aria-label="Адрес ссылки" readonly hidden>
  <p class="share-status" aria-live="polite"></p>
</div>'''

    def page(self, route, title, description, body, *, active='', schema=None, image=SOCIAL_IMAGE):
        if route in self.pages:
            raise ValueError(f'Duplicate page route: {route}')
        self.pages.add(route)
        url = self.absolute(route)
        title = f'{title} · AutoDigest'
        structured = ''
        if schema:
            record = {
                '@context': 'https://schema.org',
                'url': url,
                'inLanguage': 'ru',
                'description': description,
                **schema,
            }
            data = json.dumps(record, ensure_ascii=False).replace('<', '\\u003c')
            structured = f'<script type="application/ld+json">{data}</script>'
        social = {
            'og:type': 'article' if schema and schema['@type'] in {'Article', 'NewsArticle'} else 'website',
            'og:site_name': 'AutoDigest',
            'og:locale': 'ru_RU',
            'og:title': title,
            'og:description': description,
            'og:url': url,
            'og:image': self.absolute(image),
        }
        if image == SOCIAL_IMAGE:
            social.update({'og:image:width': '1320', 'og:image:height': '850', 'og:image:alt': 'Иллюстрация AutoDigest'})
        social_tags = '\n'.join(meta(key, value, 'property') for key, value in social.items())
        verification = ''
        if not route:
            verification = '\n'.join(meta(name, value) for name, value in (
                ('google-site-verification', self.google), ('yandex-verification', self.yandex),
            ) if value)
        analytics = ''
        if self.analytics:
            beacon = esc(json.dumps({'token': self.analytics}))
            analytics = (
                '<script defer src="https://static.cloudflareinsights.com/beacon.min.js" '
                f'data-cf-beacon="{beacon}"></script>'
            )
        nav = []
        for label, destination in (
            ('Лента', '#feed'), ('Рубрики', 'topics/'), ('Источники', 'sources/'), ('Архив', 'archive/'),
            ('Аналитика', 'analysis/'), ('О проекте', 'about/'),
        ):
            current = ' class="current"' if label == active else ''
            if route == destination or (not route and destination == '#feed'):
                current += ' aria-current="page"'
            nav.append(f'<a{current} href="{self.path(destination)}">{label}</a>')
        self.write(route + 'index.html', f'''<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="theme-color" content="#172720">
  <title>{esc(title)}</title>
  {meta('description', description)}
  <link rel="canonical" href="{esc(url)}">
  <link rel="alternate" type="application/rss+xml" title="AutoDigest — новости ИИ" href="{self.path(RSS)}">
  {social_tags}
  {meta('twitter:card', 'summary_large_image')}
  {verification}
  {structured}
  <link rel="stylesheet" href="{self.path('style.css')}">
  <script defer src="{self.path('site.js')}"></script>
</head>
<body>
  <a class="skip" href="#main">К содержанию</a>
  <header><div class="top wrap">
    <a class="brand" href="{self.path()}">{brand()}</a>
    <nav class="main-nav" aria-label="Основное меню">{''.join(nav)}</nav>
    <form class="search" action="{self.path()}" role="search" hidden>
      {icon('search')}<input type="search" name="q" aria-label="Поиск по новостям" placeholder="Поиск новостей">
    </form>
  </div></header>
  <main class="wrap" id="main">{body}</main>
  <footer><div class="wrap">
    <a class="brand" href="{self.path()}">{brand()}</a>
    <span>Новости и аналитика об искусственном интеллекте</span>
    <a href="{self.path('archive/')}">Архив выпусков</a>
    <a href="{self.path('about/#rss')}">Подписка по RSS</a>
    <a href="{self.path('archive/#data')}">Данные архива</a>
  </div></footer>
  {analytics}
</body>
</html>
''')
