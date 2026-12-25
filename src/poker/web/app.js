let socket = null;
let joined = false;
let currentState = null;

const $ = (id) => document.getElementById(id);

function values() {
  return {
    roomId: $("room-id").value.trim().toUpperCase(),
    playerId: $("player-id").value.trim(),
    name: $("player-name").value.trim(),
  };
}

function setMessage(message, error = false) {
  $("message").textContent = message;
  $("message").style.color = error ? "#ffaaa5" : "";
}

function connect(onOpen) {
  if (socket && socket.readyState === WebSocket.OPEN) {
    onOpen();
    return;
  }
  socket = new WebSocket("ws://127.0.0.1:8765");
  socket.onopen = () => {
    $("connection-status").textContent = "Connected";
    $("connection-status").className = "status-pill online";
    setMessage("Connected to the poker server.");
    onOpen();
  };
  socket.onmessage = (event) => handleMessage(JSON.parse(event.data));
  socket.onerror = () => setMessage("Could not connect to the WebSocket server.", true);
  socket.onclose = () => {
    joined = false;
    $("disconnect-button").disabled = true;
    $("create-button").disabled = false;
    $("join-button").disabled = false;
    $("connection-status").textContent = "Offline";
    $("connection-status").className = "status-pill offline";
  };
}

function send(message) {
  if (!socket || socket.readyState !== WebSocket.OPEN) {
    setMessage("Connect to the server first.", true);
    return;
  }
  socket.send(JSON.stringify(message));
}

function createRoom() {
  const { roomId } = values();
  connect(() => send({ type: "create_room", room_id: roomId }));
}

function joinRoom() {
  if (joined) {
    setMessage("This tab is already a player. Use another tab for another player.", true);
    return;
  }
  const { roomId, playerId, name } = values();
  connect(() => send({ type: "join", room_id: roomId, player_id: playerId, name }));
}

function startHand() {
  send({ type: "start" });
}

function resetConnection() {
  if (socket) {
    socket.close();
  }
  currentState = null;
  joined = false;
  setMessage("Connection reset. You can join as a new player.");
  $("disconnect-button").disabled = true;
  $("create-button").disabled = false;
  $("join-button").disabled = false;
}

function sendAction(action) {
  const amount = Number($("amount").value);
  const message = { type: "action", action };
  if (action === "bet" || action === "raise") {
    if (!Number.isInteger(amount) || amount <= 0) {
      setMessage("Enter a positive whole-number amount first.", true);
      return;
    }
    message.amount = amount;
  }
  send(message);
}

function handleMessage(message) {
  if (message.type === "room_created") {
    setMessage(`Room ${message.data.room_id} created. Joining...`);
    joinRoom();
    return;
  }
  if (message.type === "error") {
    setMessage(message.message, true);
    return;
  }
  if (message.type === "state") {
    joined = true;
    $("disconnect-button").disabled = false;
    $("create-button").disabled = true;
    $("join-button").disabled = true;
    currentState = message.data;
    render(currentState);
  }
}

function render(state) {
  $("room-label").textContent = `Room ${state.room_id}`;
  $("state-label").textContent = state.state.replaceAll("_", " ").toUpperCase();
  $("pot").textContent = state.pot;
  renderCards($("board"), state.board, false);

  $("players").replaceChildren(...state.players.map((player) => {
    const card = document.createElement("article");
    card.className = `player-card${player.is_current_player ? " current" : ""}${player.is_active ? "" : " folded"}`;
    const status = player.is_active ? (player.is_all_in ? "ALL-IN" : "ACTIVE") : "FOLDED";
    card.innerHTML = `
      <div class="player-header">
        <span class="player-name">${escapeHtml(player.name)}</span>
        <span class="player-stack">${player.stack} chips</span>
      </div>
      <div class="player-meta">Seat ${player.seat} · ${status}${player.is_current_player ? " · ACTING" : ""}</div>
      <div class="cards"></div>
    `;
    renderCards(card.querySelector(".cards"), player.hole_cards, player.hole_cards.length === 0 && player.is_active);
    return card;
  }));

  const current = state.players.find((player) => player.player_id === state.current_player_id);
  const me = state.players.find((player) => player.seat === state.your_seat);
  const isMyTurn = state.current_player_id === values().playerId;
  if (state.state === "complete") {
    $("turn-label").textContent = `Winner(s): ${state.winners.join(", ") || "none"}`;
  } else if (isMyTurn && me) {
    $("turn-label").textContent = me.amount_to_call > 0 ? `Your turn — call ${me.amount_to_call}` : "Your turn — check or bet";
  } else {
    $("turn-label").textContent = current ? `Waiting for ${current.name}` : "Waiting for the hand to begin";
  }

  $("start-button").disabled = !joined || state.state !== "dealing";
  document.querySelectorAll("[data-action]").forEach((button) => {
    button.disabled = !isMyTurn || state.state === "complete";
  });
  $("amount").disabled = !isMyTurn || state.state === "complete";
}

function renderCards(container, cards, hidden) {
  container.replaceChildren();
  if (!cards.length && hidden) {
    for (let index = 0; index < 2; index += 1) {
      const card = document.createElement("span");
      card.className = "card hidden";
      card.textContent = "♦";
      container.appendChild(card);
    }
    return;
  }
  if (!cards.length) {
    container.classList.add("empty");
    container.textContent = "No cards";
    return;
  }
  container.classList.remove("empty");
  cards.forEach((value) => {
    const card = document.createElement("span");
    card.className = `card${/[hd]/.test(value.slice(-1)) ? " red" : ""}`;
    card.textContent = value;
    container.appendChild(card);
  });
}

function escapeHtml(value) {
  return value.replace(/[&<>'"]/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;",
  }[character]));
}

$("create-button").addEventListener("click", createRoom);
$("join-button").addEventListener("click", joinRoom);
$("start-button").addEventListener("click", startHand);
$("disconnect-button").addEventListener("click", resetConnection);
document.querySelectorAll("[data-action]").forEach((button) => {
  button.addEventListener("click", () => sendAction(button.dataset.action));
});
