# start here dumbass

import os
import aiohttp
import discord
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")

intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)


async def query_ollama(prompt: str) -> str:
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
    }
    async with aiohttp.ClientSession() as session:
        async with session.post(OLLAMA_URL, json=payload) as resp:
            resp.raise_for_status()
            data = await resp.json()
            return data["message"]["content"]


@client.event
async def on_ready():
    print(f"Logged in as {client.user}")


@client.event
async def on_message(message: discord.Message):
    if message.author == client.user:
        return

    # Respond when mentioned in a server or via DM
    if client.user in message.mentions or isinstance(message.channel, discord.DMChannel):
        prompt = message.content.replace(f"<@{client.user.id}>", "").strip()
        if not prompt:
            return

        async with message.channel.typing():
            try:
                reply = await query_ollama(prompt)
            except Exception as e:
                reply = f"Error contacting Ollama: {e}"

        # Split responses exceeding Discord's 2000-character limit
        for i in range(0, len(reply), 2000):
            await message.reply(reply[i : i + 2000])


client.run(TOKEN)