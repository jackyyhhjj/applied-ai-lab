import { useNavigate } from "react-router-dom";
import { MobileLayout } from "../components/MobileLayout";

export function HomePage() {
  const navigate = useNavigate();
  return (
    <MobileLayout title="一次性投票" showBack={false}>
      <section className="hero card">
        <h2>发起一次投票，只做一件事</h2>
        <p>适合微信群、朋友圈、私聊传播。创建快，参与更快。</p>
      </section>
      <section className="entry-grid">
        <button className="entry-card" onClick={() => navigate("/create")}>
          <h3>设置投票</h3>
          <p>创建活动、配置规则、生成分享链接</p>
        </button>
        <button className="entry-card" onClick={() => navigate("/votes")}>
          <h3>参与投票</h3>
          <p>查看有效投票，进入并完成投票</p>
        </button>
      </section>
    </MobileLayout>
  );
}
