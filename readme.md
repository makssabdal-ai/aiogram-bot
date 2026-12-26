# Боты кондитера: Telegram и VK

Каталог тортов, фотографии и видео работ, отзывы, согласие на обработку данных и форма заказа.
Telegram и VK используют общую PostgreSQL-базу. В ветке docker-practice основной способ проверки — контейнеризация через Docker Compose; для реальной работы с клиентами сохранён отдельный ручной способ запуска.
Заказы с обеих платформ отправляются администраторам в Telegram.

## Основной вариант — Docker Desktop и Docker Compose

[Ветка docker-practice](https://github.com/makssabdal-ai/aiogram-bot/tree/docker-practice) содержит [Dockerfile](Dockerfile) на Python 3.12 и [compose.ci.yml](compose.ci.yml) с отдельной PostgreSQL 18 Alpine, тестами и двумя точками входа ботов. Python и PostgreSQL не требуется устанавливать на Windows для контейнерной проверки: достаточно работающего Docker Desktop с Linux-контейнерами и Docker Compose; вручную запускать WSL не нужно.

**Это изолированный тестовый запуск (staging), а не круглосуточное рабочее развёртывание ботов.** Реальные Telegram/VK-токены и рабочий .env для проверки не нужны. Временная тестовая база bot_ci создаётся отдельно в контейнере PostgreSQL 18, её данные хранятся в tmpfs /var/lib/postgresql (PGDATA /var/lib/postgresql/18/docker), порты не публикуются, сеть internal. Рабочая БД bot_cake не подключается и не мигрируется.

### 1. Подготовка

Запустите Docker Desktop и откройте PowerShell в корне проекта на ветке docker-practice. При необходимости скачайте эту ветку отдельно:

```powershell
git clone --branch docker-practice https://github.com/makssabdal-ai/aiogram-bot.git
Set-Location .\aiogram-bot
```

Проверьте доступность движка Docker и Compose:

```powershell
docker version
docker compose version
```

### 2. Получить образ приложения (один из вариантов)

**Сборка локально** из Dockerfile (требуется доступ к реестру базового образа и зависимостям):

```powershell
docker build -t practice-aiogram-bot:demo .
$env:BOT_IMAGE = 'practice-aiogram-bot:demo'
```

**Готовый проверенный артефакт вместо сборки.** В успешном [GitHub Actions — CI/CD Docker, запуск №3](https://github.com/makssabdal-ai/aiogram-bot/actions/runs/51925412269) образ коммита 238d6aeb7ddc614c14bb52ce8b05cac760b19287 собран один раз, проверен тестами и использован при развёртывании. В разделе Artifacts скачайте aiogram-docker-238d6aeb7ddc614c14bb52ce8b05cac760b19287, распакуйте ZIP и проверьте контрольную сумму файла bot-image.tar.gz. Артефакты хранятся семь дней; если срок истёк, используйте локальную сборку или новый успешный прогон.

Пример для артефакта именно запуска №3 (замените путь на папку с распакованным архивом):

```powershell
$artifact = 'C:\path\to\unpacked-artifact'
$actual = (Get-FileHash "$artifact\bot-image.tar.gz" -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actual -ne '3cdf6a43306bbefe1a087bfd01e98a7710897bf4978794133de8ecfead072d15') {
    throw 'Контрольная сумма образа не совпала'
}
docker load -i "$artifact\bot-image.tar.gz"
$env:BOT_IMAGE = 'practice-aiogram-bot:sha-238d6aeb7ddc614c14bb52ce8b05cac760b19287'
if ((docker image inspect --format '{{.Id}}' $env:BOT_IMAGE).Trim() -ne (Get-Content "$artifact\image-id.txt").Trim()) {
    throw 'Идентификатор Docker-образа не совпал'
}
```

Если на компьютере уже загружен образ предыдущего успешного запуска d728a97cee9e12a5f7d50defe86384eb7de9566d, его также можно использовать для локальной проверки той же версии исходного кода приложения с текущей конфигурацией PostgreSQL 18:

```powershell
$env:BOT_IMAGE = 'practice-aiogram-bot:sha-d728a97cee9e12a5f7d50defe86384eb7de9566d'
```

Это старый образ приложения, а не новый артефакт запуска №3 (у него другой идентификатор и метка ревизии). Текущий compose.ci.yml определяет версию отдельного контейнера PostgreSQL. Выбирайте только один из перечисленных вариантов образа.

### 3. Запустить PostgreSQL 18 и выполнить проверки

Используйте отдельное имя Compose-проекта practice-demo, чтобы не затронуть другие контейнеры. Если это имя уже используется другим проектом, выберите другое и одинаково замените его во всех командах ниже. При первом запуске Docker загрузит postgres:18-alpine, если этого образа ещё нет.

```powershell
docker compose -f compose.ci.yml -p practice-demo up -d --wait postgres
docker compose -f compose.ci.yml -p practice-demo ps
docker compose -f compose.ci.yml -p practice-demo exec -T postgres psql -U bot_ci -d bot_ci -Atc 'SHOW server_version;'
docker compose -f compose.ci.yml -p practice-demo run --rm --no-deps tests
```

Ожидается статус PostgreSQL healthy и версия 18.x; в успешном CI №3 подтверждена версия 18.7. Контейнер tests проверяет синтаксис Python, модульные и интеграционные тесты. В запуске №3 успешно выполнены все 19 тестов.

### 4. Проверить автоматический запуск Telegram и VK

```powershell
docker compose -f compose.ci.yml -p practice-demo up -d --no-deps telegram vk
docker compose -f compose.ci.yml -p practice-demo wait telegram vk
docker compose -f compose.ci.yml -p practice-demo logs --no-color telegram vk
docker compose -f compose.ci.yml -p practice-demo ps -a
foreach ($service in 'telegram','vk') {
    $id = docker compose -f compose.ci.yml -p practice-demo ps -a -q $service
    docker inspect --format '{{.Name}} exit={{.State.ExitCode}}' $id
}
```

Compose запускает python main.py --check и python main_vk.py --check: подключается к тестовой PostgreSQL, инициализирует таблицы и компоненты ботов, но не обращается к внешним Telegram/VK API. В журналах должны быть сообщения Telegram startup successful и VK startup successful; оба контейнера должны завершиться с кодом 0 (Exited (0)). Это подтверждает успешную проверку старта, но не получение ответов от реальных ботов: для ручной проверки общения с клиентом используйте рабочий способ ниже.

### 5. Остановить и удалить только тестовое окружение

```powershell
docker compose -f compose.ci.yml -p practice-demo down --volumes
```

Команда удаляет только временные контейнеры и сеть Compose-проекта practice-demo вместе с его тестовыми данными, а не другие Docker-проекты и не рабочую PostgreSQL на компьютере. Если нужно сохранить список завершившихся контейнеров для демонстрации, сначала остановите только тестовую БД командой docker compose -f compose.ci.yml -p practice-demo stop postgres, а после проверки выполните down --volumes.

### 6. CI/CD

GitHub Actions автоматически собирает образ, тестирует его в контейнерах и запускает проверку двух ботов через Compose на GitHub-hosted Runner. [Успешный запуск №3 с PostgreSQL 18](https://github.com/makssabdal-ai/aiogram-bot/actions/runs/51925412269): Build, CI и CD завершились успешно. Подробности — [CI/CD, Runner и Docker](docs/ci-cd.md).

## Альтернатива — ручной рабочий запуск Telegram и VK

Этот способ используется для общения с реальными клиентами через API Telegram/VK и сохранения данных в рабочей PostgreSQL. Для постоянного рабочего запуска в Docker нужна отдельная Compose-конфигурация с сетевым доступом, постоянным хранилищем/рабочей БД и защищёнными секретами. Существующий compose.ci.yml этого не делает.

### Требования

- Python: локально проверено на **3.14.3** (Windows) и **3.12** (Windows); в GitHub Actions — **3.12** (Ubuntu). Минимальная поддерживаемая версия отдельно не определялась.
- PostgreSQL: локальная работа и миграция проверены на **18**; интеграционные тесты и запуск в GitHub Actions — на **18** (Docker Compose, postgres:18-alpine).
- Зависимости — [requirements.txt](requirements.txt): aiogram 3, aiohttp, asyncpg и другие пакеты.
- Постоянно работающий компьютер/сервер с доступом к PostgreSQL, `api.telegram.org`, VK API и выданному VK адресу Long Poll.
- Telegram-токен бота; для VK — токен сообщества с доступом к сообщениям и ID сообщества.
- В сообществе VK должны быть включены сообщения, Long Poll API и события `message_new`, `message_event`.

Измеренных минимальных требований к CPU/RAM нет. Для небольшой нагрузки ориентир для **двух процессов ботов без PostgreSQL** — 1 vCPU и 1 ГБ RAM; это оценка для старта, не результат нагрузочного теста.
Для совместного размещения PostgreSQL и ботов ресурсы и диск нужно подбирать отдельно по объёму данных и резервных копий.
Медиа отправляются по идентификаторам платформ; каталог `files/` содержит исходные материалы, но не загружается автоматически.
Входящий HTTP-порт для ботов не требуется: используются polling и Long Poll, а не webhook.

### Установка Python

Откройте PowerShell в корне проекта:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Создавайте окружение только при первоначальной установке. Для Linux соответствующий интерпретатор — `.venv/bin/python`; команды приложения те же. Автоматические тесты и изолированный запуск обеих точек входа проверены на Ubuntu в GitHub Actions.

### Настройка .env

При первой установке скопируйте [.env.example](.env.example) в `.env` и заполните его. Существующий `.env` не нужно заменять.
Файл должен быть сохранён в UTF-8 **без BOM**; `.env` исключён из Git.

| Переменная | Назначение |
| --- | --- |
| `DATABASE_URL` | Строка подключения PostgreSQL; нужна обоим ботам |
| `BOT_TOKEN` | Telegram Bot API token; нужен и VK-боту для уведомлений |
| `ADMIN_IDS` | Числовые Telegram ID администраторов через запятую |
| `VK_GROUP_TOKEN` | Токен сообщества VK |
| `VK_GROUP_ID` | ID сообщества: число, `club123456` или ссылка с `club123456` |
| `PERSONAL_DATA_CONSENT_URL` | Необязательная ссылка на документ согласия |
| `BOT_PROXY` | Необязательный HTTP-прокси, например локальный прокси VPN-клиента |
| `BOT_CA_FILE` | Необязательный путь к PEM-файлу дополнительной цепочки сертификатов для HTTP-сессий VK |

Для локальной PostgreSQL формат URL: `postgresql://USER:PASSWORD@localhost:5432/bot_cake`.
База и пользователь должны существовать заранее; пароль со спецсимволами требует URL-кодирования.
При старте приложение создаёт/дополняет таблицы. Пользователю БД нужны права на эти операции, а также чтение/запись данных и использование последовательностей.
Для `localhost`, `127.0.0.1`, `::1` SSL отключён; для удалённой PostgreSQL обязателен.

Telegram загружает `.env`, не перекрывая переменные процесса. VK загружает его с `override=True`.
Администратор должен предварительно открыть Telegram-бота и нажать «Старт», чтобы бот мог писать ему.

### Запуск Telegram отдельно

1. Запустите PostgreSQL и проверьте `DATABASE_URL`.
2. Заполните `BOT_TOKEN` и `ADMIN_IDS`.
3. Если задан `BOT_PROXY`, запустите соответствующий прокси/VPN-клиент.
4. Выполните из корня проекта:

```powershell
.\.venv\Scripts\python.exe -u -X utf8 main.py
```

Откройте бота в Telegram и отправьте `/start`. Процесс должен оставаться работающим.
Сообщение о запуске polling выводится до первой проверки API; проверьте отсутствие последующих ошибок.

### Запуск VK отдельно

1. Запустите PostgreSQL.
2. Заполните `VK_GROUP_TOKEN`, `VK_GROUP_ID`, `DATABASE_URL`, `BOT_TOKEN`, `ADMIN_IDS`.
3. Включите настройки сообщества, перечисленные в требованиях, и прокси, если он указан.
4. Выполните из корня проекта:

```powershell
.\.venv\Scripts\python.exe -u -X utf8 main_vk.py
```

Напишите сообществу «старт». Сам процесс Telegram-бота для отправки VK-заказов администраторам не нужен: VK-бот обращается к Telegram API самостоятельно.
Для одновременной работы запускайте команды в двух терминалах. Остановка — `Ctrl+C` в соответствующем терминале.
Не запускайте несколько экземпляров одной платформы с одним токеном.
Незавершённые диалоги хранятся в памяти и теряются при перезапуске; сохранённые пользователи и заказы остаются в БД.

## Схема данных и миграция

- `users.telegram_id` — положительный ID Telegram, `users.vk_id` — положительный ID VK. Оба столбца имеют независимую уникальность.
- В `orders` и `reviews` прежний `user_id` означает Telegram ID; для VK используется `vk_id`.
- API `Database` принимает ровно один идентификатор: `telegram_id=...` или `vk_id=...`.
- `catalog`, `works`, `reviews` содержат `file_id`/`media_type` для Telegram и `vk_file_id`/`vk_media_type` для VK.
- В заказах Telegram-вложение хранится в прежнем `media`, VK-вложение — в `vk_file_id`, его тип — в `vk_media_type`.

Схема создаётся в [database/db.py](database/db.py). [Миграция VK ID](database/migrations/001_vk_identity.sql) выполняется при `init_tables()` внутри транзакции и переносит старые отрицательные ID в положительные `vk_id`, очищая старое поле. Согласия и остальные данные записи сохраняются.
Повторный запуск безопасен; два процесса сериализуют инициализацию схемы через advisory lock.
Перед обновлением существующей базы сделайте резервную копию PostgreSQL и остановите старые процессы ботов.

## Загрузка VK-медиа

Список находится в [data/vk_media.json](data/vk_media.json). Каталог сопоставляется по названию без HTML, с нормализацией регистра и `ё`/`е`.
Все названия должны однозначно соответствовать существующим карточкам; импорт не создаёт описания товаров.
Отзывы и работы добавляются отдельными VK-строками без изменения Telegram-строк. Тип определяется по префиксу `photo`/`video`.

Проверка без записи (таблицы уже должны существовать):

```powershell
.\.venv\Scripts\python.exe -X utf8 -m scripts.import_vk_media
```

Применение к базе, указанной в `.env`:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m scripts.import_vk_media --apply
```

Повторный импорт не добавляет дубликаты отзывов и работ по `vk_file_id`; он обновляет соответствия каталога и типы VK-медиа.
Набор содержит 8 карточек, 16 уникальных отзывов и 49 работ (4 видео, 45 фото). Один повтор в исходном списке отзывов пропускается.
Идентификаторы вложений не заменяют резервную копию исходных фото/видео; доступность зависит от платформы и прав доступа.
Для закрытых вложений нужен актуальный `access_key` из данных VK для диалога сообщества.
Клиент проверяет наличие отправленных вложений через `messages.getById`: VK может принять текст, но отбросить фото.
Страница работ продвигается только после подтверждения вложений; при ошибке кнопка повторяет ту же страницу.

## Проверки без Docker (для разработки)

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"
.\.venv\Scripts\python.exe -m compileall -q main.py main_vk.py database handlers forms utils vk_bot scripts tests
.\.venv\Scripts\python.exe -m pip check
```

Без `TEST_DATABASE_URL` интеграционные тесты пропускаются. Чтобы включить их, задайте эту переменную строкой подключения тестовой PostgreSQL и повторите unittest-команду.
Тесты создают отдельную случайную схему `test_vk_*` и удаляют её после проверки; нужны права на создание схем.
Они проверяют разделение ID и согласий, сохранение заказов, повторную миграцию и импорт без изменения Telegram-медиа.
Настроен CI/CD: сборка Docker-образа, проверка синтаксиса, модульные и интеграционные тесты в контейнере и изолированный запуск через Docker Compose. Отдельная сборка Python-пакета и линтер не настроены.

## Сетевые ошибки

- Таймаут `api.telegram.org`: проверьте доступ и `BOT_PROXY`. Для текущей локальной настройки используется HTTP-прокси Happ/Xray; клиент должен работать, порт должен совпадать с `.env`.
- `CERTIFICATE_VERIFY_FAILED` у VK: проверьте цепочку сертификата. Для локального окружения дополнительный промежуточный сертификат WR1 сохранён в `.local/wr1.pem`; этот файл не входит в Git. На другом устройстве потребуется собственная корректная цепочка или доступ без этой проблемы. Не отключайте проверку HTTPS.
- `BOT_CA_FILE` загружается при создании HTTP-сессии; неверный или отсутствующий файл остановит подключение.
- Ошибка подключения PostgreSQL: проверьте службу, существование базы, порт и учётные данные.
- Наличие строк в БД не подтверждает работоспособность отправки вложений: проверьте каталог, работы, отзывы и тестовый заказ в интерфейсе каждого бота.

Инструкции для разработки: [AGENTS.md](AGENTS.md). Документ согласия: [docs/personal_data_consent.md](docs/personal_data_consent.md).
