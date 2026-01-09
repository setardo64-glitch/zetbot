"""
MÓDULO 1: BASE DE DATOS Y MODELOS
Gestión asíncrona de SQLite para el bot de moderación.
"""

import aiosqlite
from datetime import datetime
from typing import Optional, List, Dict, Any

DATABASE_PATH = "moderation.db"


async def init_database() -> None:
    """
    Inicializa las tablas de la base de datos si no existen.
    Se debe llamar al arrancar el bot.
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        # Tabla de configuración por servidor
        await db.execute("""
            CREATE TABLE IF NOT EXISTS config (
                guild_id INTEGER PRIMARY KEY,
                rules_text TEXT DEFAULT '',
                watched_channels TEXT DEFAULT ''
            )
        """)
        
        # Tabla de usuarios y su contador de advertencias
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                warnings_count INTEGER DEFAULT 0,
                last_offense_date DATETIME
            )
        """)
        
        # Tabla de infracciones detalladas
        await db.execute("""
            CREATE TABLE IF NOT EXISTS infractions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                message_content TEXT,
                reason TEXT,
                gravity INTEGER CHECK(gravity >= 1 AND gravity <= 10),
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        """)
        
        await db.commit()


# ============================================
# FUNCIONES DE GESTIÓN DE USUARIOS E INFRACCIONES
# ============================================

async def add_warning(user_id: int, reason: str, gravity: int, message: str) -> int:
    """
    Registra una nueva infracción y actualiza el contador del usuario.
    
    Args:
        user_id: ID del usuario de Discord
        reason: Razón de la infracción detectada por la IA
        gravity: Gravedad de 1 a 10
        message: Contenido del mensaje infractor (la prueba)
    
    Returns:
        ID de la infracción creada
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        # Insertar o actualizar el usuario
        await db.execute("""
            INSERT INTO users (user_id, warnings_count, last_offense_date)
            VALUES (?, 1, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                warnings_count = warnings_count + 1,
                last_offense_date = ?
        """, (user_id, datetime.now(), datetime.now()))
        
        # Registrar la infracción
        cursor = await db.execute("""
            INSERT INTO infractions (user_id, message_content, reason, gravity, timestamp)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, message, reason, gravity, datetime.now()))
        
        await db.commit()
        return cursor.lastrowid


async def get_user_history(user_id: int) -> Dict[str, Any]:
    """
    Obtiene el historial completo de un usuario.
    
    Args:
        user_id: ID del usuario de Discord
    
    Returns:
        Diccionario con datos del usuario y lista de infracciones
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        
        # Obtener datos del usuario
        cursor = await db.execute(
            "SELECT * FROM users WHERE user_id = ?", (user_id,)
        )
        user_row = await cursor.fetchone()
        
        # Obtener todas sus infracciones ordenadas por fecha
        cursor = await db.execute("""
            SELECT id, message_content, reason, gravity, timestamp
            FROM infractions
            WHERE user_id = ?
            ORDER BY timestamp DESC
        """, (user_id,))
        infractions = await cursor.fetchall()
        
        return {
            "user_id": user_id,
            "warnings_count": user_row["warnings_count"] if user_row else 0,
            "last_offense": user_row["last_offense_date"] if user_row else None,
            "infractions": [
                {
                    "id": row["id"],
                    "message": row["message_content"],
                    "reason": row["reason"],
                    "gravity": row["gravity"],
                    "timestamp": row["timestamp"]
                }
                for row in infractions
            ]
        }


async def get_user_warnings_count(user_id: int) -> int:
    """
    Obtiene solo el contador de advertencias de un usuario.
    Útil para calcular reincidencia rápidamente.
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute(
            "SELECT warnings_count FROM users WHERE user_id = ?", (user_id,)
        )
        row = await cursor.fetchone()
        return row[0] if row else 0


async def remove_infraction(infraction_id: int) -> bool:
    """
    Elimina una infracción específica y actualiza el contador del usuario.
    
    Args:
        infraction_id: ID de la infracción a eliminar
    
    Returns:
        True si se eliminó correctamente, False si no existía
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        # Primero obtenemos el user_id de la infracción
        cursor = await db.execute(
            "SELECT user_id FROM infractions WHERE id = ?", (infraction_id,)
        )
        row = await cursor.fetchone()
        
        if not row:
            return False
        
        user_id = row[0]
        
        # Eliminar la infracción
        await db.execute("DELETE FROM infractions WHERE id = ?", (infraction_id,))
        
        # Decrementar el contador del usuario (mínimo 0)
        await db.execute("""
            UPDATE users 
            SET warnings_count = MAX(0, warnings_count - 1)
            WHERE user_id = ?
        """, (user_id,))
        
        await db.commit()
        return True


# ============================================
# FUNCIONES DE CONFIGURACIÓN DEL SERVIDOR
# ============================================

async def get_rules(guild_id: int) -> str:
    """
    Obtiene el texto de las reglas configuradas para un servidor.
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute(
            "SELECT rules_text FROM config WHERE guild_id = ?", (guild_id,)
        )
        row = await cursor.fetchone()
        return row[0] if row else ""


async def set_rules(guild_id: int, rules_text: str) -> None:
    """
    Establece o actualiza las reglas de un servidor.
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""
            INSERT INTO config (guild_id, rules_text, watched_channels)
            VALUES (?, ?, '')
            ON CONFLICT(guild_id) DO UPDATE SET rules_text = ?
        """, (guild_id, rules_text, rules_text))
        await db.commit()


async def get_watched_channels(guild_id: int) -> List[int]:
    """
    Obtiene la lista de canales vigilados de un servidor.
    
    Returns:
        Lista de IDs de canales (enteros)
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute(
            "SELECT watched_channels FROM config WHERE guild_id = ?", (guild_id,)
        )
        row = await cursor.fetchone()
        
        if not row or not row[0]:
            return []
        
        # Convertir string separado por comas a lista de enteros
        return [int(ch_id) for ch_id in row[0].split(",") if ch_id.strip()]


async def add_watched_channel(guild_id: int, channel_id: int) -> bool:
    """
    Agrega un canal a la lista de vigilancia.
    
    Returns:
        True si se agregó, False si ya estaba en la lista
    """
    channels = await get_watched_channels(guild_id)
    
    if channel_id in channels:
        return False
    
    channels.append(channel_id)
    channels_str = ",".join(str(ch) for ch in channels)
    
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""
            INSERT INTO config (guild_id, rules_text, watched_channels)
            VALUES (?, '', ?)
            ON CONFLICT(guild_id) DO UPDATE SET watched_channels = ?
        """, (guild_id, channels_str, channels_str))
        await db.commit()
    
    return True


async def remove_watched_channel(guild_id: int, channel_id: int) -> bool:
    """
    Quita un canal de la lista de vigilancia.
    
    Returns:
        True si se quitó, False si no estaba en la lista
    """
    channels = await get_watched_channels(guild_id)
    
    if channel_id not in channels:
        return False
    
    channels.remove(channel_id)
    channels_str = ",".join(str(ch) for ch in channels)
    
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            "UPDATE config SET watched_channels = ? WHERE guild_id = ?",
            (channels_str, guild_id)
        )
        await db.commit()
    
    return True
