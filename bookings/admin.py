# bookings/admin.py
from django.contrib import admin
from .models import Flight, Seat, Booking, BookingStateHistory, Payment, Refund, Airport

@admin.register(Airport)
class AirportAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'city', 'country']
    list_filter = ['country', 'city']
    search_fields = ['code', 'name', 'city']


@admin.register(Flight)
class FlightAdmin(admin.ModelAdmin):
    list_display = ['flight_number', 'origin', 'destination', 'departure_time', 'total_seats', 'available_seats', 'economy_price', 'business_price', 'first_class_price']
    list_filter = ['origin__city', 'destination__city', 'departure_time']
    search_fields = ['flight_number', 'origin__code', 'destination__code', 'origin__city', 'destination__city']
    date_hierarchy = 'departure_time'
    raw_id_fields = ['origin', 'destination']


@admin.register(Seat)
class SeatAdmin(admin.ModelAdmin):
    list_display = ['seat_number', 'flight', 'seat_class', 'is_available',]
    list_filter = ['seat_class', 'flight']
    search_fields = ['seat_number', 'flight__flight_number']


class BookingStateHistoryInline(admin.TabularInline):
    model = BookingStateHistory
    extra = 0
    readonly_fields = ['from_status', 'to_status', 'timestamp', 'notes']
    can_delete = False


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    readonly_fields = ['transaction_id', 'status', 'created_at', 'completed_at']


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ['booking_reference', 'passenger_name', 'flight', 'seat', 'status', 'amount', 'created_at', 'seat_hold_expires_at']
    list_filter = ['status', 'created_at', 'flight__departure_time']
    search_fields = ['booking_reference', 'passenger_name', 'passenger_email']
    readonly_fields = ['booking_reference', 'created_at', 'updated_at', 'seat_held_at', 'seat_hold_expires_at', 'confirmed_at', 'cancelled_at', 'refunded_at']
    inlines = [BookingStateHistoryInline, PaymentInline]
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Booking Information', {
            'fields': ('booking_reference', 'flight', 'seat', 'status', 'amount')
        }),
        ('Passenger Information', {
            'fields': ('passenger_name', 'passenger_email', 'passenger_phone')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'seat_held_at', 'seat_hold_expires_at', 'confirmed_at', 'cancelled_at', 'refunded_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['transaction_id', 'booking', 'amount', 'payment_method', 'status', 'created_at']
    list_filter = ['status', 'payment_method', 'created_at']
    search_fields = ['transaction_id', 'booking__booking_reference']
    readonly_fields = ['transaction_id', 'created_at', 'completed_at']


@admin.register(Refund)
class RefundAdmin(admin.ModelAdmin):
    list_display = ['refund_reference', 'booking', 'amount', 'status', 'created_at', 'processed_at']
    list_filter = ['status', 'created_at']
    search_fields = ['refund_reference', 'booking__booking_reference']
    readonly_fields = ['refund_reference', 'created_at', 'processed_at']