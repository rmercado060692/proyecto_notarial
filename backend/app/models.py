from sqlalchemy import Column, Integer, String, Text, Boolean, ForeignKey, DateTime, Float, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from .database import Base

class Notary(Base):
    __tablename__ = "notaries"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    ruc = Column(String, unique=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    users = relationship("User", back_populates="notary")
    documents = relationship("Document", back_populates="notary")

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    notary_id = Column(Integer, ForeignKey("notaries.id"))
    name = Column(String)
    email = Column(String, unique=True, index=True)
    role = Column(String)
    password_hash = Column(String)

    notary = relationship("Notary", back_populates="users")

class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    notary_id = Column(Integer, ForeignKey("notaries.id"))
    type = Column(String, index=True)  # e.g., compraventa, poder
    uploaded_at = Column(DateTime(timezone=True), server_default=func.now())
    normalized_text = Column(Text)
    risk_score = Column(Float, default=0.0)
    zone = Column(String, default="ALL")
    processing_metadata = Column(JSON, nullable=True)

    notary = relationship("Notary", back_populates="documents")
    validations = relationship("Validation", back_populates="document")
    external_validations = relationship("ExternalValidation", back_populates="document")

class Rule(Base):
    __tablename__ = "rules"

    id = Column(Integer, primary_key=True, index=True)
    rule_code = Column(String, unique=True, index=True)
    document_type = Column(String, index=True)
    severity = Column(String)  # LOW, MEDIUM, HIGH, CRITICAL
    rule_type = Column(String)  # FORMAL, CONGRUENCIA, REGISTRAL
    conditions_json = Column(JSON)
    legal_reference = Column(Text, nullable=True)
    active = Column(Boolean, default=True)
    zone = Column(String, default="ALL")
    excluded_subtypes = Column(JSON, nullable=True) # List of subtypes where this rule should NOT apply
    score = Column(Integer, default=1)
    
    # Frequency/Prediction fields
    frequency_score = Column(Integer, default=1)
    recurrence_rate = Column(String, nullable=True)
    
class Validation(Base):
    __tablename__ = "validations"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"))
    rule_id = Column(Integer, ForeignKey("rules.id"))
    severity = Column(String)
    message = Column(Text)
    evidence = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    document = relationship("Document", back_populates="validations")
    rule = relationship("Rule")

class ExternalValidation(Base):
    __tablename__ = "external_validations"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"))
    provider = Column(String)  # e.g., SUNARP, RENIEC
    request_payload = Column(JSON)
    response_payload = Column(JSON)
    status = Column(String)

    document = relationship("Document", back_populates="external_validations")

class ObservationsCatalog(Base):
    __tablename__ = "observations_catalog"
    
    id = Column(Integer, primary_key=True, index=True)
    code = Column(String, unique=True, index=True)
    description = Column(Text)
    document_type = Column(String)
    frequency_score = Column(Integer)
