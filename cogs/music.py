from __future__ import annotations

import asyncio
import contextlib
import os
import random
import shutil
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import discord
from discord import app_commands
from discord.ext import commands
import yt_dlp


YTDL_FORMAT_OPTIONS: dict[str, Any] = {
    "format": "bestaudio/best",
    "noplaylist": True,
    "quiet": True,
    "default_search": "ytsearch1",
    "source_address": "0.0.0.0",
    "skip_download": True,
}

FFMPEG_OPTIONS = {
    "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    "options": "-vn",
}

ENTRANCE_SOUND_MAP = {
    "pesnaboi": "sounds/pesnaboi.mp3",
    "g0r93y": "sounds/g0r93y.mp3",
    "magml": "sounds/magml.mp3",
    "god_of_fools": "sounds/god_of_fools.mp3",
    "panporoshenko": "sounds/panporoshenko.mp3",
}

ENTRANCE_SOUND_COOLDOWN_SECONDS = 45
QUEUE_MONOPOLY_THRESHOLD = 3
REPEAT_TRACK_THRESHOLD = 3
REPEAT_TRACK_WINDOW = 3

SUSPICIOUS_QUERY_KEYWORDS = {
    "nightcore",
    "slowed",
    "slowed + reverb",
    "bass boosted",
    "phonk sigma",
    "sigma phonk",
}

ROUGH_QUERY_HINTS = {
    "yor",
    "yorh",
    "wana",
    "wannaa",
    "pley",
    "plai",
    "musc",
    "muscik",
    "muisc",
}

SUSPICIOUS_TRACK_MESSAGES = [
    "Обнаружена аудио-мутация.",
    "Трек был испорчен, но ещё подаёт признаки жизни.",
    "Вижу, ты любишь, когда звук страдает.",
]

ROUGH_QUERY_MESSAGES = [
    "Понял, ты хотел сказать одно, а написал как после трёх бокалов.",
    "Запрос принят. Орфография унижена, но смысл я вынул.",
    "Ты ввёл это так, будто пальцы скользили по клавиатуре от страсти.",
    "Понял с полустона. Печатал явно не трезвый внутренний диджей.",
    "Запрос выглядит помятым, но я попробую его музыкально оживить.",
    "Перевожу с языка пьяной клавиатуры на человеческий.",
    "Ты хотел трек, а получилось признание в слабости.",
    "Кривой запрос обнаружен. Нейросексуальная дешифровка запущена.",
    "Вижу, буквы разъехались, но желание включить это осталось твёрдым.",
    "Ты написал это так, будто у тебя рука дрожала от предвкушения.",
    "Запрос корявый, но похоть к этому треку читается уверенно.",
    "Похоже, ты печатал одной рукой. Второй, видимо, держал вайб.",
]

QUEUE_MONOPOLY_MESSAGES = [
    "Уймись, музыкальный извращенец, дай другим тоже опозориться.",
    "Полегче, диджей-онанист. Очередь не только для твоих фантазий.",
    "Ты уже оседлал AUX как личную игрушку. Передай дальше.",
    "Ещё один трек подряд, и это уже музыкальное домогательство к серверу.",
    "Притормози. Ты не ставишь музыку, ты душишь коллектив своим вайбом.",
    "Очередь не твоя личная кровать для аудио-экспериментов.",
    "Монополия на кринж не одобрена. Дай другим тоже вставить своё безобразие.",
    "Твой музыкальный напор уже выглядит неприлично.",
    "Сбавь темп, герой плейлиста. Тут коллективное унижение, а не сольный номер.",
    "Ты уже так глубоко в очереди, что бот начинает ревновать.",
    "Ещё один твой трек подряд, и я официально назову это насилием над демократией.",
    "Отпусти очередь. Она не обязана удовлетворять только твои музыкальные позывы.",
    "SinHui, ты опять разлёгся на очереди всем телом.",
    "SinHui lock активирован: сервер понял, что тебе хорошо, но другим тоже хочется страдать.",
    "SinHui, оставь место чужим музыкальным травмам.",
]

GENERIC_REPEAT_MESSAGES = [
    "Опять? Вас реально так вставляет именно это?",
    "Тот же трек снова. Вы его любите или он вас шантажирует?",
    "Повтор за повтором. Похоже, кто-то музыкально залип в одной позе.",
    "Сервер зафиксировал рецидив. Трек снова пролез без очереди в ваше сердце и нам в уши.",
    "Повторная аудио-интимность обнаружена.",
]

SPECIAL_REPEAT_MESSAGES = {
    "привет андрей": [
        'Опять "Привет, Андрей"? Вас там кто-то держит в заложниках у телевизора?',
        'Третий заход на "Привет, Андрей". Это уже не вкус, это диагноз.',
        'Вы опять ласкаете очередь этим "Привет, Андрей". Имейте совесть, хотя бы музыкальную.',
        'Снова "Привет, Андрей". Сервер уже начал подпевать против своей воли.',
        'Если ещё раз включите "Привет, Андрей", бот начнёт требовать моральную компенсацию.',
        'У очереди опять флешбеки с "Привет, Андрей".',
        'Да вы не слушаете музыку, вы насаживаете "Привет, Андрей" на всё живое.',
        'Сервер понял, что вам нравится "Привет, Андрей". Не надо вталкивать это глубже.',
        'Этот сервер настолько близок к "Привет, Андрей", что уже пора знакомить с родителями.',
        'У вас не плейлист, а культ "Привет, Андрей".',
    ],
    "ordinary": [
        'Снова "Ordinary". Ничего ordinary в вашей одержимости уже нет.',
        'Это уже не "Ordinary", а хроническое состояние очереди.',
        'Третий раз подряд "Ordinary". Очень необычно для песни с таким названием.',
        'Вы так часто ставите "Ordinary", будто пытаетесь сделать её религией.',
        'Опять "Ordinary". Да у вас с этим треком уже токсичные отношения.',
        'Снова "Ordinary". Не ordinary уже только степень вашей фиксации.',
        'Да сколько можно ласкать одну и ту же "Ordinary"?',
    ],
    "свежий бинт 2": [
        'О, опять "Свежий бинт 2". Уши будут перевязаны, но не спасены.',
        'Снова "Свежий бинт 2". Кто-то любит, когда звук пахнет подвалом и болью.',
        'В очереди опять свежий бинт. А нужен уже свежий психотерапевт.',
    ],
}

SBU_TRACK_MESSAGES = [
    "Что за вами уже выезжает СБУ.",
    "Трек принят. СБУ уже прогревает мотор.",
    "Запрос засчитан. Пожалуйста, не отходите от военкомата и телефона.",
    "Слишком политизированный вайб. СБУ заинтересовалась.",
    "Этот трек поставлен на особый контроль.",
    "После такого запроса у сервера появился личный куратор.",
]


@dataclass(slots=True)
class Track:
    title: str
    requested_by: str
    webpage_url: str | None = None
    stream_url: str | None = None
    local_path: str | None = None

    @property
    def is_local(self) -> bool:
        return self.local_path is not None


class MusicQueue:
    def __init__(self) -> None:
        self.items: asyncio.Queue[Track] = asyncio.Queue()

    async def put(self, track: Track) -> None:
        await self.items.put(track)

    def prepend(self, track: Track) -> None:
        self.items.put_nowait(track)
        self.items._queue.rotate(1)

    async def get(self) -> Track:
        return await self.items.get()

    def task_done(self) -> None:
        self.items.task_done()

    def clear(self) -> None:
        while not self.items.empty():
            with contextlib.suppress(asyncio.QueueEmpty):
                self.items.get_nowait()
                self.items.task_done()

    def snapshot(self) -> list[Track]:
        return list(self.items._queue)


class GuildMusicState:
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.queue = MusicQueue()
        self.voice_client: discord.VoiceClient | None = None
        self.current: Track | None = None
        self.next_track = asyncio.Event()
        self.player_task = bot.loop.create_task(self.player_loop())

    async def player_loop(self) -> None:
        await self.bot.wait_until_ready()
        ffmpeg_executable = os.getenv("FFMPEG_PATH", "ffmpeg")

        while not self.bot.is_closed():
            self.next_track.clear()
            track = await self.queue.get()
            self.current = track

            if self.voice_client is None:
                self.queue.task_done()
                self.current = None
                continue

            source_input = track.local_path if track.is_local else track.stream_url
            if not source_input:
                self.queue.task_done()
                self.current = None
                continue

            try:
                source = discord.FFmpegPCMAudio(
                    source_input,
                    executable=ffmpeg_executable,
                    before_options=FFMPEG_OPTIONS["before_options"] if not track.is_local else None,
                    options=FFMPEG_OPTIONS["options"],
                )
            except Exception as error:
                print(f"FFmpeg startup error: {error}")
                self.queue.task_done()
                self.current = None
                continue

            def after_playback(error: Exception | None) -> None:
                if error:
                    print(f"Playback error: {error}")
                self.bot.loop.call_soon_threadsafe(self.next_track.set)

            self.voice_client.play(source, after=after_playback)
            await self.next_track.wait()
            self.queue.task_done()
            self.current = None

    async def cleanup(self) -> None:
        self.queue.clear()
        if self.voice_client and self.voice_client.is_connected():
            await self.voice_client.disconnect()
        self.player_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await self.player_task


class MusicCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.ytdl = yt_dlp.YoutubeDL(self.build_ytdl_options())
        self.states: dict[int, GuildMusicState] = {}
        self.last_entrance_played: dict[tuple[int, str], float] = {}
        self.recent_titles: dict[int, deque[str]] = {}
        self.user_streaks: dict[int, tuple[int | None, int]] = {}

    def build_ytdl_options(self) -> dict[str, Any]:
        options = dict(YTDL_FORMAT_OPTIONS)

        cookie_file = os.getenv("YTDLP_COOKIE_FILE")
        if not cookie_file and Path("/app/cookies.txt").is_file():
            cookie_file = "/app/cookies.txt"
        if cookie_file:
            options["cookiefile"] = cookie_file

        browser_spec = os.getenv("YTDLP_COOKIES_FROM_BROWSER")
        if browser_spec:
            options["cookiesfrombrowser"] = tuple(part for part in browser_spec.split(":") if part)

        return options

    def cookie_status(self) -> str:
        cookie_file = os.getenv("YTDLP_COOKIE_FILE")
        if not cookie_file and Path("/app/cookies.txt").is_file():
            cookie_file = "/app/cookies.txt"
        if not cookie_file:
            return "not_configured"
        path = Path(cookie_file)
        if not path.is_file():
            return "missing"
        try:
            first_line = path.read_text(encoding="utf-8", errors="replace").splitlines()[0]
        except (OSError, IndexError):
            return "invalid"
        if first_line not in {"# HTTP Cookie File", "# Netscape HTTP Cookie File"}:
            return "invalid"
        return "ready"

    def humanize_ytdlp_error(self, message: str) -> str:
        if (
            "Sign in to confirm you" in message
            or "Use --cookies-from-browser or --cookies" in message
            or "confirm your age" in message
            or "age-restricted" in message
        ):
            status = self.cookie_status()
            if status == "not_configured":
                return "YouTube запросил авторизацию. Переменная `YTDLP_COOKIE_FILE` не задана."
            if status == "missing":
                return "YouTube запросил авторизацию, но файл из `YTDLP_COOKIE_FILE` не найден в контейнере."
            if status == "invalid":
                return "Cookie-файл пуст или не в Netscape/Mozilla-формате."
            return "YouTube отклонил cookies: скорее всего, они устарели. Экспортируй их заново."

        if "The requested site is known to use DRM protection" in message:
            return "Этот источник защищён DRM, бот не сможет его воспроизвести."

        return message

    def cog_unload(self) -> None:
        for state in self.states.values():
            self.bot.loop.create_task(state.cleanup())

    def get_state(self, guild_id: int) -> GuildMusicState:
        state = self.states.get(guild_id)
        if state is None:
            state = GuildMusicState(self.bot)
            self.states[guild_id] = state
        return state

    def normalize_name(self, value: str | None) -> str:
        return (value or "").strip().lower()

    def normalize_text(self, value: str | None) -> str:
        normalized = self.normalize_name(value)
        for symbol in ("—", "-", "_", ".", ",", "!", "?", ":", ";", "\"", "'", "(", ")"):
            normalized = normalized.replace(symbol, " ")
        return " ".join(normalized.split())

    def is_url(self, query: str) -> bool:
        parsed = urlparse(query.strip())
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)

    def is_suspicious_query(self, query: str) -> bool:
        lowered = self.normalize_text(query)
        return any(keyword in lowered for keyword in SUSPICIOUS_QUERY_KEYWORDS)

    def is_rough_query(self, query: str) -> bool:
        if self.is_url(query):
            return False

        normalized = self.normalize_text(query)
        tokens = normalized.split()

        if any(token in ROUGH_QUERY_HINTS for token in tokens):
            return True

        if "i wanna be yor" in normalized:
            return True

        short_tokens = sum(1 for token in tokens if len(token) <= 2)
        return len(tokens) >= 3 and short_tokens >= 2

    def resolve_repeat_message(self, normalized_title: str) -> str:
        for pattern, messages in SPECIAL_REPEAT_MESSAGES.items():
            if pattern in normalized_title:
                return random.choice(messages)
        return random.choice(GENERIC_REPEAT_MESSAGES)

    def update_repeat_state(self, guild_id: int, track_title: str) -> str | None:
        normalized_title = self.normalize_text(track_title)
        history = self.recent_titles.setdefault(guild_id, deque(maxlen=REPEAT_TRACK_WINDOW))
        history.append(normalized_title)

        if len(history) < REPEAT_TRACK_THRESHOLD:
            return None

        if len(set(history)) == 1:
            return self.resolve_repeat_message(normalized_title)

        return None

    def update_user_streak(self, guild_id: int, user_id: int) -> str | None:
        last_user_id, streak = self.user_streaks.get(guild_id, (None, 0))
        if last_user_id == user_id:
            streak += 1
        else:
            streak = 1

        self.user_streaks[guild_id] = (user_id, streak)
        if streak >= QUEUE_MONOPOLY_THRESHOLD:
            return random.choice(QUEUE_MONOPOLY_MESSAGES)
        return None

    def resolve_entrance_sound(self, member: discord.Member) -> str | None:
        candidates = {
            self.normalize_name(member.name),
            self.normalize_name(member.display_name),
            self.normalize_name(getattr(member, "global_name", None)),
        }

        for candidate in candidates:
            if candidate in ENTRANCE_SOUND_MAP:
                return ENTRANCE_SOUND_MAP[candidate]

        return None

    def should_play_entrance(self, guild_id: int, member_key: str) -> bool:
        cooldown_key = (guild_id, member_key)
        now = time.time()
        last = self.last_entrance_played.get(cooldown_key, 0.0)
        if now - last < ENTRANCE_SOUND_COOLDOWN_SECONDS:
            return False

        self.last_entrance_played[cooldown_key] = now
        return True

    async def ensure_voice(self, ctx: commands.Context[commands.Bot]) -> GuildMusicState:
        if ctx.guild is None:
            raise commands.NoPrivateMessage()

        if not isinstance(ctx.author, discord.Member) or ctx.author.voice is None:
            raise commands.CommandError("Сначала зайди в голосовой канал.")

        state = self.get_state(ctx.guild.id)
        channel = ctx.author.voice.channel

        if state.voice_client is None or not state.voice_client.is_connected():
            state.voice_client = await channel.connect()
        elif state.voice_client.channel != channel:
            await state.voice_client.move_to(channel)

        return state

    def resolve_ffmpeg_path(self) -> str:
        configured = os.getenv("FFMPEG_PATH", "ffmpeg")
        if os.path.isabs(configured) and os.path.exists(configured):
            return configured

        resolved = shutil.which(configured)
        if resolved:
            return resolved

        fallback = shutil.which("ffmpeg")
        if fallback:
            return fallback

        raise commands.CommandError(
            "Не найден ffmpeg. Укажи полный путь в FFMPEG_PATH, например "
            "`C:\\Users\\<user>\\AppData\\Local\\Microsoft\\WinGet\\Links\\ffmpeg.exe`."
        )

    async def extract_track(self, query: str, requested_by: str) -> Track:
        loop = asyncio.get_running_loop()
        try:
            data = await loop.run_in_executor(None, lambda: self.ytdl.extract_info(query, download=False))
        except yt_dlp.utils.DownloadError as error:
            raise commands.CommandError(self.humanize_ytdlp_error(str(error))) from error

        if "entries" in data:
            data = data["entries"][0]

        return Track(
            title=data.get("title", "Unknown title"),
            webpage_url=data.get("webpage_url", query),
            stream_url=data["url"],
            requested_by=requested_by,
        )

    async def queue_entrance_sound(self, member: discord.Member, channel: discord.VoiceChannel) -> None:
        sound_relative = self.resolve_entrance_sound(member)
        if not sound_relative:
            return

        member_key = self.normalize_name(member.name)
        if not self.should_play_entrance(member.guild.id, member_key):
            return

        state = self.get_state(member.guild.id)

        if state.voice_client is None or not state.voice_client.is_connected():
            state.voice_client = await channel.connect()
        elif state.voice_client.channel != channel:
            await state.voice_client.move_to(channel)

        sound_path = Path(__file__).resolve().parent.parent / sound_relative
        if not sound_path.exists():
            print(f"Entrance sound not found: {sound_path}")
            return

        if state.current and state.current.title.startswith("entrance:"):
            return

        entrance_track = Track(
            title=f"entrance:{member.display_name}",
            requested_by="system",
            local_path=str(sound_path),
        )

        if state.current is not None:
            state.queue.prepend(state.current)

        state.queue.prepend(entrance_track)

        if state.voice_client.is_playing() or state.voice_client.is_paused():
            state.voice_client.stop()

    @commands.hybrid_command(name="join", description="Join your current voice channel")
    async def join(self, ctx: commands.Context[commands.Bot]) -> None:
        state = await self.ensure_voice(ctx)
        channel_name = state.voice_client.channel.name if state.voice_client else "voice"
        await ctx.send(f"Подсосался к `{channel_name}`. Готов развращать плейлист.")

    @commands.hybrid_command(name="play", description="Play a song from a link or search query")
    @app_commands.describe(query="A YouTube link or a search phrase")
    async def play(self, ctx: commands.Context[commands.Bot], *, query: str) -> None:
        ffmpeg_path = self.resolve_ffmpeg_path()
        state = await self.ensure_voice(ctx)
        query_normalized = self.normalize_text(query)

        pre_messages: list[str] = []
        if "вставай донбас" in query_normalized or "вставай донбасс" in query_normalized:
            pre_messages.append(random.choice(SBU_TRACK_MESSAGES))
        if self.is_suspicious_query(query):
            pre_messages.append(" ".join(SUSPICIOUS_TRACK_MESSAGES))
        if self.is_rough_query(query):
            pre_messages.append(random.choice(ROUGH_QUERY_MESSAGES))

        async with ctx.typing():
            track = await self.extract_track(query, ctx.author.display_name)

        os.environ["FFMPEG_PATH"] = ffmpeg_path
        await state.queue.put(track)

        followup_messages: list[str] = []
        if ctx.guild is not None:
            monopoly_message = self.update_user_streak(ctx.guild.id, ctx.author.id)
            if monopoly_message:
                followup_messages.append(monopoly_message)

            repeat_message = self.update_repeat_state(ctx.guild.id, track.title)
            if repeat_message:
                followup_messages.append(repeat_message)

        if state.current is None and not state.voice_client.is_playing():
            queue_message = f"Засасываю в очередь и сразу пускаю: **{track.title}**"
        else:
            queue_message = f"Засасываю в очередь: **{track.title}**"

        all_messages = pre_messages + [queue_message] + followup_messages
        await ctx.send("\n".join(all_messages))

    @commands.hybrid_command(name="queue", description="Show the current queue")
    async def queue(self, ctx: commands.Context[commands.Bot]) -> None:
        if ctx.guild is None:
            return

        state = self.get_state(ctx.guild.id)
        queued = state.queue.snapshot()

        lines: list[str] = []
        if state.current:
            lines.append(f"Сейчас ублажает уши: **{state.current.title}**")

        if queued:
            lines.extend(
                f"{index}. {track.title} - запросил {track.requested_by}"
                for index, track in enumerate(queued, start=1)
            )
        elif not state.current:
            lines.append("Очередь пуста. Никто пока не признался в своих музыкальных слабостях.")

        await ctx.send("\n".join(lines))

    @commands.hybrid_command(name="skip", description="Skip the current track")
    async def skip(self, ctx: commands.Context[commands.Bot]) -> None:
        if ctx.guild is None:
            return

        state = self.get_state(ctx.guild.id)
        if state.voice_client is None or not state.voice_client.is_playing():
            raise commands.CommandError("Сейчас ничего не играет. Сливать пока некого.")

        current_title = state.current.title if state.current else "Текущий трек"
        state.voice_client.stop()
        await ctx.send(f"Слили без объяснений: **{current_title}**")

    @commands.hybrid_command(name="stop", description="Stop playback and clear the queue")
    async def stop(self, ctx: commands.Context[commands.Bot]) -> None:
        if ctx.guild is None:
            return

        state = self.get_state(ctx.guild.id)
        state.queue.clear()
        if state.voice_client and state.voice_client.is_playing():
            state.voice_client.stop()

        await ctx.send("Музыкальная лавочка прикрыта.")

    @commands.hybrid_command(name="leave", description="Disconnect from voice")
    async def leave(self, ctx: commands.Context[commands.Bot]) -> None:
        if ctx.guild is None:
            return

        state = self.get_state(ctx.guild.id)
        state.queue.clear()

        if state.voice_client and state.voice_client.is_connected():
            await state.voice_client.disconnect()
            state.voice_client = None

        await ctx.send("Отсоединился, чтобы не видеть этот плейлист.")

    @commands.Cog.listener()
    async def on_voice_state_update(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ) -> None:
        if member.bot or member.guild is None:
            return

        joined_channel = after.channel is not None and before.channel != after.channel
        if joined_channel and isinstance(after.channel, discord.VoiceChannel):
            await self.queue_entrance_sound(member, after.channel)

        state = self.states.get(member.guild.id)
        if state is None or state.voice_client is None or not state.voice_client.is_connected():
            return

        voice_channel = state.voice_client.channel
        if before.channel == voice_channel and after.channel != voice_channel:
            humans_left = [m for m in voice_channel.members if not m.bot]
            if not humans_left:
                state.queue.clear()
                await state.voice_client.disconnect()
                state.voice_client = None

    @join.error
    @play.error
    @queue.error
    @skip.error
    @stop.error
    @leave.error
    async def music_command_error(
        self,
        ctx: commands.Context[commands.Bot],
        error: commands.CommandError,
    ) -> None:
        original = getattr(error, "original", error)
        await ctx.send(f"Ошибка: {original}")


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(MusicCog(bot))
