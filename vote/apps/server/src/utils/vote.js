function normalizeBool(value) {
  return Boolean(Number(value));
}

function getVoteStatus(vote, nowTs = Date.now()) {
  if (vote.status === "forced_ended") return "forced_ended";
  const start = new Date(vote.start_time).getTime();
  const end = new Date(vote.end_time).getTime();
  if (nowTs < start) return "upcoming";
  if (nowTs > end) return "ended";
  return "active";
}

function normalizeVoteRow(row) {
  if (!row) return null;
  return {
    id: row.id,
    shareToken: row.share_token,
    title: row.title,
    description: row.description || "",
    expectedParticipants: row.expected_participants,
    maxParticipants: row.max_participants,
    startTime: row.start_time,
    endTime: row.end_time,
    voteType: row.vote_type,
    maxSelect: row.max_select,
    isAnonymous: normalizeBool(row.is_anonymous),
    allowLiveResult: normalizeBool(row.allow_live_result),
    allowRevisit: normalizeBool(row.allow_revisit),
    needPasscode: normalizeBool(row.need_passcode),
    limitByDevice: normalizeBool(row.limit_by_device),
    limitByIp: normalizeBool(row.limit_by_ip),
    resultVisibleAfterEnd: normalizeBool(row.result_visible_after_end),
    status: row.status,
    createdAt: row.created_at,
    updatedAt: row.updated_at
  };
}

module.exports = {
  normalizeBool,
  getVoteStatus,
  normalizeVoteRow
};
