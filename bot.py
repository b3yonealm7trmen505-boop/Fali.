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
async def join(ctx):
    if not ctx.author.voice or not ctx.author.voice.channel:
        return await ctx.send("ادخل روم صوتي أول.")
    channel = ctx.author.voice.channel
    if ctx.voice_client:
        await ctx.voice_client.move_to(channel)
    else:
        await channel.connect()
    await ctx.send(f"دخلت {channel.name}")


@bot.command()
async def leave(ctx):
    if ctx.voice_client:
        await ctx.voice_client.disconnect()
        return await ctx.send("طلعت من الروم.")
    await ctx.send("أنا مو في روم صوتي.")


@bot.command()
async def play(ctx, *, query: str):
    if not ctx.author.voice or not ctx.author.voice.channel:
        return await ctx.send("ادخل روم صوتي أول.")

    channel = ctx.author.voice.channel
    if not ctx.voice_client:
        await channel.connect()
    elif ctx.voice_client.channel != channel:
        await ctx.voice_client.move_to(channel)

    await ctx.send(f"جاري البحث عن: {query}")

    with yt_dlp.YoutubeDL(YTDL_OPTS) as ydl:
        search = query if query.startswith("http") else f"ytsearch:{query}"
        info = ydl.extract_info(search, download=False)
        if "entries" in info:
            info = info["entries"][0]
        url = info["url"]
        title = info.get("title", "المقطع")

    source = discord.FFmpegPCMAudio(url, **FFMPEG_OPTS)

    def after_play(error):
        if error:
            print(f"Player error: {error}")

    if ctx.voice_client.is_playing():
        ctx.voice_client.stop()

    ctx.voice_client.play(source, after=after_play)
    await ctx.send(f"يشغّل الآن: {title}")


token = os.getenv("DISCORD_TOKEN")
if not token:
    raise RuntimeError("DISCORD_TOKEN is not set in environment variables.")

bot.run(token)
