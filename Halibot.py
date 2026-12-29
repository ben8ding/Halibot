import os
import aiohttp
import discord
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")

MAX_HISTORY = 20 
SYSTEM_PROMPT = (
    "You are Halibot, a helpful and concise Discord assistant. "
    "You HAVE full access to recent messages in this Discord channel—they are provided "
    "to you in every prompt under 'Recent channel messages'. "
    "Always read that transcript to answer questions about earlier messages, and never "
    "claim you cannot see chat history."
)

intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)


async def build_channel_context(channel: discord.abc.Messageable, current_prompt: str, author_name: str) -> list[dict]:
    raw_messages = [msg async for msg in channel.history(limit=MAX_HISTORY)]
    raw_messages.reverse()  # Oldest -> newest

    transcript_lines = []
    for msg in raw_messages:
        content = msg.content.replace(f"<@{client.user.id}>", "").strip()
        if not content:
            continue
        transcript_lines.append(f"{msg.author.display_name}: {content}")

    transcript = "\n".join(transcript_lines)
    print(f"[DEBUG] Fetched {len(transcript_lines)} messages from #{channel}")
    # print(f"[DEBUG] Transcript:\n{transcript}\n---END---")

    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Recent channel messages:\n{transcript}\n\n"
                f"Respond to the latest message from {author_name}: {current_prompt}"
            ),
        },
    ]


async def query_ollama(messages: list[dict]) -> str:
    payload = {
        "model": MODEL,
        "messages": messages,
        "stream": False,
        "options": {"num_ctx": 8192},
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

    if client.user in message.mentions or isinstance(message.channel, discord.DMChannel):
        prompt = message.content.replace(f"<@{client.user.id}>", "").strip()
        if not prompt:
            return

        async with message.channel.typing():
            try:
                messages = await build_channel_context(
                    message.channel, prompt, message.author.display_name
                )
                reply = await query_ollama(messages)
            except Exception as e:
                reply = f"Error contacting Ollama: {e}"

        for i in range(0, len(reply), 2000):
            await message.reply(reply[i : i + 2000])


client.run(TOKEN)