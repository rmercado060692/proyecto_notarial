from pydantic import BaseModel
from typing import List, Optional, Any, Dict
from datetime import datetime

# --- Notary ---
class NotaryBase(BaseModel):
    name: str
    ruc: str

class NotaryCreate(NotaryBase):
    pass

class Notary(NotaryBase):
    id: int
    created_at: datetime
    class Config:
        from_attributes = True

# --- User ---
class UserBase(BaseModel):
    name: str
    email: str
    role: str

class UserCreate(UserBase):
    password: str

class User(UserBase):
    id: int
    notary_id: int
    class Config:
        from_attributes = True

# --- Rule ---
class RuleBase(BaseModel):
    rule_code: str
    document_type: str
    severity: str
    rule_type: str
    conditions_json: Dict[str, Any]
    legal_reference: Optional[str] = None
    active: bool = True
    zone: str = "ALL"
    score: int = 1
    frequency_score: int = 1

class RuleCreate(RuleBase):
    pass

class Rule(RuleBase):
    id: int
    class Config:
        from_attributes = True

# --- Document ---
class DocumentBase(BaseModel):
    type: str

class DocumentCreate(DocumentBase):
    text_content: str # For initial upload simulation

class Document(DocumentBase):
    id: int
    notary_id: int
    uploaded_at: datetime
    risk_score: float
    class Config:
        from_attributes = True

# --- Validation ---
class ValidationBase(BaseModel):
    severity: str
    message: str

class Validation(ValidationBase):
    id: int
    document_id: int
    rule_id: Optional[int]
    created_at: datetime
    class Config:
        from_attributes = True

# --- API Responses ---
class ScoreBreakdownItem(BaseModel):
    rule_code: str
    description: Optional[str]
    score: float
    severity: str

class ValidationResult(BaseModel):
    document_id: int
    total_risk_score: float
    risk_level: str  # LOW, MEDIUM, HIGH, CRITICAL
    validations: List[Validation]
    score_breakdown: List[ScoreBreakdownItem] = []
    passed_rules_count: int = 0
    detected_subtypes: List[str] = []
    document_type_detected: Optional[str] = None
