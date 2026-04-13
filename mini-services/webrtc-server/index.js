const express = require('express');
const WebSocket = require('ws');
const cors = require('cors');
const { v4: uuidv4 } = require('uuid');
const http = require('http');

const app = express();
const server = http.createServer(app);
const wss = new WebSocket.Server({ server });

app.use(cors());
app.use(express.json());

// Store active sessions and connections
const sessions = new Map();
const connections = new Map();

// WebSocket connection handler
wss.on('connection', (ws, req) => {
    const connectionId = uuidv4();
    connections.set(connectionId, {
        ws,
        userId: null,
        sessionId: null,
        isScreenSharing: false
    });

    console.log(`New connection: ${connectionId}`);

    ws.on('message', (message) => {
        try {
            const data = JSON.parse(message);
            handleWebSocketMessage(connectionId, data);
        } catch (error) {
            console.error('Invalid JSON message:', error);
        }
    });

    ws.on('close', () => {
        handleDisconnect(connectionId);
    });

    ws.on('error', (error) => {
        console.error('WebSocket error:', error);
        handleDisconnect(connectionId);
    });
});

function handleWebSocketMessage(connectionId, data) {
    const connection = connections.get(connectionId);
    if (!connection) return;

    switch (data.type) {
        case 'join_session':
            handleJoinSession(connectionId, data);
            break;
        case 'leave_session':
            handleLeaveSession(connectionId);
            break;
        case 'offer':
        case 'answer':
        case 'ice_candidate':
            handleSignaling(connectionId, data);
            break;
        case 'chat_message':
            handleChatMessage(connectionId, data);
            break;
        case 'screen_share_start':
            handleScreenShareStart(connectionId);
            break;
        case 'screen_share_stop':
            handleScreenShareStop(connectionId);
            break;
        case 'raise_hand':
            handleRaiseHand(connectionId, data);
            break;
        case 'mute_user':
            handleMuteUser(connectionId, data);
            break;
        default:
            console.log('Unknown message type:', data.type);
    }
}

function handleJoinSession(connectionId, data) {
    const connection = connections.get(connectionId);
    const { sessionId, userId } = data;

    // Leave current session if any
    if (connection.sessionId) {
        handleLeaveSession(connectionId);
    }

    // Join new session
    connection.sessionId = sessionId;
    connection.userId = userId;

    if (!sessions.has(sessionId)) {
        sessions.set(sessionId, {
            id: sessionId,
            participants: new Map(),
            hostId: userId,
            screenShareId: null,
            raisedHands: new Set(),
            mutedUsers: new Set()
        });
    }

    const session = sessions.get(sessionId);
    session.participants.set(connectionId, {
        userId,
        connectionId,
        joinedAt: new Date()
    });

    // Notify others in the session
    broadcastToSession(sessionId, {
        type: 'user_joined',
        userId,
        connectionId,
        participantCount: session.participants.size
    }, connectionId);

    // Send current session info to the new user
    connection.ws.send(JSON.stringify({
        type: 'session_joined',
        sessionId,
        participantCount: session.participants.size,
        hostId: session.hostId,
        screenShareId: session.screenShareId,
        participants: Array.from(session.participants.values())
    }));
}

function handleLeaveSession(connectionId) {
    const connection = connections.get(connectionId);
    if (!connection || !connection.sessionId) return;

    const session = sessions.get(connection.sessionId);
    if (session) {
        session.participants.delete(connectionId);
        
        // Handle screen sharing
        if (session.screenShareId === connectionId) {
            session.screenShareId = null;
            broadcastToSession(connection.sessionId, {
                type: 'screen_share_ended'
            });
        }

        // Notify others
        broadcastToSession(connection.sessionId, {
            type: 'user_left',
            userId: connection.userId,
            connectionId,
            participantCount: session.participants.size
        });

        // Clean up empty sessions
        if (session.participants.size === 0) {
            sessions.delete(connection.sessionId);
        }
    }

    connection.sessionId = null;
    connection.userId = null;
}

function handleSignaling(connectionId, data) {
    const connection = connections.get(connectionId);
    if (!connection || !connection.sessionId) return;

    // Relay signaling messages to other participants in the session
    broadcastToSession(connection.sessionId, {
        ...data,
        fromConnectionId: connectionId,
        fromUserId: connection.userId
    }, connectionId);
}

function handleChatMessage(connectionId, data) {
    const connection = connections.get(connectionId);
    if (!connection || !connection.sessionId) return;

    const message = {
        type: 'chat_message',
        id: uuidv4(),
        userId: connection.userId,
        content: data.content,
        timestamp: new Date().toISOString()
    };

    broadcastToSession(connection.sessionId, message);
}

function handleScreenShareStart(connectionId) {
    const connection = connections.get(connectionId);
    if (!connection || !connection.sessionId) return;

    const session = sessions.get(connection.sessionId);
    if (session) {
        // End existing screen share if any
        if (session.screenShareId) {
            broadcastToSession(connection.sessionId, {
                type: 'screen_share_ended'
            });
        }

        session.screenShareId = connectionId;
        connection.isScreenSharing = true;

        broadcastToSession(connection.sessionId, {
            type: 'screen_share_started',
            connectionId,
            userId: connection.userId
        });
    }
}

function handleScreenShareStop(connectionId) {
    const connection = connections.get(connectionId);
    if (!connection || !connection.sessionId) return;

    const session = sessions.get(connection.sessionId);
    if (session && session.screenShareId === connectionId) {
        session.screenShareId = null;
        connection.isScreenSharing = false;

        broadcastToSession(connection.sessionId, {
            type: 'screen_share_ended'
        });
    }
}

function handleRaiseHand(connectionId, data) {
    const connection = connections.get(connectionId);
    if (!connection || !connection.sessionId) return;

    const session = sessions.get(connection.sessionId);
    if (session) {
        if (data.raised) {
            session.raisedHands.add(connectionId);
        } else {
            session.raisedHands.delete(connectionId);
        }

        broadcastToSession(connection.sessionId, {
            type: 'hand_raised',
            connectionId,
            userId: connection.userId,
            raised: data.raised
        });
    }
}

function handleMuteUser(connectionId, data) {
    const connection = connections.get(connectionId);
    if (!connection || !connection.sessionId) return;

    const session = sessions.get(connection.sessionId);
    if (session && connection.userId === session.hostId) {
        const targetConnectionId = data.connectionId;
        if (data.muted) {
            session.mutedUsers.add(targetConnectionId);
        } else {
            session.mutedUsers.delete(targetConnectionId);
        }

        // Send mute command to target user
        const targetConnection = connections.get(targetConnectionId);
        if (targetConnection) {
            targetConnection.ws.send(JSON.stringify({
                type: 'mute_command',
                muted: data.muted,
                byHost: true
            }));
        }

        // Notify others
        broadcastToSession(connection.sessionId, {
            type: 'user_muted',
            connectionId: targetConnectionId,
            muted: data.muted,
            byHost: connection.userId
        });
    }
}

function broadcastToSession(sessionId, message, excludeConnectionId = null) {
    const session = sessions.get(sessionId);
    if (!session) return;

    session.participants.forEach((participant, connectionId) => {
        if (connectionId !== excludeConnectionId) {
            const connection = connections.get(connectionId);
            if (connection && connection.ws.readyState === WebSocket.OPEN) {
                connection.ws.send(JSON.stringify(message));
            }
        }
    });
}

function handleDisconnect(connectionId) {
    const connection = connections.get(connectionId);
    if (connection) {
        handleLeaveSession(connectionId);
        connections.delete(connectionId);
    }
    console.log(`Connection closed: ${connectionId}`);
}

// REST API endpoints
app.get('/health', (req, res) => {
    res.json({ status: 'healthy', connections: connections.size, sessions: sessions.size });
});

app.get('/sessions/:sessionId', (req, res) => {
    const session = sessions.get(req.params.sessionId);
    if (!session) {
        return res.status(404).json({ error: 'Session not found' });
    }

    res.json({
        id: session.id,
        participantCount: session.participants.size,
        hostId: session.hostId,
        screenShareActive: !!session.screenShareId,
        raisedHands: Array.from(session.raisedHands),
        mutedUsers: Array.from(session.mutedUsers)
    });
});

app.post('/sessions/:sessionId/mute', (req, res) => {
    const { connectionId, muted } = req.body;
    const session = sessions.get(req.params.sessionId);
    
    if (!session) {
        return res.status(404).json({ error: 'Session not found' });
    }

    const connection = connections.get(connectionId);
    if (!connection) {
        return res.status(404).json({ error: 'Connection not found' });
    }

    if (muted) {
        session.mutedUsers.add(connectionId);
    } else {
        session.mutedUsers.delete(connectionId);
    }

    connection.ws.send(JSON.stringify({
        type: 'mute_command',
        muted,
        byHost: true
    }));

    res.json({ success: true });
});

const PORT = process.env.PORT || 3002;
server.listen(PORT, () => {
    console.log(`WebRTC signaling server running on port ${PORT}`);
});

// Graceful shutdown
process.on('SIGTERM', () => {
    console.log('SIGTERM received, shutting down gracefully');
    server.close(() => {
        console.log('Server closed');
        process.exit(0);
    });
});

process.on('SIGINT', () => {
    console.log('SIGINT received, shutting down gracefully');
    server.close(() => {
        console.log('Server closed');
        process.exit(0);
    });
});