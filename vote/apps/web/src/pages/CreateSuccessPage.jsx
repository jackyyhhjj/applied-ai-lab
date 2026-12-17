import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import QRCode from "qrcode";
import { MobileLayout } from "../components/MobileLayout";

export function CreateSuccessPage() {
  const { voteId } = useParams();
  const [params] = useSearchParams();
  const shareToken = params.get("shareToken") || "";
  const shareLink = params.get("shareLink") || `${window.location.origin}/vote/${voteId}`;
  const [qrDataUrl, setQrDataUrl] = useState("");
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    QRCode.toDataURL(shareLink, { width: 220, margin: 1 }).then(setQrDataUrl).catch(() => setQrDataUrl(""));
  }, [shareLink]);

  const onCopy = async () => {
    try {
      await navigator.clipboard.writeText(shareLink);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  };

  return (
    <MobileLayout title="创建成功" showBack>
      <section className="card">
        <h2>投票已创建</h2>
        <p>投票 ID：{voteId}</p>
        <p>分享标识：{shareToken}</p>
      </section>
      <section className="card">
        <label>可分享链接</label>
        <textarea value={shareLink} readOnly rows={3} />
        <button className="primary-btn full" onClick={onCopy}>
          {copied ? "已复制" : "复制链接"}
        </button>
      </section>
      <section className="card">
        <h3>二维码（可直接微信扫码）</h3>
        {qrDataUrl ? <img src={qrDataUrl} alt="qrcode" className="qr-image" /> : <p>二维码生成中...</p>}
      </section>
      <section className="dual-btns">
        <Link className="ghost-btn center" to={`/vote/${voteId}`}>
          查看投票详情
        </Link>
        <Link className="primary-btn center" to="/votes">
          去参与列表
        </Link>
      </section>
    </MobileLayout>
  );
}
