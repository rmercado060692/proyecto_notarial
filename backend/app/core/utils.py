import re
from num2words import num2words
from typing import List, Tuple

def extract_monetary_amounts(text: str) -> List[Tuple[float, str]]:
    """
    Intenta extraer montos numéricos y sus posibles representaciones en texto cercano.
    Retorna una lista de tuplas (monto_numerico, contexto_texto).
    """
    # Patrón básico para montos: S/ 1000, US$ 500.00, 10,000.00
    # Simplificado para demo
    amounts = []
    
    # Busca patrones como "S/ 10,000.00" o "US$ 500"
    pattern = r'(S/|US\$|\$)\s?(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)'
    matches = re.finditer(pattern, text)
    
    for match in matches:
        currency = match.group(1)
        amount_str = match.group(2).replace(',', '')
        try:
            amount = float(amount_str)
            # Tomar un contexto de caracteres alrededor para buscar la versión en letras
            start = match.start()
            end = match.end()
            # Contexto: 100 caracteres antes y después
            context_start = max(0, start - 100)
            context_end = min(len(text), end + 200) # Más contexto adelante que es donde suele estar el texto
            context = text[context_start:context_end]
            amounts.append((amount, context))
        except ValueError:
            continue
            
    return amounts

def verify_amount_congruence(amount: float, text_context: str) -> bool:
    """
    Verifica si el monto en letras está presente en el contexto y coincide.
    Soporta formato "CON XX/100 SOLES" para decimales.
    """
    # 1. Separar parte entera y decimal
    amount_int = int(amount)
    amount_dec = int(round((amount - amount_int) * 100))
    
    # 2. Convertir parte entera a letras
    try:
        text_int = num2words(amount_int, lang='es')
    except NotImplementedError:
        return True
        
    # 3. Construir patrones esperados para decimales
    # Ej: "con 17/100", "con 17/100 soles", "con diecisiete centimos"
    text_dec_fraction = f"{amount_dec}/100"
    
    # 4. Normalizar texto y contexto
    # Reemplazos comunes: "un mil" -> "mil", "veintiun" -> "veintiún" (ignorar acentos en búsqueda simple)
    text_int_clean = text_int.lower().replace(" punto ", " ").replace(" coma ", " ")
    context_clean = text_context.lower()
    
    # 5. Verificación de la parte ENTERA
    # Dividimos en palabras clave (ej: "dieciocho", "mil", "ciento", "ocho")
    keywords = text_int_clean.split()
    keywords = [k for k in keywords if k not in ['de', 'con', 'y', 'los', 'las']]
    
    matches = 0
    for kw in keywords:
        if kw in context_clean:
            matches += 1
            
    # Si la parte entera no coincide mayoritariamente, fallamos
    if len(keywords) > 0 and (matches / len(keywords)) < 0.8:
        return False
        
    # 6. Verificación de la parte DECIMAL (si existe decimales > 0)
    if amount_dec > 0:
        # Buscamos la fracción "XX/100" en el contexto
        if text_dec_fraction not in context_clean:
            # Si no está "17/100", tal vez está en letras "diecisiete"
            try:
                text_dec_words = num2words(amount_dec, lang='es').lower()
                if text_dec_words not in context_clean:
                    return False # Falla parte decimal
            except:
                return False
                
    return True
