import { Link } from "react-router-dom";
import { MobileLayout } from "../components/MobileLayout";

export function NotFoundPage() {
  return (
    <MobileLayout title="页面不存在" showBack>
      <section className="card">
        <h2>404</h2>
        <p>页面不存在或链接已失效。</p>
        <Link className="primary-btn full" to="/">
          回到首页
        </Link>
      </section>
    </MobileLayout>
  );
}

