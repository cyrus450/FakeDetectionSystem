import axios from "axios";

import { API_BASE_URL } from "./constants";

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
});

export function getApiErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (error.code === "ECONNABORTED") return "The request timed out. Please try again.";
    if (!error.response) return "Unable to reach the server. Check your connection and try again.";
    if (error.response.status === 401) return "Your session has expired. Please sign in again.";
    if (error.response.status === 403) return "You do not have permission to perform this action.";
    if (error.response.status === 413) return "The selected file is too large.";
    if (error.response.status === 422) return "Please check the submitted information and try again.";
    if (error.response.status >= 500) return "The server could not complete the request. Please try again.";
  }
  return "Something went wrong. Please try again.";
}

// ----------------------------------------------------
// Request Interceptor
// ----------------------------------------------------

api.interceptors.request.use(
  (config) => {

    if (typeof window !== "undefined") {

      const token = localStorage.getItem("access_token");

      if (token) {

        config.headers = config.headers ?? {};

        config.headers.Authorization = `Bearer ${token}`;

      }

    }

    return config;

  },
  (error) => Promise.reject(error)
);

// ----------------------------------------------------
// Response Interceptor
// ----------------------------------------------------

api.interceptors.response.use(

  (response) => response,

  (error) => {

    if (error.response?.status === 401) {
      localStorage.removeItem("access_token");

      if (typeof window !== "undefined" && window.location.pathname !== "/login") {
        window.location.href = "/login";
      }

    }

    return Promise.reject(error);

  }

);

export default api;
