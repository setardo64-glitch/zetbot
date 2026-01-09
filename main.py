"""
BOT DE AUTOMODERACIÓN AVANZADO PARA DISCORD
Punto de entrada principal del bot.

Usa discord.py + Groq AI para moderación inteligente.
"""

import os
import asyncio
import discord
from discord.ext import commands
from dotenv import load_dotenv

# Cargar variables de entorno
load_dotenv()

# Importar módulos del bot
from database import init_database
from ai import init_groq_client
from moderation import process_message
from keep_alive import start_web_server


class ModerationBot(commands.Bot):
    """Bot de moderación con IA integrada."""
    
    def __init__(self):
        # Configurar intents necesarios
        intents = discord.Intents.default()
        intents.message_content = True  # Para leer contenido de mensajes
        intents.members = True  # Para gestionar miembros
        intents.guilds = True
        
        super().__init__(
            command_prefix="!",  # Prefix para comandos legacy (opcional)
            intents=intents,
            description="Bot de Automoderación con IA"
        )
    
    async def setup_hook(self) -> None:
        """Se ejecuta antes de que el bot esté listo."""
        print("🔧 Inicializando componentes...")
        
        # Inicializar servidor web para keep-alive
        await start_web_server()
        
        # Inicializar base de datos
        await init_database()
        print("✅ Base de datos inicializada")
        
        # Inicializar cliente de Groq
        init_groq_client()
        print("✅ Cliente Groq inicializado")
        
        # Cargar comandos slash
        await self.load_extension("commands.admin_commands")
        print("✅ Comandos cargados")
        
        # Sincronizar comandos con Discord
        await self.tree.sync()
        print("✅ Comandos sincronizados con Discord")
    
    async def on_ready(self) -> None:
        """Se ejecuta cuando el bot está conectado y listo."""
        print(f"\n{'='*50}")
        print(f"🤖 Bot conectado como: {self.user.name}")
        print(f"🆔 ID: {self.user.id}")
        print(f"📡 Servidores: {len(self.guilds)}")
        print(f"{'='*50}\n")
        
        # Establecer estado del bot
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name="el chat 👁️"
            )
        )

    
    async def on_message(self, message: discord.Message) -> None:
        """
        Evento principal de moderación.
        Procesa cada mensaje a través del sistema de IA.
        """
        # Procesar moderación
        await process_message(message, self)
        
        # Procesar comandos (importante para comandos con prefix)
        await self.process_commands(message)
    
    async def on_command_error(self, ctx: commands.Context, error: Exception) -> None:
        """Manejo global de errores de comandos."""
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ No tienes permisos para usar este comando.")
        elif isinstance(error, commands.MemberNotFound):
            await ctx.send("❌ Usuario no encontrado.")
        else:
            print(f"[ERROR] {type(error).__name__}: {error}")


def main():
    """Función principal para ejecutar el bot."""
    # Verificar token
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        print("❌ ERROR: DISCORD_TOKEN no está configurado en .env")
        print("   Crea un archivo .env con tu token de Discord")
        return
    
    # Verificar API key de Groq
    groq_key = os.getenv("GROQ_API_KEY")
    if not groq_key:
        print("❌ ERROR: GROQ_API_KEY no está configurado en .env")
        print("   Obtén tu API key en https://console.groq.com")
        return
    
    print("🚀 Iniciando Bot de Automoderación...")
    
    # Crear y ejecutar el bot
    bot = ModerationBot()
    bot.run(token)


if __name__ == "__main__":
    main()
