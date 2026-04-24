# Discord Music Bot

Простой музыкальный бот для Discord на Python.

## Что умеет

- Подключаться к голосовому каналу пользователя
- Проигрывать музыку по ссылке или поисковому запросу
- Держать очередь треков
- Пропускать трек, останавливать воспроизведение и выходить из канала

## Что понадобится

1. Python 3.10+.
   Для музыкального бота лучше использовать Python 3.12 или 3.13. На Python 3.14 voice-зависимости Discord могут работать нестабильно или не устанавливаться.
2. Установленный `ffmpeg`, доступный из `PATH`.
3. Токен Discord-бота из [Discord Developer Portal](https://discord.com/developers/applications).

## Настройка

1. Создай и активируй виртуальное окружение:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

2. Установи зависимости:

```powershell
pip install -r requirements.txt
```

3. Создай `.env` на основе примера:

```powershell
Copy-Item .env.example .env
```

4. В `.env` укажи:

- `DISCORD_TOKEN` - токен бота
- `COMMAND_PREFIX` - префикс команд, например `!`
- `FFMPEG_PATH` - путь к `ffmpeg`, если он не в `PATH`

## Права и intents

В [Discord Developer Portal](https://discord.com/developers/applications):

1. Открой приложение бота.
2. Перейди в раздел `Bot`.
3. Включи `Message Content Intent`.
4. Выдай боту права `View Channels`, `Send Messages`, `Connect`, `Speak`.

## Запуск

```powershell
python bot.py
```

## Команды

- `!join`
- `!play never gonna give you up`
- `!play https://www.youtube.com/watch?v=dQw4w9WgXcQ`
- `!queue`
- `!skip`
- `!stop`
- `!leave`

Если используешь другой префикс, замени `!` на свой.
