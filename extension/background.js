let port = null;
let lastCapture = null;

function getPort() {
  if (port) return port;
  try {
    port = chrome.runtime.connectNative("com.passwordmanager.host");
    port.onDisconnect.addListener(() => {
      port = null;
    });
    port.onMessage.addListener((msg) => {
      if (msg.status === "pending") {
        chrome.action.setBadgeText({ text: "!" });
        chrome.action.setBadgeBackgroundColor({ color: "#e74c3c" });
      } else if (msg.status === "ok") {
        chrome.action.setBadgeText({ text: "✓" });
        chrome.action.setBadgeBackgroundColor({ color: "#27ae60" });
        setTimeout(() => chrome.action.setBadgeText({ text: "" }), 2500);
      }
    });
  } catch (e) {
    port = null;
  }
  return port;
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type === "SAVE_CREDENTIALS") {
    const p = getPort();
    if (p) {
      p.postMessage(message.data);
      lastCapture = { url: message.data.url, time: Date.now() };
      sendResponse({ ok: true });
    } else {
      sendResponse({
        ok: false,
        error: "Native host unavailable — is Password Manager running?",
      });
    }
  } else if (message.type === "GET_STATUS") {
    sendResponse({ connected: port !== null, lastCapture });
  }
  return true;
});
