import json,re,html,os
from pathlib import Path
from urllib.parse import urlsplit,quote
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'dist'
from catalog import load_catalog
from shutil import copytree, rmtree
issues, news = load_catalog(ROOT/'content')
if OUT.exists():
    rmtree(OUT)
copytree(ROOT/'static', OUT)
latest=max(issues)
esc=html.escape
months='января февраля марта апреля мая июня июля августа сентября октября ноября декабря'.split()
def dt(d):
    y,m,day=d.split('-')
    return f'{int(day)} {months[int(m)-1]} {y}'
def period(issue):
    a,b=issue['start'],issue['end']
    if a==b: return dt(a)
    return (str(int(a[-2:])) if a[:7]==b[:7] else dt(a))+'–'+dt(b)
def tags(a):
    s=a['section']
    if s=='Изображения, видео и 3D':
        prod=a['title'].split(' — ')[0]
        if prod in ['VINO','L3G-World','MacSplat','Plan4D','NoPeWorld','LingBot-Map 2.0','Head Anything']:return ['3D']
        if prod in ['GameWM','Eye Contact Studio','Suno Visuals','HeyGen Avatar 6','Pika Enact','OpenMotion','MAGI-2','VibeVideoAgent','Kimo']:return ['Видео']
        return ['Изображения']
    return {'Агенты и разработка':['Программирование','Агенты'],'Агенты и помощники':['Агенты'],'Модели':['Модели ИИ'],'Голос и звук':['Звук'],'Исследовательские инструменты':['Исследования'],'Прикладные инструменты':['Инструменты']}.get(s,[s])
def icon(name):
    paths={'search':'<circle cx="10" cy="10" r="6"/><path d="m15 15 5 5"/>','filter':'<path d="M3 7h18M3 17h18"/><circle cx="9" cy="7" r="2.5"/><circle cx="15" cy="17" r="2.5"/>','archive':'<path d="M4 8h16v12H4zM3 4h18v4H3zM9 12h6"/>','book':'<path d="M4 4c4-1 6 0 8 2 2-2 4-3 8-2v14c-4-1-6 0-8 2-2-2-4-3-8-2zM12 6v14"/>','signal':'<path d="M4 18v-4m5 4V9m5 9V5m5 13V2"/>'}
    return '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'+paths[name]+'</svg>'
def brand():
    return '<span class="logo"><i></i><i></i><i></i></span><b>AutoDigest</b>'
def shell(title,body,active=''):
    nav=''.join(f'<a class="{("current" if label==active else "")}" href="{url}">{label}</a>' for label,url in [('Лента','/#feed'),('Рубрики','/topics/'),('Архив','/archive/')])
    return f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#172720"><title>{esc(title)} · AutoDigest</title><link rel="stylesheet" href="/style.css"><script defer src="/site.js"></script></head><body><header><div class="top wrap"><a class="brand" href="/">{brand()}</a><nav aria-label="Основное меню">{nav}</nav><form class="search" action="/" role="search">{icon("search")}<input type="search" name="q" aria-label="Поиск по новостям" placeholder="Поиск по новостям"></form></div></header><main class="wrap">{body}</main><footer><div class="wrap"><a class="brand" href="/">{brand()}</a><span>Новости искусственного интеллекта</span><a href="/archive/">Архив выпусков</a></div></footer></body></html>'''
def save(route,markup):
    base = os.environ.get('SITE_BASE_PATH', '').rstrip('/')
    if base:
        if not re.fullmatch(r'/[A-Za-z0-9._/-]+', base):
            raise ValueError('Invalid site base path')
        markup = re.sub(r'( (?:href|src|action)="/)(?!/)', lambda m: m[0][:-1] + base + '/', markup)
    path=OUT/route/'index.html';path.parent.mkdir(parents=True,exist_ok=True);path.write_text(markup)
def issue_link(k):return '/issues/'+k+'/'
def topic_link(t):return '/?topic='+quote(t)+'#feed'
def crumbs(text):return '<div class="crumb"><a href="/">Главная</a> / '+esc(text)+'</div>'
counts=Counter(t for a in news.values() for t in tags(a))
order=['Модели ИИ','Агенты','Программирование','Изображения','Видео','3D','Звук','Робототехника','Исследования','Инструменты']
order+=sorted(set(counts)-set(order)); order=[t for t in order if counts[t]]
def topics():
    return ''.join(f'<a class="topic" href="{topic_link(t)}"><i style="--c:{colors[i%len(colors)]}"></i>{esc(t)}<small>{counts[t]}</small></a>' for i,t in enumerate(order))
colors=['#98bb65','#85b6c4','#9d88c2','#cb9978','#b38b9e','#9baf8c']
def listing(ids):
    entries=[]
    for i,k in enumerate(sorted(ids,key=lambda k:news[k]['date'],reverse=True)):
        a=news[k];ts=tags(a)
        entries.append(f'''<article class="row" data-date="{a['date']}" data-topics="{esc(json.dumps(ts,ensure_ascii=False),quote=True)}" data-id="{k}"><a tabindex="-1" aria-hidden="true" href="/news/{k}/"><img loading="lazy" class="thumb" alt="" src="/art/thumb{i%3}.webp"></a><div><div class="meta"><span>{esc(ts[0])}</span><time datetime="{a['date']}">{dt(a['date'])}</time></div><h3><a href="/news/{k}/">{esc(a['title'])}</a></h3><p>{esc(' '.join(a['body']))}</p></div></article>''')
    return ''.join(entries)
def feed(ids):
    options=''.join(f'<option>{esc(t)}</option>' for t in order)
    return f'''<section id="feed"><div class="feedhead"><h2>Лента новостей</h2><button id="filters" aria-expanded="false">{icon('filter')} Фильтры</button></div><div id="panel" hidden><label>Рубрика<select id="topic"><option value="">Все рубрики</option>{options}</select></label><label>Дата события с<input type="date" id="from"></label><label>по<input type="date" id="to"></label><button id="clear">Сбросить</button></div><p id="result" aria-live="polite" hidden></p><div id="rows">{listing(ids)}</div><button id="more" hidden>Показать ещё</button></section>'''
def aside():
    return '<aside><div class="asidehead"><span class="squares">▦</span><h2>Рубрики</h2></div>'+topics()+'</aside>'
issue=issues[latest]
hero=f'''<section class="hero"><img class="heroart" src="/art/hero.webp" alt=""><div class="herocopy"><div class="edition"><span>{icon("signal")} СВЕЖИЙ ВЫПУСК</span><time>{period(issue)}</time></div><h1>Новинки ИИ<br>за неделю<span>.</span></h1><p>{len(issue['ids'])} новостей о моделях, агентах и инструментах искусственного интеллекта в одном выпуске.</p><div class="actions"><a class="primary" href="{issue_link(latest)}">{icon("book")} Читать выпуск</a><a class="secondary" href="/archive/">{icon("archive")} Архив</a></div></div></section>'''
save('',shell('Новинки ИИ за неделю',hero+'<div class="columns">'+feed(list(news))+aside()+'</div>','Лента'))
save('topics',shell('Рубрики',crumbs('Рубрики')+'<h1>Рубрики</h1><div class="topicgrid">'+topics()+'</div>','Рубрики'))
archive=''
for k,v in sorted(issues.items(),reverse=True):
    label=period(v); n=sorted(issues).index(k)+1
    archive+=f'<a class="archivecard" href="{issue_link(k)}"><img src="/art/hero.webp" alt=""><div class="meta">ВЫПУСК {n:02d}</div><h2>{label}</h2><p>Материалов в выпуске: {len(v["ids"])}</p></a>'
    note=f'<details><summary>Об охвате источников</summary><p>{esc(v["note"])}</p></details>' if v['note'] else ''
    save('issues/'+k,shell(label,crumbs('Архив / Выпуск')+f'<div class="issuehead"><div class="meta">ВЫПУСК {n:02d}</div><h1>{label}</h1>{note}</div><div class="columns">'+feed(v['ids'])+aside()+'</div>','Архив'))
save('archive',shell('Архив выпусков',crumbs('Архив')+'<h1>Архив выпусков</h1><div class="archivegrid">'+archive+'</div>','Архив'))
for k,a in news.items():
    u=next(i for i in sorted(issues,reverse=True) if k in issues[i]['ids'])
    links=''.join(f'<li><a href="{esc(url,quote=True)}" target="_blank" rel="noopener noreferrer">{esc(urlsplit(url).netloc+urlsplit(url).path)}</a></li>' for url in a['links'])
    body=''.join('<p>'+esc(p)+'</p>' for p in a['body'])
    notes=''.join('<p>'+esc(p)+'</p>' for p in a['notes'])
    title=esc(a['title']);tag=tags(a)[0]
    save('news/'+k,shell(a['title'],crumbs('Новость')+f'<div class="columns"><article class="story"><div class="meta"><a href="{topic_link(tag)}">{esc(tag)}</a><time>{dt(a["date"])}</time></div><h1>{title}</h1>{body}<h2>Доступность</h2><p>{esc(a.get("availability",""))}</p>{notes}<h2>Первоисточники</h2><ul>{links}</ul><a class="issueback" href="{issue_link(u)}">К выпуску за {period(issues[u])}</a></article>'+aside()+'</div>'))
(OUT/'search.json').write_text(json.dumps({k:' '.join([a['title'],*a['body'],a.get('availability',''),*a['notes'],*tags(a)]) for k,a in news.items()},ensure_ascii=False))
