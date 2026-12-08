"""Generate discovery and subscription files from the same catalog as the pages."""

import re
from xml.etree import ElementTree as ET

from site_output import RSS

DATA_INDEX = 'data/index.json'
DATA_NEWS = 'data/news.json'
FEED_LIMIT = 50
DATE_DESCRIPTION = 'Поле date обозначает дату события. Начало и конец выпуска обозначают период отбора.'
COVERAGE_DESCRIPTION = 'Ограничения охвата источников указаны для каждого выпуска.'
ATOM_NS = 'http://www.w3.org/2005/Atom'


def issue_route(key):
    return f'issues/{key}/'


def news_route(key):
    return f'news/{key}/'


def data_route(key, extension):
    return f'data/issues/{key}.{extension}'


def write_rss(site, story_ids, news, description):
    root = ET.Element('rss', {'version': '2.0', 'xmlns:atom': ATOM_NS})
    channel = ET.SubElement(root, 'channel')
    for key, value in {
        'title': 'AutoDigest — новости ИИ',
        'link': site.absolute(),
        'description': description,
        'language': 'ru',
    }.items():
        ET.SubElement(channel, key).text = value
    ET.SubElement(channel, 'atom:link', {
        'href': site.absolute(RSS), 'rel': 'self', 'type': 'application/rss+xml',
    })
    for key in story_ids[:FEED_LIMIT]:
        article = news[key]
        item = ET.SubElement(channel, 'item')
        fields = {
            'title': article['title'],
            'link': site.absolute(news_route(key)),
            'description': article['body'][0],
            'category': article['section'],
        }
        for field, value in fields.items():
            ET.SubElement(item, field).text = value
        ET.SubElement(item, 'guid', isPermaLink='false').text = f'urn:autodigest:news:{key}'
    site.write_xml(RSS, root)


def markdown_text(text):
    return re.sub(r'([\\`*{}\[\]<>_#|])', r'\\\1', text)


def edition_markdown(edition):
    lines = [
        f"# AutoDigest · {edition['start']} — {edition['end']}",
        '',
        f"[Страница выпуска]({edition['url']})",
        '',
        DATE_DESCRIPTION,
        '',
        '## Охват источников',
        '',
        markdown_text(edition['note']) or 'Для этого выпуска ограничения не описаны.',
    ]
    for article in edition['news']:
        lines.extend([
            '',
            f"## {markdown_text(article['title'])}",
            '',
            f"{article['date']} · {markdown_text(article['section'])} · [Новость]({article['url']})",
            '',
            *(markdown_text(paragraph) + '\n' for paragraph in article['body']),
            f"**Доступность.** {markdown_text(article['availability'])}",
            '',
            *(markdown_text(paragraph) + '\n' for paragraph in article['notes']),
            '**Первоисточники**',
            '',
            *(f'- <{link}>' for link in article['links']),
        ])
    return '\n'.join(lines) + '\n'


def write_corpus(site, issues, news, story_issues, description):
    records = {
        key: {
            **article,
            'id': key,
            'url': site.absolute(news_route(key)),
            'issue_ids': story_issues[key],
        }
        for key, article in news.items()
    }
    edition_index = []
    for key, issue in issues.items():
        edition = {
            'schema_version': 1,
            'id': key,
            'start': issue['start'],
            'end': issue['end'],
            'note': issue['note'],
            'url': site.absolute(issue_route(key)),
            'news': [records[story_id] for story_id in issue['ids']],
        }
        site.write_json(data_route(key, 'json'), edition)
        site.write(data_route(key, 'md'), edition_markdown(edition))
        edition_index.append({
            **{field: edition[field] for field in ('id', 'start', 'end', 'url')},
            'news_count': len(edition['news']),
            'json_url': site.absolute(data_route(key, 'json')),
            'markdown_url': site.absolute(data_route(key, 'md')),
        })
    site.write_json(DATA_NEWS, {
        'schema_version': 1,
        'date_description': DATE_DESCRIPTION,
        'issue_index_url': site.absolute(DATA_INDEX),
        'unique_news_count': len(records),
        'news': list(records.values()),
    })
    site.write_json(DATA_INDEX, {
        'schema_version': 1,
        'description': description,
        'date_description': DATE_DESCRIPTION,
        'coverage_description': COVERAGE_DESCRIPTION,
        'start': min(issue['start'] for issue in issues.values()),
        'end': max(issue['end'] for issue in issues.values()),
        'unique_news_count': len(records),
        'issue_count': len(edition_index),
        'news_url': site.absolute(DATA_NEWS),
        'issues': edition_index,
    })
    latest = next(iter(issues))
    site.write('llms.txt', f'''# AutoDigest

> {description}

{DATE_DESCRIPTION} {COVERAGE_DESCRIPTION}
Новости имеют постоянные идентификаторы. При повторном упоминании одного материала в нескольких выпусках объединяйте записи по id.

## Архив и данные

- [Каталог выпусков]({site.absolute('archive/')}): все периоды и форматы.
- [Индекс выпусков JSON]({site.absolute(DATA_INDEX)}): периоды, количество материалов и ссылки на полные представления.
- [Все уникальные новости JSON]({site.absolute(DATA_NEWS)}): тексты, даты событий, доступность, ограничения и первоисточники.
- [Последний выпуск в Markdown]({site.absolute(data_route(latest, 'md'))}): тексты новостей и ограничения охвата выпуска.
- [Карта сайта XML]({site.absolute('sitemap.xml')}): HTML-страницы архива, новостей и рубрик.

## Издание

- [О проекте]({site.absolute('about/')}): отбор, проверка и ограничения.
- [Аналитика]({site.absolute('analysis/')}): обзоры, исследования и тематические материалы.
- [RSS]({site.absolute(RSS)}): последние новости для подписки.
''')
