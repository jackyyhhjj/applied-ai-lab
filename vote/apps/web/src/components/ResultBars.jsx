export function ResultBars({ options = [] }) {
  return (
    <div className="result-list">
      {options.map((item) => (
        <div key={item.id} className="result-item">
          <div className="result-title">
            <span>{item.content}</span>
            <span>
              {item.voteCount} 票 ({item.percent}%)
            </span>
          </div>
          <div className="bar-wrap">
            <div className="bar-fill" style={{ width: `${item.percent}%` }} />
          </div>
        </div>
      ))}
    </div>
  );
}
