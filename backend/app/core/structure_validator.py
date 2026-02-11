import re
from typing import Dict, Any, List

class StructureValidator:
    """
    Motor de Incongruencias Estructurales (Nivel B).
    Valida consistencia de personas, roles y documentos de identidad a lo largo del contrato.
    """
    
    @staticmethod
    def validate_structure(text: str, document_type: str, sections: Dict[str, str] = None) -> List[Dict[str, Any]]:
        findings = []
        sections = sections or {}
        
        # 1. Validar DNI (8 dígitos)
        # Usamos texto completo para DNI check general, o podríamos enfocarlo
        findings.extend(StructureValidator._check_dni_consistency(text))
        
        # 2. Validar Representación (Intro vs Conclusión)
        if document_type.lower() == "compraventa":
            # Si tenemos DOM, validamos intro vs firmas
            if sections.get("introduction") and sections.get("conclusion"):
                findings.extend(StructureValidator._check_representatives_consistency(sections))
            else:
                # Fallback al método antiguo de texto plano
                findings.extend(StructureValidator._check_representatives_legacy(text))
            
        return findings
    
    @staticmethod
    def _check_dni_consistency(text: str) -> List[Dict[str, Any]]:
        issues = []
        # Capturar patrones "DNI N° XXXXXXXX"
        matches = re.finditer(r'DNI\s*(?:N°|Nro\.?|número)?\s*(\d{8})', text, re.IGNORECASE)
        
        seen_dnis = {}
        
        # Palabras a ignorar/filtrar en la extracción de nombres (Heurística mejorada)
        IGNORE_LABELS = [
            "FIRMADO", "VENDEDOR", "COMPRADOR", "ANTE MI", "KARDEX", "NOTARIO", "INTERVIENE", "PARTE",
            "IDENTIFICADO", "CON", "DNI", "N°", "NRO", "NUMERO", 
            "PERUANO", "PERUANA", "SOLTERO", "SOLTERA", "CASADO", "CASADA", "VIUDO", "VIUDA", "DIVORCIADO", "DIVORCIADA",
            "OCUPACION", "EMPLEADO", "DOMICILIADO", "DOMICILIADA", "EN", 
            "CALLE", "AVENIDA", "JIRON", "PASAJE", "DISTRITO", "PROVINCIA", "DEPARTAMENTO",
            "LIMA", "SOLES", "REPRESENTACION", "PODER", "INSCRITO", "PARTIDA", "ELECTRONICA", "REGISTRO"
        ]
        
        for match in matches:
            dni = match.group(1)
            # Extraer contexto (nombre probable antes del DNI)
            start = match.start()
            # Aumentamos el rango de búsqueda hacia atrás para saltar estado civil/nacionalidad
            context_before = text[max(0, start-120):start]
            
            # Buscar secuencias de mayúsculas (nombres)
            name_candidates = re.findall(r'([A-ZÁÉÍÓÚÑ\s]{4,})', context_before)
            
            possible_name = "Desconocido"
            if name_candidates:
                valid_candidates = []
                for cand in name_candidates:
                    cand_clean = cand.strip().replace(":","").replace(",","").replace(".","")
                    
                    # Dividir en palabras para analizar contenido
                    words = cand_clean.split()
                    
                    # Filtrar palabras ignoradas
                    clean_words = [w for w in words if w not in IGNORE_LABELS and len(w) > 1]
                    
                    # Si no quedan palabras válidas, es puro ruido (ej: "IDENTIFICADO CON")
                    if not clean_words:
                        continue
                        
                    # Reconstruir string limpio
                    cleaned_candidate = " ".join(clean_words)
                    
                    # Validar longitud mínima razonable para un nombre (ej: "ANA PAZ" = 7 chars)
                    if len(cleaned_candidate) >= 5:
                        valid_candidates.append(cleaned_candidate)
                
                if valid_candidates:
                    possible_name = valid_candidates[-1] # El más cercano al DNI que sea válido
            
            if dni in seen_dnis:
                # Si el mismo DNI aparece con un nombre muy diferente, es alerta
                prev_name = seen_dnis[dni]["name"]
                if possible_name != "Desconocido" and prev_name != "Desconocido":
                    # Comparación difusa simple (si son muy distintos)
                    if not StructureValidator._names_are_similar(prev_name, possible_name):
                        issues.append({
                            "rule_code": "OBS-STRUCT-01",
                            "severity": "CRITICAL",
                            "message": f"DNI {dni} asignado a personas diferentes: '{prev_name}' vs '{possible_name}'",
                            "score": 15.2 # CRITICAL(8) * 1.9 (Confidence)
                        })
            else:
                seen_dnis[dni] = {"name": possible_name}
                
        return issues

    @staticmethod
    def _check_representatives_consistency(sections: Dict[str, str]) -> List[Dict[str, Any]]:
        issues = []
        intro = sections["introduction"].upper()
        conclusion = sections["conclusion"].upper()
        
        # Buscar representantes en intro
        # Patrón: "REPRESENTADO POR [NOMBRE]" o "GERENTE GENERAL [NOMBRE]"
        # Esto es complejo, por ahora buscaremos nombres explícitos cercanos a palabras clave
        
        # Simplemente verificamos si se menciona representación en intro y no vigencia
        if "REPRESENTACIÓN" in intro or "REPRESENTACION" in intro:
            if "VIGENCIA" not in intro and "PARTIDA" not in intro and "PODER" not in intro:
                 issues.append({
                    "rule_code": "OBS-STRUCT-02",
                    "severity": "HIGH",
                    "message": "Se menciona representación en la introducción pero no se cita 'vigencia de poder' o 'partida registral'.",
                    "score": 9.5 # HIGH(5) * 1.9
                })
        
        return issues

    @staticmethod
    def _check_representatives_legacy(text: str) -> List[Dict[str, Any]]:
        issues = []
        # Buscar "interviene en representación de"
        if "representación" in text.lower() and "vigencia de poder" not in text.lower():
             issues.append({
                "rule_code": "OBS-STRUCT-02",
                "severity": "HIGH",
                "message": "Se menciona representación pero no se cita 'vigencia de poder' o 'partida registral' del poder.",
                "score": 9.5 
            })
        return issues

    @staticmethod
    def _names_are_similar(name1: str, name2: str) -> bool:
        # Simplificación: si comparten al menos 2 palabras (Nombre + Apellido)
        set1 = set(name1.split())
        set2 = set(name2.split())
        intersection = set1.intersection(set2)
        return len(intersection) >= 2
