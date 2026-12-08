const TOKEN_KEY = "vault_access_token";

const loginSection = document.getElementById("login-section");
const adminSection = document.getElementById("admin-section");
const loginForm = document.getElementById("login-form");
const createClientForm = document.getElementById("create-client-form");
const logoutBtn = document.getElementById("logout-btn");
const loginError = document.getElementById("login-error");
const adminError = document.getElementById("admin-error");
const clientsTbody = document.getElementById("clients-tbody");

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

  const response = await fetch("/graphql", {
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
}

function showAdmin() {
  loginSection.classList.add("hidden");
  adminSection.classList.remove("hidden");
}

function renderClients(clients) {
  clientsTbody.innerHTML = "";
  if (!clients.length) {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td colspan="5" style="color: #94a3b8;">Клиенты пока не созданы</td>`;
    clientsTbody.appendChild(tr);
    return;
  }

  for (const client of clients) {
    const tr = document.createElement("tr");
    const cells = [
      String(client.id),
      client.clientId,
      client.name,
      client.isConfidential ? "Confidential" : "Public",
      client.createdAt,
    ];

    cells.forEach((value, index) => {
      const td = document.createElement("td");
      if (index === 1) {
        const code = document.createElement("code");
        code.textContent = value;
        td.appendChild(code);
      } else {
        td.textContent = value;
      }
      tr.appendChild(td);
    });
    clientsTbody.appendChild(tr);
  }
}

async function loadClients() {
  adminError.textContent = "";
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

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginError.textContent = "";

  const email = document.getElementById("email").value.trim();
  const password = document.getElementById("password").value;

  try {
    const data = await api("/auth/login", { email, password });
    setToken(data.access_token);
    await loadClients();
    showAdmin();
    loginForm.reset();
  } catch (error) {
    clearToken();
    loginError.textContent = error.message;
  }
});

createClientForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  adminError.textContent = "";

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
          createdAt
        }
      }
      `,
      {
        name: nameInput.value,
        isConfidential: confidentialInput.checked,
      }
    );
    createClientForm.reset();
    await loadClients();
  } catch (error) {
    adminError.textContent = error.message;
  }
});

logoutBtn.addEventListener("click", () => {
  clearToken();
  clientsTbody.innerHTML = "";
  adminError.textContent = "";
  showLogin();
});

window.addEventListener("DOMContentLoaded", async () => {
  if (!getToken()) {
    showLogin();
    return;
  }
  try {
    await loadClients();
    showAdmin();
  } catch {
    clearToken();
    showLogin();
  }
});
