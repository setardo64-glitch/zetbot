# 🤖 Bot de Automoderación Avanzado para Discord

Bot de moderación inteligente que usa IA (Groq) para detectar toxicidad real vs bromas entre amigos.

---

## 🛠️ Tecnologías

| Tecnología | Uso |
|------------|-----|
| **Python 3.10+** | Lenguaje principal |
| **discord.py 2.x** | Librería para Discord |
| **aiosqlite** | Base de datos SQLite asíncrona |
| **Groq API** | IA para análisis de mensajes (LLaMA 3.1) |
| **python-dotenv** | Gestión de variables de entorno |

---

## 📁 Estructura del Proyecto

```
discord_modbot/
├── main.py                 # Punto de entrada
├── .env                    # Credenciales (crear manualmente)
├── requirements.txt        # Dependencias
├── moderation.db           # Base de datos (se crea automáticamente)
│
├── database/               # MÓDULO 1: Base de datos
│   ├── __init__.py
│   └── db_manager.py       # Gestión SQLite asíncrona
│
├── ai/                     # MÓDULO 2: Inteligencia Artificial
│   ├── __init__.py
│   └── groq_service.py     # Integración con Groq
│
├── memory/                 # MÓDULO 3: Memoria temporal
│   ├── __init__.py
│   └── buffer.py           # Buffer en RAM (deque)
│
├── moderation/             # MÓDULO 4: Lógica de moderación
│   ├── __init__.py
│   └── event_handler.py    # Evento on_message
│
└── commands/               # MÓDULO 5: Comandos slash
    ├── __init__.py
    └── admin_commands.py   # Comandos de administración
```

---

## ⚡ Instalación

### 1. Instalar dependencias
```bash
pip install discord.py aiosqlite groq python-dotenv
```

### 2. Crear archivo `.env`
```env
DISCORD_TOKEN=tu_token_de_discord
GROQ_API_KEY=tu_api_key_de_groq
```

### 3. Ejecutar el bot
```bash
cd discord_modbot
python main.py
```

---

## 🎮 Comandos Disponibles

| Comando | Descripción | Permisos |
|---------|-------------|----------|
| `/leer_reglas [texto]` | Configura las reglas del servidor | Admin |
| `/ver_reglas` | Muestra las reglas actuales | Todos |
| `/vigilar_canal` | Activa moderación en el canal actual | Admin |
| `/dejar_vigilar` | Desactiva moderación del canal | Admin |
| `/historial @usuario` | Ve infracciones de un usuario | Moderador |
| `/absolver [id]` | Elimina una infracción específica | Admin |
| `/estado_bot` | Muestra estadísticas del bot | Todos |

---

## 🧠 Sistema de Moderación IA

### Flujo de Análisis
1. Usuario envía mensaje en canal vigilado
2. Mensaje se guarda en buffer de memoria (últimos 100)
3. IA analiza: mensaje + contexto (15 msgs) + reglas + historial usuario
4. IA decide: `IGNORE`, `VERIFY` o `IMMEDIATE`

### Acciones de la IA

| Acción | Descripción |
|--------|-------------|
| **IGNORE** | No hay infracción, mensaje normal |
| **VERIFY** | Duda razonable, pide confirmación con `TODO_CHILL` |
| **IMMEDIATE** | Infracción clara, castigo directo |

### Sistema VERIFY (Anti Falsos Positivos)
Cuando la IA no está segura si es broma o toxicidad:
1. Bot pregunta: "¿Es broma? Respondan `TODO_CHILL` en 20 seg"
2. Si alguien responde → Falsa alarma, no hay castigo
3. Si nadie responde → Mute de 5 minutos

### Escala de Gravedad (1-10)
- **1-3**: Lenguaje inapropiado leve, spam menor
- **4-6**: Insultos moderados, provocaciones
- **7-8**: Acoso directo, discriminación
- **9-10**: Amenazas, doxxing, contenido ilegal

### Cálculo de Mute
```
Duración = (Gravedad × 2 minutos) × (1 + Reincidencias × 0.5)
Máximo: 24 horas
```

---

## 🗄️ Base de Datos

### Tablas

**config** - Configuración por servidor
| Campo | Tipo | Descripción |
|-------|------|-------------|
| guild_id | INTEGER PK | ID del servidor |
| rules_text | TEXT | Reglas del servidor |
| watched_channels | TEXT | IDs separados por coma |

**users** - Datos de usuarios
| Campo | Tipo | Descripción |
|-------|------|-------------|
| user_id | INTEGER PK | ID del usuario |
| warnings_count | INTEGER | Contador de advertencias |
| last_offense_date | DATETIME | Última infracción |

**infractions** - Historial de infracciones
| Campo | Tipo | Descripción |
|-------|------|-------------|
| id | INTEGER PK | ID autoincremental |
| user_id | INTEGER | Usuario infractor |
| message_content | TEXT | Mensaje original (prueba) |
| reason | TEXT | Razón de la infracción |
| gravity | INTEGER | Gravedad 1-10 |
| timestamp | DATETIME | Fecha y hora |

---

## 🔧 Configuración del Bot en Discord

### Intents Requeridos
En el [Portal de Desarrolladores de Discord](https://discord.com/developers/applications):
1. Ve a tu aplicación → Bot
2. Activa:
   - ✅ MESSAGE CONTENT INTENT
   - ✅ SERVER MEMBERS INTENT

### Permisos del Bot
El bot necesita estos permisos en el servidor:
- `Moderate Members` (para timeout/mute)
- `Send Messages`
- `Embed Links`
- `Read Message History`

---

## 📝 Ejemplo de Uso

```
1. Invita el bot a tu servidor
2. Usa /leer_reglas "No insultos, no spam, respeto mutuo"
3. Ve al canal que quieres moderar
4. Usa /vigilar_canal
5. ¡Listo! El bot ahora analiza mensajes en ese canal
```

---

## 🔑 Obtener API Keys

### Discord Token
1. Ve a https://discord.com/developers/applications
2. Crea una aplicación → Bot → Reset Token

### Groq API Key
1. Ve a https://console.groq.com
2. Crea cuenta → API Keys → Create

---

## ⚠️ Notas Importantes

- El bot usa el modelo `llama-3.1-8b-instant` de Groq (rápido y gratuito)
- La memoria en RAM se pierde al reiniciar el bot
- La base de datos SQLite persiste entre reinicios
- El sistema VERIFY evita falsos positivos en bromas entre amigos
