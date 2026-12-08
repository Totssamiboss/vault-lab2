const TOKEN_KEY = "vault_access_token";

const loginSection = document.getElementById("login-section");
const adminSection = document.getElementById("admin-section");
const logoutBtn = document.getElementById("logout-btn");

const loginForm = document.getElementById("login-form");
const loginError = document.getElementById("login-error");

const createClientForm = document.getElementById("create-client-form");
const refreshClientsBtn = document.getElementById("refresh-clients-btn");
const clientsError = document.getElementById("clients-error");
const clientsTbody = document.getElementById("clients-tbody");

const usersSearchInput = document.getElementById("users-search");
const loadUsersBtn = document.getElementById("load-users-btn");
const usersError = document.getElementById("users-error");
const usersTbody = document.getElementById("users-tbody");

const auditFilterSelect = document.getElementById("audit-filter");
const loadAuditBtn = document.getElementById("load-audit-btn");
const auditError = document.getElementById("audit-error");
const auditTbody = document.getElementById("audit-tbody");

const loadProfileBtn = document.getElementById("load-profile-btn");
const copyTokenBtn = document.getElementById("copy-token-btn");
const profileOutput = document.getElementById("profile-output");

function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

function setToken(token) {
  localStorage.setItem(TOKEN_KEY, token);
}

function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

async function api(path, body) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || "Request failed");
  }
  return data;
}

async function gql(query, variables = {}) {
  const token = getToken();
  const headers = { "Content-Type": "application/json" };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch("/graphql/", {
    method: "POST",
    headers,
    body: JSON.stringify({ query, variables }),
  });

  const payload = await response.json();
  if (!response.ok || (payload.errors && payload.errors.length > 0)) {
    const message = payload.errors?.[0]?.message || "GraphQL request failed";
    throw new Error(message);
  }
  return payload.data;
}

function showLogin() {
  loginSection.classList.remove("hidden");
  adminSection.classList.add("hidden");
  logoutBtn.classList.add("hidden");
}

function showAdmin() {
  loginSection.classList.add("hidden");
  adminSection.classList.remove("hidden");
  logoutBtn.classList.remove("hidden");
}

function appendEmptyRow(tbody, colspan, text) {
  const tr = document.createElement("tr");
  const td = document.createElement("td");
  td.colSpan = colspan;
  td.style.color = "#94a3b8";
  td.textContent = text;
  tr.appendChild(td);
  tbody.appendChild(tr);
}

function createTextCell(text) {
  const td = document.createElement("td");
  td.textContent = text ?? "—";
  return td;
}

function createCodeCell(text) {
  const td = document.createElement("td");
  const code = document.createElement("code");
  code.textContent = text ?? "";
  td.appendChild(code);
  return td;
}

function formatLocalTime(isoValue) {
  if (!isoValue) return "—";
  const date = new Date(isoValue);
  if (Number.isNaN(date.getTime())) return String(isoValue);
  return date.toLocaleString("ru-RU");
}

function renderClients(clients) {
  clientsTbody.innerHTML = "";
  if (!clients.length) {
    appendEmptyRow(clientsTbody, 5, "Клиенты пока не созданы");
    return;
  }

  for (const client of clients) {
    const tr = document.createElement("tr");
    tr.appendChild(createTextCell(String(client.id)));
    tr.appendChild(createCodeCell(client.clientId));
    tr.appendChild(createTextCell(client.name));
    tr.appendChild(createTextCell(client.isConfidential ? "Confidential" : "Public"));
    tr.appendChild(createTextCell(formatLocalTime(client.createdAt)));
    clientsTbody.appendChild(tr);
  }
}

function renderUsers(users) {
  usersTbody.innerHTML = "";
  if (!users.length) {
    appendEmptyRow(usersTbody, 6, "Пользователи не найдены");
    return;
  }

  for (const user of users) {
    const tr = document.createElement("tr");
    tr.appendChild(createTextCell(String(user.id)));
    tr.appendChild(createTextCell(user.email));
    tr.appendChild(createTextCell(user.isAdmin ? "Да" : "Нет"));

    const statusTd = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = `badge ${user.isActive ? "badge-ok" : "badge-off"}`;
    badge.textContent = user.isActive ? "Активен" : "Отключён";
    statusTd.appendChild(badge);
    tr.appendChild(statusTd);

    tr.appendChild(createTextCell(formatLocalTime(user.createdAt)));

    const actionTd = document.createElement("td");
    if (user.isActive && !user.isAdmin) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "danger";
      btn.textContent = "Отключить";
      btn.addEventListener("click", () => handleDisableUser(user.id, user.email));
      actionTd.appendChild(btn);
    } else {
      actionTd.textContent = "—";
    }
    tr.appendChild(actionTd);

    usersTbody.appendChild(tr);
  }
}

function renderAuditEvents(events) {
  auditTbody.innerHTML = "";
  if (!events.length) {
    appendEmptyRow(auditTbody, 5, "События аудита отсутствуют");
    return;
  }

  for (const ev of events) {
    const tr = document.createElement("tr");
    tr.appendChild(createCodeCell(ev.eventType));
    tr.appendChild(createTextCell(ev.actorId ?? "—"));
    tr.appendChild(createTextCell(ev.ip ?? "—"));
    tr.appendChild(createTextCell(ev.metadata ? JSON.stringify(ev.metadata) : "—"));
    tr.appendChild(createTextCell(formatLocalTime(ev.createdAt)));
    auditTbody.appendChild(tr);
  }
}

async function loadClients() {
  clientsError.textContent = "";
  const data = await gql(`
    query {
      clients {
        id
        clientId
        name
        isConfidential
        createdAt
      }
    }
  `);
  renderClients(data.clients);
}

async function loadUsers() {
  usersError.textContent = "";
  const search = usersSearchInput.value.trim() || null;
  const data = await gql(
    `
    query ($search: String) {
      users(search: $search, limit: 50, offset: 0) {
        id
        email
        isActive
        isAdmin
        createdAt
      }
    }
    `,
    { search }
  );
  renderUsers(data.users);
}

async function loadAuditEvents() {
  auditError.textContent = "";
  const eventType = auditFilterSelect.value || null;
  const data = await gql(
    `
    query ($eventType: String) {
      auditEvents(eventType: $eventType, limit: 30, offset: 0) {
        eventType
        actorId
        ip
        metadata
        createdAt
      }
    }
    `,
    { eventType }
  );
  renderAuditEvents(data.auditEvents);
}

async function loadProfile() {
  const data = await gql(`
    query {
      me {
        id
        email
        isActive
        isAdmin
        createdAt
      }
    }
  `);
  profileOutput.textContent = JSON.stringify(data.me, null, 2);
}

async function loadDashboard() {
  await Promise.all([loadClients(), loadUsers(), loadAuditEvents(), loadProfile()]);
}

async function handleDisableUser(userId, email) {
  if (!confirm(`Отключить пользователя ${email}?`)) return;
  usersError.textContent = "";
  try {
    await gql(
      `
      mutation ($userId: ID!) {
        disableUser(userId: $userId) {
          id
          isActive
        }
      }
      `,
      { userId: String(userId) }
    );
    await Promise.all([loadUsers(), loadAuditEvents()]);
  } catch (error) {
    usersError.textContent = error.message;
  }
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginError.textContent = "";

  const email = document.getElementById("email").value.trim();
  const password = document.getElementById("password").value;

  try {
    const data = await api("/auth/login", { email, password });
    setToken(data.access_token);
    await loadDashboard();
    showAdmin();
    loginForm.reset();
  } catch (error) {
    clearToken();
    loginError.textContent = error.message;
  }
});

createClientForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clientsError.textContent = "";

  const nameInput = document.getElementById("client-name");
  const confidentialInput = document.getElementById("client-confidential");
  try {
    await gql(
      `
      mutation CreateClient($name: String!, $isConfidential: Boolean!) {
        createClient(name: $name, isConfidential: $isConfidential) {
          id
          clientId
          name
          isConfidential
        }
      }
      `,
      {
        name: nameInput.value,
        isConfidential: confidentialInput.checked,
      }
    );
    createClientForm.reset();
    await Promise.all([loadClients(), loadAuditEvents()]);
  } catch (error) {
    clientsError.textContent = error.message;
  }
});

refreshClientsBtn.addEventListener("click", () => loadClients().catch((e) => (clientsError.textContent = e.message)));
loadUsersBtn.addEventListener("click", () => loadUsers().catch((e) => (usersError.textContent = e.message)));
loadAuditBtn.addEventListener("click", () => loadAuditEvents().catch((e) => (auditError.textContent = e.message)));
auditFilterSelect.addEventListener("change", () => loadAuditEvents().catch((e) => (auditError.textContent = e.message)));
loadProfileBtn.addEventListener("click", () => loadProfile().catch((e) => (profileOutput.textContent = e.message)));
copyTokenBtn.addEventListener("click", async () => {
  const token = getToken();
  if (!token) return;
  await navigator.clipboard.writeText(token);
  copyTokenBtn.textContent = "Скопировано!";
  setTimeout(() => (copyTokenBtn.textContent = "Скопировать JWT"), 1500);
});

logoutBtn.addEventListener("click", () => {
  clearToken();
  clientsTbody.innerHTML = "";
  usersTbody.innerHTML = "";
  auditTbody.innerHTML = "";
  profileOutput.textContent = "";
  showLogin();
});

window.addEventListener("DOMContentLoaded", async () => {
  if (!getToken()) {
    showLogin();
    return;
  }
  try {
    await loadDashboard();
    showAdmin();
  } catch {
    clearToken();
    showLogin();
  }
});
