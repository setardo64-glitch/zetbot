"""
MÓDULO 5: COMANDOS DE SLASH (ADMINISTRACIÓN)
Comandos para controlar y configurar el bot de moderación.
"""

import discord
from discord import app_commands
from discord.ext import commands
from typing import Optional

from database import (
    set_rules,
    get_rules,
    add_watched_channel,
    remove_watched_channel,
    get_user_history,
    remove_infraction
)


class AdminCommands(commands.Cog):
    """Cog con los comandos de administración del bot."""
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
    
    @app_commands.command(
        name="leer_reglas",
        description="Establece las reglas del servidor para el moderador IA"
    )
    @app_commands.describe(texto="El texto completo de las reglas del servidor")
    @app_commands.default_permissions(administrator=True)
    async def leer_reglas(self, interaction: discord.Interaction, texto: str):
        """Actualiza las reglas en la base de datos."""
        await set_rules(interaction.guild.id, texto)
        
        embed = discord.Embed(
            title="📜 Reglas Actualizadas",
            color=discord.Color.green(),
            description="Las reglas del servidor han sido guardadas correctamente."
        )
        embed.add_field(
            name="Contenido",
            value=texto[:1000] + ("..." if len(texto) > 1000 else ""),
            inline=False
        )
        embed.set_footer(text=f"Configurado por {interaction.user.name}")
        
        await interaction.response.send_message(embed=embed)
    
    @app_commands.command(
        name="ver_reglas",
        description="Muestra las reglas actuales configuradas"
    )
    async def ver_reglas(self, interaction: discord.Interaction):
        """Muestra las reglas actuales del servidor."""
        rules = await get_rules(interaction.guild.id)
        
        if not rules:
            await interaction.response.send_message(
                "⚠️ No hay reglas configuradas. Usa `/leer_reglas` para establecerlas.",
                ephemeral=True
            )
            return
        
        embed = discord.Embed(
            title="📜 Reglas del Servidor",
            color=discord.Color.blue(),
            description=rules[:4000]  # Límite de Discord
        )
        await interaction.response.send_message(embed=embed)

    
    @app_commands.command(
        name="vigilar_canal",
        description="Agrega el canal actual a la lista de vigilancia del bot"
    )
    @app_commands.default_permissions(administrator=True)
    async def vigilar_canal(self, interaction: discord.Interaction):
        """Agrega el canal actual a la lista de vigilancia."""
        added = await add_watched_channel(interaction.guild.id, interaction.channel.id)
        
        if added:
            embed = discord.Embed(
                title="👁️ Canal Bajo Vigilancia",
                color=discord.Color.green(),
                description=f"El canal {interaction.channel.mention} ahora está siendo monitoreado por el moderador IA."
            )
        else:
            embed = discord.Embed(
                title="ℹ️ Canal Ya Vigilado",
                color=discord.Color.yellow(),
                description=f"El canal {interaction.channel.mention} ya estaba en la lista de vigilancia."
            )
        
        await interaction.response.send_message(embed=embed)
    
    @app_commands.command(
        name="dejar_vigilar",
        description="Quita el canal actual de la lista de vigilancia"
    )
    @app_commands.default_permissions(administrator=True)
    async def dejar_vigilar(self, interaction: discord.Interaction):
        """Quita el canal actual de la lista de vigilancia."""
        removed = await remove_watched_channel(interaction.guild.id, interaction.channel.id)
        
        if removed:
            embed = discord.Embed(
                title="🔕 Vigilancia Desactivada",
                color=discord.Color.green(),
                description=f"El canal {interaction.channel.mention} ya no está siendo monitoreado."
            )
        else:
            embed = discord.Embed(
                title="ℹ️ Canal No Vigilado",
                color=discord.Color.yellow(),
                description=f"El canal {interaction.channel.mention} no estaba en la lista de vigilancia."
            )
        
        await interaction.response.send_message(embed=embed)
    
    @app_commands.command(
        name="historial",
        description="Muestra el historial de infracciones de un usuario"
    )
    @app_commands.describe(usuario="El usuario del que quieres ver el historial")
    @app_commands.default_permissions(moderate_members=True)
    async def historial(self, interaction: discord.Interaction, usuario: discord.Member):
        """Muestra el historial de infracciones de un usuario con paginación."""
        history = await get_user_history(usuario.id)
        
        if history["warnings_count"] == 0:
            embed = discord.Embed(
                title=f"📋 Historial de {usuario.display_name}",
                color=discord.Color.green(),
                description="✨ Este usuario tiene un historial limpio. ¡Sin infracciones!"
            )
            await interaction.response.send_message(embed=embed)
            return
        
        # Crear embed principal
        embed = discord.Embed(
            title=f"📋 Historial de {usuario.display_name}",
            color=discord.Color.orange(),
            description=f"**Total de advertencias:** {history['warnings_count']}\n"
                       f"**Última infracción:** {history['last_offense'] or 'N/A'}"
        )
        embed.set_thumbnail(url=usuario.display_avatar.url)
        
        # Agregar las últimas 10 infracciones (límite de campos en embed)
        for i, infraction in enumerate(history["infractions"][:10], 1):
            gravity_bar = "🔴" * min(infraction["gravity"] or 1, 10)
            reason_text = (infraction['reason'] or "Sin razón")[:100]
            message_text = infraction['message'] or "Sin mensaje"
            message_preview = f"{message_text[:50]}{'...' if len(message_text) > 50 else ''}"
            
            field_value = (
                f"**Gravedad:** {infraction['gravity'] or 0}/10 {gravity_bar}\n"
                f"**Razón:** {reason_text}\n"
                f"**Prueba:** `{message_preview}`\n"
                f"**Fecha:** {infraction['timestamp']}"
            )
            
            embed.add_field(
                name=f"#{infraction['id']} - Infracción {i}",
                value=field_value,
                inline=False
            )
        
        if len(history["infractions"]) > 10:
            embed.set_footer(text=f"Mostrando 10 de {len(history['infractions'])} infracciones")
        
        await interaction.response.send_message(embed=embed)

    
    @app_commands.command(
        name="absolver",
        description="Elimina una infracción específica del historial"
    )
    @app_commands.describe(id_infraccion="El ID de la infracción a eliminar")
    @app_commands.default_permissions(administrator=True)
    async def absolver(self, interaction: discord.Interaction, id_infraccion: int):
        """Borra una infracción de la base de datos."""
        removed = await remove_infraction(id_infraccion)
        
        if removed:
            embed = discord.Embed(
                title="⚖️ Infracción Eliminada",
                color=discord.Color.green(),
                description=f"La infracción **#{id_infraccion}** ha sido eliminada del historial.\n\n"
                           f"El contador de advertencias del usuario ha sido actualizado."
            )
            embed.set_footer(text=f"Absuelto por {interaction.user.name}")
        else:
            embed = discord.Embed(
                title="❌ Infracción No Encontrada",
                color=discord.Color.red(),
                description=f"No se encontró ninguna infracción con el ID **#{id_infraccion}**.\n\n"
                           f"Usa `/historial @usuario` para ver los IDs válidos."
            )
        
        await interaction.response.send_message(embed=embed)
    
    @app_commands.command(
        name="estado_bot",
        description="Muestra el estado actual del bot de moderación"
    )
    async def estado_bot(self, interaction: discord.Interaction):
        """Muestra información sobre el estado del bot."""
        from memory import get_memory_stats
        from database import get_watched_channels
        
        stats = get_memory_stats()
        watched = await get_watched_channels(interaction.guild.id)
        
        embed = discord.Embed(
            title="🤖 Estado del Bot de Moderación",
            color=discord.Color.blue()
        )
        embed.add_field(
            name="📊 Memoria",
            value=f"Canales rastreados: {stats['channels_tracked']}\n"
                  f"Mensajes en buffer: {stats['total_messages']}",
            inline=True
        )
        embed.add_field(
            name="👁️ Vigilancia",
            value=f"Canales vigilados: {len(watched)}\n"
                  f"IDs: {', '.join(f'<#{ch}>' for ch in watched[:5]) if watched else 'Ninguno'}",
            inline=True
        )
        embed.add_field(
            name="🏓 Latencia",
            value=f"{round(self.bot.latency * 1000)}ms",
            inline=True
        )
        
        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot) -> None:
    """Función de setup para cargar el Cog."""
    await bot.add_cog(AdminCommands(bot))
