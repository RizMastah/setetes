from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from accounts import views as account_views
from core.views import RunJobsView
from donations.views import MyDonationsView, StaffDonationViewSet
from events.views import (
    BookingViewSet,
    EventViewSet,
    StaffBookingViewSet,
    StaffEventViewSet,
    StaffSlotViewSet,
)
from notifications.views import MyNotificationViewSet
from regions.views import RegionViewSet
from requests_app.views import DonorUrgentRequestViewSet, StaffUrgentRequestViewSet
from stock.views import StaffStockView, StockBoardView, StockHistoryView
from units.views import BloodUnitViewSet, DonationPolicyView

router = DefaultRouter()
router.register("regions", RegionViewSet, basename="region")
router.register("units", BloodUnitViewSet, basename="unit")
router.register("events", EventViewSet, basename="event")
router.register("bookings", BookingViewSet, basename="booking")
router.register("urgent-requests", DonorUrgentRequestViewSet, basename="urgent-request")
router.register("me/notifications", MyNotificationViewSet, basename="my-notification")
router.register("staff/events", StaffEventViewSet, basename="staff-event")
router.register("staff/slots", StaffSlotViewSet, basename="staff-slot")
router.register("staff/bookings", StaffBookingViewSet, basename="staff-booking")
router.register("staff/donations", StaffDonationViewSet, basename="staff-donation")
router.register("staff/urgent-requests", StaffUrgentRequestViewSet, basename="staff-urgent-request")

api_v1 = [
    path("auth/register/", account_views.RegisterView.as_view(), name="register"),
    path("auth/token/", account_views.LoginView.as_view(), name="token"),
    path("auth/token/refresh/", account_views.RefreshView.as_view(), name="token-refresh"),
    path("auth/logout/", account_views.LogoutView.as_view(), name="logout"),
    path("me/", account_views.MeView.as_view(), name="me"),
    path("me/profile/", account_views.MyProfileView.as_view(), name="my-profile"),
    path("me/eligibility/", account_views.MyEligibilityView.as_view(), name="my-eligibility"),
    path("me/donations/", MyDonationsView.as_view(), name="my-donations"),
    path("policy/", DonationPolicyView.as_view(), name="policy"),
    path("stock/", StockBoardView.as_view(), name="stock-board"),
    path("stock/history/", StockHistoryView.as_view(), name="stock-history"),
    path("staff/stock/", StaffStockView.as_view(), name="staff-stock"),
    path("internal/run-jobs/", RunJobsView.as_view(), name="run-jobs"),
    path("", include(router.urls)),
]


def health(_request):
    return JsonResponse({"status": "ok"})


admin.site.site_header = "Setetes Admin (demo)"
admin.site.site_title = "Setetes Admin"
admin.site.index_title = "Proyek portofolio dengan data contoh. Bukan layanan resmi PMI."

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health),
    path("api/v1/", include(api_v1)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]
