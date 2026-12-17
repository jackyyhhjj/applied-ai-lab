import axios from "axios";

const CLIENT_ID_KEY = "ov_client_id";

function generateClientId() {
  return `web_${Math.random().toString(36).slice(2)}${Date.now().toString(36)}`;
}

export function getClientId() {
  let id = localStorage.getItem(CLIENT_ID_KEY);
  if (!id) {
    id = generateClientId();
    localStorage.setItem(CLIENT_ID_KEY, id);
  }
  return id;
}

const request = axios.create({
  baseURL: "/api/v1",
  withCredentials: true,
  timeout: 10000
});

request.interceptors.request.use((config) => {
  config.headers["x-client-id"] = getClientId();
  return config;
});

request.interceptors.response.use(
  (resp) => {
    const payload = resp.data;
    if (payload?.code === 0) return payload.data;
    return Promise.reject(new Error(payload?.message || "请求失败"));
  },
  (err) => {
    const message = err.response?.data?.message || err.message || "网络异常";
    return Promise.reject(new Error(message));
  }
);

export const api = {
  getActiveVotes(sort = "latest") {
    return request.get("/votes/active", { params: { sort } });
  },
  createVote(data) {
    return request.post("/votes", data);
  },
  getVoteDetail(voteId) {
    return request.get(`/votes/${voteId}`);
  },
  submitVote(voteId, data) {
    return request.post(`/votes/${voteId}/vote`, data);
  },
  getVoteResult(voteId) {
    return request.get(`/votes/${voteId}/result`);
  }
};
