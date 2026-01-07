# Flight Booking System API

A comprehensive flight booking system that allows users to search for flights, book seats, process payments, and manage cancellations.

## Features

- **Flight Search**: Search for available flights based on origin, destination, and travel details
- **Seat Booking**: Reserve seats with a 10-minute hold period to prevent double bookings
- **Payment Processing**: Secure payment processing with automatic seat confirmation
- **Booking Cancellation**: Cancel bookings with automatic refund processing
- **Unique PNR Generation**: Each booking receives a unique Passenger Name Record (PNR)

---

## API Endpoints

### 1. Search Flights

Search for available flights based on your travel requirements.

**Endpoint:** `POST /api/flights/search/`

**Request Body:**
```json
{
  "origin": "Mumbai",
  "destination": "Delhi",
  "departure_date": "2026-01-10",
  "passengers": 1,
  "seat_class": "ECONOMY"
}
```

**Parameters:**
- `origin` (string): Departure city
- `destination` (string): Arrival city
- `departure_date` (string): Date in YYYY-MM-DD format
- `passengers` (integer): Number of passengers
- `seat_class` (string): Seat class - options: `ECONOMY`, `BUSINESS`, `FIRST_CLASS`

**Response:**
Returns a list of available flights with details including flight times, prices, and available seats.

---

### 2. Create Booking

Book a seat on a selected flight. The system will hold the seat for 10 minutes to prevent double bookings.

**Endpoint:** `POST /api/bookings/`

**Request Body:**
```json
{
  "seat_class": "BUSINESS",
  "flight_id": 7,
  "seat_id": 993,
  "passenger_name": "John Doe",
  "passenger_email": "passenger@example.com",
  "passenger_phone": "+916367723500"
}
```

**Parameters:**
- `seat_class` (string): Desired seat class
- `flight_id` (integer): ID of the selected flight
- `seat_id` (integer): Specific seat ID to book
- `passenger_name` (string): Full name of the passenger
- `passenger_email` (string): Contact email address
- `passenger_phone` (string): Contact phone number with country code

**Response:**
- Unique PNR (Passenger Name Record)
- Seat status changes to `SEAT_HELD`
- 10-minute timer starts for payment completion

**Important:** Complete payment within 10 minutes or the seat hold will expire.

---

### 3. Process Payment

Complete the payment to confirm your booking.

**Endpoint:** `POST /api/bookings/process_payment/`

**Request Body:**
```json
{
  "booking_reference": "3DK8MKCFV2",
  "payment_method": "CARD",
  "amount": 5000.00
}
```

**Response:**
- Payment confirmation
- Seat status changes to `CONFIRMED`
- Booking is finalized

---

### 4. Cancel Booking

Cancel an existing booking and receive a refund.

**Endpoint:** `POST /api/bookings/cancel_booking/`

**Request Body:**
```json
{
  "booking_reference": "3DK8MKCFV2"
}
```

**Parameters:**
- `booking_reference` (string): Your unique PNR

**Response:**
- Booking cancellation confirmation
- Refund is processed automatically
- Seat becomes available again

**Note:** Each booking can only be refunded once. Multiple refund attempts for the same booking will be rejected.

---

## Booking Flow

```
1. Search Flights → View available flights
                ↓
2. Create Booking → Seat held for 10 minutes (SEAT_HELD status)
                ↓
3. Process Payment → Seat confirmed (CONFIRMED status)
                ↓
4. Cancel Booking (Optional) → Refund processed
```

---

## Seat Status States

- **AVAILABLE**: Seat is open and can be booked
- **SEAT_HELD**: Seat is temporarily reserved (10-minute hold)
- **CONFIRMED**: Seat is successfully booked and paid
- **CANCELLED**: Booking has been cancelled