from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login as auth_login, logout as auth_logout, authenticate
from django.contrib.auth.forms import UserCreationForm
from django.http import JsonResponse
from django.db.models import Q, Max
from .models import Conversation, Message
from django.contrib.auth.models import User
from django.views.decorators.csrf import csrf_exempt

@csrf_exempt
@login_required
def index(request):
    """Main page showing list of conversations"""
    # Get all conversations where user is a participant
    conversations = Conversation.objects.filter(participants=request.user).annotate(
        last_message_time=Max('messages__created_at')
    ).order_by('-last_message_time', '-created_at')
    
    # Get other users for starting new conversations
    other_users = User.objects.exclude(id=request.user.id)
    
    context = {
        'conversations': conversations,
        'other_users': other_users,
    }
    return render(request, 'chat/index.html', context)

@csrf_exempt
@login_required
def chat_room(request, conversation_id):
    """Chat room view for a specific conversation"""
    conversation = get_object_or_404(Conversation, id=conversation_id)
    print(conversation,'conversation')
    
    # Check if user is a participant
    if request.user not in conversation.participants.all():
        return redirect('index')
    
    # Get messages for this conversation
    messages = Message.objects.filter(conversation=conversation).order_by('created_at')
    print(messages,'messages')
    # Get the other participant(s) for display
    other_participants = conversation.participants.exclude(id=request.user.id)
    print(other_participants,'other_participants')
    context = {
        'conversation': conversation,
        'messages': messages,
        'other_participants': other_participants,
    }
    return render(request, 'chat/chat_room.html', context)

@csrf_exempt
@login_required
def start_conversation(request, user_id):
    """Start a new conversation with another user"""
    other_user = get_object_or_404(User, id=user_id)
    
    # Check if conversation already exists
    conversation = Conversation.objects.filter(
        participants=request.user
    ).filter(
        participants=other_user
    ).filter(
        is_group=False
    ).first()
    
    if not conversation:
        # Create new conversation
        conversation = Conversation.objects.create(is_group=False)
        conversation.participants.add(request.user, other_user)
    
    return redirect('chat_room', conversation_id=conversation.id)

@csrf_exempt
def signup(request):
    """User registration"""
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            username = form.cleaned_data.get('username')
            raw_password = form.cleaned_data.get('password1')
            user = authenticate(request, username=username, password=raw_password)
            if user is not None:
                auth_login(request, user)
                return redirect('index')
    else:
        form = UserCreationForm()
    return render(request, 'chat/signup.html', {'form': form})

@csrf_exempt
def login_view(request):
    """User login"""
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            auth_login(request, user)
            return redirect('index')
        else:
            return render(request, 'chat/login.html', {
                'error': 'Invalid username or password.'
            })
    return render(request, 'chat/login.html')

@csrf_exempt
@login_required
def logout_view(request):
    """User logout"""
    auth_logout(request)
    return redirect('login')