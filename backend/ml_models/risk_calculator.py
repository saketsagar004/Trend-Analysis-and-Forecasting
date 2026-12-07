class RiskCalculator:
    def __init__(self, exploit_weight=0.4, impact_weight=0.5, rec_complexity_weight=-0.1, 
                 criticality_weight=1.5, threat_factor=1.2, recurring_penalty=2.0):
        self.exploit_weight = exploit_weight
        self.impact_weight = impact_weight
        self.rec_complexity_weight = rec_complexity_weight
        self.criticality_weight = criticality_weight
        self.threat_factor = threat_factor
        self.recurring_penalty = recurring_penalty
        
    def calculate_inherent_risk(self, exploitability, impact, rem_complexity, asset_criticality, is_recurring):
        base_score = (exploitability * self.exploit_weight) + (impact * self.impact_weight) + (rem_complexity * self.rec_complexity_weight)
        
        # Apply asset criticality
        risk_score = base_score * (asset_criticality / 5.0) * self.criticality_weight
        
        # Apply threat factor and recurrence
        risk_score *= self.threat_factor
        if is_recurring:
            risk_score += self.recurring_penalty
            
        return max(0, min(risk_score, 100)) # Scale out of 100 roughly
        
    def get_inherent_risk_band(self, inherent_risk_score):
        if inherent_risk_score >= 70:
            return "High"
        elif inherent_risk_score >= 40:
            return "Medium"
        return "Low"

    def get_final_risk(self, inherent_risk_score, predicted_severity):
        # A simple combination logic
        severity_multiplier = {
            "Critical": 1.5,
            "High": 1.2,
            "Medium": 1.0,
            "Low": 0.8
        }.get(predicted_severity, 1.0)
        
        final_score = inherent_risk_score * severity_multiplier
        final_score = max(0, min(final_score, 100))
        
        if final_score >= 75:
            band = "High"
        elif final_score >= 45:
            band = "Medium"
        else:
            band = "Low"
            
        return final_score, band
