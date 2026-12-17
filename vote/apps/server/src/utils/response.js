function ok(res, data = null, message = "ok") {
  return res.json({
    code: 0,
    message,
    data
  });
}

function fail(res, code, message, status = 400, details) {
  return res.status(status).json({
    code,
    message,
    details: details || null
  });
}

module.exports = { ok, fail };
