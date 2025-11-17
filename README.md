# Messaging App

A real-time messaging application built with Django and Django Channels, supporting both private one-on-one chats and group conversations with admin management capabilities.

## Features

### Core Messaging
- **Real-time messaging** using WebSockets (Django Channels)
- **Private conversations** between two users
- **Group chats** with multiple participants
- **Typing indicators** to show when someone is typing
- **Message history** with timestamps
- **User authentication** with login/signup

### Group Chat Features
- **Create groups** with custom names and descriptions
- **View group members** with their roles
- **Admin management** - group creators are automatically admins
- **Add members** to groups (admin only)
- **Remove members** from groups (admin only)
- **Member list** visible to all group participants

## Technology Stack

- **Backend Framework**: Django 5.2.8
- **WebSocket Server**: Daphne (ASGI server)
- **Real-time Communication**: Django Channels 4.3.1
- **Database**: SQLite (default, can be configured for PostgreSQL/MySQL)
- **Frontend**: HTML, CSS, JavaScript (vanilla)
- **Authentication**: Django's built-in authentication system

## Installation

### Prerequisites

- Python 3.12+
- pip
- virtualenv (recommended)

### Setup Steps

1. **Clone the repository** (if applicable) or navigate to the project directory:
   ```bash
   cd /var/www/Pallav/Messeging-App
   ```

2. **Create and activate a virtual environment**:
   ```bash
   python3 -m venv /var/www/envs/envchat
   source /var/www/envs/envchat/bin/activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Run migrations**:
   ```bash
   python manage.py migrate
   ```

5. **Create a superuser** (optional, for admin access):
   ```bash
   python manage.py createsuperuser
   ```

6. **Collect static files**:
   ```bash
   python manage.py collectstatic
   ```

## Configuration

### Local Development

The app is configured to run on `localhost:8000` by default. Update `ALLOWED_HOSTS` in `config/settings.py` if you need to access from a different IP address.

### Using with ngrok (Tunneling)

If you want to expose your local server using ngrok:

1. **Start ngrok**:
   ```bash
   ngrok http 8000
   ```

2. **Set the ngrok hostname** as an environment variable:
   ```bash
   export NGROK_HOSTNAME=your-ngrok-subdomain.ngrok-free.dev
   ```

3. **Start the Django server**:
   ```bash
   DJANGO_SETTINGS_MODULE=config.settings daphne -b 0.0.0.0 -p 8000 config.asgi:application
   ```

The app will automatically add the ngrok hostname to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.

### Network Access

To access from other devices on your network:

1. Update `ALLOWED_HOSTS` in `config/settings.py` with your machine's IP address:
   ```python
   ALLOWED_HOSTS = [
       '192.168.202.12',  # Your IP address
       'localhost',
       '127.0.0.1',
   ]
   ```

2. Update `CSRF_TRUSTED_ORIGINS`:
   ```python
   CSRF_TRUSTED_ORIGINS = [
       'http://192.168.202.12:8000',
   ]
   ```

## Running the Application

### Development Server

For development, use Daphne (ASGI server required for WebSocket support):

```bash
source /var/www/envs/envchat/bin/activate
DJANGO_SETTINGS_MODULE=config.settings daphne -b 0.0.0.0 -p 8000 config.asgi:application
```

Or use the Django development server (limited WebSocket support):

```bash
python manage.py runserver 0.0.0.0:8000
```

### Access the Application

- Open your browser and navigate to: `http://localhost:8000` or `http://your-ip:8000`
- Sign up for a new account or log in with existing credentials
- Start chatting!

## Usage Guide

### Private Conversations

1. **Start a conversation**: Click on a user from the "Start New Conversation" section
2. **Send messages**: Type in the message box and press Enter or click Send
3. **View history**: All previous messages are displayed automatically

### Group Chats

1. **Create a group**:
   - Click "Create Group" button on the main page
   - Enter group name and optional description
   - Select users to add to the group
   - Click "Create Group"

2. **View group members**:
   - Open any group conversation
   - Click on the group name/header to see member list
   - Admins are marked with an "Admin" badge

3. **Manage members** (Admin only):
   - **Add members**: Click "Add Member" button, select users, and add them
   - **Remove members**: Click the remove button next to any member (except yourself)

4. **Chat in groups**: Same as private conversations - type and send messages

## Project Structure

```
Messeging-App/
├── chat/                    # Main chat application
│   ├── models.py            # Conversation, Message, ConversationMembership models
│   ├── views.py             # HTTP views (login, chat rooms, group management)
│   ├── consumers.py         # WebSocket consumers for real-time messaging
│   ├── routing.py           # WebSocket URL routing
│   ├── urls.py              # HTTP URL patterns
│   ├── admin.py             # Django admin configuration
│   └── templates/           # HTML templates
│       └── chat/
│           ├── base.html
│           ├── index.html
│           ├── chat_room.html
│           ├── create_group.html
│           ├── login.html
│           └── signup.html
├── config/                  # Django project configuration
│   ├── settings.py          # Django settings
│   ├── urls.py              # Root URL configuration
│   └── asgi.py              # ASGI application for WebSocket support
├── static/                  # Static files (CSS, JS)
│   └── chat/
│       └── css/
│           └── style.css
├── db.sqlite3               # SQLite database (created after migration)
├── manage.py                # Django management script
└── requirements.txt         # Python dependencies
```

## Key Components

### Models

- **Conversation**: Represents a chat (private or group)
  - `is_group`: Boolean to distinguish group chats
  - `name`: Group name (for groups)
  - `created_by`: User who created the conversation
  - `participants`: Many-to-many relationship through `ConversationMembership`

- **ConversationMembership**: Through model for conversation participants
  - `is_admin`: Boolean flag for admin privileges
  - `joined_at`: Timestamp when user joined

- **Message**: Individual chat messages
  - `conversation`: Foreign key to Conversation
  - `sender`: Foreign key to User
  - `text`: Message content
  - `created_at`: Timestamp

### WebSocket Flow

1. Client connects to `/ws/chat/<conversation_id>/`
2. `ChatConsumer.connect()` validates user authentication and membership
3. User joins channel layer group: `chat_<conversation_id>`
4. Messages sent via WebSocket are:
   - Saved to database
   - Broadcasted to all group members
   - Displayed in real-time on all connected clients

## Development Notes

### Channel Layers

Currently using in-memory channel layer (single-process only). For production with multiple workers, switch to Redis:

```python
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [("127.0.0.1", 6379)],
        },
    },
}
```

### Security Considerations

- **CSRF Protection**: Enabled for all forms
- **Authentication**: Required for all chat features
- **Authorization**: Users can only access conversations they're part of
- **Admin Controls**: Only admins can add/remove group members

### Database

Default is SQLite. For production, consider PostgreSQL or MySQL:

1. Update `DATABASES` in `config/settings.py`
2. Install appropriate database adapter (e.g., `psycopg2` for PostgreSQL)
3. Run migrations: `python manage.py migrate`

## Troubleshooting

### WebSocket Connection Issues

- Ensure you're using Daphne, not the Django development server
- Check that `ASGI_APPLICATION` is set correctly in `config/settings.py`
- Verify WebSocket routing in `chat/routing.py`

### CSRF Errors

- Make sure `CSRF_TRUSTED_ORIGINS` includes your domain
- For ngrok, set the `NGROK_HOSTNAME` environment variable
- Check that CSRF middleware is enabled in `MIDDLEWARE`

### Migration Errors

If you encounter migration issues:
```bash
python manage.py migrate --fake-initial
```

## License

This project is open source and available for personal and educational use.

## Contributing

Feel free to submit issues, fork the repository, and create pull requests for any improvements.

---

**Note**: This is a development project. For production deployment, ensure proper security measures, use a production-grade database, configure proper channel layers (Redis), and set `DEBUG = False` in settings.

