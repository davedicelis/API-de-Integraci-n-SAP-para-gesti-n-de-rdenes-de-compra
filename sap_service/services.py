import json
import logging
import random
import time
from typing import List, Dict, Any, Optional
from pathlib import Path
from django.conf import settings
import pybreaker
from django.core.cache import cache


logger = logging.getLogger('sap_service')


class SAPConnectionException(Exception):
    """Excepción personalizada para fallos de conexión con SAP"""
    pass


class SAPServiceUnavailableException(Exception):
    """Excepción personalizada para servicio SAP no disponible"""
    pass


# Configuración del Circuit Breaker
sap_circuit_breaker = pybreaker.CircuitBreaker(
    fail_max=settings.SAP_INTEGRATION['CIRCUIT_BREAKER_FAILURE_THRESHOLD'],
    reset_timeout=settings.SAP_INTEGRATION['CIRCUIT_BREAKER_RECOVERY_TIMEOUT'],
    exclude=[SAPConnectionException]  # No contar excepciones de conexión para el circuit breaker
)


class SAPIntegrationService:
    """
    Clase de servicio para integración con SAP que incluye patrón circuit breaker,
    lógica de reintentos y simulación de fallos.
    """
    
    def __init__(self):
        self.providers_file_path = Path(__file__).parent / 'mock_data' / 'providers.json'
        self.failure_rate = settings.SAP_INTEGRATION['MOCK_SAP_FAILURE_RATE']
        self.max_retries = settings.SAP_INTEGRATION['MAX_RETRY_ATTEMPTS']
        self.retry_delay = settings.SAP_INTEGRATION['RETRY_DELAY']
    
    def _simulate_sap_failure(self) -> bool:
        """
        Simula fallos del sistema SAP basado en la tasa de fallo configurada.
        Retorna True si se debe simular un fallo.
        """
        return random.random() < self.failure_rate
    
    def _load_providers_from_file(self) -> List[Dict[str, Any]]:
        """Carga datos de proveedores desde archivo JSON"""
        try:
            with open(self.providers_file_path, 'r', encoding='utf-8') as file:
                providers_data = json.load(file)
                logger.info(f"Se cargaron exitosamente {len(providers_data)} proveedores del archivo")
                return providers_data
        except FileNotFoundError:
            logger.error(f"Archivo de proveedores no encontrado: {self.providers_file_path}")
            raise SAPConnectionException("Archivo de datos de proveedores no encontrado")
        except json.JSONDecodeError as e:
            logger.error(f"Error parseando JSON de proveedores: {e}")
            raise SAPConnectionException("Formato de datos de proveedores inválido")
        except Exception as e:
            logger.error(f"Error inesperado cargando proveedores: {e}")
            raise SAPConnectionException(f"Error cargando datos de proveedores: {str(e)}")
    
    @sap_circuit_breaker
    def _fetch_providers_from_sap(self) -> List[Dict[str, Any]]:
        """
        Simula la obtención de proveedores del sistema SAP.
        Este método está protegido por circuit breaker.
        """
        # Simular latencia de red
        time.sleep(0.1 + random.uniform(0, 0.3))
        
        # Simular fallo del sistema SAP
        if self._simulate_sap_failure():
            error_msg = "SAP system temporarily unavailable - simulated failure"
            logger.warning(error_msg)
            raise SAPServiceUnavailableException(error_msg)
        
        # Cargar y retornar datos de proveedores
        providers = self._load_providers_from_file()
        
        # Filtrar solo proveedores activos (simulación de lógica de negocio)
        active_providers = [p for p in providers if p.get('status') == 'active']
        
        logger.info(f"Se obtuvieron exitosamente {len(active_providers)} proveedores activos de SAP")
        return active_providers
    
    def get_providers_with_retry(self) -> List[Dict[str, Any]]:
        """
        Obtiene proveedores con lógica de reintentos y caché.
        Implementa backoff exponencial para los reintentos.
        """
        # Primero intentar obtener del caché
        cache_key = 'sap_providers'
        cached_providers = cache.get(cache_key)
        
        if cached_providers:
            logger.info("Retornando datos de proveedores en caché")
            return cached_providers
        
        last_exception = None
        
        for attempt in range(self.max_retries + 1):
            try:
                logger.info(f"Intentando obtener proveedores de SAP (intento {attempt + 1}/{self.max_retries + 1})")
                
                providers = self._fetch_providers_from_sap()
                
                # Cachear resultado exitoso por 5 minutos
                cache.set(cache_key, providers, timeout=300)
                
                # Registrar obtención exitosa con detalles del evento
                logger.info(
                    f"Proveedores obtenidos exitosamente de SAP en intento {attempt + 1}",
                    extra={
                        'event_type': 'sap_providers_fetch_success',
                        'attempt': attempt + 1,
                        'providers_count': len(providers)
                    }
                )
                
                return providers
                
            except pybreaker.CircuitBreakerOpenException:
                error_msg = "Circuit breaker está abierto - servicio SAP temporalmente no disponible"
                logger.error(error_msg, extra={'event_type': 'circuit_breaker_open'})
                
                # Retornar datos en caché si están disponibles, incluso si expiraron
                stale_cache = cache.get(cache_key, version=1)  # Intentar obtener caché incluso expirado
                if stale_cache:
                    logger.warning("Retornando datos en caché obsoletos debido al circuit breaker")
                    return stale_cache
                
                raise SAPServiceUnavailableException(error_msg)
                
            except (SAPServiceUnavailableException, SAPConnectionException) as e:
                last_exception = e
                
                logger.warning(
                    f"Intento {attempt + 1} de obtener datos de SAP falló: {str(e)}",
                    extra={
                        'event_type': 'sap_providers_fetch_failure',
                        'attempt': attempt + 1,
                        'error': str(e)
                    }
                )
                
                # Si este no es el último intento, esperar antes de reintentar
                if attempt < self.max_retries:
                    # Backoff exponencial con jitter
                    delay = self.retry_delay * (2 ** attempt) + random.uniform(0, 1)
                    logger.info(f"Reintentando en {delay:.2f} segundos...")
                    time.sleep(delay)
                else:
                    logger.error(f"Todos los {self.max_retries + 1} intentos fallaron")
            
            except Exception as e:
                logger.error(f"Error inesperado durante obtención de SAP: {e}")
                last_exception = SAPConnectionException(f"Error inesperado: {str(e)}")
                break
        
        # Si llegamos aquí, todos los reintentos fallaron
        # Intentar retornar datos en caché como último recurso
        fallback_cache = cache.get(cache_key)
        if fallback_cache:
            logger.warning("Todos los reintentos fallaron, retornando datos de caché de respaldo")
            return fallback_cache
        
        # No hay caché disponible, lanzar la última excepción
        if last_exception:
            raise last_exception
        else:
            raise SAPServiceUnavailableException("Servicio SAP no disponible después de todos los intentos de reintento")
    
    def validate_provider(self, provider_id: str) -> bool:
        """
        Valida si un provider_id existe en el sistema SAP.
        Usa datos en caché para evitar llamadas innecesarias a SAP.
        """
        try:
            providers = self.get_providers_with_retry()
            provider_ids = [p['provider_id'] for p in providers]
            is_valid = provider_id in provider_ids
            
            logger.info(
                f"Validación de proveedor para {provider_id}: {'válido' if is_valid else 'inválido'}",
                extra={
                    'event_type': 'provider_validation',
                    'provider_id': provider_id,
                    'is_valid': is_valid
                }
            )
            
            return is_valid
            
        except Exception as e:
            logger.error(f"Error validando proveedor {provider_id}: {e}")
            # En caso de no disponibilidad de SAP, podríamos:
            # 1. Asumir que el proveedor es válido (enfoque optimista)
            # 2. Asumir que el proveedor es inválido (enfoque pesimista)
            # 3. Retornar None y dejar que el llamador decida
            # Aquí elegimos enfoque optimista con logging
            logger.warning(f"Asumiendo que proveedor {provider_id} es válido debido a no disponibilidad de SAP")
            return True
    
    def get_provider_details(self, provider_id: str) -> Optional[Dict[str, Any]]:
        """Obtiene información detallada para un proveedor específico"""
        try:
            providers = self.get_providers_with_retry()
            provider = next((p for p in providers if p['provider_id'] == provider_id), None)
            
            if provider:
                logger.info(f"Encontrados detalles del proveedor para {provider_id}")
            else:
                logger.warning(f"Proveedor {provider_id} no encontrado")
            
            return provider
            
        except Exception as e:
            logger.error(f"Error obteniendo detalles del proveedor para {provider_id}: {e}")
            return None
    
    def get_circuit_breaker_status(self) -> Dict[str, Any]:
        """Obtiene el estado actual del circuit breaker para monitoreo"""
        return {
            'state': sap_circuit_breaker.current_state,
            'failure_count': sap_circuit_breaker.fail_counter,
            'failure_threshold': sap_circuit_breaker.fail_max,
            'recovery_timeout': sap_circuit_breaker.reset_timeout,
            'last_failure_time': getattr(sap_circuit_breaker, '_last_failure_time', None)
        }