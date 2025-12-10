"""
Unified Anthropic API client with retry logic, error handling, and logging
"""

import anthropic
from anthropic import APIError, APIConnectionError, APITimeoutError, RateLimitError
from typing import Optional, Dict, Any, List
from functools import wraps
import time
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log,
    after_log
)
import logging

from app.core.config import get_settings
from app.utils.logger import get_logger
from app.utils.exceptions import AIProcessingException

settings = get_settings()
logger = get_logger(__name__)

# ==================== Decorators ====================

def log_ai_call(func):
    """Decorator to log AI API calls"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        
        # Extract prompt info
        messages = kwargs.get('messages', [])
        prompt_preview = str(messages[0].get('content', ''))[:100] if messages else 'N/A'
        
        logger.info(
            "AI API call started",
            extra={
                "function": func.__name__,
                "model": kwargs.get('model', 'unknown'),
                "prompt_preview": prompt_preview
            }
        )
        
        try:
            result = func(*args, **kwargs)
            duration = time.time() - start_time
            
            # Log success
            logger.info(
                "AI API call completed",
                extra={
                    "function": func.__name__,
                    "duration": duration,
                    "tokens_used": getattr(result, 'usage', {})
                }
            )
            
            return result
        
        except Exception as e:
            duration = time.time() - start_time
            logger.error(
                "AI API call failed",
                extra={
                    "function": func.__name__,
                    "duration": duration,
                    "error": str(e)
                },
                exc_info=True
            )
            raise
    
    return wrapper

# ==================== Main Client ====================

class AnthropicClient:
    """
    Unified Anthropic API client with:
    - Automatic retry on errors
    - Comprehensive error handling
    - Request/response logging
    - Rate limit awareness
    - Token usage tracking
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        timeout: Optional[int] = None
    ):
        """
        Initialize Anthropic client
        
        Args:
            api_key: Anthropic API key (defaults to settings)
            model: Model to use (defaults to settings)
            max_tokens: Max tokens (defaults to settings)
            temperature: Temperature (defaults to settings)
            timeout: Request timeout (defaults to settings)
        """
        self.api_key = api_key or settings.ANTHROPIC_API_KEY
        self.model = model or settings.CLAUDE_MODEL
        self.max_tokens = max_tokens or settings.CLAUDE_MAX_TOKENS
        self.temperature = temperature or settings.CLAUDE_TEMPERATURE
        self.timeout = timeout or settings.CLAUDE_TIMEOUT
        
        # Validate API key
        if not self.api_key:
            raise ValueError("Anthropic API key is required")
        
        # Create client
        self._client = anthropic.Anthropic(
            api_key=self.api_key,
            timeout=self.timeout
        )
        
        # Usage tracking
        self.total_tokens_used = 0
        self.total_requests = 0
        
        logger.info(
            "Anthropic client initialized",
            extra={
                "model": self.model,
                "max_tokens": self.max_tokens,
                "temperature": self.temperature
            }
        )
    
    @retry(
        stop=stop_after_attempt(settings.CLAUDE_MAX_RETRIES),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=(
            retry_if_exception_type(APIConnectionError) |
            retry_if_exception_type(APITimeoutError) |
            retry_if_exception_type(RateLimitError)
        ),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        after=after_log(logger, logging.INFO),
        reraise=True
    )
    @log_ai_call
    def create_message(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str] = None,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        **kwargs
    ) -> anthropic.types.Message:
        """
        Create a message with automatic retry and error handling
        
        Args:
            messages: List of messages
            system: System prompt
            model: Override default model
            max_tokens: Override default max_tokens
            temperature: Override default temperature
            **kwargs: Additional parameters
            
        Returns:
            Anthropic Message object
            
        Raises:
            AIProcessingException: On API errors
        """
        try:
            response = self._client.messages.create(
                model=model or self.model,
                max_tokens=max_tokens or self.max_tokens,
                temperature=temperature or self.temperature,
                system=system,
                messages=messages,
                **kwargs
            )
            
            # Track usage
            if hasattr(response, 'usage'):
                tokens = (
                    response.usage.input_tokens +
                    response.usage.output_tokens
                )
                self.total_tokens_used += tokens
                self.total_requests += 1
                
                logger.debug(
                    "Token usage",
                    extra={
                        "input_tokens": response.usage.input_tokens,
                        "output_tokens": response.usage.output_tokens,
                        "total_tokens": tokens,
                        "cumulative_tokens": self.total_tokens_used
                    }
                )
            
            return response
        
        except RateLimitError as e:
            logger.error(f"Rate limit exceeded: {e}")
            raise AIProcessingException(
                "API rate limit exceeded. Please try again later.",
                details={"retry_after": getattr(e, 'retry_after', None)}
            )
        
        except APITimeoutError as e:
            logger.error(f"API timeout: {e}")
            raise AIProcessingException(
                "AI request timed out. Please try again.",
                details={"timeout": self.timeout}
            )
        
        except APIConnectionError as e:
            logger.error(f"API connection error: {e}")
            raise AIProcessingException(
                "Failed to connect to AI service. Please try again.",
                details={"error": str(e)}
            )
        
        except APIError as e:
            logger.error(f"Anthropic API error: {e}")
            raise AIProcessingException(
                f"AI processing failed: {str(e)}",
                details={"status_code": getattr(e, 'status_code', None)}
            )
        
        except Exception as e:
            logger.error(f"Unexpected error in AI call: {e}", exc_info=True)
            raise AIProcessingException(
                f"Unexpected AI error: {str(e)}"
            )
    
    def create_message_simple(
        self,
        prompt: str,
        system: Optional[str] = None,
        **kwargs
    ) -> str:
        """
        Simplified method - send prompt, get text response
        
        Args:
            prompt: User prompt
            system: System prompt
            **kwargs: Additional parameters
            
        Returns:
            Text response from AI
        """
        messages = [{"role": "user", "content": prompt}]
        
        response = self.create_message(
            messages=messages,
            system=system,
            **kwargs
        )
        
        # Extract text from response
        if response.content and len(response.content) > 0:
            return response.content[0].text
        
        return ""
    
    def get_usage_stats(self) -> Dict[str, Any]:
        """Get usage statistics"""
        return {
            "total_requests": self.total_requests,
            "total_tokens_used": self.total_tokens_used,
            "model": self.model,
            "average_tokens_per_request": (
                self.total_tokens_used / self.total_requests
                if self.total_requests > 0
                else 0
            )
        }
    
    def reset_stats(self):
        """Reset usage statistics"""
        self.total_tokens_used = 0
        self.total_requests = 0
        logger.info("Usage stats reset")
    
    def health_check(self) -> bool:
        """
        Check if Anthropic API is accessible
        
        Returns:
            True if API is healthy
        """
        try:
            # Simple test call
            response = self.create_message_simple(
                prompt="Test",
                max_tokens=10,
                temperature=0
            )
            return bool(response)
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False

# ==================== Singleton Instance ====================

_global_client: Optional[AnthropicClient] = None

def get_anthropic_client() -> AnthropicClient:
    """
    Get singleton Anthropic client instance
    
    Returns:
        Global AnthropicClient instance
    """
    global _global_client
    
    if _global_client is None:
        _global_client = AnthropicClient()
        logger.info("Global Anthropic client created")
    
    return _global_client

def reset_anthropic_client():
    """Reset global client (useful for testing)"""
    global _global_client
    _global_client = None
    logger.info("Global Anthropic client reset")

# ==================== Context Manager ====================

class AnthropicClientContext:
    """
    Context manager for Anthropic client
    
    Usage:
        with AnthropicClientContext() as client:
            response = client.create_message(...)
    """
    
    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.client: Optional[AnthropicClient] = None
    
    def __enter__(self) -> AnthropicClient:
        self.client = AnthropicClient(**self.kwargs)
        return self.client
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.client:
            stats = self.client.get_usage_stats()
            logger.info(
                "AI session completed",
                extra=stats
            )
        return False

# ==================== Export ====================

__all__ = [
    "AnthropicClient",
    "get_anthropic_client",
    "reset_anthropic_client",
    "AnthropicClientContext",
]