// The requests to E2BridgeCockpit on the box, used by background.js and options.js.
// box: { address: "http://192.168.1.50", user: "root", password: "..." }, the address without a slash at the end

const TIMEOUT = 10000;

function basicAuth(user, password) {
  const bytes = new TextEncoder().encode(user + ":" + password);
  return "Basic " + btoa(String.fromCharCode(...bytes));
}

// Sends url to the box, or only asks whether E2BridgeCockpit is there if there is no url. Throws an Error with a text for the user.
async function askBox(box, url) {
  const init = { headers: {}, credentials: "omit", cache: "no-store", signal: AbortSignal.timeout(TIMEOUT) };
  if (box.user) init.headers.Authorization = basicAuth(box.user, box.password);
  if (url) {
    init.method = "POST";
    init.headers["Content-Type"] = "application/json";
    init.headers["X-E2BridgeCockpit"] = "1";
    init.body = JSON.stringify({ url });
  }
  let response;
  try {
    response = await fetch(box.address + "/e2bridgecockpit/", init);
  } catch (e) {
    throw new Error("The box does not answer at " + box.address);
  }
  if (response.status === 401) throw new Error("The box refused the user name or password");
  if (response.status === 404) throw new Error("E2BridgeCockpit was not found on the box. Is it installed, and was Enigma2 restarted?");
  if (response.status === 400) throw new Error("The box did not accept this link");
  const data = await response.json().catch(() => null);
  if (response.status === 409 && data) throw new Error(data.error);   // a text for the user, see LinkError
  if (!response.ok || !data || !(url ? data.received : data.plugin === "E2BridgeCockpit")) throw new Error("Unexpected answer of the box (HTTP " + response.status + ")");
  return data;
}
