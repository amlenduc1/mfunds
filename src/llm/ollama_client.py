"""
Ollama client for LLM integration
"""
import requests
from typing import List, Dict, Optional, Generator
import json
from loguru import logger
import config


class OllamaClient:
    """Client for Ollama API"""
    
    def __init__(
        self,
        base_url: str = None,
        model: str = None
    ):
        self.base_url = base_url or config.OLLAMA_URL
        self.model = model or config.OLLAMA_MODEL
        self.session = requests.Session()
    
    def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: float = None,
        max_tokens: int = None,
        stream: bool = False
    ) -> str:
        """
        Generate text completion from Ollama
        
        Args:
            prompt: User prompt
            system: System prompt
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            stream: Whether to stream the response
        
        Returns:
            Generated text
        """
        try:
            endpoint = f"{self.base_url}/api/generate"
            
            payload = {
                "model": self.model,
                "prompt": prompt,
                "stream": stream,
                "options": {
                    "temperature": temperature or config.OLLAMA_TEMPERATURE,
                    "num_predict": max_tokens or config.OLLAMA_MAX_TOKENS
                }
            }
            
            if system:
                payload["system"] = system
            
            response = self.session.post(
                endpoint,
                json=payload,
                timeout=config.OLLAMA_TIMEOUT
            )
            
            response.raise_for_status()
            
            if stream:
                return self._handle_stream(response)
            else:
                result = response.json()
                return {'response': result.get("response", ""), 'success': True}
        
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 404:
                logger.error(f"Ollama endpoint not found: {e}")
                return {
                    'error': 'Ollama endpoint not found',
                    'message': 'Please ensure Ollama is running and the model is pulled.',
                    'success': False
                }
            else:
                logger.error(f"HTTP error: {e}")
                return {
                    'error': f'HTTP Error {e.response.status_code}',
                    'message': str(e),
                    'success': False
                }
        except requests.exceptions.ConnectionError as e:
            logger.error(f"Connection error: {e}")
            return {
                'error': 'Cannot connect to Ollama',
                'message': f'Cannot connect to Ollama at {self.base_url}. Please ensure Ollama is running.',
                'success': False
            }
        except requests.exceptions.Timeout as e:
            logger.error(f"Timeout error: {e}")
            return {
                'error': 'Request timeout',
                'message': f'Request took longer than {config.OLLAMA_TIMEOUT}s. Try reducing data size or increasing timeout.',
                'success': False
            }
        except Exception as e:
            logger.error(f"Error generating from Ollama: {e}")
            return {
                'error': 'Unexpected error',
                'message': str(e),
                'success': False
            }
    
    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = None,
        stream: bool = False
    ) -> str:
        """
        Chat completion with conversation history
        
        Args:
            messages: List of messages [{"role": "user", "content": "..."}]
            temperature: Sampling temperature
            stream: Whether to stream response
        
        Returns:
            Assistant response
        """
        try:
            endpoint = f"{self.base_url}/api/chat"
            
            payload = {
                "model": self.model,
                "messages": messages,
                "stream": stream,
                "options": {
                    "temperature": temperature or config.OLLAMA_TEMPERATURE
                }
            }
            
            response = self.session.post(
                endpoint,
                json=payload,
                timeout=config.OLLAMA_TIMEOUT
            )
            
            response.raise_for_status()
            
            if stream:
                return self._handle_stream(response)
            else:
                result = response.json()
                return result.get("message", {}).get("content", "")
        
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 404:
                logger.error(f"Ollama endpoint not found: {e}")
                return (
                    "❌ **Ollama Service Error**\n\n"
                    "The AI service is not accessible. Please ensure:\n"
                    "1. Ollama is installed and running\n"
                    "2. The model is pulled: `ollama pull llama3.1:8b`\n"
                    "3. Ollama is accessible at: " + self.base_url + "\n\n"
                    "Visit https://ollama.ai for installation instructions."
                )
            else:
                logger.error(f"HTTP error in chat: {e}")
                return f"❌ HTTP Error {e.response.status_code}: {str(e)}"
        except requests.exceptions.ConnectionError as e:
            logger.error(f"Connection error: {e}")
            return (
                "❌ **Cannot Connect to Ollama**\n\n"
                "Please start Ollama service:\n"
                "- Windows: Start Ollama from Start Menu or run `ollama serve`\n"
                "- If using Docker: Ensure `host.docker.internal` is accessible\n\n"
                f"Trying to connect to: {self.base_url}"
            )
        except requests.exceptions.Timeout as e:
            logger.error(f"Timeout error: {e}")
            return "❌ Request timed out. The model might be slow or not responding."
        except Exception as e:
            logger.error(f"Error in chat: {e}")
            return f"❌ Unexpected error: {str(e)}"
    
    def chat_stream(
        self,
        messages: List[Dict[str, str]],
        temperature: float = None
    ) -> Generator[str, None, None]:
        """
        Stream chat responses token by token
        
        Args:
            messages: List of messages
            temperature: Sampling temperature
        
        Yields:
            Text chunks
        """
        try:
            endpoint = f"{self.base_url}/api/chat"
            
            payload = {
                "model": self.model,
                "messages": messages,
                "stream": True,
                "options": {
                    "temperature": temperature or config.OLLAMA_TEMPERATURE
                }
            }
            
            response = self.session.post(
                endpoint,
                json=payload,
                timeout=config.OLLAMA_TIMEOUT,
                stream=True
            )
            
            response.raise_for_status()
            
            for line in response.iter_lines():
                if line:
                    try:
                        chunk = json.loads(line)
                        if "message" in chunk:
                            content = chunk["message"].get("content", "")
                            if content:
                                yield content
                    except json.JSONDecodeError:
                        continue
        
        except Exception as e:
            logger.error(f"Error in chat stream: {e}")
            yield f"Error: {str(e)}"
    
    def _handle_stream(self, response) -> str:
        """Handle streaming response"""
        full_response = []
        
        for line in response.iter_lines():
            if line:
                try:
                    chunk = json.loads(line)
                    text = chunk.get("response", "")
                    full_response.append(text)
                except json.JSONDecodeError:
                    continue
        
        return "".join(full_response)
    
    def list_models(self) -> List[str]:
        """Get list of available models"""
        try:
            endpoint = f"{self.base_url}/api/tags"
            response = self.session.get(endpoint, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            models = [m["name"] for m in data.get("models", [])]
            return models
        
        except Exception as e:
            logger.error(f"Error listing models: {e}")
            return []
    
    def is_available(self) -> bool:
        """Check if Ollama is available and the model exists"""
        try:
            # First check if service is reachable
            endpoint = f"{self.base_url}/api/tags"
            response = self.session.get(endpoint, timeout=5)
            response.raise_for_status()
            
            # Check if our model exists
            data = response.json()
            models = [m["name"] for m in data.get("models", [])]
            
            if not models:
                logger.warning("Ollama is running but no models are installed")
                return False
                
            # Check if our specific model is available
            model_available = any(self.model in model for model in models)
            if not model_available:
                logger.warning(f"Model {self.model} not found. Available: {models}")
            
            return model_available
            
        except requests.exceptions.ConnectionError:
            logger.error(f"Cannot connect to Ollama at {self.base_url}")
            return False
        except Exception as e:
            logger.error(f"Error checking Ollama availability: {e}")
            return False
    
    def check_model_exists(self, model_name: str = None) -> bool:
        """Check if a specific model exists"""
        model_name = model_name or self.model
        models = self.list_models()
        return model_name in models


def get_ollama_client() -> OllamaClient:
    """Get an instance of OllamaClient"""
    return OllamaClient()


if __name__ == "__main__":
    # Test Ollama connection
    client = get_ollama_client()
    
    if client.is_available():
        print("✅ Ollama is available")
        print(f"Available models: {client.list_models()}")
        
        # Test generation
        response = client.generate(
            prompt="What is a mutual fund? Explain in one sentence.",
            temperature=0.7
        )
        print(f"\nTest response: {response}")
    else:
        print("❌ Ollama is not available. Make sure Ollama is running.")
