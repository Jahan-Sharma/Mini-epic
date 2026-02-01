import discord
from discord.ext import commands
import random 
import yt_dlp
from collections import deque
from dotenv import load_dotenv
load_dotenv()
import os

TOKEN = os.getenv("MTQ2MzkwODU3NzQ0MDY5NDMzMw.GB-Nmv.AaTCtwb5XsbWFbymSUZXVhxSw1KBHPHN3Cb8HM")


# ---------------- CONFIG ----------------

SPECIAL_REPLIES = {
    1185836562265686066: "Hey boss 😎",
    745881450032922765: "Ah, my favorite human ❤️"
}

DEFAULT_REPLY = "Hey there stranger! how u doing 👋"

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)
# ----------------------------------------


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")


# ---------------- BUTTON VIEW ----------------
class TruthDareView(discord.ui.View):
    def __init__(self, players):
        super().__init__(timeout=None)
        self.players = players

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user not in self.players:
            await interaction.response.send_message(
                "You are not part of this game 😅", ephemeral=True
            )
            return False
        return True

    @discord.ui.button(label="🔁 Next Round", style=discord.ButtonStyle.green)
    async def next_round(self, interaction: discord.Interaction, button: discord.ui.Button):
        asker, receiver = random.sample(self.players, 2)

        await interaction.response.send_message(
            f"🎲 **Truth & Dare – Next Round** 🎲\n\n"
            f"🗣 **Asks (Truth/Dare):** {asker.mention}\n"
            f"🎯 **Receives:** {receiver.mention}",
            view=TruthDareView(self.players)
        )

    @discord.ui.button(label="⛔ Stop Game", style=discord.ButtonStyle.red)
    async def stop_game(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("🛑 **Game Ended!** Thanks for playing 👋")
        self.stop()
# ----------------------------------------------


# ---------------- START COMMAND ----------------
@bot.command()
async def truthdare(ctx):
    players = ctx.message.mentions

    if len(players) < 2:
        await ctx.send("Mention **at least 2 players** to start the game!")
        return

    asker, receiver = random.sample(players, 2)

    await ctx.send(
        f"🎮 **Truth & Dare Game Started!** 🎮\n\n"
        f"🗣 **Asks (Truth/Dare):** {asker.mention}\n"
        f"🎯 **Receives:** {receiver.mention}",
        view=TruthDareView(players)
    )
# ----------------------------------------------


# ---------------- PING RESPONSE ----------------
@bot.event
async def on_message(message):
    if message.author.bot:
        return

    if bot.user in message.mentions:
        user_id = message.author.id

        if user_id in SPECIAL_REPLIES:
            await message.channel.send(
                f"{message.author.mention} {SPECIAL_REPLIES[user_id]}"
            )
        else:
            await message.channel.send(
                f"{message.author.mention} {DEFAULT_REPLY}"
            )

    await bot.process_commands(message)


# --------------------------------------------Misic system--------------------------------------------------------

YDL_OPTIONS = {
    "format": "bestaudio/best",
    "quiet": True,
    "default_search": "ytsearch",
    "extract_flat": False,
    "noplaylist": False
}

FFMPEG_OPTIONS = {
    "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    "options": "-vn"
}


music_queues = {}   # guild_id -> deque
loop_modes = {}     # off | song | queue


# ------------PLAY COMMAND------------------

@bot.command()
async def play(ctx, *, query: str):
    if not ctx.author.voice:
        await ctx.send("❌ Join a voice channel first!")
        return

    vc = ctx.voice_client
    if not vc:
        vc = await ctx.author.voice.channel.connect()

    guild_id = ctx.guild.id
    music_queues.setdefault(guild_id, deque())
    loop_modes.setdefault(guild_id, "off")

    with yt_dlp.YoutubeDL(YDL_OPTIONS) as ydl:
        info = ydl.extract_info(query, download=False)

        songs = []

        # Playlist
        if "entries" in info:
            for entry in info["entries"]:
                songs.append({
                    "title": entry["title"],
                    "url": entry["url"]
                })
        else:
            songs.append({
                "title": info["title"],
                "url": info["url"]
            })

    for song in songs:
        music_queues[guild_id].append(song)

    await ctx.send(f"➕ Added **{len(songs)}** track(s) to queue")

    if not vc.is_playing():
        await play_next(ctx)


#-----------------PLAY NEXT --------------------------

async def play_next(ctx):
    guild_id = ctx.guild.id
    queue = music_queues.get(guild_id)

    if not queue or not ctx.voice_client:
        return

    # Get current song
    song = queue[0]

    source = discord.FFmpegPCMAudio(song["url"], **FFMPEG_OPTIONS)

    def after_playing(error):
        if error:
            print("Playback error:", error)

        async def next_song():
            # LOOP SONG → do nothing (replay same song)
            if loop_modes.get(guild_id) == "song":
                await play_next(ctx)
                return

            # Remove finished song
            if queue:
                queue.popleft()

            # LOOP QUEUE → add song back to end
            if loop_modes.get(guild_id) == "queue":
                queue.append(song)

            if queue:
                await play_next(ctx)

        bot.loop.create_task(next_song())

    ctx.voice_client.play(source, after=after_playing)

    await ctx.send(f"🎶 **Now Playing:** `{song['title']}`")


#------------------SKIP-----------------------

@bot.command()
async def skip(ctx):
    if ctx.voice_client:
        ctx.voice_client.stop()


#------------------LOOP MODE---------------------

@bot.command()
async def loop(ctx, mode: str):
    if mode not in ["off", "song", "queue"]:
        await ctx.send("Modes: `off`, `song`, `queue`")
        return

    loop_modes[ctx.guild.id] = mode
    await ctx.send(f"🔁 Loop mode set to **{mode}**")


#----------------SHUFFLE COMMAND--------------

@bot.command()
async def shuffle(ctx):
    q = music_queues.get(ctx.guild.id)
    if q and len(q) > 1:
        random.shuffle(q)
        await ctx.send("🔀 Queue shuffled!")


@bot.command()
async def queue(ctx):
    q = music_queues.get(ctx.guild.id)

    if not q:
        await ctx.send("Queue is empty 😴")
        return

    msg = "\n".join(
        f"{i+1}. {song['title']}" for i, song in enumerate(q)
    )

    await ctx.send(f"🎶 **Queue:**\n{msg[:1900]}")



#---------------------PAUSE--------------------
@bot.command()
async def pause(ctx):
    if ctx.voice_client and ctx.voice_client.is_playing():
        ctx.voice_client.pause()
        await ctx.send("⏸ Music paused")

#---------------------RESUME--------------------

@bot.command()
async def resume(ctx):
    if ctx.voice_client and ctx.voice_client.is_paused():
        ctx.voice_client.resume()
        await ctx.send("▶ Music resumed")

#-------------------STOP-----------------------

@bot.command()
async def stop(ctx):
    if ctx.voice_client:
        ctx.voice_client.stop()
        await ctx.send("⏹ Music stopped")

#------------------LEAVE----------------------

@bot.command()
async def leave(ctx):
    if ctx.voice_client:
        await ctx.voice_client.disconnect()
        await ctx.send("👋 hope we meet again cuties")


bot.run(TOKEN)

