import asyncio
import os
import discord
from discord.ext import commands
import yt_dlp

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents)

DIRECT_EXTS = (".mp3", ".ogg", ".wav", ".m4a", ".aac", ".flac", ".opus")

YTDL_OPTS = {
    "format": "bestaudio/best",
    "noplaylist": True,
    "quiet": True,
    "no_warnings": True,
    "socket_timeout": 12,
}

FFMPEG_OPTS = {
    "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    "options": "-vn",
}

queues = {}
current_track = {}


def get_queue(guild_id: int):
    return queues.setdefault(guild_id, [])


def is_direct_audio_url(text: str) -> bool:
    clean = text.split("?", 1)[0].lower()
    return clean.startswith(("http://", "https://")) and clean.endswith(DIRECT_EXTS)


async def fetch_track(query: str):
    q = query.strip()
    if is_direct_audio_url(q):
        return {
            "title": q.rsplit("/", 1)[-1] or "مقطع صوتي مباشر",
            "url": q,
            "webpage_url": q,
        }

    cleaned = q.replace("فيديو كليب)", "").replace("|", " ").strip()
    search = cleaned if cleaned.startswith("http") else f"ytsearch1:{cleaned}"

    def _extract():
        with yt_dlp.YoutubeDL(YTDL_OPTS) as ydl:
            info = ydl.extract_info(search, download=False)
            if "entries" in info and info["entries"]:
                info = info["entries"][0]
            if not info or not info.get("url"):
                raise RuntimeError("no_stream")
            return {
                "title": info.get("title", "مقطع صوتي"),
                "url": info["url"],
                "webpage_url": info.get("webpage_url", ""),
            }

    loop = asyncio.get_running_loop()
    return await asyncio.wait_for(loop.run_in_executor(None, _extract), timeout=25)


class PlayerControls(discord.ui.View):
    def __init__(self, guild_id: int):
        super().__init__(timeout=None)
        self.guild_id = guild_id

    @discord.ui.button(label="إيقاف / تشغيل", style=discord.ButtonStyle.secondary, emoji="⏯️")
    async def pause_resume(self, interaction: discord.Interaction, button: discord.ui.Button):
        vc = interaction.guild.voice_client
        if not vc:
            return await interaction.response.send_message("البوت مو في روم صوتي.", ephemeral=True)
        if vc.is_paused():
            vc.resume()
            await interaction.response.send_message("تم الاستئناف.", ephemeral=True)
        elif vc.is_playing():
            vc.pause()
            await interaction.response.send_message("تم الإيقاف المؤقت.", ephemeral=True)
        else:
            await interaction.response.send_message("ما فيه مقطع شغال.", ephemeral=True)

    @discord.ui.button(label="تخطي", style=discord.ButtonStyle.primary, emoji="⏭️")
    async def skip(self, interaction: discord.Interaction, button: discord.ui.Button):
        vc = interaction.guild.voice_client
        if vc and (vc.is_playing() or vc.is_paused()):
            vc.stop()
            await interaction.response.send_message("تم التخطي.", ephemeral=True)
        else:
            await interaction.response.send_message("ما فيه شيء للتخطي.", ephemeral=True)

    @discord.ui.button(label="إعادة", style=discord.ButtonStyle.secondary, emoji="🔁")
    async def replay(self, interaction: discord.Interaction, button: discord.ui.Button):
        track = current_track.get(self.guild_id)
        vc = interaction.guild.voice_client
        if not track or not vc:
            return await interaction.response.send_message("ما فيه مقطع لإعادته.", ephemeral=True)
        get_queue(self.guild_id).insert(0, track)
        if vc.is_playing() or vc.is_paused():
            vc.stop()
        await interaction.response.send_message("تمت إعادة المقطع للقائمة.", ephemeral=True)

    @discord.ui.button(label="خروج", style=discord.ButtonStyle.danger, emoji="⏹️")
    async def stop_leave(self, interaction: discord.Interaction, button: discord.ui.Button):
        queues[self.guild_id] = []
        current_track.pop(self.guild_id, None)
        vc = interaction.guild.voice_client
        if vc:
            await vc.disconnect()
            await interaction.response.send_message("تم الإيقاف والخروج.", ephemeral=True)
        else:
            await interaction.response.send_message("البوت طالع أصلاً.", ephemeral=True)


async def play_next(ctx):
    queue = get_queue(ctx.guild.id)
    vc = ctx.voice_client
    if not vc or not vc.is_connected() or not queue:
        return

    track = queue.pop(0)
    current_track[ctx.guild.id] = track
    source = discord.FFmpegPCMAudio(track["url"], **FFMPEG_OPTS)

    def after_play(error):
        if error:
            print(f"Player error: {error}")
        fut = asyncio.run_coroutine_threadsafe(play_next(ctx), bot.loop)
        try:
            fut.result(timeout=10)
        except Exception as e:
            print(f"Queue error: {e}")

    vc.play(source, after=after_play)

    embed = discord.Embed(
        title="يشغّل الآن",
        description=f"[{track['title']}]({track['webpage_url']})" if track["webpage_url"] else track["title"],
        color=0x2B2D31,
    )
    await ctx.send(embed=embed, view=PlayerControls(ctx.guild.id))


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
    queues[ctx.guild.id] = []
    current_track.pop(ctx.guild.id, None)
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

    status_msg = await ctx.send(f"جاري البحث عن: **{query}**...")

    try:
        track = await fetch_track(query)
    except asyncio.TimeoutError:
        return await status_msg.edit(content="انتهت مهلة البحث.")
    except Exception:
        return await status_msg.edit(
            content="يوتيوب حظر الاستضافة حالياً؛ جرّب رابط صوت مباشر (.mp3/.m4a) أو اربط البوت بـ Lavalink."
        )

    queue = get_queue(ctx.guild.id)
    vc = ctx.voice_client

    if vc.is_playing() or vc.is_paused():
        queue.append(track)
        await status_msg.edit(content=f"انضاف للقائمة: **{track['title']}**")
    else:
        await status_msg.delete()
        queue.insert(0, track)
        await play_next(ctx)


token = os.getenv("DISCORD_TOKEN")
if not token:
    raise RuntimeError("DISCORD_TOKEN is not set in environment variables.")

bot.run(token)
