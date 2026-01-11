import json
import random
from datetime import datetime, timedelta, time
from decimal import Decimal

# Sample data pools
HOTEL_NAMES = [
    "Grand Plaza Hotel", "Sunset Beach Resort", "Mountain View Lodge",
    "Royal Palace Inn", "Ocean Breeze Hotel", "City Center Suites",
    "Paradise Resort", "Golden Gate Hotel", "Riverside Inn",
    "Downtown Luxury Hotel", "Seaside Villa", "Urban Retreat",
    "Lakeside Resort", "Metro Grand Hotel", "Coastal Paradise",
    "Highland Lodge", "Bay View Hotel", "Capital Suites",
    "Premier Inn", "Skyline Hotel", "Waterfront Resort",
    "Historic Grand Hotel", "Modern Stay Hotel", "Elite Residences",
    "Tranquil Gardens Hotel", "Summit Lodge", "Harbor View Inn",
    "Continental Hotel", "Majestic Resort", "Boutique Hotel"
]

LOCATIONS = [
    (0, 'New York, NY'), (1, 'Los Angeles, CA'), (2, 'Chicago, IL'), (3, 'Houston, TX'),
    (4, 'Phoenix, AZ'), (5, 'Philadelphia, PA'), (6, 'San Antonio, TX'), (7, 'San Diego, CA'), 
    (8, 'Dallas, TX'), (9, 'San Jose, CA'), (10, 'Austin, TX'), (11, 'Jacksonville, FL'), 
    (12, 'Fort Worth, TX'), (13, 'Columbus, OH'), (14, 'Charlotte, NC'), 
    (15, 'San Francisco, CA'), (16, 'Indianapolis, IN'), (17, 'Seattle, WA'), 
    (18, 'Denver, CO'), (19, 'Washington, DC'), (20, 'Boston, MA'), (21, 'Nashville, TN'), 
    (22, 'Miami, FL'), (23, 'Portland, OR'), (24, 'Las Vegas, NV'), (25, 'Detroit, MI'), 
    (26, 'Memphis, TN'), (27, 'Louisville, KY'), (28, 'Baltimore, MD'), (29, 'Milwaukee, WI'), 
    (30, 'Albuquerque, NM'), (31, 'Tucson, AZ'), (32, 'Fresno, CA'), (33, 'Sacramento, CA'), 
    (34, 'Atlanta, GA'), (35, 'Kansas City, MO'), (36, 'Colorado Springs, CO'), 
    (37, 'Omaha, NE'), (38, 'Raleigh, NC'), (39, 'Long Beach, CA')
]

AMENITIES = [
    {"name": "WiFi", "description": "High-speed wireless internet"},
    {"name": "TV", "description": "Flat-screen television with cable"},
    {"name": "Air Conditioning", "description": "Climate control system"},
    {"name": "Mini Bar", "description": "In-room refreshments and snacks"},
    {"name": "Safe", "description": "Electronic security safe"},
    {"name": "Pool", "description": "Swimming pool access"},
    {"name": "Gym", "description": "Fitness center with modern equipment"},
    {"name": "Spa", "description": "Full-service spa and wellness center"},
    {"name": "Parking", "description": "Free parking facility"},
    {"name": "Restaurant", "description": "On-site dining options"},
    {"name": "Room Service", "description": "24/7 room service"},
    {"name": "Laundry", "description": "Laundry and dry cleaning service"},
    {"name": "Business Center", "description": "Business facilities and meeting rooms"},
    {"name": "Concierge", "description": "24-hour concierge service"},
    {"name": "Airport Shuttle", "description": "Complimentary airport transportation"},
]

def get_random_amenities():
    return random.sample(
                [a["name"] for a in AMENITIES if a["name"] in ["WiFi", "TV", "Air Conditioning", "Mini Bar", "Safe"]],
                k=random.randint(3, 5)
            )

ROOM_TYPE_TEMPLATES = [
    {
        "name": "Standard Room",
        "description": "Cozy room with essential amenities",
        "max_occupancy": 2,
        "max_extra_beds": 1,
        "price_per_night": 3000,
        "price_per_hour": 500,
        "maintenance_hours": 1,
        "amenities": get_random_amenities()
    },
    {
        "name": "Deluxe Room",
        "description": "Spacious room with premium amenities",
        "max_occupancy": 3,
        "max_extra_beds": 1,
        "price_per_night": 4000,
        "price_per_hour": 700,
        "maintenance_hours": 1.5,
        "amenities": get_random_amenities()
    },
    {
        "name": "Suite",
        "description": "Luxury suite with separate living area",
        "max_occupancy": 4,
        "max_extra_beds": 2,
        "price_per_night": 10000,
        "price_per_hour": 1000,
        "maintenance_hours": 2,
        "amenities": get_random_amenities()
    },
    {
        "name": "Executive Suite",
        "description": "Premium suite with executive amenities",
        "max_occupancy": 4,
        "max_extra_beds": 2,
        "price_per_night": 15000,
        "price_per_hour": 2000,
        "maintenance_hours": 2.5,
        "amenities": get_random_amenities()
    },
    {
        "name": "Family Room",
        "description": "Large room perfect for families",
        "max_occupancy": 5,
        "max_extra_beds": 2,
        "price_per_night": 10000,
        "price_per_hour": 1000,
        "maintenance_hours": 1.5,
        "amenities": get_random_amenities()
    },
    {
        "name": "Presidential Suite",
        "description": "Ultimate luxury experience",
        "max_occupancy": 6,
        "max_extra_beds": 3,
        "price_per_night": 30000,
        "price_per_hour": 2000,
        "maintenance_hours": 3,
        "amenities": get_random_amenities()
    }
]


def generate_seed_data(num_hotels=20, num_locations=20):
    """
    Generate seed data for the hotel booking system.
    
    Args:
        num_hotels: Number of hotels to generate
        num_locations: Number of unique locations to use
    """
    
    print(f"Generating seed data for {num_hotels} hotels across {num_locations} locations...")
    
    # Select locations
    selected_locations = random.sample(LOCATIONS, min(num_locations, len(LOCATIONS)))
    
    # Generate amenities
    amenities = AMENITIES.copy()
    
    # Generate hotels
    hotels = []
    used_names = set()
    
    for i in range(num_hotels):
        # Get unique hotel name
        available_names = [name for name in HOTEL_NAMES if name not in used_names]
        if not available_names:
            hotel_name = f"Hotel {i + 1}"
        else:
            hotel_name = random.choice(available_names)
            used_names.add(hotel_name)
        
        hotel = {
            "name": hotel_name,
            "location": random.choice(selected_locations)[0],
            "rating": round(random.uniform(3.5, 5.0), 2),
            "operating": random.choice([True, True, True, False]),  # 75% operating
            "amenities": random.sample(
                [a["name"] for a in amenities], 
                k=random.randint(5, min(10, len(amenities)))
            )
        }
        hotels.append(hotel)
    
    # Generate room types for each hotel
    room_types = []
    rooms = []
        
    for hotel_idx, hotel in enumerate(hotels):
        # Each hotel gets 2-4 room types
        num_room_types = random.randint(2, 4)
        selected_templates = random.sample(ROOM_TYPE_TEMPLATES, num_room_types)
        
        for template in selected_templates:
            # Number of rooms of this type
            num_rooms = random.randint(10, 30)
            room_type = {
                "hotel_index": hotel_idx,
                "name": template["name"],
                "description": template["description"],
                "max_occupancy": template["max_occupancy"],
                "max_extra_beds": template["max_extra_beds"],
                "price_per_night": template["price_per_night"],
                "price_per_hour":  template["price_per_hour"],
                "required_maintenance_hours": template["maintenance_hours"],
                "amenities": template["amenities"],
                "num_rooms": num_rooms
            }
            room_type_idx = len(room_types)
            room_types.append(room_type)

            # Generate individual rooms
            for room_num in range(1, num_rooms + 1):
                room = {
                    "hotel_index": hotel_idx,
                    "room_type_idx": room_type_idx,
                    "room_number": f"{template['name'][:3].upper()}{room_num:03d}",
                    "is_available": True
                }
                rooms.append(room)       
    
    # Create the final data structure
    seed_data = {
        "amenities": amenities,
        "hotels": hotels,
        "locations":[loc[1] for loc in LOCATIONS],
        "room_types": room_types,
        "rooms": rooms,
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "num_hotels": len(hotels),
            "num_locations": len(set(h["location"] for h in hotels)),
            "num_room_types": len(room_types),
            "num_rooms": len(rooms),
        }
    }
    
    return seed_data


def save_to_json(data, filename="seed_data.json"):
    """Save seed data to JSON file."""
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Seed data saved to {filename}")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Generate hotel booking seed data')
    parser.add_argument('--hotels', type=int, default=20, help='Number of hotels to generate (default: 20)')
    parser.add_argument('--locations', type=int, default=20, help='Number of unique locations (default: 20)')
    parser.add_argument('--output', type=str, default='seed_data.json', help='Output file name (default: seed_data.json)')
    
    args = parser.parse_args()
    
    # Validate inputs
    if args.hotels < 1:
        print("Error: Number of hotels must be at least 1")
        exit(1)
    
    if args.locations < 1:
        print("Error: Number of locations must be at least 1")
        exit(1)
    
    # Generate and save data
    seed_data = generate_seed_data(
        num_hotels=args.hotels,
        num_locations=args.locations,
    )
    
    save_to_json(seed_data, args.output)
    
    # Print summary
    print("\nGeneration Summary:")
    print(f"  Hotels: {seed_data['metadata']['num_hotels']}")
    print(f"  Unique Locations: {seed_data['metadata']['num_locations']}")
    print(f"  Room Types: {seed_data['metadata']['num_room_types']}")
    print(f"  Total Rooms: {seed_data['metadata']['num_rooms']}")