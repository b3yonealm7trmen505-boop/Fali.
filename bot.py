import os
import discord
from discord.ext import commands
import yt_dlp

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents)

YTDL_OPTS = {
    "format": "bestaudio/best",
    "noplaylist": True,
    "quiet": True,
}

FFMPEG_OPTS = {
    "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    "options": "-vn",
}

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")

@bot.command()
async def play(ctx, *, query: str):
    if not ctx.author.voice:
        return await ctx.send("ادخل روم صوتي أول.")
    vc = ctx.voice_client or await ctx.author.voice.channel.connect()
    with yt_dlp.YoutubeDL(YTDL_OPTS) as ydl:
        info = ydl.extract_info(f"ytsearch:{query}", download=False)["entries"][0]
    source = discord.FFmpegPCMAudio(info["url"], **FFMPEG_OPTS)
    if vc.is_playing():
        vc.stop()
    vc.play(source)
    await ctx.send(f"يشغّل: {info['title']}")

bot.run(os.environ["DISCORD_TOKEN"])
