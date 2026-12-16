document.addEventListener("DOMContentLoaded", () => {
  const year = document.getElementById("year");
  if (year) year.textContent = new Date().getFullYear();

  const menuToggle = document.getElementById("menuToggle");
  const navigation = document.getElementById("mainNav");
  if (menuToggle && navigation) {
    menuToggle.addEventListener("click", () => {
      const open = navigation.classList.toggle("open");
      menuToggle.setAttribute("aria-expanded", String(open));
      menuToggle.textContent = open ? "×" : "☰";
    });
    navigation.querySelectorAll("a").forEach(link => link.addEventListener("click", () => {
      navigation.classList.remove("open");
      menuToggle.setAttribute("aria-expanded", "false");
      menuToggle.textContent = "☰";
    }));
  }

  const dateInput = document.getElementById("preferredDate");
  if (dateInput) {
    const now = new Date();
    const localToday = new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
    dateInput.min = localToday;
    dateInput.addEventListener("change", () => {
      if (!dateInput.value) return;
      const chosen = new Date(`${dateInput.value}T12:00:00`);
      dateInput.setCustomValidity(chosen.getDay() === 0 ? "The hospital is closed on Sunday. Please choose Monday to Saturday." : "");
      dateInput.reportValidity();
    });
  }

  const launcher = document.getElementById("chatLaunch");
  const panel = document.getElementById("chatPanel");
  const close = document.getElementById("chatClose");
  const form = document.getElementById("chatForm");
  const input = document.getElementById("chatInput");
  const messages = document.getElementById("chatMessages");
  if (!launcher || !panel || !form || !input || !messages) return;

  launcher.setAttribute("aria-expanded", "false");
  launcher.addEventListener("click", () => {
    panel.hidden = !panel.hidden;
    launcher.setAttribute("aria-expanded", String(!panel.hidden));
    if (!panel.hidden) input.focus();
  });
  if (close) close.addEventListener("click", () => {
    panel.hidden = true;
    launcher.setAttribute("aria-expanded", "false");
    launcher.focus();
  });

  function addMessage(text, kind) {
    const node = document.createElement("div");
    node.className = kind === "user" ? "user-message" : "bot-message";
    node.textContent = text;
    messages.appendChild(node);
    messages.scrollTop = messages.scrollHeight;
  }

  form.addEventListener("submit", async event => {
    event.preventDefault();
    const message = input.value.trim();
    if (!message) return;
    addMessage(message, "user");
    input.value = "";
    const waiting = document.createElement("div");
    waiting.className = "bot-message";
    waiting.textContent = "One moment…";
    messages.appendChild(waiting);
    try {
      const response = await fetch("/api/bridget", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message })
      });
      const data = await response.json();
      waiting.textContent = data.reply || "I couldn't prepare a reply. Please email the hospital team.";
    } catch (_error) {
      waiting.textContent = "I can’t connect right now. Please email westbridgehospital@protonmail.com for a general enquiry. This chat is not monitored for emergencies.";
    }
    messages.scrollTop = messages.scrollHeight;
  });
});
