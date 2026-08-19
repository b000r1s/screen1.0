/**
 * Screen for Two signaling and chat server.
 *
 * The server serves the client, connects exactly two people in a room,
 * forwards WebRTC signaling messages, and relays chat messages only to the
 * other person in the same room.
 */

const express = require('express');
const http = require('http');
const WebSocket = require('ws');
const path = require('path');
const crypto = require('crypto');

const app = express();
app.use(express.static(path.join(__dirname, 'public')));

const server = http.createServer(app);
const wss = new WebSocket.Server({ server });

const rooms = new Map();

function send(ws, data) {
  if (ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify(data));
  }
}

function removePeerFromRoom(ws, { closeSocket = true } = {}) {
  const roomId = ws.roomId;
  if (!roomId || !rooms.has(roomId)) {
    if (closeSocket) { try { ws.close(1000, 'Left room'); } catch {} }
    ws.roomId = null;
    return;
  }

  const room = rooms.get(roomId);
  room.delete(ws);
  ws.roomId = null;

  room.forEach((peer) => send(peer, { type: 'peer-left' }));

  // If the host leaves but the room still exists, promote the remaining person.
  if (room.size > 0) {
    const remaining = [...room][0];
    if (!remaining.isHost) {
      remaining.isHost = true;
      send(remaining, { type: 'host-promoted' });
    }
  }

  if (room.size === 0) rooms.delete(roomId);
  if (closeSocket) { try { ws.close(1000, 'Left room'); } catch {} }
}

wss.on('connection', (ws) => {
  ws.roomId = null;
  ws.peerId = crypto.randomBytes(8).toString('hex');
  ws.isAlive = true;

  ws.on('pong', () => {
    ws.isAlive = true;
  });

  ws.isHost = false;
  ws.nick = 'Guest';
  ws.chatCount = 0;
  ws.chatCooldownUntil = 0;
  ws.muted = true;
  ws.speaking = false;

  ws.on('message', (raw) => {
    let msg;
    try {
      msg = JSON.parse(raw);
    } catch {
      return;
    }

    if (msg.type === 'join') {
      const roomId = String(msg.room || '').slice(0, 64);
      if (!roomId) return;

      if (!rooms.has(roomId)) rooms.set(roomId, new Set());
      const room = rooms.get(roomId);

      if (room.size >= 2) {
        send(ws, { type: 'room-full' });
        return;
      }

      const isFirst = room.size === 0;
      const hadPeer = room.size > 0;
      ws.roomId = roomId;
      ws.polite = !isFirst;
      ws.isHost = isFirst;
      ws.nick = String(msg.nick || 'Guest').trim().slice(0, 24) || 'Guest';

      room.add(ws);
      const existingPeer = [...room].find((peer) => peer !== ws);
      send(ws, {
        type: 'joined',
        peerId: ws.peerId,
        polite: ws.polite,
        hasPeer: hadPeer,
        isHost: ws.isHost,
        nick: ws.nick,
        peerNick: existingPeer ? existingPeer.nick : null,
        peerIsHost: existingPeer ? existingPeer.isHost : false,
        peerMuted: existingPeer ? existingPeer.muted : true,
        peerSpeaking: existingPeer ? existingPeer.speaking : false,
      });

      room.forEach((peer) => {
        if (peer !== ws) {
          send(peer, {
            type: 'peer-joined',
            peerId: ws.peerId,
            nick: ws.nick,
            isHost: ws.isHost,
            muted: ws.muted,
            speaking: ws.speaking,
          });
        }
      });
      return;
    }

    if (!ws.roomId) return;
    const room = rooms.get(ws.roomId);
    if (!room) return;

    if (msg.type === 'mic-state') {
      ws.muted = msg.muted !== false;
      if (ws.muted) ws.speaking = false;
      room.forEach((peer) => {
        if (peer !== ws) send(peer, { type: 'mic-state', muted: ws.muted });
      });
      return;
    }

    if (msg.type === 'speaking-state') {
      ws.speaking = !ws.muted && msg.speaking === true;
      room.forEach((peer) => {
        if (peer !== ws) send(peer, { type: 'speaking-state', speaking: ws.speaking });
      });
      return;
    }

    if (['offer', 'answer', 'ice-candidate'].includes(msg.type)) {
      room.forEach((peer) => {
        if (peer !== ws) send(peer, { ...msg, from: ws.peerId });
      });
      return;
    }

    if (msg.type === 'leave-room') {
      removePeerFromRoom(ws);
      return;
    }

    if (msg.type === 'delete-room') {
      if (!ws.isHost) {
        send(ws, { type: 'delete-denied' });
        return;
      }
      const deletingRoomId = ws.roomId;
      room.forEach((peer) => send(peer, { type: 'room-deleted' }));
      rooms.delete(deletingRoomId);
      room.forEach((peer) => {
        try { peer.close(4001, 'Room deleted'); } catch {}
      });
      return;
    }

    if (msg.type === 'chat') {
      const text = String(msg.text || '').trim().slice(0, 2000);
      if (!text) return;

      const now = Date.now();
      if (now < ws.chatCooldownUntil) {
        send(ws, { type: 'chat-cooldown', remaining: ws.chatCooldownUntil - now });
        return;
      }

      if (ws.chatCount >= 10) {
        ws.chatCount = 0;
        ws.chatCooldownUntil = now + 1000;
        send(ws, { type: 'chat-cooldown', remaining: 1000 });
        return;
      }

      ws.chatCount += 1;
      if (ws.chatCount === 10) {
        ws.chatCooldownUntil = now + 1000;
        send(ws, { type: 'chat-cooldown', remaining: 1000 });
      }

      room.forEach((peer) => {
        if (peer !== ws) {
          send(peer, {
            type: 'chat',
            text,
            from: ws.peerId,
            nick: ws.nick,
            sentAt: now,
          });
        }
      });
    }
  });

  ws.on('close', () => {
    if (ws.roomId) removePeerFromRoom(ws, { closeSocket: false });
  });
});

const interval = setInterval(() => {
  wss.clients.forEach((ws) => {
    if (ws.isAlive === false) return ws.terminate();
    ws.isAlive = false;
    ws.ping();
  });
}, 30000);

wss.on('close', () => clearInterval(interval));

const PORT = process.env.PORT || 3000;
server.listen(PORT, () => {
  console.log(`Screen for Two running on http://localhost:${PORT}`);
});
