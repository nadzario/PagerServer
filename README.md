# AI Pager на VPS в Docker

Сервер принимает фото по HTTP на порту 8787 и диагностические отчёты на порту 8788. Он передаёт изображение выбранной модели и возвращает ответ на дисплей. Команды ниже рассчитаны на Arch Linux и обычный Linux.

HTTP не шифрует фото и токены устройства. Для подключения через интернет ограничьте доступ к портам 8787 и 8788 публичным IP вашей домашней сети в firewall VPS. Для мобильного доступа используйте VPN и публикуйте порты только на приватном интерфейсе. Если старый Caddy из предыдущей установки занимает порт 8788, сначала остановите его командой `docker compose stop caddy` в старом каталоге.

## Первое развёртывание

### 1. Настройте прошивку на VPS

Распакуйте AI_Pager_VPS.zip рядом с папкой `ai-pager`, где лежит прошивка. В терминале компьютера откройте каталог `ai-pager-vps` и укажите IP вашего VPS:

```bash
python configure.py prepare 203.0.113.10 ../ai-pager/AI_Pager
```

Замените `203.0.113.10` на реальный публичный IPv4 или DNS-адрес. Команда задаст в прошивке `http://IP_VPS:8787/ask` и создаст два согласованных токена для платы и сервера. Настройки прошивки получат резервные копии `*.before-vps`.

### 2. Скопируйте сервер на VPS

Замените `user@203.0.113.10` своим SSH-пользователем и адресом VPS:

```bash
ssh user@203.0.113.10 'umask 077 && mkdir -p ~/ai-pager-vps'
scp -r .dockerignore .env compose.yaml Dockerfile server.py configure.py secrets logs user@203.0.113.10:ai-pager-vps/
```

На VPS установите Docker Engine и Docker Compose. В каталоге проекта задайте пользователя для контейнера и запустите сервер:

```bash
cd ~/ai-pager-vps
chmod 700 secrets logs
chmod 600 secrets/*
export PAGER_UID="$(id -u)" PAGER_GID="$(id -g)"
docker compose up -d --build
docker compose logs -f pager
```

По умолчанию выбран **рабочий режим**. Пока API-ключ не настроен, сервер не запустится и сообщит, что нужно проверить `secrets/api_key`.

### 3. Введите ключ и включите ответы модели

На VPS в каталоге проекта выполните:

```bash
python3 configure.py api-key
```

Введите ключ RouterAI в скрытом приглашении. Эта команда записывает ключ и автоматически устанавливает `PAGER_MODE=live` и `PAGER_PROVIDER=routerai` в `.env`. Для OpenAI введите ключ командой:

```bash
python3 configure.py api-key --provider openai
```

Пересоздайте контейнер, чтобы подключить новый ключ:

```bash
docker compose up -d --force-recreate pager
docker compose logs -f pager
```

Для RouterAI сервер использует `google/gemini-3.8-flash`, для OpenAI — `gpt-4.1-mini`. Можно задать другую модель через `ROUTERAI_MODEL` или `OPENAI_MODEL` в `.env`. Никогда не отправляйте API-ключ в чат или GitHub.

### 4. Прошейте плату и проверьте ответ

Проверьте доступность адресов на компьютере:

```bash
curl --fail http://203.0.113.10:8787/health
curl --fail http://203.0.113.10:8788/health
```

Первый ответ содержит название модели. Второй показывает, что сервер логов готов. Затем с компьютера, где находится прошивка, загрузите подготовленный скетч на ESP32. Подставьте имя своего USB-порта:

```bash
arduino-cli compile --profile waveshare --upload --port /dev/ttyACM0 AI_Pager
```

На плате выберите «Распознать текст» или «Ответить на вопрос». Короткое нажатие фиксирует готовый кадр. Удержание BOOT примерно 0,7 секунды отправляет снимок. Ответ должен приходить от модели. Экран «ТЕСТОВЫЙ РЕЖИМ» появляется только если явно задан `PAGER_MODE=mock`.

## Обновление уже работающего VPS

В корне локального репозитория выполните `git pull`, затем отправьте обновлённые серверные файлы по SSH:

```bash
scp .dockerignore .env compose.yaml Dockerfile server.py configure.py user@203.0.113.10:ai-pager-vps/
```

На VPS пересоберите контейнер. Если изменяли ключ, пересоздайте его после команды `python3 configure.py api-key`:

```bash
cd ~/ai-pager-vps
export PAGER_UID="$(id -u)" PAGER_GID="$(id -g)"
docker compose up -d --build --force-recreate pager
docker compose logs --tail=100 pager
```

Для временной проверки можно поставить `PAGER_MODE=mock` в `.env` и выполнить `docker compose up -d --force-recreate pager`. Верните `PAGER_MODE=live` после проверки. Настроить поставщика или режим можно и через `.env`, затем пересоздать контейнер.

Отчёты и время обработки фото сохраняются в `logs/pager-report.json` и `logs/requests.jsonl`. Смотрите последние записи так:

```bash
tail -f logs/requests.jsonl
docker compose logs -f pager
```

При смене IP VPS выполните `configure.py prepare новый_IP ../ai-pager/AI_Pager`, заново скопируйте `secrets/` и сервер на VPS, прошейте плату и запустите контейнер с теми же токенами. При смене API-ключа достаточно заново выполнить `api-key` и пересоздать контейнер.

Docker публикует порты через собственные правила сети, поэтому при настройке межсетевого экрана учитывайте [документацию Docker о публикации портов](https://docs.docker.com/engine/network/port-publishing/).
