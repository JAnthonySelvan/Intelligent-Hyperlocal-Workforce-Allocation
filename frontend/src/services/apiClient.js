import axios from "axios";

const rawBaseUrl = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8001";
const normalizedBaseUrl = rawBaseUrl.trim().replace(/\/+$/, "");

const apiClient = axios.create({
  baseURL: normalizedBaseUrl,
  timeout: 15000,
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
    Accept: "application/json",
  },
});

export default apiClient;
export { normalizedBaseUrl as API_BASE_URL };
