import re
from typing import List, Dict, Any

class AmountClassifier:
    """
    Clasificador semántico de montos financieros en documentos legales.
    Distingue entre Precio Total, Cuotas, Intereses, etc.
    """
    
    PATTERNS = {
        "price_total": [
            r"precio de venta", r"precio pactado", r"valor de venta", 
            r"suma de", r"ascendente a la suma de", r"precio total"
        ],
        "monthly_payment": [
            r"cuota mensual", r"pago mensual", r"mensualidades", 
            r"armadas mensuales", r"vencimiento mensual"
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

    @staticmethod
    def classify_amounts(text: str) -> List[Dict[str, Any]]:
        """
        Extrae y clasifica montos del texto.
        Retorna lista de diccionarios con:
        {
            "amount": float,
            "currency": str,
            "type": str (price_total, monthly_payment, etc.),
            "context": str
        }
        """
        results = []
        
        # Regex para montos: S/ 10,000.00, US$ 500, etc.
        # Captura: (Moneda) (Monto)
        pattern = r'(S/|US\$|\$|USD|SOLES|DÓLARES)\s?(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)'
        
        for match in re.finditer(pattern, text, re.IGNORECASE):
            currency_symbol = match.group(1).upper()
            amount_str = match.group(2).replace(',', '')
            
            try:
                amount_val = float(amount_str)
            except ValueError:
                continue
                
            start = match.start()
            end = match.end()
            
            # Extraer contexto (100 caracteres antes y 50 después)
            context_start = max(0, start - 100)
            context_end = min(len(text), end + 100)
            context_snippet = text[context_start:context_end].lower()
            
            # Clasificar basado en el contexto ANTERIOR (principalmente)
            # Buscamos las keywords en los 100 chars previos
            pre_context = text[max(0, start - 100):start].lower()
            
            amount_type = "unknown"
            
            # Prioridad de clasificación
            for type_key, keywords in AmountClassifier.PATTERNS.items():
                if any(kw in context_snippet for kw in keywords):
                    amount_type = type_key
                    break
            
            # Refinamiento: Si no se encontró tipo, y es un monto grande, asumir precio si está cerca de "venta"
            if amount_type == "unknown" and amount_val > 10000:
                if "venta" in context_snippet or "transferencia" in context_snippet:
                    amount_type = "price_total"

            results.append({
                "amount": amount_val,
                "currency": currency_symbol,
                "type": amount_type,
                "context": context_snippet,
                "original_match": match.group(0)
            })
            
        return results
