
from typing import List, Dict, Any, Tuple
from app import models

class ObservationClusterEngine:
    """
    Motor de Agrupación de Observaciones (Nivel Arquitectura).
    Detecta redundancias entre reglas sistémicas (Hardcoded) y reglas de BD.
    Evita la doble penalización por el mismo hallazgo.
    """
    
    # Definición de Clusters
    # Si aparecen múltiples reglas de este set, se agrupan.
    CLUSTERS = {
        "FINANCIAL_INCONGRUENCE": {
            "rules": ["OBS-FIN-01", "OBS-CV-03"], 
            "primary": "OBS-FIN-01", # La regla sistémica es más precisa (bloques)
            "penalty_reduction": 0.0 # La secundaria vale 0 si está la primaria
        },
        "REPRESENTATIVE_ISSUE": {
            "rules": ["OBS-STRUCT-02", "OBS-INT-01"],
            "primary": "OBS-STRUCT-02",
            "penalty_reduction": 0.5 # La secundaria vale 50%
        }
    }

    @staticmethod
    def cluster_results(validations: List[models.Validation], score_breakdown: List[Dict[str, Any]]) -> Tuple[List[models.Validation], List[Dict[str, Any]], float]:
        """
        Procesa los resultados brutos, agrupa duplicados y recalcula el score total.
        """
        
        # 1. Identificar qué reglas se activaron
        active_rule_codes = set(v.message.split(":")[0].replace("Regla Financiera ", "").replace("Regla Estructural ", "").replace("Regla ", "") for v in validations)
        # Nota: El parsing del rule_code del mensaje es frágil, mejor usar score_breakdown que tiene el código limpio.
        
        active_codes = {item["rule_code"] for item in score_breakdown}
        
        # 2. Detectar clusters activos
        clusters_found = {}
        for cluster_name, config in ObservationClusterEngine.CLUSTERS.items():
            intersection = active_codes.intersection(set(config["rules"]))
            if len(intersection) > 1:
                clusters_found[cluster_name] = intersection
                
        if not clusters_found:
            # Si no hay clusters, devolver tal cual
            total_score = sum(item["score"] for item in score_breakdown)
            return validations, score_breakdown, total_score
            
        # 3. Filtrar y ajustar scores
        new_breakdown = []
        final_score = 0.0
        processed_codes = set()
        
        for item in score_breakdown:
            code = item["rule_code"]
            
            # Verificar si pertenece a un cluster activo
            in_cluster = False
            for cluster_name, intersection in clusters_found.items():
                if code in intersection:
                    in_cluster = True
                    config = ObservationClusterEngine.CLUSTERS[cluster_name]
                    
                    if code == config["primary"]:
                        # Es la primaria, pasa con 100%
                        item["cluster"] = cluster_name
                        item["role"] = "PRIMARY"
                        new_breakdown.append(item)
                        final_score += item["score"]
                    else:
                        # Es secundaria, aplicar reducción
                        # A veces queremos ocultarla (0%) o solo bajarle puntaje
                        factor = config["penalty_reduction"]
                        if factor > 0:
                            item["score"] = round(item["score"] * factor, 1)
                            item["cluster"] = cluster_name
                            item["role"] = "SECONDARY"
                            item["description"] += f" (Reducido por coincidencia con {config['primary']})"
                            new_breakdown.append(item)
                            final_score += item["score"]
                        else:
                            # Factor 0: Se oculta del breakdown final o se marca como subsumida
                            # La agregamos pero con score 0 para historial
                            item["score"] = 0
                            item["cluster"] = cluster_name
                            item["role"] = "SUBSUMED"
                            item["description"] += f" (Subsumida en {config['primary']})"
                            new_breakdown.append(item)
                    break
            
            if not in_cluster:
                new_breakdown.append(item)
                final_score += item["score"]
                
        # 4. Actualizar lista de validaciones (opcional, para DB)
        # Por ahora no borramos de DB, solo ajustamos el reporte visual/score
        
        return validations, new_breakdown, round(final_score, 1)
