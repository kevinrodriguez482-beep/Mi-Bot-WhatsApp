#!/usr/bin/env python3
"""
Herramienta para obtener ID de grupo de WhatsApp
Uso: python3 obtener_grupo_id.py
"""

import sys
from datetime import datetime

def main():
    print("\n" + "="*60)
    print("📱 OBTENER ID DE GRUPO DE WHATSAPP")
    print("="*60 + "\n")
    
    print("MÉTODO 1: Desde WhatsApp Web (MÁS FÁCIL)")
    print("-" * 60)
    print("""
1. Abre tu navegador: https://web.whatsapp.com
2. Escanea el código QR con tu teléfono
3. Haz clic en el GRUPO que quieres
4. Mira la URL en la barra de direcciones

URL de NÚMERO individual se ve así:
   https://web.whatsapp.com/send?phone=56912345678

URL de GRUPO se ve así:
   https://web.whatsapp.com/send?phone=5569123456789-1234567890

El ID DEL GRUPO es la parte después de "phone=":
   5569123456789-1234567890
   ↑
   COPIA ESTO
""")
    
    print("\n")
    print("MÉTODO 2: Desde WhatsApp en tu Teléfono (Android)")
    print("-" * 60)
    print("""
1. Abre WhatsApp
2. Abre el GRUPO
3. Toca el nombre del grupo (en la parte de arriba)
4. En la pantalla de Información del grupo,
   busca algo como:
   - "ID del grupo"
   - "Identificador"
   - "Phone number" (con -XXXX al final)

El formato será: XXXXXXXXXXXXXXX-XXXXXXXXX
""")
    
    print("\n")
    print("FORMATO DEL ID")
    print("-" * 60)
    print("""
Hay 2 formatos de ID de grupo:

FORMATO 1 (Más común):
   5569123456789-1234567890
   ↑ Código país + número
                ↑ ID único del grupo

FORMATO 2 (Más nuevo):
   120363123456789@g.us
   (este funciona igual)

⚠️ NO incluyas @g.us en tu configuración
✅ Solo: 5569123456789-1234567890
""")
    
    print("\n")
    print("EJEMPLO DE CONFIGURACIÓN")
    print("-" * 60)
    print("""
Tu archivo .env quedaría así:

# Grupo de ORIGEN (de donde recibir fotos)
GRUPO_ORIGEN=5569123456789-1234567890

# Grupo DESTINO (a donde enviar fotos)
GRUPO_DESTINO=5569123456789-1234567891

O si quieres enviar a un número personal:

# Número personal (donde recibirás las fotos)
DESTINATION_PHONE=56912345678
""")
    
    print("\n")
    print("CÓMO OBTENER LOS IDS - PASO A PASO")
    print("="*60)
    
    print("\n✅ PASO 1: Ir a WhatsApp Web")
    print("   └─ Abre: https://web.whatsapp.com")
    
    print("\n✅ PASO 2: Escanear código QR")
    print("   └─ Usa tu teléfono para escanear")
    
    print("\n✅ PASO 3: Seleccionar grupo ORIGEN")
    print("   └─ Haz clic en el grupo de donde quieres recibir")
    print("   └─ Copia la URL: https://web.whatsapp.com/send?phone=AQUI_EL_ID")
    print("   └─ ID: 5569123456789-1234567890")
    
    print("\n✅ PASO 4: Seleccionar grupo DESTINO")
    print("   └─ Haz clic en otro grupo si lo quieres")
    print("   └─ Copia la URL y el ID")
    
    print("\n✅ PASO 5: Configurar .env")
    print("   └─ Abre: nano .env  (o tu editor)")
    print("   └─ Pega los IDs en:")
    print("      GRUPO_ORIGEN=5569123456789-1234567890")
    print("      GRUPO_DESTINO=5569123456789-1234567891")
    
    print("\n✅ PASO 6: Reiniciar el bot")
    print("   └─ Ctrl+C para detener")
    print("   └─ python3 whatsapp_bot_con_grupos.py")
    
    print("\n")
    print("VERIFICAR QUE FUNCIONA")
    print("="*60)
    print("""
Una vez que el bot está corriendo:

# Ver configuración
curl http://localhost:5000/config

# Ver grupos activos
curl http://localhost:5000/grupos

# Ver historial
curl http://localhost:5000/historial
""")
    
    print("\n")
    print("PRUEBA FINAL")
    print("="*60)
    print("""
1. Abre WhatsApp en tu teléfono
2. Ve al GRUPO_ORIGEN
3. Envía una FOTO CON PRECIO
4. Espera 5-10 segundos
5. Revisa el GRUPO_DESTINO
6. ¡Deberías ver la FOTO SIN PRECIO! ✅
""")
    
    print("\n" + "="*60)
    print("💡 TIPS")
    print("="*60)
    print("""
✓ Puedes tener múltiples grupos origen enviando a 1 destino
✓ Puedes cambiar grupos editando .env y reiniciando
✓ El bot registra todos los grupos que envían mensajes
✓ Ver /grupos para saber qué grupos están activos

¿No funciona? Verifica:
  1. ¿El ID está completo? (Ej: 5569123456789-1234567890)
  2. ¿Tiene el formato correcto?
  3. ¿Has reiniciado el bot después de cambiar .env?
  4. ¿Revisaste los logs del bot?
""")
    
    print("\n")
    print("="*60)
    print("¿TODAVÍA CON DUDAS?")
    print("="*60)
    print("""
1. Lee: GUIA_SELECCIONAR_GRUPOS.md
2. Revisa los logs del bot
3. Prueba con http://localhost:5000/config
4. Abre un ticket de soporte
""")
    
    print("\n")

if __name__ == "__main__":
    main()
