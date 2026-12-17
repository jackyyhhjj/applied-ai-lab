const crypto = require("crypto");

function sha256(text) {
  return crypto.createHash("sha256").update(String(text)).digest("hex");
}

function buildUserIdentifier({ openid, clientId, ip, userAgent }) {
  if (openid) return `wx:${openid}`;
  const raw = `${clientId || ""}|${ip || ""}|${userAgent || ""}`;
  return `anon:${sha256(raw).slice(0, 32)}`;
}

module.exports = { sha256, buildUserIdentifier };
