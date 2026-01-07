# bookings/management/commands/seed_data.py
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from bookings.models import Flight, Seat, Airport

class Command(BaseCommand):
    help = 'Seed database with airports, sample flights and seats'

    def handle(self, *args, **kwargs):
        self.stdout.write('Seeding database...')
        
        # Clear existing data
        Flight.objects.all().delete()
        Airport.objects.all().delete()
        
        # Create airports
        airports_data = [
            {'code': 'BOM', 'name': 'Chhatrapati Shivaji Maharaj International Airport', 'city': 'Mumbai', 'country': 'India'},
            {'code': 'DEL', 'name': 'Indira Gandhi International Airport', 'city': 'Delhi', 'country': 'India'},
            {'code': 'BLR', 'name': 'Kempegowda International Airport', 'city': 'Bangalore', 'country': 'India'},
            {'code': 'CCU', 'name': 'Netaji Subhas Chandra Bose International Airport', 'city': 'Kolkata', 'country': 'India'},
            {'code': 'MAA', 'name': 'Chennai International Airport', 'city': 'Chennai', 'country': 'India'},
            {'code': 'HYD', 'name': 'Rajiv Gandhi International Airport', 'city': 'Hyderabad', 'country': 'India'},
            {'code': 'PNQ', 'name': 'Pune Airport', 'city': 'Pune', 'country': 'India'},
            {'code': 'AMD', 'name': 'Sardar Vallabhbhai Patel International Airport', 'city': 'Ahmedabad', 'country': 'India'},
            {'code': 'JAI', 'name': 'Jaipur International Airport', 'city': 'Jaipur', 'country': 'India'},
            {'code': 'COK', 'name': 'Cochin International Airport', 'city': 'Kochi', 'country': 'India'},
            {'code': 'GOI', 'name': 'Goa International Airport', 'city': 'Goa', 'country': 'India'},
            {'code': 'IXC', 'name': 'Chandigarh International Airport', 'city': 'Chandigarh', 'country': 'India'},
        ]
        
        airports = {}
        for airport_data in airports_data:
            airport = Airport.objects.create(**airport_data)
            airports[airport.code] = airport
            self.stdout.write(f'Created airport: {airport.code} - {airport.city}')
        
        # Create popular routes
        popular_routes = [
            ('BOM', 'DEL'),  # Mumbai - Delhi
            ('DEL', 'BOM'),  # Delhi - Mumbai
            ('BOM', 'BLR'),  # Mumbai - Bangalore
            ('BLR', 'BOM'),  # Bangalore - Mumbai
            ('DEL', 'BLR'),  # Delhi - Bangalore
            ('BLR', 'DEL'),  # Bangalore - Delhi
            ('BOM', 'MAA'),  # Mumbai - Chennai
            ('MAA', 'BOM'),  # Chennai - Mumbai
            ('DEL', 'HYD'),  # Delhi - Hyderabad
            ('HYD', 'DEL'),  # Hyderabad - Delhi
            ('BOM', 'GOI'),  # Mumbai - Goa
            ('GOI', 'BOM'),  # Goa - Mumbai
            ('DEL', 'JAI'),  # Delhi - Jaipur
            ('BLR', 'HYD'),  # Bangalore - Hyderabad
            ('BOM', 'PNQ'),  # Mumbai - Pune
        ]
        
        flight_counter = 100
        created_count = 0
        
        # Create flights for next 7 days
        for day in range(7):
            for origin_code, dest_code in popular_routes:
                # Morning flight (6 AM - 8 AM)
                morning_hour = 6 + (hash(origin_code + dest_code) % 3)
                morning_departure = timezone.now().replace(hour=morning_hour, minute=0, second=0, microsecond=0) + timedelta(days=day+1)
                
                # Calculate flight duration based on distance (simplified)
                base_duration = 2 if origin_code != dest_code else 1
                duration = timedelta(hours=base_duration, minutes=30)
                
                # Calculate prices based on route popularity
                base_price = 3000 + (hash(origin_code) % 2000)
                
                morning_flight = Flight.objects.create(
                    flight_number=f'AI{flight_counter}',
                    origin=airports[origin_code],
                    destination=airports[dest_code],
                    departure_time=morning_departure,
                    arrival_time=morning_departure + duration,
                    total_seats=180,
                    economy_price=base_price,
                    business_price=base_price * 2.5,
                    first_class_price=base_price * 4
                )
                self._create_seats(morning_flight)
                flight_counter += 1
                created_count += 1
                
                # Afternoon flight (2 PM - 4 PM)
                afternoon_hour = 14 + (hash(dest_code + origin_code) % 3)
                afternoon_departure = timezone.now().replace(hour=afternoon_hour, minute=0, second=0, microsecond=0) + timedelta(days=day+1)
                
                afternoon_flight = Flight.objects.create(
                    flight_number=f'AI{flight_counter}',
                    origin=airports[origin_code],
                    destination=airports[dest_code],
                    departure_time=afternoon_departure,
                    arrival_time=afternoon_departure + duration,
                    total_seats=150,
                    economy_price=base_price + 500,
                    business_price=(base_price + 500) * 2.5,
                    first_class_price=(base_price + 500) * 4
                )
                self._create_seats(afternoon_flight)
                flight_counter += 1
                created_count += 1
                
                # Evening flight (6 PM - 9 PM)
                evening_hour = 18 + (hash(origin_code + str(day)) % 3)
                evening_departure = timezone.now().replace(hour=evening_hour, minute=0, second=0, microsecond=0) + timedelta(days=day+1)
                
                evening_flight = Flight.objects.create(
                    flight_number=f'AI{flight_counter}',
                    origin=airports[origin_code],
                    destination=airports[dest_code],
                    departure_time=evening_departure,
                    arrival_time=evening_departure + duration,
                    total_seats=160,
                    economy_price=base_price + 1000,
                    business_price=(base_price + 1000) * 2.5,
                    first_class_price=(base_price + 1000) * 4
                )
                self._create_seats(evening_flight)
                flight_counter += 1
                created_count += 1
        
        self.stdout.write(self.style.SUCCESS(
            f'Successfully created {len(airports)} airports and {created_count} flights with seats!'
        ))
    
    def _create_seats(self, flight):
        """Create seats for a flight"""
        seat_classes = [
            ('FIRST', 12),      # 12 First class seats
            ('BUSINESS', 28),   # 28 Business class seats
            ('ECONOMY', flight.total_seats - 40)  # Rest are Economy
        ]
        
        seat_counter = 1
        for seat_class, count in seat_classes:
            for i in range(count):
                row = (seat_counter - 1) // 6 + 1
                col = chr(65 + ((seat_counter - 1) % 6))  # A, B, C, D, E, F
                seat_number = f"{row}{col}"
                Seat.objects.create(
                    flight=flight,
                    seat_number=seat_number,
                    seat_class=seat_class
                )
                seat_counter += 1