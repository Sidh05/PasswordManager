const dot       = document.getElementById("dot");
const statusText = document.getElementById("status-text");
const btnSave    = document.getElementById("btn-save");
const saveResult = document.getElementById("save-result");

// Check connection status
chrome.runtime.sendMessage({ type: "GET_STATUS" }, (resp) => {
  if (resp && resp.connected) {
    dot.className = "dot connected";
    statusText.textContent = "Connected to Password Manager";
  } else {
    dot.className = "dot disconnected";
    statusText.textContent = "App not running — open Password Manager";
    btnSave.disabled = true;
  }

  if (resp && resp.lastCapture) {
    const el = document.getElementById("last-capture");
    el.classList.remove("hidden");
    document.getElementById("last-url").textContent = resp.lastCapture.url;
  }
});

// Manual "Save Current Page Login" button
btnSave.addEventListener("click", () => {
  btnSave.disabled = true;
  saveResult.className = "save-result hidden";

  chrome.tabs.query({ active: true, currentWindow: true }, ([tab]) => {
    if (!tab) {
      showResult(false, "Could not access the current tab.");
      return;
    }

    // Ask the content script to capture whatever is on the page right now
    chrome.tabs.sendMessage(tab.id, { type: "CAPTURE_NOW" }, (resp) => {
      if (chrome.runtime.lastError || !resp) {
        showResult(false, "No login form detected on this page.");
        return;
      }
      if (resp.found) {
        showResult(true, `Saved login for ${resp.url}`);
      } else {
        showResult(false, "No filled login form found on this page.");
      }
    });
  });
});

function showResult(ok, msg) {
  saveResult.textContent = msg;
  saveResult.className = "save-result " + (ok ? "ok" : "err");
  btnSave.disabled = false;
}
