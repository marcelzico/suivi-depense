# depenses/signals.py
from django.db.models.signals import post_delete
from django.dispatch import receiver
from .models import DepenseImage

@receiver(post_delete, sender=DepenseImage)
def delete_image_file(sender, instance, **kwargs):
    if instance.image:
        instance.image.delete(save=False)
        