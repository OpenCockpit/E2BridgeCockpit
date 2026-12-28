// The entry "Send to E2" in the context menu of a link.
importScripts("box.js");

const MENU_ID = "send-to-e2";

function notify(title, message) {
  chrome.notifications.create({ type: "basic", iconUrl: "icon.png", title, message });
}

async function sendLink(url) {
  const { box } = await chrome.storage.local.get("box");
  if (!box) {
    chrome.runtime.openOptionsPage();
    return;
  }
  try {
    await askBox(box, url);
    notify("Sent to E2", url);
  } catch (e) {
    notify("Not sent to E2", e.message);
  }
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({ id: MENU_ID, title: "Send to E2", contexts: ["link"], targetUrlPatterns: ["http://*/*", "https://*/*"] });
  });
});

chrome.contextMenus.onClicked.addListener(info => {
  if (info.menuItemId === MENU_ID) return sendLink(info.linkUrl);
});

chrome.action.onClicked.addListener(() => chrome.runtime.openOptionsPage());
