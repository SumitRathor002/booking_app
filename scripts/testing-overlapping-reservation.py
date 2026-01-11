from booking.models import Booking, Room, Reservation
from django.contrib.auth import get_user_model


def run():
    User = get_user_model()
    user = User.objects.get(username = 'admin')
    booking = Booking.objects.create(user = user, total_bill = 1000)
    room = Room.objects.first()

    existing = Reservation.objects.create( booking=booking, room=room, room_type=room.room_type, check_in='2025-01-15 14:00', check_out='2025-01-17 12:00', status='CONFIRMED' )



    # Try Case 1: Should fail 
    try: 
        overlap = Reservation.objects.create(booking=booking, room=room, room_type=room.room_type, check_in='2025-01-14 10:00', check_out='2025-01-16 10:00', status='CONFIRMED' )
    except Exception as e: 
        print(f"❌ Rejected: {e}") 
        
    # Output: conflicting key value violates exclusion constraint "prevent_overlapping_reservations" # Try non-overlapping: Should succeed 

    no_overlap = Reservation.objects.create(booking=booking, room=room, room_type=room.room_type, check_in='2025-01-17 12:00',  check_out='2025-01-19 10:00',status='CONFIRMED' ) 
    print("✅ Booking created successfully!")
                                            # Starts exactly when previous ends check_out='2025-01-19 10:00', 