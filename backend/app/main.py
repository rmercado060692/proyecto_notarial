from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from typing import List
import docx
import io
import os

from . import models, schemas, database
from .core.rules_engine import RuleEngine
from .core.document_parser import DocumentParser
from .core.pdf_generator import PDFReportGenerator

models.Base.metadata.create_all(bind=database.engine)

app = FastAPI(title="Sistema Nacional de Validación Notarial")

# Mount static files and templates
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

def get_db():
    db = database.SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.on_event("startup")
def startup_event():
    # Seed initial data
    db = database.SessionLocal()
    
    # Helper to add or update rule
    def add_or_update_rule(rule_code, rule_data):
        existing_rule = db.query(models.Rule).filter(models.Rule.rule_code == rule_code).first()
        if existing_rule:
            # Update fields
            for key, value in rule_data.items():
                setattr(existing_rule, key, value)
            # Ensure excluded_subtypes is explicitly set (handle case where it might be missing in data but present in DB)
            if "excluded_subtypes" not in rule_data:
                existing_rule.excluded_subtypes = None
            return False
        else:
            rule = models.Rule(rule_code=rule_code, **rule_data)
            db.add(rule)
            return True

    # Example 1: Falta intervención de cónyuge
    add_or_update_rule("OBS-CV-01", {
        "document_type": "compraventa",
        "severity": "CRITICAL",
        "zone": "ALL",
        "conditions_json": {
            "operator": "AND",
            "rules": [
                {"field": "text", "contains": "casado"},
                {"field": "text", "not_contains": "interviene su cónyuge"},
                {"field": "text", "not_contains": "separación de patrimonios"},
                {"field": "text", "not_contains": "procede por su propio derecho"}
            ]
        },
        "score": 8, # Reverted to Base Score (will be multiplied by frequency)
        "frequency_score": 5,
        "legal_reference": "Régimen patrimonial del Código Civil"
    })
    
    # Example 2: Incongruencia de monto (Numbers vs Letters)
    add_or_update_rule("OBS-CV-03", {
        "document_type": "compraventa",
        "severity": "CRITICAL",
        "zone": "ALL",
        "conditions_json": {
            "operator": "COMPARE_AMOUNT"
        },
        "score": 8, # Reverted to Base Score
        "frequency_score": 4,
        "legal_reference": "Ley del Notariado - Fe Pública"
    })

    # Example 3: RUC no activo o no habido
    add_or_update_rule("OBS-EXT-02", {
        "document_type": "ALL",
        "severity": "HIGH",
        "zone": "ALL",
        "conditions_json": {
            "operator": "EXTERNAL_RUC_STATUS",
            "expected_status": "ACTIVO",
            "expected_condition": "HABIDO"
        },
        "score": 5,
        "frequency_score": 3,
        "legal_reference": "Estado RUC SUNAT (Debe ser ACTIVO y HABIDO)"
    })

    # Example 4: DNI inexistente
    add_or_update_rule("OBS-EXT-DNI-01", {
        "document_type": "ALL",
        "severity": "HIGH",
        "zone": "ALL",
        "conditions_json": {
            "operator": "EXTERNAL_DNI_CHECK"
        },
        "score": 5,
        "frequency_score": 3,
        "legal_reference": "Validación de Identidad RENIEC"
    })

    # Example 5: Inconsistencia Ubigeo/Dirección
    add_or_update_rule("OBS-EXT-UBIGEO-01", {
        "document_type": "ALL",
        "severity": "MEDIUM",
        "zone": "ALL",
        "conditions_json": {
            "operator": "EXTERNAL_UBIGEO_CHECK"
        },
        "score": 3,
        "frequency_score": 2,
        "legal_reference": "Domicilio Fiscal vs Documento"
    })

    # Example 6: Falta antecedente dominial (OBS-003)
    add_or_update_rule("OBS-003", {
        "document_type": "compraventa",
        "severity": "HIGH",
        "zone": "ALL",
        "conditions_json": {
            "operator": "AND",
            "rules": [
                {"field": "text", "not_contains": "partida electrónica"},
                {"field": "text", "not_contains": "ficha registral"}
            ]
        },
        "score": 5,
        "frequency_score": 3,
        "legal_reference": "Tracto Sucesivo - Falta partida de dominio"
    })

    # Example 7: Área y linderos incompletos (OBS-005)
    add_or_update_rule("OBS-005", {
        "document_type": "compraventa",
        "severity": "CRITICAL",
        "zone": "ALL",
        "excluded_subtypes": ["bien_futuro"],
        "conditions_json": {
            "operator": "OR",
            "rules": [
                {"field": "text", "not_contains": "linderos"},
                {"field": "text", "not_contains": "por el frente"}
            ]
        },
        "score": 8, # Reverted to Base Score
        "frequency_score": 5,
        "legal_reference": "Descripción del Inmueble Incompleta"
    })

    # Example 8: Incongruencia de Representantes (OBS-INT-01)
    add_or_update_rule("OBS-INT-01", {
        "document_type": "compraventa",
        "severity": "CRITICAL",
        "zone": "ALL",
        "conditions_json": {
            "operator": "INTERNAL_REPRESENTATIVE_CHECK"
        },
        "score": 10, # Kept slightly higher but reasonable
        "frequency_score": 5,
        "legal_reference": "Incongruencia en Comparecencia vs Minuta"
    })
    
    # Create a dummy notary
    if db.query(models.Notary).count() == 0:
        notary = models.Notary(name="Notaria Demo", ruc="20123456789")
        db.add(notary)
    
    db.commit()
    db.close()

# --- Frontend Routes ---

@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request, db: Session = Depends(get_db)):
    recent_docs = db.query(models.Document).order_by(models.Document.uploaded_at.desc()).limit(10).all()
    return templates.TemplateResponse("index.html", {
        "request": request,
        "recent_documents": recent_docs
    })

@app.get("/rules-view", response_class=HTMLResponse)
async def view_rules_catalog(request: Request, db: Session = Depends(get_db)):
    rules = db.query(models.Rule).order_by(models.Rule.severity.desc()).all()
    return templates.TemplateResponse("rules_catalog.html", {
        "request": request,
        "rules": rules
    })

@app.post("/upload-document")
async def upload_document_form(
    file: UploadFile = File(...),
    document_type: str = Form(...),
    zone: str = Form("ALL"),
    db: Session = Depends(get_db)
):
    # Reuse the logic from validate_document, but redirect to report
    content = await file.read()
    
    # Use DocumentParser for DOM creation
    try:
        parsed_doc = DocumentParser.parse(content, file.filename)
        text = parsed_doc["full_text"]
        sections = parsed_doc["sections"]
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error reading file: {str(e)}")

    db_doc = models.Document(
        notary_id=1,
        type=document_type,
        normalized_text=text,
        zone=zone
    )
    # Store initial metadata with sections
    db_doc.processing_metadata = {"sections": sections}
    
    db.add(db_doc)
    db.commit()
    db.refresh(db_doc)

    engine = RuleEngine(db)
    rules = db.query(models.Rule).all()
    validations, total_score, metadata = engine.evaluate_document(db_doc, rules)

    for val in validations:
        db.add(val)
    
    db_doc.risk_score = total_score
    db_doc.processing_metadata = metadata
    db.commit()

    return RedirectResponse(url=f"/report/{db_doc.id}", status_code=303)

@app.get("/report/{doc_id}", response_class=HTMLResponse)
async def view_report(doc_id: int, request: Request, db: Session = Depends(get_db)):
    doc = db.query(models.Document).filter(models.Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
        
    validations = db.query(models.Validation).filter(models.Validation.document_id == doc_id).all()
    rules_count = db.query(models.Rule).count()
    
    # Metadata extraction
    metadata = doc.processing_metadata or {}
    score_breakdown = metadata.get("score_breakdown", [])
    passed_rules_count = metadata.get("passed_rules_count", 0)
    detected_subtypes = metadata.get("detected_subtypes", [])
    document_type_detected = metadata.get("document_type_detected", "Desconocido")
    
    # Determine Risk Level Display
    risk_level = "BAJO RIESGO"
    if doc.risk_score >= 30:
        risk_level = "RIESGO CRITICO"
    elif doc.risk_score >= 20:
        risk_level = "ALTO RIESGO"
    elif doc.risk_score >= 10:
        risk_level = "RIESGO MEDIO"
        
    if any(v.severity == "CRITICAL" for v in validations):
        risk_level = "RIESGO CRITICO"

    return templates.TemplateResponse("report.html", {
        "request": request,
        "document": doc,
        "validations": validations,
        "risk_level": risk_level,
        "total_score": doc.risk_score,
        "rules_count": rules_count,
        "score_breakdown": score_breakdown,
        "passed_rules_count": passed_rules_count,
        "detected_subtypes": detected_subtypes,
        "document_type_detected": document_type_detected
    })

@app.get("/rules-view", response_class=HTMLResponse)
async def view_rules(request: Request, db: Session = Depends(get_db)):
    rules = db.query(models.Rule).all()
    return templates.TemplateResponse("base.html", {
        "request": request, 
        # Ideally we would create a separate template for this, but reusing base for now or just inline
        # Let's create a quick string template or just return json for now if user didn't ask explicitly
        # Actually I should probably make a simple list page.
    }) 

@app.get("/report/{doc_id}/download")
async def download_report(doc_id: int, db: Session = Depends(get_db)):
    doc = db.query(models.Document).filter(models.Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
        
    validations = db.query(models.Validation).filter(models.Validation.document_id == doc_id).all()
    
    # Metadata extraction
    metadata = doc.processing_metadata or {}
    score_breakdown = metadata.get("score_breakdown", [])
    
    # Determine Risk Level
    risk_level = "BAJO RIESGO"
    if doc.risk_score >= 30:
        risk_level = "RIESGO CRITICO"
    elif doc.risk_score >= 20:
        risk_level = "ALTO RIESGO"
    elif doc.risk_score >= 10:
        risk_level = "RIESGO MEDIO"
        
    if any(v.severity == "CRITICAL" for v in validations):
        risk_level = "RIESGO CRITICO"
        
    pdf_bytes = PDFReportGenerator.generate(doc, validations, risk_level, score_breakdown)
    
    filename = f"Reporte_Riesgo_Notarial_{doc_id}.pdf"
    return Response(content=pdf_bytes, media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename={filename}"})

# --- API Routes ---

@app.post("/validate-document/", response_model=schemas.ValidationResult)
async def validate_document(
    file: UploadFile = File(...),
    document_type: str = "compraventa",
    db: Session = Depends(get_db)
):
    # 1. Read file
    content = await file.read()
    
    try:
        parsed_doc = DocumentParser.parse(content, file.filename)
        text = parsed_doc["full_text"]
        sections = parsed_doc["sections"]
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error reading file: {str(e)}")

    # 2. Save Document record
    # Assuming notary_id=1 for demo
    db_doc = models.Document(
        notary_id=1,
        type=document_type,
        normalized_text=text
    )
    db_doc.processing_metadata = {"sections": sections}
    
    db.add(db_doc)
    db.commit()
    db.refresh(db_doc)

    # 3. Run Rule Engine
    engine = RuleEngine(db)
    rules = db.query(models.Rule).all()
    validations, total_score, metadata = engine.evaluate_document(db_doc, rules)

    # 4. Save Validations
    for val in validations:
        db.add(val)
    
    # 5. Update Risk Score
    db_doc.risk_score = total_score
    db_doc.processing_metadata = metadata
    db.commit()

    # 6. Determine Risk Level
    risk_level = "BAJO RIESGO"
    if total_score >= 30:
        risk_level = "RIESGO CRITICO"
    elif total_score >= 20:
        risk_level = "ALTO RIESGO"
    elif total_score >= 10:
        risk_level = "RIESGO MEDIO"
        
    # Check for CRITICAL severity override
    if any(v.severity == "CRITICAL" for v in validations):
        risk_level = "RIESGO CRITICO"

    return schemas.ValidationResult(
        document_id=db_doc.id,
        total_risk_score=total_score,
        risk_level=risk_level,
        validations=validations,
        score_breakdown=metadata.get("score_breakdown", []),
        passed_rules_count=metadata.get("passed_rules_count", 0),
        detected_subtypes=metadata.get("detected_subtypes", []),
        document_type_detected=metadata.get("document_type_detected")
    )

@app.get("/rules/", response_model=List[schemas.Rule])
def read_rules(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    rules = db.query(models.Rule).offset(skip).limit(limit).all()
    return rules
