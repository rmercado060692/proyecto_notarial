
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from io import BytesIO
from datetime import datetime

class PDFReportGenerator:
    """
    Generador de Reportes Profesionales de Auditoría Notarial.
    """
    
    @staticmethod
    def generate(document, validations, risk_level, score_breakdown):
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4,
                                rightMargin=72, leftMargin=72,
                                topMargin=72, bottomMargin=18)
        
        # Styles
        styles = getSampleStyleSheet()
        styles.add(ParagraphStyle(name='CenterTitle', parent=styles['Heading1'], alignment=TA_CENTER, spaceAfter=20))
        styles.add(ParagraphStyle(name='SubTitle', parent=styles['Heading2'], spaceAfter=10, textColor=colors.HexColor("#2c3e50")))
        styles.add(ParagraphStyle(name='RiskLabel', parent=styles['Heading2'], alignment=TA_CENTER, fontSize=16, spaceAfter=20))
        styles.add(ParagraphStyle(name='NormalSmall', parent=styles['Normal'], fontSize=9))
        styles.add(ParagraphStyle(name='ValidationText', parent=styles['Normal'], fontSize=9, leading=11))
        
        elements = []
        
        # 1. Header
        # If we had a logo: elements.append(Image("logo.png", 2*inch, 0.5*inch))
        elements.append(Paragraph("SISTEMA NACIONAL DE VALIDACIÓN NOTARIAL", styles['CenterTitle']))
        elements.append(Paragraph("INFORME TÉCNICO DE RIESGO REGISTRAL", styles['CenterTitle']))
        
        elements.append(Spacer(1, 12))
        
        # 2. Document Info Table
        data_info = [
            ["ID Documento:", str(document.id), "Fecha Análisis:", datetime.now().strftime("%d/%m/%Y %H:%M")],
            ["Tipo Acto:", document.type.upper(), "Notaría:", f"ID {document.notary_id}"],
            ["Zona:", document.zone, "Estado:", "AUDITADO"]
        ]
        
        t_info = Table(data_info, colWidths=[1.2*inch, 1.8*inch, 1.2*inch, 1.8*inch])
        t_info.setStyle(TableStyle([
            ('FONTNAME', (0,0), (-1,-1), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,-1), 9),
            ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
            ('BACKGROUND', (0,0), (0,-1), colors.whitesmoke),
            ('BACKGROUND', (2,0), (2,-1), colors.whitesmoke),
        ]))
        elements.append(t_info)
        elements.append(Spacer(1, 20))
        
        # 3. Executive Summary (Risk Score)
        score = document.risk_score
        
        # Color Logic
        risk_color = colors.green
        if "CRITICO" in risk_level or "CRÍTICO" in risk_level:
             risk_color = colors.red
        elif score >= 30: risk_color = colors.red
        elif score >= 20: risk_color = colors.orange
        elif score >= 10: risk_color = colors.yellow
        
        elements.append(Paragraph(f"NIVEL DE RIESGO: {risk_level}", 
                                  ParagraphStyle(name='RiskLevel', parent=styles['Heading2'], alignment=TA_CENTER, textColor=risk_color, fontSize=18)))
        
        elements.append(Paragraph(f"SCORE DE RIESGO: {score} / 100", 
                                  ParagraphStyle(name='ScoreLevel', parent=styles['Normal'], alignment=TA_CENTER, fontSize=12)))
        
        # Global Confidence Index
        confidence = document.processing_metadata.get("global_confidence_index", 95.0) if document.processing_metadata else 95.0
        elements.append(Spacer(1, 5))
        elements.append(Paragraph(f"Índice de Confianza Global: {confidence}%", 
                                  ParagraphStyle(name='Confidence', parent=styles['Normal'], alignment=TA_CENTER, fontSize=10, textColor=colors.darkgray)))
        
        elements.append(Spacer(1, 20))
        
        # 4. Findings Table
        elements.append(Paragraph("Detalle de Observaciones", styles['SubTitle']))
        
        if not validations:
            elements.append(Paragraph("No se encontraron observaciones significativas. Documento conforme.", styles['Normal']))
        else:
            # Headers
            table_data = [["Cód.", "Cat.", "Sev.", "Hallazgo / Impacto / Procedimiento", "Score Comp."]]
            
            for item in score_breakdown:
                # Infer category (Juridical Classification)
                cat = "FORMAL"
                if "CV" in item['rule_code']: cat = "SUSTANTIVO"
                elif "EXT" in item['rule_code']: cat = "REGISTRAL"
                elif "FIN" in item['rule_code']: cat = "FINANCIERO"
                elif "INT" in item['rule_code']: cat = "REPRESENTACIÓN"
                elif "STRUCT" in item['rule_code']: cat = "ESTRUCTURAL"
                
                severity_color = colors.black
                bg_color = colors.white
                
                if item['severity'] == "CRITICAL":
                    severity_color = colors.red
                    bg_color = colors.HexColor("#fadbd8")
                elif item['severity'] == "HIGH":
                    severity_color = colors.orange
                    bg_color = colors.HexColor("#fdebd0")
                elif item['severity'] == "MEDIUM":
                    severity_color = colors.darkgoldenrod
                    bg_color = colors.HexColor("#fcf3cf")
                
                # Format text to wrap
                impact_text = item.get('impact', 'Revisión Notarial')
                proc_impact = item.get('procedural_impact', 'Revisión de forma')
                desc_content = (f"<b>{item['description']}</b><br/><br/>"
                                f"<i>Impacto Legal:</i> {impact_text}<br/>"
                                f"<i>Impacto Procesal:</i> {proc_impact}")
                desc = Paragraph(desc_content, styles['ValidationText'])
                
                # Score Components
                comps = item.get('score_components', {'base': item.get('score',0), 'frequency':1.0, 'confidence':1.0})
                comp_text = (f"Base: {comps['base']}<br/>"
                             f"Freq: x{comps['frequency']}<br/>"
                             f"Conf: {int(comps['confidence']*100)}%<br/>"
                             f"<b>Total: {item['score']}</b>")
                score_cell = Paragraph(comp_text, styles['NormalSmall'])
                
                table_data.append([
                    Paragraph(item['rule_code'], styles['NormalSmall']),
                    Paragraph(cat, styles['NormalSmall']),
                    Paragraph(item['severity'], styles['NormalSmall']),
                    desc,
                    score_cell
                ])
            
            t_findings = Table(table_data, colWidths=[0.7*inch, 0.8*inch, 0.6*inch, 3.0*inch, 0.9*inch])
            t_findings.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#2c3e50")),
                ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
                ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                ('FONTSIZE', (0,0), (-1,0), 8),
                ('BOTTOMPADDING', (0,0), (-1,0), 12),
                ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
                ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.whitesmoke])
            ]))
            
            elements.append(t_findings)

        elements.append(Spacer(1, 25))
        
        # 5. Comparative History (Placeholder)
        elements.append(Paragraph("Historial Comparativo", styles['SubTitle']))
        elements.append(Paragraph("Este documento es la primera versión analizada. No existen versiones previas para comparación.", styles['Normal']))
        
        elements.append(Spacer(1, 40))
        
        # Footer
        elements.append(Paragraph("_______________________________________", styles['CenterTitle']))
        elements.append(Paragraph("Firma Digital - Sistema de Validación", ParagraphStyle(name='Footer', alignment=TA_CENTER, fontSize=10)))
        elements.append(Paragraph(f"Generado el {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}", ParagraphStyle(name='FooterSmall', alignment=TA_CENTER, fontSize=8, textColor=colors.grey)))
        
        doc.build(elements)
        buffer.seek(0)
        return buffer.getvalue()
