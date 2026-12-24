let catalog = null;
let activeBooking = null;

const ACTION_LABELS = {
  pay: "Take payment",
  room_ready: "Mark room ready",
  check_in: "Check in",
  check_out: "Check out",
  cancel: "Cancel booking",
};

async function loadCatalog() {
  catalog = await api("/catalog");
  qs("d-room-type").innerHTML = Object.entries(catalog.room_rates)
    .map(([type, rate]) => `<option value="${type}">${type} — ${money(rate)}/night</option>`)
    .join("");
  rootAddOnChecks();
  qs("d-package").innerHTML = `<option value="">No package</option>` +
    Object.entries(catalog.packages)
      .map(([name, items]) => `<option value="${name}">${name} (${items.join(", ")})</option>`)
      .join("");
  qs("d-edit-room-type").innerHTML = Object.entries(catalog.room_rates)
    .map(([type, rate]) => `<option value="${type}">${type} — ${money(rate)}/night</option>`)
    .join("");
  qs("d-check-in").value = isoDate(1);
  qs("d-check-out").value = isoDate(3);
}

function rootAddOnChecks() {
  renderAddOnChecks(qs("d-add-ons"), catalog);
}

async function checkAvailability() {
  const host = qs("d-availability-result");
  const roomType = qs("d-room-type").value;
  const checkIn = qs("d-check-in").value;
  const checkOut = qs("d-check-out").value;
  host.classList.remove("hidden");
  try {
    const data = await api(`/rooms/availability?room_type=${encodeURIComponent(roomType)}&check_in=${checkIn}&check_out=${checkOut}`);
    if (data.available_count > 0) {
      host.className = "alert alert-success";
      host.textContent = `${data.available_count} ${roomType} room(s) free: ${data.rooms.map((r) => r.number).join(", ")}`;
    } else {
      host.className = "alert alert-danger";
      host.textContent = `No ${roomType} rooms free for ${checkIn} → ${checkOut}.`;
    }
  } catch (err) {
    host.className = "alert alert-danger";
    host.textContent = err.message;
  }
}

async function createBooking(event) {
  event.preventDefault();
  const addOns = [...document.querySelectorAll('#d-add-ons input[name="addon"]:checked')].map((i) => i.value);
  const payload = {
    guest: {
      name: qs("d-g-name").value.trim(),
      email: qs("d-g-email").value.trim().toLowerCase(),
      phone: qs("d-g-phone").value.trim(),
    },
    room_type: qs("d-room-type").value,
    check_in: qs("d-check-in").value,
    check_out: qs("d-check-out").value,
    adults: Number(qs("d-adults").value),
    add_ons: addOns,
    special_requests: qs("d-special-requests").value.trim() || null,
  };
  const pkg = qs("d-package").value;
  if (pkg) payload.package = pkg;

  try {
    const result = await api("/bookings", { method: "POST", body: payload });
    toast(`${result.message} (#${result.booking.id})`, "success");
    qs("d-booking-id").value = result.booking.id;
    qs("d-pay-panel").classList.add("hidden");
    await loadBooking(result.booking.id);
    await Promise.all([loadRequests(), loadRooms()]);
  } catch (err) {
    toast(err.message, "error");
  }
}

function renderBooking(booking) {
  const actions = booking.allowed_actions.map((action) => {
    const cls = action === "pay" ? "btn btn-primary" : action === "cancel" ? "btn btn-danger" : "btn";
    return `<button class="${cls}" data-action="${escapeHtml(action)}" type="button">${escapeHtml(ACTION_LABELS[action] || action)}</button>`;
  }).join("");

  qs("d-booking-result").innerHTML = renderBookingSummary(booking) +
    (actions ? `<div class="row" id="d-booking-actions">${actions}</div>` : `<p class="muted small">No further actions available for this booking.</p>`);

  const editable = booking.state === "PENDING";
  qs("d-edit-panel").classList.toggle("hidden", !editable);
  if (editable) {
    qs("d-edit-room-type").value = booking.room.room_type;
    qs("d-edit-check-in").value = booking.check_in;
    qs("d-edit-check-out").value = booking.check_out;
    qs("d-edit-adults").value = String(booking.adults);
    renderAddOnChecks(qs("d-edit-add-ons"), catalog, booking.add_ons);
    qs("d-edit-special-requests").value = booking.special_requests || "";
  }
}

async function loadBooking(id) {
  try {
    activeBooking = await api(`/bookings/${id}`);
    renderBooking(activeBooking);
    await loadNotifications(id);
  } catch (err) {
    activeBooking = null;
    qs("d-booking-result").innerHTML = `<p class="empty">Booking not found: ${escapeHtml(err.message)}</p>`;
    qs("d-notifications").innerHTML = `<p class="empty">No notifications to show.</p>`;
    qs("d-pay-panel").classList.add("hidden");
    qs("d-edit-panel").classList.add("hidden");
    toast(err.message, "error");
  }
}

async function loadNotifications(id) {
  try {
    const notifications = await api(`/bookings/${id}/notifications`);
    renderNotifications(qs("d-notifications"), notifications);
  } catch (err) {
    toast(err.message, "error");
  }
}

async function runAction(action) {
  if (!activeBooking) return;
  if (action === "pay") {
    qs("d-pay-booking-id").textContent = `#${activeBooking.id}`;
    qs("d-pay-panel").classList.remove("hidden");
    qs("d-pay-panel").scrollIntoView({ behavior: "smooth", block: "center" });
    return;
  }
  if (action === "cancel" && !confirm(`Cancel booking #${activeBooking.id}?`)) return;

  const endpoint = action === "room_ready" ? "room-ready" : action.replaceAll("_", "-");
  try {
    const result = await api(`/bookings/${activeBooking.id}/${endpoint}`, { method: "POST" });
    toast(`${result.message} · events: ${result.events_published.join(", ") || "none"}`, "success");
    await loadBooking(activeBooking.id);
    await Promise.all([loadRequests(), loadRooms()]);
  } catch (err) {
    toast(err.message, "error");
  }
}

function syncPaymentFields() {
  const method = qs("d-pay-method").value;
  qs("d-card-fields").classList.toggle("hidden", method !== "card");
  qs("d-online-fields").classList.toggle("hidden", method !== "online");
}

async function submitPayment(event) {
  event.preventDefault();
  if (!activeBooking) return;
  const method = qs("d-pay-method").value;
  const body = { method };
  if (method === "card") {
    Object.assign(body, {
      card_number: qs("d-card-number").value.trim(),
      card_holder: qs("d-card-holder").value.trim(),
      expiry: qs("d-card-expiry").value.trim(),
      cvv: qs("d-card-cvv").value.trim(),
    });
  }
  if (method === "online") {
    Object.assign(body, {
      provider: qs("d-online-provider").value,
      token: qs("d-online-token").value.trim(),
    });
  }
  try {
    const result = await api(`/bookings/${activeBooking.id}/payments`, { method: "POST", body });
    toast(`${result.message} · events: ${result.events_published.join(", ") || "none"}`, "success");
    qs("d-pay-panel").classList.add("hidden");
    await loadBooking(activeBooking.id);
    await Promise.all([loadRequests(), loadRooms()]);
  } catch (err) {
    toast(err.message, "error");
  }
}

async function saveModification(event) {
  event.preventDefault();
  if (!activeBooking) return;
  const body = {
    room_type: qs("d-edit-room-type").value,
    check_in: qs("d-edit-check-in").value,
    check_out: qs("d-edit-check-out").value,
    adults: Number(qs("d-edit-adults").value),
    add_ons: [...document.querySelectorAll('#d-edit-add-ons input[name="addon"]:checked')].map((i) => i.value),
    special_requests: qs("d-edit-special-requests").value.trim() || null,
  };
  try {
    const result = await api(`/bookings/${activeBooking.id}`, { method: "PATCH", body });
    toast(result.message, "success");
    await loadBooking(activeBooking.id);
    await loadRooms();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function loadRequests() {
  const rows = qs("request-rows");
  try {
    const requests = await api("/guest-requests");
    qs("request-count").textContent = requests.length;
    if (!requests.length) {
      rows.innerHTML = `<tr><td colspan="6" class="empty">No guest requests in the queue.</td></tr>`;
      return;
    }
    rows.innerHTML = requests.map((r) => `
      <tr>
        <td>${r.id}</td>
        <td>${escapeHtml(r.guest_name)}<div class="muted small">booking #${r.booking_id} ${badge(r.booking_state)}</div></td>
        <td>${escapeHtml(r.room_number)}</td>
        <td>${escapeHtml(r.request)}</td>
        <td>${badge(r.status)}</td>
        <td>
          <div class="row">
            <select data-request-status="${r.id}">
              ${["OPEN", "IN_PROGRESS", "COMPLETED"].map((st) => `<option value="${st}" ${st === r.status ? "selected" : ""}>${st.replaceAll("_", " ")}</option>`).join("")}
            </select>
            <button class="btn btn-sm btn-primary" data-update-request="${r.id}" type="button">Save</button>
          </div>
        </td>
      </tr>`).join("");
  } catch (err) {
    rows.innerHTML = `<tr><td colspan="6" class="empty">${escapeHtml(err.message)}</td></tr>`;
    toast(err.message, "error");
  }
}

async function updateRequest(id) {
  const select = document.querySelector(`[data-request-status="${id}"]`);
  try {
    const updated = await api(`/guest-requests/${id}`, { method: "PATCH", body: { status: select.value } });
    toast(`Request #${id} → ${updated.status.replaceAll("_", " ")}`, "success");
    await loadRequests();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function loadRooms() {
  const host = qs("room-board");
  try {
    const rooms = await api("/rooms");
    host.innerHTML = rooms.map((r) => `
      <tr>
        <td><strong>${escapeHtml(r.number)}</strong></td>
        <td>${escapeHtml(r.room_type)}</td>
        <td>${money(r.price_per_night)}</td>
        <td>${badge(r.status)}</td>
      </tr>`).join("");
  } catch (err) {
    host.innerHTML = `<tr><td colspan="4" class="empty">${escapeHtml(err.message)}</td></tr>`;
    toast(err.message, "error");
  }
}

async function initDashboard() {
  ensureRole("receptionist");
  try {
    await loadCatalog();
  } catch (err) {
    toast(err.message, "error");
  }
  qs("d-check-availability").addEventListener("click", checkAvailability);
  qs("d-booking-form").addEventListener("submit", createBooking);
  qs("d-load-booking").addEventListener("click", () => {
    const id = Number(qs("d-booking-id").value);
    if (!id) { toast("Enter a booking number", "error"); return; }
    loadBooking(id);
  });
  qs("d-booking-result").addEventListener("click", (event) => {
    const btn = event.target.closest("[data-action]");
    if (btn) runAction(btn.dataset.action);
  });
  qs("d-pay-method").addEventListener("change", syncPaymentFields);
  qs("d-pay-form").addEventListener("submit", submitPayment);
  qs("d-pay-close").addEventListener("click", () => qs("d-pay-panel").classList.add("hidden"));
  qs("d-edit-form").addEventListener("submit", saveModification);
  qs("d-edit-close").addEventListener("click", () => qs("d-edit-panel").classList.add("hidden"));
  qs("refresh-requests").addEventListener("click", loadRequests);
  qs("refresh-rooms").addEventListener("click", loadRooms);
  qs("request-rows").addEventListener("click", (event) => {
    const btn = event.target.closest("[data-update-request]");
    if (btn) updateRequest(btn.dataset.updateRequest);
  });
  syncPaymentFields();
  await Promise.all([loadRequests(), loadRooms()]);
}

initDashboard();
