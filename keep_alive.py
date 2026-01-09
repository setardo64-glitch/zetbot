"""
KEEP ALIVE - Servidor web para mantener el bot activo en Render
Un cron externo hará ping a este servidor cada 14 minutos.
"""

from aiohttp import web
import asyncio

async def health_check(request):
    """Endpoint de health check para el cron."""
    return web.Response(text="Bot is alive!", status=200)

async def start_web_server():
    """Inicia el servidor web en segundo plano."""
    app = web.Application()
    app.router.add_get("/", health_check)
    app.router.add_get("/health", health_check)
    
    runner = web.AppRunner(app)
    await runner.setup()
    
    # Render asigna el puerto via variable de entorno
    import os
    port = int(os.getenv("PORT", 8080))
    
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    print(f"✅ Servidor web iniciado en puerto {port}")
