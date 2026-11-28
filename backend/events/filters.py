import django_filters
from django.db.models import Q

from .models import DonationEvent


class EventFilter(django_filters.FilterSet):
    city = django_filters.NumberFilter(method="filter_city", label="City region id")
    kecamatan = django_filters.NumberFilter(method="filter_kecamatan", label="Kecamatan region id")
    date_from = django_filters.DateFilter(field_name="date", lookup_expr="gte")
    date_to = django_filters.DateFilter(field_name="date", lookup_expr="lte")

    class Meta:
        model = DonationEvent
        fields = ("unit", "city", "kecamatan", "date_from", "date_to")

    def filter_city(self, qs, name, value):
        return qs.filter(Q(region_id=value) | Q(region__parent_id=value) | Q(region__parent__parent_id=value))

    def filter_kecamatan(self, qs, name, value):
        return qs.filter(Q(region_id=value) | Q(region__parent_id=value))
