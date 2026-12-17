const path = require("path");
const fs = require("fs");
const express = require("express");
const cors = require("cors");
const helmet = require("helmet");
const cookieParser = require("cookie-parser");

const { config } = require("./config");
const { initDb } = require("./db");
const { votesRouter, refreshVoteStatuses } = require("./routes/votes");
const { adminRouter } = require("./routes/admin");
const { ensureIdentity } = require("./middleware/identity");
const { apiLimiter, basicUaCheck } = require("./middleware/security");
const { fail, ok } = require("./utils/response");

initDb();
refreshVoteStatuses();

const app = express();
app.set("trust proxy", true);

app.use(helmet());
app.use(
  cors({
    origin: config.corsOrigin.split(",").map((item) => item.trim()),
    credentials: true
  })
);
app.use(cookieParser());
app.use(express.json({ limit: "1mb" }));

app.get("/api/health", (req, res) => ok(res, { status: "up" }));

app.use("/api/v1", apiLimiter, basicUaCheck, ensureIdentity);
app.use("/api/v1/votes", votesRouter);
app.use("/api/v1/admin", adminRouter);

app.use("/api", (req, res) => fail(res, 40400, "接口不存在", 404));

const webDist = path.resolve(process.cwd(), "../web/dist");
if (fs.existsSync(webDist)) {
  app.use(express.static(webDist));
  app.get("*", (req, res) => {
    res.sendFile(path.join(webDist, "index.html"));
  });
}

setInterval(refreshVoteStatuses, 30 * 1000);

app.listen(config.port, "localhost", () => {
  console.log(`once-vote server running on http://localhost:${config.port}`);
});

