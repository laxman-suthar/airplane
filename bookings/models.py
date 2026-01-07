# bookings/models.py
from django.db import models, transaction
from django.core.exceptions import ValidationError
from django.utils import timezone
from datetime import timedelta

class BookingState:
    """Booking state constants"""
    INITIATED = 'INITIATED'
    SEAT_HELD = 'SEAT_HELD'
    PAYMENT_PENDING = 'PAYMENT_PENDING'
    CONFIRMED = 'CONFIRMED'
    CANCELLED = 'CANCELLED'
    EXPIRED = 'EXPIRED'
    REFUNDED = 'REFUNDED'
    
    CHOICES = [
        (INITIATED, 'Initiated'),
        (SEAT_HELD, 'Seat Held'),
        (PAYMENT_PENDING, 'Payment Pending'),
        (CONFIRMED, 'Confirmed'),
        (CANCELLED, 'Cancelled'),
        (EXPIRED, 'Expired'),
        (REFUNDED, 'Refunded'),
    ]
    
    # Define valid state transitions
    TRANSITIONS = {
        INITIATED: [SEAT_HELD],
        SEAT_HELD: [PAYMENT_PENDING, EXPIRED],
        PAYMENT_PENDING: [CONFIRMED, SEAT_HELD],
        CONFIRMED: [CANCELLED],
        CANCELLED: [REFUNDED],
        EXPIRED: [],
        REFUNDED: [],
    }


class Airport(models.Model):
    """Airport model"""
    code = models.CharField(max_length=3, unique=True, help_text="IATA airport code (e.g., BOM, DEL)")
    name = models.CharField(max_length=200)
    city = models.CharField(max_length=100)
    country = models.CharField(max_length=100)
    timezone = models.CharField(max_length=50, default='UTC')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['city', 'name']
    
    def __str__(self):
        return f"{self.code} - {self.name}, {self.city}"


class Flight(models.Model):
    """Flight model"""
    flight_number = models.CharField(max_length=10, unique=True)
    origin = models.ForeignKey(Airport, on_delete=models.PROTECT, related_name='departing_flights')
    destination = models.ForeignKey(Airport, on_delete=models.PROTECT, related_name='arriving_flights')
    departure_time = models.DateTimeField()
    arrival_time = models.DateTimeField()
    total_seats = models.PositiveIntegerField()
    
    # Pricing per seat class
    economy_price = models.DecimalField(max_digits=10, decimal_places=2, default=5000.00)
    business_price = models.DecimalField(max_digits=10, decimal_places=2, default=15000.00)
    first_class_price = models.DecimalField(max_digits=10, decimal_places=2, default=25000.00)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['departure_time']
    
    def __str__(self):
        return f"{self.flight_number} - {self.origin.code} to {self.destination.code}"
    
    def get_price_for_class(self, seat_class):
        """Get price for specific seat class"""
        prices = {
            'ECONOMY': self.economy_price,
            'BUSINESS': self.business_price,
            'FIRST': self.first_class_price
        }
        return prices.get(seat_class, self.economy_price)
    
    @property
    def available_seats(self):
        """Get count of available seats"""
        booked = Booking.objects.filter(
            flight=self,
            status__in=[BookingState.SEAT_HELD, BookingState.PAYMENT_PENDING, BookingState.CONFIRMED]
        ).count()
        return self.total_seats - booked
    
    def available_seats_by_class(self, seat_class):
        """Get count of available seats for specific class"""
        total_class_seats = Seat.objects.filter(
            flight=self,
            seat_class=seat_class
        ).count()
        
        booked_class_seats = Booking.objects.filter(
            flight=self,
            seat__seat_class=seat_class,
            status__in=[BookingState.SEAT_HELD, BookingState.PAYMENT_PENDING, BookingState.CONFIRMED]
        ).count()
        
        return total_class_seats - booked_class_seats


class Seat(models.Model):
    """Seat model"""
    flight = models.ForeignKey(Flight, on_delete=models.CASCADE, related_name='seats')
    seat_number = models.CharField(max_length=5)
    seat_class = models.CharField(max_length=20, choices=[
        ('ECONOMY', 'Economy'),
        ('BUSINESS', 'Business'),
        ('FIRST', 'First Class'),
    ])
    
    class Meta:
        unique_together = ['flight', 'seat_number']
        ordering = ['seat_number']
    
    def __str__(self):
        return f"{self.flight.flight_number} - Seat {self.seat_number}"
    
    def is_available(self):
        """Check if seat is available for booking"""
        return not Booking.objects.filter(
            seat=self,
            status__in=[BookingState.SEAT_HELD, BookingState.PAYMENT_PENDING, BookingState.CONFIRMED]
        ).exists()


class Booking(models.Model):
    """Booking model with state machine"""
    booking_reference = models.CharField(max_length=10, unique=True, editable=False)
    flight = models.ForeignKey(Flight, on_delete=models.PROTECT, related_name='bookings')
    seat = models.ForeignKey(Seat, on_delete=models.PROTECT, related_name='bookings')
    passenger_name = models.CharField(max_length=200)
    passenger_email = models.EmailField()
    passenger_phone = models.CharField(max_length=20)
    status = models.CharField(max_length=20, choices=BookingState.CHOICES, default=BookingState.INITIATED)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    seat_held_at = models.DateTimeField(null=True, blank=True)
    seat_hold_expires_at = models.DateTimeField(null=True, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    refunded_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['booking_reference']),
            models.Index(fields=['status']),
            models.Index(fields=['seat_hold_expires_at']),
        ]
    
    def __str__(self):
        return f"Booking {self.booking_reference} - {self.status}"
    
    def save(self, *args, **kwargs):
        if not self.booking_reference:
            self.booking_reference = self._generate_booking_reference()
        super().save(*args, **kwargs)
    
    def _generate_booking_reference(self):
        """Generate unique booking reference"""
        import random
        import string
        while True:
            ref = ''.join(random.choices(string.ascii_uppercase + string.digits, k=10))
            if not Booking.objects.filter(booking_reference=ref).exists():
                return ref
    
    def can_transition_to(self, new_status):
        """Check if transition to new status is allowed"""
        allowed_transitions = BookingState.TRANSITIONS.get(self.status, [])
        return new_status in allowed_transitions
    
    def transition_to(self, new_status, commit=True):
        """
        Transition booking to new status with validation
        Returns True if successful, raises ValidationError if invalid
        """
        if not self.can_transition_to(new_status):
            raise ValidationError(
                f"Invalid state transition from {self.status} to {new_status}"
            )
        
        self.status = new_status
        
        # Set appropriate timestamps based on new status
        now = timezone.now()
        if new_status == BookingState.SEAT_HELD:
            self.seat_held_at = now
            self.seat_hold_expires_at = now + timedelta(minutes=10)
        elif new_status == BookingState.CONFIRMED:
            self.confirmed_at = now
        elif new_status == BookingState.CANCELLED:
            self.cancelled_at = now
        elif new_status == BookingState.REFUNDED:
            self.refunded_at = now
        
        if commit:
            self.save()
        
        # Create state history
        BookingStateHistory.objects.create(
            booking=self,
            from_status=self.status if self.pk else None,
            to_status=new_status,
        )
        
        return True
    
    def is_expired(self):
        """Check if seat hold has expired"""
        if self.status == BookingState.SEAT_HELD and self.seat_hold_expires_at:
            return timezone.now() > self.seat_hold_expires_at
        return False


class BookingStateHistory(models.Model):
    """Track state transitions for audit purposes"""
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='state_history')
    from_status = models.CharField(max_length=20, choices=BookingState.CHOICES, null=True)
    to_status = models.CharField(max_length=20, choices=BookingState.CHOICES)
    timestamp = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)
    
    class Meta:
        ordering = ['-timestamp']
        verbose_name_plural = 'Booking state histories'
    
    def __str__(self):
        return f"{self.booking.booking_reference}: {self.from_status} → {self.to_status}"


class Payment(models.Model):
    """Payment model for tracking payment attempts"""
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='payments')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=50, choices=[
        ('CREDIT_CARD', 'Credit Card'),
        ('DEBIT_CARD', 'Debit Card'),
        ('UPI', 'UPI'),
        ('NET_BANKING', 'Net Banking'),
    ])
    transaction_id = models.CharField(max_length=100, unique=True)
    status = models.CharField(max_length=20, choices=[
        ('PENDING', 'Pending'),
        ('SUCCESS', 'Success'),
        ('FAILED', 'Failed'),
    ])
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    def __str__(self):
        return f"Payment {self.transaction_id} - {self.status}"


class Refund(models.Model):
    """Refund model for tracking refund processing"""
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name='refund')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=[
        ('PENDING', 'Pending'),
        ('PROCESSED', 'Processed'),
        ('FAILED', 'Failed'),
    ])
    refund_reference = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    
    def __str__(self):
        return f"Refund {self.refund_reference} - {self.status}"