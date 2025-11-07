from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('chat/<int:conversation_id>/', views.chat_room, name='chat_room'),
    path('start/<int:user_id>/', views.start_conversation, name='start_conversation'),
    path('signup/', views.signup, name='signup'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
]