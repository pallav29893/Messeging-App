from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login as auth_login, logout as auth_logout, authenticate
from django.contrib.auth.forms import UserCreationForm
from django.http import JsonResponse
from django.db.models import Q, Max
from django.views.decorators.http import require_http_methods
from .models import Conversation, Message, ConversationMembership, MessageReadReceipt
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
        'group_count': conversations.filter(is_group=True).count(),
    }
    return render(request, 'chat/index.html', context)

@csrf_exempt
@login_required
def chat_room(request, conversation_id):
    """Chat room view for a specific conversation"""
    conversation = get_object_or_404(Conversation, id=conversation_id)
    
    # Check if user is a participant
    if request.user not in conversation.participants.all():
        return redirect('index')
    
    # Get messages for this conversation with read receipts
    messages = Message.objects.filter(conversation=conversation).order_by('created_at').prefetch_related('read_receipts__user')
    # Get the other participant(s) for display
    other_participants = conversation.participants.exclude(id=request.user.id)
    memberships = conversation.memberships.select_related('user')
    is_admin = memberships.filter(user=request.user, is_admin=True).exists()
    available_users = User.objects.exclude(
        conversation_memberships__conversation=conversation
    ).order_by('username')

    context = {
        'conversation': conversation,
        'messages': messages,
        'other_participants': other_participants,
        'memberships': memberships,
        'is_admin': is_admin,
        'available_users': available_users,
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
        conversation = Conversation.objects.create(
            is_group=False,
            created_by=request.user,
        )
        ConversationMembership.objects.bulk_create([
            ConversationMembership(conversation=conversation, user=request.user, is_admin=True),
            ConversationMembership(conversation=conversation, user=other_user, is_admin=False),
        ])
    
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


@login_required
def create_group(request):
    """Create a new group conversation."""
    other_users = User.objects.exclude(id=request.user.id).order_by('username')

    if request.method == 'POST':
        name = request.POST.get('name', '').strip() or 'New Group'
        description = request.POST.get('description', '').strip()
        member_ids = request.POST.getlist('members')

        conversation = Conversation.objects.create(
            name=name,
            description=description,
            is_group=True,
            created_by=request.user,
        )

        ConversationMembership.objects.create(
            conversation=conversation,
            user=request.user,
            is_admin=True,
        )

        invited_users = User.objects.filter(id__in=member_ids).exclude(id=request.user.id)
        ConversationMembership.objects.bulk_create([
            ConversationMembership(conversation=conversation, user=user, is_admin=False)
            for user in invited_users
        ])

        return redirect('chat_room', conversation_id=conversation.id)

    return render(request, 'chat/create_group.html', {
        'other_users': other_users,
    })


@login_required
def add_group_member(request, conversation_id):
    """Add a user to a group conversation (admin only)."""
    conversation = get_object_or_404(Conversation, id=conversation_id, is_group=True)

    if request.method != 'POST':
        return redirect('chat_room', conversation_id=conversation.id)

    if not conversation.memberships.filter(user=request.user, is_admin=True).exists():
        return redirect('chat_room', conversation_id=conversation.id)

    user_id = request.POST.get('user_id')
    if not user_id:
        return redirect('chat_room', conversation_id=conversation.id)

    user = get_object_or_404(User, id=user_id)
    ConversationMembership.objects.get_or_create(
        conversation=conversation,
        user=user,
        defaults={'is_admin': False},
    )

    return redirect('chat_room', conversation_id=conversation.id)


@login_required
def remove_group_member(request, conversation_id):
    """Remove a user from a group conversation (admin only)."""
    conversation = get_object_or_404(Conversation, id=conversation_id, is_group=True)

    if request.method != 'POST':
        return redirect('chat_room', conversation_id=conversation.id)

    if not conversation.memberships.filter(user=request.user, is_admin=True).exists():
        return redirect('chat_room', conversation_id=conversation.id)

    member_id = request.POST.get('member_id')
    membership = get_object_or_404(
        ConversationMembership,
        conversation=conversation,
        user_id=member_id,
    )

    if membership.is_admin and conversation.memberships.filter(is_admin=True).count() <= 1:
        return redirect('chat_room', conversation_id=conversation.id)

    membership.delete()

    return redirect('chat_room', conversation_id=conversation.id)


@csrf_exempt
@login_required
@require_http_methods(["POST"])
def upload_file(request, conversation_id):
    """Upload a file (image/video) to a conversation"""
    conversation = get_object_or_404(Conversation, id=conversation_id)
    
    # Check if user is a participant
    if request.user not in conversation.participants.all():
        return JsonResponse({'error': 'Not a participant'}, status=403)
    
    if 'file' not in request.FILES:
        return JsonResponse({'error': 'No file provided'}, status=400)
    
    file = request.FILES['file']
    text = request.POST.get('text', '').strip()
    
    # Determine file type
    ext = file.name.split('.')[-1].lower()
    image_exts = ['jpg', 'jpeg', 'png', 'gif', 'webp', 'bmp']
    video_exts = ['mp4', 'avi', 'mov', 'wmv', 'flv', 'webm', 'mkv']
    
    if ext in image_exts:
        file_type = 'image'
    elif ext in video_exts:
        file_type = 'video'
    else:
        file_type = 'file'
    
    # Create message with file
    message = Message.objects.create(
        conversation=conversation,
        sender=request.user,
        text=text,
        attachment=file,
        file_type=file_type,
    )
    
    # Import here to avoid circular imports
    from channels.layers import get_channel_layer
    from asgiref.sync import async_to_sync
    
    # Broadcast message to all participants via WebSocket
    channel_layer = get_channel_layer()
    if channel_layer:
        # Get read receipts for the message
        read_receipts = []
        message_data = {
            'id': message.id,
            'sender_id': message.sender.id,
            'sender_username': message.sender.username,
            'text': message.text,
            'created_at': message.created_at.isoformat(),
            'read_receipts': read_receipts,
            'attachment_url': message.attachment.url,
            'file_type': file_type,
        }
        
        async_to_sync(channel_layer.group_send)(
            f'chat_{conversation_id}',
            {
                'type': 'chat_message',
                'message': message_data
            }
        )
    
    return JsonResponse({
        'success': True,
        'message_id': message.id,
        'file_url': message.attachment.url,
        'file_type': file_type,
        'text': message.text,
        'sender_id': message.sender.id,
        'sender_username': message.sender.username,
        'created_at': message.created_at.isoformat(),
    })


@csrf_exempt
@login_required
@require_http_methods(["POST"])
def mark_message_read(request, message_id):
    """Mark a message as read by the current user"""
    message = get_object_or_404(Message, id=message_id)
    
    # Check if user is a participant
    if request.user not in message.conversation.participants.all():
        return JsonResponse({'error': 'Not a participant'}, status=403)
    
    # Don't mark own messages as read
    if message.sender == request.user:
        return JsonResponse({'success': True, 'message': 'Own message'})
    
    # Create or get read receipt
    receipt, created = MessageReadReceipt.objects.get_or_create(
        message=message,
        user=request.user,
    )
    
    return JsonResponse({
        'success': True,
        'message_id': message.id,
        'read_by': request.user.username,
        'read_at': receipt.read_at.isoformat(),
    })