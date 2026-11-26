const form = document.querySelector("#ask-form");
const key = document.querySelector("#api-key");
const toggleKey = document.querySelector("#toggle-key");
const question = document.querySelector("#question");
const submit = document.querySelector("#submit");
const message = document.querySelector("#message");
const answer = document.querySelector("#answer");
const metrics = document.querySelector("#metrics");
const availability = document.querySelector("#availability");
const timeFormat = new Intl.NumberFormat("vi-VN");
const costFormat = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 9 });

async function checkReadiness() {
  const response = await fetch("/ready", { signal: AbortSignal.timeout(65000), cache: "no-store" })
    .catch(() => null);
  const ready = response?.ok === true;
  availability.dataset.state = ready ? "ready" : "offline";
  availability.lastChild.textContent = ready ? " Agent sẵn sàng" : " Agent chưa sẵn sàng";
}

checkReadiness();

toggleKey.addEventListener("click", () => {
  const showKey = key.type === "password";
  key.type = showKey ? "text" : "password";
  toggleKey.textContent = showKey ? "Ẩn" : "Hiện";
  toggleKey.setAttribute("aria-pressed", String(showKey));
});

for (const button of document.querySelectorAll("[data-question]")) {
  button.addEventListener("click", () => {
    question.value = button.dataset.question;
    question.focus();
  });
}

const errors = {
  401: "API key không hợp lệ. Kiểm tra giá trị AGENT_API_KEY rồi thử lại.",
  402: "Agent đã dùng hết ngân sách hôm nay.",
  422: "Hãy nhập một câu hỏi dài tối đa 2.000 ký tự.",
  429: "Bạn đã gửi quá nhiều câu hỏi. Hãy thử lại sau.",
  503: "Agent tạm thời chưa sẵn sàng. Hãy thử lại sau.",
};

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (submit.disabled) return;
  if (!question.value.trim() || !key.value.trim()) {
    message.textContent = "Hãy nhập API key và câu hỏi.";
    message.hidden = false;
    return;
  }

  submit.disabled = true;
  submit.firstChild.textContent = "Đang gửi ";
  message.hidden = true;
  answer.textContent = "Agent đang xử lý câu hỏi…";
  answer.classList.add("empty");
  metrics.hidden = true;
  const started = performance.now();

  try {
    const response = await fetch("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": key.value.trim() },
      body: JSON.stringify({ question: question.value.trim() }),
      signal: AbortSignal.timeout(65000),
    });
    if (!response.ok) throw new Error(errors[response.status] || "Agent gặp lỗi khi xử lý câu hỏi.");

    const data = await response.json();
    answer.textContent = data.answer;
    answer.classList.remove("empty");
    document.querySelector("#duration").textContent = `${timeFormat.format(Math.round(performance.now() - started))} ms`;
    document.querySelector("#cost").textContent = `${costFormat.format(data.cost_usd)} USD`;
    metrics.hidden = false;
  } catch (error) {
    answer.textContent = "Chưa nhận được phản hồi.";
    message.textContent = error.name === "TimeoutError"
      ? "Agent phản hồi quá lâu. Hãy thử gửi lại."
      : error instanceof TypeError || error instanceof SyntaxError
        ? "Không thể kết nối với agent. Hãy thử lại."
        : error.message;
    message.hidden = false;
  } finally {
    submit.disabled = false;
    submit.firstChild.textContent = "Gửi câu hỏi ";
    checkReadiness();
  }
});
