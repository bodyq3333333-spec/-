import os
import asyncio
import logging
import discord
from discord.ext import commands

logging.basicConfig(level=logging.INFO)

TOKEN = os.getenv("DISCORD_TOKEN")
PREFIX = "!"

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix=PREFIX, intents=intents)

last_channel_id = None
manual_leave = False


@bot.event
async def on_ready():
    print(f"Бот на связи как {bot.user}", flush=True)


@bot.command(name="зайди")
async def join(ctx):
    global last_channel_id, manual_leave
    if not ctx.author.voice:
        await ctx.send("Ты не в голосовом канале.")
        return

    channel = ctx.author.voice.channel
    last_channel_id = channel.id
    manual_leave = False

    if ctx.voice_client and ctx.voice_client.is_connected():
        await ctx.voice_client.move_to(channel)
    else:
        await channel.connect(timeout=None, reconnect=True, self_deaf=False, self_mute=False)

    await ctx.send(f"Сижу в канале {channel.name}.")


@bot.command(name="уйди")
async def leave(ctx):
    global last_channel_id, manual_leave
    manual_leave = True
    last_channel_id = None
    if ctx.voice_client:
        await ctx.voice_client.disconnect()
        await ctx.send("Вышел из канала.")
    else:
        await ctx.send("Я и так не в канале.")


async def keep_alive():
    await bot.wait_until_ready()
    while not bot.is_closed():
        if last_channel_id and not manual_leave:
            vc = bot.voice_clients[0] if bot.voice_clients else None
            if vc is None or not vc.is_connected():
                channel = bot.get_channel(last_channel_id)
                if channel:
                    try:
                        await channel.connect(timeout=None, reconnect=True, self_deaf=False, self_mute=False)
                        logging.info(f"Переподключился в {channel.name}")
                    except Exception as e:
                        logging.warning(f"Не переподключился: {e}")
        await asyncio.sleep(60)


@bot.event
async def on_voice_state_update(member, before, after):
    global last_channel_id, manual_leave
    if member.id != bot.user.id:
        return
    if before.channel and after.channel is None and last_channel_id and not manual_leave:
        await asyncio.sleep(2)
        kicked = False
        try:
            async for entry in member.guild.audit_logs(limit=5, action=discord.AuditLogAction.member_disconnect):
                if entry.target and entry.target.id == bot.user.id:
                    if (discord.utils.utcnow() - entry.created_at).total_seconds() < 15:
                        kicked = True
                        break
        except Exception as e:
            logging.warning(f"Не смог проверить аудит: {e}")

        if kicked:
            last_channel_id = None
            logging.info("Бота кикнули вручную — не возвращаюсь.")
            return

        channel = bot.get_channel(last_channel_id)
        if channel:
            try:
                await channel.connect(timeout=None, reconnect=True, self_deaf=False, self_mute=False)
                logging.info(f"Вернулся в {channel.name}")
            except Exception as e:
                logging.warning(f"Не вернулся: {e}")


async def setup_hook():
    asyncio.create_task(keep_alive())

bot.setup_hook = setup_hook
bot.run(TOKEN) 
