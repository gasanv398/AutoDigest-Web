(() => {
  const siteRoot = new URL('.', document.currentScript.src);
  const searchForm = document.querySelector('.search');
  searchForm.hidden = false;
  document.querySelectorAll('[data-share]').forEach(group => {
    const link = group.querySelector('.permalink');
    const copy = group.querySelector('[data-copy]');
    const share = group.querySelector('[data-native-share]');
    const fallback = group.querySelector('[data-share-url]');
    const status = group.querySelector('.share-status');
    function selectLink() {
      fallback.hidden = false;
      fallback.focus();
      fallback.select();
      status.textContent = 'Скопируйте выделенный адрес.';
    }
    copy.hidden = false;
    copy.onclick = async () => {
      try {
        await navigator.clipboard.writeText(link.href);
        status.textContent = 'Ссылка скопирована.';
        fallback.hidden = true;
      } catch {
        selectLink();
      }
    };
    if (navigator.share) {
      share.hidden = false;
      share.onclick = async () => {
        try {
          await navigator.share({ title: share.dataset.title, url: link.href });
        } catch (error) {
          if (error.name !== 'AbortError') selectLink();
        }
      };
    }
  });
  const rows = [...document.querySelectorAll('#rows .row')];
  if (!rows.length) return;
  const get = id => document.getElementById(id);
  const params = new URLSearchParams(location.search);
  const search = searchForm.elements.q;
  const panel = get('panel'), filters = get('filters');
  const controls = ['topic', 'from', 'to'];
  let limit = 12, fullText = {};
  const normalize = s => s.toLocaleLowerCase('ru').replaceAll('ё', 'е');
  search.value = params.get('q') || '';
  controls.forEach(id => get(id).value = params.get(id) || '');
  function showPanel(open) {
    panel.hidden = !open;
    filters.setAttribute('aria-expanded', String(open));
  }
  showPanel(controls.some(id => get(id).value));
  filters.hidden = false;
  filters.onclick = () => showPanel(panel.hidden);
  function render(sync = false) {
    const query = normalize(search.value.trim());
    const [topic, from, to] = controls.map(id => get(id).value);
    let count = 0;
    for (const row of rows) {
      const match = (!topic || JSON.parse(row.dataset.topics).includes(topic)) &&
        (!from || row.dataset.date >= from) && (!to || row.dataset.date <= to) &&
        (!query || normalize(fullText[row.dataset.id] || row.innerText || row.textContent).includes(query));
      row.hidden = !match || ++count > limit;
    }
    get('more').hidden = count <= limit;
    const active = Boolean(topic || from || to || query);
    get('result').hidden = !active;
    get('result').textContent = count ? 'Найдено материалов: ' + count : 'Новостей по этим условиям не найдено.';
    const hero = document.querySelector('.hero');
    if (hero) hero.hidden = active;
    if (sync) {
      const url = new URL(location.href);
      for (const [k,v] of Object.entries({q:search.value.trim(),topic,from,to})) {
        if (v) url.searchParams.set(k,v); else url.searchParams.delete(k);
      }
      history.replaceState(null,'',url);
    }
  }
  function change() { limit = 12; render(true); }
  search.oninput = change;
  searchForm.onsubmit = e => { if(location.pathname === siteRoot.pathname || location.pathname.startsWith(new URL('sources/', siteRoot).pathname)) { e.preventDefault(); change(); get('feed').scrollIntoView(); } };
  controls.forEach(id => get(id).onchange = change);
  get('clear').onclick = () => { controls.forEach(id => get(id).value = ''); search.value = ''; change(); };
  get('more').onclick = () => { limit += 12; render(); };
  render();
  fetch(new URL('search.json', siteRoot)).then(r => r.json()).then(data => { fullText = data; render(); }).catch(() => {});
})();
