# from django.core.management.base import BaseCommand
# from datetime import datetime, timedelta, time
# from decimal import Decimal
# import json
# import os



# class Command(BaseCommand):
#     help = 'Seeds the database with data from JSON file'

#     def add_arguments(self, parser):
#         parser.add_argument(
#             '--file',
#             type=str,
#             default='seed_data.json',
#             help='Path to JSON seed data file (default: seed_data.json)'
#         )
#         parser.add_argument(
#             '--clear',
#             action='store_true',
#             help='Clear existing data before seeding'
#         )

#     def handle(self, *args, **options):
#         from booking.models import (
#             Amenity, Location, Hotel, HotelAmenity, RoomType, RoomAmenity, 
#             Room
#         )
#         json_file = options['file']
#         clear_data = options['clear']
        
#         # Check if file exists
#         if not os.path.exists(json_file):
#             self.stdout.write(self.style.ERROR(f'File not found: {json_file}'))
#             self.stdout.write('Run: python generate_seed_data.py to generate seed data')
#             return
        
#         # Load JSON data
#         self.stdout.write(f'Loading data from {json_file}...')
#         with open(json_file, 'r', encoding='utf-8') as f:
#             data = json.load(f)
        
#         # Clear existing data if requested
#         if clear_data:
#             self.stdout.write('Clearing existing data...')
#             Location.objects.all().delete()
#             Room.objects.all().delete()
#             RoomAmenity.objects.all().delete()
#             HotelAmenity.objects.all().delete()
#             RoomType.objects.all().delete()
#             Amenity.objects.all().delete()
#             Hotel.objects.all().delete()
#             self.stdout.write(self.style.SUCCESS('Existing data cleared'))
        
#         # Create Amenities
#         self.stdout.write('Creating amenities...')
#         amenity_map = {}
#         for amenity_data in data['amenities']:
#             amenity, created = Amenity.objects.get_or_create(
#                 name=amenity_data['name'],
#                 defaults={'description': amenity_data.get('description', '')}
#             )
#             amenity_map[amenity_data['name']] = amenity
#         self.stdout.write(f'  Created/found {len(amenity_map)} amenities')

#         # Create Locations
#         self.stdout.write('Creating locations...')
#         location_map = {}
#         for idx, location_name in enumerate(data['locations']):
#             location, created = Location.objects.get_or_create(
#                 name=location_name,
#             )
#             location_map[idx] = location
#         self.stdout.write(f'  Created/found {len(location_map)} locations')

     
#         self.stdout.write('Creating hotels...')
#         hotel_map = {}
#         for idx, hotel_data in enumerate(data['hotels']):
#             hotel, created = Hotel.objects.get_or_create(
#                 name=hotel_data['name'],
#                 defaults={
#                     'location': location_map[hotel_data['location']],
#                     'rating': Decimal(str(hotel_data['rating'])),
#                     'operating': hotel_data['operating']
#                 }
#             )
#             hotel_map[idx] = hotel
            
#             # Add hotel amenities
#             if created:
#                 for amenity_name in hotel_data.get('amenities', []):
#                     if amenity_name in amenity_map:
#                         HotelAmenity.objects.get_or_create(
#                             hotel=hotel,
#                             amenity=amenity_map[amenity_name]
#                         )
#         self.stdout.write(f'  Created/found {len(hotel_map)} hotels')
        
#         # Create Room Types
#         self.stdout.write('Creating room types...')
#         room_type_map = {}
#         for idx, rt_data in enumerate(data['room_types']):
#             hotel = hotel_map[rt_data['hotel_index']]
            
#             # Create unique identifier for room type
#             room_type, created = RoomType.objects.get_or_create(
#                 hotel=hotel,
#                 name=rt_data['name'],
#                 defaults={
#                     'description': rt_data.get('description', ''),
#                     'max_occupancy': rt_data['max_occupancy'],
#                     'max_extra_beds': rt_data['max_extra_beds'],
#                     'price_per_night': Decimal(str(rt_data['price_per_night'])),
#                     'price_per_hour': Decimal(str(rt_data['price_per_hour'])),
#                 }
#             )
#             room_type_map[idx] = room_type
            
#             # Add room type amenities
#             if created:
#                 for amenity_name in rt_data.get('amenities', []):
#                     if amenity_name in amenity_map:
#                         RoomAmenity.objects.get_or_create(
#                             room_type=room_type,
#                             amenity=amenity_map[amenity_name]
#                         )
#         self.stdout.write(f'  Created/found {len(room_type_map)} room types')
        
#         # Create Rooms
#         self.stdout.write('Creating rooms...')
#         room_count = 0
#         for room_data in data['rooms']:
#             hotel = hotel_map[room_data['hotel_index']]
#             room_type = room_type_map[room_data['room_type_idx']]
            
#             room, created = Room.objects.get_or_create(
#                 hotel=hotel,
#                 room_number=room_data['room_number'],
#                 defaults={
#                     'room_type': room_type,
#                     'is_available': room_data['is_available']
#                 }
#             )
#             if created:
#                 room_count += 1
#         self.stdout.write(f'  Created {room_count} rooms')
        
#         # Create Room Inventory
        
        
#         # Print summary
#         self.stdout.write(self.style.SUCCESS('\n=== Seeding Complete ==='))
#         self.stdout.write(f'Amenities: {Amenity.objects.count()}')
#         self.stdout.write(f'Hotels: {Hotel.objects.count()}')
#         self.stdout.write(f'Room Types: {RoomType.objects.count()}')
#         self.stdout.write(f'Rooms: {Room.objects.count()}')
        
#         if 'metadata' in data:
#             self.stdout.write('\n=== Source Data Info ===')
#             for key, value in data['metadata'].items():
#                 self.stdout.write(f'{key}: {value}')


from django.core.management.base import BaseCommand
from datetime import datetime, timedelta, time
from decimal import Decimal
import json
import os


class Command(BaseCommand):
    help = 'Seeds the database with data from JSON file'

    def add_arguments(self, parser):
        parser.add_argument(
            '--file',
            type=str,
            default='seed_data.json',
            help='Path to JSON seed data file (default: seed_data.json)'
        )
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Clear existing data before seeding'
        )

    def handle(self, *args, **options):
        from booking.models import (
            Amenity, Location, Hotel, HotelAmenity, RoomType, RoomAmenity, 
            Room
        )
        json_file = options['file']
        clear_data = options['clear']
        
        # Check if file exists
        if not os.path.exists(json_file):
            self.stdout.write(self.style.ERROR(f'File not found: {json_file}'))
            self.stdout.write('Run: python generate_seed_data.py to generate seed data')
            return
        
        # Load JSON data
        self.stdout.write(f'Loading data from {json_file}...')
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Clear existing data if requested
        if clear_data:
            self.stdout.write('Clearing existing data...')
            Location.objects.all().delete()
            Room.objects.all().delete()
            RoomAmenity.objects.all().delete()
            HotelAmenity.objects.all().delete()
            RoomType.objects.all().delete()
            Amenity.objects.all().delete()
            Hotel.objects.all().delete()
            self.stdout.write(self.style.SUCCESS('Existing data cleared'))
        
        # Create Amenities with bulk insert
        self.stdout.write('Creating amenities...')
        amenity_map = {}
        
        # Deduplicate amenities in Python
        unique_amenities = {}
        for amenity_data in data['amenities']:
            name = amenity_data['name']
            if name not in unique_amenities:
                unique_amenities[name] = amenity_data
        
        # Fetch existing amenities
        existing_amenities = {
            a.name: a for a in Amenity.objects.filter(
                name__in=unique_amenities.keys()
            )
        }
        
        # Prepare new amenities for bulk creation
        new_amenities = []
        for name, amenity_data in unique_amenities.items():
            if name in existing_amenities:
                amenity_map[name] = existing_amenities[name]
            else:
                new_amenities.append(
                    Amenity(
                        name=name,
                        description=amenity_data.get('description', '')
                    )
                )
        
        # Bulk create new amenities
        if new_amenities:
            Amenity.objects.bulk_create(
                new_amenities,
                ignore_conflicts=True
            )
            # Fetch all amenities again to get their IDs
            all_amenities = {
                a.name: a for a in Amenity.objects.filter(
                    name__in=unique_amenities.keys()
                )
            }
            # Update map with all amenities (existing + newly created)
            amenity_map.update(all_amenities)
        
        self.stdout.write(f'  Created/found {len(amenity_map)} amenities')

        # Create Locations with bulk insert
        self.stdout.write('Creating locations...')
        location_map = {}
        
        # Deduplicate locations
        unique_locations = list(dict.fromkeys(data['locations']))
        
        # Fetch existing locations
        existing_locations = {
            loc.name: loc for loc in Location.objects.filter(
                name__in=unique_locations
            )
        }
        
        # Prepare new locations for bulk creation
        new_locations = []
        for idx, location_name in enumerate(data['locations']):
            if location_name in existing_locations:
                location_map[idx] = existing_locations[location_name]
            elif location_name not in [loc.name for loc in new_locations]:
                new_location = Location(name=location_name)
                new_locations.append(new_location)
        
        # Bulk create new locations
        if new_locations:
            Location.objects.bulk_create(
                new_locations,
                ignore_conflicts=True
            )
            # Fetch all locations again to get their IDs
            all_locations = {
                loc.name: loc for loc in Location.objects.filter(
                    name__in=unique_locations
                )
            }
            # Map all locations back to their indices
            for idx, location_name in enumerate(data['locations']):
                location_map[idx] = all_locations[location_name]
        
        self.stdout.write(f'  Created/found {len(set(location_map.keys()))} unique locations')

        # Create Hotels with bulk insert
        self.stdout.write('Creating hotels...')
        hotel_map = {}
        
        # Deduplicate hotels by name
        unique_hotels = {}
        for idx, hotel_data in enumerate(data['hotels']):
            name = hotel_data['name']
            if name not in unique_hotels:
                unique_hotels[name] = (idx, hotel_data)
        
        # Fetch existing hotels
        existing_hotels = {
            h.name: h for h in Hotel.objects.filter(
                name__in=unique_hotels.keys()
            )
        }
        
        # Prepare new hotels for bulk creation
        new_hotels = []
        hotel_amenities_to_create = []
        
        for name, (idx, hotel_data) in unique_hotels.items():
            if name in existing_hotels:
                hotel = existing_hotels[name]
                hotel_map[idx] = hotel
            else:
                hotel = Hotel(
                    name=hotel_data['name'],
                    location=location_map[hotel_data['location']],
                    rating=Decimal(str(hotel_data['rating'])),
                    operating=hotel_data['operating']
                )
                new_hotels.append(hotel)
                hotel_map[idx] = hotel
        
        # Bulk create new hotels
        if new_hotels:
            Hotel.objects.bulk_create(new_hotels, ignore_conflicts=True)
            # Fetch all hotels again to get their IDs
            all_hotels = {
                h.name: h for h in Hotel.objects.filter(
                    name__in=unique_hotels.keys()
                )
            }
            # Update hotel_map with fetched hotels that have IDs
            for name, (idx, hotel_data) in unique_hotels.items():
                hotel_map[idx] = all_hotels[name]
        
        # Prepare hotel amenities for bulk creation
        for name, (idx, hotel_data) in unique_hotels.items():
            hotel = hotel_map[idx]
            for amenity_name in hotel_data.get('amenities', []):
                if amenity_name in amenity_map:
                    hotel_amenities_to_create.append(
                        HotelAmenity(
                            hotel=hotel,
                            amenity=amenity_map[amenity_name]
                        )
                    )
        
        # Bulk create hotel amenities
        if hotel_amenities_to_create:
            HotelAmenity.objects.bulk_create(
                hotel_amenities_to_create,
                ignore_conflicts=True
            )
        
        self.stdout.write(f'  Created/found {len(unique_hotels)} hotels')
        
        # Create Room Types with bulk insert
        self.stdout.write('Creating room types...')
        room_type_map = {}
        
        # Deduplicate room types by hotel + name
        unique_room_types = {}
        for idx, rt_data in enumerate(data['room_types']):
            hotel = hotel_map[rt_data['hotel_index']]
            key = (hotel.id, rt_data['name'])
            if key not in unique_room_types:
                unique_room_types[key] = (idx, rt_data, hotel)
        
        # Fetch existing room types
        existing_room_types = {}
        for hotel_id, name in unique_room_types.keys():
            for rt in RoomType.objects.filter(hotel_id=hotel_id, name=name):
                existing_room_types[(hotel_id, name)] = rt
        
        # Prepare new room types for bulk creation
        new_room_types = []
        room_amenities_to_create = []
        
        for key, (idx, rt_data, hotel) in unique_room_types.items():
            if key in existing_room_types:
                room_type = existing_room_types[key]
                room_type_map[idx] = room_type
            else:
                room_type = RoomType(
                    hotel=hotel,
                    name=rt_data['name'],
                    description=rt_data.get('description', ''),
                    max_occupancy=rt_data['max_occupancy'],
                    max_extra_beds=rt_data['max_extra_beds'],
                    price_per_night=Decimal(str(rt_data['price_per_night'])),
                    price_per_hour=Decimal(str(rt_data['price_per_hour']))
                )
                new_room_types.append(room_type)
                room_type_map[idx] = room_type
        
        # Bulk create new room types
        if new_room_types:
            RoomType.objects.bulk_create(new_room_types, ignore_conflicts=True)
            # Fetch all room types again to get their IDs
            hotel_ids = [hotel.id for _, _, hotel in unique_room_types.values()]
            all_room_types = {}
            for rt in RoomType.objects.filter(hotel_id__in=hotel_ids):
                all_room_types[(rt.hotel_id, rt.name)] = rt
            # Update room_type_map with fetched room types that have IDs
            for key, (idx, rt_data, hotel) in unique_room_types.items():
                room_type_map[idx] = all_room_types[key]
        
        # Prepare room amenities for bulk creation
        for key, (idx, rt_data, hotel) in unique_room_types.items():
            room_type = room_type_map[idx]
            for amenity_name in rt_data.get('amenities', []):
                if amenity_name in amenity_map:
                    room_amenities_to_create.append(
                        RoomAmenity(
                            room_type=room_type,
                            amenity=amenity_map[amenity_name]
                        )
                    )
        
        # Bulk create room amenities
        if room_amenities_to_create:
            RoomAmenity.objects.bulk_create(
                room_amenities_to_create,
                ignore_conflicts=True
            )
        
        self.stdout.write(f'  Created/found {len(unique_room_types)} room types')
        
        # Create Rooms with bulk insert
        self.stdout.write('Creating rooms...')
        
        # Deduplicate rooms by hotel + room_number
        unique_rooms = {}
        for room_data in data['rooms']:
            hotel = hotel_map[room_data['hotel_index']]
            key = (hotel.id, room_data['room_number'])
            if key not in unique_rooms:
                unique_rooms[key] = room_data
        
        # Fetch existing rooms
        existing_rooms = set()
        for hotel_id, room_number in unique_rooms.keys():
            for room in Room.objects.filter(hotel_id=hotel_id, room_number=room_number):
                existing_rooms.add((hotel_id, room_number))
        
        # Prepare new rooms for bulk creation
        new_rooms = []
        for key, room_data in unique_rooms.items():
            if key not in existing_rooms:
                hotel = hotel_map[room_data['hotel_index']]
                room_type = room_type_map[room_data['room_type_idx']]
                
                new_rooms.append(
                    Room(
                        hotel=hotel,
                        room_number=room_data['room_number'],
                        room_type=room_type,
                        is_available=room_data['is_available']
                    )
                )
        
        # Bulk create new rooms
        room_count = 0
        if new_rooms:
            Room.objects.bulk_create(new_rooms, ignore_conflicts=True)
            room_count = len(new_rooms)
        
        self.stdout.write(f'  Created {room_count} rooms')
        
        # Print summary
        self.stdout.write(self.style.SUCCESS('\n=== Seeding Complete ==='))
        self.stdout.write(f'Amenities: {Amenity.objects.count()}')
        self.stdout.write(f'Hotels: {Hotel.objects.count()}')
        self.stdout.write(f'Room Types: {RoomType.objects.count()}')
        self.stdout.write(f'Rooms: {Room.objects.count()}')
        
        if 'metadata' in data:
            self.stdout.write('\n=== Source Data Info ===')
            for key, value in data['metadata'].items():
                self.stdout.write(f'{key}: {value}')