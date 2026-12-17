const express = require("express");
const { db } = require("../db");
const { createVoteSchema, submitVoteSchema } = require("../utils/validation");
const { ok, fail } = require("../utils/response");
const { newOptionId, newRecordId, newShareToken, newVoteId, newItemId } = require("../utils/ids");
const { sha256 } = require("../utils/security");
const { normalizeVoteRow } = require("../utils/vote");
const { config } = require("../config");
const { voteSubmitLimiter, ipWindowCheck } = require("../middleware/security");

const router = express.Router();

function nowIso() {
  return new Date().toISOString();
}

function refreshVoteStatuses() {
  const now = nowIso();
  db.prepare(
    `UPDATE votes
     SET status = 'ended', updated_at = datetime('now')
     WHERE status != 'forced_ended' AND end_time < ?`
  ).run(now);

  db.prepare(
    `UPDATE votes
     SET status = 'upcoming', updated_at = datetime('now')
     WHERE status != 'forced_ended' AND start_time > ?`
  ).run(now);

  db.prepare(
    `UPDATE votes
     SET status = 'active', updated_at = datetime('now')
     WHERE status != 'forced_ended'
       AND start_time <= ?
       AND end_time >= ?`
  ).run(now, now);
}

function getParticipantCount(voteId) {
  const row = db.prepare("SELECT COUNT(1) AS cnt FROM vote_records WHERE vote_id = ? AND is_valid = 1").get(voteId);
  return row ? row.cnt : 0;
}

function hasUserVoted(vote, identity) {
  if (!vote || !identity) return false;
  const checks = [];
  const params = [vote.id];
  checks.push("user_identifier = ?");
  params.push(identity.userIdentifier);

  if (Number(vote.limit_by_device) === 1) {
    checks.push("device_fingerprint = ?");
    params.push(identity.clientId);
  }
  if (Number(vote.limit_by_ip) === 1) {
    checks.push("ip = ?");
    params.push(identity.ip);
  }
  const where = checks.join(" OR ");
  const row = db
    .prepare(
      `SELECT id FROM vote_records
       WHERE vote_id = ? AND (${where})
       LIMIT 1`
    )
    .get(...params);
  return Boolean(row);
}

function resultVisibility(vote) {
  const status = vote.status;
  const live = Number(vote.allow_live_result) === 1;
  const afterEnd = Number(vote.result_visible_after_end) === 1;

  if (status === "active" || status === "upcoming") {
    if (live) return { visible: true, reason: "" };
    return { visible: false, reason: "投票进行中，结果暂不可见" };
  }
  if (live || afterEnd) return { visible: true, reason: "" };
  return { visible: false, reason: "该投票设置为结果不可见" };
}

function serializeVoteCard(row, identity) {
  const vote = normalizeVoteRow(row);
  const participants = getParticipantCount(vote.id);
  const voted = hasUserVoted(row, identity);
  const remainingMs = Math.max(new Date(vote.endTime).getTime() - Date.now(), 0);
  return {
    id: vote.id,
    shareToken: vote.shareToken,
    title: vote.title,
    description: vote.description,
    status: vote.status,
    participants,
    expectedParticipants: vote.expectedParticipants,
    maxParticipants: vote.maxParticipants,
    startTime: vote.startTime,
    endTime: vote.endTime,
    remainingSeconds: Math.floor(remainingMs / 1000),
    voted
  };
}

router.get("/active", (req, res) => {
  refreshVoteStatuses();
  const sort = req.query.sort === "ending" ? "ending" : "latest";
  const orderBy = sort === "ending" ? "end_time ASC" : "created_at DESC";

  const rows = db
    .prepare(
      `SELECT * FROM votes
       WHERE status = 'active'
       ORDER BY ${orderBy}
       LIMIT 100`
    )
    .all();

  const list = rows.map((row) => serializeVoteCard(row, req.identity));
  return ok(res, { sort, list });
});

router.post("/", (req, res) => {
  const parsed = createVoteSchema.safeParse(req.body);
  if (!parsed.success) {
    return fail(res, 40010, "参数校验失败", 400, parsed.error.issues);
  }

  const input = parsed.data;
  const voteId = newVoteId();
  const shareToken = newShareToken();
  const now = Date.now();
  const startTs = new Date(input.startTime).getTime();
  const endTs = new Date(input.endTime).getTime();
  let status = "upcoming";
  if (startTs <= now && endTs >= now) status = "active";
  if (endTs < now) status = "ended";

  const tx = db.transaction(() => {
    db.prepare(
      `INSERT INTO votes (
        id, share_token, title, description, expected_participants, max_participants,
        start_time, end_time, vote_type, max_select, is_anonymous, allow_live_result,
        allow_revisit, need_passcode, passcode_hash, limit_by_device, limit_by_ip,
        result_visible_after_end, status
      ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`
    ).run(
      voteId,
      shareToken,
      input.title,
      input.description || "",
      input.expectedParticipants,
      input.maxParticipants || null,
      input.startTime,
      input.endTime,
      input.voteType,
      input.maxSelect,
      input.isAnonymous ? 1 : 0,
      input.allowLiveResult ? 1 : 0,
      input.allowRevisit ? 1 : 0,
      input.needPasscode ? 1 : 0,
      input.needPasscode ? sha256(input.passcode || "") : null,
      input.limitByDevice ? 1 : 0,
      input.limitByIp ? 1 : 0,
      input.resultVisibleAfterEnd ? 1 : 0,
      status
    );

    const insertOption = db.prepare(
      `INSERT INTO vote_options (id, vote_id, content, sort_order, image_url)
       VALUES (?, ?, ?, ?, ?)`
    );
    input.options.forEach((opt, index) => {
      insertOption.run(
        newOptionId(),
        voteId,
        opt.content,
        opt.sortOrder || index + 1,
        opt.imageUrl || null
      );
    });
  });

  tx();

  return ok(res, {
    voteId,
    shareToken,
    shareLink: `${config.webBaseUrl}/vote/${voteId}?share=${shareToken}`
  }, "创建成功");
});

router.get("/share/:shareToken", (req, res) => {
  refreshVoteStatuses();
  const row = db.prepare("SELECT id FROM votes WHERE share_token = ? LIMIT 1").get(req.params.shareToken);
  if (!row) return fail(res, 40401, "投票不存在", 404);
  return res.redirect(`/api/v1/votes/${row.id}`);
});

router.get("/:id", (req, res) => {
  refreshVoteStatuses();
  const voteRow = db.prepare("SELECT * FROM votes WHERE id = ? LIMIT 1").get(req.params.id);
  if (!voteRow) return fail(res, 40401, "投票不存在", 404);

  const vote = normalizeVoteRow(voteRow);
  const options = db
    .prepare(
      `SELECT id, content, sort_order AS sortOrder, image_url AS imageUrl
       FROM vote_options
       WHERE vote_id = ?
       ORDER BY sort_order ASC`
    )
    .all(vote.id);
  const participants = getParticipantCount(vote.id);
  const voted = hasUserVoted(voteRow, req.identity);
  const remainingMs = Math.max(new Date(vote.endTime).getTime() - Date.now(), 0);

  return ok(res, {
    vote: {
      ...vote,
      options,
      participants,
      remainingSeconds: Math.floor(remainingMs / 1000),
      voted
    }
  });
});

router.post("/:id/vote", voteSubmitLimiter, ipWindowCheck(db), (req, res) => {
  refreshVoteStatuses();
  const parsed = submitVoteSchema.safeParse(req.body);
  if (!parsed.success) {
    return fail(res, 40010, "参数校验失败", 400, parsed.error.issues);
  }

  const voteRow = db.prepare("SELECT * FROM votes WHERE id = ? LIMIT 1").get(req.params.id);
  if (!voteRow) return fail(res, 40401, "投票不存在", 404);
  const vote = normalizeVoteRow(voteRow);

  if (vote.status !== "active") {
    return fail(res, 40020, "该投票已结束或未开始，无法提交", 400);
  }

  const participants = getParticipantCount(vote.id);
  if (vote.maxParticipants && participants >= vote.maxParticipants) {
    return fail(res, 40021, "该投票参与名额已满", 400);
  }

  const { optionIds, passcode } = parsed.data;
  const uniqueOptionIds = [...new Set(optionIds)];

  if (vote.voteType === "single" && uniqueOptionIds.length !== 1) {
    return fail(res, 40022, "单选投票只能选择 1 项", 400);
  }
  if (vote.voteType === "multiple" && uniqueOptionIds.length > vote.maxSelect) {
    return fail(res, 40023, `最多可选 ${vote.maxSelect} 项`, 400);
  }
  if (vote.needPasscode) {
    if (!passcode || sha256(passcode) !== voteRow.passcode_hash) {
      return fail(res, 40024, "口令错误，无法参与投票", 400);
    }
  }

  const optionRows = db
    .prepare(
      `SELECT id FROM vote_options
       WHERE vote_id = ? AND id IN (${uniqueOptionIds.map(() => "?").join(",")})`
    )
    .all(vote.id, ...uniqueOptionIds);
  if (optionRows.length !== uniqueOptionIds.length) {
    return fail(res, 40025, "选择项无效，请刷新后重试", 400);
  }

  const identity = req.identity;
  const existsByUser = db
    .prepare("SELECT id FROM vote_records WHERE vote_id = ? AND user_identifier = ? LIMIT 1")
    .get(vote.id, identity.userIdentifier);
  if (existsByUser) {
    return fail(res, 40026, "你已经投过票了", 400);
  }
  if (vote.limitByDevice) {
    const existsByDevice = db
      .prepare("SELECT id FROM vote_records WHERE vote_id = ? AND device_fingerprint = ? LIMIT 1")
      .get(vote.id, identity.clientId);
    if (existsByDevice) {
      return fail(res, 40027, "当前设备已投过票", 400);
    }
  }
  if (vote.limitByIp) {
    const existsByIp = db
      .prepare("SELECT id FROM vote_records WHERE vote_id = ? AND ip = ? LIMIT 1")
      .get(vote.id, identity.ip);
    if (existsByIp) {
      return fail(res, 40028, "当前网络已投过票", 400);
    }
  }

  const tx = db.transaction(() => {
    const recordId = newRecordId();
    db.prepare(
      `INSERT INTO vote_records (
        id, vote_id, user_identifier, device_fingerprint, ip, user_agent, selected_option_ids
      ) VALUES (?, ?, ?, ?, ?, ?, ?)`
    ).run(
      recordId,
      vote.id,
      identity.userIdentifier,
      identity.clientId,
      identity.ip,
      identity.userAgent,
      JSON.stringify(uniqueOptionIds)
    );

    const insertItem = db.prepare(
      `INSERT INTO vote_record_items (id, record_id, vote_id, option_id)
       VALUES (?, ?, ?, ?)`
    );
    uniqueOptionIds.forEach((optionId) => {
      insertItem.run(newItemId(), recordId, vote.id, optionId);
    });
  });
  tx();

  return ok(res, {
    voteId: vote.id,
    showLiveResult: vote.allowLiveResult
  }, "投票成功");
});

router.get("/:id/result", (req, res) => {
  refreshVoteStatuses();
  const voteRow = db.prepare("SELECT * FROM votes WHERE id = ? LIMIT 1").get(req.params.id);
  if (!voteRow) return fail(res, 40401, "投票不存在", 404);

  const visibility = resultVisibility(voteRow);
  if (!visibility.visible) {
    return ok(res, {
      visible: false,
      reason: visibility.reason
    });
  }

  const vote = normalizeVoteRow(voteRow);
  const participants = getParticipantCount(vote.id);
  const optionStats = db
    .prepare(
      `SELECT o.id, o.content, o.sort_order AS sortOrder, o.image_url AS imageUrl, COUNT(i.id) AS voteCount
       FROM vote_options o
       LEFT JOIN vote_record_items i
         ON i.option_id = o.id AND i.vote_id = o.vote_id
       WHERE o.vote_id = ?
       GROUP BY o.id
       ORDER BY o.sort_order ASC`
    )
    .all(vote.id)
    .map((item) => ({
      ...item,
      voteCount: Number(item.voteCount),
      percent: participants > 0 ? Number(((Number(item.voteCount) / participants) * 100).toFixed(2)) : 0
    }));

  return ok(res, {
    visible: true,
    vote: {
      id: vote.id,
      title: vote.title,
      status: vote.status,
      endTime: vote.endTime,
      participants
    },
    options: optionStats
  });
});

module.exports = { votesRouter: router, refreshVoteStatuses };
