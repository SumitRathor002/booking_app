from django.contrib import admin
from .models import (
    Amenity, Location, Hotel, HotelAmenity,
    RoomType, RoomAmenity, Room,
    Booking, GuestDetail, Reservation
)


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    search_fields = ['room_number', 'hotel__name'] # Required for autocomplete

@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    # This replaces the heavy dropdown with a search glass/ID field
    raw_id_fields = ['room'] 
    
    # OR use autocomplete (requires RoomAdmin to have search_fields)
    # autocomplete_fields = ['room']


admin.site.register(Amenity)
admin.site.register(Location)
admin.site.register(Hotel)
admin.site.register(HotelAmenity)
admin.site.register(RoomType)
admin.site.register(RoomAmenity)
# admin.site.register(Room)
admin.site.register(Booking)
admin.site.register(GuestDetail)
# admin.site.register(Reservation)
