import logging
from rest_framework import status, generics
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, OpenApiResponse
from django.db import transaction
from sap_service.services import SAPIntegrationService, SAPServiceUnavailableException
from .models import Order, OrderItem
from .serializers import OrderCreateSerializer, OrderDetailSerializer, OrderListSerializer


logger = logging.getLogger('orders')


class OrderListCreateView(generics.ListCreateAPIView):
    """
    ViewSet para listar y crear órdenes
    """
    queryset = Order.objects.all()
    permission_classes = [IsAuthenticated]
    
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return OrderCreateSerializer
        return OrderListSerializer
    
    @extend_schema(
        operation_id='list_orders',
        summary='Listar órdenes de compra',
        description='Obtiene una lista paginada de todas las órdenes de compra',
        responses={200: OrderListSerializer(many=True)},
        tags=['Orders']
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
    
    @extend_schema(
        operation_id='create_order',
        summary='Crear nueva orden de compra',
        description='''
        Crea una nueva orden de compra con los productos especificados.
        
        Funcionalidades incluidas:
        - Validación de proveedor contra SAP
        - Cálculo automático de totales
        - Transacciones atómicas para consistencia de datos
        - Logs detallados de eventos
        - Manejo de errores de SAP
        
        El provider_id debe existir en el sistema SAP.
        ''',
        request=OrderCreateSerializer,
        responses={
            201: OpenApiResponse(
                description='Orden creada exitosamente',
                response=OrderDetailSerializer
            ),
            400: OpenApiResponse(description='Datos de entrada inválidos'),
            422: OpenApiResponse(description='Proveedor no válido o SAP no disponible'),
            500: OpenApiResponse(description='Error interno del servidor')
        },
        tags=['Orders']
    )
    def post(self, request, *args, **kwargs):
        return self.create(request, *args, **kwargs)
    
    def create(self, request, *args, **kwargs):
        """Método de creación personalizado con validación SAP y logging detallado"""
        logger.info(
            "Creating new order",
            extra={
                'event_type': 'order_create_request',
                'user': request.user.username,
                'ip_address': request.META.get('REMOTE_ADDR'),
                'data': request.data
            }
        )
        
        # Primero validar datos de entrada
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            logger.warning(
                f"Order creation failed - invalid data: {serializer.errors}",
                extra={
                    'event_type': 'order_create_validation_error',
                    'user': request.user.username,
                    'errors': serializer.errors
                }
            )
            return Response({
                'success': False,
                'error': 'Invalid data provided',
                'details': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Validar proveedor con SAP
        provider_id = serializer.validated_data.get('provider_id')
        sap_service = SAPIntegrationService()
        
        try:
            logger.info(f"Validating provider {provider_id} with SAP")
            
            is_valid_provider = sap_service.validate_provider(provider_id)
            
            if not is_valid_provider:
                logger.warning(
                    f"Order creation failed - invalid provider: {provider_id}",
                    extra={
                        'event_type': 'order_create_invalid_provider',
                        'user': request.user.username,
                        'provider_id': provider_id
                    }
                )
                return Response({
                    'success': False,
                    'error': f'Provider {provider_id} not found in SAP system',
                    'error_type': 'invalid_provider'
                }, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
            
            logger.info(f"Provider {provider_id} validated successfully")
            
        except SAPServiceUnavailableException as e:
            logger.error(
                f"SAP validation failed for provider {provider_id}: {e}",
                extra={
                    'event_type': 'order_create_sap_unavailable',
                    'user': request.user.username,
                    'provider_id': provider_id,
                    'error': str(e)
                }
            )
            return Response({
                'success': False,
                'error': 'Unable to validate provider due to SAP system unavailability',
                'error_type': 'sap_unavailable',
                'retry_after': 60
            }, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        
        except Exception as e:
            logger.error(
                f"Unexpected error during provider validation: {e}",
                extra={
                    'event_type': 'order_create_validation_unexpected_error',
                    'user': request.user.username,
                    'provider_id': provider_id,
                    'error': str(e)
                },
                exc_info=True
            )
            return Response({
                'success': False,
                'error': 'An unexpected error occurred during validation',
                'error_type': 'validation_error'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        # Crear la orden dentro de una transacción de base de datos
        try:
            with transaction.atomic():
                order = serializer.save()
                
                logger.info(
                    f"Order {order.id} created successfully",
                    extra={
                        'event_type': 'order_create_success',
                        'user': request.user.username,
                        'order_id': order.id,
                        'provider_id': provider_id,
                        'total_amount': float(order.total_amount),
                        'items_count': order.items.count()
                    }
                )
                
                # Retornar información detallada de la orden
                response_serializer = OrderDetailSerializer(order)
                
                return Response({
                    'success': True,
                    'message': 'Order created successfully',
                    'data': response_serializer.data
                }, status=status.HTTP_201_CREATED)
                
        except Exception as e:
            logger.error(
                f"Error creating order: {e}",
                extra={
                    'event_type': 'order_create_database_error',
                    'user': request.user.username,
                    'provider_id': provider_id,
                    'error': str(e)
                },
                exc_info=True
            )
            return Response({
                'success': False,
                'error': 'Failed to create order',
                'error_type': 'database_error'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class OrderDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    ViewSet para obtener, actualizar y eliminar órdenes específicas
    """
    queryset = Order.objects.all()
    serializer_class = OrderDetailSerializer
    permission_classes = [IsAuthenticated]
    
    @extend_schema(
        operation_id='get_order',
        summary='Obtener detalles de una orden',
        description='Obtiene los detalles completos de una orden específica incluyendo todos sus items',
        responses={200: OrderDetailSerializer},
        tags=['Orders']
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


@extend_schema(
    operation_id='get_order_statistics',
    summary='Estadísticas de órdenes',
    description='Obtiene estadísticas generales sobre las órdenes de compra',
    responses={200: OpenApiResponse(description='Estadísticas de órdenes')},
    tags=['Orders', 'Statistics']
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_statistics(request):
    """Obtener estadísticas de órdenes para monitoreo y reportes"""
    try:
        from django.db.models import Count, Sum, Avg
        
        stats = Order.objects.aggregate(
            total_orders=Count('id'),
            total_amount_sum=Sum('total_amount'),
            average_amount=Avg('total_amount')
        )
        
        # Obtener órdenes por estado
        status_stats = Order.objects.values('status').annotate(count=Count('id'))
        
        # Obtener los principales proveedores
        provider_stats = Order.objects.values('provider_id').annotate(
            order_count=Count('id'),
            total_spent=Sum('total_amount')
        ).order_by('-order_count')[:10]
        
        logger.info(
            "Order statistics requested",
            extra={
                'event_type': 'order_statistics_request',
                'user': request.user.username,
                'total_orders': stats['total_orders']
            }
        )
        
        return Response({
            'success': True,
            'data': {
                'totals': stats,
                'by_status': list(status_stats),
                'top_providers': list(provider_stats)
            }
        }, status=status.HTTP_200_OK)
        
    except Exception as e:
        logger.error(
            f"Error generating order statistics: {e}",
            extra={
                'event_type': 'order_statistics_error',
                'user': request.user.username,
                'error': str(e)
            },
            exc_info=True
        )
        return Response({
            'success': False,
            'error': 'Failed to generate statistics'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
