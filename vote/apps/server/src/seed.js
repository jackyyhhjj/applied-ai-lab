const { db, initDb } = require("./db");
const { newOptionId, newShareToken, newVoteId } = require("./utils/ids");

initDb();

const now = Date.now();
const activeStart = new Date(now - 30 * 60 * 1000).toISOString();
const activeEnd = new Date(now + 24 * 60 * 60 * 1000).toISOString();
const endedStart = new Date(now - 48 * 60 * 60 * 1000).toISOString();
const endedEnd = new Date(now - 24 * 60 * 60 * 1000).toISOString();

const tx = db.transaction(() => {
  db.exec("DELETE FROM vote_record_items; DELETE FROM vote_records; DELETE FROM vote_options; DELETE FROM votes;");

  const voteA = newVoteId();
  db.prepare(
    `INSERT INTO votes (
      id, share_token, title, description, expected_participants, max_participants,
      start_time, end_time, vote_type, max_select, is_anonymous, allow_live_result,
      allow_revisit, need_passcode, passcode_hash, limit_by_device, limit_by_ip,
      result_visible_after_end, status
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`
  ).run(
    voteA,
    newShareToken(),
    "周五团建活动投票",
    "请在以下活动中选择你最想参加的一项，投票截止后按票数最高执行。",
    30,
    80,
    activeStart,
    activeEnd,
    "single",
    1,
    1,
    1,
    1,
    0,
    null,
    1,
    0,
    1,
    "active"
  );

  ["密室逃脱", "桌游夜", "羽毛球联谊", "烧烤聚会"].forEach((item, index) => {
    db.prepare(
      `INSERT INTO vote_options (id, vote_id, content, sort_order)
       VALUES (?, ?, ?, ?)`
    ).run(newOptionId(), voteA, item, index + 1);
  });

  const voteB = newVoteId();
  db.prepare(
    `INSERT INTO votes (
      id, share_token, title, description, expected_participants, max_participants,
      start_time, end_time, vote_type, max_select, is_anonymous, allow_live_result,
      allow_revisit, need_passcode, passcode_hash, limit_by_device, limit_by_ip,
      result_visible_after_end, status
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`
  ).run(
    voteB,
    newShareToken(),
    "Logo 方案终选",
    "该投票已结束，仅展示最终统计。",
    20,
    50,
    endedStart,
    endedEnd,
    "multiple",
    2,
    1,
    0,
    1,
    0,
    null,
    1,
    1,
    1,
    "ended"
  );

  ["方案 A", "方案 B", "方案 C"].forEach((item, index) => {
    db.prepare(
      `INSERT INTO vote_options (id, vote_id, content, sort_order)
       VALUES (?, ?, ?, ?)`
    ).run(newOptionId(), voteB, item, index + 1);
  });
});

tx();
console.log("Seed completed.");
