(function () {
  const box = document.getElementById("chat-messages");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("chat-text");
  if (!box || !form || !input) return;

  const lostId = box.dataset.lost;
  const foundId = box.dataset.found;
  const baseUrl = `/chat/${lostId}/${foundId}`;

  function render(messages) {
    const wasAtBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 60;
    box.innerHTML = "";
    if (!messages.length) {
      const empty = document.createElement("div");
      empty.className = "empty-state";
      empty.style.margin = "auto";
      empty.innerHTML = `
        <div class="empty-icon">💬</div>
        <h3>Start the conversation</h3>
        <p>Coordinate a safe, public campus spot to verify and hand over the item.</p>`;
      box.appendChild(empty);
      return;
    }

    messages.forEach((m) => {
      const row = document.createElement("div");
      row.className = "chat-bubble-row" + (m.mine ? " mine" : "");

      const bubble = document.createElement("div");
      bubble.className = "chat-bubble";
      bubble.textContent = m.message;

      const time = document.createElement("div");
      time.className = "chat-time";
      time.textContent = m.sent_at || "";

      row.appendChild(bubble);
      if (m.sent_at) row.appendChild(time);
      box.appendChild(row);
    });

    if (wasAtBottom) {
      box.scrollTop = box.scrollHeight;
    }
  }

  async function poll() {
    try {
      const res = await fetch(`${baseUrl}/messages`);
      if (res.ok) render(await res.json());
    } catch (e) {
      console.error("chat poll failed", e);
    }
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    input.value = "";
    await fetch(`${baseUrl}/send`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: `message=${encodeURIComponent(text)}`,
    });
    poll();
    box.scrollTop = box.scrollHeight;
  });

  document.querySelectorAll(".quick-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      input.value = chip.dataset.reply || chip.textContent;
      input.focus();
    });
  });

  poll();
  setInterval(poll, 3000);
})();
