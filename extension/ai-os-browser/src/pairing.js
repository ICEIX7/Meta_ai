document.querySelector("#pairing").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = document.querySelector("#token");
  const token = input.value.trim();
  const { backendUrl = "http://127.0.0.1:8000" } = await chrome.storage.sync.get(["backendUrl"]);
  const url = new URL(backendUrl);
  const status = document.querySelector("#status");
  if (url.protocol !== "http:" || !["127.0.0.1", "localhost", "[::1]"].includes(url.hostname)) {
    status.textContent = "Pairing is supported only with your local NIVA backend.";
    return;
  }
  try {
    const response = await fetch(new URL("/runtime/models", url), { redirect: "error", headers: { "X-NIVA-API-Token": token } });
    if (!response.ok) throw new Error(`Pairing failed (${response.status})`);
    await chrome.storage.local.set({ apiToken: token });
    input.value = "";
    status.textContent = "Connected";
  } catch (error) { status.textContent = error.message; }
});
document.querySelector("#disconnect").addEventListener("click", async () => {
  await chrome.storage.local.remove("apiToken");
  document.querySelector("#status").textContent = "Disconnected";
});
