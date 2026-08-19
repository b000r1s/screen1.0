from pathlib import Path
root=Path('/mnt/data/sft_edit')

client=(root/'client.js').read_text()
old="""const friendConnectedSound = new Audio('/sounds/friend_connected.wav');
const messageReceivedSound = new Audio('/sounds/message_received.wav');
friendConnectedSound.preload = 'auto';
messageReceivedSound.preload = 'auto';
friendConnectedSound.volume = 0.22;
messageReceivedSound.volume = 0.16;

function playSound(audio) {
  try {
    audio.currentTime = 0;
    const playPromise = audio.play();
    if (playPromise && typeof playPromise.catch === 'function') playPromise.catch(() => {});
  } catch {}
}

function unlockSounds() {
  [friendConnectedSound, messageReceivedSound].forEach((audio) => {
    audio.load();
  });
}
"""
new="""const friendConnectedSound = new Audio('/sounds/friend_connected.wav');
const messageReceivedSound = new Audio('/sounds/message_received.wav');
const messageSentSound = new Audio('/sounds/message_sent.wav');
[friendConnectedSound, messageReceivedSound, messageSentSound].forEach((audio) => {
  audio.preload = 'auto';
});
friendConnectedSound.volume = 0.22;
messageReceivedSound.volume = 0.16;
messageSentSound.volume = 0.12;

function playSound(audio) {
  try {
    // Use a fresh instance so a new notification never cuts off an existing one.
    const instance = audio.cloneNode(true);
    instance.volume = audio.volume;
    const playPromise = instance.play();
    if (playPromise && typeof playPromise.catch === 'function') playPromise.catch(() => {});
    instance.addEventListener('ended', () => instance.remove());
  } catch {}
}

function unlockSounds() {
  [friendConnectedSound, messageReceivedSound, messageSentSound].forEach((audio) => audio.load());
}
"""
assert old in client
client=client.replace(old,new)
client=client.replace("const copyBtn = document.getElementById('copyBtn');\n", "const copyBtn = document.getElementById('copyBtn');\nconst callCopyBtn = document.getElementById('callCopyBtn');\nconst deleteRoomBtn = document.getElementById('deleteRoomBtn');\n")
marker="""copyBtn.addEventListener('click', async () => {
  linkInput.select();
  try {
    await navigator.clipboard.writeText(linkInput.value);
  } catch {
    document.execCommand('copy');
  }
  copyBtn.textContent = 'Copied';
  setTimeout(() => (copyBtn.textContent = 'Copy'), 1500);
});
"""
insert=marker+"""
async function copyRoomLink(button) {
  const url = `${location.origin}${location.pathname}?room=${roomId}`;
  try {
    await navigator.clipboard.writeText(url);
  } catch {
    const helper = document.createElement('textarea');
    helper.value = url;
    helper.style.position = 'fixed';
    helper.style.opacity = '0';
    document.body.appendChild(helper);
    helper.select();
    document.execCommand('copy');
    helper.remove();
  }
  button.textContent = 'Copied';
  setTimeout(() => (button.textContent = 'Copy room link'), 1500);
}

callCopyBtn.addEventListener('click', () => copyRoomLink(callCopyBtn));

deleteRoomBtn.addEventListener('click', () => {
  if (!roomId) return;
  const confirmed = window.confirm('Delete this room? Both people will leave the room and the link will stop working.');
  if (!confirmed) return;
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ type: 'delete-room' }));
  }
  if (localStream) stopShare();
  if (pc) { try { pc.close(); } catch {} pc = null; }
  if (ws) { try { ws.close(); } catch {} ws = null; }
  roomId = null;
  connectedToPeer = false;
  serverConnected = false;
  history.replaceState(null, '', location.pathname);
  callScreen.classList.add('hidden');
  setupScreen.classList.remove('hidden');
  linkBox.classList.add('hidden');
  linkInput.value = '';
  chatMessages.innerHTML = '';
  setChatState('Offline');
});
"""
assert marker in client
client=client.replace(marker,insert)
client=client.replace("""      case 'chat':
        addMessage(msg.text, 'friend', msg.sentAt);
        playSound(messageReceivedSound);
        break;
""", """      case 'room-deleted':
        if (localStream) stopShare();
        if (pc) { try { pc.close(); } catch {} pc = null; }
        if (ws) { try { ws.close(); } catch {} ws = null; }
        connectedToPeer = false;
        serverConnected = false;
        roomId = null;
        history.replaceState(null, '', location.pathname);
        callScreen.classList.add('hidden');
        setupScreen.classList.remove('hidden');
        linkBox.classList.add('hidden');
        linkInput.value = '';
        chatMessages.innerHTML = '';
        setChatState('Offline');
        setStatus('Room deleted');
        break;

      case 'chat':
        addMessage(msg.text, 'friend', msg.sentAt);
        playSound(messageReceivedSound);
        break;
""")
client=client.replace("""  ws.send(JSON.stringify({ type: 'chat', text }));
  addMessage(text, 'me');
  chatInput.value = '';
""", """  ws.send(JSON.stringify({ type: 'chat', text }));
  addMessage(text, 'me');
  playSound(messageSentSound);
  chatInput.value = '';
""")
(root/'client.js').write_text(client)

server=(root/'server.js').read_text()
needle="""    if (msg.type === 'chat') {
"""
insert="""    if (msg.type === 'delete-room') {
      const deletingRoomId = ws.roomId;
      room.forEach((peer) => send(peer, { type: 'room-deleted' }));
      rooms.delete(deletingRoomId);
      room.forEach((peer) => {
        try { peer.close(4001, 'Room deleted'); } catch {}
      });
      return;
    }

    if (msg.type === 'chat') {
"""
assert needle in server
server=server.replace(needle,insert,1)
(root/'server.js').write_text(server)

html=(root/'index.html').read_text()
old="""      <button id="startShareBtn" class="btn primary">Share my screen</button>
      <button id="stopShareBtn" class="btn danger" disabled>Stop sharing</button>
"""
new="""      <button id="startShareBtn" class="btn primary">Share my screen</button>
      <button id="stopShareBtn" class="btn danger" disabled>Stop sharing</button>
      <button id="callCopyBtn" class="btn secondary">Copy room link</button>
      <button id="deleteRoomBtn" class="btn danger">Delete room</button>
"""
assert old in html
(root/'index.html').write_text(html.replace(old,new))

css=(root/'style.css').read_text()
css=css.replace(".controls .btn { flex: 1 1 100%; }", ".controls .btn { flex: 1 1 180px; }")
(root/'style.css').write_text(css)

# mirror client assets into public
(root/'public/client.js').write_text((root/'client.js').read_text())
(root/'public/index.html').write_text((root/'index.html').read_text())
(root/'public/style.css').write_text((root/'style.css').read_text())
