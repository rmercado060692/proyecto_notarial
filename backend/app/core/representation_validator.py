
import re
from typing import Dict, Any, Tuple, Set, List
from .document_classifier import DocumentClassifier

class RepresentationValidator:
    """
    Validador de Coherencia de Representación (Nivel Arquitectura).
    Verifica que los representantes legales mencionados en la introducción (Comparecencia)
    sean consistentes con los firmantes de la minuta y clausulas.
    """
    
    @staticmethod
    def validate_consistency(raw_text: str) -> Tuple[bool, str]:
        """
        Check if representatives in Introduction match those in Minuta/Body.
        Returns (is_violation, evidence).
        """
        sections = DocumentClassifier.extract_sections(raw_text)
        intro = sections["introduction"]
        body = sections["body"]
        
        if not intro or not body:
            # Si no se detectan secciones claramente, no podemos validar coherencia interna
            return False, None 
            
        # Extract potential names (Capitalized words > 2 words length)
        # This is a heuristic. A real NER model would be better, but we stick to logic as requested.
        def extract_names(text_segment):
            # Regex for capitalized names (e.g. Juan Perez)
            # Exclude common stopwords or headers
            # Pattern: Capital letter followed by lowercase, space, Capital letter followed by lowercase
            # We look for at least 2 words.
            return set(re.findall(r'\b[A-Z][a-z]+(?:\s[A-Z][a-z]+)+\b', text_segment))

        intro_names = extract_names(intro)
        body_names = extract_names(body)
        
        # Filter out common false positives (names of Notaries, Cities, Concepts)
        ignored = {
            "Lima", "Cusco", "Notario", "Registro", "Sunarp", "Reniec", "Abogado", 
            "Oficio", "Distrito", "Provincia", "Departamento", "Peru", "Perú", 
            "Soles", "Dolares", "Dólares", "Partida", "Ficha", "Asiento", "Huella", 
            "Dactilar", "Firma", "Escritura", "Pública", "Publica", "Minuta",
            "Cláusula", "Clausula", "Primero", "Segundo", "Tercero", "Cuarto"
        }
        
        # Clean names
        intro_names = {n for n in intro_names if not any(ign.lower() in n.lower() for ign in ignored) and len(n.split()) >= 2}
        body_names = {n for n in body_names if not any(ign.lower() in n.lower() for ign in ignored) and len(n.split()) >= 2}

        if not intro_names or not body_names:
            return False, None

        # Check for intersection. If very low intersection, might be a mismatch.
        # Logic update: Check if ANY key representative from Intro is MISSING in Body signatures
        # or if there is a complete mismatch.
        
        # Identify "missing" people (present in Intro, absent in Body)
        missing_in_body = []
        for name in intro_names:
            # Fuzzy match? Or direct? Let's try direct first, then partial.
            found = False
            for body_name in body_names:
                if name in body_name or body_name in name:
                    found = True
                    break
            if not found:
                missing_in_body.append(name)
        
        # If we have missing people, it's a potential inconsistency
        if missing_in_body:
             # But wait, sometimes intro has "CONYUGE" and body has "CONYUGE" but names parsed differently?
             # Let's rely on intersection size for CRITICAL flagging.
             common = set()
             for n1 in intro_names:
                 for n2 in body_names:
                     if n1 in n2 or n2 in n1:
                         common.add(n1)
             
             # If NO common names found at all between Intro and Body -> Critical
             if len(common) == 0:
                 return True, f"Incongruencia CRÍTICA de representantes. Intro menciona a {list(intro_names)[:3]}, pero Minuta menciona a {list(body_names)[:3]}"
             
             # User specific case: "Intro: Judith, Minuta: Willy".
             # Check specifically for mismatched known entities if needed, or rely on the logic above.
             # If intro has X and body has Y, and X != Y -> Critical.
             
             # Heuristic: If > 50% of intro names are missing in body, flag it.
             if len(missing_in_body) > len(intro_names) * 0.5:
                 return True, f"Posible incongruencia de representantes. No se encuentran en el cuerpo: {', '.join(list(missing_in_body)[:3])}"
                 
        return False, None
