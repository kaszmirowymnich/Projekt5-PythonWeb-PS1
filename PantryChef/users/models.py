from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager

class Role(models.Model):
    role_name = models.CharField(max_length=30, unique=True)

    def __str__(self):
        return self.role_name

class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError("Email jest wymagany")
        ##role jest NOT NULL, więc domyślnie "user"
        if "role" not in extra:
            extra["role"], _ = Role.objects.get_or_create(role_name="user")
        user = self.model(email=self.normalize_email(email), **extra)
        ##hasło trafia do password(hash)
        user.set_password(password)  
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        ##takie rozwiązanie, zamiast @property admin rola, zeby móć pracować przez panel Django (wbudowane django is_staff)
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        if "role" not in extra:
            extra["role"], _ = Role.objects.get_or_create(role_name="admin")
        return self.create_user(email, password, **extra)

class User(AbstractUser):
    ##logowanie adresem e-mail
    username = None  
    email = models.EmailField(unique=True)
    display_name = models.CharField(max_length=50, unique=True)
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="users")

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["display_name"]

    objects = UserManager()

    def __str__(self):
        return self.email