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