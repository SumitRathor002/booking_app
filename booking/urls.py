# booking/urls.py
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import BookingViewSet, ReservationViewSet, SearchHotelsView

router = DefaultRouter()
router.register(r'bookings', BookingViewSet, basename='booking')
router.register(r'reservations', ReservationViewSet, basename='reservation')

urlpatterns = [
    path('', include(router.urls)),
    path('search-hotels/', SearchHotelsView.as_view(), name='hotel-search'),
]