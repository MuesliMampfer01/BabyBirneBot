from pathlib import Path

import discord
import joblib
import pandas as pd
from discord import app_commands
from discord.ext import commands


class Planetfinder(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

        base_dir = Path(__file__).resolve().parent.parent
        model_path = base_dir / "models" / "exoplanet_model.pkl"
        self.model = joblib.load(model_path)

        self.features = [
            "koi_period",
            "koi_duration",
            "koi_depth",
            "koi_prad",
            "koi_teq",
            "koi_steff",
            "koi_srad"
        ]

    @app_commands.command(name="checkplanet", description="Prüft anhand eigener Messwerte, ob es ein Exoplanet ist (Standard = Erde)")
    @app_commands.describe(
        period="Umlaufzeit um den Stern in Tagen (Erde: 365.25)",
        duration="Dauer des Vorbeiflugs vor dem Stern in Stunden (Erde: 13.0)",
        depth="Helligkeitsverlust des Sterns in ppm (Erde: 84.0)",
        prad="Planetenradius in Erdradien (Erde: 1.0)",
        ptemp="Gleichgewichtstemperatur des Planeten in Kelvin (Erde: 255.0)",
        stemp="Oberflächentemperatur des Sterns in Kelvin (Sonne: 5778.0)",
        srad="Radius des Sterns in Sonnenradien (Sonne: 1.0)"
        )
    @app_commands.checks.cooldown(1, 20, key=lambda i : i.guild_id or i.user_id)
    async def check_planet(
        self,
        interaction: discord.Interaction,
        period: float = 365.25,
        duration: float = 13.0,
        depth: float = 84.0,
        prad: float = 1.0,
        ptemp: float = 255.0,
        stemp: float = 5778.0,
        srad: float = 1.0
    ):

        input_data = pd.DataFrame([[
            period,
            duration,
            depth,
            prad,
            ptemp,
            stemp,
            srad
        ]], columns=self.features)

        prediction = self.model.predict(input_data)[0]
        probabilities = self.model.predict_proba(input_data)[0]
        confidence = max (probabilities) * 100

        is_planet = (prediction == "CONFIRMED")
        embed = discord.Embed(title="Planet-Checker", color=discord.Color.dark_embed())

        embed.add_field(name="Ergebnis", value= "**PLANET**" if is_planet else "**KEIN PLANET**")
        embed.add_field(name="KI-Sicherheit", value=f"**{confidence:.1f} %**", inline=True)
        embed.add_field(name="Radius", value=f"{prad}x Erde", inline=True)
        embed.add_field(name="Umlaufzeit", value=f"{period} Tage", inline=True)
        embed.add_field(name="Helligkeitsabfall", value=f"{depth} ppm", inline=True)
        embed.add_field(name="Temperatur", value=f"{ptemp} K", inline=True)

        await interaction.response.send_message(embed=embed)

        
            

#Setup
async def setup(bot):
    await bot.add_cog(Planetfinder(bot))
