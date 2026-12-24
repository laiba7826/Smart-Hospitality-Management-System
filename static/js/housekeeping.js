function cleanButton(room) {
  return `<button class="btn btn-primary btn-lg" data-clean="${room.id}" type="button">Mark cleaned</button>`;
}

function roomCard(room) {
  return `
    <div class="list-item">
      <div class="row between">
        <div>
          <strong style="font-size:1.25rem;">Room ${escapeHtml(room.number)}</strong>
          <div class="muted">${escapeHtml(room.room_type)} · ${money(room.price_per_night)}/night</div>
        </div>
        ${badge(room.status)}
      </div>
      <div class="row" style="margin-top:10px;">${cleanButton(room)}</div>
    </div>`;
}

async function loadAssigned() {
  const host = qs("assigned-list");
  try {
    const rooms = await api("/rooms/assigned/current");
    if (!rooms.length) {
      host.innerHTML = `<p class="empty">No rooms assigned to your queue right now.</p>`;
      return;
    }
    host.innerHTML = rooms.map(roomCard).join("");
  } catch (err) {
    host.innerHTML = `<p class="empty">${escapeHtml(err.message)}</p>`;
    toast(err.message, "error");
  }
}

async function loadRooms() {
  const board = qs("hk-rooms");
  const cleaningHost = qs("cleaning-list");
  try {
    const rooms = await api("/rooms");
    const needsCleaning = rooms.filter((r) => r.status === "NEEDS_CLEANING");
    cleaningHost.innerHTML = needsCleaning.length
      ? needsCleaning.map(roomCard).join("")
      : `<p class="empty">All rooms are clean.</p>`;
    board.innerHTML = rooms.map((r) => `
      <tr>
        <td><strong>${escapeHtml(r.number)}</strong></td>
        <td>${escapeHtml(r.room_type)}</td>
        <td>${badge(r.status)}</td>
        <td>${r.status === "NEEDS_CLEANING" ? cleanButton(r) : `<span class="muted">—</span>`}</td>
      </tr>`).join("");
  } catch (err) {
    board.innerHTML = `<tr><td colspan="4" class="empty">${escapeHtml(err.message)}</td></tr>`;
    cleaningHost.innerHTML = `<p class="empty">${escapeHtml(err.message)}</p>`;
    toast(err.message, "error");
  }
}

async function loadNotifications() {
  const host = qs("hk-notifications");
  try {
    const items = await api("/housekeeping/notifications");
    if (!items.length) {
      host.innerHTML = `<p class="empty">No housekeeping notifications yet.</p>`;
      return;
    }
    host.innerHTML = `<div class="list">` + items.map((n) => `
      <div class="list-item">
        <div class="row between">
          <div class="row">${badge(n.event)} ${badge(n.channel)}</div>
          <span class="muted small">${escapeHtml(formatTime(n.created_at))}</span>
        </div>
        <div>${escapeHtml(n.message)}</div>
      </div>`).join("") + `</div>`;
  } catch (err) {
    host.innerHTML = `<p class="empty">${escapeHtml(err.message)}</p>`;
    toast(err.message, "error");
  }
}

async function refreshAll() {
  await Promise.all([loadAssigned(), loadRooms(), loadNotifications()]);
}

async function markCleaned(roomId) {
  try {
    const room = await api(`/rooms/${roomId}/cleaned`, { method: "POST" });
    toast(`Room ${room.number} is now ${room.status.replaceAll("_", " ")}`, "success");
    await refreshAll();
  } catch (err) {
    toast(err.message, "error");
  }
}

function initHousekeeping() {
  ensureRole("housekeeping");
  qs("hk-refresh").addEventListener("click", () => {
    refreshAll().then(() => toast("Queue refreshed", "info"));
  });
  document.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-clean]");
    if (btn) markCleaned(btn.dataset.clean);
  });
  refreshAll();
}

initHousekeeping();
