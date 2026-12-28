const $ = id => document.getElementById(id);

// "192.168.1.50/" -> URL of http://192.168.1.50, null if it is not an address
function parseAddress(text) {
  text = text.trim();
  try {
    const url = new URL(/^[a-z]+:\/\//i.test(text) ? text : "http://" + text);
    return ["http:", "https:"].includes(url.protocol) ? url : null;
  } catch (e) {
    return null;
  }
}

async function save(event) {
  event.preventDefault();
  const status = $("status");
  const url = parseAddress($("address").value);
  if (!url) {
    status.textContent = "This is not a valid address.";
    return;
  }
  // The browser asks the user here, and only as the direct result of the click: no await before it.
  if (!await chrome.permissions.request({ origins: [url.protocol + "//" + url.hostname + "/*"] })) {
    status.textContent = "Not saved: without the permission no link can be sent to the box.";
    return;
  }
  const box = { address: url.origin, user: $("user").value.trim(), password: $("password").value };
  await chrome.storage.local.set({ box });
  $("address").value = box.address;
  status.textContent = "Saved. Asking the box...";
  try {
    const answer = await askBox(box);
    status.textContent = "Saved. The box answers: E2BridgeCockpit " + answer.version + ".";
  } catch (e) {
    status.textContent = "Saved, but the test failed: " + e.message;
  }
}

chrome.storage.local.get("box").then(({ box }) => {
  if (!box) return;
  $("address").value = box.address;
  $("user").value = box.user;
  $("password").value = box.password;
});
$("form").addEventListener("submit", save);
