from __future__ import annotations

import logging
import os

import discord
from discord.ext import commands
from dotenv import load_dotenv


load_dotenv()


def build_bot() -> commands.Bot:
    intents = discord.Intents.default()
    intents.message_content = True
    intents.guilds = True
    intents.voice_states = True

    prefix = os.getenv("COMMAND_PREFIX", "!")
    return commands.Bot(command_prefix=prefix, intents=intents, help_command=None)


bot = build_bot()


@bot.event
async def on_ready() -> None:
    if bot.user is None:
        return
    logging.info("Logged in as %s (%s)", bot.user, bot.user.id)
    print(f"Bot is online as {bot.user} ({bot.user.id})")


@bot.command(name="help")
async def help_command(ctx: commands.Context[commands.Bot]) -> None:
    prefix = os.getenv("COMMAND_PREFIX", "!")
    lines = [
        "Music bot commands:",
        f"`{prefix}join` - join your voice channel",
        f"`{prefix}play <url or search>` - add a track to the queue",
        f"`{prefix}queue` - show the queue",
        f"`{prefix}skip` - skip the current track",
        f"`{prefix}stop` - clear the queue and stop playback",
        f"`{prefix}leave` - disconnect from voice",
    ]
    await ctx.send("\n".join(lines))


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    async with bot:
        await bot.load_extension("cogs.music")

        token = os.getenv("DISCORD_TOKEN")
        if not token:
            raise RuntimeError("DISCORD_TOKEN is not set in the environment or .env file.")

        await bot.start(token)


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
