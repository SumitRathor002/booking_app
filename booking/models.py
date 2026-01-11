from django.db import models
from datetime import timedelta
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeBoundary
from django.db.models import Q, F, Func

class Amenity(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    
    def __str__(self):
        return self.name

class Location(models.Model):
    name = models.CharField(max_length=255)

    class Meta:
        indexes = [
            models.Index(fields=['name']),
        ]

    def __str__(self):
        return self.name

# Create your models here.
class Hotel(models.Model):
    name = models.CharField(max_length=255)
    location = models.ForeignKey(Location, related_name='hotels', on_delete=models.CASCADE)
    rating = models.DecimalField(max_digits=3, decimal_places=2)
    operating = models.BooleanField(default=True)
    
    class Meta:
        db_table = 'hotels'

    class Meta:
        indexes = [
            models.Index(fields=['location', 'operating', 'rating']),
        ]

    def __str__(self):
        return self.name


class HotelAmenity(models.Model):
    hotel = models.ForeignKey(Hotel, related_name='amenities', on_delete=models.CASCADE)
    amenity = models.ForeignKey(Amenity, related_name='hotels', on_delete=models.CASCADE)
    
    class Meta:
        indexes = [
            models.Index(fields=['amenity', 'hotel']),
        ]

    def __str__(self):
        return f"{self.hotel} - {self.amenity}"


class RoomType(models.Model):
    name = models.CharField(max_length=50)
    description = models.TextField(blank=True, null=True)
    max_extra_beds = models.IntegerField(default=0)
    max_occupancy = models.IntegerField()
    price_per_night = models.DecimalField(max_digits=10, decimal_places=2)
    price_per_hour = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    hotel = models.ForeignKey(Hotel, related_name='room_types', on_delete=models.CASCADE)
    amenities = models.ManyToManyField('Amenity', through='RoomAmenity', related_name='room_types')

    class Meta:
        indexes = [
            models.Index(fields=['max_occupancy', 'max_extra_beds', 'price_per_night']),
        ]

    def __str__(self):
        return self.name
    

class RoomAmenity(models.Model):
    room_type = models.ForeignKey(RoomType, related_name='room_type_amenities', on_delete=models.CASCADE)
    amenity = models.ForeignKey(Amenity, related_name='rooms', on_delete=models.CASCADE)
    
    class Meta:
        indexes = [
            models.Index(fields=['room_type', 'amenity']),
        ]
    def __str__(self):
        return f"{self.room_type} - {self.amenity}"


class Room(models.Model):
    hotel = models.ForeignKey(Hotel, related_name='rooms', on_delete=models.CASCADE)
    room_number = models.CharField(max_length=10)
    room_type = models.ForeignKey(RoomType, related_name='rooms', on_delete=models.CASCADE)
    is_available = models.BooleanField(default=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['hotel', 'is_available']),
        ]
        constraints = [
            models.UniqueConstraint(fields=['hotel', 'room_number'], name='unique_room_per_hotel'),
        ]

    def __str__(self):
        return f"{self.room_number} - {self.hotel.name}"



class Booking(models.Model):
    user = models.ForeignKey('auth.User', related_name='bookings', on_delete=models.CASCADE)
    total_bill = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        indexes = [
            models.Index(fields=['user']),
        ]

    def __str__(self):
        return f"Booking #{self.id} for {self.user.username} - ${self.total_bill}"


class GuestDetail(models.Model):
    booking = models.ForeignKey(Booking, related_name='guest_details', on_delete=models.CASCADE)
    guest_name = models.CharField(max_length=255)

    def __str__(self):
        return f"{self.guest_name} - Booking #{self.booking.id}"

class Reservation(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('CONFIRMED', 'Confirmed'),
        ('CHECKED_IN', 'Checked In'),
        ('CHECKED_OUT', 'Checked Out'),
        ('CANCELLED', 'Cancelled'),
    ]

    # BOOKING_TYPE_CHOICES = [
    #     ('HOURLY', 'Hourly'),
    #     ('DAILY', 'Daily'),
    # ]
      
    booking = models.ForeignKey(Booking, related_name='reservations', on_delete=models.CASCADE)
    room = models.ForeignKey(Room, related_name='reservations_room', on_delete=models.CASCADE, null=True, blank=True)
    room_type = models.ForeignKey(RoomType, related_name='reservations_room_type', on_delete=models.CASCADE)
    # booking_type = models.CharField(max_length=50, choices=BOOKING_TYPE_CHOICES)
    check_in = models.DateTimeField()
    check_out = models.DateTimeField()
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default='PENDING')

    class Meta:
        indexes = [
            # Critical for overlap checking
            models.Index(fields=['room', 'check_in', 'check_out', 'status']),
        ]
        constraints = [
            # Prevent overlapping reservations for the same room
            # Only applies to active reservations (not CANCELLED)
            ExclusionConstraint(
                name='prevent_overlapping_reservations',
                expressions=[
                    ('room', '='),
                    (Func(F('check_in'), F('check_out'), function='tstzrange', output_field=DateTimeRangeField()), '&&'),
                ],
                condition=Q(status__in=['PENDING', 'CONFIRMED', 'CHECKED_IN']),
            ),
        ]
        
        
        
    def __str__(self):
        return f"Reservation #{self.room.hotel.name} - {self.room_type.name} - {self.room.room_number} - {self.status}"
        
