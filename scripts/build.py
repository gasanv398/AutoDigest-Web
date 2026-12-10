"""Build the AutoDigest GitHub Pages site from the editorial archive."""

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from shutil import copytree, rmtree
from tempfile import TemporaryDirectory
from urllib.parse import quote, urlsplit

from analysis_pages import write_analysis
from catalog import load_catalog
from exports import (
    DATA_INDEX, DATA_NEWS, FEED_LIMIT, data_route, issue_route, news_route,
    write_corpus, write_rss,
)
from site_output import RSS, SOCIAL_IMAGE, Site, esc, icon

ROOT = Path(__file__).resolve().parents[1]
DESCRIPTION = (
    'Ежедневное русскоязычное издание о новых моделях, инструментах '
    'и практических возможностях искусственного интеллекта.'
)
MONTHS = 'января февраля марта апреля мая июня июля августа сентября октября ноября декабря'.split()
COLORS = ['#98bb65', '#85b6c4', '#9d88c2', '#cb9978', '#b38b9e', '#9baf8c']
TOPIC_SLUGS = {
    'Модели ИИ': 'models',
    'Агенты': 'agents',
    'Программирование': 'programming',
    'Изображения': 'images',
    'Видео': 'video',
    '3D': '3d',
    'Звук': 'audio',
    'Робототехника': 'robotics',
    'Исследования': 'research-tools',
    'Инструменты': 'tools',
    'Безопасность и надёжность': 'safety',
    'Изображения, видео и звук': 'media',
    'Инструменты разработки': 'developer-tools',
    'Исследования и методы': 'research-methods',
    'Поиск и данные': 'search-and-data',
    'Приложения и сервисы': 'apps-and-services',
}


def date_label(value):
    year, month, day = value.split('-')
    return f'{int(day)} {MONTHS[int(month) - 1]} {year}'


def period(issue):
    start, end = issue['start'], issue['end']
    if start == end:
        return date_label(end)
    first = str(int(start[-2:])) if start[:7] == end[:7] else date_label(start)
    return f'{first}–{date_label(end)}'


def tags(article):
    section = article['section']
    if section == 'Изображения, видео и 3D':
        product = article['title'].split(' — ')[0]
        if product in {'VINO', 'L3G-World', 'MacSplat', 'Plan4D', 'NoPeWorld', 'LingBot-Map 2.0', 'Head Anything'}:
            return ['3D']
        if product in {'GameWM', 'Eye Contact Studio', 'Suno Visuals', 'HeyGen Avatar 6', 'Pika Enact', 'OpenMotion', 'MAGI-2', 'VibeVideoAgent', 'Kimo'}:
            return ['Видео']
        return ['Изображения']
    return {
        'Агенты и разработка': ['Программирование', 'Агенты'],
        'Агенты и помощники': ['Агенты'],
        'Модели': ['Модели ИИ'],
        'Голос и звук': ['Звук'],
        'Исследовательские инструменты': ['Исследования'],
        'Прикладные инструменты': ['Инструменты'],
    }.get(section, [section])


def topic_route(topic):
    slug = TOPIC_SLUGS.get(topic)
    if slug is None:
        slug = 'rubric-' + hashlib.sha256(topic.encode()).hexdigest()[:16]
    return f'topics/{slug}/'


def paragraphs(blocks):
    return ''.join(f'<p>{esc(block)}</p>' for block in blocks)


def topic_list(site, counts):
    return ''.join(
        f'<a class="topic" href="{site.path(topic_route(topic))}">'
        f'<i aria-hidden="true" style="--c:{COLORS[index % len(COLORS)]}"></i>'
        f'{esc(topic)}<small>{counts[topic]}</small></a>'
        for index, topic in enumerate(counts)
    )


def sidebar(site, counts):
    return (
        '<aside aria-label="Рубрики"><div class="asidehead"><h2>Рубрики</h2></div>'
        f'{topic_list(site, counts)}</aside>'
    )


def feed(site, ids, news, topics, heading='Лента новостей'):
    options = ''.join(f'<option>{esc(topic)}</option>' for topic in topics)
    rows = []
    for index, key in enumerate(ids):
        article = news[key]
        article_tags = tags(article)
        day = article['date']
        link = site.path(news_route(key))
        rows.append(f'''<article class="row" data-date="{day}" data-topics="{esc(json.dumps(article_tags, ensure_ascii=False))}" data-id="{key}">
  <a tabindex="-1" aria-hidden="true" href="{link}">
    <img loading="lazy" class="thumb" alt="" src="{site.path(f'art/thumb{index % 3}.webp')}">
  </a>
  <div>
    <div class="meta"><span>{esc(article_tags[0])}</span><time datetime="{day}">{date_label(day)}</time></div>
    <h3><a href="{link}">{esc(article['title'])}</a></h3>
    <p>{esc(' '.join(article['body']))}</p>
  </div>
</article>''')
    return f'''<section id="feed">
  <div class="feedhead">
    <h2>{heading}</h2>
    <button type="button" id="filters" aria-expanded="false" aria-controls="panel" hidden>{icon('filter')} Фильтры</button>
  </div>
  <div id="panel" hidden>
    <label>Рубрика<select id="topic"><option value="">Все рубрики</option>{options}</select></label>
    <label>Дата события с<input type="date" id="from"></label>
    <label>по<input type="date" id="to"></label>
    <button type="button" id="clear">Сбросить</button>
  </div>
  <p id="result" aria-live="polite" hidden></p>
  <div id="rows">{''.join(rows)}</div>
  <button type="button" id="more" hidden>Показать ещё</button>
</section>'''


def write_home(site, latest, issue, news, story_order, counts):
    label = period(issue)
    hero = f'''<section class="hero">
  <img class="heroart" src="{site.path('art/hero.webp')}" alt="">
  <div class="herocopy">
    <div class="edition"><span>Свежий выпуск</span> {label}</div>
    <h1>Что нового в ИИ</h1>
    <p>Ежедневные выпуски о моделях, инструментах и практических возможностях искусственного интеллекта. С проверкой фактов и ссылками на первоисточники.</p>
    <div class="actions">
      <a class="primary" href="{site.path(issue_route(latest))}">{icon('book')} Читать выпуск</a>
      <a class="secondary" href="{site.path('archive/')}">{icon('archive')} Архив</a>
      <a class="secondary" href="{site.path('about/#rss')}">{icon('rss')} Подписка по RSS</a>
    </div>
  </div>
</section>'''
    body = hero + f'<div class="columns">{feed(site, story_order, news, counts)}{sidebar(site, counts)}</div>'
    site.page('', 'Ежедневные новости и аналитика об ИИ', DESCRIPTION, body, active='Лента',
              schema={'@type': 'WebSite', 'name': 'AutoDigest'})


def write_topics(site, counts, news, story_order):
    description = 'Новости искусственного интеллекта по рубрикам. Модели, агенты, инструменты, исследования и другие темы.'
    site.page('topics/', 'Рубрики', description, f'''{site.crumbs('Рубрики')}
<h1>Рубрики</h1>
<p class="intro">Все темы новостного архива.</p>
<div class="topicgrid">{topic_list(site, counts)}</div>''', active='Рубрики',
              schema={'@type': 'CollectionPage', 'name': 'Рубрики'})
    for topic in counts:
        ids = [key for key in story_order if topic in tags(news[key])]
        description = f'Новости AutoDigest по теме «{topic}». Проверенные материалы о новинках ИИ со ссылками на первоисточники.'
        body = f'''{site.crumbs(topic, ('Рубрики', 'topics/'))}
<h1>{esc(topic)}</h1>
<p class="intro">Материалов в рубрике: {len(ids)}</p>
<div class="columns">{feed(site, ids, news, counts, 'Новости рубрики')}{sidebar(site, counts)}</div>'''
        site.page(topic_route(topic), topic, description, body, active='Рубрики',
                  schema={'@type': 'CollectionPage', 'name': topic})


def source_domains(article):
    hosts = {(urlsplit(url).hostname or '').lower().rstrip('.').removeprefix('www.')
             for url in article['links']}
    return {'github.com' if host == 'api.github.com' else host for host in hosts if host}


def write_sources(site, news, story_order):
    stories = defaultdict(list)
    for key in story_order:
        for host in source_domains(news[key]):
            stories[host].append(key)

    cards = []
    for host in sorted(stories, key=lambda host: (-len(stories[host]), host)):
        ids = stories[host]
        route = f'sources/{quote(host, safe="")}/'
        cards.append(f'<a class="topic" href="{site.path(route)}">{esc(host)}<small>{len(ids)}</small></a>')
        topics = sorted({topic for key in ids for topic in tags(news[key])})
        body = (site.crumbs(host, ('Источники', 'sources/')) + f'<h1>{esc(host)}</h1>'
                + f'<p class="intro">Новостей со ссылкой на этот источник: {len(ids)}</p>'
                + feed(site, ids, news, topics, 'Новости источника'))
        site.page(route, host, f'Новости AutoDigest со ссылками на {host}.', body,
                  active='Источники', schema={'@type': 'CollectionPage', 'name': host})

    description = ('Число рядом с сайтом показывает, сколько разных новостей ссылаются на него в разделе «Первоисточники». '
                   'Две ссылки на GitHub в одной новости считаются как одна новость для GitHub. '
                   'Если на GitHub ссылаются две разные новости, счётчик показывает две. '
                   'Новость со ссылками на два сайта входит в обе подборки.')
    body = (site.crumbs('Источники') + '<h1>Источники</h1>'
            + f'<p class="intro">{description}</p><div class="topicgrid">{"".join(cards)}</div>')
    site.page('sources/', 'Источники', description, body, active='Источники',
              schema={'@type': 'CollectionPage', 'name': 'Источники'})


def write_archive(site, issues, news, counts):
    entries = []
    for key, issue in issues.items():
        label = period(issue)
        title = f'Выпуск за {label}'
        count = len(issue['ids'])
        route = issue_route(key)
        description = f'{title}. Материалов о моделях и инструментах ИИ: {count}. Ссылки на первоисточники и заметка об охвате.'
        note = ''
        if issue['note']:
            note = f'<details><summary>Об охвате источников</summary><p>{esc(issue["note"])}</p></details>'
        formats = (
            f'<a href="{site.path(data_route(key, "json"))}" aria-label="JSON выпуска за {label}">JSON</a>'
            f'<a href="{site.path(data_route(key, "md"))}" aria-label="Markdown выпуска за {label}">Markdown</a>'
        )
        body = f'''{site.crumbs(label, ('Архив', 'archive/'))}
<div class="issuehead">
  <h1>{title}</h1>
  <p class="intro">Материалов в выпуске: {count}</p>
  {note}
  <div class="format-links">{formats}</div>
  {site.share(route, title)}
</div>
<div class="columns">{feed(site, issue['ids'], news, counts, 'Новости выпуска')}{sidebar(site, counts)}</div>'''
        site.page(route, title, description, body, active='Архив',
                  schema={'@type': 'CollectionPage', 'name': title})
        entries.append(f'''<article class="archivecard">
  <img loading="lazy" src="{site.path('art/hero.webp')}" alt="">
  <h2><a href="{site.path(route)}">{label}</a></h2>
  <p>Материалов в выпуске: {count}</p>
  <div class="format-links">{formats}</div>
</article>''')
    description = 'Все выпуски AutoDigest по датам. Новости ИИ, заметки об охвате и полные версии выпусков в JSON и Markdown.'
    site.page('archive/', 'Архив выпусков', description, f'''{site.crumbs('Архив')}
<h1>Архив выпусков</h1>
<p class="intro">Все выпуски с новостями о моделях, инструментах и практических возможностях ИИ.</p>
<section class="data-card" id="data">
  <h2>Данные архива</h2>
  <p>Выпусков: {len(issues)}. Уникальных новостей: {len(news)}. JSON и Markdown каждого выпуска содержат полные тексты, первоисточники и сведения об охвате.</p>
  <div class="format-links">
    <a href="{site.path(DATA_INDEX)}">Индекс выпусков JSON</a>
    <a href="{site.path(DATA_NEWS)}">Все уникальные новости JSON</a>
    <a href="{site.path('llms.txt')}">Описание для ИИ-агентов</a>
  </div>
</section>
<div class="archivegrid">{''.join(entries)}</div>''', active='Архив',
              schema={'@type': 'CollectionPage', 'name': 'Архив выпусков'})


def write_news(site, news, issues, story_issues, counts):
    aside = sidebar(site, counts)
    for key, article in news.items():
        title, day = article['title'], article['date']
        route = news_route(key)
        topic_links = ''.join(
            f'<a href="{site.path(topic_route(tag))}">{esc(tag)}</a>' for tag in tags(article)
        )
        sources = ''.join(
            f'<li><a href="{esc(url)}">{esc(urlsplit(url).netloc + urlsplit(url).path)}</a></li>'
            for url in article['links']
        )
        issue_links = ''.join(
            f'<li><a href="{site.path(issue_route(issue))}">Выпуск за {period(issues[issue])}</a></li>'
            for issue in story_issues[key]
        )
        body = f'''{site.crumbs('Новость', ('Архив', 'archive/'))}
<div class="columns">
  <article class="story">
    <div class="meta">{topic_links}<time datetime="{day}">{date_label(day)}</time></div>
    <h1>{esc(title)}</h1>
    {paragraphs(article['body'])}
    <h2>Доступность</h2>
    <p>{esc(article['availability'])}</p>
    {paragraphs(article['notes'])}
    <h2>Первоисточники</h2>
    <ul>{sources}</ul>
    <h2>Выпуски с этой новостью</h2>
    <ul>{issue_links}</ul>
    {site.share(route, title)}
  </article>
  {aside}
</div>'''
        summary = ' '.join(article['body'][0].split())
        if len(summary) > 250:
            summary = summary[:249].rsplit(' ', 1)[0] + '…'
        site.page(route, f'{title} — {date_label(day)}', summary, body, schema={
            '@type': 'NewsArticle',
            'headline': title,
            'image': site.absolute(SOCIAL_IMAGE),
            'mainEntityOfPage': site.absolute(route),
            'publisher': {'@type': 'Organization', 'name': 'AutoDigest', 'url': site.absolute()},
        })


def write_about(site):
    description = 'Как AutoDigest отбирает и проверяет новости об ИИ, какие есть ограничения охвата и как подписаться на RSS.'
    privacy = ''
    if site.analytics:
        privacy = '''<h2>Посещаемость</h2>
<p>Для сводной статистики просмотров и источников переходов сайт использует Cloudflare Web Analytics.</p>
<p><a href="https://developers.cloudflare.com/web-analytics/about/">Как Cloudflare обрабатывает данные Web Analytics</a>.</p>'''
    body = f'''{site.crumbs('О проекте')}
<article class="story longread prose">
  <h1>О проекте AutoDigest</h1>
  <p class="lead">{DESCRIPTION}</p>
  <h2>Что входит в выпуски</h2>
  <p>В центре внимания релизы, обновления, исследования и инструменты, которые дают новую практическую возможность. Ежедневные выпуски собирают проверенные новости. В <a href="{site.path('analysis/')}">аналитике</a> выходят тематические дайджесты, обзоры, сравнения и исследования.</p>
  <h2>Как проверяем новости</h2>
  <p>При подготовке карточки сверяем название, дату и заявленные возможности с первоисточниками. Карточка объясняет, что изменилось и кому это пригодится. Доступность, условия запуска и ограничения описываем отдельно и добавляем ссылки на материалы разработчиков или авторов исследований.</p>
  <h2>Охват источников</h2>
  <p>Выпуск охватывает проверенные материалы за указанный период. Ограничения доступа, частичный охват источников и другие известные пробелы отмечаем в выпуске. Дата на карточке относится к событию. Все выпуски и их полные текстовые версии доступны в <a href="{site.path('archive/')}">архиве</a>.</p>
  <h2 id="rss">Подписка по RSS</h2>
  <p>Скопируйте адрес RSS-ленты и добавьте его в приложение для чтения RSS. Новые карточки будут появляться в приложении автоматически. Лента содержит последние {FEED_LIMIT} новостей со ссылками на сайт.</p>
  <div class="format-links"><a href="{site.path(RSS)}">{icon('rss')} Открыть RSS-ленту</a></div>
  {site.share(RSS, 'RSS-лента AutoDigest')}
  {privacy}
</article>'''
    site.page('about/', 'О проекте', description, body, active='О проекте',
              schema={'@type': 'AboutPage', 'name': 'О проекте AutoDigest'})


def build():
    issues, news = load_catalog(ROOT / 'content')
    issues = dict(sorted(issues.items(), key=lambda entry: (entry[1]['end'], entry[1]['start']), reverse=True))
    latest = next(iter(issues))
    story_issues = {key: [] for key in news}
    for issue_id, issue in issues.items():
        for key in issue['ids']:
            story_issues[key].append(issue_id)
    story_order = sorted(news, key=lambda key: news[key]['date'], reverse=True)
    rss_order = [key for issue_id, issue in issues.items() for key in issue['ids'] if story_issues[key][-1] == issue_id]
    totals = Counter(topic for article in news.values() for topic in tags(article))
    topic_order = [*TOPIC_SLUGS, *sorted(totals.keys() - TOPIC_SLUGS.keys())]
    counts = {topic: totals[topic] for topic in topic_order if totals[topic]}

    with TemporaryDirectory(prefix='.dist-', dir=ROOT) as temporary:
        output = Path(temporary) / 'site'
        site = Site(output)
        copytree(ROOT / 'static', output)
        write_home(site, latest, issues[latest], news, story_order, counts)
        write_topics(site, counts, news, story_order)
        write_sources(site, news, story_order)
        write_archive(site, issues, news, counts)
        write_news(site, news, issues, story_issues, counts)
        write_about(site)
        write_analysis(site, ROOT / 'analysis', date_label)
        write_corpus(site, issues, news, story_issues, DESCRIPTION)
        write_rss(site, rss_order, news, DESCRIPTION)
        site.write_sitemap()
        search = {
            key: ' '.join([
                article['title'], *article['body'], article['availability'], *article['notes'], *tags(article),
            ])
            for key, article in news.items()
        }
        site.write('search.json', json.dumps(search, ensure_ascii=False))

        destination = ROOT / 'dist'
        if destination.exists():
            rmtree(destination)
        output.rename(destination)


if __name__ == '__main__':
    build()
