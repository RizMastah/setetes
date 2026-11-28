from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q

from core.blood import DonorBloodType


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError("Email is required")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra["is_staff"] = True
        extra["is_superuser"] = True
        return self._create_user(email, password, **extra)


class User(AbstractUser):
    """Email-based user. Roles come from the attached profile."""

    username = None
    email = models.EmailField(unique=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    objects = UserManager()

    class Meta:
        verbose_name = "pengguna"
        verbose_name_plural = "pengguna"
        ordering = ["email"]

    def __str__(self) -> str:
        return self.email


phone_validator = RegexValidator(r"^\+?[0-9]{8,15}$", "Nomor HP hanya boleh berisi 8–15 angka.")


class DonorProfile(models.Model):
    class Sex(models.TextChoices):
        MALE = "M", "Laki-laki"
        FEMALE = "F", "Perempuan"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="donor_profile")
    full_name = models.CharField(max_length=150)
    birth_date = models.DateField()
    sex = models.CharField(max_length=1, choices=Sex.choices)
    blood_type = models.CharField(
        max_length=7, choices=DonorBloodType.choices, default=DonorBloodType.UNKNOWN
    )
    weight_kg = models.DecimalField(
        max_digits=5,
        decimal_places=1,
        validators=[MinValueValidator(20), MaxValueValidator(300)],
    )
    region = models.ForeignKey(
        "regions.Region",
        on_delete=models.PROTECT,
        related_name="donors",
        limit_choices_to={"level": "kelurahan"},
        help_text="Kelurahan where the donor lives.",
    )
    phone = models.CharField(max_length=16, blank=True, validators=[phone_validator])
    consent_notifications = models.BooleanField(default=False)
    # Cached result of the eligibility engine, refreshed whenever donations change.
    next_eligible_date = models.DateField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "profil pendonor"
        verbose_name_plural = "profil pendonor"
        ordering = ["full_name"]
        constraints = [
            models.CheckConstraint(
                name="donor_weight_range", condition=Q(weight_kg__gte=20) & Q(weight_kg__lte=300)
            ),
        ]

    def __str__(self) -> str:
        return self.full_name

    @property
    def city_id(self) -> int | None:
        return self.region.city.pk if self.region_id else None


class StaffProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="staff_profile")
    unit = models.ForeignKey("units.BloodUnit", on_delete=models.PROTECT, related_name="staff")

    class Meta:
        verbose_name = "profil staf"
        verbose_name_plural = "profil staf"

    def __str__(self) -> str:
        return f"{self.user.email} @ {self.unit}"
