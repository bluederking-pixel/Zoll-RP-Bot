import os
import discord 
from discord.ext import commands
intents = discord.Intents.default()
intents.message_content = True
Bot = commands.Bot(command_prefix="!", intents = intents)
os.environ["DISCORD_TOKEN"]
