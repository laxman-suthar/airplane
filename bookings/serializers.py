# bookings/serializers.py
from rest_framework import serializers
from .models import Flight, Seat, Booking, Payment, Refund, BookingState, Airport


class AirportSerializer(serializers.ModelSerializer):
    class Meta:
        model = Airport
        fields = ['id', 'code', 'name', 'city', 'country']


class FlightSerializer(serializers.ModelSerializer):
    origin = AirportSerializer(read_only=True)
    destination = AirportSerializer(read_only=True)
    available_seats = serializers.IntegerField(read_only=True)
    duration_minutes = serializers.SerializerMethodField()
    
    class Meta:
        model = Flight
        fields = [
            'id', 'flight_number', 'origin', 'destination',
            'departure_time', 'arrival_time', 'duration_minutes',
            'total_seats', 'available_seats', 
            'economy_price', 'business_price', 'first_class_price',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']
    
    def get_duration_minutes(self, obj):
        """Calculate flight duration in minutes"""
        duration = obj.arrival_time - obj.departure_time
        return int(duration.total_seconds() / 60)


class FlightSearchSerializer(serializers.Serializer):
    """Serializer for flight search parameters"""
    origin_code = serializers.CharField(required=True, max_length=3, help_text="Airport code (e.g., BOM)")
    destination_code = serializers.CharField(required=True, max_length=3, help_text="Airport code (e.g., DEL)")
    departure_date = serializers.DateField(required=True)
    passengers = serializers.IntegerField(default=1, min_value=1, max_value=9)
    seat_class = serializers.ChoiceField(
        choices=['ECONOMY', 'BUSINESS', 'FIRST'],
        required=True,
        help_text="Seat class required for pricing"
    )
    
    def validate_departure_date(self, value):
        """Ensure departure date is not in the past"""
        from django.utils import timezone
        if value < timezone.now().date():
            raise serializers.ValidationError("Departure date cannot be in the past")
        return value
    
    def validate_origin_code(self, value):
        """Validate origin airport code exists"""
        try:
            Airport.objects.get(code=value.upper())
        except Airport.DoesNotExist:
            raise serializers.ValidationError(f"Airport code '{value}' not found")
        return value.upper()
    
    def validate_destination_code(self, value):
        """Validate destination airport code exists"""
        try:
            Airport.objects.get(code=value.upper())
        except Airport.DoesNotExist:
            raise serializers.ValidationError(f"Airport code '{value}' not found")
        return value.upper()
    
    def validate(self, data):
        """Validate that origin and destination are different"""
        if data['origin_code'] == data['destination_code']:
            raise serializers.ValidationError(
                "Origin and destination must be different"
            )
        return data


class FlightSearchResultSerializer(serializers.Serializer):
    """Serializer for flight search results with class-specific info"""
    id = serializers.IntegerField()
    flight_number = serializers.CharField()
    origin = AirportSerializer()
    destination = AirportSerializer()
    departure_time = serializers.DateTimeField()
    arrival_time = serializers.DateTimeField()
    duration_minutes = serializers.IntegerField()
    
    # Class-specific fields
    seat_class = serializers.CharField()
    price_per_seat = serializers.DecimalField(max_digits=10, decimal_places=2)
    available_seats = serializers.IntegerField()
    total_class_seats = serializers.IntegerField()


class SeatSerializer(serializers.ModelSerializer):
    is_available = serializers.SerializerMethodField()
    
    class Meta:
        model = Seat
        fields = ['id', 'seat_number', 'seat_class', 'is_available']
    
    def get_is_available(self, obj):
        return obj.is_available()


class BookingListSerializer(serializers.ModelSerializer):
    flight_number = serializers.CharField(source='flight.flight_number', read_only=True)
    seat_number = serializers.CharField(source='seat.seat_number', read_only=True)
    
    class Meta:
        model = Booking
        fields = [
            'id', 'booking_reference', 'flight_number', 'seat_number',
            'passenger_name', 'status', 'amount', 'created_at',
            'seat_hold_expires_at'
        ]


class BookingDetailSerializer(serializers.ModelSerializer):
    flight = FlightSerializer(read_only=True)
    seat = SeatSerializer(read_only=True)
    
    class Meta:
        model = Booking
        fields = [
            'id', 'booking_reference', 'flight', 'seat',
            'passenger_name', 'passenger_email', 'passenger_phone',
            'status', 'amount', 'created_at', 'updated_at',
            'seat_held_at', 'seat_hold_expires_at',
            'confirmed_at', 'cancelled_at', 'refunded_at'
        ]


class BookingCreateSerializer(serializers.Serializer):
    flight_id = serializers.IntegerField()
    seat_id = serializers.IntegerField()
    passenger_name = serializers.CharField(max_length=200)
    passenger_email = serializers.EmailField()
    passenger_phone = serializers.CharField(max_length=20)
    
    def validate_flight_id(self, value):
        try:
            flight = Flight.objects.get(id=value)
            if flight.departure_time < serializers.DateTimeField().to_internal_value(
                serializers.DateTimeField().to_representation(flight.departure_time)
            ):
                # Check if flight is in the past
                from django.utils import timezone
                if flight.departure_time < timezone.now():
                    raise serializers.ValidationError("Cannot book a flight in the past")
        except Flight.DoesNotExist:
            raise serializers.ValidationError("Flight does not exist")
        return value
    
    def validate(self, data):
        # Validate seat belongs to flight
        try:
            seat = Seat.objects.get(id=data['seat_id'], flight_id=data['flight_id'])
        except Seat.DoesNotExist:
            raise serializers.ValidationError("Seat does not belong to this flight")
        
        # Check if seat is available
        if not seat.is_available():
            raise serializers.ValidationError("Seat is not available")
        
        return data


class AvailableSeatsSerializer(serializers.Serializer):
    """Serializer for available seats filtered by class"""
    seat_class = serializers.ChoiceField(
        choices=['ECONOMY', 'BUSINESS', 'FIRST'],
        required=True
    )
    
    
class SeatWithPriceSerializer(serializers.ModelSerializer):
    """Seat serializer with price information"""
    is_available = serializers.SerializerMethodField()
    price = serializers.SerializerMethodField()
    
    class Meta:
        model = Seat
        fields = ['id', 'seat_number', 'seat_class', 'is_available', 'price']
    
    def get_is_available(self, obj):
        return obj.is_available()
    
    def get_price(self, obj):
        return obj.flight.get_price_for_class(obj.seat_class)


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            'id', 'amount', 'payment_method', 'transaction_id',
            'status', 'created_at', 'completed_at'
        ]
        read_only_fields = ['transaction_id', 'status', 'created_at', 'completed_at']


class PaymentProcessSerializer(serializers.Serializer):
    booking_reference = serializers.CharField()
    payment_method = serializers.ChoiceField(choices=[
        'CREDIT_CARD', 'DEBIT_CARD', 'UPI', 'NET_BANKING'
    ])
    # Mock payment details
    card_number = serializers.CharField(required=False, allow_blank=True)
    simulate_failure = serializers.BooleanField(default=False, required=False)


class RefundSerializer(serializers.ModelSerializer):
    booking_reference = serializers.CharField(source='booking.booking_reference', read_only=True)
    
    class Meta:
        model = Refund
        fields = [
            'id', 'booking_reference', 'amount', 'status',
            'refund_reference', 'created_at', 'processed_at'
        ]
        read_only_fields = ['refund_reference', 'created_at', 'processed_at']


class CancelBookingSerializer(serializers.Serializer):
    booking_reference = serializers.CharField()
    reason = serializers.CharField(required=False, allow_blank=True)