from typing import List, Dict, Any, Tuple
from app import models, schemas
from .external_services import ExternalServices
from .utils import extract_monetary_amounts, verify_amount_congruence
from .document_classifier import DocumentClassifier
from .amount_context_engine import AmountContextEngine
from .structure_validator import StructureValidator
from .observation_cluster_engine import ObservationClusterEngine
from .representation_validator import RepresentationValidator
import re

class RuleEngine:
    def __init__(self, db_session):
        self.db = db_session

    def evaluate_document(self, document: models.Document, rules: List[models.Rule]) -> Tuple[List[models.Validation], float, Dict[str, Any]]:
        validations = []
        total_score = 0
        has_critical_violation = False
        
        score_breakdown = []
        passed_rules = []
        
        # 1. Text extraction
        raw_text = document.normalized_text if document.normalized_text else ""
        text = raw_text.lower()
        
        # 2. Advanced Classification
        classification = DocumentClassifier.classify(raw_text)
        subtypes = classification["subtypes"] # e.g. ["bien_futuro", "con_hipoteca"]
        
        # Determine document zone (default ALL if not set)
        doc_zone = document.zone if document.zone else "ALL"
        
        # 3. Structure Validation (Nivel B)
        # Execute structure rules independent of DB rules for now, or integrated?
        # Ideally, we should have DB rules that TRIGGER this validator.
        # But for now, we will add "Implicit System Rules" results if they fail.
        
        # Get sections from metadata if available (DOM)
        sections = document.processing_metadata.get("sections", {}) if document.processing_metadata else {}
        
        struct_findings = StructureValidator.validate_structure(raw_text, classification["type"], sections)
        for finding in struct_findings:
             # Calculate dynamic score for structure findings
             # Formula: base_score * (1 + frequency/5) * confidence
             base_score = 5.0 if finding["severity"] == "HIGH" else 8.0 # Default base for structural
             frequency_factor = 1.0 # One occurrence
             confidence = 1.0 # Structural is usually deterministic
             
             effective_score = round(base_score * frequency_factor * confidence, 1)
             
             validation = models.Validation(
                document_id=document.id,
                rule_id=None, # System rule
                severity=finding["severity"],
                message=f"Regla Estructural {finding['rule_code']}: {finding['message']}",
                evidence=finding["message"]
            )
             validations.append(validation)
             score_breakdown.append({
                "rule_code": finding["rule_code"],
                "description": finding["message"],
                "score": effective_score,
                "score_components": {
                    "base": base_score,
                    "frequency": frequency_factor,
                    "confidence": confidence
                },
                "severity": finding["severity"],
                "recommendation": self._get_recommendation(finding["rule_code"], finding["severity"]),
                "impact": self._get_impact(finding["severity"]),
                "procedural_impact": self._get_procedural_impact(finding["severity"], finding["rule_code"])
            })
             if finding["severity"] == "CRITICAL":
                 has_critical_violation = True

        # 4. Financial Validation (Nivel A - Contextual Blocks & Clauses)
        clauses = document.processing_metadata.get("clauses", []) if document.processing_metadata else []
        fin_findings = []
        
        if clauses:
            # Opción A: Validación Segmentada por Cláusulas (Recomendado por Arquitectura)
            fin_findings = AmountContextEngine.validate_financial_clauses(clauses)
        else:
            # Fallback: Validación por Bloques Heurísticos
            financial_blocks = document.processing_metadata.get("financial_blocks", []) if document.processing_metadata else []
            # If no blocks found (e.g. text file), try to split by paragraphs
            if not financial_blocks and raw_text:
                financial_blocks = [p for p in raw_text.split("\n") if len(p) > 20]
                
            if financial_blocks:
                fin_findings = AmountContextEngine.validate_financial_blocks(financial_blocks)
            
        for finding in fin_findings:
             # Formula: base_score * (1 + frequency/5) * confidence
                 base_score = 5.0 if finding["severity"] == "HIGH" else 8.0
                 frequency_factor = 1.0
                 confidence = 0.95 # High confidence for regex match
                 
                 effective_score = round(base_score * frequency_factor * confidence, 1)
                 
                 validation = models.Validation(
                    document_id=document.id,
                    rule_id=None,
                    severity=finding["severity"],
                    message=f"Regla Financiera {finding['rule_code']}: {finding['message']}",
                    evidence=finding.get("context", "")
                )
                 validations.append(validation)
                 score_breakdown.append({
                    "rule_code": finding["rule_code"],
                    "description": finding["message"],
                    "score": effective_score,
                    "score_components": {
                        "base": base_score,
                        "frequency": frequency_factor,
                        "confidence": confidence
                    },
                    "severity": finding["severity"],
                    "recommendation": self._get_recommendation(finding["rule_code"], finding["severity"]),
                    "impact": self._get_impact(finding["severity"]),
                    "procedural_impact": self._get_procedural_impact(finding["severity"], finding["rule_code"])
                })
                 if finding["severity"] == "CRITICAL":
                     has_critical_violation = True
        
        for rule in rules:
            if not rule.active:
                continue
                
            # Check if rule applies to document type
            if rule.document_type != "ALL" and rule.document_type.lower() != document.type.lower():
                continue
            
            # Check if rule applies to Zone
            if rule.zone != "ALL" and rule.zone.upper() != doc_zone.upper():
                continue
            
            # Check for exclusions based on subtype (NEW)
            if rule.excluded_subtypes:
                # If rule.excluded_subtypes is ["bien_futuro"] and document has "bien_futuro" -> Skip
                should_skip = False
                for excluded in rule.excluded_subtypes:
                    if excluded in subtypes:
                        should_skip = True
                        break
                if should_skip:
                    continue
                
            is_violation, evidence = self._evaluate_condition(rule.conditions_json, text, raw_text)
            
            if is_violation:
                # Calculate Intelligent Score (Nivel C - Formal Model)
                # Formula: rule_score = base_score * (1 + (frequency / 5)) * confidence_factor * subtype_modifier
                
                # 1. Base Severity Weight
                severity_map = {"LOW": 1, "MEDIUM": 3, "HIGH": 5, "CRITICAL": 8}
                base_score = severity_map.get(rule.severity, 1)
                
                # 2. Frequency Factor
                # Map frequency_score (1-5) to multiplier
                freq_score = rule.frequency_score if rule.frequency_score else 1
                frequency_factor = 1 + (freq_score / 5.0) # e.g. 1 -> 1.2, 5 -> 2.0
                
                # 3. Confidence Factor
                # Default 1.0 for regex, unless specific heuristic
                confidence_factor = 1.0 
                # Could adjust if evidence is fuzzy
                
                # 4. Contextual Modifier (Subtype)
                subtype_modifier = 1.0
                if "bien_futuro" in subtypes and "linderos" in (rule.legal_reference or "").lower():
                    subtype_modifier = 0.5
                
                # Calculate
                calculated_score = base_score * frequency_factor * confidence_factor * subtype_modifier
                
                # Round to 1 decimal place
                effective_score = round(calculated_score, 1)
                
                # Probability display (Confidence Score)
                probability_percent = int(confidence_factor * 100)

                # Create validation record
                validation = models.Validation(
                    document_id=document.id,
                    rule_id=rule.id,
                    severity=rule.severity,
                    message=f"Regla {rule.rule_code}: {rule.legal_reference or ''} [Confianza: {probability_percent}%]",
                    evidence=evidence
                )
                validations.append(validation)
                
                # Add to breakdown
                score_breakdown.append({
                    "rule_code": rule.rule_code,
                    "description": rule.legal_reference,
                    "score": effective_score,
                    "severity": rule.severity,
                    "recommendation": self._get_recommendation(rule.rule_code, rule.severity),
                    "impact": self._get_impact(rule.severity)
                })
                
                # Critical flag check
                if rule.severity == "CRITICAL":
                    has_critical_violation = True
            else:
                passed_rules.append(rule.rule_code)

        # 5. Apply Observation Clustering (Nivel Arquitectura)
        # Avoid double penalization for same root cause
        validations, score_breakdown, total_score = ObservationClusterEngine.cluster_results(validations, score_breakdown)

        # 6. Apply Rule Dependencies (Nivel Arquitectura 2.0)
        # Filter out findings if their "parent blocker" failed.
        # Example: If OBS-STRUCT-01 (No Minuta) failed, ignore OBS-MINUTA-* findings.
        
        final_validations = []
        final_score_breakdown = []
        
        failed_rule_codes = {v.rule.rule_code for v in validations if v.rule}
        # Add system findings codes manually if needed
        for item in score_breakdown:
            if item['severity'] == "CRITICAL":
                failed_rule_codes.add(item['rule_code'])
        
        # Define Dependency Graph (Hardcoded for safety/MVP, could be in DB)
        # Key: Child Rule (skipped if parent fails), Value: Parent Rule
        dependency_map = {
            "OBS-CV-01": "OBS-STRUCT-01", # Precio vs Letras depends on Document Structure
            "OBS-CV-02": "OBS-STRUCT-01",
            "OBS-FIN-01": "OBS-STRUCT-01",
            "OBS-INT-01": "OBS-STRUCT-01"
        }
        
        for val in validations:
            rule_code = val.rule.rule_code if val.rule else None
            if not rule_code: # System validation
                final_validations.append(val)
                continue
                
            parent = dependency_map.get(rule_code)
            if parent and parent in failed_rule_codes:
                # Skip this validation because parent failed
                continue
            final_validations.append(val)
            
        # Rebuild breakdown based on filtered validations
        valid_codes = {v.rule.rule_code for v in final_validations if v.rule}
        for item in score_breakdown:
            code = item['rule_code']
            # Keep if it's a system rule (no rule object) or if it's in valid_codes
            # System rules usually don't have a rule object in DB yet, so we assume they persist unless explicitly filtered
            is_system = not any(r.rule_code == code for r in rules) 
            
            parent = dependency_map.get(code)
            if parent and parent in failed_rule_codes:
                continue
                
            final_score_breakdown.append(item)
            
        validations = final_validations
        score_breakdown = final_score_breakdown

        # 7. Determine Risk Level (Updated Logic)
        risk_level = "BAJO RIESGO"
        if has_critical_violation:
            risk_level = "RIESGO CRÍTICO" # Force critical if any critical violation exists
        elif total_score >= 30:
            risk_level = "RIESGO CRÍTICO"
        elif total_score >= 20:
            risk_level = "ALTO RIESGO"
        elif total_score >= 10:
            risk_level = "RIESGO MEDIO"

        # Calculate Global Confidence Index
        # Heuristic: Start at 98%. Deduct 2% per High/Critical finding. Deduct 5% if document type is unknown.
        global_confidence = 98.0
        if classification["type"] == "unknown":
            global_confidence -= 5.0
        
        high_severity_count = sum(1 for v in validations if v.severity in ["HIGH", "CRITICAL"])
        global_confidence -= (high_severity_count * 2.0)
        
        if global_confidence < 70: global_confidence = 70.0 # Floor
        
        metadata = {
            "score_breakdown": score_breakdown,
            "passed_rules_count": len(passed_rules),
            "detected_subtypes": subtypes,
            "document_type_detected": classification["type"],
            "risk_level": risk_level,
            "global_confidence_index": round(global_confidence, 1)
        }

        return validations, total_score, metadata

    def _get_recommendation(self, rule_code: str, severity: str) -> str:
        if "CV" in rule_code: return "Alinear montos numéricos y textuales en toda la minuta."
        if "FIN" in rule_code: return "Verificar consistencia de montos en cláusulas financieras."
        if "STRUCT" in rule_code: return "Incluir la sección faltante obligatoria según normativa notarial."
        if severity == "CRITICAL": return "Subsanación inmediata requerida. Documento no inscribible."
        return "Revisión manual sugerida por el notario."

    def _get_impact(self, severity: str) -> str:
        if severity == "CRITICAL": return "NULIDAD INSALVABLE"
        if severity == "HIGH": return "OBSERVABLE EN REGISTROS"
        if severity == "MEDIUM": return "REQUERIMIENTO DE ACLARACIÓN"
        return "ADVERTENCIA FORMAL"
        
    def _get_procedural_impact(self, severity: str, rule_code: str) -> str:
        """
        Retorna una estimación del impacto procedimental (tiempo/complejidad).
        """
        if severity == "CRITICAL":
            return "BLOQUEANTE: Requiere nueva Minuta (Demora: 3-5 días)"
        if severity == "HIGH":
            if "FIN" in rule_code or "CV" in rule_code:
                return "ALTO: Requiere Escritura Aclaratoria (Demora: 2-3 días)"
            return "ALTO: Requiere Fe de Erratas o Adenda (Demora: 1-2 días)"
        if severity == "MEDIUM":
            return "MEDIO: Subsanable en el mismo acto (Demora: 30 min)"
        return "BAJO: Revisión de forma (Demora: Inmediata)"

    def _evaluate_condition(self, condition: Dict[str, Any], text: str, raw_text: str = "") -> Tuple[bool, str]:
        """
        Returns (True, evidence_string) if the rule is VIOLATED.
        """
        operator = condition.get("operator", "").upper()
        
        if operator == "AND":
            sub_conditions = condition.get("rules", []) or condition.get("conditions", [])
            collected_evidence = []
            for sub in sub_conditions:
                is_violation, evidence = self._evaluate_single_condition(sub, text, raw_text)
                if not is_violation:
                    return False, None
                if evidence:
                    collected_evidence.append(evidence)
            return True, "; ".join(collected_evidence)
            
        elif operator == "OR":
            sub_conditions = condition.get("rules", []) or condition.get("conditions", [])
            collected_evidence = []
            for sub in sub_conditions:
                is_violation, evidence = self._evaluate_single_condition(sub, text, raw_text)
                if is_violation:
                    return True, evidence
            return False, None
            
        elif operator == "COMPARE_AMOUNT":
            return self._evaluate_compare_amount(condition, raw_text)
            
        elif operator == "EXTERNAL_RUC_STATUS":
            return self._evaluate_external_ruc(condition, text)

        elif operator == "EXTERNAL_DNI_CHECK":
            return self._evaluate_external_dni(condition, text)

        elif operator == "EXTERNAL_UBIGEO_CHECK":
             return self._evaluate_ubigeo_consistency(condition, text)
             
        elif operator == "INTERNAL_REPRESENTATIVE_CHECK":
             return self._evaluate_representative_consistency(condition, raw_text)
            
        else:
            return self._evaluate_single_condition(condition, text, raw_text)

    def _evaluate_single_condition(self, condition: Dict[str, Any], text: str, raw_text: str = "") -> Tuple[bool, str]:
        field = condition.get("field", "text")
        
        if field == "text":
            if "contains" in condition:
                target = condition["contains"].lower()
                if target in text:
                    start_idx = text.find(target)
                    snippet = raw_text[max(0, start_idx-20):min(len(raw_text), start_idx+len(target)+20)]
                    return True, f"Se encontró texto prohibido: '...{snippet}...' "
                return False, None
            if "not_contains" in condition:
                target = condition["not_contains"].lower()
                if target not in text:
                    return True, f"No se encontró el texto requerido: '{condition['not_contains']}'"
                return False, None
                
        return False, None

    def _evaluate_compare_amount(self, condition: Dict[str, Any], raw_text: str) -> Tuple[bool, str]:
        # Use new AmountContextEngine (Nivel A)
        inconsistencies = AmountContextEngine.validate_congruence(raw_text)
        
        if not inconsistencies:
            return False, None
            
        # If inconsistencies found, construct evidence
        # Return the first one found for now, or join them
        evidence_list = []
        for inc in inconsistencies:
            evidence_list.append(f"{inc['type'].upper()}: {inc['message']}")
            
        return True, "; ".join(evidence_list)

    def _evaluate_external_ruc(self, condition: Dict[str, Any], text: str) -> Tuple[bool, str]:
        expected_status = condition.get("expected_status", "ACTIVO")
        expected_condition = condition.get("expected_condition", "HABIDO")
        
        rucs = re.findall(r'\b(10\d{9}|20\d{9})\b', text)
        
        if not rucs:
            return False, None
            
        for ruc in rucs:
            data = ExternalServices.get_ruc_data(ruc)
            if not data:
                return True, f"RUC {ruc} no encontrado en SUNAT."
                
            status = data.get("estado", "")
            cond = data.get("condicion", "")
            
            if status != expected_status:
                return True, f"RUC {ruc}: Estado es '{status}' (Se esperaba '{expected_status}')"
            
            if expected_condition and cond != expected_condition:
                return True, f"RUC {ruc}: Condición es '{cond}' (Se esperaba '{expected_condition}')"
                
        return False, None

    def _evaluate_external_dni(self, condition: Dict[str, Any], text: str) -> Tuple[bool, str]:
        # Regex improved to capture context before the number (up to 50 chars)
        matches = re.finditer(r'(.{0,50})\b(\d{8})\b', text)
        
        for match in matches:
            prefix = match.group(1).lower()
            dni = match.group(2)
            
            # Semantic filtering: Ignore if preceded by "partida", "ficha", "asiento", etc.
            # Added "directiva", "expediente", "resolución" to handle cases like "DIRECTIVA N° 001-006-00000012"
            # Added "serie", "foja", "fojas" for notary paper serial numbers (e.g. "SERIE C NÚMERO 16260421")
            ignored_keywords = ["partida", "ficha", "asiento", "registro", "título", "titulo", "directiva", "expediente", "resolución", "decreto", "ley", "norma", "serie", "foja", "fojas"]
            if any(kw in prefix for kw in ignored_keywords):
                continue
            
            # Ignore if immediately preceded by a hyphen (part of a larger code like 001-006-12345678)
            if prefix.strip().endswith("-") or prefix.strip().endswith("/"):
                continue

            data = ExternalServices.get_dni_data(dni)
            if not data:
                return True, f"DNI {dni} no existe en RENIEC."
            
        return False, None

    def _evaluate_ubigeo_consistency(self, condition: Dict[str, Any], text: str) -> Tuple[bool, str]:
        rucs = re.findall(r'\b(10\d{9}|20\d{9})\b', text)
        if not rucs:
            return False, None
            
        for ruc in rucs:
            data = ExternalServices.get_ruc_data(ruc)
            if not data:
                continue
                
            distrito = data.get("distrito", "").lower()
            provincia = data.get("provincia", "").lower()
            departamento = data.get("departamento", "").lower()
            
            found_match = False
            if distrito and distrito in text:
                found_match = True
            elif provincia and provincia in text:
                found_match = True
            elif departamento and departamento in text:
                found_match = True
                
            if not found_match:
                loc = f"{distrito}, {provincia}, {departamento}"
                return True, f"El documento no menciona la ubicación fiscal del RUC {ruc} ({loc})."
                
        return False, None

    def _evaluate_representative_consistency(self, condition: Dict[str, Any], raw_text: str) -> Tuple[bool, str]:
        """
        Check if representatives in Introduction match those in Minuta.
        Delegates to RepresentationValidator.
        """
        return RepresentationValidator.validate_consistency(raw_text)

