import logging
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, OpenApiResponse
from .services import SAPIntegrationService, SAPServiceUnavailableException, SAPConnectionException


logger = logging.getLogger('sap_service')


@extend_schema(
    operation_id='get_sap_providers',
    summary='Obtener lista de proveedores desde SAP',
    description='''
    Obtiene la lista de proveedores activos desde el sistema SAP.
    
    Este endpoint incluye:
    - Manejo de fallos de SAP con circuit breaker
    - Sistema de reintentos con backoff exponencial  
    - Cache para mejorar rendimiento
    - Logs detallados de todas las operaciones
    
    En caso de que SAP esté temporalmente unavailable, 
    el sistema intentará devolver datos en cache como fallback.
    ''',
    responses={
        200: OpenApiResponse(
            description='Lista de proveedores obtenida exitosamente',
            response={
                'type': 'object',
                'properties': {
                    'success': {'type': 'boolean'},
                    'data': {
                        'type': 'array',
                        'items': {
                            'type': 'object',
                            'properties': {
                                'provider_id': {'type': 'string'},
                                'name': {'type': 'string'},
                                'country': {'type': 'string'},
                                'contact_email': {'type': 'string'},
                                'phone': {'type': 'string'},
                                'address': {'type': 'string'},
                                'status': {'type': 'string'}
                            }
                        }
                    },
                    'cached': {'type': 'boolean'},
                    'circuit_breaker_status': {'type': 'string'}
                }
            }
        ),
        503: OpenApiResponse(
            description='Servicio SAP no disponible',
            response={
                'type': 'object',
                'properties': {
                    'success': {'type': 'boolean'},
                    'error': {'type': 'string'},
                    'error_type': {'type': 'string'},
                    'retry_after': {'type': 'integer'}
                }
            }
        ),
        500: OpenApiResponse(description='Error interno del servidor')
    },
    tags=['SAP Integration']
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_providers(request):
    """
    Endpoint para obtener la lista de proveedores desde SAP
    con manejo robusto de errores y patrón circuit breaker.
    """
    sap_service = SAPIntegrationService()
    
    try:
        logger.info(
            "Fetching providers from SAP",
            extra={
                'event_type': 'sap_providers_request',
                'user': request.user.username if request.user.is_authenticated else 'anonymous',
                'ip_address': request.META.get('REMOTE_ADDR')
            }
        )
        
        # Obtener proveedores con lógica de reintentos
        providers = sap_service.get_providers_with_retry()
        
        # Obtener estado del circuit breaker para monitoreo
        cb_status = sap_service.get_circuit_breaker_status()
        
        response_data = {
            'success': True,
            'data': providers,
            'count': len(providers),
            'cached': False,  # This would need cache hit tracking for accuracy
            'circuit_breaker_status': cb_status['state'],
            'timestamp': logger.handlers[0].formatter.formatTime(logger.makeRecord(
                'sap_service', logging.INFO, '', 0, '', (), None
            )) if logger.handlers else None
        }
        
        logger.info(
            f"Successfully returned {len(providers)} providers to client",
            extra={
                'event_type': 'sap_providers_response_success',
                'providers_count': len(providers),
                'user': request.user.username
            }
        )
        
        return Response(response_data, status=status.HTTP_200_OK)
        
    except SAPServiceUnavailableException as e:
        error_msg = str(e)
        logger.error(
            f"SAP service unavailable: {error_msg}",
            extra={
                'event_type': 'sap_service_unavailable',
                'error': error_msg,
                'user': request.user.username
            }
        )
        
        response_data = {
            'success': False,
            'error': error_msg,
            'error_type': 'service_unavailable',
            'retry_after': 30,  # Suggest retry after 30 seconds
            'circuit_breaker_status': sap_service.get_circuit_breaker_status()['state']
        }
        
        return Response(response_data, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        
    except SAPConnectionException as e:
        error_msg = str(e)
        logger.error(
            f"SAP connection error: {error_msg}",
            extra={
                'event_type': 'sap_connection_error',
                'error': error_msg,
                'user': request.user.username
            }
        )
        
        response_data = {
            'success': False,
            'error': 'Connection to SAP system failed',
            'error_type': 'connection_error',
            'retry_after': 60
        }
        
        return Response(response_data, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        
    except Exception as e:
        error_msg = f"Unexpected error: {str(e)}"
        logger.error(
            f"Unexpected error in get_providers: {error_msg}",
            extra={
                'event_type': 'unexpected_error',
                'error': error_msg,
                'user': request.user.username
            },
            exc_info=True
        )
        
        response_data = {
            'success': False,
            'error': 'An unexpected error occurred',
            'error_type': 'internal_error'
        }
        
        return Response(response_data, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@extend_schema(
    operation_id='get_circuit_breaker_status',
    summary='Estado del Circuit Breaker',
    description='Obtiene el estado actual del circuit breaker para monitoreo',
    responses={200: OpenApiResponse(description='Estado del circuit breaker')},
    tags=['SAP Integration', 'Monitoring']
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def circuit_breaker_status(request):
    """Endpoint para monitorear el estado del circuit breaker"""
    sap_service = SAPIntegrationService()
    cb_status = sap_service.get_circuit_breaker_status()
    
    return Response({
        'success': True,
        'circuit_breaker': cb_status
    }, status=status.HTTP_200_OK)
