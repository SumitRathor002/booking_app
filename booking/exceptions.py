from rest_framework.exceptions import APIException

class RoomNotAvailableException(APIException):
    status_code = 400
    default_detail = 'Requested rooms are not available'
    default_code = 'room_not_available'
    
    def __init__(self, detail=None, room_type=None, room_type_id=None, requested=None, available=None):
        super().__init__(detail)
        self.room_type_id = room_type_id
        self.requested = requested
        self.available = available

class OccupancyExceededException(APIException):
    status_code = 400
    default_detail = 'Number of guests exceeds maximum occupancy'
    default_code = 'occupancy_exceeded'
    
    def __init__(self, detail=None, requested=None, allowed=None):
        super().__init__(detail)
        self.requested = requested
        self.allowed = allowed