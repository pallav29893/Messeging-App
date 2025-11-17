from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('chat/<int:conversation_id>/', views.chat_room, name='chat_room'),
    path('start/<int:user_id>/', views.start_conversation, name='start_conversation'),
    path('groups/create/', views.create_group, name='create_group'),
    path('groups/<int:conversation_id>/add/', views.add_group_member, name='add_group_member'),
    path('groups/<int:conversation_id>/remove/', views.remove_group_member, name='remove_group_member'),
    path('signup/', views.signup, name='signup'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('chat/<int:conversation_id>/upload/', views.upload_file, name='upload_file'),
    path('message/<int:message_id>/read/', views.mark_message_read, name='mark_message_read'),
]