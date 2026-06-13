from datetime import datetime, timedelta, timezone
from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.conf import settings


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    valid_to = models.DateTimeField(null=True, blank=True, default=None,
                                    verbose_name="Срок окончания доступа",
                                    help_text="Дата, до которой пользователю разрешен доступ в систему (utc)")

    class Meta:
        verbose_name = "Профиль пользователя"

    @staticmethod
    def create_new_profile(user: User):
        now_time = datetime.now(timezone.utc)
        valid_to = now_time + timedelta(days=settings.NEW_USER_GRACE_PERIOD)
        return UserProfile.objects.create(user=user, valid_to=valid_to)


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.create_new_profile(instance)


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    instance.userprofile.save()
