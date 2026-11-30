# AI Pager на VPS в Docker

Плата отправляет снимки на HTTP-порт 8787, а отчёты на HTTP-порт 8788. Один контейнер Python принимает оба запроса. Для платы достаточно IPv4 VPS или DNS-имени. Настройки Wi-Fi остаются в прошивке на компьютере.

## 1. Подготовьте VPS

Нужен VPS с SSH, Docker Engine и командой docker compose. Если вы запускали предыдущий комплект с Caddy, перед заменой файлов выполните в старой папке на VPS команду docker compose stop caddy. Это освободит порт 8788.

По HTTP снимки, отчёты и токены устройства передаются открытым текстом. Используйте адрес VPS в приватной сети или VPN. Для прямого подключения через интернет ограничьте входящие TCP-порты 8787 и 8788 публичным IP сети платы в межсетевом экране провайдера VPS. Фильтрация по IP ограничивает доступ, а шифрование обеспечивает VPN. Если используется приватный интерфейс VPS, укажите его IP в PAGER_BIND_IP в файле .env. Docker публикует порты напрямую, поэтому при фильтрации только через ufw учитывайте правила Docker.

## 2. Подготовьте прошивку и отправьте сервер

На компьютере распакуйте AI_Pager_VPS.zip рядом с уже распакованной папкой ai-pager из AI_Pager.zip. Выполните из новой папки:

    cd ai-pager-vps
    python configure.py prepare 203.0.113.10 ../ai-pager/AI_Pager

Замените 203.0.113.10 на IPv4 или DNS-имя VPS. Команда запишет HTTP-адрес и токены в заголовки прошивки. Рядом с заголовками сохранятся копии *.before-vps. В папке ai-pager-vps появятся настройки Docker и ключи устройства. Повторный запуск использует те же токены, которые уже записаны в комплекте VPS.

Передайте на VPS файлы сервера и настройки по SSH. Замените user@VPS на имя пользователя и адрес вашего VPS. Используйте тот же SSH-аккаунт для копирования и запуска:

    ssh user@VPS 'umask 077 && mkdir -p ~/ai-pager-vps'
    scp -r .dockerignore .env compose.yaml Dockerfile server.py configure.py secrets logs user@VPS:ai-pager-vps/

Папку прошивки передавать не требуется. Если переносите старые отчёты, скопируйте нужные файлы из старого logs/ в новый logs/ до этой команды.

## 3. Запустите тестовый режим

На VPS:

    cd ~/ai-pager-vps
    chmod 700 secrets logs
    chmod 600 secrets/*
    export PAGER_UID="$(id -u)" PAGER_GID="$(id -g)"
    docker compose up -d --build
    docker compose logs -f

Проверьте с компьютера, у которого есть доступ к портам VPS.

    curl --fail http://203.0.113.10:8787/health
    curl --fail http://203.0.113.10:8788/health

Ожидаемые ответы — AI Pager OK · MOCK и AI Pager diagnostics OK. Если адреса недоступны, проверьте docker compose ps, IP VPS и входящие правила провайдера.

Загрузите обновлённую прошивку на USB-плату с вашего компьютера. В корне исходного проекта ai-pager замените порт на свой:

    arduino-cli compile --profile waveshare --upload --port /dev/ttyACM0 AI_Pager

Сделайте снимок и проверьте ответ «ТЕСТОВЫЙ РЕЖИМ». Затем откройте «Настройки → Отправить логи». На VPS должны появиться записи в logs/requests.jsonl и logs/pager-report.json.

## 4. Включите модель

На VPS в папке проекта:

    python3 configure.py api-key

По умолчанию выбрана модель RouterAI. Вставьте ключ RouterAI в скрытое приглашение. Для OpenAI внесите в .env PAGER_PROVIDER=openai и введите ключ OpenAI. Установите в .env PAGER_MODE=live, затем выполните:

    export PAGER_UID="$(id -u)" PAGER_GID="$(id -g)"
    docker compose up -d --force-recreate pager
    docker compose logs --tail=50 pager

При смене API-ключа повторите команду с --force-recreate, чтобы контейнер заново подключил файл секрета. Для отката к тесту задайте PAGER_MODE=mock и снова пересоздайте pager. Файлы в logs/ переживают перезапуск. Для команд Compose в новом SSH-сеансе повторите export из примеров.

Если адрес VPS меняется или нужен возврат на локальный сервер, обновите прошивку. Для возврата восстановите config.h и diagnostics_key.h из копий *.before-vps, перепрошейте плату и запустите локальный сервер из исходного проекта.

Документация по [установке Docker](https://docs.docker.com/engine/install/) и [публикации портов](https://docs.docker.com/engine/network/port-publishing/).
