#!/usr/bin/env python3
"""
WebRTC Signaling Server for Live Sessions
Handles real-time communication between participants in live sessions
"""

import asyncio
import websockets
import json
import logging
from datetime import datetime
from typing import Dict, Set, Optional
import uuid

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SignalingServer:
    def __init__(self):
        # Store active connections and sessions
        self.connections: Dict[str, websockets.WebSocketServerProtocol] = {}
        self.sessions: Dict[str, Set[str]] = {}  # session_id -> set of connection_ids
        self.user_sessions: Dict[str, str] = {}  # connection_id -> session_id
        self.user_info: Dict[str, Dict] = {}  # connection_id -> user info
        
    async def register_connection(self, websocket, connection_id: str):
        """Register a new WebSocket connection"""
        self.connections[connection_id] = websocket
        logger.info(f"Connection {connection_id} registered")
        
    async def unregister_connection(self, connection_id: str):
        """Unregister a WebSocket connection"""
        if connection_id in self.connections:
            del self.connections[connection_id]
        
        # Remove from session
        if connection_id in self.user_sessions:
            session_id = self.user_sessions[connection_id]
            if session_id in self.sessions:
                self.sessions[session_id].discard(connection_id)
                if not self.sessions[session_id]:
                    del self.sessions[session_id]
            
            del self.user_sessions[connection_id]
        
        # Remove user info
        if connection_id in self.user_info:
            del self.user_info[connection_id]
        
        logger.info(f"Connection {connection_id} unregistered")
    
    async def join_session(self, connection_id: str, session_id: str, user_info: Dict):
        """Add user to a session"""
        if session_id not in self.sessions:
            self.sessions[session_id] = set()
        
        self.sessions[session_id].add(connection_id)
        self.user_sessions[connection_id] = session_id
        self.user_info[connection_id] = user_info
        
        # Notify other participants
        await self.broadcast_to_session(session_id, {
            'type': 'user-joined',
            'userId': user_info.get('userId'),
            'username': user_info.get('username'),
            'connectionId': connection_id
        }, exclude=connection_id)
        
        logger.info(f"User {user_info.get('username')} joined session {session_id}")
    
    async def leave_session(self, connection_id: str):
        """Remove user from session"""
        if connection_id in self.user_sessions:
            session_id = self.user_sessions[connection_id]
            user_info = self.user_info.get(connection_id, {})
            
            if session_id in self.sessions:
                self.sessions[session_id].discard(connection_id)
                
                # Notify other participants
                await self.broadcast_to_session(session_id, {
                    'type': 'user-left',
                    'userId': user_info.get('userId'),
                    'username': user_info.get('username'),
                    'connectionId': connection_id
                })
                
                if not self.sessions[session_id]:
                    del self.sessions[session_id]
            
            del self.user_sessions[connection_id]
            logger.info(f"User {user_info.get('username')} left session")
    
    async def broadcast_to_session(self, session_id: str, message: Dict, exclude: str = None):
        """Broadcast message to all participants in a session"""
        if session_id not in self.sessions:
            return
        
        message_str = json.dumps(message)
        disconnected = set()
        
        for connection_id in self.sessions[session_id]:
            if exclude and connection_id == exclude:
                continue
            
            if connection_id in self.connections:
                try:
                    await self.connections[connection_id].send(message_str)
                except websockets.exceptions.ConnectionClosed:
                    disconnected.add(connection_id)
                except Exception as e:
                    logger.error(f"Error sending to {connection_id}: {e}")
                    disconnected.add(connection_id)
        
        # Clean up disconnected connections
        for connection_id in disconnected:
            await self.unregister_connection(connection_id)
    
    async def handle_signaling(self, connection_id: str, message: Dict):
        """Handle WebRTC signaling messages"""
        session_id = self.user_sessions.get(connection_id)
        if not session_id:
            logger.warning(f"Connection {connection_id} not in any session")
            return
        
        message_type = message.get('type')
        
        if message_type in ['offer', 'answer', 'ice-candidate']:
            # Relay signaling messages to target user
            target_connection_id = message.get('targetConnectionId')
            if target_connection_id and target_connection_id in self.connections:
                try:
                    await self.connections[target_connection_id].send(json.dumps(message))
                except Exception as e:
                    logger.error(f"Error relaying signaling message: {e}")
        
        elif message_type == 'chat':
            # Handle chat messages
            user_info = self.user_info.get(connection_id, {})
            chat_message = {
                'type': 'chat',
                'message': message.get('message'),
                'username': user_info.get('username', 'Anonymous'),
                'userId': user_info.get('userId'),
                'timestamp': datetime.utcnow().isoformat()
            }
            
            await self.broadcast_to_session(session_id, chat_message, exclude=connection_id)
            
            # Also send back to sender for their own chat display
            if connection_id in self.connections:
                await self.connections[connection_id].send(json.dumps(chat_message))
        
        elif message_type == 'hand-raise':
            # Handle hand raise/lower
            user_info = self.user_info.get(connection_id, {})
            hand_message = {
                'type': 'hand-raise',
                'userId': user_info.get('userId'),
                'username': user_info.get('username'),
                'raised': message.get('raised', False)
            }
            
            await self.broadcast_to_session(session_id, hand_message, exclude=connection_id)
        
        elif message_type == 'screen-share':
            # Handle screen sharing status
            user_info = self.user_info.get(connection_id, {})
            screen_message = {
                'type': 'screen-share',
                'userId': user_info.get('userId'),
                'username': user_info.get('username'),
                'sharing': message.get('sharing', False)
            }
            
            await self.broadcast_to_session(session_id, screen_message)
        
        elif message_type == 'recording':
            # Handle recording status (host only)
            user_info = self.user_info.get(connection_id, {})
            if user_info.get('role') == 'host':
                recording_message = {
                    'type': 'recording',
                    'recording': message.get('recording', False),
                    'startedBy': user_info.get('username')
                }
                
                await self.broadcast_to_session(session_id, recording_message)

# Global signaling server instance
signaling_server = SignalingServer()

async def handle_client(websocket, path):
    """Handle individual client connections"""
    connection_id = str(uuid.uuid4())
    
    try:
        # Register connection
        await signaling_server.register_connection(websocket, connection_id)
        
        # Handle messages
        async for message in websocket:
            try:
                data = json.loads(message)
                message_type = data.get('type')
                
                if message_type == 'join':
                    # Join session
                    await signaling_server.join_session(
                        connection_id,
                        data.get('sessionId'),
                        {
                            'userId': data.get('userId'),
                            'username': data.get('username', 'Anonymous'),
                            'role': data.get('role', 'participant')
                        }
                    )
                    
                    # Send session info
                    session_participants = []
                    session_id = data.get('sessionId')
                    if session_id in signaling_server.sessions:
                        for participant_id in signaling_server.sessions[session_id]:
                            if participant_id != connection_id and participant_id in signaling_server.user_info:
                                session_participants.append(signaling_server.user_info[participant_id])
                    
                    await websocket.send(json.dumps({
                        'type': 'session-joined',
                        'connectionId': connection_id,
                        'participants': session_participants
                    }))
                
                elif message_type == 'leave':
                    # Leave session
                    await signaling_server.leave_session(connection_id)
                
                else:
                    # Handle signaling messages
                    await signaling_server.handle_signaling(connection_id, data)
                    
            except json.JSONDecodeError:
                logger.error(f"Invalid JSON from {connection_id}")
            except Exception as e:
                logger.error(f"Error handling message from {connection_id}: {e}")
    
    except websockets.exceptions.ConnectionClosed:
        logger.info(f"Connection {connection_id} closed")
    except Exception as e:
        logger.error(f"Error with connection {connection_id}: {e}")
    finally:
        # Clean up
        await signaling_server.unregister_connection(connection_id)

async def main():
    """Start the signaling server"""
    # Use port 8765 for signaling
    host = "0.0.0.0"
    port = 8765
    
    logger.info(f"Starting WebRTC signaling server on {host}:{port}")
    
    async with websockets.serve(handle_client, host, port):
        logger.info("Signaling server started successfully")
        await asyncio.Future()  # Run forever

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Signaling server stopped")
    except Exception as e:
        logger.error(f"Signaling server error: {e}")