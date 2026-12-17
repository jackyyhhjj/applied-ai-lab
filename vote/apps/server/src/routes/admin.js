const express = require("express");
const { db } = require("../db");
const { config } = require("../config");
const { ok, fail } = require("../utils/response");
const { refreshVoteStatuses } = require("./votes");

const router = express.Router();

router.use((req, res, next) => {
  const key = req.headers["x-admin-key"];
  if (!key || key !== config.adminKey) {
    return fail(res, 40101, "无管理权限", 401);
  }
  return next();
});

router.get("/votes", (req, res) => {
  refreshVoteStatuses();
  const status = String(req.query.status || "all");
  const rows =
    status === "all"
      ? db
          .prepare(
            `SELECT v.*,
                    (SELECT COUNT(1) FROM vote_records r WHERE r.vote_id = v.id) AS participants
             FROM votes v
             ORDER BY v.created_at DESC
             LIMIT 200`
          )
          .all()
      : db
          .prepare(
            `SELECT v.*,
                    (SELECT COUNT(1) FROM vote_records r WHERE r.vote_id = v.id) AS participants
             FROM votes v
             WHERE v.status = ?
             ORDER BY v.created_at DESC
             LIMIT 200`
          )
          .all(status);

  return ok(res, { list: rows });
});

router.post("/votes/:id/force-end", (req, res) => {
  const result = db
    .prepare(
      `UPDATE votes
       SET status = 'forced_ended', end_time = ?, updated_at = datetime('now')
       WHERE id = ?`
    )
    .run(new Date().toISOString(), req.params.id);
  if (!result.changes) return fail(res, 40401, "投票不存在", 404);
  return ok(res, { voteId: req.params.id }, "投票已强制结束");
});

router.get("/stats", (req, res) => {
  const voteTotal = db.prepare("SELECT COUNT(1) AS cnt FROM votes").get().cnt;
  const activeTotal = db.prepare("SELECT COUNT(1) AS cnt FROM votes WHERE status = 'active'").get().cnt;
  const recordTotal = db.prepare("SELECT COUNT(1) AS cnt FROM vote_records").get().cnt;
  return ok(res, { voteTotal, activeTotal, recordTotal });
});

module.exports = { adminRouter: router };
