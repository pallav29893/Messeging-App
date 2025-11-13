from django.contrib import admin
from .models import Conversation, Message, ConversationMembership

class ConversationMembershipInline(admin.TabularInline):
    model = ConversationMembership
    extra = 1
    autocomplete_fields = ['user']
    readonly_fields = ['joined_at']


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'is_group', 'created_at']
    list_filter = ['is_group', 'created_at']
    search_fields = ['name']
    inlines = [ConversationMembershipInline]

@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ['id', 'conversation', 'sender', 'text', 'created_at', 'read', 'delivered']
    list_filter = ['created_at', 'read', 'delivered']
    search_fields = ['text', 'sender__username']
    readonly_fields = ['created_at']
