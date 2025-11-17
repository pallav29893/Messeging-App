# chat/models.py
from django.conf import settings
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

# Use Django's built-in User model

class Conversation(models.Model):
    # For simplicity: either two users for private chat or name/is_group True for group
    name = models.CharField(max_length=255, blank=True, null=True)
    description = models.TextField(blank=True, default="")
    is_group = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name="created_conversations",
        null=True,
        blank=True,
    )
    participants = models.ManyToManyField(
        User,
        through="ConversationMembership",
        related_name="conversations",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        if self.is_group:
            return self.name or f"Group #{self.pk}"
        return f"Conversation #{self.pk}"


class ConversationMembership(models.Model):
    conversation = models.ForeignKey(
        Conversation,
        related_name="memberships",
        on_delete=models.CASCADE,
    )
    user = models.ForeignKey(
        User,
        related_name="conversation_memberships",
        on_delete=models.CASCADE,
    )
    is_admin = models.BooleanField(default=False)
    joined_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = ("conversation", "user")
        ordering = ("joined_at",)

    def __str__(self):
        role = "admin" if self.is_admin else "member"
        return f"{self.user} in {self.conversation} ({role})"

class Message(models.Model):
    FILE_TYPE_CHOICES = [
        ('image', 'Image'),
        ('video', 'Video'),
        ('file', 'File'),
    ]
    
    conversation = models.ForeignKey(Conversation, related_name='messages', on_delete=models.CASCADE)
    sender = models.ForeignKey(User, on_delete=models.CASCADE)
    text = models.TextField(blank=True)
    attachment = models.FileField(upload_to='attachments/%Y/%m/%d/', blank=True, null=True)
    file_type = models.CharField(max_length=10, choices=FILE_TYPE_CHOICES, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    delivered = models.BooleanField(default=False)
    read = models.BooleanField(default=False)

    class Meta:
        ordering = ('-created_at',)
    
    def get_file_type(self):
        """Determine file type from attachment extension"""
        if not self.attachment:
            return None
        ext = self.attachment.name.split('.')[-1].lower()
        image_exts = ['jpg', 'jpeg', 'png', 'gif', 'webp', 'bmp']
        video_exts = ['mp4', 'avi', 'mov', 'wmv', 'flv', 'webm', 'mkv']
        if ext in image_exts:
            return 'image'
        elif ext in video_exts:
            return 'video'
        return 'file'


class MessageReadReceipt(models.Model):
    """Track which users have read which messages"""
    message = models.ForeignKey(Message, related_name='read_receipts', on_delete=models.CASCADE)
    user = models.ForeignKey(User, related_name='read_messages', on_delete=models.CASCADE)
    read_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ('message', 'user')
        ordering = ('-read_at',)
    
    def __str__(self):
        return f"{self.user.username} read message {self.message.id}"
