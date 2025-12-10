"""
AI analyzer for trip and contractor analysis
"""

from typing import Dict, List, Any, Optional
import json

from app.core.ai.client import get_anthropic_client
from app.core.ai.prompts import (
    TRIP_ANALYSIS_SYSTEM_PROMPT,
    build_trip_analysis_prompt,
    build_contractor_risk_prompt,
)
from app.models.schemas import AlertSchema
from app.models.enums import AlertSeverity, RiskLevel
from app.utils.logger import get_logger
from app.utils.exceptions import AIProcessingException

logger = get_logger(__name__)


class AIAnalyzer:
    """
    High-level AI analyzer for trips and contractors
    
    Methods:
    - analyze(): Complete trip and contractor analysis
    - analyze_contractor_risk(): Focused contractor risk assessment
    - explain_alerts(): Human-friendly alert explanations
    """
    
    def __init__(self):
        self.client = get_anthropic_client()
    
    def analyze(
        self,
        trip_data: Dict[str, Any],
        contractor_data: Optional[Dict[str, Any]] = None,
        alerts: Optional[List[AlertSchema]] = None,
    ) -> Dict[str, Any]:
        """
        Complete trip and contractor analysis
        
        Args:
            trip_data: Trip information
            contractor_data: Contractor/YouControl data
            alerts: List of validation alerts
            
        Returns:
            {
                "summary": str,
                "recommendations": str,
                "alert_explanations": List[dict],
                "risk_assessment": {
                    "overall_risk": "low|medium|high",
                    "risk_factors": List[str],
                    "confidence": float,
                    "can_proceed": bool,
                    "special_notes": str
                }
            }
        """
        
        logger.info("Starting AI trip analysis")
        
        try:
            # Build prompt
            prompt = build_trip_analysis_prompt(
                trip_data=trip_data,
                contractor_data=contractor_data or {},
                alerts=[alert.dict() for alert in (alerts or [])]
            )
            
            # Call AI
            response_text = self.client.create_message_simple(
                prompt=prompt,
                system=TRIP_ANALYSIS_SYSTEM_PROMPT,
                temperature=0.0,
                max_tokens=2000
            )
            
            # Parse response
            result = self._parse_json_response(response_text, "trip_analysis")
            
            logger.info(
                "AI trip analysis completed",
                extra={
                    "risk_level": result.get("risk_assessment", {}).get("overall_risk"),
                    "alert_explanations": len(result.get("alert_explanations", []))
                }
            )
            
            return result
        
        except AIProcessingException:
            raise
        except Exception as e:
            logger.error("AI trip analysis failed", exc_info=True)
            raise AIProcessingException(f"Trip analysis failed: {str(e)}")
    
    def analyze_contractor_risk(
        self,
        contractor_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Focused contractor risk assessment
        
        Args:
            contractor_data: YouControl/company data
            
        Returns:
            {
                "risk_level": "unknown|low|medium|high|critical",
                "risk_score": int (0-100),
                "risk_factors": List[str],
                "legal_status": str,
                "recommendation": str,
                "can_proceed": bool
            }
        """
        
        logger.info("Starting contractor risk analysis")
        
        try:
            # If contractor not found - return unknown risk
            if not contractor_data or not contractor_data.get("found"):
                return {
                    "risk_level": "unknown",
                    "risk_score": None,
                    "risk_factors": ["Контрагент не знайдений у базі даних"],
                    "legal_status": "unknown",
                    "recommendation": "⚠️ Необхідна ручна перевірка контрагента",
                    "can_proceed": False
                }
            
            # Build prompt
            prompt = build_contractor_risk_prompt(contractor_data)
            
            # Call AI
            response_text = self.client.create_message_simple(
                prompt=prompt,
                system=TRIP_ANALYSIS_SYSTEM_PROMPT,  # Reuse same system prompt
                temperature=0.0,
                max_tokens=1500
            )
            
            # Parse response
            result = self._parse_json_response(response_text, "contractor_risk")
            
            # Calculate risk score from level if not provided
            risk_level = result.get("risk_level", "unknown")
            risk_score = result.get("risk_score")
            
            if risk_score is None and risk_level != "unknown":
                # Map risk level to score range
                score_map = {
                    "low": 15,
                    "medium": 45,
                    "high": 70,
                    "critical": 90
                }
                risk_score = score_map.get(risk_level, 50)
            
            # Determine can_proceed based on risk
            can_proceed = risk_level in ["low", "medium"]
            
            # Build recommendation
            if risk_level == "low":
                recommendation = "✅ Низький ризик. Можна працювати."
            elif risk_level == "medium":
                recommendation = "⚠️ Середній ризик. Рекомендується додаткова перевірка."
            elif risk_level == "high":
                recommendation = "🔴 Високий ризик. Потрібна детальна перевірка перед співпрацею."
            elif risk_level == "critical":
                recommendation = "⛔ Критичний ризик. Не рекомендується працювати."
            else:
                recommendation = "❓ Ризик не визначений. Необхідна ручна перевірка."
            
            logger.info(
                "Contractor risk analysis completed",
                extra={
                    "risk_level": risk_level,
                    "risk_score": risk_score,
                    "can_proceed": can_proceed
                }
            )
            
            return {
                "risk_level": risk_level,
                "risk_score": risk_score,
                "risk_factors": result.get("risk_factors", []),
                "legal_status": contractor_data.get("legal_status", "unknown"),
                "recommendation": recommendation,
                "can_proceed": can_proceed
            }
        
        except AIProcessingException:
            raise
        except Exception as e:
            logger.error("Contractor risk analysis failed", exc_info=True)
            # Return safe default
            return {
                "risk_level": "unknown",
                "risk_score": None,
                "risk_factors": [f"Помилка аналізу: {str(e)}"],
                "legal_status": "unknown",
                "recommendation": "⚠️ Помилка аналізу ризиків. Необхідна ручна перевірка.",
                "can_proceed": False
            }
    
    def explain_alerts(
        self,
        alerts: List[AlertSchema],
        context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Generate human-friendly explanations for alerts
        
        Args:
            alerts: List of alerts to explain
            context: Additional context (trip data, etc.)
            
        Returns:
            List of explained alerts:
            [{
                "field": str,
                "original_message": str,
                "explanation": str,
                "importance": "critical|high|medium|low",
                "recommended_action": str,
                "can_ignore": bool
            }]
        """
        
        if not alerts:
            return []
        
        logger.info(f"Explaining {len(alerts)} alerts")
        
        try:
            # Build prompt for alert explanations
            alerts_text = "\n".join([
                f"- [{alert.severity.value.upper()}] {alert.field}: {alert.message}"
                for alert in alerts
            ])
            
            context_text = ""
            if context:
                context_text = f"\n\nКОНТЕКСТ РЕЙСУ:\n{json.dumps(context, ensure_ascii=False, indent=2)}"
            
            prompt = f"""Поясни ці технічні алерти простою мовою для менеджера логістичної компанії:

{alerts_text}
{context_text}

Для КОЖНОГО алерту поверни:
1. Що це означає простими словами
2. Наскільки це важливо (critical/high/medium/low)
3. Що конкретно треба зробити менеджеру
4. Чи можна ігнорувати цей алерт

Відповідь у форматі JSON (масив об'єктів):
[
  {{
    "field": "назва поля",
    "original_message": "оригінальне повідомлення",
    "explanation": "просте пояснення",
    "importance": "critical|high|medium|low",
    "recommended_action": "конкретна дія",
    "can_ignore": true|false
  }}
]"""
            
            response_text = self.client.create_message_simple(
                prompt=prompt,
                system="Ти досвідчений логістичний менеджер. Пояснюєш технічні проблеми простою мовою.",
                temperature=0.0,
                max_tokens=2000
            )
            
            # Parse response
            explained = self._parse_json_response(response_text, "alert_explanations")
            
            # If response is dict, try to extract list
            if isinstance(explained, dict):
                explained = explained.get("explanations", explained.get("alerts", []))
            
            logger.info(f"Alert explanations completed: {len(explained)} alerts explained")
            
            return explained if isinstance(explained, list) else []
        
        except Exception as e:
            logger.error("Alert explanation failed", exc_info=True)
            # Fallback to basic explanations
            return self._generate_basic_explanations(alerts)
    
    def _parse_json_response(self, response_text: str, context: str) -> Dict[str, Any]:
        """Parse JSON response from AI, removing markdown wrappers if present"""
        
        text = (response_text or "").strip()
        
        # Remove markdown code blocks
        if text.startswith("```"):
            lines = text.splitlines()
            if len(lines) > 2:
                text = "\n".join(lines[1:-1])
            text = text.replace("```json", "").replace("```", "").strip()
        
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            logger.error(
                f"Failed to parse AI JSON response ({context})",
                extra={"error": str(e), "response": text[:500]},
                exc_info=True
            )
            raise AIProcessingException(
                f"AI returned invalid JSON ({context})",
                details={"error": str(e), "response": text[:1000]}
            )
    
    def _generate_basic_explanations(self, alerts: List[AlertSchema]) -> List[Dict[str, Any]]:
        """Generate basic explanations when AI fails"""
        
        explanations = []
        
        for alert in alerts:
            importance = "high" if alert.severity == AlertSeverity.ERROR else "medium"
            can_ignore = alert.severity == AlertSeverity.INFO
            
            explanation = {
                "field": alert.field,
                "original_message": alert.message,
                "explanation": alert.message,  # Fallback to original
                "importance": importance,
                "recommended_action": alert.suggestion or "Перевірте правильність даних",
                "can_ignore": can_ignore
            }
            
            explanations.append(explanation)
        
        return explanations


__all__ = ["AIAnalyzer"]
