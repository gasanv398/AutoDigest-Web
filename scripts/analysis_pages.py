"""Read editorial Markdown articles and publish them as static HTML."""

import json
import re
from shutil import copyfile
from urllib.parse import urlsplit

from catalog import read_date
from site_output import SOCIAL_IMAGE, esc

ARTICLE_SLUG = r'[a-z0-9]+(?:-[a-z0-9]+)*'
IMAGE_PATH = r'images/[A-Za-z0-9][A-Za-z0-9._-]*\.(?:png|jpe?g|webp|gif|avif)'
SECTION = 'Аналитика'
DESCRIPTION = (
    'Тематические дайджесты, сравнительные обзоры, практические исследования '
    'и объяснения возможностей искусственного интеллекта.'
)


def read_article(path):
    route = f'analysis/{path.parent.name}/'
    if not re.fullmatch(ARTICLE_SLUG, path.parent.name):
        raise ValueError(f'Invalid article directory: {path.parent}')
    marker, _, rest = path.read_text(encoding='utf-8').partition('\n')
    metadata, delimiter, markdown = rest.partition('\n---\n')
    if marker != '---' or not delimiter or not markdown.strip():
        raise ValueError(f'Expected JSON metadata between --- markers and Markdown in {path}')
    values = json.loads(metadata)
    if not isinstance(values, dict):
        raise ValueError(f'Expected an object with article metadata in {path}')
    for key in ('title', 'description', 'published'):
        if not isinstance(values.get(key), str) or not values[key].strip():
            raise ValueError(f'Expected {key} in {path}')
    read_date(values['published'])
    allowed = {'title', 'description', 'published', 'updated', 'image', 'author'}
    if values.keys() - allowed:
        raise ValueError(f'Unknown article fields in {path}: {sorted(values.keys() - allowed)}')
    for key in values.keys() & {'updated', 'image', 'author'}:
        if not isinstance(values[key], str) or not values[key].strip():
            raise ValueError(f'Expected a nonempty {key} in {path}')
    if 'updated' in values and read_date(values['updated']) < values['published']:
        raise ValueError(f'Article update precedes publication in {path}')
    return dict(values, route=route, source=path, markdown=markdown)


def article_content(site, article):
    from markdown_it import MarkdownIt

    source = article['source']
    route = article['route']

    def publish_image(value):
        if not re.fullmatch(IMAGE_PATH, value):
            raise ValueError(f'{source}: expected an image under images/, got {value!r}')
        image = source.parent / value
        if not image.is_file() or image.is_symlink() or image.parent.is_symlink():
            raise ValueError(f'{source}: cannot read image {value}')
        destination = site.output / route / value
        destination.parent.mkdir(parents=True, exist_ok=True)
        copyfile(image, destination)
        return route + value

    parser = MarkdownIt('commonmark', {'html': False}).enable('table')
    parser.renderer.rules['table_open'] = lambda *_: (
        '<div class="table-scroll" tabindex="0" role="region" aria-label="Таблица">'
        '<table>\n'
    )
    parser.renderer.rules['table_close'] = lambda *_: '</table></div>\n'
    environment = {}
    tokens = parser.parse(article['markdown'], environment)
    headings, used_ids = [], set()
    for index, token in enumerate(tokens):
        if token.type == 'heading_open':
            label = parser.renderer.renderInlineAsText(tokens[index + 1].children, parser.options, environment)
            label = label.strip()
            if token.tag == 'h1' or not label:
                raise ValueError(f'{source}: use nonempty section headings starting at ##')
            prefix = 'section-' + ('-'.join(re.findall(r'[^\W_]+', label.casefold())) or 'раздел')
            anchor, suffix = prefix, 1
            while anchor in used_ids:
                suffix += 1
                anchor = f'{prefix}-{suffix}'
            used_ids.add(anchor)
            token.attrSet('id', anchor)
            headings.append((anchor, label, token.tag))
        for child in token.children or ():
            if child.type == 'image':
                child.attrSet('src', site.path(publish_image(child.attrGet('src'))))
                child.attrSet('loading', 'lazy')
            if child.type == 'link_open':
                href = child.attrGet('href')
                url = urlsplit(href)
                if href.startswith('images/'):
                    child.attrSet('href', site.path(publish_image(href)))
                elif href.startswith('/') and not href.startswith('//'):
                    if any(part in {'.', '..'} for part in url.path.split('/')):
                        raise ValueError(f'{source}: invalid internal link {href!r}')
                    child.attrSet('href', site.path(href[1:]))
                elif not (href.startswith('#') or (url.scheme in {'http', 'https'} and url.hostname)):
                    raise ValueError(f'{source}: invalid article link {href!r}')
    toc = ''
    if headings:
        entries = ''.join(
            f'<li class="toc-{level}"><a href="#{esc(anchor)}">{esc(label)}</a></li>'
            for anchor, label, level in headings
        )
        toc = f'<nav class="toc" aria-label="Содержание статьи"><h2>Содержание</h2><ol>{entries}</ol></nav>'
    cover = publish_image(article['image']) if 'image' in article else SOCIAL_IMAGE
    return toc + parser.renderer.render(tokens, parser.options, environment), cover


def write_analysis(site, directory, date_label):
    articles = []
    for path in sorted(directory.glob('*/article.md')):
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError(f'Invalid article path: {path}')
        articles.append(read_article(path))
    cards = []
    for article in sorted(articles, key=lambda a: a['published'], reverse=True):
        title, description, route = (article[key] for key in ('title', 'description', 'route'))
        date = article['published']
        time = f'<time datetime="{date}">{date_label(date)}</time>'
        content, social_image = article_content(site, article)
        schema = {
            '@type': 'Article',
            'headline': title,
            'datePublished': date,
            'image': site.absolute(social_image),
            'mainEntityOfPage': site.absolute(route),
        }
        author = ''
        if 'author' in article:
            author = f'<span>{esc(article["author"])}</span>'
            schema['author'] = {'@type': 'Person', 'name': article['author']}
        updated = ''
        if 'updated' in article:
            day = article['updated']
            updated = f'<p class="updated">Обновлено <time datetime="{day}">{date_label(day)}</time></p>'
            schema['dateModified'] = day
        body = f'''{site.crumbs(title, (SECTION, 'analysis/'))}
<article class="story longread">
  <header class="article-header">
    <div class="meta">{time}{author}</div>
    <h1>{esc(title)}</h1>
    <p class="lead">{esc(description)}</p>
    {updated}
  </header>
  <div class="prose">{content}</div>
  {site.share(route, title)}
</article>'''
        site.page(route, title, description, body, active=SECTION, schema=schema, image=social_image)
        cards.append(f'''<article class="analysis-card">
  <div class="meta">{time}</div>
  <h2><a href="{site.path(route)}">{esc(title)}</a></h2>
  <p>{esc(description)}</p>
</article>''')
    listing = ''.join(cards) or f'''<p class="empty">
Аналитических материалов пока нет. Свежие новости доступны в <a href="{site.path('archive/')}">архиве выпусков</a>.
</p>'''
    site.page('analysis/', SECTION, DESCRIPTION, f'''{site.crumbs(SECTION)}
<h1>{SECTION}</h1>
<p class="intro">{DESCRIPTION}</p>
<div class="analysis-list">{listing}</div>''', active=SECTION, schema={'@type': 'CollectionPage', 'name': SECTION})
