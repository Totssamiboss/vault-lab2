const TOKEN_KEY = "vault_account_token";

const registerSection = document.getElementById("register-section");
const loginSection = document.getElementById("login-section");
const profileSection = document.getElementById("profile-section");
const logoutBtn = document.getElementById("logout-btn");

const registerForm = document.getElementById("register-form");
const loginForm = document.getElementById("login-form");
const registerError = document.getElementById("register-error");
const loginError = document.getElementById("login-error");
const profileError = document.getElementById("profile-error");
const profileOutput = document.getElementById("profile-output");

function showView(section) {
  registerSection.classList.toggle("hidden", section !== registerSection);
  loginSection.classList.toggle("hidden", section !== loginSection);
  profileSection.classList.toggle("hidden", section !== profileSection);
  logoutBtn.classList.toggle("hidden", section !== profileSection);
}

async function postJson(path, body) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) {
    const detail = Array.isArray(data.detail) ? data.detail[0]?.msg : data.detail;
    throw new Error(detail || "Ошибка запроса");
  }
  return data;
}

async function loadProfile() {
  profileError.textContent = "";
  const token = localStorage.getItem(TOKEN_KEY);
  if (!token) {
    showView(loginSection);
    return;
  }

  const response = await fetch("/auth/me", {
    headers: { Authorization: `Bearer ${token}` },
  });

  if (response.status === 401) {
    localStorage.removeItem(TOKEN_KEY);
    showView(loginSection);
    return;
  }

  const data = await response.json();
  if (!response.ok) {
    profileError.textContent = data.detail || "Не удалось загрузить профиль";
    return;
  }

  profileOutput.textContent = JSON.stringify(data, null, 2);
  showView(profileSection);
}

registerForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  registerError.textContent = "";

  const email = document.getElementById("reg-email").value.trim();
  const password = document.getElementById("reg-password").value;

  try {
    const data = await postJson("/auth/register", { email, password });
    localStorage.setItem(TOKEN_KEY, data.access_token);
    registerForm.reset();
    await loadProfile();
  } catch (error) {
    registerError.textContent = error.message;
  }
});

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginError.textContent = "";

  const email = document.getElementById("login-email").value.trim();
  const password = document.getElementById("login-password").value;

  try {
    const data = await postJson("/auth/login", { email, password });
    localStorage.setItem(TOKEN_KEY, data.access_token);
    loginForm.reset();
    await loadProfile();
  } catch (error) {
    loginError.textContent = error.message;
  }
});

logoutBtn.addEventListener("click", () => {
  localStorage.removeItem(TOKEN_KEY);
  profileOutput.textContent = "";
  showView(loginSection);
});

document.getElementById("reload-profile-btn").addEventListener("click", loadProfile);
const copyAccountTokenBtn = document.getElementById("copy-token-btn");
copyAccountTokenBtn.addEventListener("click", async () => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (!token) return;
  await navigator.clipboard.writeText(token);
  copyAccountTokenBtn.textContent = "Скопировано!";
  setTimeout(() => (copyAccountTokenBtn.textContent = "Скопировать JWT"), 1500);
});
document.getElementById("to-login").addEventListener("click", (e) => {
  e.preventDefault();
  registerError.textContent = "";
  showView(loginSection);
});
document.getElementById("to-register").addEventListener("click", (e) => {
  e.preventDefault();
  loginError.textContent = "";
  showView(registerSection);
});

window.addEventListener("DOMContentLoaded", () => {
  if (localStorage.getItem(TOKEN_KEY)) {
    loadProfile();
  } else {
    showView(registerSection);
  }
});
