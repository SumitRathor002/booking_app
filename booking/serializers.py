from collections import defaultdict
from rest_framework import serializers
from django.utils import timezone
from django.db import transaction
from datetime import datetime, time, timedelta
from decimal import Decimal

from booking.exceptions import OccupancyExceededException, RoomNotAvailableException
from .models import (
    Booking, Reservation, Room, RoomType, Hotel, 
    GuestDetail, Location, Amenity
)
from django.db.models import Q, Exists, OuterRef

class DateTimeWithDateOnlyDefault(serializers.DateTimeField):
    def to_internal_value(self, value):
        if isinstance(value, str) and len(value) == 10:
            value += " 12:00:00"
        return super().to_internal_value(value)



class SearchHotelSerializer(serializers.Serializer):
    # Location fields
    location_id = serializers.IntegerField(required=False, allow_null=True)
    location_name = serializers.CharField(required=False, allow_blank=True)
    check_in_date_time = DateTimeWithDateOnlyDefault(required=True, allow_null=False)
    check_out_date_time = DateTimeWithDateOnlyDefault(required=True, allow_null=False)
    # Booking type
    booking_type = serializers.ChoiceField(
        choices=['hourly', 'daily'],
        default='hourly'
    )
    
    # Price range
    min_price = serializers.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        required=False, 
        allow_null=True,
        min_value=0
    )
    max_price = serializers.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        required=False, 
        allow_null=True,
        min_value=0
    )
    
    # Guest/Room info
    num_guests = serializers.IntegerField(min_value=1, required=True)
    num_rooms = serializers.IntegerField(min_value=1, required=True)
    
    # Amenities
    hotel_amenities = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        allow_empty=True
    )
    hotel_amenities_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        allow_empty=True
    )
    room_amenities = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        allow_empty=True
    )
    room_amenities_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        allow_empty=True
    )
    
    # Rating
    min_rating = serializers.DecimalField(
        max_digits=2,
        decimal_places=1,
        required=False,
        allow_null=True,
        min_value=0,
        max_value=5
    )

    def validate(self, data):
        """Cross-field validation"""
        
        # Validate location
        self._validate_location(data)
        
        # Validate booking dates
        self._validate_booking_dates(data)
        
        # Validate price range
        self._validate_price_range(data)
        
        # Validate and resolve amenities
        self._validate_and_resolve_amenities(data, 'hotel')
        self._validate_and_resolve_amenities(data, 'room')
        
        return data

    def _validate_location(self, data):
        """Validate and resolve location"""
        location_id = data.get('location_id')
        location_name = data.get('location_name')
        
        if not location_id and not location_name:
            raise serializers.ValidationError({
                'location': 'Either location_id or location_name must be provided'
            })
        
        # Resolve location by name
        if not location_id and location_name:
            location_name = location_name.strip().lower()
            try:
                location = Location.objects.get(name__iexact=location_name)
                data['location_id'] = location.id
                data['location'] = location
            except Location.DoesNotExist:
                raise serializers.ValidationError({
                    'location_name': 'Location not found'
                })
        
        # Validate location_id exists
        if location_id and not location_name:
            try:
                location = Location.objects.get(id=location_id)
                data['location'] = location
            except Location.DoesNotExist:
                raise serializers.ValidationError({
                    'location_id': 'Location not found'
                })
        
        return data

    def _validate_booking_dates(self, data):
        """Validate booking dates based on booking type"""
        check_in_date_time = data.get('check_in_date_time')
        check_out_date_time = data.get('check_out_date_time')
        if not check_in_date_time or not check_out_date_time:
            raise serializers.ValidationError({
                'booking_dates': 'For hourly bookings, check_in_date_time and check_out_date_time are required'
            })
            
        if check_in_date_time >= check_out_date_time:
            raise serializers.ValidationError({
                'check_out_date_time': 'check_out_date_time must be after check_in_date_time'
            })
    
    def _validate_price_range(self, data):
        """Validate price range"""
        min_price = data.get('min_price')
        max_price = data.get('max_price')
        
        if min_price and max_price and min_price > max_price:
            raise serializers.ValidationError({
                'max_price': 'max_price must be greater than or equal to min_price'
            })

    def _validate_and_resolve_amenities(self, data, amenity_type):
        """Validate and resolve amenities (hotel or room)"""
        amenities_key = f'{amenity_type}_amenities'
        amenities_ids_key = f'{amenity_type}_amenities_ids'
        
        amenities = data.get(amenities_key, [])
        amenities_ids = data.get(amenities_ids_key, [])
        
        # Resolve amenity names to IDs
        if amenities and not amenities_ids:
            amenities = [a.strip().lower() for a in amenities]
            resolved_ids = list(
                Amenity.objects.filter(name__in=amenities).values_list('id', flat=True)
            )
            
            if len(resolved_ids) != len(amenities):
                raise serializers.ValidationError({
                    amenities_key: f'One or more {amenity_type} amenities not found'
                })
            
            data[amenities_ids_key] = resolved_ids
        
        # Validate amenity IDs exist
        if amenities_ids and not amenities:
            found_amenities = Amenity.objects.filter(id__in=amenities_ids)
            
            if found_amenities.count() != len(amenities_ids):
                raise serializers.ValidationError({
                    amenities_ids_key: f'One or more {amenity_type} amenity IDs not found'
                })
            
            data[amenities_key] = list(found_amenities)


class ReservationDetailSerializer(serializers.ModelSerializer):
    room_number = serializers.CharField(source='room.room_number', read_only=True)
    room_type_name = serializers.CharField(source='room_type.name', read_only=True)
    hotel_name = serializers.CharField(source='room.hotel.name', read_only=True)
    
    class Meta:
        model = Reservation
        fields = [
            'id', 'room', 'room_number', 'room_type', 'room_type_name',
            'hotel_name', 'check_in', 'check_out', 'status'
        ]
        read_only_fields = ['id', 'status']


class CreateReservationSerializer(serializers.Serializer):
    room_type_id = serializers.IntegerField(required=True)
    num_rooms = serializers.IntegerField(required=True, min_value=1)
    check_in = serializers.DateTimeField(required=True)
    check_out = serializers.DateTimeField(required=True)
    booking_type = serializers.ChoiceField(
        choices=['HOURLY', 'DAILY'], required=True
    )


class GuestDetailSerializer(serializers.Serializer):
    guest_name = serializers.CharField(required=True)


class RoomDetailSerializer(serializers.Serializer):
    room_type_id = serializers.IntegerField(required=True)
    num_rooms = serializers.IntegerField(min_value=1, required=True)


class CreateBookingSerializer(serializers.Serializer):
    hotel_id = serializers.IntegerField(required=True)
    check_in_date_time = DateTimeWithDateOnlyDefault(required=True)
    check_out_date_time = DateTimeWithDateOnlyDefault(required=True)
    num_guests = serializers.IntegerField(min_value=1, required=True)
    guest_details = GuestDetailSerializer(many=True)
    details = RoomDetailSerializer(many=True, required=True)


    def validate(self, data):
        # validate hotel exists and is operating
        try:
            hotel = Hotel.objects.get(id=data['hotel_id'], operating=True)
        except Hotel.DoesNotExist:
            raise serializers.ValidationError("Hotel not found or not operating")
        
        # validate all reservations
        
        if data['check_in_date_time'] >= data['check_out_date_time']:
            raise serializers.ValidationError(
                "Check-out time must be after check-in time"
            )
        
        if data['check_in_date_time'] < timezone.now():
            raise serializers.ValidationError(
                "Check-in time cannot be in the past"
            )

        
        if not data.get('guest_details'):
            data['guest_details'] = [GuestDetailSerializer(name=self.context['request'].user.username).data]

        return data
    
    @staticmethod
    def get_total_days_and_hour_from_stay(check_in_date_time, check_out_date_time):
        """
        Calculate total days and hours for a hotel stay.
        
        Rules:
        - Days are counted from 12pm to 12pm
        - If same date and difference < 24 hours, return hours only
        - Check-in before 12pm: day starts at 12pm same day
        - Check-in after 12pm: day starts at 12pm next day
        - Check-out before 12pm: day ends at previous day 12pm
        - Check-out after 12pm: day ends at same day 12pm
        
        Returns:
            tuple: (total_days, remaining_hours)
        """
        noon = time(12, 0, 0)
        
        # Same date check
        if check_in_date_time.date() == check_out_date_time.date():
            time_diff = check_out_date_time - check_in_date_time
            remaining_hours = time_diff.total_seconds() / 3600

            return (0, int(remaining_hours))

        remaining_hours = 0  
        tz = check_in_date_time.tzinfo

        # Determine effective check-in time (12pm boundary)
        if check_in_date_time.time() < noon:
            # Before 12pm: start from 12pm same day
            effective_check_in = datetime.combine(check_in_date_time.date(), noon, tzinfo=tz)
        else:
            # After 12pm: start from 12pm next day
            effective_check_in = datetime.combine(
                check_in_date_time.date() + timedelta(days=1), 
                noon, tzinfo=tz
            )
        time_diff = effective_check_in - check_in_date_time
        remaining_hours += time_diff.total_seconds() / 3600
        # Determine effective check-out time (12pm boundary)
        if check_out_date_time.time() < noon:
            # Before or at 12pm: end at previous day 12pm
            effective_check_out = datetime.combine(
                check_out_date_time.date() - timedelta(days=1), 
                noon, tzinfo=tz
            )
        else:
            # After 12pm: end at same day 12pm
            effective_check_out = datetime.combine(check_out_date_time.date(), noon, tzinfo=tz)
        
        time_diff = check_out_date_time - effective_check_out
        remaining_hours += time_diff.total_seconds() / 3600
        # Calculate total time difference
        time_diff = effective_check_out - effective_check_in
        
        # Calculate days and remaining hours
        total_hours = time_diff.total_seconds() / 3600
        total_days = int(total_hours // 24)
        
        return (total_days, remaining_hours)


    def create(self, validated_data):
        """Create booking with all reservations and guest details"""
        with transaction.atomic():
            user = self.context['request'].user
            hotel_id = validated_data['hotel_id']
            guest_names = validated_data['guest_details']
            details = validated_data['details']
            
            # Calculate total bill
            total_bill = Decimal('0.00')
            reservation_objects = []
            
            available_rooms = self._find_available_rooms(
                    hotel_id,
                    details,
                    validated_data['check_in_date_time'],
                    validated_data['check_out_date_time'],
                )
            
            total_days, remaining_hours = self.get_total_days_and_hour_from_stay(
                                            check_in_date_time=validated_data['check_in_date_time'],
                                            check_out_date_time=validated_data['check_out_date_time']
                                        )
            room_types_to_room_id = defaultdict(list)
            for room in available_rooms:
                room_types_to_room_id[room['room_type_id']].append(room)
            
            reservations_data = []
            max_occupancy = 0
            for d in details:
                num_rooms = d['num_rooms']
                room_type_id = d['room_type_id']
                rooms_to_be_booked = room_types_to_room_id[room_type_id][:num_rooms]
                if len(rooms_to_be_booked) != num_rooms:
                    raise RoomNotAvailableException(
                        detail=f"Not enough available rooms of type '{room_type_id}'.",
                        room_type_id=room_type_id,
                        requested=num_rooms,
                        available=len(rooms_to_be_booked)
                    )
                
                max_occupancy += rooms_to_be_booked[0]['room_type__max_occupancy'] * num_rooms
                price_per_night = rooms_to_be_booked[0]['room_type__price_per_night']
                price_per_hour = rooms_to_be_booked[0]['room_type__price_per_hour']
                total_bill += num_rooms * Decimal((total_days * price_per_night) + (Decimal(remaining_hours) * price_per_hour))
                reservations_data.extend(rooms_to_be_booked)

            if max_occupancy < validated_data['num_guests']:
                raise OccupancyExceededException(
                detail=f"Number of guests ({validated_data['num_guests']}) exceeds total max occupancy of rooms you are trying to book.",
                requested=validated_data['num_guests'],
                allowed=max_occupancy
            )

            for res_data in reservations_data:
                reservation_objects.append({
                    'room_id': res_data['id'],
                    'room_type_id': res_data['room_type_id'],
                    'check_in': validated_data['check_in_date_time'],
                    'check_out': validated_data['check_out_date_time'],
                    'status': 'CONFIRMED'
                })
            
            # Create booking
            booking = Booking.objects.create(
                user=user,
                total_bill=total_bill
            )
            
            # Create guest details
            guest_details_to_create = []
            for guest_name in guest_names:
                guest_details_to_create.append(GuestDetail(
                    booking=booking,
                    guest_name=guest_name['guest_name']
                ))
            
            # Create reservations
            res_objects_to_create = []
            for res_obj in reservation_objects:
                res_objects_to_create.append(Reservation(
                    booking=booking,
                    **res_obj
                ))
            GuestDetail.objects.bulk_create(guest_details_to_create)
            Reservation.objects.bulk_create(res_objects_to_create)
            return booking
           

    def _find_available_rooms(self, hotel_id, details, check_in_date_time, check_out_date_time):
        """Find available rooms for the given room type and time period"""
        # Get all rooms of this type
        all_room_type_ids = [ d['room_type_id'] for d in details]
        
        
        # Find rooms with overlapping reservations
        overlapping_reservations = Reservation.objects.filter(
            room_id=OuterRef('id'),
            status__in=['PENDING', 'CONFIRMED', 'CHECKED_IN']
        ).filter(
            Q(check_in__lte=check_in_date_time, check_out__gte=check_in_date_time) |
            Q(check_in__lte=check_out_date_time, check_out__gte=check_out_date_time) |
            Q(check_in__gte=check_in_date_time, check_in__lte=check_out_date_time) |
            Q(check_out__gte=check_in_date_time, check_out__lte=check_out_date_time)
        )
        
        available_rooms = Room.objects.select_related('room_type').filter(
            hotel_id = hotel_id,
            room_type_id__in=all_room_type_ids,
            is_available=True,
        ).exclude(
            Exists(overlapping_reservations)
        ).values('id','room_number',  'room_type_id', 'room_type__price_per_hour', 'room_type__price_per_night', 'room_type__name', 'room_type__max_occupancy')
        
        return list(available_rooms)


class BookingDetailSerializer(serializers.ModelSerializer):
    """Detailed booking serializer with all related data"""
    guest_details = GuestDetailSerializer(many=True, read_only=True)
    reservations = ReservationDetailSerializer(many=True, read_only=True)
    username = serializers.CharField(source='user.username', read_only=True)
    
    class Meta:
        model = Booking
        fields = [
            'id', 'user', 'username', 'total_bill', 
            'created_at', 'updated_at', 'guest_details', 'reservations'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class BookingListSerializer(serializers.ModelSerializer):
    """Simplified booking serializer for list views"""
    username = serializers.CharField(source='user.username', read_only=True)
    num_reservations = serializers.SerializerMethodField()
    reservation_status = serializers.SerializerMethodField()
    
    class Meta:
        model = Booking
        fields = [
            'id', 'username', 'total_bill', 'created_at', 
            'num_reservations', 'reservation_status'
        ]
    
    def get_num_reservations(self, obj):
        return obj.reservations.count()
    
    def get_reservation_status(self, obj):
        """Get the most relevant status from reservations"""
        statuses = obj.reservations.values_list('status', flat=True)
        status_priority = ['CHECKED_IN', 'CONFIRMED', 'PENDING', 'CHECKED_OUT', 'CANCELLED']
        for status in status_priority:
            if status in statuses:
                return status
        return 'UNKNOWN'


class ReservationActionSerializer(serializers.Serializer):
    """Serializer for check-in and check-out actions"""
    reservation_id = serializers.IntegerField(required=True)
    
    def validate_reservation_id(self, value):
        try:
            reservation = Reservation.objects.get(id=value)
        except Reservation.DoesNotExist:
            raise serializers.ValidationError("Reservation not found")
        return value


class CancelBookingSerializer(serializers.Serializer):
    """Serializer for cancelling a booking"""
    booking_id = serializers.IntegerField(required=True)
    
    def validate_booking_id(self, value):
        try:
            booking = Booking.objects.get(id=value)
        except Booking.DoesNotExist:
            raise serializers.ValidationError("Booking not found")
        return value

