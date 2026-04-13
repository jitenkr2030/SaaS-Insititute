import { createServer } from 'http';
import { Server as SocketIOServer } from 'socket.io';
import cors from 'cors';
import helmet from 'helmet';
import dotenv from 'dotenv';

dotenv.config();

const PORT = 3003;
const HTTP_PORT = 3003;

// Session storage (in production, use Redis or database)
const activeSessions = new Map();
const userSessions = new Map();

interface SessionParticipant {
    id: string;
    name: string;
    socketId: string;
    joinedAt: Date;
    role: 'host' | 'participant' | 'moderator';
    isMuted: boolean;
    isVideoOff: boolean;
}

interface LiveSession {
    id: string;
    title: string;
    hostId: string;
    participants: Map<string, SessionParticipant>;
    createdAt: Date;
    isRecording: boolean;
    settings: {
        allowScreenShare: boolean;
        requireHostApproval: boolean;
        maxParticipants: number;
    };
}

interface SignalingMessage {
    type: 'offer' | 'answer' | 'ice-candidate' | 'join-session' | 'leave-session' | 'session-joined' | 'participant-left' | 'new-participant' | 'chat-message' | 'raise-hand' | 'toggle-mute' | 'toggle-video' | 'start-recording' | 'stop-recording' | 'screen-share-started' | 'screen-share-stopped';
    sessionId?: string;
    userId?: string;
    to?: string;
    from?: string;
    data?: any;
    timestamp: Date;
}

class WebRTCSignalingServer {
    private io: SocketIOServer;
    private sessions: Map<string, LiveSession> = new Map();

    constructor() {
        const httpServer = createServer();
        
        // Apply security middleware
        httpServer.on('request', helmet());
        httpServer.on('request', cors());
        
        // Initialize Socket.IO
        this.io = new SocketIOServer(httpServer, {
            cors: {
                origin: process.env.ALLOWED_ORIGINS?.split(',') || ['http://localhost:3000'],
                methods: ['GET', 'POST']
            },
            transports: ['websocket', 'polling']
        });

        this.setupEventHandlers();
        
        // Start server
        httpServer.listen(PORT, () => {
            console.log(`WebRTC Signaling Server running on port ${PORT}`);
        });
    }

    private setupEventHandlers() {
        this.io.on('connection', (socket) => {
            console.log(`User connected: ${socket.id}`);

            // Handle joining a session
            socket.on('join-session', async (data) => {
                try {
                    const { session_id, user_id, user_name, role = 'participant' } = data;
                    
                    // Get or create session
                    let session = this.sessions.get(session_id);
                    if (!session) {
                        // In production, fetch from database
                        session = {
                            id: session_id,
                            title: `Session ${session_id}`,
                            hostId: user_id,
                            participants: new Map(),
                            createdAt: new Date(),
                            isRecording: false,
                            settings: {
                                allowScreenShare: true,
                                requireHostApproval: false,
                                maxParticipants: 50
                            }
                        };
                        this.sessions.set(session_id, session);
                    }

                    // Check if session is full
                    if (session.participants.size >= session.settings.maxParticipants) {
                        socket.emit('error', { message: 'Session is full' });
                        return;
                    }

                    // Add participant to session
                    const participant: SessionParticipant = {
                        id: user_id,
                        name: user_name,
                        socketId: socket.id,
                        joinedAt: new Date(),
                        role: role,
                        isMuted: false,
                        isVideoOff: false
                    };

                    session.participants.set(user_id, participant);
                    userSessions.set(socket.id, { session_id, user_id });

                    // Join socket room
                    socket.join(session_id);

                    // Notify existing participants
                    socket.to(session_id).emit('new-participant', {
                        participant: {
                            id: participant.id,
                            name: participant.name,
                            role: participant.role,
                            joinedAt: participant.joinedAt
                        }
                    });

                    // Send session info to new participant
                    socket.emit('session-joined', {
                        session: {
                            id: session.id,
                            title: session.title,
                            hostId: session.hostId,
                            isRecording: session.isRecording,
                            settings: session.settings
                        },
                        participants: Array.from(session.participants.values()).map(p => ({
                            id: p.id,
                            name: p.name,
                            role: p.role,
                            joinedAt: p.joinedAt,
                            isMuted: p.isMuted,
                            isVideoOff: p.isVideoOff
                        }))
                    });

                    console.log(`User ${user_name} joined session ${session_id}`);

                } catch (error) {
                    console.error('Error joining session:', error);
                    socket.emit('error', { message: 'Failed to join session' });
                }
            });

            // Handle WebRTC signaling
            socket.on('offer', (data) => {
                this.relayMessage(data, 'offer');
            });

            socket.on('answer', (data) => {
                this.relayMessage(data, 'answer');
            });

            socket.on('ice-candidate', (data) => {
                this.relayMessage(data, 'ice-candidate');
            });

            // Handle chat messages
            socket.on('chat-message', (data) => {
                try {
                    const { session_id, message, user_id, user_name } = data;
                    const userInfo = userSessions.get(socket.id);
                    
                    if (!userInfo || userInfo.session_id !== session_id) {
                        socket.emit('error', { message: 'Not authorized for this session' });
                        return;
                    }

                    const messageData = {
                        id: Date.now().toString(),
                        user_id,
                        user_name,
                        message,
                        timestamp: new Date()
                    };

                    // Broadcast to all participants in the session
                    this.io.to(session_id).emit('chat-message', messageData);

                    // In production, save to database
                    console.log(`Chat message in session ${session_id}: ${message}`);

                } catch (error) {
                    console.error('Error sending chat message:', error);
                    socket.emit('error', { message: 'Failed to send message' });
                }
            });

            // Handle hand raising
            socket.on('raise-hand', (data) => {
                try {
                    const { session_id, user_id } = data;
                    const userInfo = userSessions.get(socket.id);
                    
                    if (!userInfo || userInfo.session_id !== session_id) {
                        return;
                    }

                    const session = this.sessions.get(session_id);
                    if (session) {
                        const participant = session.participants.get(user_id);
                        if (participant) {
                            // Notify host and moderators
                            socket.to(session_id).emit('hand-raised', {
                                user_id,
                                user_name: participant.name,
                                timestamp: new Date()
                            });
                        }
                    }
                } catch (error) {
                    console.error('Error raising hand:', error);
                }
            });

            // Handle mute/unmute
            socket.on('toggle-mute', (data) => {
                try {
                    const { session_id, user_id, is_muted } = data;
                    this.updateParticipantState(session_id, user_id, { isMuted: is_muted });
                    
                    socket.to(session_id).emit('participant-updated', {
                        user_id,
                        is_muted,
                        timestamp: new Date()
                    });
                } catch (error) {
                    console.error('Error toggling mute:', error);
                }
            });

            // Handle video on/off
            socket.on('toggle-video', (data) => {
                try {
                    const { session_id, user_id, is_video_off } = data;
                    this.updateParticipantState(session_id, user_id, { isVideoOff: is_video_off });
                    
                    socket.to(session_id).emit('participant-updated', {
                        user_id,
                        is_video_off,
                        timestamp: new Date()
                    });
                } catch (error) {
                    console.error('Error toggling video:', error);
                }
            });

            // Handle recording
            socket.on('start-recording', (data) => {
                try {
                    const { session_id, user_id } = data;
                    const session = this.sessions.get(session_id);
                    
                    if (session && session.hostId === user_id) {
                        session.isRecording = true;
                        this.io.to(session_id).emit('recording-started', {
                            session_id,
                            timestamp: new Date()
                        });
                        
                        console.log(`Recording started for session ${session_id}`);
                    }
                } catch (error) {
                    console.error('Error starting recording:', error);
                }
            });

            socket.on('stop-recording', (data) => {
                try {
                    const { session_id, user_id } = data;
                    const session = this.sessions.get(session_id);
                    
                    if (session && session.hostId === user_id) {
                        session.isRecording = false;
                        this.io.to(session_id).emit('recording-stopped', {
                            session_id,
                            timestamp: new Date()
                        });
                        
                        console.log(`Recording stopped for session ${session_id}`);
                    }
                } catch (error) {
                    console.error('Error stopping recording:', error);
                }
            });

            // Handle screen sharing
            socket.on('start-screen-share', (data) => {
                try {
                    const { session_id, user_id } = data;
                    socket.to(session_id).emit('screen-share-started', {
                        user_id,
                        timestamp: new Date()
                    });
                } catch (error) {
                    console.error('Error starting screen share:', error);
                }
            });

            socket.on('stop-screen-share', (data) => {
                try {
                    const { session_id, user_id } = data;
                    socket.to(session_id).emit('screen-share-stopped', {
                        user_id,
                        timestamp: new Date()
                    });
                } catch (error) {
                    console.error('Error stopping screen share:', error);
                }
            });

            // Handle disconnection
            socket.on('disconnect', () => {
                try {
                    const userInfo = userSessions.get(socket.id);
                    if (userInfo) {
                        const { session_id, user_id } = userInfo;
                        const session = this.sessions.get(session_id);
                        
                        if (session) {
                            session.participants.delete(user_id);
                            
                            // Notify other participants
                            socket.to(session_id).emit('participant-left', {
                                user_id,
                                timestamp: new Date()
                            });

                            // Clean up empty sessions
                            if (session.participants.size === 0) {
                                this.sessions.delete(session_id);
                            }
                        }
                        
                        userSessions.delete(socket.id);
                    }
                    
                    console.log(`User disconnected: ${socket.id}`);

                } catch (error) {
                    console.error('Error handling disconnect:', error);
                }
            });
        });
    }

    private relayMessage(data: any, type: string) {
        try {
            const { session_id, to, from } = data;
            
            if (!session_id || !to || !from) {
                console.error('Invalid message data:', data);
                return;
            }

            // Find target participant's socket
            const session = this.sessions.get(session_id);
            if (session) {
                const targetParticipant = session.participants.get(to);
                if (targetParticipant) {
                    this.io.to(targetParticipant.socketId).emit(type, {
                        ...data,
                        timestamp: new Date()
                    });
                }
            }
        } catch (error) {
            console.error(`Error relaying ${type}:`, error);
        }
    }

    private updateParticipantState(sessionId: string, userId: string, updates: Partial<SessionParticipant>) {
        const session = this.sessions.get(sessionId);
        if (session) {
            const participant = session.participants.get(userId);
            if (participant) {
                Object.assign(participant, updates);
            }
        }
    }

    // Public methods for external access
    public getSession(sessionId: string): LiveSession | undefined {
        return this.sessions.get(sessionId);
    }

    public getActiveSessionsCount(): number {
        return this.sessions.size;
    }

    public getTotalParticipantsCount(): number {
        let total = 0;
        this.sessions.forEach(session => {
            total += session.participants.size;
        });
        return total;
    }
}

// Health check endpoint
const healthServer = createServer((req, res) => {
    if (req.url === '/health') {
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({
            status: 'healthy',
            timestamp: new Date().toISOString(),
            active_sessions: signalingServer.getActiveSessionsCount(),
            total_participants: signalingServer.getTotalParticipantsCount()
        }));
    } else {
        res.writeHead(404);
        res.end();
    }
});

healthServer.listen(HTTP_PORT + 1, () => {
    console.log(`Health check server running on port ${HTTP_PORT + 1}`);
});

// Start the signaling server
const signalingServer = new WebRTCSignalingServer();

// Graceful shutdown
process.on('SIGTERM', () => {
    console.log('Received SIGTERM, shutting down gracefully');
    process.exit(0);
});

process.on('SIGINT', () => {
    console.log('Received SIGINT, shutting down gracefully');
    process.exit(0);
});