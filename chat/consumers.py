import json
import logging

from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from .models import Conversation, Message, MessageReadReceipt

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
            message_data = await self.get_message_data(msg.id)

            payload = {
                'type': 'chat_message',
                'message': message_data
            }
            # broadcast to group
            await self.channel_layer.group_send(self.room_group_name, payload)
            logger.debug(
                "WS message broadcast | message_id=%s conversation_id=%s sender_id=%s",
                msg.id,
                self.conversation_id,
                sender.id,
            )
        
        elif action == 'mark_read':
            message_id = data.get('message_id')
            if message_id:
                await self.mark_message_read(self.scope['user'].id, message_id)
                # Broadcast read receipt update
                read_data = await self.get_read_receipts(message_id)
                await self.channel_layer.group_send(self.room_group_name, {
                    'type': 'read_receipt_update',
                    'message_id': message_id,
                    'read_receipts': read_data,
                })

        elif action == 'file_uploaded':
            # File was uploaded via HTTP, fetch and broadcast the message
            message_id = data.get('message_id')
            if message_id:
                message_data = await self.get_message_data(message_id)
                await self.channel_layer.group_send(self.room_group_name, {
                    'type': 'chat_message',
                    'message': message_data
                })
        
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
    
    async def read_receipt_update(self, event):
        """Handle read receipt updates"""
        await self.send(text_data=json.dumps({
            'event': 'read_receipt',
            'message_id': event['message_id'],
            'read_receipts': event['read_receipts'],
        }))

    @database_sync_to_async
    def is_participant(self, user_id, conv_id):
        return Conversation.objects.filter(id=conv_id, participants__id=user_id).exists()

    @database_sync_to_async
    def create_message(self, sender_id, conv_id, text):
        sender = User.objects.get(id=sender_id)
        conv = Conversation.objects.get(id=conv_id)
        return Message.objects.create(conversation=conv, sender=sender, text=text)
    
    @database_sync_to_async
    def get_message_data(self, message_id):
        """Get message data with file info and read receipts"""
        message = Message.objects.select_related('sender').prefetch_related('read_receipts__user').get(id=message_id)
        read_receipts = [
            {
                'user_id': receipt.user.id,
                'username': receipt.user.username,
                'read_at': receipt.read_at.isoformat(),
            }
            for receipt in message.read_receipts.all()
        ]
        data = {
            'id': message.id,
            'sender_id': message.sender.id,
            'sender_username': message.sender.username,
            'text': message.text,
            'created_at': message.created_at.isoformat(),
            'read_receipts': read_receipts,
        }
        if message.attachment:
            data['attachment_url'] = message.attachment.url
            data['file_type'] = message.file_type or message.get_file_type()
        return data
    
    @database_sync_to_async
    def mark_message_read(self, user_id, message_id):
        """Mark a message as read by a user"""
        message = Message.objects.get(id=message_id)
        user = User.objects.get(id=user_id)
        # Don't mark own messages
        if message.sender.id == user_id:
            return None
        receipt, created = MessageReadReceipt.objects.get_or_create(
            message=message,
            user=user,
        )
        return receipt
    
    @database_sync_to_async
    def get_read_receipts(self, message_id):
        """Get all read receipts for a message"""
        message = Message.objects.get(id=message_id)
        return [
            {
                'user_id': receipt.user.id,
                'username': receipt.user.username,
                'read_at': receipt.read_at.isoformat(),
            }
            for receipt in message.read_receipts.all()
        ]

