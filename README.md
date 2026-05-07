# Telegram Бот

## Установка

### 1. Установить зависимости
```bash
pip install -r requirements.txt
```

### 2. Создать `.env`
```bash
copy .env.example .env
```

Укажи в `.env`:
```env
BOT_TOKEN=your_telegram_token
```

Опционально, если нужен прокси:
```env
PROXY_URL=http://127.0.0.1:10809
```

### 3. Запустить бота локально
```bash
python bot.py
```

## Команды

| Команда | Описание |
|--------|----------|
| `/start` | Запустить бота |
| `/help` | Показать помощь |
| `/phrase` | Настроить ежедневное сообщение |
| `/cancel` | Отключить ежедневное сообщение |

## Автодеплой в Railway

Проект уже подготовлен для Railway: в репозитории есть `railway.json`, а запуск идёт командой `python bot.py`.

Что сделать в Railway:

1. Создать новый проект: `New Project` -> `Deploy from GitHub repo`
2. Выбрать репозиторий `canibeaieng/bogoteem`
3. В разделе `Variables` добавить:
	- `BOT_TOKEN` = токен бота
	- `PROXY_URL` = прокси, только если Railway будет ходить в сеть через прокси
4. Нажать `Deploy`

После этого Railway будет автоматически обновлять бота после каждого push в ветку `main`.
