
import re
import docx
import io
from typing import Dict, Any, List

class DocumentParser:
    """
    Motor de Parsing Estructural (Nivel Arquitectura Nacional).
    Convierte documentos planos en Document Object Model (DOM) interno.
    """
    
    @staticmethod
    def parse(file_content: bytes, filename: str) -> Dict[str, Any]:
        """
        Main entry point. Returns a structured DOM.
        """
        text = ""
        try:
            if filename.endswith(".docx"):
                doc = docx.Document(io.BytesIO(file_content))
                text = "\n".join([para.text for para in doc.paragraphs])
            else:
                text = file_content.decode("utf-8", errors="ignore")
        except Exception as e:
            # Fallback for plain text or errors
            text = str(file_content)

        # Normalize basic text
        normalized_text = text.replace("\r", "")
        
        # Build DOM
        dom = {
            "full_text": normalized_text,
            "sections": DocumentParser._split_sections(normalized_text),
            "financial_blocks": DocumentParser._extract_financial_blocks(normalized_text),
            "clauses": DocumentParser._parse_clauses(normalized_text)
        }
        
        return dom

    @staticmethod
    def _parse_clauses(text: str) -> List[Dict[str, str]]:
        """
        Nivel Arquitectura: Segmentación avanzada por cláusulas.
        Detecta estructuras como:
        - CLÁUSULA PRIMERA: ...
        - PRIMERO.- ...
        - 1. OBJETO.- ...
        """
        clauses = []
        lines = text.split('\n')
        current_clause = {"header": "INTRO", "content": ""}
        
        # Regex para detectar inicios de cláusula
        # 1. "CLÁUSULA PRIMERA", "CLAUSULA 1", "PRIMERA CLÁUSULA"
        # 2. "PRIMERO.-", "PRIMERO:", "1.-", "1."
        header_pattern = re.compile(
            r'^\s*(?:CL[ÁA]USULA\s+[A-Z]+|PRIMERO|SEGUNDO|TERCERO|CUARTO|QUINTO|SEXTO|S[ÉE]PTIMO|OCTAVO|NOVENO|D[ÉE]CIMO|[1-9]+\d*\.?\s*[-–])', 
            re.IGNORECASE
        )
        
        buffer = []
        
        for line in lines:
            clean_line = line.strip()
            if not clean_line:
                continue
                
            # Check if this line is a header
            match = header_pattern.match(clean_line)
            # Heurística adicional: Títulos suelen ser cortos (< 100 chars) y mayúsculas
            is_likely_header = match and len(clean_line) < 100
            
            if is_likely_header:
                # Save previous clause
                current_clause["content"] = "\n".join(buffer)
                clauses.append(current_clause)
                
                # Start new clause
                current_clause = {
                    "header": clean_line, 
                    "content": "" # Will fill later
                }
                buffer = [] # Reset buffer, but don't add header to content yet? 
                # Usually header is part of the content for searching, but separate for structure.
                # Let's keep header separate but include it in content if needed?
                # Better: Content should be the body.
                # But sometimes "PRIMERO.- EL VENDEDOR..." -> content starts on same line.
                
                # Split header from rest of line if possible
                if ".-" in clean_line:
                    parts = clean_line.split(".-", 1)
                    current_clause["header"] = parts[0] + ".-"
                    if len(parts) > 1 and parts[1].strip():
                        buffer.append(parts[1].strip())
                elif ":" in clean_line:
                    parts = clean_line.split(":", 1)
                    current_clause["header"] = parts[0] + ":"
                    if len(parts) > 1 and parts[1].strip():
                        buffer.append(parts[1].strip())
                else:
                    # Just the header line
                    pass
            else:
                buffer.append(clean_line)
                
        # Append last clause
        current_clause["content"] = "\n".join(buffer)
        clauses.append(current_clause)
        
        # Filter empty intros
        return [c for c in clauses if c["content"].strip() or c["header"] != "INTRO"]

    @staticmethod
    def _split_sections(text: str) -> Dict[str, str]:
        """
        Heuristic splitting into Intro, Body, Conclusion.
        """
        sections = {
            "introduction": "",
            "body": "",
            "conclusion": ""
        }
        
        # Markers
        body_start_markers = [
            r"\bPRIMERO\b", r"\bPRIMERA\b", r"\bANTECEDENTES\b", 
            r"\bCLÁUSULA PRIMERA\b", r"\bCLAUSULA PRIMERA\b"
        ]
        
        conclusion_markers = [
            r"\bCONCLUSIONES\b", r"\bCONCLUSIÓN\b", r"\bINSERTOS\b", 
            r"\bFIRMADO\b", r"\bFIRMADO\b"
        ]
        
        # Find start of body
        body_start_idx = len(text)
        for marker in body_start_markers:
            match = re.search(marker, text, re.IGNORECASE)
            if match and match.start() < body_start_idx:
                body_start_idx = match.start()
                
        # Find start of conclusion
        conclusion_start_idx = len(text)
        # Search for conclusion markers only AFTER body start
        search_text = text[body_start_idx:] if body_start_idx < len(text) else text
        
        for marker in conclusion_markers:
            match = re.search(marker, search_text, re.IGNORECASE)
            if match:
                # Adjust index relative to full text
                real_idx = body_start_idx + match.start() if body_start_idx < len(text) else match.start()
                if real_idx < conclusion_start_idx:
                    conclusion_start_idx = real_idx
        
        # Slicing
        if body_start_idx < len(text):
            sections["introduction"] = text[:body_start_idx]
            if conclusion_start_idx < len(text):
                sections["body"] = text[body_start_idx:conclusion_start_idx]
                sections["conclusion"] = text[conclusion_start_idx:]
            else:
                sections["body"] = text[body_start_idx:]
        else:
            # Everything in intro if no markers found (fallback)
            sections["introduction"] = text
            
        return sections

    @staticmethod
    def _extract_financial_blocks(text: str) -> List[str]:
        """
        Extracts paragraphs that likely contain financial info.
        Mejorado: Detecta bloques por keywords de negocio y requiere contenido numérico.
        """
        # Palabras clave de alta prioridad (definen bloques financieros)
        financial_keywords = [
            "precio", "monto", "dinero", "soles", "dólares", "dolares", "pagar", "cancelado",
            "cheque", "gerencia", "bancario", "cuota", "inicial", "armada",
            "financiamiento", "saldo", "interés", "interes", "penalidad", "amortización"
        ]
        
        paragraphs = text.split("\n")
        blocks = []
        
        for para in paragraphs:
            # Limpieza básica
            clean_para = para.lower().strip()
            if not clean_para:
                continue
                
            # Heurística: Debe tener palabras clave Y números
            if any(kw in clean_para for kw in financial_keywords):
                # Solo guardar si tiene algún dígito (evita títulos vacíos como "DEL PRECIO")
                if re.search(r'\d', para):
                    blocks.append(para)
                    
        return blocks
