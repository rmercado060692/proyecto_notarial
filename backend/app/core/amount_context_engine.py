import re
from typing import List, Dict, Any, Optional

class AmountContextEngine:
    """
    Motor de Contexto Financiero (Nivel A).
    Clasifica montos numéricos y textuales por categoría (Precio, Cuota, Interés)
    y verifica congruencia estrictamente dentro de la misma categoría.
    """
    
    # Patrones para clasificar el TIPO de monto según el contexto cercano
    PATTERNS_CONTEXT = {
        "price_total": [
            r"precio de venta", r"precio pactado", r"valor de venta", 
            r"suma de", r"ascendente a la suma de", r"precio total",
            r"cancelado", r"totalidad"
        ],
        "monthly_payment": [
            r"cuota mensual", r"pago mensual", r"mensualidades", 
            r"armadas mensuales", r"vencimiento mensual", r"letras mensuales"
        ],
        "initial_payment": [
            r"cuota inicial", r"enganche", r"adelanto", 
            r"a la firma de la minuta", r"pago a cuenta",
            r"cuota única", r"pago único"
        ],
        "interest": [
            r"interés", r"intereses", r"tasa de interés", 
            r"interés compensatorio", r"interés moratorio"
        ],
        "penalty": [
            r"penalidad", r"multa", r"cláusula penal"
        ]
    }

    # Diccionario para convertir texto a número (básico)
    TEXT_TO_NUM = {
        "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
        "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10,
        "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
        "dieciseis": 16, "dieciséis": 16, "veinte": 20, "veinti": 20, "treinta": 30,
        "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70,
        "ochenta": 80, "noventa": 90, "cien": 100, "ciento": 100,
        "mil": 1000, "millón": 1000000, "millones": 1000000
    }

    @staticmethod
    def validate_financial_clauses(clauses: List[Dict[str, str]]) -> List[Dict[str, Any]]:
        """
        Nivel Arquitectura (Opción A): Validación contextual por cláusulas segmentadas.
        Evita mezclar contextos (Precio vs Penalidad).
        """
        issues = []
        for clause in clauses:
            header = clause["header"].upper()
            content = clause["content"]
            
            # Skip clauses that are clearly not financial to save time/reduce noise
            # But be careful, sometimes price is in "SEGUNDO: DEL OBJETO" if poorly drafted.
            # Safe list of keywords to analyze:
            financial_keywords = ["PRECIO", "VALOR", "PAGO", "MONTO", "DÓLARES", "SOLES", "INTERÉS", "PENALIDAD", "CUOTA", "SALDO", "U.I.T", "UIT"]
            
            combined_text = f"{header}\n{content}"
            
            if not any(k in combined_text.upper() for k in financial_keywords):
                continue
                
            # Validate congruence ONLY within this clause
            clause_issues = AmountContextEngine.validate_congruence(combined_text)
            
            for issue in clause_issues:
                # Enrich with clause info
                issue["context_block"] = f"[{header}] {issue['numeric']} vs {issue['textual']}"
                # Adjust severity based on clause type?
                if "PENALIDAD" in header and issue["severity"] == "CRITICAL":
                     # Penalties are often percentages or small amounts, maybe less critical if mismatches are minor
                     pass
                issues.append(issue)
                
        return issues

    @staticmethod
    def validate_financial_blocks(blocks: List[str]) -> List[Dict[str, Any]]:
        """
        Nivel Arquitectura: Valida congruencia número vs letras DENTRO del mismo bloque (párrafo).
        Evita falsos positivos por proximidad lejana.
        """
        issues = []
        
        for i, block in enumerate(blocks):
            # 1. Extract numeric amounts in this block
            numeric_amounts = []
            matches = re.finditer(r'(S/|US\$|\$|USD|SOLES|DÓLARES)\s?(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)', block, re.IGNORECASE)
            for m in matches:
                val_str = m.group(2).replace(',', '')
                try:
                    val = float(val_str)
                    numeric_amounts.append({"val": val, "raw": m.group(0)})
                except:
                    continue
            
            # 2. Extract textual amounts in this block
            # Patrón robusto para "dieciséis con 71/100"
            textual_amounts = []
            text_matches = re.finditer(r'((?:[a-zñáéíóú]+\s+){1,15}(?:con\s+)?\d{2}/100)', block.lower())
            for m in text_matches:
                phrase = m.group(1)
                textual_amounts.append({"phrase": phrase, "raw": m.group(0)})
                
            # 3. Compare if we have pairs
            if numeric_amounts and textual_amounts:
                # Simple heuristic: If 1 numeric and 1 text, they MUST match.
                # If multiple, it's harder, but usually financial clauses have one main amount per paragraph.
                
                for num_obj in numeric_amounts:
                    # Check if this number is represented in ANY of the textual amounts
                    # We convert number to words and search in phrases
                    
                    int_part = int(num_obj["val"])
                    decimal_part = int(round((num_obj["val"] - int_part) * 100))
                    
                    # Convert int_part to keywords (e.g. 1500 -> mil, quinientos)
                    # This is a basic check.
                    
                    # Better: Check if decimal part matches
                    # If number is 16.89, text MUST have "89/100"
                    
                    decimal_str = f"{decimal_part:02d}/100"
                    
                    found_match = False
                    for text_obj in textual_amounts:
                        if decimal_str in text_obj["phrase"]:
                            found_match = True
                            # Could add integer check here
                            break
                    
                    if not found_match:
                        # High probability of mismatch
                        issues.append({
                            "rule_code": "OBS-FIN-01",
                            "severity": "CRITICAL",
                            "message": f"Incongruencia en bloque financiero: Monto numérico {num_obj['raw']} no coincide con descripción textual (posible error en decimales o monto).",
                            "score": 15.2, # CRITICAL(8) * 1.9
                            "context_block": block[:100] + "..."
                        })
                        
        return issues

    @staticmethod
    def classify_amounts(text: str) -> Dict[str, List[Dict[str, Any]]]:
        """
        Retorna un diccionario agrupado por tipo:
        {
            "price_total": [...],
            "monthly_payment": [...],
            ...
        }
        """
        results = {
            "price_total": [],
            "monthly_payment": [],
            "initial_payment": [],
            "interest": [],
            "penalty": [],
            "unknown": []
        }
        
        # 1. Encontrar montos numéricos (S/ 1,500.00 o $ 500)
        # Regex mejorada para capturar montos con comas y decimales
        numeric_matches = re.finditer(r'(S/|US\$|\$|USD|SOLES|DÓLARES)\s?(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)', text, re.IGNORECASE)
        
        for match in numeric_matches:
            full_str = match.group(0)
            currency = match.group(1)
            amount_str = match.group(2).replace(',', '')
            try:
                amount_val = float(amount_str)
            except:
                continue
                
            start, end = match.span()
            # Contexto: 100 caracteres antes y después
            context_start = max(0, start - 100)
            context_end = min(len(text), end + 100)
            context = text[context_start:context_end].lower()
            
            # Determinar tipo basado en keywords en el contexto
            detected_type = "unknown"
            
            # Prioridad: Si está cerca de "interés" es interés, etc.
            # Usamos un sistema de puntaje simple si hay conflicto, o el primero que encuentre
            for cat, patterns in AmountContextEngine.PATTERNS_CONTEXT.items():
                for pat in patterns:
                    if re.search(pat, context):
                        detected_type = cat
                        break
                if detected_type != "unknown":
                    break
            
            # Si sigue siendo unknown, ver si es el monto mayor del documento -> Probablemente Price Total
            # (Esto se puede refinar después)
            
            item = {
                "value": amount_val,
                "currency": currency,
                "text_match": full_str,
                "span": (start, end),
                "context": context,
                "type": detected_type
            }
            results[detected_type].append(item)
            
        return results

    @staticmethod
    def extract_textual_amounts(text: str) -> List[Dict[str, Any]]:
        """
        Intenta encontrar montos escritos en letras para compararlos.
        Ejemplo: "mil quinientos cincuenta y dos con 41/100 soles"
        """
        # Regex para capturar frases comunes de montos en letras
        # Esto es complejo, usaremos una aproximación para capturar la frase antes de "Soles" o "Dólares"
        
        # Patrón: (texto de números) (con XX/100) (moneda)
        # Ej: "dieciséis con 71/100 soles"
        # Ej: "un mil quinientos cincuenta y dos y 41/100 dólares americanos"
        
        pattern = r'((?:[a-zñáéíóú]+\s+){1,10}(?:con\s+)?\d{2}/100)\s+(soles|dólares|dolares|nuevos soles)'
        matches = re.finditer(pattern, text.lower())
        
        textual_amounts = []
        for match in matches:
            full_phrase = match.group(0)
            amount_phrase = match.group(1)
            currency = match.group(2)
            
            start, end = match.span()
            context_start = max(0, start - 100)
            context_end = min(len(text), end + 100)
            context = text[context_start:context_end]
            
            # Clasificar el tipo de este monto textual
            detected_type = "unknown"
            for cat, patterns in AmountContextEngine.PATTERNS_CONTEXT.items():
                for pat in patterns:
                    if re.search(pat, context):
                        detected_type = cat
                        break
                if detected_type != "unknown":
                    break
            
            textual_amounts.append({
                "phrase": full_phrase,
                "currency": currency,
                "type": detected_type,
                "span": (start, end),
                "context": context
            })
            
        return textual_amounts

    @staticmethod
    def _convert_number_to_words(number: int) -> List[str]:
        """
        Retorna una lista de palabras clave esperadas para un número entero.
        Soporte básico hasta millones.
        """
        if number == 0: return ["cero"]
        
        words = []
        
        # Millones
        if number >= 1000000:
            millions = number // 1000000
            number %= 1000000
            if millions == 1:
                words.append("millón") # Puede ser "un millón"
            else:
                words.extend(AmountContextEngine._convert_number_to_words(millions))
                words.append("millones")
                
        # Miles
        if number >= 1000:
            thousands = number // 1000
            number %= 1000
            if thousands == 1:
                words.append("mil") # Puede ser "un mil" o solo "mil"
            else:
                words.extend(AmountContextEngine._convert_number_to_words(thousands))
                words.append("mil")
                
        # Centenas
        if number >= 100:
            hundreds = number // 100
            if hundreds == 1:
                if number % 100 == 0: words.append("cien")
                else: words.append("ciento")
            elif hundreds == 5: words.append("quinientos")
            elif hundreds == 7: words.append("setecientos")
            elif hundreds == 9: words.append("novecientos")
            else:
                base_hundreds = {2: "doscientos", 3: "trescientos", 4: "cuatrocientos", 6: "seiscientos", 8: "ochocientos"}
                if hundreds in base_hundreds: words.append(base_hundreds[hundreds])
            number %= 100
            
        # Decenas y unidades
        if number > 0:
            if number < 30:
                specials = {
                    1: "uno", 2: "dos", 3: "tres", 4: "cuatro", 5: "cinco",
                    6: "seis", 7: "siete", 8: "ocho", 9: "nueve", 10: "diez",
                    11: "once", 12: "doce", 13: "trece", 14: "catorce", 15: "quince",
                    16: "dieciseis", 20: "veinte"
                }
                # Mapeo aproximado para busqueda
                if number in specials: words.append(specials[number])
                elif number < 20: words.append("dieci") 
                elif number > 20: words.append("veinti")
            else:
                tens = number // 10
                units = number % 10
                tens_map = {3: "treinta", 4: "cuarenta", 5: "cincuenta", 6: "sesenta", 7: "setenta", 8: "ochenta", 9: "noventa"}
                if tens in tens_map: words.append(tens_map[tens])
                if units > 0: 
                    words.append("y")
                    specials_units = {1: "uno", 2: "dos", 3: "tres", 4: "cuatro", 5: "cinco", 6: "seis", 7: "siete", 8: "ocho", 9: "nueve"}
                    if units in specials_units: words.append(specials_units[units])
                    
        return words

    @staticmethod
    def validate_congruence(text: str) -> List[Dict[str, Any]]:
        """
        Verifica congruencia cruzando Numericos vs Textuales.
        Mejora V2: Si el textual es 'unknown', asume que pertenece al numérico más cercano.
        """
        inconsistencies = []
        
        numeric_groups = AmountContextEngine.classify_amounts(text)
        textual_list = AmountContextEngine.extract_textual_amounts(text)
        
        # Aplanar lista numérica para procesar todos
        all_numerics = []
        for cat, items in numeric_groups.items():
            if cat != "unknown" and cat != "interest":
                all_numerics.extend(items)
                
        if not textual_list:
            return []
            
        for num_item in all_numerics:
            # Buscar el textual ABSOLUTAMENTE más cercano
            closest_textual = None
            min_dist = float('inf')
            
            for text_item in textual_list:
                # Distancia entre el fin de uno y el inicio del otro
                dist = min(
                    abs(num_item["span"][0] - text_item["span"][1]),
                    abs(num_item["span"][1] - text_item["span"][0])
                )
                if dist < min_dist:
                    min_dist = dist
                    closest_textual = text_item
            
            # Si está muy cerca (< 200 caracteres), validamos
            if closest_textual and min_dist < 200:
                
                # REGLA DE SEGURIDAD:
                # Solo validamos si los tipos coinciden O si el textual es 'unknown'
                # Si el numérico es 'price_total' y el textual es 'monthly_payment', NO validamos.
                if closest_textual["type"] != "unknown" and closest_textual["type"] != num_item["type"]:
                    continue

                val_float = num_item["value"]
                val_int = int(val_float)
                val_decimal = int(round((val_float - val_int) * 100))
                
                phrase = closest_textual["phrase"].lower()
                
                # 1. Validar decimales (Estricto)
                decimal_str_1 = f"{val_decimal:02d}/100"
                decimal_str_2 = f"{val_decimal}/100"
                
                # Caso especial: 00/100 a veces se escribe 0/100 o se omite "con 00/100"
                if val_decimal == 0:
                    if "00/100" in phrase or "0/100" in phrase:
                        pass # Explicit zero is ok
                    elif "/100" not in phrase:
                        pass # Implicit zero is ok
                    else:
                        pass 
                elif decimal_str_1 not in phrase and decimal_str_2 not in phrase:
                        inconsistencies.append({
                        "type": num_item["type"],
                        "numeric": num_item["text_match"],
                        "textual": closest_textual["phrase"],
                        "message": f"Incongruencia en decimales: {num_item['text_match']} indica {val_decimal} centimos pero el texto dice otra cosa.",
                        "severity": "HIGH"
                    })
                        continue

                # 2. Validar Enteros (Semántico)
                expected_words = AmountContextEngine._convert_number_to_words(val_int)
                keywords = [w for w in expected_words if len(w) > 2 and w not in ["con", "los", "las"]]
                
                missing_keywords = []
                for kw in keywords:
                    kw_simple = kw.replace("ó","o").replace("í","i").replace("á","a").replace("é","e").replace("ú","u")
                    phrase_simple = phrase.replace("ó","o").replace("í","i").replace("á","a").replace("é","e").replace("ú","u")
                    
                    if kw_simple not in phrase_simple:
                        if kw_simple == "un" and ("uno" in phrase_simple or "una" in phrase_simple): continue
                        if kw_simple == "uno" and ("un" in phrase_simple): continue
                        if kw_simple == "veinti" and ("veinte" in phrase_simple): continue
                        missing_keywords.append(kw)
                
                if len(missing_keywords) > 0:
                    if "mil" in missing_keywords and "mil" in phrase: continue 
                    
                    if len(keywords) > 3 and len(missing_keywords) == 1:
                        pass
                    else:
                        inconsistencies.append({
                            "type": num_item["type"],
                            "numeric": num_item["text_match"],
                            "textual": closest_textual["phrase"],
                            "message": f"Incongruencia en monto principal: {num_item['text_match']} no coincide semánticamente con '{closest_textual['phrase']}'. Faltan palabras: {', '.join(missing_keywords)}",
                            "severity": "CRITICAL"
                        })

        return inconsistencies
