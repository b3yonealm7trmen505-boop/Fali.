import os
import discord
from discord.ext import commands
import wavelink

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True

LAVALINK_URI = "http://YOUR_LAVALINK_HOST:2333"
LAVALINK_PASSWORD = "YOUR_LAVALINK_PASSWORD"


class MusicBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        node = wavelink.Node(
            uri=LAVALINK_URI,
            password=LAVALINK_PASSWORD,
        )
        await wavelink.Pool.connect(nodes=[node], client=self, cache_capacity=100)


bot = MusicBot()


class PlayerControls(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="إيقاف / تشغيل", style=discord.ButtonStyle.secondary, emoji="⏯️")
    async def pause_resume(self, interaction: discord.Interaction, button: discord.ui.Button):
        player: wavelink.Player = interaction.guild.voice_client
        if not player:
            return await interaction.response.send_message("البوت مو في روم صوتي.", ephemeral=True)
        await player.pause(not player.paused)
        msg = "تم الإيقاف المؤقت." if player.paused else "تم الاستئناف."
        await interaction.response.send_message(msg, ephemeral=True)

    @discord.ui.button(label="تخطي", style=discord.ButtonStyle.primary, emoji="⏭️")
    async def skip(self, interaction: discord.Interaction, button: discord.ui.Button):
        player: wavelink.Player = interaction.guild.voice_client
        if player and player.playing:
            await player.skip(force=True)
            await interaction.response.send_message("تم التخطي.", ephemeral=True)
        else:
            await interaction.response.send_message("ما فيه شيء للتخطي.", ephemeral=True)

    @discord.ui.button(label="خروج", style=discord.ButtonStyle.danger, emoji="⏹️")
    async def stop_leave(self, interaction: discord.Interaction, button: discord.ui.Button):
        player: wavelink.Player = interaction.guild.voice_client
        if player:
            await player.disconnect()
            await interaction.response.send_message("تم الخروج من الروم.", ephemeral=True)
        else:
            await interaction.response.send_message("البوت طالع أصلاً.", ephemeral=True)


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")


@bot.event
async def on_wavelink_node_ready(payload: wavelink.NodeReadyEventPayload):
    print(f"Lavalink connected: {payload.node.identifier}")


@bot.command()
async def join(ctx):
    if not ctx.author.voice or not ctx.author.voice.channel:
        return await ctx.send("ادخل روم صوتي أول.")
    channel = ctx.author.voice.channel
    if not ctx.voice_client:
        await channel.connect(cls=wavelink.Player)
    else:
        await ctx.voice_client.move_to(channel)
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

    player: wavelink.Player = ctx.voice_client
    if not player:
        player = await ctx.author.voice.channel.connect(cls=wavelink.Player)

    tracks: wavelink.Search = await wavelink.Playable.search(query)
    if not tracks:
        return await ctx.send("ما لقيت المقطع، جرّب اسم أوضح.")

    track = tracks[0]
    if player.playing:
        await player.queue.put_wait(track)
        await ctx.send(f"انضاف للقائمة: **{track.title}**")
    else:
        await player.play(track)
        embed = discord.Embed(
            title="يشغّل الآن",
            description=f"**{track.title}**",
            color=0x2B2D31,
        )
        await ctx.send(embed=embed, view=PlayerControls())


token = os.getenv("DISCORD_TOKEN")
if not token:
    raise RuntimeError("DISCORD_TOKEN is not set in environment variables.")

bot.run(token)
