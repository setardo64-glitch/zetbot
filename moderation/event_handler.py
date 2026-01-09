"""
MÓDULO 4: EVENTO ON_MESSAGE Y LÓGICA DE CASTIGO
Integra todos los módulos para la moderación automática.
"""

import asyncio
import discord
from datetime import timedelta
from typing import Optional

from database import (
    get_watched_channels,
    get_rules,
    get_user_history,
    add_warning
)
from memory import add_to_memory, get_chat_context
from ai import analyze_context


# Palabra clave para confirmar que es broma
CHILL_KEYWORD = "TODO_CHILL"
# Tiempo de espera para confirmación (segundos)
VERIFY_TIMEOUT = 20


def calculate_mute_duration(gravity: int, warnings_count: int) -> int:
    """
    Calcula la duración del mute en minutos basado en gravedad y reincidencia.
    
    Args:
        gravity: Gravedad de la infracción (1-10)
        warnings_count: Número de advertencias previas del usuario
    
    Returns:
        Duración del mute en minutos
    """
    # Base: gravedad * 2 minutos
    base_minutes = gravity * 2
    
    # Multiplicador por reincidencia (cada advertencia previa aumenta 50%)
    multiplier = 1 + (warnings_count * 0.5)
    
    # Mínimo 1 minuto, máximo 1440 (24 horas)
    return min(1440, max(1, int(base_minutes * multiplier)))


async def apply_mute(member: discord.Member, duration_minutes: int, reason: str) -> bool:
    """
    Aplica un timeout (mute) a un miembro.
    
    Returns:
        True si se aplicó correctamente, False si hubo error
    """
    try:
        await member.timeout(
            timedelta(minutes=duration_minutes),
            reason=f"[AutoMod] {reason}"
        )
        return True
    except discord.Forbidden:
        print(f"[MUTE ERROR] Sin permisos para mutear a {member.name}")
        return False
    except Exception as e:
        print(f"[MUTE ERROR] {type(e).__name__}: {e}")
        return False


async def handle_immediate_action(
    message: discord.Message,
    analysis: dict,
    user_history: dict
) -> None:
    """
    Maneja una infracción que requiere castigo inmediato.
    """
    gravity = analysis["gravity"]
    reason = analysis["reason"]
    warnings_count = user_history.get("warnings_count", 0)
    
    # Calcular duración del mute
    mute_duration = calculate_mute_duration(gravity, warnings_count)
    
    # Registrar en base de datos
    infraction_id = await add_warning(
        user_id=message.author.id,
        reason=reason,
        gravity=gravity,
        message=message.content
    )
    
    # Aplicar mute
    mute_success = await apply_mute(message.author, mute_duration, reason)
    
    # Construir mensaje de notificación
    status = "🔇 Silenciado" if mute_success else "⚠️ Advertido"
    reincidente_text = f" (Reincidente x{warnings_count})" if warnings_count > 0 else ""
    
    embed = discord.Embed(
        title="🚨 Infracción Detectada",
        color=discord.Color.red(),
        description=analysis["explanation"]
    )
    embed.add_field(name="Usuario", value=message.author.mention, inline=True)
    embed.add_field(name="Gravedad", value=f"{gravity}/10", inline=True)
    embed.add_field(name="Sanción", value=f"{status} por {mute_duration} min{reincidente_text}", inline=True)
    embed.add_field(name="Razón", value=reason, inline=False)
    embed.set_footer(text=f"ID Infracción: #{infraction_id}")
    
    await message.channel.send(embed=embed)


async def handle_verify_action(
    message: discord.Message,
    analysis: dict,
    bot: discord.Client
) -> None:
    """
    Maneja un caso dudoso que requiere verificación de los usuarios.
    """
    # Enviar mensaje de verificación
    verify_embed = discord.Embed(
        title="🤔 Posible Infracción Detectada",
        color=discord.Color.yellow(),
        description=(
            f"He detectado algo que podría ser una infracción, pero no estoy seguro.\n\n"
            f"**Razón:** {analysis['explanation']}\n\n"
            f"Si es una broma entre amigos, alguien responda con `{CHILL_KEYWORD}` "
            f"en los próximos {VERIFY_TIMEOUT} segundos."
        )
    )
    verify_embed.set_footer(text=f"Mensaje de: {message.author.name}")
    
    verify_msg = await message.channel.send(embed=verify_embed)
    
    def check(m: discord.Message) -> bool:
        """Verifica si alguien responde con la palabra clave."""
        return (
            m.channel.id == message.channel.id and
            CHILL_KEYWORD in m.content.upper() and
            not m.author.bot
        )
    
    try:
        # Esperar respuesta con la palabra clave
        response = await bot.wait_for("message", check=check, timeout=VERIFY_TIMEOUT)
        
        # Alguien confirmó que es broma
        chill_embed = discord.Embed(
            title="✅ Falsa Alarma",
            color=discord.Color.green(),
            description=f"Entendido, {response.author.mention} confirmó que todo está bien. ¡Sigan divirtiéndose!"
        )
        await verify_msg.edit(embed=chill_embed)
        
    except asyncio.TimeoutError:
        # Nadie respondió, aplicar castigo leve
        mute_duration = 5  # 5 minutos por defecto en casos de duda
        
        await add_warning(
            user_id=message.author.id,
            reason=f"[VERIFY] {analysis['reason']}",
            gravity=3,  # Gravedad baja por ser caso dudoso
            message=message.content
        )
        
        await apply_mute(message.author, mute_duration, "Infracción no confirmada como broma")
        
        timeout_embed = discord.Embed(
            title="⏰ Tiempo Agotado",
            color=discord.Color.orange(),
            description=(
                f"Nadie confirmó que fuera broma.\n"
                f"{message.author.mention} ha sido silenciado por {mute_duration} minutos.\n\n"
                f"Si fue un error, un admin puede usar `/absolver` para limpiar el registro."
            )
        )
        await verify_msg.edit(embed=timeout_embed)


async def process_message(message: discord.Message, bot: discord.Client) -> None:
    """
    Procesa un mensaje y ejecuta la lógica de moderación.
    Esta es la función principal que se llama desde on_message.
    
    Args:
        message: El mensaje de Discord a procesar
        bot: Instancia del cliente/bot de Discord
    """
    # 1. Ignorar mensajes de bots
    if message.author.bot:
        return
    
    # 2. Verificar si el canal está vigilado
    if not message.guild:
        return  # Ignorar DMs
    
    watched_channels = await get_watched_channels(message.guild.id)
    if message.channel.id not in watched_channels:
        return  # Canal no vigilado
    
    # 3. Agregar mensaje a la memoria temporal
    add_to_memory(
        channel_id=message.channel.id,
        author=message.author.display_name,
        content=message.content
    )
    
    # 4. Obtener contexto para la IA
    chat_history = get_chat_context(message.channel.id, limit=15)
    rules = await get_rules(message.guild.id)
    user_history = await get_user_history(message.author.id)
    
    # Preparar perfil del usuario para la IA
    user_profile = {
        "warnings_count": user_history["warnings_count"],
        "last_offense": user_history["last_offense"]
    }
    
    # 5. Llamar a la IA para análisis
    analysis = await analyze_context(
        current_message=message.content,
        chat_history=chat_history,
        rules=rules,
        user_profile=user_profile
    )
    
    # 6. Tomar decisión según respuesta de la IA
    action = analysis.get("action", "IGNORE")
    
    if action == "IGNORE":
        # No hay infracción, no hacer nada
        return
    
    elif action == "IMMEDIATE":
        # Infracción clara, castigo directo
        await handle_immediate_action(message, analysis, user_history)
    
    elif action == "VERIFY":
        # Caso dudoso, pedir confirmación
        await handle_verify_action(message, analysis, bot)


def setup_moderation_events(bot: discord.Client) -> None:
    """
    Configura el evento on_message en el bot.
    Llamar esta función después de crear el cliente.
    """
    @bot.event
    async def on_message(message: discord.Message):
        await process_message(message, bot)
        
        # Importante: procesar comandos si usas commands.Bot
        if hasattr(bot, 'process_commands'):
            await bot.process_commands(message)
