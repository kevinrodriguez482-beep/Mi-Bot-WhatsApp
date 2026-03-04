"""
Bot WhatsApp - Eliminador de Precios con Selección de Grupos
Permite configurar:
- Grupo ORIGEN: de dónde recibir las fotos
- Grupo DESTINO: a dónde reenviar las fotos
"""

import os
import requests
from flask import Flask, request
from dotenv import load_dotenv
from datetime import datetime
import logging
from PIL import Image
from io import BytesIO
import pytesseract
import re
import cv2
import numpy as np
from collections import defaultdict
import json

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Configuración
WHATSAPP_API_URL = "https://graph.instagram.com/v18.0"
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID")
ACCESS_TOKEN = os.getenv("ACCESS_TOKEN")
WEBHOOK_VERIFY_TOKEN = os.getenv("WEBHOOK_VERIFY_TOKEN", "token")

# GRUPOS CONFIGURABLES
# Estos son los grupos de los que recibir y a los que enviar
GRUPOS_CONFIG = {
    "origen": os.getenv("GRUPO_ORIGEN", ""),      # ID del grupo origen
    "destino": os.getenv("GRUPO_DESTINO", "")     # ID del grupo destino
}

# Si no hay IDs de grupo, usar números de teléfono como fallback
DESTINATION_PHONE = os.getenv("DESTINATION_PHONE", "")

# Configuración de eliminación de precios
MIN_PRICE = int(os.getenv("MIN_PRICE", "1000"))
MAX_PRICE = int(os.getenv("MAX_PRICE", "200000"))
REMOVAL_METHOD = os.getenv("REMOVAL_METHOD", "blur")
BLUR_STRENGTH = int(os.getenv("BLUR_STRENGTH", "25"))
PIXELATE_SIZE = int(os.getenv("PIXELATE_SIZE", "15"))

# Rate limiting
rate_limit = defaultdict(list)
MAX_PHOTOS_PER_MINUTE = 10

# Patrones de precios
PRICE_PATTERNS = [
    r'\$\s*[\d\.,]{3,20}',
    r'[\d\.]{1,20}\s*(?:peso|pesos|CLP|USD|clp|usd)',
    r'(?<![a-zA-Z])([\d]{1,3}\.){1,3}[\d]{3}(?![a-zA-Z\d])',
]

# Almacenar información de grupos (para admin)
grupos_activos = {}
historial_procesamiento = []


def detect_prices_in_image(image_data):
    """Detecta precios en imagen usando OCR"""
    try:
        img = Image.open(BytesIO(image_data))
        img_cv = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
        img_gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)
        
        ocr_data = pytesseract.image_to_data(
            img_gray,
            lang='spa+eng',
            output_type=pytesseract.Output.DICT
        )
        
        precios = []
        
        for i in range(len(ocr_data['text'])):
            text = ocr_data['text'][i].strip()
            
            if not text or len(text) < 2:
                continue
            
            tiene_precio = False
            for pattern in PRICE_PATTERNS:
                if re.search(pattern, text, re.IGNORECASE):
                    tiene_precio = True
                    break
            
            if tiene_precio:
                x = ocr_data['left'][i]
                y = ocr_data['top'][i]
                w = ocr_data['width'][i]
                h = ocr_data['height'][i]
                
                padding = 10
                x = max(0, x - padding)
                y = max(0, y - padding)
                w = w + (padding * 2)
                h = h + (padding * 2)
                
                precios.append({
                    'texto': text,
                    'bbox': (x, y, w, h),
                    'confidence': ocr_data['confidence'][i]
                })
        
        return precios
    
    except Exception as e:
        logger.warning(f"Error en OCR: {str(e)}")
        return []


def apply_blur(image_cv, precios, strength=25):
    """Aplica desenfoque"""
    for precio in precios:
        x, y, w, h = precio['bbox']
        x, y = int(x), int(y)
        w, h = int(w), int(h)
        
        x2 = min(x + w, image_cv.shape[1])
        y2 = min(y + h, image_cv.shape[0])
        
        if x < image_cv.shape[1] and y < image_cv.shape[0]:
            roi = image_cv[y:y2, x:x2]
            kernel_size = max(3, strength | 1)
            blurred = cv2.GaussianBlur(roi, (kernel_size, kernel_size), 0)
            image_cv[y:y2, x:x2] = blurred
    
    return image_cv


def apply_pixelate(image_cv, precios, pixel_size=15):
    """Pixela el área"""
    for precio in precios:
        x, y, w, h = precio['bbox']
        x, y = int(x), int(y)
        w, h = int(w), int(h)
        
        x2 = min(x + w, image_cv.shape[1])
        y2 = min(y + h, image_cv.shape[0])
        
        if x < image_cv.shape[1] and y < image_cv.shape[0]:
            roi = image_cv[y:y2, x:x2]
            tiny = cv2.resize(roi, (max(1, w // pixel_size), max(1, h // pixel_size)))
            pixelated = cv2.resize(tiny, (x2-x, y2-y), interpolation=cv2.INTER_NEAREST)
            image_cv[y:y2, x:x2] = pixelated
    
    return image_cv


def apply_black_rectangle(image_cv, precios):
    """Rectángulo negro"""
    for precio in precios:
        x, y, w, h = precio['bbox']
        x, y = int(x), int(y)
        w, h = int(w), int(h)
        
        x2 = min(x + w, image_cv.shape[1])
        y2 = min(y + h, image_cv.shape[0])
        
        if x < image_cv.shape[1] and y < image_cv.shape[0]:
            cv2.rectangle(image_cv, (x, y), (x2, y2), (0, 0, 0), -1)
    
    return image_cv


def apply_inpaint(image_cv, precios):
    """Relleno inteligente"""
    try:
        mask = np.zeros(image_cv.shape[:2], dtype=np.uint8)
        
        for precio in precios:
            x, y, w, h = precio['bbox']
            x, y = int(x), int(y)
            w, h = int(w), int(h)
            
            x2 = min(x + w, image_cv.shape[1])
            y2 = min(y + h, image_cv.shape[0])
            
            if x < image_cv.shape[1] and y < image_cv.shape[0]:
                cv2.rectangle(mask, (x, y), (x2, y2), 255, -1)
        
        result = cv2.inpaint(image_cv, mask, 3, cv2.INPAINT_TELEA)
        return result
    
    except Exception as e:
        logger.warning(f"Inpaint falló: {str(e)}")
        return apply_blur(image_cv, precios, BLUR_STRENGTH)


def process_image(image_data, precios, method='blur'):
    """Procesa imagen eliminando precios"""
    try:
        img = Image.open(BytesIO(image_data))
        image_cv = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
        
        if method == 'blur':
            image_cv = apply_blur(image_cv, precios, BLUR_STRENGTH)
        elif method == 'pixelate':
            image_cv = apply_pixelate(image_cv, precios, PIXELATE_SIZE)
        elif method == 'black':
            image_cv = apply_black_rectangle(image_cv, precios)
        elif method == 'inpaint':
            image_cv = apply_inpaint(image_cv, precios)
        else:
            image_cv = apply_blur(image_cv, precios, BLUR_STRENGTH)
        
        img_rgb = cv2.cvtColor(image_cv, cv2.COLOR_BGR2RGB)
        img_result = Image.fromarray(img_rgb)
        
        output = BytesIO()
        img_result.save(output, format='JPEG', quality=92)
        
        return output.getvalue()
    
    except Exception as e:
        logger.error(f"Error procesando: {str(e)}")
        return image_data


@app.route("/webhook", methods=["GET"])
def verify_webhook():
    """Verifica webhook"""
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")
    
    if token == WEBHOOK_VERIFY_TOKEN:
        logger.info("✓ Webhook verificado correctamente")
        return challenge
    
    logger.warning("✗ Token webhook inválido")
    return "Invalid token", 403


@app.route("/webhook", methods=["POST"])
def handle_webhook():
    """Procesa mensajes entrantes"""
    try:
        data = request.get_json()
        
        for entry in data.get("entry", []):
            for messaging_event in entry.get("messaging", []):
                sender_id = messaging_event.get("sender", {}).get("id")
                recipient_id = messaging_event.get("recipient", {}).get("id")
                message = messaging_event.get("message", {})
                
                # Registrar grupo origen
                if sender_id and sender_id not in grupos_activos:
                    grupos_activos[sender_id] = {
                        'nombre': f'Grupo {sender_id}',
                        'primera_actividad': datetime.now().isoformat(),
                        'total_mensajes': 0
                    }
                
                if sender_id:
                    grupos_activos[sender_id]['total_mensajes'] += 1
                
                # Verificar que es del grupo origen
                if GRUPOS_CONFIG['origen'] and sender_id != GRUPOS_CONFIG['origen']:
                    logger.info(f"Mensaje de grupo diferente: {sender_id}")
                    continue
                
                if is_rate_limited(sender_id):
                    send_message(sender_id, "⏱️ Espera antes de enviar más fotos")
                    continue
                
                if message.get("attachments"):
                    for attachment in message.get("attachments", []):
                        if attachment.get("type") == "image":
                            process_photo(sender_id, attachment)
                
                elif message.get("text"):
                    handle_text_command(sender_id, message["text"])
        
        return "ok", 200
    
    except Exception as e:
        logger.error(f"Error webhook: {str(e)}")
        return "error", 500


def is_rate_limited(sender_id):
    """Verifica rate limiting"""
    now = datetime.now()
    rate_limit[sender_id] = [
        ts for ts in rate_limit[sender_id] 
        if (now - ts).seconds < 60
    ]
    
    if len(rate_limit[sender_id]) >= MAX_PHOTOS_PER_MINUTE:
        return True
    
    rate_limit[sender_id].append(now)
    return False


def process_photo(sender_id, attachment):
    """Procesa foto: detecta y elimina precios"""
    try:
        image_url = attachment.get("payload", {}).get("url")
        
        if not image_url:
            send_message(sender_id, "❌ Error: No hay URL de imagen")
            return
        
        # Descargar
        logger.info(f"📥 Descargando imagen de {sender_id}...")
        headers = {"Authorization": f"Bearer {ACCESS_TOKEN}"}
        response = requests.get(image_url, headers=headers, timeout=30)
        
        if response.status_code != 200:
            send_message(sender_id, "❌ Error descargando imagen")
            return
        
        image_data = response.content
        logger.info(f"✓ Imagen descargada ({len(image_data)} bytes)")
        
        # Detectar precios
        logger.info("🔍 Buscando precios...")
        precios = detect_prices_in_image(image_data)
        
        # Registrar en historial
        historial_procesamiento.append({
            'timestamp': datetime.now().isoformat(),
            'sender_id': sender_id,
            'precios_detectados': len(precios),
            'estado': 'procesado'
        })
        
        if precios:
            logger.info(f"📌 Encontrados {len(precios)} precio(s)")
            
            # Procesar imagen
            image_procesada = process_image(image_data, precios, REMOVAL_METHOD)
            
            # Reenviar
            if send_image_to_destination(image_procesada):
                msg_precios = "\n".join([f"• {p['texto']}" for p in precios[:3]])
                msg = (
                    f"✅ *Foto reenviada (precios eliminados)*\n\n"
                    f"Se removieron:\n{msg_precios}"
                )
                if len(precios) > 3:
                    msg += f"\n... y {len(precios)-3} más"
                
                send_message(sender_id, msg)
                logger.info(f"✓ Foto reenviada sin precios")
            else:
                send_message(sender_id, "❌ Error al reenviar")
        
        else:
            # Sin precios, enviar original
            logger.info("✓ Sin precios detectados, reenviando original")
            if send_image_to_destination(image_data):
                send_message(sender_id, "✅ Foto reenviada\n(Sin precios detectados)")
            else:
                send_message(sender_id, "❌ Error al reenviar")
    
    except Exception as e:
        logger.error(f"❌ Error: {str(e)}")
        send_message(sender_id, f"❌ Error al procesar: {str(e)[:40]}")


def send_image_to_destination(image_data):
    """Reenvía imagen al grupo destino"""
    try:
        # Usar grupo destino si está configurado, si no usar número
        destination = GRUPOS_CONFIG['destino'] or DESTINATION_PHONE
        
        if not destination:
            logger.error("❌ No hay destino configurado (GRUPO_DESTINO o DESTINATION_PHONE)")
            return False
        
        url = f"{WHATSAPP_API_URL}/{PHONE_NUMBER_ID}/messages"
        headers = {"Authorization": f"Bearer {ACCESS_TOKEN}"}
        
        files = {"file": ("photo.jpg", image_data, "image/jpeg")}
        data = {
            "messaging_product": "whatsapp",
            "to": destination,
            "type": "image",
        }
        
        response = requests.post(url, files=files, data=data, headers=headers, timeout=30)
        
        if response.status_code != 200:
            logger.error(f"API Error: {response.text}")
            return False
        
        logger.info(f"✓ Imagen enviada a destino: {destination}")
        return True
    
    except Exception as e:
        logger.error(f"Error enviando: {str(e)}")
        return False


def send_message(phone, text):
    """Envía mensaje"""
    try:
        url = f"{WHATSAPP_API_URL}/{PHONE_NUMBER_ID}/messages"
        headers = {
            "Authorization": f"Bearer {ACCESS_TOKEN}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "messaging_product": "whatsapp",
            "to": phone,
            "type": "text",
            "text": {"body": text}
        }
        
        response = requests.post(url, json=payload, headers=headers, timeout=30)
        return response.status_code == 200
    
    except Exception as e:
        logger.error(f"Error: {str(e)}")
        return False


def handle_text_command(sender_id, text):
    """Maneja comandos de texto"""
    cmd = text.strip().lower()
    
    if cmd in ["/help", "/ayuda"]:
        msg = (
            "🤖 *Bot Eliminador de Precios*\n\n"
            "✨ Automáticamente elimina precios de fotos\n\n"
            "Comandos:\n"
            "/help - Esta ayuda\n"
            "/config - Ver configuración\n"
            "/grupos - Ver grupos configurados"
        )
        send_message(sender_id, msg)
    
    elif cmd in ["/config", "/configuracion"]:
        msg = (
            f"⚙️ *Configuración*\n\n"
            f"💰 Precios a eliminar: ${MIN_PRICE:,} - ${MAX_PRICE:,}\n"
            f"🎨 Método: {REMOVAL_METHOD}\n"
            f"📊 Límite: {MAX_PHOTOS_PER_MINUTE} fotos/min"
        )
        send_message(sender_id, msg)
    
    elif cmd == "/grupos":
        if GRUPOS_CONFIG['origen']:
            msg = f"📱 *Grupos Configurados*\n\n🟢 Origen: {GRUPOS_CONFIG['origen']}\n📤 Destino: {GRUPOS_CONFIG['destino']}"
        else:
            msg = "📱 *Grupos Configurados*\n\n❌ No hay grupos específicos configurados"
        send_message(sender_id, msg)


@app.route("/health", methods=["GET"])
def health():
    return {
        "status": "healthy",
        "version": "3.0 - Con selección de grupos",
        "method": REMOVAL_METHOD,
        "grupos_activos": len(grupos_activos)
    }, 200


@app.route("/config", methods=["GET"])
def get_config():
    return {
        "min_price": MIN_PRICE,
        "max_price": MAX_PRICE,
        "removal_method": REMOVAL_METHOD,
        "grupo_origen": GRUPOS_CONFIG['origen'],
        "grupo_destino": GRUPOS_CONFIG['destino'],
        "destination_phone": DESTINATION_PHONE
    }, 200


@app.route("/grupos", methods=["GET"])
def get_grupos():
    """Ver grupos activos"""
    return {
        "grupos_activos": grupos_activos,
        "total_grupos": len(grupos_activos),
        "total_mensajes": sum(g['total_mensajes'] for g in grupos_activos.values())
    }, 200


@app.route("/historial", methods=["GET"])
def get_historial():
    """Ver historial de procesamiento"""
    return {
        "total_procesados": len(historial_procesamiento),
        "ultimos_10": historial_procesamiento[-10:],
        "promedio_precios": sum(h['precios_detectados'] for h in historial_procesamiento) / max(1, len(historial_procesamiento))
    }, 200


if __name__ == "__main__":
    logger.info("🚀 Bot iniciando...")
    logger.info(f"Método de eliminación: {REMOVAL_METHOD}")
    logger.info(f"Rango de precios: ${MIN_PRICE:,} - ${MAX_PRICE:,}")
    
    if GRUPOS_CONFIG['origen']:
        logger.info(f"📱 Grupo origen: {GRUPOS_CONFIG['origen']}")
        logger.info(f"📤 Grupo destino: {GRUPOS_CONFIG['destino']}")
    else:
        logger.info(f"📱 Modo universal: recibe de cualquier grupo")
        logger.info(f"📤 Envía a: {DESTINATION_PHONE or 'No configurado'}")
    
    app.run(debug=False, host='0.0.0.0', port=5000)
