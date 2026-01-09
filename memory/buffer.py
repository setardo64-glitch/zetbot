"""
MÓDULO 3: GESTIÓN DE MEMORIA (BUFFER)
Sistema de memoria volátil en RAM para contexto de conversaciones.
"""

from collections import deque
from datetime import datetime
from typing import Dict, Deque, Optional

# Diccionario global: channel_id -> deque de mensajes
# Cada canal tiene su propio buffer de hasta 100 mensajes
channel_memory: Dict[int, Deque[dict]] = {}

# Tamaño máximo del buffer por canal
MAX_BUFFER_SIZE = 100


def add_to_memory(channel_id: int, author: str, content: str) -> None:
    """
    Agrega un mensaje al buffer de memoria de un canal.
    
    Args:
        channel_id: ID del canal de Discord
        author: Nombre del autor del mensaje
        content: Contenido del mensaje
    """
    # Crear el deque si no existe para este canal
    if channel_id not in channel_memory:
        channel_memory[channel_id] = deque(maxlen=MAX_BUFFER_SIZE)
    
    # Agregar el mensaje con timestamp
    channel_memory[channel_id].append({
        "author": author,
        "content": content,
        "time": datetime.now().strftime("%H:%M:%S")
    })


def get_chat_context(channel_id: int, limit: int = 15) -> str:
    """
    Obtiene los últimos mensajes de un canal formateados como texto.
    Este string se envía a la IA para dar contexto de la conversación.
    
    Args:
        channel_id: ID del canal de Discord
        limit: Número máximo de mensajes a devolver (default: 15)
    
    Returns:
        String formateado con el historial de mensajes
    """
    if channel_id not in channel_memory:
        return ""
    
    # Obtener los últimos 'limit' mensajes
    messages = list(channel_memory[channel_id])[-limit:]
    
    if not messages:
        return ""
    
    # Formatear como texto legible para la IA
    formatted_lines = []
    for msg in messages:
        formatted_lines.append(f"[{msg['time']}] {msg['author']}: {msg['content']}")
    
    return "\n".join(formatted_lines)


def clear_channel_memory(channel_id: int) -> None:
    """
    Limpia la memoria de un canal específico.
    Útil para comandos de administración.
    """
    if channel_id in channel_memory:
        channel_memory[channel_id].clear()


def get_memory_stats() -> Dict[str, int]:
    """
    Devuelve estadísticas de uso de memoria.
    Útil para debugging y monitoreo.
    """
    return {
        "channels_tracked": len(channel_memory),
        "total_messages": sum(len(deq) for deq in channel_memory.values())
    }
