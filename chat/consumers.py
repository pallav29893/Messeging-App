import json
import logging

from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from .models import Conversation, Message

User = get_user_model()
logger = logging.getLogger(__name__)

class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        user = self.scope["user"]
        logger.debug(
            "WS connect attempt | user=%s conversation_id=%s",
            user,
            self.scope['url_route']['kwargs'].get('conversation_id')
        )
        if user.is_anonymous:
            logger.warning("WS connect rejected | reason=anonymous-user")
            await self.close()
            return

        self.conversation_id = self.scope['url_route']['kwargs']['conversation_id']
        self.room_group_name = f'chat_{self.conversation_id}'

        # verify user is participant (sync DB call)
        if not await self.is_participant(user.id, self.conversation_id):
            logger.warning(
                "WS connect rejected | user_id=%s conversation_id=%s reason=not-participant",
                user.id,
                self.conversation_id,
            )
            await self.close()
            return

        logger.info(
            "WS connect success | user_id=%s conversation_id=%s room=%s",
            user.id,
            self.conversation_id,
            self.room_group_name,
        )
        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        logger.info(
            "WS disconnect | user_id=%s conversation_id=%s close_code=%s",
            getattr(self.scope.get("user"), "id", None),
            getattr(self, "conversation_id", None),
            close_code,
        )
        await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

    # Receive message from WebSocket
    async def receive(self, text_data):
        logger.debug(
            "WS receive | user_id=%s conversation_id=%s raw=%s",
            getattr(self.scope.get("user"), "id", None),
            getattr(self, "conversation_id", None),
            text_data,
        )

        if not await self.is_participant(self.scope['user'].id, self.conversation_id):
            logger.warning(
                "WS receive rejected | user_id=%s conversation_id=%s reason=not-participant",
                self.scope['user'].id,
                self.conversation_id,
            )
            await self.close()
            return

        data = json.loads(text_data)
        action = data.get('action', 'message')

        if action == 'message':
            text = data.get('text', '')
            sender = self.scope['user']
            if not text.strip():
                logger.debug("WS receive ignored | reason=empty-text")
                return
            msg = await self.create_message(sender.id, self.conversation_id, text)

            payload = {
                'type': 'chat_message',
                'message': {
                    'id': msg.id,
                    'sender_id': sender.id,
                    'sender_username': sender.username,
                    'text': msg.text,
                    'created_at': msg.created_at.isoformat(),
                }
            }
            # broadcast to group
            await self.channel_layer.group_send(self.room_group_name, payload)
            logger.debug(
                "WS message broadcast | message_id=%s conversation_id=%s sender_id=%s",
                msg.id,
                self.conversation_id,
                sender.id,
            )

        elif action == 'typing':
            logger.debug(
                "WS typing broadcast | user_id=%s conversation_id=%s",
                self.scope['user'].id,
                self.conversation_id,
            )
            await self.channel_layer.group_send(self.room_group_name, {
                'type': 'chat_typing',
                'user_id': self.scope['user'].id,
                'username': self.scope['user'].username
            })

    async def chat_message(self, event):
        logger.debug(
            "WS outbound message | conversation_id=%s message_id=%s recipient_channel=%s",
            self.conversation_id,
            event.get('message', {}).get('id'),
            self.channel_name,
        )
        await self.send(text_data=json.dumps({
            'event': 'message',
            'data': event['message']
        }))

    async def chat_typing(self, event):
        logger.debug(
            "WS outbound typing | conversation_id=%s from_user_id=%s recipient_channel=%s",
            self.conversation_id,
            event.get('user_id'),
            self.channel_name,
        )
        await self.send(text_data=json.dumps({
            'event': 'typing',
            'user_id': event['user_id'],
            'username': event['username']
        }))

    @database_sync_to_async
    def is_participant(self, user_id, conv_id):
        return Conversation.objects.filter(id=conv_id, participants__id=user_id).exists()

    @database_sync_to_async
    def create_message(self, sender_id, conv_id, text):
        sender = User.objects.get(id=sender_id)
        conv = Conversation.objects.get(id=conv_id)
        return Message.objects.create(conversation=conv, sender=sender, text=text)

