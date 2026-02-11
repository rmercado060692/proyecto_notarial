from typing import List, Dict

class DocumentClassifier:
    """
    Clasificador semántico para detectar el subtipo de acto notarial y características especiales.
    """
    
    @staticmethod
    def classify(text: str) -> Dict[str, any]:
        text_lower = text.lower()
        subtypes = []
        features = {}
        
        # 1. Detección de Bien Futuro
        keywords_bien_futuro = [
            "bien futuro", 
            "compraventa de bien futuro", 
            "en proyecto", 
            "en planos", 
            "pre-venta",
            "preventa",
            "unidad inmobiliaria en proyecto"
        ]
        if any(kw in text_lower for kw in keywords_bien_futuro):
            subtypes.append("bien_futuro")
            features["is_future_good"] = True
            
        # 2. Detección de Hipoteca / Financiamiento
        keywords_hipoteca = [
            "con garantía hipotecaria",
            "crédito hipotecario",
            "mutuo con garantía",
            "constitución de hipoteca",
            "banco",
            "financiamiento"
        ]
        if any(kw in text_lower for kw in keywords_hipoteca):
            subtypes.append("con_hipoteca")
            features["has_mortgage"] = True

        # 3. Detección de Independización (Unidad Inmobiliaria)
        keywords_independizacion = [
            "independización",
            "reglamento interno",
            "junta de propietarios",
            "partida matriz"
        ]
        if any(kw in text_lower for kw in keywords_independizacion):
            subtypes.append("propiedad_horizontal")
            
        return {
            "type": "compraventa", # Default detected type, could be refined
            "subtypes": subtypes,
            "features": features
        }

    @staticmethod
    def extract_sections(text: str) -> Dict[str, str]:
        """
        Intenta separar la Introducción (Comparecencia) del Cuerpo (Minuta/Cláusulas).
        """
        text_lower = text.lower()
        
        # Marcadores comunes de inicio de minuta
        minuta_markers = [
            "señor notario",
            "sr. notario",
            "sírvase extender",
            "sirvase extender",
            "minuta",
            "clausula primera",
            "cláusula primera"
        ]
        
        split_idx = -1
        for marker in minuta_markers:
            idx = text_lower.find(marker)
            if idx != -1:
                # Preferimos el marcador que aparezca primero pero no al inicio absoluto (evitar falsos positivos)
                if split_idx == -1 or idx < split_idx:
                    split_idx = idx
        
        if split_idx != -1:
            return {
                "introduction": text[:split_idx],
                "body": text[split_idx:]
            }
            
        # Fallback: Si no encuentra marcador claro, retorna todo como body
        return {
            "introduction": "",
            "body": text
        }
