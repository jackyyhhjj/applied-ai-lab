import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { MobileLayout } from "../components/MobileLayout";
import { formatRemaining } from "../utils";

export function VoteDetailPage() {
  const { voteId } = useParams();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [vote, setVote] = useState(null);
  const [selected, setSelected] = useState([]);
  const [passcode, setPasscode] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [tip, setTip] = useState("");
  const [seconds, setSeconds] = useState(0);

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api.getVoteDetail(voteId);
      const next = data.vote;
      if (next.status === "ended" || next.status === "forced_ended") {
        navigate(`/ended/${voteId}`, { replace: true });
        return;
      }
      setVote(next);
      setSeconds(next.remainingSeconds || 0);
      if (next.voted) {
        setTip("你已完成投票，不可重复提交。");
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [voteId]);

  useEffect(() => {
    if (seconds <= 0) return;
    const timer = setInterval(() => {
      setSeconds((v) => Math.max(v - 1, 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [seconds]);

  const disabled = useMemo(() => {
    if (!vote) return true;
    if (vote.voted) return true;
    if (vote.status !== "active") return true;
    if (seconds <= 0) return true;
    return false;
  }, [vote, seconds]);

  const toggleOption = (optionId) => {
    if (!vote || disabled) return;
    if (vote.voteType === "single") {
      setSelected([optionId]);
      return;
    }
    if (selected.includes(optionId)) {
      setSelected(selected.filter((id) => id !== optionId));
      return;
    }
    if (selected.length >= vote.maxSelect) return;
    setSelected([...selected, optionId]);
  };

  const submit = async () => {
    if (!vote) return;
    if (!selected.length) {
      setTip("请至少选择 1 个选项");
      return;
    }
    setSubmitting(true);
    setTip("");
    try {
      const data = await api.submitVote(vote.id, {
        optionIds: selected,
        passcode
      });
      if (data.showLiveResult) {
        navigate(`/vote/${vote.id}/result`);
        return;
      }
      setTip("投票成功，当前投票结果不可实时查看。");
      setVote({ ...vote, voted: true });
    } catch (e) {
      setTip(e.message);
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <MobileLayout title="投票详情" showBack>
        <section className="card">加载中...</section>
      </MobileLayout>
    );
  }
  if (error || !vote) {
    return (
      <MobileLayout title="投票详情" showBack>
        <section className="card">
          <p className="error-text">{error || "投票不存在"}</p>
        </section>
      </MobileLayout>
    );
  }

  return (
    <MobileLayout
      title="投票详情"
      showBack
      rightSlot={
        <Link className="link-btn" to={`/vote/${vote.id}/result`}>
          查看结果
        </Link>
      }
    >
      <section className="card">
        <h2>{vote.title}</h2>
        <p>{vote.description || "暂无说明"}</p>
        <div className="vote-card-meta">
          <span>剩余：{formatRemaining(seconds)}</span>
          <span>已参与：{vote.participants} 人</span>
        </div>
      </section>

      <section className="card">
        <h3>投票规则</h3>
        <ul className="plain-list">
          <li>投票类型：{vote.voteType === "single" ? "单选" : `多选（最多 ${vote.maxSelect} 项）`}</li>
          <li>匿名：{vote.isAnonymous ? "是" : "否"}</li>
          <li>实时结果：{vote.allowLiveResult ? "可查看" : "不可查看"}</li>
          <li>重复进入查看：{vote.allowRevisit ? "允许" : "不允许"}</li>
          <li>防重复限制：{vote.limitByDevice ? "设备限制开启" : "设备限制关闭"} / {vote.limitByIp ? "IP 限制开启" : "IP 限制关闭"}</li>
        </ul>
      </section>

      <section className="card">
        <h3>投票选项</h3>
        <div className="option-list">
          {vote.options.map((item) => (
            <button
              key={item.id}
              type="button"
              disabled={disabled}
              className={`option-btn ${selected.includes(item.id) ? "option-on" : ""}`}
              onClick={() => toggleOption(item.id)}
            >
              <span>{item.content}</span>
              {selected.includes(item.id) ? <strong>已选</strong> : null}
            </button>
          ))}
        </div>
        {vote.needPasscode ? (
          <>
            <label>投票口令</label>
            <input
              value={passcode}
              onChange={(e) => setPasscode(e.target.value)}
              placeholder="请输入创建者提供的口令"
            />
          </>
        ) : null}
      </section>

      {tip ? <p className={tip.includes("成功") ? "success-text" : "error-text"}>{tip}</p> : null}
      <button className="primary-btn full big" disabled={disabled || submitting} onClick={submit}>
        {vote.voted ? "你已投过票" : submitting ? "提交中..." : "提交投票"}
      </button>
    </MobileLayout>
  );
}
