import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { MobileLayout } from "../components/MobileLayout";
import { ResultBars } from "../components/ResultBars";

export function VoteEndedPage() {
  const { voteId } = useParams();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [vote, setVote] = useState(null);
  const [result, setResult] = useState(null);

  useEffect(() => {
    (async () => {
      setLoading(true);
      setError("");
      try {
        const [detail, stats] = await Promise.all([api.getVoteDetail(voteId), api.getVoteResult(voteId)]);
        setVote(detail.vote);
        setResult(stats);
      } catch (e) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    })();
  }, [voteId]);

  return (
    <MobileLayout title="投票已结束" showBack>
      {loading ? <section className="card">加载中...</section> : null}
      {error ? <section className="card"><p className="error-text">{error}</p></section> : null}
      {!loading && !error && vote ? (
        <>
          <section className="card">
            <h2>{vote.title}</h2>
            <p>{vote.description || "该投票已结束。"}</p>
            <p className="hint">结束时间：{new Date(vote.endTime).toLocaleString()}</p>
          </section>
          <section className="card">
            {!result?.visible ? (
              <p>{result?.reason || "该投票结果不可见"}</p>
            ) : (
              <>
                <p>最终参与人数：{result.vote.participants} 人</p>
                <ResultBars options={result.options || []} />
              </>
            )}
          </section>
        </>
      ) : null}
      <section className="dual-btns">
        <Link className="ghost-btn center" to="/votes">
          返回可参与投票
        </Link>
        <Link className="primary-btn center" to="/">
          回到首页
        </Link>
      </section>
    </MobileLayout>
  );
}
