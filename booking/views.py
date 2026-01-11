from rest_framework import status, viewsets
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.decorators import action
from django.utils import timezone
from django.db import transaction
from django.shortcuts import get_object_or_404
import logging
from decimal import Decimal
import json
import math
import hashlib

from .exceptions import RoomNotAvailableException, OccupancyExceededException
from .serializers import (
    SearchHotelSerializer,
    CreateBookingSerializer,
    BookingDetailSerializer,
    BookingListSerializer,
    ReservationActionSerializer,
    CancelBookingSerializer,
    ReservationDetailSerializer
)
from .models import Booking, Reservation
from django.core.cache import cache
from django.db import connection
from drf_spectacular.utils import extend_schema
from .rate_limiting import IPBasedRateThrottle


logger = logging.getLogger(__name__)



class SearchHotelsView(APIView):
    permission_classes = [AllowAny]
    http_method_names = ['post']
    throttle_classes = [IPBasedRateThrottle]
    
    # Cache settings
    CACHE_TIMEOUT = 60 * 15  # 15 minutes
    DEFAULT_PAGE_SIZE = 10
    MAX_PAGE_SIZE = 100

    def post(self, request):
        """
        Search hotels based on location, amenities, rating, price range, and availability.
        Supports pagination and caching.
        
        Query Parameters:
        - page: Page number (default: 1)
        - page_size: Number of results per page (default: 10, max: 100)
        """
        # Validate input
        serializer = SearchHotelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        # Get validated data
        validated_data = serializer.validated_data
        
        # Get pagination parameters
        page = int(request.query_params.get('page', 1))
        page_size = min(
            int(request.query_params.get('page_size', self.DEFAULT_PAGE_SIZE)),
            self.MAX_PAGE_SIZE
        )
        
        # Generate cache key based on search parameters
        cache_key = self._generate_cache_key(validated_data, page, page_size)
        
        # Try to get results from cache
        cached_response = cache.get(cache_key)
        if cached_response:
            logger.info(f"Cache hit for key: {cache_key}")
            return Response(cached_response, status=status.HTTP_200_OK)
        
        logger.info(f"Cache miss for key: {cache_key}")
        
        # Get total count (this will be cached separately for efficiency)
        count_cache_key = self._generate_count_cache_key(validated_data)
        total_count = cache.get(count_cache_key)
        
        if total_count is None:
            total_count = self._get_hotels_count(validated_data)
            # Cache count for longer since it changes less frequently
            cache.set(count_cache_key, total_count, self.CACHE_TIMEOUT * 2)
        
        # Calculate pagination metadata
        total_pages = math.ceil(total_count / page_size) if total_count > 0 else 0
        
        # Validate page number
        if page < 1 or page > total_pages:
            response_data = {
                'count': total_count,
                'total_pages': total_pages,
                'current_page': page,
                'page_size': page_size,
                'next': None,
                'previous': None,
                'results': []
            }
            return Response(response_data, status=status.HTTP_200_OK)
        
        # Perform paginated hotel search (with LIMIT and OFFSET)
        offset = (page - 1) * page_size
        hotels = self._search_hotels(validated_data, limit=page_size, offset=offset)
        
        # Build pagination URLs
        base_url = request.build_absolute_uri(request.path)
        next_page = page + 1 if page < total_pages else None
        previous_page = page - 1 if page > 1 else None
        
        # Prepare response
        response_data = {
            'count': total_count,
            'total_pages': total_pages,
            'current_page': page,
            'page_size': page_size,
            'next': f"{base_url}?page={next_page}&page_size={page_size}" if next_page else None,
            'previous': f"{base_url}?page={previous_page}&page_size={page_size}" if previous_page else None,
            'results': hotels
        }
        
        # Cache the response
        cache.set(cache_key, response_data, self.CACHE_TIMEOUT)
        logger.info(f"Cached response for key: {cache_key}")
        
        return Response(response_data, status=status.HTTP_200_OK)
    
    def _generate_cache_key(self, validated_data, page, page_size):
        """
        Generate a unique cache key based on search parameters.
        """
        cache_params = {
            'location_id': validated_data.get('location_id'),
            'check_in': str(validated_data.get('check_in_date_time')),
            'check_out': str(validated_data.get('check_out_date_time')),
            'num_rooms': validated_data.get('num_rooms'),
            'num_guests': validated_data.get('num_guests'),
            'min_rating': validated_data.get('min_rating'),
            'min_price': validated_data.get('min_price'),
            'max_price': validated_data.get('max_price'),
            'booking_type': validated_data.get('booking_type'),
            'hotel_amenities': sorted(validated_data.get('hotel_amenities_ids', [])),
            'room_amenities': sorted(validated_data.get('room_amenities_ids', [])),
            'page': page,
            'page_size': page_size
        }
        
        cache_string = json.dumps(cache_params, sort_keys=True, default=str)
        cache_hash = hashlib.md5(cache_string.encode()).hexdigest()
        
        return f"hotel_search:{cache_hash}"
    
    def _generate_count_cache_key(self, validated_data):
        """
        Generate a cache key for the total count query.
        This is separate from the paginated results cache.
        """
        cache_params = {
            'location_id': validated_data.get('location_id'),
            'check_in': str(validated_data.get('check_in_date_time')),
            'check_out': str(validated_data.get('check_out_date_time')),
            'num_rooms': validated_data.get('num_rooms'),
            'num_guests': validated_data.get('num_guests'),
            'min_rating': validated_data.get('min_rating'),
            'min_price': validated_data.get('min_price'),
            'max_price': validated_data.get('max_price'),
            'booking_type': validated_data.get('booking_type'),
            'hotel_amenities': sorted(validated_data.get('hotel_amenities_ids', [])),
            'room_amenities': sorted(validated_data.get('room_amenities_ids', [])),
            'type': 'count'
        }
        
        cache_string = json.dumps(cache_params, sort_keys=True, default=str)
        cache_hash = hashlib.md5(cache_string.encode()).hexdigest()
        
        return f"hotel_count:{cache_hash}"
    
    def _get_hotels_count(self, validated_data):
        """
        Get the total count of hotels matching the search criteria.
        This is a separate, optimized query that only returns the count.
        """
        query, params = self._build_search_query(validated_data, count_only=True)
        
        logger.debug(f"Count Query: {query} with params {params}")
        
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            result = cursor.fetchone()
            return result[0] if result else 0
    
    def _search_hotels(self, validated_data, limit=None, offset=None):
        """
        Search hotels with optional LIMIT and OFFSET for pagination.
        """
        query, params = self._build_search_query(
            validated_data, 
            count_only=False, 
            limit=limit, 
            offset=offset
        )
        
        logger.debug(f"Search Hotels Query: {query} with params {params}")
        
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            columns = [col[0] for col in cursor.description]
            results = [
                dict(zip(columns, row))
                for row in cursor.fetchall()
            ]

        # Convert jsonb and decimal fields
        for result in results:
            if 'detailed_availability' in result and result['detailed_availability']:
                result['detailed_availability'] = json.loads(result['detailed_availability'])
            
            for key, value in result.items():
                if isinstance(value, Decimal):
                    result[key] = float(value)
        
        return results
    
    def _build_search_query(self, validated_data, count_only=False, limit=None, offset=None):
        """
        Build the search query with all CTEs and filters.
        
        Args:
            validated_data: Validated search parameters
            count_only: If True, returns only COUNT(*), if False returns full results
            limit: Number of results to return (for pagination)
            offset: Number of results to skip (for pagination)
        
        Returns:
            Tuple of (query_string, params_list)
        """
        query = ""
        params = []
        hotels_amenity_filter_for_join = ""
        room_amenity_filter_for_join = ""
        hotels_amenity_filter = ""
        hotel_amenity_join = ""
        filters = []
        
        # Build hotel amenities CTE
        if validated_data.get('hotel_amenities_ids'):
            required_count = len(validated_data['hotel_amenities_ids'])
            if required_count == 1:
                filter_op = "= %s"
            else:
                sql_params = ','.join(['%s'] * required_count)
                filter_op = f"IN ({sql_params})"

            query += f"""with hotels_with_amenities as (
                SELECT hotel_id
                FROM booking_hotelamenity
                WHERE 
                operating
                AND amenity_id {filter_op}  
                GROUP BY hotel_id
                HAVING COUNT(DISTINCT amenity_id) = {required_count}
            )""" 
            params.extend(validated_data['hotel_amenities_ids'])
            hotel_amenity_join = "JOIN booking_roomtype hrt ON hrt.id = hra.room_type_id"
            hotels_amenity_filter = f"""AND EXISTS (SELECT 1 FROM hotels_with_amenities hwa WHERE hwa.hotel_id = hrt.hotel_id)"""
            hotels_amenity_filter_for_join = f"""AND EXISTS (
                            SELECT 1 FROM hotels_with_amenities hwa WHERE hwa.hotel_id = h.id
                        )"""
        
        # Build room amenities CTE
        if validated_data.get('room_amenities_ids'):
            required_count = len(validated_data['room_amenities_ids'])
            if required_count == 1:
                filter_op = "= %s"     
            else:
                sql_params = ','.join(['%s'] * required_count)
                filter_op = f"IN ({sql_params})"
            query += "," if query else "with "
            query += f"""room_types_with_amenities as (
                SELECT  
                    hra.room_type_id 
                FROM
                    booking_roomamenity hra
                {hotel_amenity_join}
                WHERE hra.amenity_id {filter_op} 
                {hotels_amenity_filter}
                GROUP BY hra.room_type_id 
                HAVING COUNT(DISTINCT hra.amenity_id) = {required_count}
            )"""
            room_amenity_filter_for_join = """AND EXISTS (
                            SELECT 1 FROM room_types_with_amenities rtwa WHERE rtwa.room_type_id = rt.id
                        )"""
            params.extend(validated_data['room_amenities_ids'])
        
        # Add parameters for date overlapping checks (8 parameters)
        params.extend([
            validated_data['check_in_date_time'],
            validated_data['check_in_date_time'],
            validated_data['check_out_date_time'],
            validated_data['check_out_date_time'],
            validated_data['check_in_date_time'],
            validated_data['check_out_date_time'],
            validated_data['check_in_date_time'],
            validated_data['check_out_date_time']
        ])
        
        # Add location parameter
        params.append(validated_data['location_id'])
        
        # Build rating filter
        if validated_data.get('min_rating') is not None:
            filters.append("h.rating >= %s")
            params.append(validated_data['min_rating'])

        # Build price filter
        if validated_data.get('booking_type') == 'hourly':
            field = "rt.price_per_hour"
        else:
            field = "rt.price_per_night"

        if validated_data.get('max_price') is not None or validated_data.get('min_price') is not None:
            min_price = validated_data.get('min_price') or 0
            max_price = validated_data.get('max_price') or 100_000_000
            filters.append(f"{field} BETWEEN %s AND %s")
            params.append(min_price)
            params.append(max_price)

        # Calculate occupancy requirements
        num_rooms = validated_data['num_rooms'] or 1
        num_guests = validated_data['num_guests'] or 1
        max_occupancy = math.floor(num_guests / num_rooms) or 1
        filters.append(f"rt.max_occupancy >= %s")
        params.append(max_occupancy)

        filter_str = ""
        if filters:
            filter_str = " AND " + " AND ".join(filters)

        # Build main query with CTEs
        query += "," if query else "with "
        query += f"""
                overlapping_reservation as (
                    SELECT 
                        room_id
                    FROM
                        booking_reservation 
                    WHERE ( check_in <= %s and check_out >= %s )
                    or ( check_in <= %s and check_out >= %s ) 
                    or ( check_in >= %s and check_in <= %s )
	                or ( check_out >= %s and check_out <= %s )
                    AND status IN ('PENDING', 'CONFIRMED', 'CHECKED_IN')
                ),
                available_rooms_by_type as (
                    SELECT
                        h.id as hotel_id, 
                        rt.name as room_type_name,
                        rt.id as room_type_id,
                        count(*) as available_rooms_per_type,
                        sum(rt.price_per_hour) as price_hour_agg, 
                        sum(rt.price_per_night) as price_night_agg, 
                        sum(rt.max_occupancy) as available_occupancy_per_type
                    FROM booking_room r
                    JOIN booking_hotel h on r.hotel_id = h.id and h.operating
                    and h.location_id = %s 
                    {hotels_amenity_filter_for_join}
                    JOIN booking_roomtype rt on rt.id = r.room_type_id 
                    {room_amenity_filter_for_join}
                    WHERE NOT EXISTS (
                        SELECT 1 FROM overlapping_reservation ores WHERE ores.room_id = r.id
                    )
                    {filter_str}
                    GROUP BY h.id, rt.name, rt.id
                ), 
                available_rooms as (
                    select 
                        hotel_id,
                        sum(available_rooms_per_type) as total_available_rooms,
                        sum(available_occupancy_per_type) as total_available_occupancy,
                        jsonb_agg(
                            jsonb_build_object(
                                'room_type', room_type_name,
                                'room_type_id', room_type_id,
                                'price_per_hour', price_hour_agg / available_rooms_per_type,
                                'price_per_night', price_night_agg / available_rooms_per_type,
                                'num_available_rooms', available_rooms_per_type, 
                                'max_occupancy', available_occupancy_per_type/available_rooms_per_type
                            )
                        )	as detailed_availability
                    from 
                        available_rooms_by_type
                    group by hotel_id
                )
            """
        
        # Add final SELECT based on whether we want count or full results
        if count_only:
            query += """
                select 
                    COUNT(*)
                from
                    booking_hotel h
                join 
                    available_rooms ar on h.id = ar.hotel_id
                where 
                    ar.total_available_rooms >= %s
                    and ar.total_available_occupancy >= %s
            """
            params.append(num_rooms)
            params.append(num_guests)
        else:
            query += """
                select 
                    h.*,
                    ar.total_available_rooms,
                    ar.total_available_occupancy,
                    ar.detailed_availability
                from
                    booking_hotel h
                join 
                    available_rooms ar on h.id = ar.hotel_id
                where 
                    ar.total_available_rooms >= %s
                    and ar.total_available_occupancy >= %s
                ORDER BY h.id
            """
            params.append(num_rooms)
            params.append(num_guests)
            # Add LIMIT and OFFSET for pagination
            if limit is not None:
                query += " LIMIT %s"
                params.append(limit)
                
                if offset is not None:
                    query += " OFFSET %s"
                    params.append(offset)

        return query, params


class BookingViewSet(viewsets.ViewSet):
    """
    ViewSet for managing bookings including create, cancel, view details, and history
    """
    permission_classes = [IsAuthenticated]
    
    @extend_schema(
        request=CreateBookingSerializer,
        responses={201: BookingDetailSerializer},
        description="Create a new booking with reservations and guest details"
    )
    def create(self, request):
        """
        Create a new booking with multiple reservations and guest details.
        Automatically assigns available rooms and calculates total bill.
        """
        serializer = CreateBookingSerializer(
            data=request.data, 
            context={'request': request}
        )
        serializer.is_valid(raise_exception=True)
        
        try:
            booking = serializer.save()
            # Check if there was an availability error
            if booking is None and 'availability_error' in serializer.context:
                error_data = serializer.context['availability_error']
                return Response({
                    "success": False,
                    "message": error_data['message'],
                    "details": {
                        "room_type": error_data['room_type'],
                        "room_type_id": error_data['room_type_id'],
                        "requested": error_data['requested'],
                        "available": error_data['available']
                    }
                }, status=status.HTTP_400_BAD_REQUEST)
            
            response_serializer = BookingDetailSerializer(booking)
            return Response(
                response_serializer.data, 
                status=status.HTTP_201_CREATED
            )
        except RoomNotAvailableException as e:
            return Response({
                "success": False,
                "message": str(e.detail),
                "details": {
                    "room_type_id": e.room_type_id,
                    "requested": e.requested,
                    "available": e.available
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        except OccupancyExceededException as e:
            return Response({
                "success": False,
                "message": str(e.detail),
                "details": {
                    "requested_guests": e.requested,
                    "max_allowed": e.allowed
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"Booking creation failed: {str(e)}")
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @extend_schema(
        responses={200: BookingDetailSerializer},
        description="Get detailed information about a specific booking"
    )
    def retrieve(self, request, pk=None):
        """
        Get detailed information about a specific booking including all reservations and guest details.
        Users can only view their own bookings.
        """
        booking = get_object_or_404(Booking, pk=pk, user=request.user)
        serializer = BookingDetailSerializer(booking)
        return Response(serializer.data)
    
    @extend_schema(
        responses={200: BookingListSerializer(many=True)},
        description="Get booking history for the authenticated user"
    )
    def list(self, request):
        """
        Get all bookings for the authenticated user, ordered by creation date (newest first).
        """
        bookings = Booking.objects.filter(user=request.user).order_by('-created_at')
        serializer = BookingListSerializer(bookings, many=True)
        return Response(serializer.data)
    
    @extend_schema(
        request=CancelBookingSerializer,
        responses={200: dict},
        description="Cancel a booking before check-in"
    )
    @action(detail=False, methods=['post'])
    def cancel(self, request):
        """
        Cancel a booking. Only bookings with PENDING or CONFIRMED reservations 
        that haven't checked in can be cancelled.
        """
        serializer = CancelBookingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        booking = get_object_or_404(
            Booking, 
            pk=serializer.validated_data['booking_id'],
            user=request.user
        )
        
        # Check if any reservation has been checked in
        reservations = booking.reservations.all()
        
        for reservation in reservations:
            if reservation.status in ['CHECKED_IN', 'CHECKED_OUT']:
                return Response(
                    {"error": "Cannot cancel booking with checked-in or checked-out reservations"},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        # Check if any reservation check-in time has passed
        now = timezone.now()
        for reservation in reservations:
            if reservation.check_in <= now:
                return Response(
                    {"error": "Cannot cancel booking after check-in time has passed"},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        # Cancel all reservations
        with transaction.atomic():
            reservations.update(status='CANCELLED')
        
        return Response(
            {
                "message": "Booking cancelled successfully",
                "booking_id": booking.id,
                "cancelled_reservations": reservations.count()
            },
            status=status.HTTP_200_OK
        )


class ReservationViewSet(viewsets.ViewSet):
    """
    ViewSet for managing reservation status including check-in and check-out
    """
    permission_classes = [IsAuthenticated]
    
    @extend_schema(
        request=ReservationActionSerializer,
        responses={200: ReservationDetailSerializer},
        description="Check-in to a reservation"
    )
    @action(detail=False, methods=['post'])
    def check_in(self, request):
        """
        Check-in to a reservation. 
        - Reservation must be in PENDING or CONFIRMED status
        - Current time must be within check-in window (not too early)
        - User must own the booking
        """
        serializer = ReservationActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        reservation = get_object_or_404(
            Reservation,
            pk=serializer.validated_data['reservation_id'],
            booking__user=request.user
        )
        
        # Validate reservation can be checked in
        if reservation.status not in ['PENDING', 'CONFIRMED']:
            return Response(
                {"error": f"Cannot check-in. Reservation status is {reservation.status}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        now = timezone.now()
        # Check if it's too early to check in (more than 1 hour before check-in time)
        if now < reservation.check_in - timezone.timedelta(hours=1):
            return Response(
                {"error": "Too early to check-in. Check-in available 1 hour before scheduled time"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Check if check-in time has passed significantly
        if now > reservation.check_out:
            return Response(
                {"error": "Check-in time has passed. Please contact support"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Perform check-in
        with transaction.atomic():
            reservation.status = 'CHECKED_IN'
            reservation.save()
        
        response_serializer = ReservationDetailSerializer(reservation)
        return Response(
            {
                "message": "Checked in successfully",
                "reservation": response_serializer.data
            },
            status=status.HTTP_200_OK
        )
    
    @extend_schema(
        request=ReservationActionSerializer,
        responses={200: ReservationDetailSerializer},
        description="Check-out from a reservation"
    )
    @action(detail=False, methods=['post'])
    def check_out(self, request):
        """
        Check-out from a reservation.
        - Reservation must be in CHECKED_IN status
        - User must own the booking
        """
        serializer = ReservationActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        reservation = get_object_or_404(
            Reservation,
            pk=serializer.validated_data['reservation_id'],
            booking__user=request.user
        )
        
        # Validate reservation can be checked out
        if reservation.status != 'CHECKED_IN':
            return Response(
                {"error": f"Cannot check-out. Reservation must be in CHECKED_IN status. Current status: {reservation.status}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Perform check-out
        with transaction.atomic():
            reservation.status = 'CHECKED_OUT'
            reservation.save()
        
        response_serializer = ReservationDetailSerializer(reservation)
        return Response(
            {
                "message": "Checked out successfully",
                "reservation": response_serializer.data
            },
            status=status.HTTP_200_OK
        )
    
    @extend_schema(
        responses={200: ReservationDetailSerializer},
        description="Get reservation status and details"
    )
    def retrieve(self, request, pk=None):
        """
        Get detailed information about a specific reservation.
        Users can only view reservations from their own bookings.
        """
        reservation = get_object_or_404(
            Reservation,
            pk=pk,
            booking__user=request.user
        )
        serializer = ReservationDetailSerializer(reservation)
        return Response(serializer.data)
    
    @extend_schema(
        responses={200: ReservationDetailSerializer(many=True)},
        description="List all reservations for the authenticated user"
    )
    def list(self, request):
        """
        Get all reservations for the authenticated user across all bookings.
        """
        reservations = Reservation.objects.filter(
            booking__user=request.user
        ).select_related(
            'room', 'room_type', 'room__hotel', 'booking'
        ).order_by('-check_in')
        
        serializer = ReservationDetailSerializer(reservations, many=True)
        return Response(serializer.data)
