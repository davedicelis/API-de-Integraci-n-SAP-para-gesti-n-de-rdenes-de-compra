from rest_framework import serializers
from .models import Order, OrderItem


class OrderItemSerializer(serializers.ModelSerializer):
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    
    class Meta:
        model = OrderItem
        fields = ['id', 'product_name', 'quantity', 'price', 'subtotal']
    
    def validate_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError("Quantity must be greater than 0")
        return value
    
    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError("Price must be greater than 0")
        return value


class OrderCreateSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True)
    total_amount = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    
    class Meta:
        model = Order
        fields = ['id', 'provider_id', 'order_date', 'items', 'total_amount', 'status']
        read_only_fields = ['id', 'order_date', 'total_amount', 'status']
    
    def validate_provider_id(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError("Provider ID cannot be empty")
        return value.strip()
    
    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError("Order must have at least one item")
        
        if len(value) > 50:
            raise serializers.ValidationError("Order cannot have more than 50 items")
        
        # Validar que los nombres de productos no estén duplicados
        product_names = [item['product_name'] for item in value]
        if len(product_names) != len(set(product_names)):
            raise serializers.ValidationError("Duplicate products are not allowed in the same order")
        
        return value
    
    def create(self, validated_data):
        items_data = validated_data.pop('items')
        order = Order.objects.create(**validated_data)
        
        for item_data in items_data:
            OrderItem.objects.create(order=order, **item_data)
        
        order.calculate_total()
        return order


class OrderListSerializer(serializers.ModelSerializer):
    items_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Order
        fields = ['id', 'provider_id', 'order_date', 'status', 'total_amount', 'items_count']
    
    def get_items_count(self, obj):
        return obj.items.count()


class OrderDetailSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    
    class Meta:
        model = Order
        fields = ['id', 'provider_id', 'order_date', 'status', 'total_amount', 'items', 'created_at', 'updated_at']