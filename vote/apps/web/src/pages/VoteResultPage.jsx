import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { MobileLayout } from "../components/MobileLayout";
import { ResultBars } from "../components/ResultBars";

export function VoteResultPage() {
  const { voteId } = useParams();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [payload, setPayload] = useState(null);

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api.getVoteResult(voteId);
      setPayload(data);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [voteId]);

  return (
    <MobileLayout
      title="投票结果"
      showBack
      rightSlot={
        <button className="link-btn" onClick={load}>
          刷新
        </button>
      }
    >
      {loading ? <section className="card">加载中...</section> : null}
      {error ? <section className="card"><p className="error-text">{error}</p></section> : null}
      {!loading && !error && payload ? (
        <>
          {!payload.visible ? (
            <section className="card">
              <h3>结果暂不可见</h3>
              <p>{payload.reason || "投票结束后可见"}</p>
              <Link className="link-btn" to={`/vote/${voteId}`}>
                返回投票详情
              </Link>
            </section>
          ) : (
            <>
              <section className="card">
                <h2>{payload.vote.title}</h2>
                <p>参与人数：{payload.vote.participants} 人</p>
              </section>
              <section className="card">
                <ResultBars options={payload.options} />
              </section>
            </>
          )}
        </>
      ) : null}
    </MobileLayout>
  );
}
