from django.contrib import admin
from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('subtotal',)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'provider_id', 'order_date', 'status', 'total_amount', 'items_count']
    list_filter = ['status', 'provider_id', 'order_date']
    search_fields = ['provider_id', 'id']
    readonly_fields = ['total_amount', 'order_date', 'created_at', 'updated_at']
    inlines = [OrderItemInline]
    
    def items_count(self, obj):
        return obj.items.count()
    items_count.short_description = 'Items'


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ['id', 'order', 'product_name', 'quantity', 'price', 'subtotal']
    list_filter = ['order__provider_id', 'product_name']
    search_fields = ['product_name', 'order__id']
    readonly_fields = ['subtotal']
