(function () {
  "use strict";

  // Dedup: don't fire twice for the same credentials within 1.5s
  // (submit event + button click can both fire on the same action)
  let lastSavedKey = null;
  let lastSavedTime = 0;

  function findUsernameInForm(form) {
    const typed = form.querySelectorAll(
      'input[type="email"], input[autocomplete="username"], input[autocomplete="email"]'
    );
    for (const el of typed) {
      if (el.value.trim()) return el.value.trim();
    }
    const hinted = form.querySelectorAll(
      'input[name*="user" i], input[name*="email" i], input[name*="login" i],' +
      'input[id*="user" i], input[id*="email" i], input[id*="login" i]'
    );
    for (const el of hinted) {
      if (el.value.trim()) return el.value.trim();
    }
    const all = Array.from(form.querySelectorAll(
      'input:not([type="password"]):not([type="hidden"])' +
      ':not([type="submit"]):not([type="checkbox"]):not([type="radio"]):not([type="button"])'
    ));
    const last = all.reverse().find((el) => el.value.trim());
    return last ? last.value.trim() : "";
  }

  // For JS-driven SPAs with no <form> element: scan the whole page
  function findUsernameOnPage(pwInput) {
    const candidates = Array.from(document.querySelectorAll(
      'input[type="email"], input[type="text"],' +
      'input[autocomplete="username"], input[autocomplete="email"]'
    )).filter((el) => el.value.trim() && el.offsetParent !== null);
    if (candidates.length) return candidates[candidates.length - 1].value.trim();

    // Anything visible with a value that appears before the password in the DOM
    const all = Array.from(document.querySelectorAll(
      'input:not([type="password"]):not([type="hidden"])' +
      ':not([type="submit"]):not([type="checkbox"]):not([type="radio"]):not([type="button"])'
    )).filter((el) => el.value.trim() && el.offsetParent !== null);
    return all.length ? all[all.length - 1].value.trim() : "";
  }

  function collectCredentials() {
    const pwInput = Array.from(document.querySelectorAll('input[type="password"]'))
      .find((el) => el.value && el.offsetParent !== null);
    if (!pwInput) return null;

    const form = pwInput.closest("form");
    const username = form ? findUsernameInForm(form) : findUsernameOnPage(pwInput);
    if (!username) return null;

    return {
      url: window.location.origin,
      title: document.title,
      username,
      password: pwInput.value,
    };
  }

  function trySave() {
    const creds = collectCredentials();
    if (!creds) return;

    const key = `${creds.url}|${creds.username}|${creds.password}`;
    if (key === lastSavedKey && Date.now() - lastSavedTime < 1500) return;
    lastSavedKey = key;
    lastSavedTime = Date.now();

    chrome.runtime.sendMessage({ type: "SAVE_CREDENTIALS", data: creds }, (resp) => {
      if (chrome.runtime.lastError) return;
      if (resp && !resp.ok) console.warn("[PasswordManager]", resp.error);
    });
  }

  // --- Trigger 1: traditional form submit ---
  document.addEventListener("submit", trySave, true);

  // --- Trigger 2: Enter key pressed inside a password field ---
  document.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && e.target.type === "password") trySave();
  }, true);

  // --- Trigger 3: click on a submit/login button ---
  // Only fires if the button is type="submit" or lives inside a form with a password field.
  // This catches JS-driven logins that never fire a `submit` event.
  document.addEventListener("click", (e) => {
    const btn = e.target.closest("button, input[type='submit']");
    if (!btn) return;

    const isSubmitType = btn.type === "submit" || btn.type === "";
    const inFormWithPw = btn.closest("form") &&
      btn.closest("form").querySelector('input[type="password"]');
    const looksLikeLogin = /sign.?in|log.?in|login|continue|next|submit|enter/i
      .test(btn.textContent + " " + (btn.value || ""));

    if (isSubmitType || inFormWithPw || looksLikeLogin) {
      // Small delay so the password field value is set before we read it
      // (some sites update field values right before XHR, after the click event)
      setTimeout(trySave, 50);
    }
  }, true);

  // --- Watch for dynamically inserted forms ---
  const observed = new WeakSet();
  const observer = new MutationObserver(() => {
    document.querySelectorAll("form").forEach((form) => {
      if (!observed.has(form)) {
        observed.add(form);
        form.addEventListener("submit", trySave, true);
      }
    });
  });
  observer.observe(document.documentElement, { childList: true, subtree: true });

  // --- Expose manual capture for the popup ---
  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message.type === "CAPTURE_NOW") {
      const creds = collectCredentials();
      if (creds) {
        lastSavedKey = null; // bypass dedup for manual saves
        trySave();
        sendResponse({ found: true, url: creds.url });
      } else {
        sendResponse({ found: false });
      }
    }
    return true;
  });
})();
