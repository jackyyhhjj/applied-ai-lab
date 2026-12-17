require("dotenv").config();

const config = {
  port: Number(process.env.PORT || 4100),
  corsOrigin: process.env.CORS_ORIGIN || "http://localhost:5173",
  webBaseUrl: process.env.WEB_BASE_URL || "http://localhost:5173",
  dbFile: process.env.DB_FILE || "data/vote.db",
  cookieName: process.env.COOKIE_NAME || "ov_uid",
  cookieMaxAgeMs: 365 * 24 * 60 * 60 * 1000,
  voteSubmitWindowLimit: Number(process.env.VOTE_WINDOW_LIMIT || 30),
  voteSubmitWindowMinutes: Number(process.env.VOTE_WINDOW_MINUTES || 10),
  adminKey: process.env.ADMIN_KEY || ""
};

module.exports = { config };

