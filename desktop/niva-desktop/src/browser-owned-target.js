const { createHash } = require("node:crypto");

function ownedBrowserTarget(browserApp, opened, url) {
  const rawURL = String(url || "");
  const target = {
    browserApp,
    windowId: Number(opened?.windowId),
    tabId: Number(opened?.tabId),
    urlDigest: createHash("sha256").update(rawURL).digest("hex"),
  };
  Object.defineProperty(target, "rawURL", { value: rawURL, enumerable: false });
  return target;
}

module.exports = { ownedBrowserTarget };
