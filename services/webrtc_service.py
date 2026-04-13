import asyncio
import json
import logging
from datetime import datetime
from typing import Dict, Set, Optional
import websockets
from flask import Flask
from threading import Thread
import uuid

logger = logging.getLogger(__name__)

class WebRTCManager:
    """WebRTC signaling manager for live sessions"""
    
    def __init__(self, app: Flask = None):
        self.sessions: Dict[str, Dict] = {}
        self.connections: Dict[str, Dict] = {}
        self.app = app
        self.server = None
        self.server_thread = None
        
        if app:
            self.init_app(app)
    
    def init_app(self, app: Flask):
        """Initialize WebRTC manager with Flask app"""
        self.app = app
        app.webrtc_manager = self
        
        # Start WebSocket server in a separate thread
        self.server_thread = Thread(target=self._start_server, daemon=True)
        self.server_thread.start()
    
    def _start_server(self):
        """Start WebSocket server for WebRTC signaling"""
        async def handle_connection(websocket, path):
            connection_id = str(uuid.uuid4())
            
            # Store connection
            self.connections[connection_id] = {
                'websocket': websocket,
                'user_id': None,
                'session_id': None,
                'connected_at': datetime.utcnow()
            }
            
            logger.info(f"New WebSocket connection: {connection_id}")
            
            try:
                async for message in websocket:
                    await self._handle_message(connection_id, message)
            except websockets.exceptions.ConnectionClosed:
                logger.info(f"Connection closed: {connection_id}")
            except Exception as e:
                logger.error(f"WebSocket error: {e}")
            finally:
                await self._handle_disconnect(connection_id)
        
        # Start WebSocket server
        self.server = websockets.serve(handle_connection, "localhost", 8765)
        
        # Run the event loop
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(self.server)
        loop.run_forever()
    
    async def _handle_message(self, connection_id: str, message: str):
        """Handle incoming WebSocket message"""
        try:
            data = json.loads(message)
            message_type = data.get('type')
            
            if message_type == 'join_session':
                await self._handle_join_session(connection_id, data)
            elif message_type == 'leave_session':
                await self._handle_leave_session(connection_id)
            elif message_type in ['offer', 'answer', 'ice_candidate']:
                await self._handle_signaling(connection_id, data)
            elif message_type == 'chat_message':
                await self._handle_chat_message(connection_id, data)
            elif message_type == 'screen_share':
                await self._handle_screen_share(connection_id, data)
            else:
                logger.warning(f"Unknown message type: {message_type}")
                
        except json.JSONDecodeError:
            logger.error(f"Invalid JSON message from {connection_id}")
        except Exception as e:
            logger.error(f"Error handling message: {e}")
    
    async def _handle_join_session(self, connection_id: str, data: Dict):
        """Handle user joining a session"""
        session_id = data.get('session_id')
        user_id = data.get('user_id')
        
        if not session_id or not user_id:
            return
        
        # Update connection info
        if connection_id in self.connections:
            self.connections[connection_id]['user_id'] = user_id
            self.connections[connection_id]['session_id'] = session_id
        
        # Create session if doesn't exist
        if session_id not in self.sessions:
            self.sessions[session_id] = {
                'id': session_id,
                'participants': {},
                'host_id': user_id,
                'screen_sharer': None,
                'created_at': datetime.utcnow()
            }
        
        # Add participant to session
        self.sessions[session_id]['participants'][connection_id] = {
            'user_id': user_id,
            'joined_at': datetime.utcnow()
        }
        
        # Notify other participants
        await self._broadcast_to_session(session_id, {
            'type': 'user_joined',
            'user_id': user_id,
            'connection_id': connection_id,
            'participant_count': len(self.sessions[session_id]['participants'])
        }, exclude_connection=connection_id)
        
        # Send session info to new participant
        connection = self.connections.get(connection_id)
        if connection:
            await connection['websocket'].send(json.dumps({
                'type': 'session_joined',
                'session_id': session_id,
                'participant_count': len(self.sessions[session_id]['participants']),
                'host_id': self.sessions[session_id]['host_id'],
                'screen_sharer': self.sessions[session_id].get('screen_sharer')
            }))
    
    async def _handle_leave_session(self, connection_id: str):
        """Handle user leaving a session"""
        connection = self.connections.get(connection_id)
        if not connection or not connection['session_id']:
            return
        
        session_id = connection['session_id']
        user_id = connection['user_id']
        
        # Remove from session
        if session_id in self.sessions:
            self.sessions[session_id]['participants'].pop(connection_id, None)
            
            # Handle screen sharing
            if self.sessions[session_id].get('screen_sharer') == connection_id:
                self.sessions[session_id]['screen_sharer'] = None
                await self._broadcast_to_session(session_id, {
                    'type': 'screen_share_ended'
                })
            
            # Notify others
            await self._broadcast_to_session(session_id, {
                'type': 'user_left',
                'user_id': user_id,
                'connection_id': connection_id,
                'participant_count': len(self.sessions[session_id]['participants'])
            })
            
            # Clean up empty session
            if not self.sessions[session_id]['participants']:
                del self.sessions[session_id]
        
        # Update connection
        connection['session_id'] = None
        connection['user_id'] = None
    
    async def _handle_signaling(self, connection_id: str, data: Dict):
        """Handle WebRTC signaling messages"""
        connection = self.connections.get(connection_id)
        if not connection or not connection['session_id']:
            return
        
        # Relay message to other participants in the session
        await self._broadcast_to_session(connection['session_id'], {
            **data,
            'from_connection_id': connection_id,
            'from_user_id': connection['user_id']
        }, exclude_connection=connection_id)
    
    async def _handle_chat_message(self, connection_id: str, data: Dict):
        """Handle chat messages"""
        connection = self.connections.get(connection_id)
        if not connection or not connection['session_id']:
            return
        
        message = {
            'type': 'chat_message',
            'id': str(uuid.uuid4()),
            'user_id': connection['user_id'],
            'content': data.get('content', ''),
            'timestamp': datetime.utcnow().isoformat()
        }
        
        await self._broadcast_to_session(connection['session_id'], message)
    
    async def _handle_screen_share(self, connection_id: str, data: Dict):
        """Handle screen sharing"""
        connection = self.connections.get(connection_id)
        if not connection or not connection['session_id']:
            return
        
        session_id = connection['session_id']
        session = self.sessions.get(session_id)
        if not session:
            return
        
        action = data.get('action')  # 'start' or 'stop'
        
        if action == 'start':
            # End existing screen share if any
            if session.get('screen_sharer'):
                await self._broadcast_to_session(session_id, {
                    'type': 'screen_share_ended'
                })
            
            session['screen_sharer'] = connection_id
            await self._broadcast_to_session(session_id, {
                'type': 'screen_share_started',
                'connection_id': connection_id,
                'user_id': connection['user_id']
            })
            
        elif action == 'stop':
            if session.get('screen_sharer') == connection_id:
                session['screen_sharer'] = None
                await self._broadcast_to_session(session_id, {
                    'type': 'screen_share_ended'
                })
    
    async def _handle_disconnect(self, connection_id: str):
        """Handle WebSocket disconnection"""
        await self._handle_leave_session(connection_id)
        
        # Remove connection
        if connection_id in self.connections:
            del self.connections[connection_id]
        
        logger.info(f"Connection {connection_id} cleaned up")
    
    async def _broadcast_to_session(self, session_id: str, message: Dict, exclude_connection: str = None):
        """Broadcast message to all participants in a session"""
        session = self.sessions.get(session_id)
        if not session:
            return
        
        message_str = json.dumps(message)
        
        for participant_id in session['participants']:
            if participant_id != exclude_connection:
                participant_connection = self.connections.get(participant_id)
                if participant_connection:
                    try:
                        await participant_connection['websocket'].send(message_str)
                    except Exception as e:
                        logger.error(f"Error sending to {participant_id}: {e}")
    
    def get_session_info(self, session_id: str) -> Optional[Dict]:
        """Get session information"""
        session = self.sessions.get(session_id)
        if not session:
            return None
        
        return {
            'id': session['id'],
            'participant_count': len(session['participants']),
            'host_id': session['host_id'],
            'screen_share_active': session.get('screen_sharer') is not None,
            'created_at': session['created_at'].isoformat()
        }
    
    def get_all_sessions(self) -> Dict:
        """Get all active sessions"""
        return {
            session_id: self.get_session_info(session_id)
            for session_id in self.sessions
        }

# Global WebRTC manager instance
webrtc_manager = WebRTCManager()