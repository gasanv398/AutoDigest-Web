"""Read verified editions and resolve stable story IDs across the archive."""
import hashlib
import json
import re
import unicodedata
from datetime import date
from urllib.parse import urlsplit

STORY_ID = re.compile('[0-9a-f]{16}')
INVALID_XML_TEXT = re.compile(r'[^\x09\x0A\x0D\x20-\uD7FF\uE000-\uFFFD\U00010000-\U0010FFFF]')


def normalize(text):
    return ' '.join(re.findall(r'\w+', unicodedata.normalize('NFKC', text).casefold()))


def read_date(value):
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError(f'Invalid ISO date {value!r}')
    return value


def require_strings(values, required=True):
    if not isinstance(values, list) or (required and not values) or any(
        not isinstance(v, str) or not v.strip() or INVALID_XML_TEXT.search(v) for v in values
    ):
        raise ValueError('Expected an array of nonempty strings')


def load_catalog(directory):
    issues, news, identities, sources = {}, {}, {}, {}
    for path in sorted(directory.glob('*.json')):
        edition = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(edition, dict):
            raise ValueError(f'Expected an edition object in {path.name}')
        start, end = (read_date(edition[k]) for k in ('start', 'end'))
        note = edition.get('note')
        if (
            start > end or path.stem != f'{start}_{end}'
            or not isinstance(note, str) or INVALID_XML_TEXT.search(note)
            or not isinstance(edition.get('news'), list)
        ):
            raise ValueError(f'Invalid edition {path.name}')
        ids = []
        for item in edition['news']:
            if not isinstance(item, dict):
                raise ValueError(f'Expected a news object in {path.name}')
            if set(item) == {'ref'}:
                ref = item['ref']
                if not isinstance(ref, str) or not STORY_ID.fullmatch(ref):
                    raise ValueError(f'Invalid story reference in {path.name}')
                ids.append(ref)
                continue
            article = dict(item)
            article_id = article.pop('id', None)
            title = article['title']
            day = read_date(article['date'])
            require_strings([title, article['section'], article['availability']])
            require_strings(article['body'])
            require_strings(article['notes'], required=False)
            require_strings(article['links'])
            identity = (day, normalize(title))
            if article_id is None:
                article_id = hashlib.sha256(('|'.join(identity[::-1])).encode()).hexdigest()[:16]
            if not isinstance(article_id, str) or not STORY_ID.fullmatch(article_id):
                raise ValueError(f'Invalid story ID {article_id}')
            if article_id in news and news[article_id] != article:
                raise ValueError(f'Conflicting records for {article_id}')
            if identities.setdefault(identity, article_id) != article_id:
                raise ValueError(f'Duplicate title and date: {title}')
            product = normalize(title.split(' — ')[0])
            for link in article['links']:
                url = urlsplit(link)
                if url.scheme not in ('https','http') or not url.hostname or url.username or url.password:
                    raise ValueError(f'Invalid source for {title}')
                key = (day, product, url.geturl().split('#')[0].rstrip('/'))
                if sources.setdefault(key, article_id) != article_id:
                    raise ValueError(f'Duplicate product, date and source: {title}')
            news[article_id] = article
            ids.append(article_id)
        issues[path.stem] = dict(start=start, end=end, note=note, ids=list(dict.fromkeys(ids)))
    for edition in issues.values():
        if not edition['ids'] or set(edition['ids']) - news.keys():
            raise ValueError('Empty edition or unknown story reference')
    if not issues:
        raise ValueError('No editions found')
    return issues, news
