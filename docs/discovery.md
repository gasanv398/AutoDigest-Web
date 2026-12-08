# Поиск и статистика AutoDigest

После слияния дождитесь успешной публикации `Publish AutoDigest`. Проверьте, что [карта сайта](https://gasanv398.github.io/AutoDigest-Web/sitemap.xml) открывается по HTTPS. Все переменные ниже добавляются в AutoDigest-Web через **Settings → Secrets and variables → Actions → Variables → New repository variable**. После изменения переменных запустите **Actions → Publish AutoDigest → Run workflow** для `main` или дождитесь следующего выпуска.

## Google Search Console

1. Откройте [Search Console](https://search.google.com/search-console/) и добавьте ресурс с типом **Ресурс с префиксом в URL**. Введите `https://gasanv398.github.io/AutoDigest-Web/` с завершающим слешем.
2. Выберите способ **Тег HTML**. Скопируйте значение атрибута `content` из метатега `google-site-verification`.
3. Сохраните значение в переменной `GOOGLE_SITE_VERIFICATION` и дождитесь публикации. В исходном HTML главной страницы должен появиться метатег. Нажмите **Подтвердить** в Search Console.
4. В разделе **Файлы Sitemap** отправьте `sitemap.xml` для этого ресурса. Проверяйте статус отдельных страниц через **Проверку URL**, охват через отчёт **Индексирование страниц**, показы и клики через **Эффективность**. Сохраните метатег для повторных проверок.

[Подтверждение права собственности](https://support.google.com/webmasters/answer/9008080) · [Создание и отправка sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap)

## Яндекс Вебмастер

1. В [Яндекс Вебмастере](https://webmaster.yandex.ru/) нажмите **Добавить сайт** и введите `https://gasanv398.github.io/AutoDigest-Web/`. Проверьте, какой адрес сервис покажет для подтверждения.
2. Если сервис предлагает подтвердить главную страницу проекта, выберите **Метатег**. Сохраните значение `content` из `yandex-verification` в `YANDEX_SITE_VERIFICATION`. После публикации убедитесь, что тег есть в HTML главной, и нажмите **Проверить**.
3. Если Вебмастер принимает только `https://gasanv398.github.io/`, потребуется доступ владельца к пользовательскому сайту GitHub Pages. Подтвердите права метатегом на главной этого сайта либо HTML-файлом в его корне. Для этого используется пользовательский репозиторий `gasanv398/gasanv398.github.io`. Затем управляйте проектом через подтверждённый хост.
4. В **Индексирование → Файлы Sitemap** отправьте полный адрес `https://gasanv398.github.io/AutoDigest-Web/sitemap.xml`. Проверьте статус файла и первые URL в отчётах Вебмастера.

[Добавление сайта](https://b2b.yandex.ru/adv/edu/materials/kak-dobavit-sayt-v-poiskovuyu-sistemu-yandeks) · [Подтверждение прав](https://yandex.ru/support/webmaster/ru/service/rights) · [Sitemap](https://yandex.ru/support/webmaster/ru/controlling-robot/sitemap)

## Сканирование и доступ для ИИ

На GitHub Pages этот проект управляет содержимым `/AutoDigest-Web/`. Правила `robots.txt` действуют из корня хоста `https://gasanv398.github.io/robots.txt`. Если владелец заведёт пользовательский сайт Pages, проверяйте этот файл там и указывайте полный URL sitemap. Отправка карты через панели вебмастеров работает отдельно.

Новости, рубрики и выпуски отдаются в HTML со ссылками, понятными без JavaScript. Для автоматизированного чтения используйте [каталог](https://gasanv398.github.io/AutoDigest-Web/archive/), [индекс JSON](https://gasanv398.github.io/AutoDigest-Web/data/index.json) и [llms.txt](https://gasanv398.github.io/AutoDigest-Web/llms.txt). Для проверки в конкретном инструменте запросите главную, индекс JSON и Markdown любого выпуска, затем сравните полученные данные со ссылками и количеством материалов в индексе. При сбое зафиксируйте URL, время, имя инструмента и сообщение об ошибке. Поиск ChatGPT, прямое чтение по запросу и использование содержимого для обучения относятся к разным агентам OpenAI.

[Область действия robots.txt](https://developers.google.com/search/docs/crawling-indexing/robots/robots_txt) · [Агенты OpenAI](https://developers.openai.com/api/docs/bots)

## Статистика посещений

**Search Console и Вебмастер** показывают обход, индексацию, поисковые показы и клики в соответствующей системе. **Веб-аналитика** показывает загрузки страниц и источники переходов, включая переходы из других сайтов. GitHub Insights Traffic относится к просмотрам репозитория.

Для GitHub Pages подходят Cloudflare Web Analytics и GoatCounter. Обе системы подключаются JavaScript на статическом сайте. Cloudflare Web Analytics бесплатен, работает без смены DNS и, по документации провайдера, не использует cookies или отпечатки браузера для подсчёта посетителей. GoatCounter тоже не использует cookies для идентификации и даёт статистику по страницам и реферерам. Его управляемый сервис бесплатен для разумного некоммерческого использования. Для AutoDigest подготовлено подключение Cloudflare Web Analytics с одним параметром. По умолчанию параметр пустой, скрипт отсутствует в HTML.

1. После согласования владельцем войдите в свой аккаунт Cloudflare. В **Web Analytics → Add a site** добавьте хост `gasanv398.github.io`. Используйте инструкцию для сайтов без проксирования через Cloudflare.
2. В **Manage site** скопируйте только токен `token` из предложенного HTML-фрагмента и сохраните его в `CLOUDFLARE_WEB_ANALYTICS_TOKEN`. Токен должен состоять из 32 шестнадцатеричных символов. При ошибке сборка выведет сообщение в журнал Actions и опубликует сайт без кода Cloudflare.
3. После публикации откройте несколько страниц, дождитесь статистики и проверьте пути страниц и источники переходов в панели. Проверьте также раздел о посещаемости на странице «О проекте». Чтобы отключить сбор, удалите переменную и запустите публикацию.

[О Cloudflare Web Analytics](https://developers.cloudflare.com/web-analytics/about/) · [Подключение без проксирования](https://developers.cloudflare.com/web-analytics/get-started/) · [Приватность и условия GoatCounter](https://www.goatcounter.com/help/privacy) · [Тарифы GoatCounter](https://www.goatcounter.com/)

Сравнивайте недели по поисковым показам и кликам, просмотрам страниц, основным источникам переходов и популярным материалам. Данные могут зависеть от блокировщиков, доступности реферера и выборки провайдера. Прямые переходы служат косвенным сигналом интереса. Периодическое открытие RSS читателями и число подписчиков отдельно измерить по статическому сайту нельзя.
