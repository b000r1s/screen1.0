from pathlib import Path
p=Path('/mnt/data/sft_edit/client.js')
s=p.read_text()
# sound block replace
old="""const friendConnectedSound = new Audio('/sounds/friend_connected.wav');\nconst messageReceivedSound = new Audio('/sounds/message_received.wav');\nfriendConnectedSound.preload = 'auto';\nmessageReceivedSound.preload = 'auto';\nfriendConnectedSound.volume = 0.22;\nmessageReceivedSound.volume = 0.16;\n\nfunction playSound(audio) {\n  try {\n    audio.currentTime = 0;\n    const playPromise = audio.play();\n    if (playPromise && typeof playPromise.catch === 'function') playPromise.catch(() => {});\n  } catch {}\n}\n\nfunction unlockSounds() {\n  [friendConnectedSound, messageReceivedSound].forEach((audio) => {\n    audio.load();\n  });\n}\n"""
new="""const friendConnectedSound = new Audio('/sounds/friend_connected.wav');\nconst messageReceivedSound = new Audio('/sounds/message_received.wav');\nconst messageSentSound = new Audio('/sounds/message_sent.wav');\n[friendConnectedSound, messageReceivedSound, messageSentSound].forEach((audio) => {\n  audio.preload = 'auto';\n});\nfriendConnectedSound.volume = 0.22;\nmessageReceivedSound.volume = 0.16;\nmessageSentSound.volume = 0.12;\n\nfunction playSound(audio) {\n  try {\n    // Clone the audio so a new notification never cuts off a sound already playing.\n    const instance = audio.cloneNode(true);\n    instance.volume = audio.volume;\n    const playPromise = instance.play();\n    if (playPromise && typeof playPromise.catch === 'function') playPromise.catch(() => {});\n    instance.addEventListener('ended', () => instance.remove());\n  } catch {}\n}\n\nfunction unlockSounds() {\n  [friendConnectedSound, messageReceivedSound, messageSentSound].forEach((audio) => audio.load());\n}\n"""
assert old in s
s=s.replace(old,new)
# add controls refs
s=s.replace("const copyBtn = document.getElementById('copyBtn');\n", "const copyBtn = document.getElementById('copyBtn');\nconst callCopyBtn = document.getElementById('callCopyBtn');\nconst deleteRoomBtn = document.getElementById('deleteRoomBtn');\n")
# create share helper + delete button handlers after copy listener
marker="""copyBtn.addEventListener('click', async () => {\n  linkInput.select();\n  try {\n    await navigator.clipboard.writeText(linkInput.value);\n  } catch {\n    document.execCommand('copy');\n  }\n  copyBtn.textContent = 'Copied';\n  setTimeout(() => (copyBtn.textContent = 'Copy'), 1500);\n});\n"""
replacement=marker+"""\nasync function copyRoomLink(button) {\n  const url = `${location.origin}${location.pathname}?room=${roomId}`;\n  try {\n    await navigator.clipboard.writeText(url);\n  } catch {\n    const helper = document.createElement('textarea');\n    helper.value = url;\n    helper.style.position = 'fixed';\n    helper.style.opacity = '0';\n    document.body.appendChild(helper);\n    helper.select();\n    document.execCommand('copy');\n    helper.remove();\n  }\n  button.textContent = 'Copied';\n  setTimeout(() => (button.textContent = 'Copy room link'), 1500);\n}\n\ncallCopyBtn.addEventListener('click', () => copyRoomLink(callCopyBtn));\n\ndeleteRoomBtn.addEventListener('click', () => {\n  if (!roomId) return;\n  const confirmed = window.confirm('Delete this room? Both people will leave the room and the link will stop working.');\n  if (!confirmed) return;\n  if (ws && ws.readyState === WebSocket.OPEN) {\n    ws.send(JSON.stringify({ type: 'delete-room' }));\n  }\n  if (localStream) stopShare();\n  if (pc) { try { pc.close(); } catch {} pc = null; }\n  if (ws) { try { ws.close(); } catch {} ws = null; }\n  roomId = null;\n  connectedToPeer = false;\n  serverConnected = false;\n  history.replaceState(null, '', location.pathname);\n  callScreen.classList.add('hidden');\n  setupScreen.classList.remove('hidden');\n  linkBox.classList.add('hidden');\n  linkInput.value = '';\n  chatMessages.innerHTML = '';\n  setChatState('Offline');\n});\n"""
assert marker in s
s=s.replace(marker,replacement)
# server room-closed and delete handler inserted before chat block
needle="""    if (msg.type === 'chat') {\n"""
insert="""    if (msg.type === 'delete-room') {\n      room.forEach((peer) => {\n        send(peer, { type: 'room-deleted' });\n      });\n      rooms.delete(ws.roomId);\n      room.forEach((peer) => {\n        try { peer.close(4001, 'Room deleted'); } catch {}\n      });\n      return;\n    }\n\n    if (msg.type === 'chat') {\n"""
assert needle in s
s=s.replace(needle,insert,1)
# add room-deleted case before chat case
needle="""      case 'chat':\n"""
insert="""      case 'room-deleted':\n        if (localStream) stopShare();\n        if (pc) { try { pc.close(); } catch {} pc = null; }\n        connectedToPeer = false;\n        serverConnected = false;\n        roomId = null;\n        history.replaceState(null, '', location.pathname);\n        callScreen.classList.add('hidden');\n        setupScreen.classList.remove('hidden');\n        linkBox.classList.add('hidden');\n        linkInput.value = '';\n        chatMessages.innerHTML = '';\n        setStatus('Room deleted');\n        setChatState('Offline');\n        addSystemMessage('This room was deleted.');\n        break;\n\n      case 'chat':\n"""
assert needle in s
s=s.replace(needle,insert,1)
# play sent sound
s=s.replace("""  ws.send(JSON.stringify({ type: 'chat', text }));\n  addMessage(text, 'me');\n""", """  ws.send(JSON.stringify({ type: 'chat', text }));\n  addMessage(text, 'me');\n  playSound(messageSentSound);\n""")
p.write_text(s)

p=Path('/mnt/data/sft_edit/index.html')
s=p.read_text()
old="""      <button id="startShareBtn" class="btn primary">Share my screen</button>\n      <button id="stopShareBtn" class="btn danger" disabled>Stop sharing</button>\n"""
new="""      <button id="startShareBtn" class="btn primary">Share my screen</button>\n      <button id="stopShareBtn" class="btn danger" disabled>Stop sharing</button>\n      <button id="callCopyBtn" class="btn secondary">Copy room link</button>\n      <button id="deleteRoomBtn" class="btn danger">Delete room</button>\n"""
assert old in s
s=s.replace(old,new)
p.write_text(s)

# mirror public copies
Path('/mnt/data/sft_edit/public/client.js').write_text(Path('/mnt/data/sft_edit/client.js').read_text())
Path('/mnt/data/sft_edit/public/index.html').write_text(Path('/mnt/data/sft_edit/index.html').read_text())
Path('/mnt/data/sft_edit/public/style.css').write_text(Path('/mnt/data/sft_edit/style.css').read_text())
