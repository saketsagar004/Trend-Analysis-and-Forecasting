from sqlalchemy import Column, Integer, String, Float, Boolean, Date, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from .database import Base

class Report(Base):
    __tablename__ = "reports"

    report_id = Column(String, primary_key=True, index=True)
    agency_id = Column(String, index=True)
    audit_domain = Column(String, index=True)
    sector = Column(String, index=True)
    region = Column(String, index=True)
    audit_date = Column(Date, index=True)
    
    report_quality_score = Column(Float)
    benchmark_score = Column(Float)
    correction_count = Column(Integer)
    timeliness_score = Column(Float)

    findings = relationship("Finding", back_populates="report")

class Finding(Base):
    __tablename__ = "findings"

    finding_id = Column(String, primary_key=True, index=True)
    report_id = Column(String, ForeignKey("reports.report_id"))
    
    vulnerability_name = Column(String)
    cve_id = Column(String, nullable=True)
    cvss_base_score = Column(Float, nullable=True)
    
    affected_asset = Column(String)
    asset_criticality = Column(Float)
    
    discovery_date = Column(Date)
    remediation_date = Column(Date, nullable=True)
    
    source_file = Column(String)
    source_page = Column(Integer)
    source_section = Column(String)
    source_paragraph = Column(String)
    source_evidence_ref = Column(String)
    
    evidence_quality_score = Column(Float)
    recommendation_quality_score = Column(Float)
    
    exploitability_score = Column(Float)
    impact_score = Column(Float)
    remediation_complexity = Column(Float)
    is_recurring = Column(Boolean, default=False)
    
    oracle_severity = Column(String)
    severity_label = Column(String)
    
    report = relationship("Report", back_populates="findings")
    predictions = relationship("Prediction", back_populates="finding", uselist=False)

class Prediction(Base):
    __tablename__ = "predictions"

    prediction_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    finding_id = Column(String, ForeignKey("findings.finding_id"), unique=True)
    
    inherent_risk_score = Column(Float)
    inherent_risk_band = Column(String)
    
    predicted_severity = Column(String)
    severity_confidence = Column(Float)
    
    final_risk_score = Column(Float)
    final_risk_band = Column(String)
    
    model_version = Column(String)
    dataset_version = Column(String)
    prediction_timestamp = Column(DateTime)

    finding = relationship("Finding", back_populates="predictions")
