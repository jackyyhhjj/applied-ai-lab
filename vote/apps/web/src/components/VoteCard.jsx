import { formatRemaining, shortText } from "../utils";

export function VoteCard({ vote, onEnter }) {
  return (
    <article className="card vote-card">
      <div className="vote-card-head">
        <h3>{vote.title}</h3>
        {vote.voted ? <span className="badge success">已投票</span> : <span className="badge">未投票</span>}
      </div>
      <p>{shortText(vote.description || "暂无说明", 62)}</p>
      <div className="vote-card-meta">
        <span>剩余 {formatRemaining(vote.remainingSeconds)}</span>
        <span>参与 {vote.participants} 人</span>
      </div>
      <button className="primary-btn full" onClick={() => onEnter(vote.id)}>
        进入投票
      </button>
    </article>
  );
}
