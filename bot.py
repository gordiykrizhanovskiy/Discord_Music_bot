from __future__ import annotations

import logging
import os

import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv


load_dotenv()


class MusicBot(commands.Bot):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.synced = False

    async def setup_hook(self) -> None:
        await self.load_extension("cogs.music")


def build_bot() -> MusicBot:
    intents = discord.Intents.default()
    intents.guilds = True
    intents.voice_states = True

    prefix = os.getenv("COMMAND_PREFIX", "!")
    return MusicBot(command_prefix=prefix, intents=intents, help_command=None)


bot = build_bot()


@bot.event
async def on_ready() -> None:
    if bot.user is None:
        return

    if not bot.synced:
        for guild in bot.guilds:
            bot.tree.copy_global_to(guild=guild)
            await bot.tree.sync(guild=guild)
        bot.synced = True

    logging.info("Logged in as %s (%s)", bot.user, bot.user.id)
    print(f"Bot is online as {bot.user} ({bot.user.id})")


@bot.hybrid_command(name="help", description="Show the available music commands")
@app_commands.describe()
async def help_command(ctx: commands.Context[commands.Bot]) -> None:
    lines = [
        "Пиши `/play` и не стесняйся своих музыкальных ошибок.",
        "Включаю всё: от хитов детства до треков, за которые потом стыдно.",
        "Очередь принимается без осуждения. Почти.",
        "",
        "`/join` - залетаю в твой войс",
        "`/play <url or search>` - пихаю трек в очередь",
        "`/queue` - показываю, кто тут музыкально согрешил",
        "`/skip` - сливаю текущий трек без объяснений",
        "`/stop` - прикрываю музыкальную лавочку",
        "`/leave` - отстыковываюсь от этого разврата",
    ]
    await ctx.send("\n".join(lines))


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    async with bot:
        token = os.getenv("DISCORD_TOKEN")
        if not token:
            raise RuntimeError("DISCORD_TOKEN is not set in the environment or .env file.")

        await bot.start(token)


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
