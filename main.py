from flask import Flask
import threading
app = Flask(__name__)
@app.route("/")
def index():
    return "bot is alive"
def run():
  app.run(host="0.0.0.0",("PORT", 5000))
  threading.Thread(target=run) .start()
import os
import discord 
from discord.ext import commands
intents = discord.Intents.default()
intents.message_content = True
Bot = commands.Bot(command_prefix="!", intents = intents)
Bot.run(os.environ["DISCORD_TOKEN"])
