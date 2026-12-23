import os
import sqlite3
import discord
from discord import app_commands
from discord.ext import commands

TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = int(os.getenv("GUILD_ID", "0"))
TEAM_ROLE_ID = int(os.getenv("TEAM_ROLE_ID", "0"))
STAFF_ROLE_ID = int(os.getenv("STAFF_ROLE_ID", "0"))
TICKET_CATEGORY_ID = int(os.getenv("TICKET_CATEGORY_ID", "0"))
APPLICATION_CHANNEL_ID = int(os.getenv("APPLICATION_CHANNEL_ID", "0"))
LOG_CHANNEL_ID = int(os.getenv("LOG_CHANNEL_ID", "0"))

if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN fehlt!")

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

db = sqlite3.connect("zollrp.db")
db.execute("""
CREATE TABLE IF NOT EXISTS warnings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    moderator_id INTEGER,
    reason TEXT
)
""")
db.commit()


def is_staff(interaction):
    if interaction.user.guild_permissions.administrator:
        return True

    return any(
        role.id == STAFF_ROLE_ID
        for role in interaction.user.roles
    ) if STAFF_ROLE_ID else False


async def send_log(guild, message):
    if LOG_CHANNEL_ID:
        channel = guild.get_channel(LOG_CHANNEL_ID)
        if channel:
            await channel.send(message)


@bot.event
async def on_ready():
    print(f"Zoll RP Bot online: {bot.user}")


@bot.event
async def setup_hook():
    if GUILD_ID:
        guild = discord.Object(id=GUILD_ID)
        bot.tree.copy_global_to(guild=guild)
        await bot.tree.sync(guild=guild)
    else:
        await bot.tree.sync()

    bot.add_view(TicketView())


# -------------------------
# TICKETSYSTEM
# -------------------------

class TicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Ticket erstellen",
        emoji="🎫",
        style=discord.ButtonStyle.green,
        custom_id="zoll_ticket_create"
    )
    async def create_ticket(self, interaction, button):
        guild = interaction.guild

        existing = discord.utils.get(
            guild.text_channels,
            name=f"ticket-{interaction.user.id}"
        )

        if existing:
            await interaction.response.send_message(
                f"Du hast bereits ein Ticket: {existing.mention}",
                ephemeral=True
            )
            return

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(
                view_channel=False
            ),
            interaction.user: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True
            ),
            guild.me: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                manage_channels=True
            )
        }

        if STAFF_ROLE_ID:
            role = guild.get_role(STAFF_ROLE_ID)
            if role:
                overwrites[role] = discord.PermissionOverwrite(
                    view_channel=True,
                    send_messages=True,
                    read_message_history=True
                )

        category = guild.get_channel(TICKET_CATEGORY_ID) if TICKET_CATEGORY_ID else None

        channel = await guild.create_text_channel(
            name=f"ticket-{interaction.user.id}",
            category=category,
            overwrites=overwrites
        )

        await channel.send(
            f"Hallo {interaction.user.mention}! "
            "Willkommen beim Zoll RP Support.\n"
            "Beschreibe bitte dein Anliegen.\n\n"
            "Zum Schließen des Tickets nutze den Button:",
            view=CloseTicketView()
        )

        await interaction.response.send_message(
            f"Dein Ticket wurde erstellt: {channel.mention}",
            ephemeral=True
        )


class CloseTicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Ticket schließen",
        emoji="🔒",
        style=discord.ButtonStyle.red,
        custom_id="zoll_ticket_close"
    )
    async def close_ticket(self, interaction, button):
        if not is_staff(interaction) and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                "Nur das Team darf dieses Ticket schließen.",
                ephemeral=True
            )
            return

        await interaction.response.send_message(
            "Das Ticket wird geschlossen."
        )
        await interaction.channel.edit(
            name=f"geschlossen-{interaction.channel.name}"
        )

        await send_log(
            interaction.guild,
            f"🔒 Ticket geschlossen: {interaction.channel.name}"
        )


# -------------------------
# BEWERBUNGSSYSTEM
# -------------------------

class ApplicationModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="Zoll RP Bewerbung")

        self.age = discord.ui.TextInput(
            label="Wie alt bist du?",
            max_length=3
        )

        self.experience = discord.ui.TextInput(
            label="Hast du RP-Erfahrung?",
            style=discord.TextStyle.paragraph,
            max_length=1000
        )

        self.reason = discord.ui.TextInput(
            label="Warum möchtest du zum Zoll?",
            style=discord.TextStyle.paragraph,
            max_length=1000
        )

        self.add_item(self.age)
        self.add_item(self.experience)
        self.add_item(self.reason)

    async def on_submit(self, interaction):
        channel = interaction.guild.get_channel(
            APPLICATION_CHANNEL_ID
        )

        if not channel:
            await interaction.response.send_message(
                "Der Bewerbungskanal wurde nicht eingerichtet.",
                ephemeral=True
            )
            return

        embed = discord.Embed(
            title="Neue Zoll RP Bewerbung",
            color=discord.Color.gold()
        )

        embed.add_field(
            name="Bewerber",
            value=interaction.user.mention,
            inline=False
        )
        embed.add_field(
            name="Alter",
            value=self.age.value,
            inline=True
        )
        embed.add_field(
            name="RP-Erfahrung",
            value=self.experience.value,
            inline=False
        )
        embed.add_field(
            name="Motivation",
            value=self.reason.value,
            inline=False
        )

        await channel.send(embed=embed)

        await interaction.response.send_message(
            "Deine Bewerbung wurde erfolgreich eingereicht!",
            ephemeral=True
        )


class ApplicationView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Jetzt bewerben",
        emoji="📋",
        style=discord.ButtonStyle.primary,
        custom_id="zoll_apply"
    )
    async def apply(self, interaction, button):
        await interaction.response.send_modal(ApplicationModal())


# -------------------------
# EINRICHTUNG DER PANELS
# -------------------------

@bot.tree.command(
    name="panels",
    description="Erstellt die Zoll RP Bedienpanels"
)
async def panels(interaction: discord.Interaction):
    if not is_staff(interaction):
        await interaction.response.send_message(
            "Keine Berechtigung.",
            ephemeral=True
        )
        return

    ticket_embed = discord.Embed(
        title="🎫 Zoll RP Ticketsystem",
        description="Benötigst du Hilfe? Erstelle hier ein Support-Ticket.",
        color=discord.Color.blue()
    )

    application_embed = discord.Embed(
        title="📋 Zoll RP Bewerbungen",
        description="Du möchtest Teil unseres Teams werden? Bewirb dich hier.",
        color=discord.Color.gold()
    )

    await interaction.channel.send(
        embed=ticket_embed,
        view=TicketView()
    )

    await interaction.channel.send(
        embed=application_embed,
        view=ApplicationView()
    )

    await interaction.response.send_message(
        "Die Panels wurden erstellt.",
        ephemeral=True
    )


# -------------------------
# TEAMVERWALTUNG
# -------------------------

@bot.tree.command(name="team_add", description="Teammitglied aufnehmen")
@app_commands.describe(member="Das neue Teammitglied")
async def team_add(interaction: discord.Interaction, member: discord.Member):
    if not is_staff(interaction):
        await interaction.response.send_message("Keine Berechtigung.", ephemeral=True)
        return

    role = interaction.guild.get_role(TEAM_ROLE_ID)

    if not role:
        await interaction.response.send_message(
            "TEAM_ROLE_ID wurde nicht eingerichtet.",
            ephemeral=True
        )
        return

    await member.add_roles(role)

    await interaction.response.send_message(
        f"✅ {member.mention} wurde ins Team aufgenommen."
    )
    await send_log(interaction.guild, f"Teamaufnahme: {member} durch {interaction.user}")


@bot.tree.command(name="team_remove", description="Teammitglied entfernen")
@app_commands.describe(member="Das Teammitglied")
async def team_remove(interaction: discord.Interaction, member: discord.Member):
    if not is_staff(interaction):
        await interaction.response.send_message("Keine Berechtigung.", ephemeral=True)
        return

    role = interaction.guild.get_role(TEAM_ROLE_ID)

    if not role or role not in member.roles:
        await interaction.response.send_message(
            "Dieses Mitglied hat die Teamrolle nicht.",
            ephemeral=True
        )
        return

    await member.remove_roles(role)

    await interaction.response.send_message(
        f"Teamrolle von {member.mention} entfernt."
    )
    await send_log(interaction.guild, f"Team entfernt: {member} durch {interaction.user}")


# -------------------------
# MODERATION
# -------------------------

@bot.tree.command(name="warn", description="Mitglied verwarnen")
@app_commands.describe(member="Mitglied", reason="Grund der Verwarnung")
async def warn(interaction: discord.Interaction, member: discord.Member, reason: str):
    if not is_staff(interaction):
        await interaction.response.send_message("Keine Berechtigung.", ephemeral=True)
        return

    if member.id == interaction.user.id or member.bot:
        await interaction.response.send_message(
            "Diese Person kann nicht verwarnt werden.",
            ephemeral=True
        )
        return

    db.execute(
        "INSERT INTO warnings (user_id, moderator_id, reason) VALUES (?, ?, ?)",
        (member.id, interaction.user.id, reason)
    )
    db.commit()

    await interaction.response.send_message(
        f"⚠️ {member.mention} wurde verwarnt. Grund: {reason}"
    )
    await send_log(interaction.guild, f"Verwarnung: {member} | {reason} | Moderator: {interaction.user}")


@bot.tree.command(name="warns", description="Verwarnungen anzeigen")
async def warns(interaction: discord.Interaction, member: discord.Member):
    if not is_staff(interaction):
        await interaction.response.send_message("Keine Berechtigung.", ephemeral=True)
        return

    rows = db.execute(
        "SELECT reason FROM warnings WHERE user_id = ?",
        (member.id,)
    ).fetchall()

    if not rows:
        result = "Keine Verwarnungen vorhanden."
    else:
        result = "\n".join(
            f"• {row[0]}" for row in rows
        )

    await interaction.response.send_message(
        f"Verwarnungen von {member.mention}:\n{result}",
        ephemeral=True
    )


@bot.tree.command(name="timeout", description="Mitglied in Timeout setzen")
@app_commands.describe(
    member="Mitglied",
    minutes="Dauer in Minuten",
    reason="Grund"
)
async def timeout_member(
    interaction: discord.Interaction,
    member: discord.Member,
    minutes: app_commands.Range[int, 1, 40320],
    reason: str
):
    if not is_staff(interaction):
        await interaction.response.send_message("Keine Berechtigung.", ephemeral=True)
        return

    await member.timeout(
        discord.utils.utcnow() + discord.timedelta(minutes=minutes),
        reason=reason
    )

    await interaction.response.send_message(
        f"⏳ {member.mention} erhielt {minutes} Minuten Timeout."
    )
    await send_log(interaction.guild, f"Timeout: {member} | {minutes} Minuten | {reason}")


@bot.tree.command(name="kick", description="Mitglied vom Server entfernen")
async def kick_member(
    interaction: discord.Interaction,
    member: discord.Member,
    reason: str
):
    if not is_staff(interaction):
        await interaction.response.send_message("Keine Berechtigung.", ephemeral=True)
        return

    await member.kick(reason=reason)

    await interaction.response.send_message(
        f"Mitglied {member} wurde entfernt."
    )
    await send_log(interaction.guild, f"Kick: {member} | {reason}")


@bot.tree.command(name="ban", description="Mitglied vom Server bannen")
async def ban_member(
    interaction: discord.Interaction,
    member: discord.Member,
    reason: str
):
    if not is_staff(interaction):
        await interaction.response.send_message("Keine Berechtigung.", ephemeral=True)
        return

    await member.ban(reason=reason)

    await interaction.response.send_message(
        f"Mitglied {member} wurde gebannt."
    )
    await send_log(interaction.guild, f"Ban: {member} | {reason}")


bot.add_view(CloseTicketView())
bot.add_view(ApplicationView())

bot.run(TOKEN)
