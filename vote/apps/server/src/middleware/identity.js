const { customAlphabet } = require("nanoid");
const { config } = require("../config");
const { buildUserIdentifier } = require("../utils/security");

const uidGen = customAlphabet("abcdefghijklmnopqrstuvwxyz0123456789", 24);

function extractIp(req) {
  const forwarded = req.headers["x-forwarded-for"];
  if (forwarded) {
    return String(forwarded).split(",")[0].trim();
  }
  return req.ip || req.socket?.remoteAddress || "";
}

function ensureIdentity(req, res, next) {
  const fromHeader = req.headers["x-client-id"];
  const fromCookie = req.cookies[config.cookieName];
  const openid = req.headers["x-wechat-openid"] || "";
  const clientId = fromHeader || fromCookie || uidGen();
  const userAgent = req.headers["user-agent"] || "";
  const ip = extractIp(req);

  if (!fromCookie) {
    res.cookie(config.cookieName, clientId, {
      maxAge: config.cookieMaxAgeMs,
      httpOnly: true,
      sameSite: "lax"
    });
  }

  req.identity = {
    openid: String(openid || ""),
    clientId: String(clientId),
    ip: String(ip),
    userAgent: String(userAgent),
    userIdentifier: buildUserIdentifier({ openid, clientId, ip, userAgent })
  };

  next();
}

module.exports = { ensureIdentity };
