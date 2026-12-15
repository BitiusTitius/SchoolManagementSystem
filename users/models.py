
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager


class UserManager(BaseUserManager):

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")

        if not password:
            raise ValueError("A password is required.")

        email = self.normalize_email(email)

        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)

        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_active', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError("A superuser must have is_staff=True.")

        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser):

    id = models.AutoField(
        primary_key=True,
        db_column='UserID'
    )

    first_name = models.CharField(
        max_length=20,
        db_column='FirstName'
    )

    last_name = models.CharField(
        max_length=30,
        db_column='LastName'
    )

    gender = models.CharField(
        max_length=2,
        choices=[
            ('F', 'Female'),
            ('M', 'Male'),
            ('NB', 'Non-binary'),
            ('X', 'Unspecified'),
        ],
        default='X',
        db_column='Gender'
    )

    email = models.EmailField(
        max_length=255,
        unique=True,
        db_column='Email'
    )

    password = models.CharField(
        max_length=255,
        db_column='PasswordHash'
    )

    last_login = models.DateTimeField(
        blank=True,
        null=True,
        db_column='LastLogin'
    )

    is_active = models.BooleanField(
        default=True,
        db_column='IsActive'
    )

    is_staff = models.BooleanField(
        default=False,
        db_column='IsStaff'
    )

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    class Meta:
        db_table = 'User'
        managed = False

    def __str__(self):
        return f"{self.first_name} {self.last_name}"

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}"

    def get_short_name(self):
        return self.first_name
