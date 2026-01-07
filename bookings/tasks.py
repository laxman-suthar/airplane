# bookings/tasks.py
from celery import shared_task
from django.utils import timezone
from django.db import transaction
from .models import Booking, BookingState

@shared_task
def expire_seat_hold(booking_id):
    """
    Task to expire seat hold after 10 minutes
    Transitions: SEAT_HELD -> EXPIRED
    """
    try:
        with transaction.atomic():
            booking = Booking.objects.select_for_update().get(id=booking_id)
            
            # Only expire if still in SEAT_HELD state and past expiry time
            if booking.status == BookingState.SEAT_HELD:
                if booking.is_expired():
                    booking.transition_to(BookingState.EXPIRED)
                    return f"Booking {booking.booking_reference} expired"
                else:
                    return f"Booking {booking.booking_reference} not yet expired"
            else:
                return f"Booking {booking.booking_reference} is in {booking.status} state, not expiring"
                
    except Booking.DoesNotExist:
        return f"Booking {booking_id} not found"


@shared_task
def cleanup_expired_bookings():
    """
    Periodic task to find and expire any bookings that should have expired
    Run this every minute
    """
    now = timezone.now()
    expired_bookings = Booking.objects.filter(
        status=BookingState.SEAT_HELD,
        seat_hold_expires_at__lt=now
    )
    
    count = 0
    for booking in expired_bookings:
        try:
            with transaction.atomic():
                booking_locked = Booking.objects.select_for_update().get(id=booking.id)
                if booking_locked.status == BookingState.SEAT_HELD and booking_locked.is_expired():
                    booking_locked.transition_to(BookingState.EXPIRED)
                    count += 1
        except Exception as e:
            print(f"Error expiring booking {booking.id}: {str(e)}")
    
    return f"Expired {count} bookings"


# celery.py - Celery configuration
from celery import Celery
import os

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'airline_booking.settings')

app = Celery('airline_booking')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

# Celery Beat Schedule for periodic tasks
app.conf.beat_schedule = {
    'cleanup-expired-bookings-every-minute': {
        'task': 'bookings.tasks.cleanup_expired_bookings',
        'schedule': 60.0,  # Every 60 seconds
    },
}