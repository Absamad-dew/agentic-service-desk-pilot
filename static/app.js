const form = document.querySelector("#run-form");
const request = document.querySelector("#request");
const status = document.querySelector("#status");
const result = document.querySelector("#result");
const title = document.querySelector("#decision-title");
const answer = document.querySelector("#answer");
const citations = document.querySelector("#citations");
const events = document.querySelector("#events");
const approve = document.querySelector("#approve");
const ticket = document.querySelector("#ticket");
let currentRun = null;

function render(run) {
  currentRun = run;
  result.hidden = false;
  title.textContent = run.status === "awaiting_approval" ? "Требуется подтверждение" : "Workflow завершён";
  answer.textContent = run.final_text;
  citations.replaceChildren(...run.citations.map(id => {
    const chip = document.createElement("span");
    chip.className = "chip";
    chip.textContent = id;
    return chip;
  }));
  events.replaceChildren(...run.events.map(event => {
    const item = document.createElement("li");
    const label = document.createElement("b");
    const data = document.createElement("code");
    label.textContent = `${event.sequence}. ${event.kind}`;
    data.textContent = JSON.stringify(event.data, null, 2);
    item.append(label, data);
    return item;
  }));
  approve.hidden = run.status !== "awaiting_approval";
  ticket.hidden = !run.ticket;
  if (run.ticket) ticket.textContent = `Локальный mock ticket: ${run.ticket.id} · ${run.ticket.category}`;
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  const button = form.querySelector("button");
  button.disabled = true;
  status.textContent = "Выполняется…";
  try {
    const response = await fetch("/v1/runs", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({text: request.value, mode: "scripted"})
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail || "Request failed");
    render(payload);
    status.textContent = "Trace сохранён в SQLite";
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

approve.addEventListener("click", async () => {
  if (!currentRun) return;
  approve.disabled = true;
  try {
    const response = await fetch(`/v1/runs/${currentRun.id}/approve`, {method: "POST"});
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail || "Approval failed");
    render(payload);
  } catch (error) {
    status.textContent = error.message;
  } finally {
    approve.disabled = false;
  }
});
