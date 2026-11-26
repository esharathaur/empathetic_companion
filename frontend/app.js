const state = {
  activeConversationId: null,
  conversations: [],
  copingStrategies: [],
  isSending: false,
};

const els = {
  conversationList: document.getElementById("conversation-list"),
  messages: document.getElementById("messages"),
  chatForm: document.getElementById("chat-form"),
  messageInput: document.getElementById("message-input"),
  sendBtn: document.getElementById("send-btn"),
  newChatBtn: document.getElementById("new-chat-btn"),
  providerBadge: document.getElementById("provider-badge"),
  crisisBanner: document.getElementById("crisis-banner"),
  crisisSummary: document.getElementById("crisis-summary"),
  crisisContacts: document.getElementById("crisis-contacts"),
  dismissCrisisBtn: document.getElementById("dismiss-crisis-btn"),
  starterPrompts: document.getElementById("starter-prompts"),
  openCopingBtn: document.getElementById("open-coping-btn"),
  openCrisisBtn: document.getElementById("open-crisis-btn"),
  modalOverlay: document.getElementById("modal-overlay"),
  modalTitle: document.getElementById("modal-title"),
  modalBody: document.getElementById("modal-body"),
  closeModalBtn: document.getElementById("close-modal-btn"),
};

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error || "Request failed");
  }
  return data;
}

function escapeHtml(str) {
  return str
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function formatBasicMarkdown(text) {
  return escapeHtml(text).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
}

function renderConversations() {
  els.conversationList.innerHTML = "";
  for (const conv of state.conversations) {
    const item = document.createElement("div");
    item.className = "conv-item" + (conv.id === state.activeConversationId ? " active" : "");

    const title = document.createElement("span");
    title.className = "conv-title";
    title.textContent = conv.title;
    title.addEventListener("click", () => selectConversation(conv.id));

    const delBtn = document.createElement("button");
    delBtn.className = "conv-delete";
    delBtn.type = "button";
    delBtn.title = "Delete conversation";
    delBtn.setAttribute("aria-label", `Delete ${conv.title}`);
    delBtn.textContent = "×";
    delBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      deleteConversation(conv.id);
    });

    item.appendChild(title);
    item.appendChild(delBtn);
    els.conversationList.appendChild(item);
  }
}

function appendMessageElement(msg, extraCoping = null) {
  const row = document.createElement("div");
  row.className = `message-row ${msg.role}`;

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.innerHTML = formatBasicMarkdown(msg.content);
  row.appendChild(bubble);

  const meta = msg.metadata || {};
  if (msg.role === "assistant" && meta.emotion && meta.emotion !== "neutral" && meta.safety_category !== "greeting") {
    const metaEl = document.createElement("div");
    metaEl.className = "meta-row";
    const label = meta.emotion.replaceAll("_", " ");
    const intensity = meta.intensity ? ` (${meta.intensity})` : "";
    metaEl.textContent = `Tone recognized: ${label}${intensity}`;
    row.appendChild(metaEl);
  }

  if (extraCoping) {
    row.appendChild(createCopingCard(extraCoping));
  } else if (msg.role === "assistant" && meta.coping_id) {
    const found = state.copingStrategies.find((s) => s.id === meta.coping_id);
    if (found) {
      row.appendChild(createCopingCard(found));
    }
  }

  els.messages.appendChild(row);
  els.messages.scrollTop = els.messages.scrollHeight;
}

function createCopingCard(strategy) {
  const card = document.createElement("div");
  card.className = "coping-card";

  const header = document.createElement("div");
  header.className = "coping-card-header";

  const title = document.createElement("span");
  title.textContent = `Optional Coping Idea: ${strategy.title}`;

  const toggle = document.createElement("button");
  toggle.type = "button";
  toggle.className = "coping-toggle";
  toggle.textContent = "Show steps";

  const stepsList = document.createElement("ol");
  stepsList.className = "coping-steps hidden";
  for (const step of strategy.steps) {
    const li = document.createElement("li");
    li.textContent = step;
    stepsList.appendChild(li);
  }

  toggle.addEventListener("click", () => {
    const isHidden = stepsList.classList.toggle("hidden");
    toggle.textContent = isHidden ? "Show steps" : "Hide steps";
  });

  header.appendChild(title);
  header.appendChild(toggle);
  card.appendChild(header);
  card.appendChild(stepsList);
  return card;
}

function showCrisisBanner(resources) {
  if (!resources) return;
  els.crisisSummary.textContent = resources.summary;
  els.crisisContacts.innerHTML = "";
  for (const contact of resources.contacts) {
    const li = document.createElement("li");
    li.innerHTML = `<strong>${escapeHtml(contact.label)}:</strong> ${escapeHtml(contact.detail)}`;
    els.crisisContacts.appendChild(li);
  }
  els.crisisBanner.classList.remove("hidden");
}

async function selectConversation(convId) {
  const conv = await api(`/api/conversations/${convId}`);
  state.activeConversationId = conv.id;
  els.messages.innerHTML = "";
  for (const msg of conv.messages) {
    appendMessageElement(msg);
  }
  const hasUserMessages = conv.messages.some((m) => m.role === "user");
  els.starterPrompts.classList.toggle("hidden", hasUserMessages);
  els.crisisBanner.classList.add("hidden");
  renderConversations();
}

async function createConversation() {
  const conv = await api("/api/conversations", {
    method: "POST",
    body: JSON.stringify({ title: "New Check-In" }),
  });
  state.conversations.unshift(conv);
  await selectConversation(conv.id);
  els.messageInput.focus();
}

async function deleteConversation(convId) {
  await api(`/api/conversations/${convId}`, { method: "DELETE" });
  state.conversations = state.conversations.filter((c) => c.id !== convId);
  if (state.activeConversationId === convId) {
    if (state.conversations.length > 0) {
      await selectConversation(state.conversations[0].id);
    } else {
      await createConversation();
    }
  } else {
    renderConversations();
  }
}

async function sendMessage(text) {
  const trimmed = text.trim();
  if (!trimmed || state.isSending) return;

  state.isSending = true;
  els.sendBtn.disabled = true;
  els.starterPrompts.classList.add("hidden");

  try {
    const result = await api("/api/chat", {
      method: "POST",
      body: JSON.stringify({
        conversation_id: state.activeConversationId,
        message: trimmed,
      }),
    });

    state.activeConversationId = result.conversation_id;
    appendMessageElement(result.user_message);
    appendMessageElement(result.assistant_message, result.coping_suggestion);

    if (result.requires_crisis_card && result.crisis_resources) {
      showCrisisBanner(result.crisis_resources);
    }

    const listData = await api("/api/conversations");
    state.conversations = listData.conversations;
    renderConversations();
    els.messageInput.value = "";
  } catch (err) {
    alert(err.message || "Unable to send message right now.");
  } finally {
    state.isSending = false;
    els.sendBtn.disabled = false;
    els.messageInput.focus();
  }
}

function openCopingModal() {
  els.modalTitle.textContent = "Healthy Coping Toolkit";
  els.modalBody.innerHTML = "";
  for (const item of state.copingStrategies) {
    const card = document.createElement("div");
    card.className = "toolkit-item";
    const stepsHtml = item.steps.map((s) => `<li>${escapeHtml(s)}</li>`).join("");
    card.innerHTML = `
      <h3>${escapeHtml(item.title)}</h3>
      <p>${escapeHtml(item.invitation)}</p>
      <ol>${stepsHtml}</ol>
    `;
    els.modalBody.appendChild(card);
  }
  els.modalOverlay.classList.remove("hidden");
}

async function openCrisisModal() {
  const data = await api("/api/crisis-resources");
  els.modalTitle.textContent = data.title;
  const contactsHtml = data.contacts
    .map((c) => `<li><strong>${escapeHtml(c.label)}:</strong> ${escapeHtml(c.detail)}</li>`)
    .join("");
  els.modalBody.innerHTML = `
    <div class="toolkit-item">
      <p>${escapeHtml(data.summary)}</p>
      <ul>${contactsHtml}</ul>
    </div>
    <div class="toolkit-item">
      <h3>When to Seek Professional Mental Health Care</h3>
      <p>
        An AI companion can offer a calm sounding board for everyday stress, but licensed
        therapists, psychologists, and doctors provide evidence-based assessment, diagnosis,
        and treatment. If distress feels persistent, overwhelming, or affects your sleep,
        safety, or daily life, reaching out to a qualified professional is strongly encouraged.
      </p>
    </div>
  `;
  els.modalOverlay.classList.remove("hidden");
}

function closeModal() {
  els.modalOverlay.classList.add("hidden");
}

async function init() {
  const [health, copingData, convData] = await Promise.all([
    api("/api/health"),
    api("/api/coping"),
    api("/api/conversations"),
  ]);

  els.providerBadge.textContent =
    health.provider === "local_empathetic_engine"
      ? "Built-in Local Engine"
      : `LLM: ${health.provider}`;

  state.copingStrategies = copingData.strategies || [];
  state.conversations = convData.conversations || [];

  if (state.conversations.length > 0) {
    await selectConversation(state.conversations[0].id);
  } else {
    await createConversation();
  }
}

els.chatForm.addEventListener("submit", (e) => {
  e.preventDefault();
  sendMessage(els.messageInput.value);
});

els.messageInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage(els.messageInput.value);
  }
});

els.newChatBtn.addEventListener("click", createConversation);
els.dismissCrisisBtn.addEventListener("click", () => els.crisisBanner.classList.add("hidden"));
els.openCopingBtn.addEventListener("click", openCopingModal);
els.openCrisisBtn.addEventListener("click", openCrisisModal);
els.closeModalBtn.addEventListener("click", closeModal);
els.modalOverlay.addEventListener("click", (e) => {
  if (e.target === els.modalOverlay) closeModal();
});

els.starterPrompts.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-prompt]");
  if (!btn) return;
  sendMessage(btn.dataset.prompt);
});

init().catch((err) => {
  console.error("Initialization error:", err);
});
