# app/services/youcontrol.py

"""YouControl API client with comprehensive data fetching."""

import logging
from typing import Dict, Optional
import httpx
from datetime import datetime

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class YouControlClient:
    """YouControl API client."""
    
    def __init__(self):
        settings = get_settings()
        
        self.client = httpx.Client(
            base_url=settings.YOUCONTROL_API_URL,
            headers={
                "Authorization": f"Bearer {settings.YOUCONTROL_API_KEY}",
                "Content-Type": "application/json",
            },
            timeout=settings.YOUCONTROL_TIMEOUT,
        )
        logger.info("✅ YouControl API client initialized")
    
    def get_company_info(self, inn: str) -> Dict:
        """
        Get comprehensive company information.
        
        Aggregates data from multiple endpoints:
        1. Basic registration data
        2. ExpressAnalysis (risk score)
        3. Sanctions check
        4. Tax debt
        5. VAT status
        6. Court cases
        7. Enforcement proceedings
        """
        logger.info(f"🔍 Getting company info for INN: {inn}")
        
        result = {
            "found": False,
            "inn": inn,
            "checked_at": datetime.utcnow().isoformat(),
        }
        
        try:
            # 1. БАЗОВАЯ ИНФОРМАЦИЯ ✅ КРИТИЧНО
            basic_data = self._get_basic_data(inn)
            if not basic_data:
                result["message"] = "Company not found"
                return result
            
            result["found"] = True
            result.update(basic_data)
            
            # 2. EXPRESS ANALYSIS ✅ КРИТИЧНО
            express_analysis = self._get_express_analysis(inn)
            result["risk_assessment"] = express_analysis
            result["risk_score"] = express_analysis.get("riskScore", 0)
            result["risk_level"] = express_analysis.get("riskLevel", "UNKNOWN")
            
            # 3. САНКЦИИ ✅ КРИТИЧНО
            sanctions = self._check_sanctions(inn)
            result["sanctions"] = sanctions
            result["has_sanctions"] = sanctions.get("hasSanctions", False)
            
            # 4. НАЛОГОВЫЙ ДОЛГ ✅ ВАЖНО
            tax_debt = self._check_tax_debt(inn)
            result["tax_debt"] = tax_debt
            result["has_tax_debt"] = tax_debt.get("hasTaxDebt", False)
            
            # 5. НДС
            vat_status = self._check_vat_status(inn)
            result["vat_payer"] = vat_status.get("isVatPayer", False)
            
            # 6. СУДЕБНЫЕ ДЕЛА
            court_cases = self._get_court_cases(inn)
            result["court_cases"] = court_cases
            
            # 7. ИСПОЛНИТЕЛЬНЫЕ ПРОИЗВОДСТВА
            enforcement = self._get_enforcement(inn)
            result["enforcement"] = enforcement
            
            # ИТОГОВАЯ РЕКОМЕНДАЦИЯ
            result["can_proceed"] = self._make_recommendation(result)
            
            logger.info(
                f"✅ Company info retrieved: {result['name']}, "
                f"risk_score: {result['risk_score']}, "
                f"can_proceed: {result['can_proceed']}"
            )
            return result
            
        except httpx.HTTPError as e:
            logger.error(f"❌ YouControl API error: {e}")
            result["error"] = str(e)
            result["can_proceed"] = False
            return result
    
    def _get_basic_data(self, inn: str) -> Optional[Dict]:
        """GET /v1/usr/{contractorCode}"""
        try:
            response = self.client.get(f"/v1/usr/{inn}")
            response.raise_for_status()
            data = response.json()
            
            return {
                "name": data.get("name"),
                "full_name": data.get("fullName"),
                "status": data.get("status"),
                "registration_date": data.get("registrationDate"),
                "address": data.get("address"),
                "director": data.get("director"),
                "authorized_capital": data.get("authorizedCapital"),
                "kved": data.get("kved"),
            }
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return None
            raise
    
    def _get_express_analysis(self, inn: str) -> Dict:
        """GET /v1/expressAnalysis/{contractorCode}"""
        try:
            response = self.client.get(f"/v1/expressAnalysis/{inn}")
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.warning(f"⚠️ ExpressAnalysis failed: {e}")
            return {
                "riskScore": 0,
                "riskLevel": "UNKNOWN",
                "rating": "N/A"
            }
    
    def _check_sanctions(self, inn: str) -> Dict:
        """GET /v1/sanctions"""
        try:
            response = self.client.get("/v1/sanctions", params={"code": inn})
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.warning(f"⚠️ Sanctions check failed: {e}")
            return {"hasSanctions": False, "sanctions": []}
    
    def _check_tax_debt(self, inn: str) -> Dict:
        """GET /v1/taxDebt/{contractorCode}"""
        try:
            response = self.client.get(f"/v1/taxDebt/{inn}")
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.warning(f"⚠️ Tax debt check failed: {e}")
            return {"hasTaxDebt": False, "debtAmount": 0}
    
    def _check_vat_status(self, inn: str) -> Dict:
        """GET /v1/vat/{contractorCode}"""
        try:
            response = self.client.get(f"/v1/vat/{inn}")
            response.raise_for_status()
            return response.json()
        except Exception:
            return {"isVatPayer": False}
    
    def _get_court_cases(self, inn: str) -> Dict:
        """GET /v1/court/{contractorCode}"""
        try:
            response = self.client.get(f"/v1/court/{inn}")
            response.raise_for_status()
            return response.json()
        except Exception:
            return {"totalCases": 0}
    
    def _get_enforcement(self, inn: str) -> Dict:
        """GET /v1/enforcement/{contractorCode}"""
        try:
            response = self.client.get(f"/v1/enforcement/{inn}")
            response.raise_for_status()
            return response.json()
        except Exception:
            return {"hasEnforcement": False, "totalAmount": 0}
    
    def _make_recommendation(self, data: Dict) -> bool:
        """
        Decide if we can proceed with this contractor.
        
        БЛОКИРУЕМ если:
        - Компания под санкциями
        - Компания не активна
        - Risk level = CRITICAL
        
        ПРЕДУПРЕЖДАЕМ если:
        - Risk level = HIGH
        - Есть налоговый долг
        
        РАЗРЕШАЕМ если:
        - Risk level = LOW/MEDIUM
        - Компания активна
        - Нет санкций
        """
        # КРИТИЧЕСКИЕ БЛОКИРОВКИ
        if data.get("has_sanctions"):
            logger.warning(f"❌ Company {data['inn']} is under sanctions - BLOCKED")
            return False
        
        if data.get("status") != "ACTIVE":
            logger.warning(f"❌ Company {data['inn']} is not active - BLOCKED")
            return False
        
        risk_level = data.get("risk_level", "UNKNOWN")
        if risk_level == "CRITICAL":
            logger.warning(f"❌ Company {data['inn']} has CRITICAL risk - BLOCKED")
            return False
        
        # ПРЕДУПРЕЖДЕНИЯ (но не блокируем)
        if risk_level == "HIGH":
            logger.warning(f"⚠️ Company {data['inn']} has HIGH risk")
        
        if data.get("has_tax_debt"):
            logger.warning(f"⚠️ Company {data['inn']} has tax debt")
        
        # РАЗРЕШАЕМ
        logger.info(f"✅ Company {data['inn']} passed verification")
        return True