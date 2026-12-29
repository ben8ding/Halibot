import os
from collections import defaultdict, deque
import aiohttp
import discord
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")

MAX_HISTORY = 10  # Total messages kept per channel (5 user + 5 assistant)
SYSTEM_PROMPT = "You are Halibot, a helpful and concise Discord assistant."

intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)

# Maps channel_id -> deque of {"role": ..., "content": ...}
channel_history: dict[int, deque] = defaultdict(lambda: deque(maxlen=MAX_HISTORY))


async def query_ollama(channel_id: int, prompt: str) -> str:
    history = channel_history[channel_id]
    history.append({"role": "user", "content": prompt})

    messages = [{"role": "system", "content": SYSTEM_PROMPT}, *history]
    payload = {
        "model": MODEL,
        "messages": messages,
        "stream": False,
    }

    async with aiohttp.ClientSession() as session:
        async with session.post(OLLAMA_URL, json=payload) as resp:
            resp.raise_for_status()
            data = await resp.json()
            reply = data["message"]["content"]

    history.append({"role": "assistant", "content": reply})
    return reply


@client.event
async def on_ready():
    print(f"Logged in as {client.user}")


@client.event
async def on_message(message: discord.Message):
    if message.author == client.user:
        return

    if client.user in message.mentions or isinstance(message.channel, discord.DMChannel):
        prompt = message.content.replace(f"<@{client.user.id}>", "").strip()
        if not prompt:
            return

        # Optional command to wipe memory for the current channel
        if prompt.lower() == "!clear":
            channel_history[message.channel.id].clear()
            await message.reply("Cleared conversation memory for this channel.")
            return

        async with message.channel.typing():
            try:
                reply = await query_ollama(message.channel.id, prompt)
            except Exception as e:
                # Remove the unanswered user prompt if the request failed
                if channel_history[message.channel.id]:
                    channel_history[message.channel.id].pop()
                reply = f"Error contacting Ollama: {e}"

        for i in range(0, len(reply), 2000):
            await message.reply(reply[i : i + 2000])


client.run(TOKEN)