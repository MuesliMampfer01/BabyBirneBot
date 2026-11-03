import time
import discord
from discord import app_commands
from discord.ext import commands
import sqlite3
import os
import math
import random

class Pointsystem(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db_path = "./data/points.db"
        self.xp_cooldowns = {}
        self.setup_db()

    def setup_db(self):
        os.makedirs("./data", exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS serv_points (
                    user_id INTEGER,
                    serv_id INTEGER,
                    xp INTEGER DEFAULT 0,
                    points INTEGER DEFAULT 0,
                    PRIMARY KEY (user_id, serv_id))
                    """)
            

            try:
                    cursor.execute("ALTER TABLE serv_points ADD COLUMN xp INTEGER DEFAULT 0")
            except sqlite3.OperationalError:
            
                pass

            conn.commit()

    # --- HILFSMETHODEN ---
    def calc_level(self, xp):
        if xp <= 0:
            return 1
        level = math.log((xp / 100) + 1, 1.35) + 1
        return int(level)

    def xp_for_level(self, level):
        if level <= 1:
            return 0
        return int(100 * ((1.35 ** (level - 1)) - 1))
        

    def calc_level_reward(self, level):
        return int(150 * (1.20 ** (level - 1)))

    def get_user_data(self, user_id, serv_id):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT xp, points FROM serv_points 
                WHERE user_id = ? AND serv_id = ?
                """, (user_id, serv_id))
            res = cursor.fetchone()
            return res if res else (0, 0)

    def add_xp(self, user_id, serv_id, amount):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT OR IGNORE INTO serv_points (user_id, serv_id, points, xp)
                VALUES (?, ?, 0, 0)
                """, (user_id, serv_id))

            cursor.execute("""
                SELECT xp, points FROM serv_points WHERE user_id = ? AND serv_id = ?
                """, (user_id, serv_id))
            
            current_xp, points = cursor.fetchone()

            old_level = self.calc_level(current_xp)
            new_xp = current_xp + amount
            new_level = self.calc_level(new_xp)

            bonus = 0
            leveled_up = new_level > old_level

            if leveled_up:
                for lvl in range(old_level + 1, new_level + 1):
                    bonus += self.calc_level_reward(lvl)

            cursor.execute("""
                UPDATE serv_points
                SET xp = ?, points = points + ?
                WHERE user_id = ? AND serv_id = ?
                """, (new_xp, bonus, user_id, serv_id))

            conn.commit()

            return leveled_up, old_level, new_level, bonus

    def add_points(self, user_id, serv_id, amount):
        """Fügt einem User Punkte hinzu oder zieht Punkte ab (wenn amount negativ ist)."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # Neuer Eintrag, falls kein eintrag für User
            cursor.execute("""
                INSERT OR IGNORE INTO serv_points (user_id, serv_id, xp, points)
                VALUES (?, ?, 0, 0)
                """, (user_id, serv_id))

            # Punkte aktualisieren 
            cursor.execute("""
                UPDATE serv_points
                SET points = points + ?
                WHERE user_id = ? AND serv_id = ?
                """, (amount, user_id, serv_id))

            conn.commit()

            # neuen Punktestand zurück
            cursor.execute("""
                SELECT points FROM serv_points 
                WHERE user_id = ? AND serv_id = ?
                """, (user_id, serv_id))
            res = cursor.fetchone()

            return res[0] if res else 0

    # --- AUTOMATISCHE CHAT-XP ---
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return

        user_id = message.author.id
        serv_id = message.guild.id
        now = time.time()

        last_xp_time = self.xp_cooldowns.get((user_id, serv_id), 0)
        if now - last_xp_time < 20:
            return

        self.xp_cooldowns[(user_id, serv_id)] = now

        xp_gained = 20
        leveled_up, old_level, new_level, bonus = self.add_xp(user_id, serv_id, xp_gained)

        if leveled_up:
            embed = discord.Embed(
                title="Level Up",
                description=f"{message.author.mention} ist von **Level {old_level}** auf **Level {new_level}** aufgestiegen.",
                color=discord.Color.dark_embed()
            )
            embed.set_thumbnail(url=message.author.display_avatar.url)

            if bonus > 0:
                embed.add_field(name="Belohnung", value=f"+{bonus:,} Punkte", inline=False)

            await message.channel.send(embed=embed)


    # --- COMMANDS ---
    @app_commands.command(name="points", description="Zeigt dein Level und deine Punkte an")
    @app_commands.checks.cooldown(1, 5.0, key=lambda i: i.guild_id or i.user.id)
    async def balance(self, interaction: discord.Interaction):
        
        xp, points = self.get_user_data(interaction.user.id, interaction.guild.id)
        level = self.calc_level(xp)
        
        # Berechnung aktueller XP Fortschritt
        current_level_start_xp = self.xp_for_level(level)
        next_level_xp = self.xp_for_level(level + 1)
        
        xp_in_current_level = xp - current_level_start_xp
        xp_for_next_level_total = next_level_xp - current_level_start_xp
        xp_needed = next_level_xp - xp

        embed = discord.Embed(
            title=interaction.user.display_name,
            description=f"Status-Übersicht für {interaction.guild.name}",
            color=discord.Color.dark_embed()  
        )
        
        # Profilbild des Users 
        embed.set_thumbnail(url=interaction.user.display_avatar.url)

        embed.add_field(name="Punkte", value=f"{points:,}", inline=True)
        embed.add_field(name="Level", value=f"{level}", inline=True)
        embed.add_field(name="Gesamt-XP", value=f"{xp:,}", inline=True)
        
        # Fortschrittsbalken
        progress = int((xp_in_current_level / max(1, xp_for_next_level_total)) * 10)
        bar = "█" * progress + "░" * (10 - progress)
        
        embed.add_field(
            name="Fortschritt", 
            value=f"`[{bar}]` ({xp_in_current_level:,} / {xp_for_next_level_total:,} XP — noch {xp_needed:,} XP)", 
            inline=False
        )

        await interaction.response.send_message(embed=embed)
        
    @app_commands.command(name="top", description="Zeigt die Bestenliste nach Level an")
    @app_commands.checks.cooldown(1, 5.0, key=lambda i: i.guild_id or i.user.id)
    async def leaderboard(self, interaction: discord.Interaction):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT user_id, xp, points FROM serv_points
                WHERE serv_id = ?
                ORDER BY xp DESC LIMIT 10
                """, (interaction.guild.id,))

            top_users = cursor.fetchall()

        if not top_users:
            await interaction.response.send_message("Auf diesem Server gibt es noch keine Daten.", ephemeral=True)
            return

        embed = discord.Embed(
            title=f"Bestenliste — {interaction.guild.name}",
            color=discord.Color.dark_embed()
        )

        lines = []
        for i, (user_id, xp, points) in enumerate(top_users, start=1):
            member = interaction.guild.get_member(user_id)
            name = member.display_name if member else "Unbekannter User"
            level = self.calc_level(xp)

            lines.append(f"**{i}. {name}** — Level {level} `({xp:,} XP)` • {points:,} Punkte")

        embed.description = "\n".join(lines)
        await interaction.response.send_message(embed=embed)


    @app_commands.command(name="daily", description="Bekomme täglich eine zufällige Menge an Punken")
    @app_commands.checks.cooldown(1, 86400.0, key=lambda i: i.user.id)
    async def daily(self, interaction: discord.Interaction):

        reward_points = random.randint(500, 3500)

        self.add_points(interaction.user.id, interaction.guild_id, reward_points)

        embed = discord.Embed(
            title="Daily", description=f"Du hast **+{reward_points:,} Punkte** als täglichen Bonus bekommen.",
            color=discord.Color.dark_embed()
        )
        await interaction.response.send_message(embed=embed)

    @daily.error
    async def daily_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.errors.CommandOnCooldown):
            total_seconds = int(error.retry_after)
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60

            time_text = f"{hours} Std. und {minutes} Min." if hours > 0 else f"{minutes} Min."

            await interaction.response.send_message(f"Die nächste tägliche Belohnung kannst du in **{time_text}** abholen.", ephemeral=True)

        else:
            raise error
            
        


async def setup(bot):
    await bot.add_cog(Pointsystem(bot))
