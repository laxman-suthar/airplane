# bookings/views.py
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db import transaction
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django.db import models
import uuid

from .models import (
    Flight, Seat, Booking, Payment, Refund,
    BookingState, Airport
)
from .serializers import (
    FlightSerializer, SeatSerializer, FlightSearchSerializer,
    BookingListSerializer, BookingDetailSerializer,
    BookingCreateSerializer, PaymentSerializer,
    PaymentProcessSerializer, RefundSerializer,
    CancelBookingSerializer, AirportSerializer,
    FlightSearchResultSerializer, AvailableSeatsSerializer,
    SeatWithPriceSerializer
)


class AirportViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for viewing airports
    """
    queryset = Airport.objects.all()
    serializer_class = AirportSerializer
    
    @action(detail=False, methods=['get'])
    def search(self, request):
        """
        Search airports by city or name
        GET /api/airports/search/?q=mumbai
        """
        query = request.query_params.get('q', '')
        
        if not query:
            return Response(
                {'error': 'Query parameter "q" is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        airports = Airport.objects.filter(
            models.Q(city__icontains=query) |
            models.Q(name__icontains=query) |
            models.Q(code__icontains=query)
        )[:10]  # Limit to 10 results
        
        serializer = self.get_serializer(airports, many=True)
        return Response(serializer.data)


class FlightViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for viewing and searching flights
    """
    queryset = Flight.objects.select_related('origin', 'destination').all()
    serializer_class = FlightSerializer
    
    def get_queryset(self):
        """Filter flights based on query parameters"""
        queryset = super().get_queryset()
        
        # Basic filters
        origin_code = self.request.query_params.get('origin_code')
        destination_code = self.request.query_params.get('destination_code')
        
        if origin_code:
            queryset = queryset.filter(origin__code__iexact=origin_code)
        if destination_code:
            queryset = queryset.filter(destination__code__iexact=destination_code)
        
        return queryset.order_by('departure_time')
    
    @action(detail=False, methods=['post'])
    def search(self, request):
        """
        Search flights with airport codes, date, and specific seat class
        POST /api/flights/search/
        {
            "origin_code": "BOM",
            "destination_code": "DEL",
            "departure_date": "2026-01-10",
            "passengers": 2,
            "seat_class": "ECONOMY"
        }
        """
        serializer = FlightSearchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        data = serializer.validated_data
        origin_code = data['origin_code']
        destination_code = data['destination_code']
        departure_date = data['departure_date']
        passengers = data.get('passengers', 1)
        seat_class = data['seat_class']
        
        # Get airports
        origin_airport = Airport.objects.get(code=origin_code)
        destination_airport = Airport.objects.get(code=destination_code)
        
        # Query flights
        flights = Flight.objects.filter(
            origin=origin_airport,
            destination=destination_airport,
            departure_time__date=departure_date
        ).select_related('origin', 'destination').order_by('departure_time')
        
        # Filter by available seats in the specific class
        available_flights = []
        for flight in flights:
            available_in_class = flight.available_seats_by_class(seat_class)
            
            if available_in_class >= passengers:
                # Calculate total seats in this class
                total_class_seats = Seat.objects.filter(
                    flight=flight,
                    seat_class=seat_class
                ).count()
                
                flight_data = {
                    'id': flight.id,
                    'flight_number': flight.flight_number,
                    'origin': AirportSerializer(flight.origin).data,
                    'destination': AirportSerializer(flight.destination).data,
                    'departure_time': flight.departure_time,
                    'arrival_time': flight.arrival_time,
                    'duration_minutes': int((flight.arrival_time - flight.departure_time).total_seconds() / 60),
                    'seat_class': seat_class,
                    'price_per_seat': flight.get_price_for_class(seat_class),
                    'available_seats': available_in_class,
                    'total_class_seats': total_class_seats
                }
                available_flights.append(flight_data)
        
        # Serialize results
        result_serializer = FlightSearchResultSerializer(available_flights, many=True)
        
        return Response({
            'search_criteria': {
                'origin': AirportSerializer(origin_airport).data,
                'destination': AirportSerializer(destination_airport).data,
                'departure_date': departure_date,
                'passengers': passengers,
                'seat_class': seat_class
            },
            'total_flights': len(available_flights),
            'flights': result_serializer.data
        })
    
    @action(detail=True, methods=['post'])
    def available_seats(self, request, pk=None):
        """
        Get available seats for a flight filtered by seat class
        POST /api/flights/{id}/available_seats/
        {
            "seat_class": "ECONOMY"
        }
        """
        flight = self.get_object()
        
        serializer = AvailableSeatsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        seat_class = serializer.validated_data['seat_class']
        
        # Get all seats of this class
        seats = Seat.objects.filter(flight=flight, seat_class=seat_class)
        
        # Filter available seats
        available_seats = [seat for seat in seats if seat.is_available()]
        
        # Use seat serializer with price
        seat_serializer = SeatWithPriceSerializer(available_seats, many=True)
        
        return Response({
            'flight': flight.flight_number,
            'seat_class': seat_class,
            'price_per_seat': flight.get_price_for_class(seat_class),
            'total_seats_in_class': len(seats),
            'available_seats_count': len(available_seats),
            'seats': seat_serializer.data
        })


class BookingViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing bookings with state machine
    """
    queryset = Booking.objects.select_related('flight', 'seat').all()
    
    def get_serializer_class(self):
        if self.action == 'list':
            return BookingListSerializer
        elif self.action == 'create':
            return BookingCreateSerializer
        return BookingDetailSerializer
    
    def get_queryset(self):
        queryset = super().get_queryset()
        
        # Filter by status if provided
        status_param = self.request.query_params.get('status')
        if status_param:
            queryset = queryset.filter(status=status_param)
        
        # Filter by booking reference
        ref = self.request.query_params.get('booking_reference')
        if ref:
            queryset = queryset.filter(booking_reference=ref)
        
        return queryset
    
    @transaction.atomic
    def create(self, request, *args, **kwargs):
        """
        Create a new booking and immediately hold the seat
        Flow: INITIATED -> SEAT_HELD
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        data = serializer.validated_data
        flight = Flight.objects.select_for_update().get(id=data['flight_id'])
        seat = Seat.objects.select_for_update().get(id=data['seat_id'])
        
        # Double-check seat availability with lock
        if not seat.is_available():
            return Response(
                {'error': 'Seat is no longer available'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get price based on seat class
        seat_price = flight.get_price_for_class(seat.seat_class)
        
        # Create booking in INITIATED state
        booking = Booking.objects.create(
            flight=flight,
            seat=seat,
            passenger_name=data['passenger_name'],
            passenger_email=data['passenger_email'],
            passenger_phone=data['passenger_phone'],
            amount=seat_price,  # Use class-specific price
            status=BookingState.INITIATED
        )
        
        try:
            # Immediately transition to SEAT_HELD
            booking.transition_to(BookingState.SEAT_HELD)
            
            # Schedule expiry task
            from .tasks import expire_seat_hold
            expire_seat_hold.apply_async(
                args=[booking.id],
                eta=booking.seat_hold_expires_at
            )
            
        except ValidationError as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        detail_serializer = BookingDetailSerializer(booking)
        return Response(detail_serializer.data, status=status.HTTP_201_CREATED)
    
    @action(detail=False, methods=['post'])
    def process_payment(self, request):
        """
        Process payment for a booking
        Flow: SEAT_HELD -> PAYMENT_PENDING -> CONFIRMED (or back to SEAT_HELD on failure)
        """
        serializer = PaymentProcessSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        booking_ref = serializer.validated_data['booking_reference']
        payment_method = serializer.validated_data['payment_method']
        simulate_failure = serializer.validated_data.get('simulate_failure', False)
        
        try:
            with transaction.atomic():
                booking = Booking.objects.select_for_update().get(
                    booking_reference=booking_ref
                )
                
                # Check if booking has expired
                if booking.is_expired():
                    booking.transition_to(BookingState.EXPIRED)
                    return Response(
                        {'error': 'Booking has expired'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                # Check current state
                if booking.status != BookingState.SEAT_HELD:
                    return Response(
                        {'error': f'Cannot process payment. Booking is in {booking.status} state'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                # Transition to PAYMENT_PENDING
                booking.transition_to(BookingState.PAYMENT_PENDING)
                
                # Create payment record
                payment = Payment.objects.create(
                    booking=booking,
                    amount=booking.amount,
                    payment_method=payment_method,
                    transaction_id=f"TXN-{uuid.uuid4().hex[:12].upper()}",
                    status='PENDING'
                )
                
                # Simulate payment processing
                if simulate_failure:
                    payment.status = 'FAILED'
                    payment.save()
                    
                    # Transition back to SEAT_HELD
                    booking.transition_to(BookingState.SEAT_HELD)
                    
                    return Response(
                        {
                            'message': 'Payment failed',
                            'booking': BookingDetailSerializer(booking).data,
                            'payment': PaymentSerializer(payment).data
                        },
                        status=status.HTTP_402_PAYMENT_REQUIRED
                    )
                
                # Payment successful
                payment.status = 'SUCCESS'
                payment.completed_at = timezone.now()
                payment.save()
                
                # Transition to CONFIRMED
                booking.transition_to(BookingState.CONFIRMED)
                
                return Response(
                    {
                        'message': 'Payment successful',
                        'booking': BookingDetailSerializer(booking).data,
                        'payment': PaymentSerializer(payment).data
                    },
                    status=status.HTTP_200_OK
                )
                
        except Booking.DoesNotExist:
            return Response(
                {'error': 'Booking not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        except ValidationError as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=False, methods=['post'])
    def cancel_booking(self, request):
        """
        Cancel a confirmed booking
        Flow: CONFIRMED -> CANCELLED -> REFUNDED
        """
        serializer = CancelBookingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        booking_ref = serializer.validated_data['booking_reference']
        
        try:
            with transaction.atomic():
                booking = Booking.objects.select_for_update().get(
                    booking_reference=booking_ref
                )
                
                # Can only cancel confirmed bookings
                if booking.status != BookingState.CONFIRMED:
                    return Response(
                        {'error': f'Cannot cancel booking in {booking.status} state'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                # Transition to CANCELLED
                booking.transition_to(BookingState.CANCELLED)
                
                # Process refund
                refund = Refund.objects.create(
                    booking=booking,
                    amount=booking.amount,
                    status='PENDING',
                    refund_reference=f"REF-{uuid.uuid4().hex[:12].upper()}"
                )
                
                # Simulate refund processing
                refund.status = 'PROCESSED'
                refund.processed_at = timezone.now()
                refund.save()
                
                # Transition to REFUNDED
                booking.transition_to(BookingState.REFUNDED)
                
                return Response(
                    {
                        'message': 'Booking cancelled and refund processed',
                        'booking': BookingDetailSerializer(booking).data,
                        'refund': RefundSerializer(refund).data
                    },
                    status=status.HTTP_200_OK
                )
                
        except Booking.DoesNotExist:
            return Response(
                {'error': 'Booking not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        except ValidationError as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['get'])
    def state_history(self, request, pk=None):
        """Get state transition history for a booking"""
        booking = self.get_object()
        history = booking.state_history.all()
        
        return Response({
            'booking_reference': booking.booking_reference,
            'current_status': booking.status,
            'history': [
                {
                    'from_status': h.from_status,
                    'to_status': h.to_status,
                    'timestamp': h.timestamp,
                    'notes': h.notes
                }
                for h in history
            ]
        })