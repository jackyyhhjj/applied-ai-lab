const rateLimit = require("express-rate-limit");
const { config } = require("../config");
const { fail } = require("../utils/response");

const apiLimiter = rateLimit({
  windowMs: 60 * 1000,
  max: 240,
  standardHeaders: true,
  legacyHeaders: false,
  handler(req, res) {
    return fail(res, 42900, "请求过于频繁，请稍后再试", 429);
  }
});

const voteSubmitLimiter = rateLimit({
  windowMs: 60 * 1000,
  max: 20,
  standardHeaders: true,
  legacyHeaders: false,
  handler(req, res) {
    return fail(res, 42901, "投票提交过于频繁，请稍后再试", 429);
  }
});

function basicUaCheck(req, res, next) {
  const ua = req.headers["user-agent"] || "";
  if (!ua || String(ua).length < 6) {
    return fail(res, 40001, "请求头异常，缺少 User-Agent", 400);
  }
  return next();
}

function ipWindowCheck(db) {
  return (req, res, next) => {
    const { ip } = req.identity || {};
    if (!ip) return next();
    const windowText = `-${config.voteSubmitWindowMinutes} minutes`;
    const row = db
      .prepare(
        `SELECT COUNT(1) AS cnt
         FROM vote_records
         WHERE ip = ?
           AND voted_at >= datetime('now', ?)`
      )
      .get(ip, windowText);
    if (row && row.cnt >= config.voteSubmitWindowLimit) {
      return fail(res, 42902, "当前网络提交过于频繁，请稍后再试", 429);
    }
    return next();
  };
}

module.exports = {
  apiLimiter,
  voteSubmitLimiter,
  basicUaCheck,
  ipWindowCheck
};
