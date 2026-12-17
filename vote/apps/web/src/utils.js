import dayjs from "dayjs";

export function formatRemaining(seconds) {
  if (seconds <= 0) return "已结束";
  const day = Math.floor(seconds / 86400);
  const hour = Math.floor((seconds % 86400) / 3600);
  const minute = Math.floor((seconds % 3600) / 60);
  const sec = seconds % 60;
  if (day > 0) return `${day}天${hour}小时`;
  if (hour > 0) return `${hour}小时${minute}分`;
  if (minute > 0) return `${minute}分${sec}秒`;
  return `${sec}秒`;
}

export function toLocalInput(iso) {
  return dayjs(iso).format("YYYY-MM-DDTHH:mm");
}

export function fromLocalInput(localValue) {
  return dayjs(localValue).toISOString();
}

export function shortText(text, len = 56) {
  if (!text) return "";
  if (text.length <= len) return text;
  return `${text.slice(0, len)}...`;
}
