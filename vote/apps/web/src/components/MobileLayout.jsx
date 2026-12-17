import { useNavigate } from "react-router-dom";

export function MobileLayout({ title, children, showBack = false, rightSlot = null }) {
  const navigate = useNavigate();
  return (
    <div className="page-bg">
      <div className="mobile-shell">
        <header className="top-bar">
          <div className="top-left">
            {showBack ? (
              <button className="link-btn" onClick={() => navigate(-1)}>
                返回
              </button>
            ) : (
              <span className="brand-dot">VOTE</span>
            )}
          </div>
          <h1>{title}</h1>
          <div className="top-right">{rightSlot}</div>
        </header>
        <main>{children}</main>
      </div>
    </div>
  );
}
