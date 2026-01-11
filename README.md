# Hotel Room Booking System

A Django REST Framework backend for hotel room bookings supporting both hourly and daily reservations with overlap prevention and complete booking lifecycle management.

## Features

- Search available rooms with filters (date range, price, location, amenities, occupancy)
- Create bookings with automatic room assignment and price calculation
- Check-in and check-out management with time-based validations
- Booking cancellation (only before check-in)
- Booking history and detailed reservation views
- Multi-guest support with occupancy validation

## Key Implementation Details

**Overlap Prevention**: Uses PostgreSQL's `btree_gist` extension with `ExclusionConstraint` to prevent double-bookings at the database level, handling race conditions atomically.

**Pricing Logic**: Implements a 12 PM boundary system for day calculations. Bookings are charged per day (12 PM to 12 PM) plus additional hours at hourly rates.

**Occupancy Management**: Rooms have max occupancy limits. System validates that total guests don't exceed the combined capacity of booked rooms

## Tech Stack

- **Django & Django REST Framework** - Backend framework
- **PostgreSQL with btree_gist** - Database with exclusion constraints for overlap prevention
- **Redis** - Caching layer
- **Simple JWT** - Token-based authentication
- **Docker & Docker Compose** - Containerization
- **DRF Spectacular** - API documentation (OpenAPI/Swagger)

## Architecture

### Database Constraints

The core overlap prevention is handled by PostgreSQL's exclusion constraint:

```python
ExclusionConstraint(
    name='prevent_overlapping_reservations',
    expressions=[
        ('room', '='),
        (Func(F('check_in'), F('check_out'), 
              function='tstzrange', 
              output_field=DateTimeRangeField()), '&&'),
    ],
    condition=Q(status__in=['PENDING', 'CONFIRMED', 'CHECKED_IN']),
)
```

This ensures that overlapping bookings for the same room are rejected at the database level, preventing race conditions.

### Pricing Calculation

Days are counted using a 12 PM boundary system:
- Check-in before 12 PM: day starts at 12 PM same day
- Check-in after 12 PM: day starts at 12 PM next day
- Remaining hours beyond full days are charged at hourly rate

```
Total = (number_of_days × price_per_night) + (remaining_hours × price_per_hour)
```

## API Endpoints

### Authentication
- `POST api/token/` - Register new user
- `POST /api/token/refresh/` - Refresh access token

### Hotels & Rooms
- `POST /api/search-hotels/?page=1&page_size=20` - List hotels (with filters)

**Search Filters**: `check_in`, `check_out`, `min_price`, `max_price`, `location`, `amenities`, `hotel_amenities`, `max_occupancy`, `hotel_name`

### Bookings
- `POST /api/bookings/` - Create new booking
- `GET /api/bookings/` - List user's bookings
- `GET /api/bookings/{id}/` - Get booking details
- `POST /api/bookings/cancel/` - Cancel booking

### Reservations
- `GET /api/reservations/` - List user's reservations
- `GET /api/reservations/{id}/` - Get reservation details
- `POST /api/reservations/check_in/` - Check-in to reservation
- `POST /api/reservations/check_out/` - Check-out from reservation


## Database Entity Relationship Diagram
![Database ERD](./hourly-hotel-booking-app-ERD.png)
*The ERD shows the complete database schema including relationships between Hotels, Rooms, RoomTypes, Bookings, Reservations, and Guest Details.*

## Setup & Installation

### Docker Setup (Recommended)

```bash
# Clone and start
git clone <repository-url>
cd hotel-booking-system
docker-compose up --build
```

The system will:
- Set up PostgreSQL with btree_gist extension
- Configure Redis
- Run migrations
- Generate dummy data (configurable via environment variables)
- Start the server at `http://localhost:8000`

**Access Points:**
- API: `http://localhost:8000/api/`
- Admin: `http://localhost:8000/admin/`
- API Docs: `http://localhost:8000/api/schema/swagger-ui/`

**Configure dummy data generation** in `docker-compose.yml`:
```yaml
python scripts/generate_seed_data.py --hotels 300 --locations 30
```

**Note**: *This can take time. It took 2 minutes with the above args but if you increase them it may take more time. It do have batched insertions so it might take 5-10 minutes more if you do it for a number like hotels=10000 and locations 100*

### Manual Setup

```bash
# Virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# PostgreSQL setup
psql -U postgres
CREATE DATABASE hotel_booking;
\c hotel_booking
CREATE EXTENSION btree_gist;

# Configure .env file with database credentials

# Run migrations and start
python manage.py migrate
python manage.py runserver
```

## API Documentation   

[<img src="https://run.pstmn.io/button.svg" alt="Run In Postman" style="width: 128px; height: 32px;">](https://god.gw.postman.com/run-collection/28991503-ac884403-9ac3-462a-85d7-590f8ef537d7?action=collection%2Ffork&source=rip_markdown&collection-url=entityId%3D28991503-ac884403-9ac3-462a-85d7-590f8ef537d7%26entityType%3Dcollection%26workspaceId%3Df686a3df-07ec-443d-824e-4accfd0cbd7b)


You can test all endpoints directly through the Postman documentation by clicking "Run in Postman" or import the collection from the repository.

Default test credentials:
- Username: admin
- Password: admin123


## Implementation Notes

- **Rate Limiting**: Configured via DRF throttling (100/hour for anonymous, 1000/hour for authenticated)
- **Pagination**: Search results are paginated (configurable page size)
- **Caching**: Redis caches frequently accessed data
- **Error Handling**: Custom exceptions provide detailed error responses
- **Timezone**: All times stored in UTC, timezone-aware throughout