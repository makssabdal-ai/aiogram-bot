# CI/CD проекта с Docker

Это отдельный вариант в ветке docker-practice. Основная ветка master сохраняет первоначальный вариант без Docker. GitHub Actions автоматически запускает workflow **CI/CD - Docker** при push в docker-practice; используются GitHub-hosted runners ubuntu-latest.

## Этапы

1. **Build Docker image**: Dockerfile на Python 3.12 slim, закреплённые зависимости, непривилегированный пользователь bot. Образ получает тег SHA коммита и метку org.opencontainers.image.revision. Проверяется отсутствие рабочего .env. Docker-образ сохраняется в сжатый архив вместе с идентификатором образа и SHA-256; артефакт доступен семь дней.
2. **CI - tests in Docker**: загружается именно этот артефакт, проверяются SHA-256, image ID и ревизия. Docker Compose поднимает отдельную PostgreSQL 18 Alpine; запускает проверку синтаксиса, модульные и интеграционные тесты внутри контейнера.
3. **CD - Docker Compose staging**: после прохождения тестов загружается тот же Docker-образ, проверяются SHA-256, image ID и ревизия. Docker Compose запускает изолированную PostgreSQL и обе реальные точки входа в режиме --check, проверяет коды завершения контейнеров. Временные контейнеры, тестовая база и сеть удаляются после задания.

Данные тестовой PostgreSQL 18 содержатся во временном tmpfs /var/lib/postgresql (PGDATA по умолчанию /var/lib/postgresql/18/docker), порты не публикуются, сеть internal. Рабочая PostgreSQL на компьютере не подключается и не мигрируется. Тестовые приложения используют сетевое пространство PostgreSQL, чтобы обращаться к выделенной базе через 127.0.0.1. Такой режим сохраняет защиту check_database_url и не изменяет TLS-настройки рабочего подключения. Рабочий .env не копируется в Docker-образ и не используется в CI. Тестовый запуск не выполняет запросы к Telegram/VK API.

## Локальная демонстрация на Windows

Открыть Docker Desktop; из корня проекта в PowerShell:

```powershell
docker version
docker compose version
docker build -t practice-aiogram-bot:demo .
$env:BOT_IMAGE = 'practice-aiogram-bot:demo'
docker compose -f compose.ci.yml -p practice-demo up -d --wait postgres
docker compose -f compose.ci.yml -p practice-demo run --rm --no-deps tests
docker compose -f compose.ci.yml -p practice-demo up -d --no-deps telegram vk
docker compose -f compose.ci.yml -p practice-demo wait telegram vk
docker compose -f compose.ci.yml -p practice-demo logs telegram vk
docker compose -f compose.ci.yml -p practice-demo ps -a
docker compose -f compose.ci.yml -p practice-demo down --volumes
```

Демонстрация GitHub: ветка docker-practice → Actions → CI/CD - Docker; открыть успешные этапы Build, CI и CD; показать артефакт образа и логи запуска. Локальная демонстрация не требует вручную запускать WSL. Staging временный, а не круглосуточное промышленное размещение.