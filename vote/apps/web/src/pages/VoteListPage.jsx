import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { MobileLayout } from "../components/MobileLayout";
import { VoteCard } from "../components/VoteCard";

export function VoteListPage() {
  const navigate = useNavigate();
  const [sort, setSort] = useState("latest");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [list, setList] = useState([]);
  const [voteId, setVoteId] = useState("");
  const [tick, setTick] = useState(0);

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api.getActiveVotes(sort);
      setList(data.list || []);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [sort]);

  useEffect(() => {
    const timer = setInterval(() => setTick((v) => v + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  const displayList = useMemo(() => {
    return list.map((item) => ({
      ...item,
      remainingSeconds: Math.max((item.remainingSeconds || 0) - tick, 0)
    }));
  }, [list, tick]);

  return (
    <MobileLayout title="参与投票" showBack>
      <section className="card">
        <h3>快速进入</h3>
        <div className="inline-form">
          <input placeholder="输入投票 ID（如 VAB12CD3）" value={voteId} onChange={(e) => setVoteId(e.target.value.toUpperCase())} />
          <button className="primary-btn" onClick={() => voteId && navigate(`/vote/${voteId}`)}>
            进入
          </button>
        </div>
      </section>

      <section className="sort-row">
        <button className={`chip ${sort === "latest" ? "chip-on" : ""}`} onClick={() => setSort("latest")}>
          最新创建
        </button>
        <button className={`chip ${sort === "ending" ? "chip-on" : ""}`} onClick={() => setSort("ending")}>
          即将结束
        </button>
        <button className="link-btn" onClick={load}>
          刷新
        </button>
      </section>

      {loading ? <p className="hint">加载中...</p> : null}
      {error ? <p className="error-text">{error}</p> : null}
      {!loading && !error && displayList.length === 0 ? <section className="card"><p>当前暂无进行中的投票。</p></section> : null}
      {displayList.map((vote) => (
        <VoteCard key={vote.id} vote={vote} onEnter={(id) => navigate(`/vote/${id}`)} />
      ))}
    </MobileLayout>
  );
}
