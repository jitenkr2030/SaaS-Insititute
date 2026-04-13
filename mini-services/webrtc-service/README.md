# WebRTC Signaling Service

This service provides WebRTC signaling capabilities for live video sessions.

## Features

- Real-time video/audio communication
- Session management
- Chat functionality
- Screen sharing
- Recording controls
- Participant management
- Hand raising
- Mute/unmute controls

## API Endpoints

### Health Check
- `GET http://localhost:3004/health` - Service health status

### Socket.IO Events

#### Client to Server
- `join-session` - Join a live session
- `offer` - WebRTC offer
- `answer` - WebRTC answer
- `ice-candidate` - ICE candidate
- `chat-message` - Send chat message
- `raise-hand` - Raise hand
- `toggle-mute` - Toggle microphone
- `toggle-video` - Toggle camera
- `start-recording` - Start recording
- `stop-recording` - Stop recording
- `start-screen-share` - Start screen sharing
- `stop-screen-share` - Stop screen sharing

#### Server to Client
- `session-joined` - Session joined successfully
- `new-participant` - New participant joined
- `participant-left` - Participant left
- `chat-message` - Chat message received
- `hand-raised` - Hand raised notification
- `participant-updated` - Participant state changed
- `recording-started` - Recording started
- `recording-stopped` - Recording stopped
- `screen-share-started` - Screen sharing started
- `screen-share-stopped` - Screen sharing stopped
- `error` - Error occurred

## Environment Variables

```
ALLOWED_ORIGINS=http://localhost:3000,https://yourdomain.com
```

## Development

```bash
bun run dev
```

## Production

```bash
bun run start
```

## Architecture

The service uses Socket.IO for real-time communication and maintains session state in memory. In production, consider using Redis for session storage and implementing proper authentication.