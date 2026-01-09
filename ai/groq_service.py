"""
MÓDULO 2: SERVICIO DE INTELIGENCIA ARTIFICIAL (GROQ)
Integración con la API de Groq para análisis de mensajes.
"""

import os
import json
from typing import Dict, Any, List, Optional
from groq import AsyncGroq

# Cliente asíncrono de Groq
client: Optional[AsyncGroq] = None


def init_groq_client() -> None:
    """Inicializa el cliente de Groq con la API key del entorno."""
    global client
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY no está configurada en las variables de entorno")
    client = AsyncGroq(api_key=api_key)


# ============================================
# SYSTEM PROMPT - EL CEREBRO DEL MODERADOR
# ============================================

SYSTEM_PROMPT = """Eres un moderador de Discord experto en análisis contextual de conversaciones.
Tu trabajo es detectar comportamiento tóxico REAL diferenciándolo del "banter" (bromas entre amigos).

REGLAS DE ANÁLISIS:
1. CONTEXTO ES REY: Analiza los últimos mensajes para entender el tono de la conversación.
2. BANTER vs TOXICIDAD:
   - Banter: Insultos cariñosos entre amigos, sarcasmo evidente, referencias a chistes internos.
   - Toxicidad: Ataques personales genuinos, discriminación, acoso persistente, amenazas.
3. REINCIDENCIA: Si el usuario tiene historial de infracciones, sé más estricto.
4. DUDA = VERIFY: Si no estás 100% seguro, usa VERIFY para que los usuarios confirmen si es broma.

ESCALA DE GRAVEDAD (1-10):
- 1-3: Lenguaje inapropiado leve, spam menor
- 4-6: Insultos moderados, provocaciones, contenido NSFW leve
- 7-8: Acoso directo, discriminación, contenido muy inapropiado
- 9-10: Amenazas, doxxing, contenido ilegal, odio extremo

ACCIONES:
- IGNORE: No hay infracción o es claramente banter inofensivo.
- VERIFY: Hay duda razonable, necesita confirmación de los participantes.
- IMMEDIATE: Infracción clara que requiere castigo inmediato.

IMPORTANTE: Responde ÚNICAMENTE con un JSON válido, sin texto adicional."""


RESPONSE_FORMAT = """{
    "violation": boolean,
    "reason": "string explicando la razón",
    "gravity": int (1-10, solo si violation es true),
    "action": "IMMEDIATE" | "VERIFY" | "IGNORE",
    "explanation": "string breve para mostrar al usuario"
}"""


async def analyze_context(
    current_message: str,
    chat_history: str,
    rules: str,
    user_profile: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Analiza un mensaje en contexto usando Groq.
    
    Args:
        current_message: El mensaje a analizar
        chat_history: Historial reciente del chat (formateado como string)
        rules: Reglas del servidor
        user_profile: Datos del usuario (warnings_count, infracciones previas)
    
    Returns:
        Diccionario con la decisión de la IA:
        {
            "violation": bool,
            "reason": str,
            "gravity": int (1-10),
            "action": "IMMEDIATE" | "VERIFY" | "IGNORE",
            "explanation": str
        }
    """
    if client is None:
        raise RuntimeError("Cliente Groq no inicializado. Llama a init_groq_client() primero.")
    
    # Construir el prompt del usuario con todo el contexto
    user_prompt = f"""REGLAS DEL SERVIDOR:
{rules if rules else "No hay reglas específicas configuradas."}

---

HISTORIAL DE CHAT RECIENTE:
{chat_history if chat_history else "No hay historial disponible."}

---

PERFIL DEL USUARIO QUE ENVIÓ EL MENSAJE:
- Advertencias previas: {user_profile.get('warnings_count', 0)}
- Última infracción: {user_profile.get('last_offense', 'Ninguna')}
- Es reincidente: {"Sí" if user_profile.get('warnings_count', 0) > 0 else "No"}

---

MENSAJE A ANALIZAR:
"{current_message}"

---

Analiza el mensaje en contexto y responde con el JSON en este formato exacto:
{RESPONSE_FORMAT}"""

    try:
        response = await client.chat.completions.create(
            model="llama-3.1-8b-instant",  # Modelo rápido y eficiente
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.3,  # Baja temperatura para respuestas más consistentes
            max_tokens=300,
            response_format={"type": "json_object"}
        )
        
        # Extraer y parsear la respuesta JSON
        content = response.choices[0].message.content
        result = json.loads(content)
        
        # Validar campos requeridos y establecer defaults
        return {
            "violation": result.get("violation", False),
            "reason": result.get("reason", "Sin razón especificada"),
            "gravity": min(10, max(1, result.get("gravity", 1))),
            "action": result.get("action", "IGNORE"),
            "explanation": result.get("explanation", "")
        }
        
    except json.JSONDecodeError:
        # Si la IA no devuelve JSON válido, ignoramos por seguridad
        return {
            "violation": False,
            "reason": "Error al procesar respuesta de IA",
            "gravity": 0,
            "action": "IGNORE",
            "explanation": "No se pudo analizar el mensaje"
        }
    except Exception as e:
        # Cualquier otro error, logueamos y no castigamos
        print(f"[GROQ ERROR] {type(e).__name__}: {e}")
        return {
            "violation": False,
            "reason": f"Error de API: {str(e)}",
            "gravity": 0,
            "action": "IGNORE",
            "explanation": "Error temporal del sistema"
        }
