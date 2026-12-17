import { useMemo, useState } from "react";
import dayjs from "dayjs";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { MobileLayout } from "../components/MobileLayout";
import { OptionEditor } from "../components/OptionEditor";
import { fromLocalInput, toLocalInput } from "../utils";

const presets = [
  { label: "1小时", hours: 1 },
  { label: "6小时", hours: 6 },
  { label: "12小时", hours: 12 },
  { label: "1天", hours: 24 },
  { label: "3天", hours: 72 },
  { label: "自定义", hours: 0 }
];

export function CreateVotePage() {
  const navigate = useNavigate();
  const now = dayjs().add(2, "minute");

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [expectedParticipants, setExpectedParticipants] = useState(0);
  const [maxParticipants, setMaxParticipants] = useState("");
  const [startTime, setStartTime] = useState(toLocalInput(now.toISOString()));
  const [endTime, setEndTime] = useState(toLocalInput(now.add(24, "hour").toISOString()));
  const [preset, setPreset] = useState("1天");

  const [voteType, setVoteType] = useState("single");
  const [maxSelect, setMaxSelect] = useState(1);
  const [isAnonymous, setIsAnonymous] = useState(true);
  const [allowLiveResult, setAllowLiveResult] = useState(true);
  const [allowRevisit, setAllowRevisit] = useState(true);
  const [needPasscode, setNeedPasscode] = useState(false);
  const [passcode, setPasscode] = useState("");
  const [limitByDevice, setLimitByDevice] = useState(true);
  const [limitByIp, setLimitByIp] = useState(false);
  const [resultVisibleAfterEnd, setResultVisibleAfterEnd] = useState(true);
  const [options, setOptions] = useState([{ content: "" }, { content: "" }]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const titleCount = useMemo(() => title.length, [title]);

  const onPresetSelect = (item) => {
    setPreset(item.label);
    if (!item.hours) return;
    const start = dayjs(startTime);
    setEndTime(toLocalInput(start.add(item.hours, "hour").toISOString()));
  };

  const onVoteTypeChange = (nextType) => {
    setVoteType(nextType);
    if (nextType === "single") setMaxSelect(1);
    if (nextType === "multiple" && maxSelect < 2) setMaxSelect(2);
  };

  const validate = () => {
    if (!title.trim()) return "投票标题必填";
    if (title.trim().length > 60) return "标题最多 60 字";
    if (options.length < 2) return "至少需要 2 个选项";
    if (options.some((item) => !item.content?.trim())) return "每个选项都需要填写名称";
    const start = dayjs(startTime);
    const end = dayjs(endTime);
    if (!start.isValid() || !end.isValid()) return "开始或结束时间无效";
    if (!end.isAfter(start)) return "结束时间必须晚于开始时间";
    if (voteType === "single" && maxSelect !== 1) return "单选模式最多可选项必须为 1";
    if (voteType === "multiple" && maxSelect < 2) return "多选模式最多可选项至少为 2";
    if (maxSelect > options.length) return "最多可选项不能超过选项数量";
    if (needPasscode && !passcode.trim()) return "开启口令时必须填写口令";
    if (maxParticipants && Number(maxParticipants) < 2) return "最大参与人数至少为 2";
    if (maxParticipants && Number(expectedParticipants) > Number(maxParticipants)) return "预计参与人数不能超过上限";
    return "";
  };

  const onSubmit = async () => {
    const msg = validate();
    if (msg) {
      setError(msg);
      return;
    }
    setError("");
    setSubmitting(true);
    try {
      const data = await api.createVote({
        title: title.trim(),
        description: description.trim(),
        expectedParticipants: Number(expectedParticipants || 0),
        maxParticipants: maxParticipants ? Number(maxParticipants) : null,
        startTime: fromLocalInput(startTime),
        endTime: fromLocalInput(endTime),
        voteType,
        maxSelect: Number(maxSelect),
        isAnonymous,
        allowLiveResult,
        allowRevisit,
        needPasscode,
        passcode: passcode.trim(),
        limitByDevice,
        limitByIp,
        resultVisibleAfterEnd,
        options: options.map((item, index) => ({
          content: item.content.trim(),
          sortOrder: index + 1,
          imageUrl: item.imageUrl?.trim() || ""
        }))
      });
      navigate(
        `/create/success/${data.voteId}?shareToken=${encodeURIComponent(
          data.shareToken
        )}&shareLink=${encodeURIComponent(data.shareLink)}`
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <MobileLayout title="设置投票" showBack>
      <section className="card">
        <h3>基础信息</h3>
        <label>投票标题（必填）</label>
        <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={60} placeholder="如：周五团建活动投票" />
        <p className="hint">已输入 {titleCount}/60</p>

        <label>投票说明（选填）</label>
        <textarea
          rows={4}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          maxLength={500}
          placeholder="补充活动背景、投票注意事项等"
        />
      </section>

      <section className="card">
        <h3>参与人数设置</h3>
        <label>预计参与人数（用于展示与活动预估）</label>
        <input
          type="number"
          min={0}
          value={expectedParticipants}
          onChange={(e) => setExpectedParticipants(e.target.value)}
          placeholder="例如 50"
        />
        <label>最大投票人数上限（可选，服务端强校验）</label>
        <input
          type="number"
          min={2}
          value={maxParticipants}
          onChange={(e) => setMaxParticipants(e.target.value)}
          placeholder="留空表示不限制"
        />
        <p className="hint">达到上限后自动停止新的投票提交，避免超额参与。</p>
      </section>

      <OptionEditor options={options} setOptions={setOptions} />

      <section className="card">
        <h3>持续时间</h3>
        <label>开始时间</label>
        <input type="datetime-local" value={startTime} onChange={(e) => setStartTime(e.target.value)} />
        <label>结束时间</label>
        <input type="datetime-local" value={endTime} onChange={(e) => setEndTime(e.target.value)} />
        <div className="chip-row">
          {presets.map((item) => (
            <button
              key={item.label}
              type="button"
              className={`chip ${preset === item.label ? "chip-on" : ""}`}
              onClick={() => onPresetSelect(item)}
            >
              {item.label}
            </button>
          ))}
        </div>
      </section>

      <section className="card">
        <h3>投票规则</h3>
        <div className="split-row">
          <button className={`tab-btn ${voteType === "single" ? "tab-on" : ""}`} onClick={() => onVoteTypeChange("single")}>
            单选
          </button>
          <button className={`tab-btn ${voteType === "multiple" ? "tab-on" : ""}`} onClick={() => onVoteTypeChange("multiple")}>
            多选
          </button>
        </div>
        <label>最多可选项</label>
        <input
          type="number"
          min={voteType === "single" ? 1 : 2}
          max={options.length}
          value={maxSelect}
          onChange={(e) => setMaxSelect(Number(e.target.value))}
          disabled={voteType === "single"}
        />

        <div className="switch-list">
          <SwitchLine label="匿名投票" checked={isAnonymous} onChange={setIsAnonymous} />
          <SwitchLine label="允许查看实时结果" checked={allowLiveResult} onChange={setAllowLiveResult} />
          <SwitchLine label="允许重复进入查看（不可重复投票）" checked={allowRevisit} onChange={setAllowRevisit} />
          <SwitchLine label="需要口令参与" checked={needPasscode} onChange={setNeedPasscode} />
          <SwitchLine label="限制同设备仅一次" checked={limitByDevice} onChange={setLimitByDevice} />
          <SwitchLine label="限制同 IP 仅一次" checked={limitByIp} onChange={setLimitByIp} />
          <SwitchLine label="结束后允许看结果" checked={resultVisibleAfterEnd} onChange={setResultVisibleAfterEnd} />
        </div>

        {needPasscode ? (
          <>
            <label>投票口令</label>
            <input
              value={passcode}
              onChange={(e) => setPasscode(e.target.value)}
              maxLength={32}
              placeholder="例如：520"
            />
          </>
        ) : null}
      </section>

      {error ? <p className="error-text">{error}</p> : null}
      <button className="primary-btn full big" disabled={submitting} onClick={onSubmit}>
        {submitting ? "创建中..." : "创建投票"}
      </button>
    </MobileLayout>
  );
}

function SwitchLine({ label, checked, onChange }) {
  return (
    <label className="switch-line">
      <span>{label}</span>
      <button type="button" className={`switch ${checked ? "switch-on" : ""}`} onClick={() => onChange(!checked)}>
        <i />
      </button>
    </label>
  );
}
