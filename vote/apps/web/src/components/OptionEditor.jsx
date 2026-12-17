export function OptionEditor({ options, setOptions }) {
  const update = (idx, key, value) => {
    const next = options.map((item, i) => (i === idx ? { ...item, [key]: value } : item));
    setOptions(next);
  };

  const remove = (idx) => {
    if (options.length <= 2) return;
    setOptions(options.filter((_, i) => i !== idx));
  };

  const move = (idx, direction) => {
    const next = [...options];
    const target = idx + direction;
    if (target < 0 || target >= next.length) return;
    [next[idx], next[target]] = [next[target], next[idx]];
    setOptions(next);
  };

  const add = () => {
    if (options.length >= 20) return;
    setOptions([...options, { content: "", imageUrl: "" }]);
  };

  return (
    <section className="card">
      <div className="section-title-row">
        <h3>投票选项</h3>
        <button className="link-btn" onClick={add} type="button">
          + 新增选项
        </button>
      </div>
      {options.map((item, idx) => (
        <div className="option-edit-item" key={`opt-${idx}`}>
          <div className="option-row">
            <span className="order-tag">{idx + 1}</span>
            <input
              value={item.content}
              onChange={(e) => update(idx, "content", e.target.value)}
              placeholder="输入选项名称"
              maxLength={60}
            />
          </div>
          <input
            value={item.imageUrl || ""}
            onChange={(e) => update(idx, "imageUrl", e.target.value)}
            placeholder="选项图片 URL（可选，后续可接上传）"
          />
          <div className="row-actions">
            <button className="ghost-btn" type="button" onClick={() => move(idx, -1)}>
              上移
            </button>
            <button className="ghost-btn" type="button" onClick={() => move(idx, 1)}>
              下移
            </button>
            <button className="danger-btn" type="button" onClick={() => remove(idx)}>
              删除
            </button>
          </div>
        </div>
      ))}
      <p className="hint">最少 2 项，最多 20 项；图片字段为扩展位，MVP 先使用 URL。</p>
    </section>
  );
}
