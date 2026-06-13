from __future__ import annotations

import asyncio
import contextlib
import os
import shutil
from dataclasses import dataclass
from typing import Any

import discord
from discord.ext import commands
import yt_dlp


YTDL_FORMAT_OPTIONS: dict[str, Any] = {
    "format": "bestaudio/best",
    "noplaylist": True,
    "quiet": True,
    "default_search": "ytsearch",
    "source_address": "0.0.0.0",
    "skip_download": True,
}

FFMPEG_OPTIONS = {
    "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    "options": "-vn",
}


@dataclass(slots=True)
class Track:
    title: str
    webpage_url: str
    stream_url: str
    requested_by: str


class MusicQueue:
    def __init__(self) -> None:
        self.items: asyncio.Queue[Track] = asyncio.Queue()

    async def put(self, track: Track) -> None:
        await self.items.put(track)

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

            try:
                source = discord.FFmpegPCMAudio(
                    track.stream_url,
                    executable=ffmpeg_executable,
                    before_options=FFMPEG_OPTIONS["before_options"],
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

    def build_ytdl_options(self) -> dict[str, Any]:
        options = dict(YTDL_FORMAT_OPTIONS)

        cookie_file = os.getenv("YTDLP_COOKIE_FILE")
        if cookie_file:
            options["cookiefile"] = cookie_file

        browser_spec = os.getenv("YTDLP_COOKIES_FROM_BROWSER")
        if browser_spec:
            options["cookiesfrombrowser"] = tuple(part for part in browser_spec.split(":") if part)

        return options

    def humanize_ytdlp_error(self, message: str) -> str:
        if (
            "Sign in to confirm you" in message
            or "Use --cookies-from-browser or --cookies" in message
            or "confirm your age" in message
            or "age-restricted" in message
        ):
            return (
                "YouTube требует авторизацию для этого трека. Добавь `cookies.txt` от своего "
                "аккаунта и укажи `YTDLP_COOKIE_FILE=/path/to/cookies.txt` в `.env`."
            )

        if "The requested site is known to use DRM protection" in message:
            return "Этот источник защищен DRM, бот не сможет его воспроизвести."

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

    async def ensure_voice(
        self,
        ctx: commands.Context[commands.Bot],
    ) -> GuildMusicState:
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

    @commands.command(name="join")
    async def join(self, ctx: commands.Context[commands.Bot]) -> None:
        state = await self.ensure_voice(ctx)
        channel_name = state.voice_client.channel.name if state.voice_client else "voice"
        await ctx.send(f"Подключился к `{channel_name}`.")

    @commands.command(name="play")
    async def play(self, ctx: commands.Context[commands.Bot], *, query: str) -> None:
        ffmpeg_path = self.resolve_ffmpeg_path()
        state = await self.ensure_voice(ctx)
        async with ctx.typing():
            track = await self.extract_track(query, ctx.author.display_name)

        os.environ["FFMPEG_PATH"] = ffmpeg_path
        await state.queue.put(track)

        if state.current is None and not state.voice_client.is_playing():
            await ctx.send(f"Запускаю: **{track.title}**")
        else:
            await ctx.send(f"Добавил в очередь: **{track.title}**")

    @commands.command(name="queue")
    async def queue(self, ctx: commands.Context[commands.Bot]) -> None:
        if ctx.guild is None:
            return

        state = self.get_state(ctx.guild.id)
        queued = state.queue.snapshot()

        lines: list[str] = []
        if state.current:
            lines.append(f"Сейчас играет: **{state.current.title}**")

        if queued:
            lines.extend(
                f"{index}. {track.title} — запросил {track.requested_by}"
                for index, track in enumerate(queued, start=1)
            )
        elif not state.current:
            lines.append("Очередь пуста.")

        await ctx.send("\n".join(lines))

    @commands.command(name="skip")
    async def skip(self, ctx: commands.Context[commands.Bot]) -> None:
        if ctx.guild is None:
            return

        state = self.get_state(ctx.guild.id)
        if state.voice_client is None or not state.voice_client.is_playing():
            raise commands.CommandError("Сейчас ничего не играет.")

        current_title = state.current.title if state.current else "Текущий трек"
        state.voice_client.stop()
        await ctx.send(f"Пропустил: **{current_title}**")

    @commands.command(name="stop")
    async def stop(self, ctx: commands.Context[commands.Bot]) -> None:
        if ctx.guild is None:
            return

        state = self.get_state(ctx.guild.id)
        state.queue.clear()
        if state.voice_client and state.voice_client.is_playing():
            state.voice_client.stop()

        await ctx.send("Остановил воспроизведение и очистил очередь.")

    @commands.command(name="leave")
    async def leave(self, ctx: commands.Context[commands.Bot]) -> None:
        if ctx.guild is None:
            return

        state = self.get_state(ctx.guild.id)
        state.queue.clear()

        if state.voice_client and state.voice_client.is_connected():
            await state.voice_client.disconnect()
            state.voice_client = None

        await ctx.send("Отключился от голосового канала.")

    @commands.Cog.listener()
    async def on_voice_state_update(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ) -> None:
        if member.bot or member.guild is None:
            return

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
