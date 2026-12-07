import os
import sys
import random
import datetime

# Add backend directory to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.orm import Session
from db.database import engine, Base, SessionLocal
from db.models import Report, Finding, Prediction

def generate_synthetic_data(db: Session, num_reports=100):
    Base.metadata.create_all(bind=engine)
    
    agencies = [f"Agency_{i}" for i in range(1, 11)]
    domains = ["Web Application Security Testing", "Vulnerability Assessment and Penetration Testing", "Network Infrastructure Audit", "Mobile Application Security Audit"]
    sectors = ["Finance", "Healthcare", "Government", "Energy", "Education"]
    regions = ["North", "South", "East", "West", "Central"]
    
    start_date = datetime.date(2023, 1, 1)
    
    for i in range(num_reports):
        report_id = f"REP_{1000+i}"
        audit_date = start_date + datetime.timedelta(days=random.randint(0, 365))
        
        report = Report(
            report_id=report_id,
            agency_id=random.choice(agencies),
            audit_domain=random.choice(domains),
            sector=random.choice(sectors),
            region=random.choice(regions),
            audit_date=audit_date,
            report_quality_score=round(random.uniform(50, 100), 2),
            benchmark_score=round(random.uniform(60, 100), 2),
            correction_count=random.randint(0, 5),
            timeliness_score=round(random.uniform(70, 100), 2)
        )
        db.add(report)
        
        num_findings = random.randint(1, 20)
        for j in range(num_findings):
            finding_id = f"FIND_{report_id}_{j}"
            
            exploitability = round(random.uniform(1, 10), 2)
            impact = round(random.uniform(1, 10), 2)
            rem_complexity = round(random.uniform(1, 10), 2)
            
            # Oracle severity based on simple logic
            score = (exploitability * 0.4) + (impact * 0.5) - (rem_complexity * 0.1)
            if score > 7:
                oracle_severity = "Critical"
            elif score > 5:
                oracle_severity = "High"
            elif score > 3:
                oracle_severity = "Medium"
            else:
                oracle_severity = "Low"
                
            # Synthetic auditor label (with some noise)
            severity_label = oracle_severity
            if random.random() < 0.1: # 10% chance of inconsistency
                choices = ["Critical", "High", "Medium", "Low"]
                choices.remove(oracle_severity)
                severity_label = random.choice(choices)
                
            finding = Finding(
                finding_id=finding_id,
                report_id=report_id,
                vulnerability_name=f"Vuln_{random.randint(1, 100)}",
                cve_id=f"CVE-2023-{random.randint(1000, 9999)}" if random.random() > 0.3 else None,
                cvss_base_score=round(random.uniform(1, 10), 2) if random.random() > 0.3 else None,
                affected_asset=f"Asset_{random.randint(1, 50)}",
                asset_criticality=round(random.uniform(1, 10), 2),
                discovery_date=audit_date - datetime.timedelta(days=random.randint(1, 30)),
                remediation_date=audit_date + datetime.timedelta(days=random.randint(1, 60)) if random.random() > 0.5 else None,
                source_file=f"report_{report_id}.pdf",
                source_page=random.randint(1, 50),
                source_section=f"Section_{random.randint(1, 10)}",
                source_paragraph=f"Para_{random.randint(1, 5)}",
                source_evidence_ref=f"Evid_{random.randint(1, 100)}" if random.random() > 0.2 else "Missing",
                evidence_quality_score=round(random.uniform(30, 100), 2),
                recommendation_quality_score=round(random.uniform(30, 100), 2),
                exploitability_score=exploitability,
                impact_score=impact,
                remediation_complexity=rem_complexity,
                is_recurring=random.random() < 0.15,
                oracle_severity=oracle_severity,
                severity_label=severity_label
            )
            db.add(finding)
    
    db.commit()
    print("Synthetic data generated successfully.")

if __name__ == "__main__":
    db = SessionLocal()
    generate_synthetic_data(db)
